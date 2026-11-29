"""Load the magazines' printed results (mrhof.magazine_results) into Postgres and match the inductees to them (issue #4).

    python -m mrhof.magazine_results --load     every parsed issue into mrhof.race and mrhof.race_result (upsert)
    python -m mrhof.magazine_results --match    the inductees' finishes: mrhof.bio_fact rows (reader "magazines") and
                                                data/inductee_results_magazines.json, which the cards read

A magazine race sits beside the Results Project's races, never in place of them: method 'magazine', parser_version
'magazine-1', volume_year the race's own year, race_index 100000 + the issue's order * 1000 + the race's order in the
issue (so it never meets a volume's index). The issue's title, its Digital Maine page and its collection are kept on the
race row (columns added here); every finisher row keeps its printed line, its page and its column.

The match is the volumes' match (mrhof.match: the name key with nicknames folded, Sr and Jr dropped), checked by birth
year when both an age and a birth year are known, and by town when both are printed. A row whose name holds two
people ("Bruce Bryant/Jason Merrill") or a team member's line with no time of its own is not matched. A finish printed
twice (the same race in two issues) is matched once.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

import psycopg2.extras as pgx

from mrhof import db
from mrhof.load import code_commit, count, log, name_key
from mrhof.magazine_results import PARSER_VERSION, progress
from mrhof.paths import DATA

READER = "magazines"
READER_VERSION = "magazine-match-2"

RACE_COLUMNS = (("source_title", "TEXT"), ("source_url", "TEXT"), ("source_collection", "TEXT"), ("issue_date", "TEXT"),
                ("column_from", "INTEGER"), ("date_from", "TEXT"), ("heading_found", "BOOLEAN"))


def race_index(issue_order: int, race_order: int) -> int:
    return 100000 + issue_order * 1000 + race_order


def ensure_columns(cur) -> None:
    for col, typ in RACE_COLUMNS:
        cur.execute(f"ALTER TABLE mrhof.race ADD COLUMN IF NOT EXISTS {col} {typ}")
    cur.execute("ALTER TABLE mrhof.race_result ADD COLUMN IF NOT EXISTS column_no INTEGER")


def load(issues: list[dict]) -> None:
    conn = db.connect()
    try:
        db.ensure_schema(conn)
        cur = conn.cursor()
        ensure_columns(cur)
        conn.commit()
        before_r, before_x = count(cur, "mrhof.race"), count(cur, "mrhof.race_result")
        n_races = n_rows = 0
        for d in issues:
            iss = d["issue"]
            idate = iss.get("creation_date") or ""
            ids = {}
            for r in d["races"]:
                if r["race_order"] >= 1000:
                    raise ValueError(f"{iss['title']}: more than 999 races, race_index would meet the next issue's")
                cur.execute("""
                    INSERT INTO mrhof.race (volume_year, race_index, name, race_date, date_text, distance_text, distance_km, location,
                        town, state, timer, page_from, page_to, header, columns, method, n_rows, title_lines, parser_version,
                        source_title, source_url, source_collection, issue_date, column_from, date_from, heading_found)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (volume_year, race_index, parser_version) DO UPDATE SET name = EXCLUDED.name,
                        race_date = EXCLUDED.race_date, date_text = EXCLUDED.date_text, distance_text = EXCLUDED.distance_text,
                        distance_km = EXCLUDED.distance_km, location = EXCLUDED.location, town = EXCLUDED.town, state = EXCLUDED.state,
                        page_from = EXCLUDED.page_from, page_to = EXCLUDED.page_to, header = EXCLUDED.header, n_rows = EXCLUDED.n_rows,
                        title_lines = EXCLUDED.title_lines, source_title = EXCLUDED.source_title, source_url = EXCLUDED.source_url,
                        source_collection = EXCLUDED.source_collection, issue_date = EXCLUDED.issue_date,
                        column_from = EXCLUDED.column_from, date_from = EXCLUDED.date_from, heading_found = EXCLUDED.heading_found
                    RETURNING race_id""",
                            (r["year"], race_index(iss["issue_order"], r["race_order"]), r["name"][:300], r["date"] or None,
                             r["date_text"], r["distance_text"], r["distance_km"], r["town"], r["town"], "", "", r["page_from"],
                             r["page_to"], f"{iss['title']} | {iss['item_url']}", [], "magazine", r["n_rows"], r["title_lines"],
                             PARSER_VERSION, iss["title"], iss["item_url"], iss["collection"], idate, r.get("column_from"),
                             r.get("date_from", ""), r.get("heading_found")))
                ids[r["race_order"]] = (cur.fetchone()[0], r["year"])
            rows = []
            seen: dict[tuple, int] = {}
            for x in d["rows"]:
                rid, year = ids[x["race_order"]]
                key = (rid, x["page"], x["section"], x["raw_line"])
                dup = seen.get(key, 0)
                seen[key] = dup + 1
                rows.append((rid, year, x["page"], x["section"][:120], x["place"], x["name"][:200], name_key(x["name"]) or "?",
                             x["age"], x["sex"], (x["town"] or "")[:120], (x["state"] or "")[:2], None, None, x["time_s"], None, "",
                             (x.get("div") or "")[:60], "", (x.get("team") or "")[:120], x["raw_line"], "magazine", dup, x.get("column")))
            if rows:
                pgx.execute_values(cur, """
                    INSERT INTO mrhof.race_result (race_id, volume_year, page, section, place, name, name_key, age, sex, city, state,
                        gun_s, net_s, time_s, pace_s, divtot, div, bib, team, raw_line, method, dup_n, column_no) VALUES %s
                    ON CONFLICT (race_id, page, section, raw_line, dup_n) DO UPDATE SET place = EXCLUDED.place, name = EXCLUDED.name,
                        name_key = EXCLUDED.name_key, age = EXCLUDED.age, sex = EXCLUDED.sex, city = EXCLUDED.city, state = EXCLUDED.state,
                        time_s = EXCLUDED.time_s, div = EXCLUDED.div, team = EXCLUDED.team, method = EXCLUDED.method,
                        column_no = EXCLUDED.column_no""", rows, page_size=2000)
            n_races += len(d["races"])
            n_rows += len(rows)
            conn.commit()
        log(cur, "magazine results", before_x, count(cur, "mrhof.race_result"),
            f"{len(issues)} issues, races {before_r} to {count(cur, 'mrhof.race')}; parser {PARSER_VERSION}")
        conn.commit()
        cur.execute("SELECT count(*), sum(n_rows) FROM mrhof.race WHERE parser_version = %s", (PARSER_VERSION,))
        nr, nx = cur.fetchone()
        print(f"loaded {len(issues)} issues: races {n_races}, rows {n_rows}; in Postgres now {nr} magazine races, {nx} rows counted")
        progress(f"step 4a load: {len(issues)} issues, {n_races} races, {n_rows} rows upserted (commit {code_commit()})")
    finally:
        conn.close()


def candidates(name: str) -> list[str]:
    """The one runner a row names; a row naming two ("A/B", "A & B", "Smith,Jones,...") names none."""
    if re.search(r"/|&|\band\b|,.*,", name):
        return []
    return [name]


def birth_years() -> dict[int, tuple[int, str]]:
    """Each inductee's birth year for the age check: the cards' reviewed reading when it has one, otherwise the year the
    ages printed beside their matched finishes in the results volumes agree on (three or more, most within a year)."""
    out: dict[int, tuple[int, str]] = {}
    cards = DATA / "cards.json"
    if cards.exists():
        for c in json.loads(cards.read_text(encoding="utf-8")).get("cards", []):
            if c.get("born_year"):
                out[int(c["page_id"])] = (int(c["born_year"]), "the bio")
    vol = DATA / "inductee_results.json"
    if vol.exists():
        for iid, ms in json.loads(vol.read_text(encoding="utf-8")).get("matches", {}).items():
            if int(iid) in out:
                continue
            ys = sorted((int(m["race_date"][:4]) if m.get("race_date") else m["volume_year"]) - m["age"] for m in ms if m.get("age"))
            if len(ys) >= 3:
                mid = ys[len(ys) // 2]
                if sum(1 for y in ys if abs(y - mid) <= 1) >= 0.6 * len(ys):
                    out[int(iid)] = (mid, f"the ages printed in the results volumes ({len(ys)} finishes)")
    return out


def match() -> dict:
    from mrhof.match import canon, inductee_names
    conn = db.connect()
    cur = conn.cursor()
    people = inductee_names(cur)
    born = birth_years()
    for p in people:
        if not p["birth_year"] and p["inductee_id"] in born:
            p["birth_year"], p["birth_from"] = born[p["inductee_id"]]
        elif p["birth_year"]:
            p["birth_from"] = "the bio"
    by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for p in people:
        by_key[(p["first"], p["last"])].append(p)
        for al in p["alt_last"]:
            by_key[(p["first"], al)].append(p)
    cur.execute("""SELECT r.result_id, r.race_id, r.volume_year, r.name, r.age, r.sex, r.city, r.state, r.time_s, r.place, r.page,
                          r.raw_line, r.section, c.name, c.race_date, c.distance_text, c.distance_km, c.town, c.source_title,
                          c.source_url, c.date_from
                   FROM mrhof.race_result r JOIN mrhof.race c ON c.race_id = r.race_id
                   WHERE c.parser_version = %s AND r.time_s IS NOT NULL AND r.section <> 'team member'""", (PARSER_VERSION,))
    matches: dict[int, list[dict]] = defaultdict(list)
    held: list[dict] = []
    n_rows = 0
    seen: dict[int, set] = defaultdict(set)
    for row in cur:
        n_rows += 1
        (rid, race_id, year_v, name, age, sex, city, state, time_s, place, page, raw, section, race, rdate, dtext, dkm, rtown,
         issue, url, date_from) = row
        for nm in candidates(name):
            first, last = canon(nm)
            for p in by_key.get((first, last), []):
                grounds = ["name"]
                year = rdate.year if rdate else year_v
                if p["birth_year"] and age:
                    if abs((year - p["birth_year"]) - age) > 2:
                        continue
                    grounds.append("age fits birth year")
                if p["birth_year"] and not (p["birth_year"] + 6 <= year <= p["birth_year"] + 95):
                    held.append({"inductee_id": p["inductee_id"], "result_id": rid, "why": "the year does not fit the birth year",
                                 "line": raw, "issue": issue, "page": page})
                    continue
                if p["hometown"] and city:
                    if name_key(p["hometown"]) == name_key(city):
                        grounds.append("hometown")
                    elif state and state != "ME":
                        continue
                keys = {("race", race, year, time_s), ("place", year, place, time_s)}
                if rdate:
                    keys.add(("date", rdate.isoformat(), time_s))
                if keys & seen[p["inductee_id"]]:
                    continue                     # the same finish printed in a second issue
                seen[p["inductee_id"]] |= keys
                matches[p["inductee_id"]].append({
                    "result_id": rid, "race_id": race_id, "volume_year": year_v, "name_as_printed": name, "age": age, "sex": sex,
                    "city": city, "state": state, "time_s": time_s, "place": place, "race": race,
                    "race_date": rdate.isoformat() if rdate else None, "date_from": date_from, "distance_text": dtext,
                    "distance_km": float(dkm) if dkm is not None else None, "race_town": rtown, "grounds": grounds,
                    "inductee": p["name"], "issue": issue, "page": page, "url": url, "section": section, "line": raw,
                    "birth_year_used": p["birth_year"], "birth_year_from": p.get("birth_from")})
    out = {"source": "the Maine running magazines, 1978 to 1997 (Digital Maine), read by mrhof.magazine_results",
           "rows_scanned": n_rows, "inductees_matched": len(matches), "finishes": sum(len(v) for v in matches.values()),
           "held_for_check": held, "matches": matches}
    (DATA / "inductee_results_magazines.json").write_text(json.dumps(out, ensure_ascii=False, indent=0, default=str), encoding="utf-8")
    facts = []
    for iid, ms in matches.items():
        for m in ms:
            facts.append((iid, "result", f"{m['time_s']} magazine result {m['result_id']}", json.dumps({
                "time_s": m["time_s"], "distance_text": m["distance_text"], "distance_km": m["distance_km"],
                "year": int(m["race_date"][:4]) if m["race_date"] else m["volume_year"], "event": m["race"], "place": m["place"],
                "age": m["age"], "city": m["city"], "race_id": m["race_id"], "result_id": m["result_id"], "grounds": m["grounds"],
                "issue": m["issue"], "page": m["page"], "url": m["url"]}),
                f"{m['line']} ({m['issue']}, page {m['page']})", READER, READER_VERSION, 0.9 if len(m["grounds"]) > 1 else 0.6))
    before = count(cur, "mrhof.bio_fact")
    if facts:
        pgx.execute_values(cur, """INSERT INTO mrhof.bio_fact (inductee_id, fact_type, value, detail, sentence, reader, reader_version, confidence)
                                   VALUES %s ON CONFLICT DO NOTHING""", facts, page_size=1000)
    # a fact an earlier match wrote and this one no longer finds stays in the table, marked as not confirmed
    cur.execute("""UPDATE mrhof.bio_fact SET verified = false WHERE reader = %s AND reader_version <> %s""", (READER, READER_VERSION))
    log(cur, "bio_fact magazines", before, count(cur, "mrhof.bio_fact"), f"{len(facts)} magazine finishes, {len(matches)} inductees")
    conn.commit()
    conn.close()
    print(f"rows scanned {n_rows}; inductees with magazine finishes {len(matches)}; finishes {out['finishes']}; held {len(held)}")
    for iid, ms in sorted(matches.items(), key=lambda kv: -len(kv[1]))[:12]:
        print(f"  {ms[0]['inductee']}: {len(ms)} finishes, {min(m['volume_year'] for m in ms)} to {max(m['volume_year'] for m in ms)}")
    progress(f"step 4b match: {len(matches)} inductees, {out['finishes']} finishes, {len(held)} held for the check list")
    return out
