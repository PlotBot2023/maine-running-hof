"""Boston Marathon results in Maine newspapers on Google News Archive, read with Windows' own OCR.

The owner, 2026-11-29: "Do it and reference where you found it", "Only search during the right week window of the year".
For each year, each paper and each day from Patriots' Day (the race) to ten days after it (data/boston_windows.json):
the issue's page list; every page at 2000 px tall, OCR'd, to find the pages that print Boston Marathon finishers; those
pages again from the viewer's full-detail tiles, OCR'd; every inductee name next to a marathon time kept with the paper,
the date, the page and the page's link. Everything fetched or read is cached on disk, so a rerun picks up where it stopped.

    python -m mrhof.gnews --years 1984 --papers lds,bdn          one or more years and papers
    python -m mrhof.gnews --years 1979-1995                      a span

Papers: bdn Bangor Daily News (3yMDF_cvnR8C), lds Lewiston Daily Sun (IT5EXw6i2GUC, to May 1989), lsj Lewiston Sun
Journal (IuzW4o0J_HAC, after it).
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import requests
from PIL import Image

from mrhof.paths import DATA, HOME, ROOT

PAPERS = {"bdn": ("Bangor Daily News", "3yMDF_cvnR8C"), "lds": ("The Lewiston Daily Sun", "IT5EXw6i2GUC"),
          "lsj": ("Lewiston, Maine, Sun Journal", "IuzW4o0J_HAC")}
BASE = "https://news.google.com/newspapers"
CACHE = HOME / "gnews"
UA = {"User-Agent": "Mozilla/5.0 maine-running-hof/1.0"}
TIME = re.compile(r"\b([2-6])[:.;,]\s?([0-5]\d)[:.;,]\s?([0-5]\d)\b")
LOG = CACHE / "progress.log"


def log(msg: str) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}\n")
    print(msg, flush=True)


def get(sess, url, **kw):
    for k in range(4):
        try:
            r = sess.get(url, timeout=60, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 + 3 * k)
    return None


def issue(sess, nid: str, day: dt.date) -> dict | None:
    """The issue printed on that day, if the archive holds one: its id, sjid and page list."""
    f = CACHE / "issues" / f"{nid}_{day:%Y%m%d}.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        return d or None
    f.parent.mkdir(parents=True, exist_ok=True)
    r = get(sess, f"{BASE}?nid={nid}&dat={day:%Y%m%d}&printsec=frontpage&hl=en")
    out = {}
    if r is not None:
        s = r.text
        ids = re.findall(r"id=([A-Za-z0-9_-]{12})&(?:amp;)?sjid=([A-Za-z0-9_-]{12})", s)
        m = re.search(r'_OC_Run\(\{"page":(\[.*?\])', s, re.S)
        date_on_page = re.search(r" - ([A-Z][a-z]{2} \d{1,2}, \d{4})", s)
        if ids and m:
            pages = json.loads(m.group(1))
            printed = dt.datetime.strptime(date_on_page.group(1), "%b %d, %Y").date() if date_on_page else None
            if printed is None or printed == day:
                out = {"id": ids[0][0], "sjid": ids[0][1], "date": day.isoformat(), "pages": [{"pid": p["pid"], "n": p.get("title")} for p in pages]}
    f.write_text(json.dumps(out), encoding="utf-8")
    return out or None


def page_url(iss: dict, pid: str) -> str:
    return f"{BASE}?id={iss['id']}&sjid={iss['sjid']}&pg={pid}"


def page_image(sess, iss: dict, pid: str, h: int = 2000) -> Path | None:
    f = CACHE / "pages" / f"{iss['id']}_{pid.replace(',', '_')}_h{h}.png"
    if f.exists():
        try:
            with Image.open(f) as im:
                im.load()                   # a page cut short by an interrupted run is fetched again
            return f
        except OSError:
            f.unlink(missing_ok=True)
    f.parent.mkdir(parents=True, exist_ok=True)
    r = get(sess, page_url(iss, pid) + f"&img=1&hl=en&h={h}")
    if r is None or not r.headers.get("content-type", "").startswith("image"):
        return None
    import os
    import threading
    tmp = f.with_name(f"{f.stem}.{os.getpid()}.{threading.get_ident()}.part.png")
    Image.open(io.BytesIO(r.content)).convert("L").save(tmp)
    for wait in (0.2, 0.5, 1, 2, 4):        # written whole, then renamed: a stop never leaves half a page
        try:
            tmp.replace(f)
            return f
        except PermissionError:             # the antivirus scanning the new file, or a twin fetch: wait and try again
            if f.exists():
                tmp.unlink(missing_ok=True)
                return f
            time.sleep(wait)
    tmp.unlink(missing_ok=True)
    return None


def tile_order(cols: int, rows: int) -> list[tuple[int, int]]:
    """(row, col) of each tile id. The viewer numbers its tiles in 3 by 3 blocks: each band of three rows is read block
    by block from left to right, row by row inside a block (read off the narrow right-edge tiles of a 252-tile page:
    47, 50, 53, 101 ... 248, 251)."""
    out = []
    for b in range(0, rows, 3):
        for k in range(0, cols, 3):
            for r in range(b, min(b + 3, rows)):
                for c in range(k, min(k + 3, cols)):
                    out.append((r, c))
    return out


def page_full(sess, iss: dict, pid: str) -> Path | None:
    """The page at the viewer's highest zoom, stitched from its 256 px tiles."""
    f = CACHE / "pages" / f"{iss['id']}_{pid.replace(',', '_')}_full.png"
    if f.exists():
        return f
    r = get(sess, page_url(iss, pid) + "&jscmd=click3")
    if r is None:
        return None
    info = r.json()["page"][0]["additional_info"]["[NewspaperJSONPageInfo]"]["tileres"]
    top = info[-1]
    z, W, H = top["z"], top["w"], top["h"]
    cols, rows = -(-W // 256), -(-H // 256)
    canvas = Image.new("L", (cols * 256, rows * 256), 255)
    for t, (r, c) in enumerate(tile_order(cols, rows)):
        rr = get(sess, page_url(iss, pid) + f"&img=1&hl=en&zoom={z}&tid={t}")
        if rr is None or not rr.headers.get("content-type", "").startswith("image"):
            continue
        tile = Image.open(io.BytesIO(rr.content)).convert("L")
        canvas.paste(tile, (c * 256, r * 256))
        time.sleep(0.05)
    canvas.crop((0, 0, W, H)).save(f)
    return f


def ocr(img: Path, cache_key: str, upscale: bool = True) -> list[tuple[int, int, str]]:
    """Windows' own OCR (tools/winocr.ps1), run on vertical strips so long columns are read whole; cached."""
    f = CACHE / "ocr" / f"{cache_key}.json"
    if f.exists():
        return [tuple(x) for x in json.loads(f.read_text(encoding="utf-8"))]
    f.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(img)
    W, H = im.size
    out = []
    strip = 1400
    for y0 in range(0, H, strip - 100):
        part = im.crop((0, y0, W, min(H, y0 + strip)))
        scale = 2 if (W < 2600 and upscale) else 1
        if scale > 1:
            part = part.resize((W * scale, part.height * scale), Image.LANCZOS)
        tmp = CACHE / "ocr" / "_strip.png"
        part.save(tmp)
        res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "tools" / "winocr.ps1"), str(tmp)],
                             capture_output=True, text=True, encoding="utf-8", timeout=600)
        for line in res.stdout.splitlines():
            if "\t" not in line:
                continue
            pos, text = line.split("\t", 1)
            try:
                x, y = (int(v) for v in pos.split()[:2])
            except ValueError:
                x, y = 0, 0
            out.append((x // scale, y0 + y // scale, text.strip()))
    f.write_text(json.dumps(out), encoding="utf-8")
    return out


def ocr_batch(images: list[Path]) -> dict[str, list[tuple[int, int, str]]]:
    """Windows OCR on many images in one process (tools/winocr.ps1 takes a list); {path: [(x, y, text)]}."""
    out: dict[str, list[tuple[int, int, str]]] = {}
    for k in range(0, len(images), 40):
        chunk = [str(p) for p in images[k:k + 40]]
        res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "tools" / "winocr.ps1"), *chunk],
                             capture_output=True, text=True, encoding="utf-8", timeout=3600)
        cur = None
        for line in res.stdout.splitlines():
            if line.startswith("==FILE "):
                cur = line[7:].strip()
                out[cur] = []
            elif cur and "	" in line:
                pos, text = line.split("	", 1)
                try:
                    x, y = (int(v) for v in pos.split()[:2])
                except ValueError:
                    x, y = 0, 0
                out[cur].append((x, y, text.strip()))
    return out


