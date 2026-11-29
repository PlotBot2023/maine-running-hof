"""Boston Marathon results in the Maine magazines (1978 to 1997): find the pages, then load what the reading pass found.

    python -m mrhof.boston_mags pages        write data/boston_pages.json: the pages that print Boston finishers
    python -m mrhof.boston_mags load DIR     read DIR/boston_N.json (the reviewed reading pass), match inductees,
                                             write data/boston_mags.json and upsert mrhof.boston_result

A page counts when it names the Boston Marathon and prints at least eight clock times over two hours (marathon times).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from mrhof.paths import DATA, RAW_ARCHIVE, TEXT

# the scans print a marathon time whole (2:59:39) or split by the text layer (2:59 39, 2:59.39)
MARATHON_TIME = re.compile(r"\b[2-6]:[0-5]\d[:. ]\s?[0-5]\d\b")


def pages() -> int:
    lst = json.loads((RAW_ARCHIVE / "listing.json").read_text(encoding="utf-8"))
    by_art = {}
    for col, items in lst["collections"].items():
        for it in items:
            m = re.search(r"article=(\d+)", it.get("pdf_url") or "")
            if m:
                by_art[m.group(1)] = {**it, "collection": col}
    out = []
    for f in sorted(TEXT.glob("mag_*.txt")):
        art = f.stem.split("_", 1)[1]
        it = by_art.get(art, {})
        for pno, text in enumerate(f.read_text(encoding="utf-8").split("\f"), 1):
            if not re.search(r"(?i)boston", text):
                continue
            n = len(MARATHON_TIME.findall(text))
            # the list's heading may sit on the page before; keep a page that names Boston at all and prints marathon times
            if n >= 8:
                out.append({"article": art, "page": pno, "issue": it.get("title", ""), "year": it.get("year"), "item_url": it.get("item_url", ""),
                            "times": n, "file": str(f)})
    (DATA / "boston_pages.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"pages with Boston results: {len(out)} in {len({p['article'] for p in out})} issues")
    return 0


def load(src: str) -> int:
    from mrhof.match import canon
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    people = ind["people"] + [dict(x, page_id=900000 + k) for k, x in enumerate(ind.get("announced_2026", []), 1)]
    keys = {}
    for p in people:
        if p["kind"] not in ("person", "pair"):
            continue
        for n in (re.split(r"\s+(?:and|&)\s+", p["name"]) if p["kind"] == "pair" else [p["name"]]):
            n = re.sub(r"\(.*?\)|\"[^\"]*\"", "", n).strip()
            keys.setdefault(canon(n), []).append((p["page_id"], n))
    rows = []
    for f in sorted(Path(src).glob("boston_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for r in d.get("rows", []):
            if r.get("verified") is False:
                continue
            k = canon(r.get("name") or "")
            for pid, n in keys.get(k, []):
                rows.append({**r, "inductee_id": pid, "inductee": n, "source": "Maine running magazine", "grounds": ["name", "Maine finishers list"]})
    (DATA / "boston_mags.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"inductee finishes found in the magazines' Boston lists: {len(rows)}, inductees {len({r['inductee_id'] for r in rows})}")
    return 0


if __name__ == "__main__":
    sys.exit(pages() if sys.argv[1:2] == ["pages"] else load(sys.argv[2]))
