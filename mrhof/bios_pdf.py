"""The Biographies through 2006 PDF (Ed Rice, 2021; Digital Maine item 21): a second bio for every inductee to 2006.

Each inductee starts a page: the page number, the name, a one-line tagline ("Against All Odds", "The Heavenly Twins"),
then the story over one or more pages. The name is matched to the inductee list (rapidfuzz, 85 or better); the tagline
becomes the card's eyebrow.

    python -m mrhof.bios_pdf        writes data/bios_2006.json
"""

from __future__ import annotations

import json
import re
import sys

import fitz
from rapidfuzz import fuzz, process

from mrhof.paths import DATA, RAW_ARCHIVE

SOURCE = "Maine Running Hall of Fame Biographies: Through the Class of 2006, edited by Ed Rice (Prince Memorial Library, 2021), Digital Maine item 21"


def find_pdf():
    hits = list((RAW_ARCHIVE / "maine_running_hall_of_fame").glob("*Biographies*.pdf"))
    if not hits:
        raise SystemExit("the bios PDF is not in the archive cache; run python -m mrhof.archive first")
    return hits[0]


def main(argv=None) -> int:
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    names = {}
    for p in ind["people"]:
        key = re.sub(r"\s*\(.*?\)|\"[^\"]*\"", "", p["name"]).strip()
        names[key] = p["page_id"]
        for part in re.split(r"\s+(?:and|&)\s+", key):
            names.setdefault(part.strip(), p["page_id"])
    doc = fitz.open(find_pdf())
    sections: list[dict] = []
    cur = None
    for i in range(len(doc)):
        lines = [ln.strip() for ln in doc[i].get_text("text").split("\n") if ln.strip()]
        if len(lines) >= 3 and re.fullmatch(r"\d{1,3}", lines[0]):
            cand = lines[1]
            match = process.extractOne(cand, list(names), scorer=fuzz.token_sort_ratio)
            if match and match[1] >= 85 and len(cand) < 60:
                cur = {"name_in_pdf": cand, "matched": match[0], "inductee_id": names[match[0]], "score": match[1],
                       "tagline": lines[2] if not re.search(r"[.]\s", lines[2]) and len(lines[2]) < 80 else "",
                       "page_from": i + 1, "page_to": i + 1, "text": "\n".join(lines[3:] if cur is None or True else lines)}
                sections.append(cur)
                continue
        if cur is not None:
            body = lines[1:] if lines and re.fullmatch(r"\d{1,3}", lines[0]) else lines
            cur["text"] += "\n" + "\n".join(body)
            cur["page_to"] = i + 1
    out = {"source": SOURCE, "pages": len(doc), "sections": sections}
    (DATA / "bios_2006.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    matched = {s["inductee_id"] for s in sections}
    print(f"sections {len(sections)}, inductees matched {len(matched)}; taglines {sum(1 for s in sections if s['tagline'])}")
    for s in sections[:6]:
        print(f"  p{s['page_from']}-{s['page_to']} {s['name_in_pdf']} -> {s['matched']} ({s['score']}) | {s['tagline']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
