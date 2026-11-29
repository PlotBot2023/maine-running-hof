"""The Hall of Fame's own site, mainerunninghof.wordpress.com, read through the WordPress.com REST API.

The site is a tree of pages: a year page for each class (1989 ... 2024) and, under it, one page per inductee (a
person, a pair, a team or a race). The About page names the founder, every chair with their years, and every board
member. The posts carry the announcement of each class, the class of 2026 included, which has no pages yet.

    python -m mrhof.site            fetch (cached), parse, write data/inductees.json and data/site_people.json
    python -m mrhof.site --refetch  fetch again

Everything the API answers is kept as it came (RAW_SITE), so a parse can be redone without the network.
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
from pathlib import Path

import requests

from mrhof.paths import DATA, PHOTOS, RAW_SITE, USER_AGENT, ensure_dirs

SITE = "mainerunninghof.wordpress.com"
API = f"https://public-api.wordpress.com/wp/v2/sites/{SITE}"
FIELDS = "id,slug,link,title,parent,date,modified,content,excerpt,featured_media"

RACE_WORDS = re.compile(r"\b(race|5k|10k|marathon|half|classic|trot|miler|mile|run|relay|festival|rover)\b", re.I)
TEAM_WORDS = re.compile(r"\bteam\b", re.I)
TRAILING_YEAR = re.compile(r"\s+(19|20)\d{2}\s*$")
TIME_RE = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\b")


def _get(url: str, params: dict | None = None, tries: int = 4) -> requests.Response:
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=60)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"{r.status_code} {url}")
        except requests.RequestException as e:  # noqa: PERF203
            last = e
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"could not fetch {url}: {last}")


def fetch(refetch: bool = False) -> dict:
    """Every page, post and media item, as the API answers, cached one JSON file per call."""
    ensure_dirs()
    out = {"pages": [], "posts": [], "media": [], "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    for kind in ("pages", "posts", "media"):
        page = 1
        while True:
            f = RAW_SITE / f"{kind}_{page:02d}.json"
            if f.exists() and not refetch:
                items = json.loads(f.read_text(encoding="utf-8"))
            else:
                fields = FIELDS if kind != "media" else "id,date,slug,title,source_url,alt_text,caption,media_details,post"
                try:
                    r = _get(f"{API}/{kind}", {"per_page": 100, "page": page, "_fields": fields})
                    items = r.json()
                except RuntimeError as e:
                    # the media library answers 401 on this site (checked 2026-11-29): the photos are read from the pages instead
                    if kind != "media":
                        raise
                    print(f"media listing not available: {e}")
                    items = []
                if not isinstance(items, list):
                    items = []
                f.write_text(json.dumps(items, ensure_ascii=False, indent=0), encoding="utf-8")
            out[kind].extend(items)
            if len(items) < 100:
                break
            page += 1
    manifest = RAW_SITE / "manifest.json"
    manifest.write_text(json.dumps({"fetched": out["fetched"], "pages": len(out["pages"]), "posts": len(out["posts"]),
                                    "media": len(out["media"])}, indent=1), encoding="utf-8")
    return out


# ── text ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def text_of(rendered: str) -> str:
    """Plain text of a rendered WordPress block: paragraphs kept, tags gone, entities decoded, odd spaces fixed."""
    h = re.sub(r"(?s)<(script|style).*?</\1>", "", rendered)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</div>|</li>|</figcaption>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h))
    t = t.replace("\xa0", " ").replace(" ", " ")
    t = re.sub(r"[ \t]+", " ", t)
    # the site's bios wrap mid-sentence with a blank line between: join a line to the next when it does not end a sentence
    lines = [ln.strip() for ln in t.split("\n")]
    joined: list[str] = []
    for ln in lines:
        if not ln:
            if joined and joined[-1] != "":
                joined.append("")
            continue
        if joined and joined[-1] == "" and len(joined) > 1 and joined[-2] and not re.search(r"[.!?:\"”’)]$", joined[-2]) \
                and ln[:1].islower():
            joined.pop()
            joined[-1] = joined[-1] + " " + ln
        elif joined and joined[-1] == "" and len(joined) > 1 and joined[-2] and not re.search(r"[.!?:\"”’)]$", joined[-2]) \
                and not re.match(r"^(Personal|PR|Career|Awards|Highlights|Records|Notable|\d|•|-)", ln):
            joined.pop()
            joined[-1] = joined[-1] + " " + ln
        else:
            joined.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(joined)).strip()


def clean_title(t: str) -> str:
    t = html.unescape(t).replace("\xa0", " ").replace(" ", " ")
    t = re.sub(r"\s+", " ", t).strip()
    t = TRAILING_YEAR.sub("", t)
    t = t.replace("“", '"').replace("”", '"').replace("’", "'")
    return t.strip()


def kind_of(title: str) -> str:
    if TEAM_WORDS.search(title):
        return "team"
    if re.search(r"^[A-Z][\w.'\-]+(?: [A-Z][\w.'\-]+)* (and|&) [A-Z][\w.'\-]+(?: [A-Z][\w.'\-]+)*$", title) \
            and not RACE_WORDS.search(title):
        return "pair"
    if RACE_WORDS.search(title):
        return "race"
    return "person"


def photos_of(rendered: str) -> list[dict]:
    """Every image in a page's content with its full-size URL, its caption when it sits in a figure, and its alt."""
    out = []
    for m in re.finditer(r"(?s)<figure[^>]*>(.*?)</figure>|<img[^>]+>", rendered):
        block = m.group(0)
        img = re.search(r"<img[^>]+>", block)
        if not img:
            continue
        src = re.search(r'src="([^"]+)"', img.group(0))
        if not src:
            continue
        url = html.unescape(src.group(1))
        full = re.sub(r"\?.*$", "", url)
        alt = re.search(r'alt="([^"]*)"', img.group(0))
        cap = re.search(r"(?s)<figcaption[^>]*>(.*?)</figcaption>", block)
        out.append({
            "url": full, "as_served": url,
            "alt": html.unescape(alt.group(1)) if alt else "",
            "caption": text_of(cap.group(1)) if cap else "",
        })
    seen, uniq = set(), []
    for p in out:
        if p["url"] not in seen:
            seen.add(p["url"])
            uniq.append(p)
    return uniq