HEAD_WORDS = re.compile(r"(?i)sport|boston|marathon|runn|road race|results|finish")


def triage(sess, iss: dict) -> list[dict]:
    """The pages worth reading. Pages go in order, twelve at a time (fetched six at once); the top fifth of each is read
    in one OCR batch and kept when its headlines name sports, Boston, the marathon, running or results. The sports pages
    sit together, so once they have been passed and two batches of twelve in a row show none, the rest of the issue is skipped
    (the owner, 2026-11-29: "only look in sports"). Kept pages are then read whole and checked for Boston results."""
    from concurrent.futures import ThreadPoolExecutor
    cache = CACHE / "ocr" / f"{iss['id']}_heads.json"
    hres = {k: [tuple(x) for x in v] for k, v in json.loads(cache.read_text(encoding="utf-8")).items()} if cache.exists() else {}
    cand, seen_sports, empty, pages = [], False, 0, iss["pages"]
    for k in range(0, len(pages), 12):
        chunk = pages[k:k + 12]
        with ThreadPoolExecutor(6) as ex:
            imgs = list(ex.map(lambda p: (p, page_image(sess, iss, p["pid"])), chunk))
        heads = []
        for p, img in imgs:
            if img is None:
                continue
            hf = img.with_name(img.stem + "_head.png")
            if not hf.exists():
                try:
                    with Image.open(img) as im:
                        im.crop((0, 0, im.width, int(im.height * 0.2))).save(hf)
                except OSError:
                    continue                # an unreadable page is skipped, never the whole run
            heads.append((p, img, hf))
        todo = [hf for _, _, hf in heads if str(hf) not in hres]
        if todo:
            hres.update(ocr_batch(todo))
            cache.write_text(json.dumps(hres), encoding="utf-8")
        hit = [(p, img) for p, img, hf in heads if HEAD_WORDS.search(" ".join(t for _, _, t in hres.get(str(hf), [])))]
        cand += hit
        if hit:
            seen_sports, empty = True, 0
        elif seen_sports:
            # two empty batches in a row (24 pages), not one: a front-page Boston headline must not end the search
            # before the sports section itself
            empty += 1
            if empty >= 2:
                log(f"  past the sports pages at page {chunk[0]['n']}: {len(pages) - k} pages skipped")
                break
    whole_cache = CACHE / "ocr" / f"{iss['id']}_whole.json"
    whole = {k: [tuple(x) for x in v] for k, v in json.loads(whole_cache.read_text(encoding="utf-8")).items()} if whole_cache.exists() else {}
    todo = [img for _, img in cand if str(img) not in whole]
    if todo:
        whole.update(ocr_batch(todo))
        whole_cache.write_text(json.dumps(whole), encoding="utf-8")
    return [p for p, img in cand if looks_like_boston_list(whole.get(str(img), []))]


