"""Match the inductees to their finishes in the Results Project volumes (1999 to 2015), by name.

A finisher row carries a name, an age, a sex and a town; an inductee has a name, a birth year when the bio gives one,
and a hometown. The match is the name key (letters only, first then last) with the nickname table applied (Bob and
Robert, Mike and Michael), kept when the age, if both sides have one, fits the birth year within two years, and when
the row's town is the inductee's hometown or no town is known on either side. Every match keeps its grounds.

    python -m mrhof.match            reads Postgres, writes data/inductee_results.json and mrhof.bio_fact rows of type "result" (reader "volumes")
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict

import psycopg2.extras as pgx

from mrhof import db
from mrhof.load import name_key
from mrhof.paths import DATA

NICKNAMES = {
    "bob": "robert", "rob": "robert", "robbie": "robert", "bobby": "robert", "mike": "michael", "bill": "william", "will": "william",
    "billy": "william", "jim": "james", "jimmy": "james", "dick": "richard", "rick": "richard", "rich": "richard", "ricky": "richard",
    "tom": "thomas", "tommy": "thomas", "steve": "stephen", "ed": "edward", "eddie": "edward", "ted": "edward", "dan": "daniel",
    "danny": "daniel", "dave": "david", "andy": "andrew", "drew": "andrew", "joe": "joseph", "joey": "joseph", "ken": "kenneth",
    "kenny": "kenneth", "larry": "lawrence", "jerry": "gerald", "gerry": "gerald", "ron": "ronald", "ronnie": "ronald", "don": "donald",
    "chuck": "charles", "charlie": "charles", "pete": "peter", "phil": "philip", "fred": "frederick", "sam": "samuel", "stu": "stuart",
    "ray": "raymond", "ric": "richard", "pat": "patrick", "patty": "patricia", "kelly": "kelly", "polly": "pauline", "deke": "william",
    "greg": "gregory", "jeff": "jeffrey", "matt": "matthew", "tim": "timothy", "chris": "christopher", "nick": "nicholas",
    "al": "albert", "walt": "walter", "ben": "benjamin", "jon": "jonathan", "jack": "john", "hank": "henry", "harry": "harold",
    "gene": "eugene", "bruce": "bruce", "skip": "skip", "rock": "rock", "oj": "oj", "red": "red", "liz": "elizabeth",
    "beth": "elizabeth", "kathy": "katherine", "kate": "katherine", "sue": "susan", "susie": "susan", "peg": "margaret",
    "peggy": "margaret", "marge": "marjorie", "chris": "christine", "robin": "robin", "sheri": "sheri", "faye": "faye",
}


def canon(name: str) -> tuple[str, str]:
    """(first, last) in canonical lower-case letters, the nickname folded to the formal name."""
    k = name_key(name)
    parts = [p for p in k.split() if p not in ("sr", "jr", "ii", "iii", "iv")]      # "Robert Payne Sr" is Robert Payne
    if not parts:
        return "", ""
    first, last = parts[0], parts[-1]
    return NICKNAMES.get(first, first), last


def inductee_names(cur) -> list[dict]:
    cur.execute("SELECT inductee_id, name, kind, class_year, bio FROM mrhof.inductee WHERE kind IN ('person','pair')")
    out = []
    for iid, name, kind, year, bio in cur.fetchall():
        names = re.split(r"\s+(?:and|&)\s+", name) if kind == "pair" else [name]
        for n in names:
            n = re.sub(r"\(.*?\)|\".*?\"", "", n).strip()                 # drop a quoted nickname: Pauline ("Polly") Kenniston
            first, last = canon(n)
            if not last:
                continue
            hyph = last.split("-") if "-" in name_key(n) else []
            m = re.search(r"\bborn\b[^.]{0,40}?\b((?:18|19)\d{2})\b", bio or "")
            m2 = re.search(r"\b(?:of|from|in)\s+([A-Z][a-z]+(?: [A-Z][a-z]+)?),\s*(?:Maine|ME)\b", bio or "")
            out.append({"inductee_id": iid, "name": n, "first": first, "last": last, "alt_last": hyph,
                        "birth_year": int(m.group(1)) if m else None, "hometown": m2.group(1) if m2 else ""})
    return out


def main(argv=None) -> int:
    conn = db.connect()
    cur = conn.cursor()
    people = inductee_names(cur)
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for p in people:
        by_key[(p["first"], p["last"])].append(p)
        for al in p["alt_last"]:
            by_key[(p["first"], al)].append(p)
    cur.execute("""SELECT r.result_id, r.race_id, r.volume_year, r.name, r.name_key, r.age, r.sex, r.city, r.state, r.time_s, r.place,
                          c.name, c.race_date, c.distance_text, c.distance_km, c.town, c.state
                   FROM mrhof.race_result r JOIN mrhof.race c ON c.race_id = r.race_id
                   WHERE c.method IS DISTINCT FROM 'magazine'""")      # the magazines' rows are matched by mrhof.magazine_load
    matches: dict[int, list[dict]] = defaultdict(list)
    n_rows = 0
    for row in cur:
        n_rows += 1
        first, last = canon(row[3])
        cands = by_key.get((first, last))
        if not cands:
            continue
        for p in cands:
            grounds = ["name"]
            year = int(row[12].year) if row[12] else row[2]
            if p["birth_year"] and row[5]:
                if abs((year - p["birth_year"]) - row[5]) > 2:
                    continue
                grounds.append("age fits birth year")
            if p["hometown"] and row[7]:
                if name_key(p["hometown"]) == name_key(row[7]):
                    grounds.append("hometown")
                elif row[8] and row[8] != "ME":
                    continue
            matches[p["inductee_id"]].append({
                "result_id": row[0], "race_id": row[1], "volume_year": row[2], "name_as_printed": row[3], "age": row[5], "sex": row[6],
                "city": row[7], "state": row[8], "time_s": row[9], "place": row[10], "race": row[11],
                "race_date": row[12].isoformat() if row[12] else None, "distance_text": row[13],
                "distance_km": float(row[14]) if row[14] is not None else None, "race_town": row[15], "grounds": grounds,
                "inductee": p["name"],
            })
    out = {"rows_scanned": n_rows, "inductees_matched": len(matches), "matches": matches}
    (DATA / "inductee_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    facts = []
    for iid, ms in matches.items():
        for m in ms:
            facts.append((iid, "result", f"{m['time_s']}", json.dumps({"time_s": m["time_s"], "distance_text": m["distance_text"],
                          "distance_km": m["distance_km"], "year": int(m["race_date"][:4]) if m["race_date"] else m["volume_year"],
                          "event": m["race"], "place": m["place"], "age": m["age"], "city": m["city"], "race_id": m["race_id"],
                          "result_id": m["result_id"], "grounds": m["grounds"]}),
                          f"{m['name_as_printed']} in {m['race']} ({m['race_date'] or m['volume_year']})", "volumes", "match-2026-11-29.1",
                          0.9 if len(m["grounds"]) > 1 else 0.6))
    if facts:
        pgx.execute_values(cur, """INSERT INTO mrhof.bio_fact (inductee_id, fact_type, value, detail, sentence, reader, reader_version, confidence)
                                   VALUES %s ON CONFLICT DO NOTHING""", facts, page_size=1000)
        conn.commit()
    print(f"rows scanned {n_rows}; inductees with finishes {len(matches)}; finishes {sum(len(v) for v in matches.values())}")
    for iid, ms in sorted(matches.items(), key=lambda kv: -len(kv[1]))[:12]:
        print(f"  {ms[0]['inductee']}: {len(ms)} finishes, {min(m['volume_year'] for m in ms)} to {max(m['volume_year'] for m in ms)}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