def download_photos(people: list[dict]) -> int:
    """Each photo once, into PHOTOS, named by its URL's hash; the record keeps the local file name."""
    n = 0
    for p in people:
        for ph in p.get("photos", []):
            name = hashlib.sha1(ph["url"].encode()).hexdigest()[:16] + Path(ph["url"]).suffix.lower()[:5]
            dest = PHOTOS / name
            ph["file"] = name
            if dest.exists():
                continue
            try:
                r = _get(ph["url"])
                dest.write_bytes(r.content)
                n += 1
            except RuntimeError:
                ph["file"] = ""
    return n


# ── the About page: founder, chairs, board ───────────────────────────────────────────────────────────────────────

CHAIR_RE = re.compile(r"^(?P<name>[A-Z][^,]+?),\s*(?P<founder>Founder,\s*)?Chair\s*\((?P<years>[^)]*)\)", re.I)


def lines_of(rendered: str) -> str:
    """The lines of a rendered block, one per br, p, li or cell, never joined (the About page's board list)."""
    h = re.sub(r"(?s)<(script|style).*?</\1>", "", rendered)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</div>|</li>|</td>|</tr>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ")
    return "\n".join(ln.strip() for ln in t.split("\n"))


def board_of(about_text: str) -> list[dict]:
    """The roles the About page lists: founder, chairs with years, board members (a star marks the current board)."""
    roles: list[dict] = []
    started = False
    for ln in about_text.split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        if re.search(r"served on the Board", ln):
            started = True
            continue
        if not started:
            continue
        m = CHAIR_RE.match(ln)
        if m:
            name = m.group("name").strip()
            if m.group("founder"):
                roles.append({"name": name, "role": "founder", "years": "1987 to 1988 (the idea and the first meetings)", "current": False})
            spans = [s.strip() for s in re.split(r"[;,]", m.group("years")) if s.strip()]
            for s in spans:
                roles.append({"name": name, "role": "chair", "years": re.sub(r"\s*[–-]\s*", " to ", s), "current": "present" in s})
            roles.append({"name": name, "role": "board", "years": "", "current": "present" in m.group("years")})
            continue
        m2 = re.match(r"^([A-Z][A-Za-z.'\- ]+?)(\*)?(?:\s*\(([^)]*)\))?$", ln)
        if m2 and len(ln) < 60:
            roles.append({"name": m2.group(1).strip(), "role": "board", "years": "", "current": bool(m2.group(2)),
                          "office": (m2.group(3) or "").strip()})
    return roles