def looks_like_boston_list(lines: list[tuple[int, int, str]]) -> bool:
    """A page worth reading at full detail: it names the Boston Marathon (a headline reads at 2000 px even where the
    results type does not: the 1984 Lewiston Daily Sun test), or it names Boston and already shows marathon times."""
    text = " ".join(t for _, _, t in lines)
    if re.search(r"(?i)boston\W{0,3}marathon|\bmarathon\b.{0,40}\bboston", text):
        return True
    return bool(re.search(r"(?i)boston", text)) and len(TIME.findall(text)) >= 12


def find_key(r: dict) -> tuple:
    """One find is one runner's time in one paper on one day. A story that carries over to the next page (the 1987
    Bangor Daily News, pages 35 and 36: the owner, 2026-11-30, "Deduplicate") is the same find, not two."""
    return (r["inductee_id"], r["paper"], r["date"], r["time"])


def add_find(found: list[dict], rec: dict) -> bool:
    """Adds a find, or keeps a second page of the same find under the first as also_pages (page, link, line): no
    source is thrown away. True when the find is new."""
    for r in found:
        if find_key(r) == find_key(rec):
            if rec["page"] != r["page"] and rec["page"] not in {a["page"] for a in r.get("also_pages", [])}:
                r.setdefault("also_pages", []).append({"page": rec["page"], "url": rec["url"], "line": rec["line"]})
            return False
    found.append(rec)
    return True


