"""The B.A.A.'s historical Boston Marathon results, 1897 to 2000 (the owner's yes, 2026-11-29: "Yes, download it").

Source: https://www.baa.org/wp-content/uploads/docs/2025-06/BostonMarathonHistoricalResults.pdf, linked from
baa.org/races/boston-marathon/results ("1897-2000 Results"): every finisher with year, sex, time, first and last name and
residence (a state or a country). The file and the full parsed list stay on this PC (%LOCALAPPDATA%), because the
repository is public; only the inductees' own rows and counts by year go into the project.

Parsing reads words by their column position on the page (year, sex, time, first name, last name, residence), so a
missing first name never shifts the other columns. Matching an inductee: the same last name and the same first name or
nickname (mrhof.match.canon), a residence of Maine or a state the inductee lived in, and a year between their twelfth
birthday and their death or 2000. Several rows that fit one inductee in one year are all kept and marked not confident.

    python -m mrhof.baa_historical          parse (once), match, write data/boston_hist.json and data/boston_maine_by_year.json
"""

from __future__ import annotations

import collections
import csv
import gzip
import json
import os
import re
import sys
from pathlib import Path

from mrhof.paths import DATA

DIR = Path(os.environ.get("LOCALAPPDATA", ".")) / "SportsAnalytics" / "mrhof" / "baa_historical"
PDF = DIR / "BostonMarathonHistoricalResults.pdf"
ROWS = DIR / "boston_1897_2000.csv.gz"
URL = "https://www.baa.org/wp-content/uploads/docs/2025-06/BostonMarathonHistoricalResults.pdf"
SOURCE = "B.A.A. Boston Marathon historical results, 1897 to 2000"
COLS = [(0, 100, "year"), (100, 160, "sex"), (160, 215, "time"), (215, 330, "first"), (330, 440, "last"), (440, 10_000, "residence")]
STATES = {"ME": "Maine", "NH": "New Hampshire", "MA": "Massachusetts", "VT": "Vermont", "CT": "Connecticut", "RI": "Rhode Island",
          "NY": "New York", "CO": "Colorado", "CA": "California", "FL": "Florida", "OR": "Oregon"}


def secs(t: str) -> int | None:
    m = re.fullmatch(r"(\d+):(\d\d):(\d\d)", t or "")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None


