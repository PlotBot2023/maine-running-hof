"""Boston Marathon finishes of every inductee (the owner, 2026-11-29: "we need his and any runners times and records
the Boston Marathon").

Two sources, both kept:
- the Boston Athletic Association's results archive (registration.baa.org/cfm_Archive), which covers 2001 to 2019:
  searched for each inductee by last name and each form of the first name (Bob and Robert), every row kept with the
  grounds for the match (state Maine, age fitting the birth year, the town);
- before 2001, the Maine magazines' lists of Maine finishers at Boston (mrhof.boston_mags, a reviewed reading pass);
- and the bios' own Boston times (mrhof.bio_fact, event Boston Marathon).

    python -m mrhof.boston            search the archive, write data/boston_baa.json, upsert mrhof.boston_result
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

import requests

from mrhof.match import NICKNAMES
from mrhof.paths import DATA, RAW_SITE, USER_AGENT

BASE = "https://registration.baa.org/cfm_Archive/iframe_ArchiveSearch.cfm"
CACHE = RAW_SITE.parent / "boston"


def first_forms(first: str) -> list[str]:
    f = first.lower()
    formal = NICKNAMES.get(f, f)
    forms = {f, formal} | {n for n, v in NICKNAMES.items() if v == formal}
    return sorted({x[:1].upper() + x[1:] for x in forms if len(x) >= 2})


def parse(page: str) -> list[dict]:
    rows = []
    for m in re.finditer(r'<tr class="tr_header">(.*?)</tr>\s*(?:<tr>\s*<td colspan="9">(.*?)</td>\s*</tr>)?', page, re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)]
        if len(cells) < 8 or not cells[0].isdigit():
            continue
        detail = html.unescape(re.sub(r"<[^>]+>", " ", m.group(2) or ""))
        detail = re.sub(r"\s+", " ", detail)
        places = re.findall(r"(\d+)\s*/\s*(\d+)", detail)
        times = re.findall(r"\b(\d{1,2}:\d{2}:\d{2})\b", detail)
        def secs(t):
            h, mi, s = (int(x) for x in t.split(":"))
            return h * 3600 + mi * 60 + s
        rows.append({
            "year": int(cells[0]), "bib": cells[1], "name": cells[2], "age": int(cells[3]) if cells[3].isdigit() else None,
            "sex": cells[4], "city": cells[5], "state": cells[6], "country": cells[7],
            "overall": places[0] if len(places) > 0 else None, "gender": places[1] if len(places) > 1 else None,
            "division": places[2] if len(places) > 2 else None,
            "official_s": secs(times[0]) if times else None, "net_s": secs(times[1]) if len(times) > 1 else None,
            "raw": detail[:400],
        })
    return rows


def search(sess: requests.Session, last: str, first: str) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"[^A-Za-z]", "_", f"{last}_{first}")
    f = CACHE / f"{key}.html"
    if f.exists():
        return parse(f.read_text(encoding="utf-8", errors="replace"))
    entry = sess.get(BASE, timeout=60).text
    snap = re.search(r"mode=results&RequestTimeout=600&snap=(\d+)", entry)
    url = f"{BASE}?mode=results&RequestTimeout=600&snap={snap.group(1) if snap else ''}&"
    data = {"SortOrder": "ByName", "RaceYearLowID": "0", "RaceYearHighID": "0", "LastName": last, "FirstName": first, "City": "",
            "StateID": "0", "Zip": "", "CountryOfResidenceID": "0", "TimeLowHr": "", "TimeLowMin": "", "TimeHighHr": "",
            "TimeHighMin": "", "AgeLowID": "0", "AgeHighID": "0", "GenderID": "0", "BibNumber": ""}
    for k in range(3):
        r = sess.post(url, data=data, headers={"Referer": BASE}, timeout=120)
        if r.status_code == 200:
            f.write_text(r.text, encoding="utf-8")
            return parse(r.text)
        time.sleep(3 * (k + 1))
    return []


def main(argv=None) -> int:
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    people = ind["people"] + [dict(x, page_id=900000 + k) for k, x in enumerate(ind.get("announced_2026", []), 1)]
    cards = {c["page_id"]: c for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]}
    sess = requests.Session()
    sess.headers["User-Agent"] = USER_AGENT
    out = []
    for p in people:
        if p["kind"] not in ("person", "pair"):
            continue
        names = re.split(r"\s+(?:and|&)\s+", p["name"]) if p["kind"] == "pair" else [p["name"]]
        for n in names:
            n = re.sub(r"\(.*?\)|\"[^\"]*\"", "", n).strip()
            parts = n.split()
            if len(parts) < 2:
                continue
            first, last = parts[0], parts[-1]
            born = (cards.get(p["page_id"]) or {}).get("born_year")
            home = ((cards.get(p["page_id"]) or {}).get("hometown") or {}).get("town") or ""
            seen = set()
            for ff in first_forms(first):
                for row in search(sess, last, ff):
                    k = (row["year"], row["bib"])
                    if k in seen:
                        continue
                    seen.add(k)
                    grounds = ["name"]
                    if row["state"] == "ME":
                        grounds.append("Maine")
                    if born and row["age"] is not None and abs((row["year"] - born) - row["age"]) <= 1:
                        grounds.append("age fits birth year")
                    if home and row["city"].lower() == home.lower():
                        grounds.append("hometown")
                    confident = len(grounds) > 1
                    out.append({**row, "inductee_id": p["page_id"], "inductee": n, "grounds": grounds, "confident": confident,
                                "source": "B.A.A. results archive", "source_url": BASE})
                time.sleep(0.6)
    (DATA / "boston_baa.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    conf = [r for r in out if r["confident"]]
    print(f"archive rows {len(out)}, confident {len(conf)}, inductees with a confident Boston finish {len({r['inductee_id'] for r in conf})}")
    for r in sorted(conf, key=lambda r: r["official_s"] or 99999)[:10]:
        print(f"  {r['year']} {r['name']} {r['age']} {r['city']} {r['state']} {r['official_s']//3600}:{r['official_s']%3600//60:02d}:{r['official_s']%60:02d} {r['grounds']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