def dedupe(found: list[dict]) -> list[dict]:
    out: list[dict] = []
    for r in found:
        extra = r.pop("also_pages", [])
        if add_find(out, r):
            out[-1]["also_pages"] = extra
            if not extra:
                del out[-1]["also_pages"]
        else:
            for a in extra:
                add_find(out, {**r, **a})
    return out


def name_patterns():
    from mrhof.magazines import name_patterns as np_
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    people = [p for p in ind["people"] if p["kind"] in ("person", "pair")]
    return np_(people), {p["page_id"]: p["name"] for p in people}


def years_arg(s: str) -> list[int]:
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", required=True)
    ap.add_argument("--papers", default="bdn,lds,lsj")
    ap.add_argument("--days", type=int, default=10, help="days after Patriots' Day to search (the owner's window)")
    a = ap.parse_args(argv)
    windows = json.loads((DATA / "boston_windows.json").read_text(encoding="utf-8"))
    pats, names = name_patterns()
    sess = requests.Session()
    sess.headers.update(UA)
    found_f = DATA / "boston_news.json"
    found = dedupe(json.loads(found_f.read_text(encoding="utf-8"))) if found_f.exists() else []
    for year in years_arg(a.years):
        race = dt.date.fromisoformat(windows[str(year)]["race_day"])
        for key in a.papers.split(","):
            name, nid = PAPERS[key]
            if key == "lds" and year > 1989 or key == "lsj" and year < 1989:
                continue
            # the days after the race first (Tuesday, Wednesday, Thursday), then race day, then the rest of the window
            order = [d for d in (1, 2, 3, 0) if d <= a.days] + list(range(4, a.days + 1))
            for k in order:
                day = race + dt.timedelta(days=k)
                iss = issue(sess, nid, day)
                if not iss:
                    continue
                log(f"{year} {key} {day} issue {iss['id']} pages {len(iss['pages'])}")
                for p in triage(sess, iss):
                    log(f"  page {p['n']} looks like Boston results: reading it at full detail")
                    full = page_full(sess, iss, p["pid"])
                    flines = ocr(full, f"{iss['id']}_{p['pid'].replace(',', '_')}_full") if full else []
                    for li, (x, y, text) in enumerate(flines):
                        # a time may wrap onto the next line of the column: read the line with the two after it
                        window = " ".join(t2 for _, _, t2 in flines[li:li + 3])
                        for pid, rx in pats.items():
                            m = rx.search(text)
                            if not m:
                                continue
                            t = TIME.search(text[m.end():m.end() + 70]) or TIME.search(window[len(text):len(text) + 90])
                            if not t:
                                continue
                            rec = {"inductee_id": pid, "inductee": names[pid], "paper": name, "date": day.isoformat(), "race_year": year,
                                   "page": p["n"], "url": page_url(iss, p["pid"]), "time": f"{t.group(1)}:{t.group(2)}:{t.group(3)}",
                                   "line": text, "x": x, "y": y}
                            if add_find(found, rec):
                                log(f"    FOUND {names[pid]} {rec['time']} | {text}")
                    found_f.write_text(json.dumps(found, ensure_ascii=False, indent=0), encoding="utf-8")
    log(f"done: {len(found)} finds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
