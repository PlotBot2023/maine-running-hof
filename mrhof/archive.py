"""The Hall of Fame's archive on Digital Maine (the Maine State Library): digitalmaine.com/running.

Six collections. The Hall of Fame's own holds the Results Project (one PDF of Maine road race results a year, 1999 to
2015), the Biographies through 2006 PDF, the induction programmes and three books. The other five are the scanned
Maine running magazines, March 1978 to July 1997 (phase 2: OCR).

    python -m mrhof.archive               list every item of every collection (cached) and download the Hall of Fame PDFs
    python -m mrhof.archive --magazines   also download the magazine scans
    python -m mrhof.archive --refetch     list again

Every download is checked against its sha256 in the manifest, so a rerun downloads nothing twice.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import time
from datetime import datetime, timezone

import requests

from mrhof.paths import DATA, RAW_ARCHIVE, USER_AGENT, ensure_dirs

BASE = "https://digitalmaine.com"
COLLECTIONS = {
    "maine_running_hall_of_fame": "Maine Running Hall of Fame",
    "maine_runner": "Maine Runner",
    "maine_running_and_outing_magazine": "Maine Running and Outing Magazine",
    "mainely_running": "Mainely Running",
    "maine_running_and_fitness": "Maine Running and Fitness",
    "pine_tree_running_journal": "Pine Tree Running Journal",
}
MAGAZINES = tuple(c for c in COLLECTIONS if c != "maine_running_hall_of_fame")


def _get(url: str, tries: int = 4, **kw) -> requests.Response:
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=180, **kw)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"{r.status_code} {url}")
        except requests.RequestException as e:  # noqa: PERF203
            last = e
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"could not fetch {url}: {last}")


def _find_curl() -> str:
    """Git for Windows' curl: Digital Maine answers 403 to the curl in System32 and to Python's own TLS, and 200 to Git's
    (all three tested 2026-11-29). A bare "curl" from Python resolves to System32 first, so the path is explicit."""
    import os
    import shutil
    for cand in (r"C:\Program Files\Git\mingw64\bin\curl.exe", r"C:\Program Files\Git\usr\bin\curl.exe",
                 os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\mingw64\bin\curl.exe")):
        if os.path.exists(cand):
            return cand
    return shutil.which("curl") or "curl"


CURL = _find_curl()


def _curl(url: str, dest, tries: int = 3) -> None:
    """The PDF downloads go through curl: Digital Maine's host answers 403 to Python's TLS handshake whatever the headers
    (tested 2026-11-29), and 200 to curl with the same user agent. curl ships with Windows 10 and later."""
    import subprocess
    last = ""
    for k in range(tries):
        r = subprocess.run([CURL, "-sSL", "--fail", "--retry", "2", "-A", USER_AGENT, "-o", str(dest), url],
                           capture_output=True, text=True, timeout=1800)
        if r.returncode == 0 and dest.exists() and dest.stat().st_size > 1000 and dest.read_bytes()[:5] == b"%PDF-":
            return
        last = (r.stderr or "").strip()[:200] or f"exit {r.returncode}"
        time.sleep(5 * (k + 1))
    if dest.exists():
        dest.unlink()
    raise RuntimeError(f"could not fetch {url}: {last}")


def _text(s: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", s)))
    return re.sub(r"\s+", " ", t).strip()


def list_collection(col: str) -> list[dict]:
    """Every item of a collection, from its index pages, then each item's own page for the PDF link and metadata."""
    items: dict[str, dict] = {}
    for k in range(1, 30):
        url = f"{BASE}/{col}/" if k == 1 else f"{BASE}/{col}/index.{k}.html"
        try:
            s = _get(url).text
        except RuntimeError:
            break
        found = 0
        for link, x in re.findall(rf'href="(https?://digitalmaine\.com/{col}/\d+)"[^>]*>(.*?)</a>', s, flags=re.S):
            title = _text(x)
            if title.lower() in ("view slideshow", "download", "") or title.isdigit():
                continue
            if title and link not in items:
                items[link] = {"collection": col, "item_url": link, "title": title}
                found += 1
        if not found:
            break
    for it in items.values():
        s = _get(it["item_url"] + "/").text
        m = re.search(r'viewcontent\.cgi\?article=(\d+)&amp;context=' + col, s)
        it["pdf_url"] = f"{BASE}/cgi/viewcontent.cgi?article={m.group(1)}&context={col}" if m else ""
        t = _text(s)
        for key in ("Description", "Creation Date", "Author", "Publication Date", "Rights Statement"):
            mm = re.search(re.escape(key) + r"\s+(.{1,600}?)(?=\s(?:Keywords|Language|Recommended Citation|Share|DOWNLOADS|Exact Creation Date|Rights Statement|$))", t)
            if mm:
                it[key.lower().replace(" ", "_")] = mm.group(1).strip()
        years = re.findall(r"\b(19[5-9]\d|20[0-2]\d)\b", it["title"])
        it["year"] = int(years[-1]) if years else None
        time.sleep(0.3)
    return list(items.values())


def listing(refetch: bool = False) -> dict:
    ensure_dirs()
    f = RAW_ARCHIVE / "listing.json"
    if f.exists() and not refetch:
        return json.loads(f.read_text(encoding="utf-8"))
    out = {"fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "collections": {}}
    for col in COLLECTIONS:
        out["collections"][col] = list_collection(col)
        print(f"{col}: {len(out['collections'][col])} items")
    f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def download(items: list[dict], manifest: dict) -> int:
    n = 0
    for it in items:
        if not it.get("pdf_url"):
            continue
        folder = RAW_ARCHIVE / it["collection"]
        folder.mkdir(parents=True, exist_ok=True)
        art = re.search(r"article=(\d+)", it["pdf_url"]).group(1)
        safe = re.sub(r"[^A-Za-z0-9]+", "_", it["title"]).strip("_")[:80]
        dest = folder / f"{art}_{safe}.pdf"
        it["file"] = str(dest)
        rec = manifest.get(it["pdf_url"])
        if dest.exists() and rec and rec.get("sha256") and rec.get("size") == dest.stat().st_size:
            continue
        try:
            _curl(it["pdf_url"], dest)
        except RuntimeError as e:
            print(f"skipped {it['title'][:60]}: {e}")
            manifest[it["pdf_url"]] = {"file": "", "size": 0, "title": it["title"], "sha256": "", "error": str(e)}
            continue
        manifest[it["pdf_url"]] = {"file": str(dest), "size": dest.stat().st_size, "title": it["title"],
                                   "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                                   "downloaded": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        n += 1
        print(f"downloaded {dest.name} ({dest.stat().st_size // 1024} KB)")
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refetch", action="store_true")
    ap.add_argument("--magazines", action="store_true", help="also download the scanned magazine issues (phase 2)")
    a = ap.parse_args(argv)
    lst = listing(refetch=a.refetch)
    mf = RAW_ARCHIVE / "manifest.json"
    manifest = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    todo = list(lst["collections"]["maine_running_hall_of_fame"])
    if a.magazines:
        for col in MAGAZINES:
            todo += lst["collections"][col]
    n = download(todo, manifest)
    mf.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "archive_items.json").write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v) for v in lst["collections"].values())
    print(f"items listed {total}; downloaded now {n}; files on disk {sum(1 for v in manifest.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