# ── the inductee pages ───────────────────────────────────────────────────────────────────────────────────────────

def parse(raw: dict) -> dict:
    pages = raw["pages"]
    by_id = {p["id"]: p for p in pages}
    years = {p["id"]: int(clean_title(p["title"]["rendered"])) for p in pages
             if re.fullmatch(r"\d{4}", clean_title(p["title"]["rendered"]))}
    about = next((p for p in pages if p["slug"] == "about"), None)
    about_text = text_of(about["content"]["rendered"]) if about else ""
    roles = board_of(lines_of(about["content"]["rendered"])) if about else []

    people = []
    for p in pages:
        if p["parent"] not in years:
            continue
        title = clean_title(p["title"]["rendered"])
        body = text_of(p["content"]["rendered"])
        people.append({
            "page_id": p["id"],
            "slug": p["slug"],
            "url": p["link"],
            "name": title,
            "kind": kind_of(title),
            "class_year": years[p["parent"]],
            "page_date": p["date"][:10],
            "page_modified": p["modified"][:10],
            "bio": body,
            "bio_chars": len(body),
            "photos": photos_of(p["content"]["rendered"]),
            "times_in_bio": len(TIME_RE.findall(body)),
            "roles": [r for r in roles if _same_person(r["name"], title)],
        })
    people.sort(key=lambda x: (x["class_year"], x["kind"], x["name"]))

    # the class of 2026: announced in a post, no pages yet
    post26 = next((q for q in raw["posts"] if "2026" in q["title"]["rendered"] and "Induction" in q["title"]["rendered"]), None)
    announced = []
    if post26:
        t = text_of(post26["content"]["rendered"])
        for para in t.split("\n"):
            m = re.match(r"^([A-Z][A-Za-z'’\-]+(?: [A-Z][A-Za-z'’\-]+){1,2}) (is|has|was|devoted|ran|spent|began|led|founded|coached)\b", para)
            if m and len(para) > 120:
                announced.append({"name": m.group(1), "class_year": 2026, "kind": "person", "bio": para,
                                  "url": post26["link"], "source": "announcement post", "photos": [], "roles": []})
    return {
        "fetched": raw["fetched"],
        "classes": sorted(set(years.values())),
        "people": people,
        "announced_2026": announced,
        "roles": roles,
        "about": about_text,
        "posts": [{"date": q["date"][:10], "title": re.sub(r"\s+", " ", html.unescape(q["title"]["rendered"])).strip(), "url": q["link"],
                   "text": text_of(q["content"]["rendered"])} for q in raw["posts"]],
    }


def _same_person(role_name: str, title: str) -> bool:
    """Bob Payne matches 'Bob Payne'; Robin Emery matches 'Robin Emery-Rappa'; Carlton Mendell matches itself."""
    a = re.sub(r"[^a-z ]", "", role_name.lower()).split()
    b = re.sub(r"[^a-z ]", " ", title.lower()).split()
    if not a or not b:
        return False
    return a[0] == b[0] and a[-1] in b


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refetch", action="store_true")
    ap.add_argument("--no-photos", action="store_true")
    a = ap.parse_args(argv)
    raw = fetch(refetch=a.refetch)
    parsed = parse(raw)
    if not a.no_photos:
        parsed["photos_downloaded"] = download_photos(parsed["people"])
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "inductees.json").write_text(json.dumps(parsed, ensure_ascii=False, indent=1), encoding="utf-8")
    people = parsed["people"]
    kinds = {}
    for p in people:
        kinds[p["kind"]] = kinds.get(p["kind"], 0) + 1
    print(f"pages {len(raw['pages'])}, posts {len(raw['posts'])}, classes {len(parsed['classes'])}, "
          f"inductee pages {len(people)} {kinds}, with photos {sum(1 for p in people if p['photos'])}, "
          f"announced 2026: {len(parsed['announced_2026'])}, roles {len(parsed['roles'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