def parse() -> list[dict]:
    if ROWS.exists():
        with gzip.open(ROWS, "rt", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    import fitz
    doc = fitz.open(PDF)
    out = []
    for pno in range(doc.page_count):
        lines = collections.defaultdict(lambda: collections.defaultdict(list))
        for x0, y0, x1, y1, w, *_ in doc[pno].get_text("words"):
            col = next(name for lo, hi, name in COLS if lo <= x0 < hi)
            lines[round(y0)][col].append(w)
        for y in sorted(lines):
            r = {k: " ".join(v) for k, v in lines[y].items()}
            if not re.fullmatch(r"(18|19|20)\d\d", r.get("year", "")):
                continue                                      # the header row and anything that is not a finisher
            out.append({"year": r["year"], "sex": r.get("sex", ""), "time": r.get("time", ""), "first": r.get("first", ""),
                        "last": r.get("last", ""), "residence": r.get("residence", ""), "page": pno + 1})
    with gzip.open(ROWS, "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    return out


def main(argv=None) -> int:
    from mrhof import db
    from mrhof.match import canon, inductee_names
    rows = parse()
    for r in rows:                                    # a few years print a state code ("ME", "Me"): read it as the state
        code = r["residence"].strip(" .")
        r["residence"] = STATES.get(code.upper(), r["residence"]) if len(code) == 2 else r["residence"]
    print(f"parsed {len(rows):,} finishers, {rows[0]['year']} to {rows[-1]['year']}")
    by_year = collections.Counter(int(r["year"]) for r in rows)
    maine = collections.Counter(int(r["year"]) for r in rows if r["residence"].strip().lower() == "maine")
    (DATA / "boston_maine_by_year.json").write_text(json.dumps(
        {"source": SOURCE, "url": URL, "years": {y: {"finishers": by_year[y], "maine": maine.get(y, 0)} for y in sorted(by_year)}},
        indent=0), encoding="utf-8")
    conn = db.connect()
    cur = conn.cursor()
    people = inductee_names(cur)
    cards = {c["name"]: c for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]}
    idx = collections.defaultdict(list)
    for i, r in enumerate(rows):
        f, l = canon(f"{r['first']} {r['last']}")
        idx[l].append((f, i))
    found = []
    for p in people:
        card = cards.get(p["name"]) or {}
        states = {"Maine"} | {STATES.get(x.get("state"), x.get("state")) for x in card.get("places") or [] if x.get("state")}
        ages = collections.Counter(x["year"] - x["age"] for x in card.get("results") or [] if x.get("year") and x.get("age"))
        born = card.get("born_year") or p.get("birth_year") or (ages.most_common(1)[0][0] if ages else None)
        died = card.get("died_year")
        lo, hi = (born + 12 if born else 1897), min(2000, died or 2000)
        # a hyphenated name matches on each part too: "Joan Benoit" is Joan Benoit-Samuelson
        parts = [canon(x)[1] for x in re.split(r"[-\s]+", re.sub(r"\(.*?\)|\".*?\"", "", p["name"]).strip())[1:] if x]
        lasts = list(dict.fromkeys([p["last"]] + list(p.get("alt_last") or []) + parts))
        best = next((b["time_s"] for d, b in (card.get("best") or {}).items()
                     if d == "Marathon" and (b.get("source") or "").startswith("bio")), None)
        hits = []
        for last in lasts:
            for f, i in idx.get(last, []):
                r = rows[i]
                if f != p["first"] and not (len(p["first"]) == 1 and f.startswith(p["first"])):
                    continue
                if not (lo <= int(r["year"]) <= hi):
                    continue
                t = secs(r["time"])
                if r["residence"] in states:
                    r = dict(r, why=f"residence {r['residence']}")
                elif (best and t and t <= best * 1.15 and not re.search(r"\bJr\b", f"{r['first']} {r['last']}")
                      and born and int(r["year"]) - born <= 40
                      and sum(1 for g, j in idx.get(last, []) if g == f and rows[j]["year"] == r["year"]) == 1):
                    # another state, but the only runner of that name that year and a time near the bio's marathon best
                    r = dict(r, why=f"residence {r['residence']}, the only {r['first']} {r['last']} that year, time near the bio's best")
                else:
                    continue
                hits.append(r)
        per_year = collections.Counter(r["year"] for r in hits)
        # middle initials: when one inductee's rows show different ones, the odd ones out are not sure (a father and son)
        mids = collections.Counter(m.group(1) for r in hits if (m := re.match(r"\S+\s+([A-Z])\b", r["first"])))
        main_mid = mids.most_common(1)[0][0] if mids else None
        for r in hits:
            m = re.match(r"\S+\s+([A-Z])\b", r["first"])
            other_mid = bool(main_mid and m and m.group(1) != main_mid) or bool(re.search(r"\bJr\b", r["first"]) and main_mid)
            grounds = ["name", r["why"], f"year {r['year']} fits"] + (["birth year"] if born else []) + \
                      (["another middle initial or Jr: maybe another runner"] if other_mid else [])
            found.append({"inductee_id": p["inductee_id"], "name": p["name"], "race_year": int(r["year"]),
                          "name_printed": f"{r['first']} {r['last']}".strip(), "sex": r["sex"], "state": r["residence"],
                          "official_s": secs(r["time"]), "time": r["time"], "source": SOURCE, "source_url": URL, "page": int(r["page"]),
                          "line": f"{r['year']} {r['sex']} {r['time']} {r['first']} {r['last']} {r['residence']}",
                          "grounds": grounds, "likely": "only" in r["why"],
                          "confident": per_year[r["year"]] == 1 and secs(r["time"]) is not None and not other_mid and "only" not in r["why"]})
    conn.close()
    (DATA / "boston_hist.json").write_text(json.dumps(found, ensure_ascii=False, indent=0), encoding="utf-8")
    conf = [r for r in found if r["confident"]]
    print(f"inductee rows {len(found)}, confident {len(conf)}, inductees {len({r['inductee_id'] for r in conf})}")
    for n, c in collections.Counter(r["name"] for r in conf).most_common(12):
        print(f"  {n}: {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
