"""Load the committed data and the parsed results into Postgres (database running, schema mrhof). Upserts only.

    python -m mrhof.load                 everything: inductees, photos, roles, archive items, towns, races and results
    python -m mrhof.load --skip-results  everything but the results volumes (quick)

Each step writes a mrhof.load_log row with the counts before and after, and the code commit.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import psycopg2.extras as pgx

from mrhof import db
from mrhof.paths import DATA, RAW_ARCHIVE, ROOT

PARSER_VERSION = "2026-11-29.1"


def code_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def name_key(name: str) -> str:
    """Letters only, lower case, first name then last, so 'ROBERT PAYNE', 'Payne, Robert' and 'Robert  Payne' meet."""
    n = name.strip().strip("*")
    m = re.fullmatch(r"([A-Za-z'\-. ]+),\s*([A-Za-z'\-. ]+)", n)
    if m:
        n = f"{m.group(2)} {m.group(1)}"
    return re.sub(r"[^a-z ]", "", n.lower()).strip()


def log(cur, step: str, before: int, after: int, note: str = "") -> None:
    cur.execute("INSERT INTO mrhof.load_log (step, rows_in, rows_after, note, code_commit) VALUES (%s,%s,%s,%s,%s)",
                (step, before, after, note, code_commit()))


def count(cur, table: str) -> int:
    cur.execute(f"SELECT count(*) FROM {table}")
    return cur.fetchone()[0]


def load_inductees(cur) -> None:
    d = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    before = count(cur, "mrhof.inductee")
    rows = []
    for p in d["people"]:
        rows.append((p["page_id"], p["name"], p["kind"], p["class_year"], p["slug"], p["url"], p["page_date"], p["page_modified"],
                     p["bio"], p["bio_chars"], "site page"))
    for k, a in enumerate(d.get("announced_2026", []), 1):
        rows.append((900000 + k, a["name"], a["kind"], a["class_year"], "", a["url"], None, None, a["bio"], len(a["bio"]),
                     "announcement post"))
    pgx.execute_values(cur, """
        INSERT INTO mrhof.inductee (inductee_id, name, kind, class_year, slug, url, page_date, page_modified, bio, bio_chars, source)
        VALUES %s
        ON CONFLICT (inductee_id) DO UPDATE SET name = EXCLUDED.name, kind = EXCLUDED.kind, class_year = EXCLUDED.class_year,
            slug = EXCLUDED.slug, url = EXCLUDED.url, page_date = EXCLUDED.page_date, page_modified = EXCLUDED.page_modified,
            bio = EXCLUDED.bio, bio_chars = EXCLUDED.bio_chars, source = EXCLUDED.source, updated_at = now()""", rows)
    log(cur, "inductee", before, count(cur, "mrhof.inductee"), f"{len(rows)} from data/inductees.json fetched {d['fetched']}")

    before = count(cur, "mrhof.photo")
    ph = [(p["page_id"], x["url"], x.get("as_served"), x.get("alt"), x.get("caption"), x.get("file"))
          for p in d["people"] for x in p.get("photos", [])]
    if ph:
        pgx.execute_values(cur, """
            INSERT INTO mrhof.photo (inductee_id, url, as_served, alt, caption, local_file) VALUES %s
            ON CONFLICT (inductee_id, url) DO UPDATE SET as_served = EXCLUDED.as_served, alt = EXCLUDED.alt,
                caption = EXCLUDED.caption, local_file = EXCLUDED.local_file""", ph)
    log(cur, "photo", before, count(cur, "mrhof.photo"))

    before = count(cur, "mrhof.role")
    by_name = {}
    for p in d["people"]:
        for r in p.get("roles", []):
            by_name[(r["name"], r["role"], r.get("years", ""))] = p["page_id"]
    seen: dict[tuple, tuple] = {}
    for r in d["roles"]:
        key = (r["name"], r["role"], r.get("years", ""))
        prev = seen.get(key)
        row = (by_name.get(key), r["name"], r["role"], r.get("years", ""), r.get("office", "") or (prev[4] if prev else ""),
               bool(r.get("current")) or bool(prev and prev[5]), "site About page")
        seen[key] = row            # the About page names a chair twice (the chair line, the board list): one row, both facts kept
    rr = list(seen.values())
    pgx.execute_values(cur, """
        INSERT INTO mrhof.role (inductee_id, person_name, role, years, office, current, source) VALUES %s
        ON CONFLICT (person_name, role, years, source) DO UPDATE SET inductee_id = EXCLUDED.inductee_id,
            office = EXCLUDED.office, current = EXCLUDED.current""", rr)
    log(cur, "role", before, count(cur, "mrhof.role"))


def load_archive(cur) -> None:
    f = DATA / "archive_items.json"
    if not f.exists():
        return
    lst = json.loads(f.read_text(encoding="utf-8"))
    mf = RAW_ARCHIVE / "manifest.json"
    manifest = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    before = count(cur, "mrhof.archive_item")
    rows = []
    for col, items in lst["collections"].items():
        for it in items:
            m = manifest.get(it.get("pdf_url", ""), {})
            rows.append((it["item_url"], col, it["title"], it.get("year"), it.get("pdf_url"), it.get("description"),
                         it.get("creation_date"), it.get("author"), it.get("rights_statement"), m.get("file") or None,
                         m.get("size") or None, m.get("sha256") or None, m.get("downloaded") or None))
    pgx.execute_values(cur, """
        INSERT INTO mrhof.archive_item (item_url, collection, title, year, pdf_url, description, creation_date, author, rights,
            local_file, size_bytes, sha256, downloaded_at) VALUES %s
        ON CONFLICT (item_url) DO UPDATE SET title = EXCLUDED.title, year = EXCLUDED.year, pdf_url = EXCLUDED.pdf_url,
            description = EXCLUDED.description, creation_date = EXCLUDED.creation_date, author = EXCLUDED.author,
            rights = EXCLUDED.rights, local_file = COALESCE(EXCLUDED.local_file, mrhof.archive_item.local_file),
            size_bytes = COALESCE(EXCLUDED.size_bytes, mrhof.archive_item.size_bytes),
            sha256 = COALESCE(EXCLUDED.sha256, mrhof.archive_item.sha256),
            downloaded_at = COALESCE(EXCLUDED.downloaded_at, mrhof.archive_item.downloaded_at)""", rows)
    log(cur, "archive_item", before, count(cur, "mrhof.archive_item"))


def load_bio_alt(cur) -> None:
    f = DATA / "bios_2006.json"
    if not f.exists():
        return
    d = json.loads(f.read_text(encoding="utf-8"))
    before = count(cur, "mrhof.bio_alt")
    rows = [(s["inductee_id"], d["source"], s["name_in_pdf"], s["tagline"], s["text"], s["page_from"], s["page_to"], s["score"])
            for s in d["sections"]]
    pgx.execute_values(cur, """
        INSERT INTO mrhof.bio_alt (inductee_id, source, name_in_source, tagline, text, page_from, page_to, match_score) VALUES %s
        ON CONFLICT (inductee_id, source) DO UPDATE SET name_in_source = EXCLUDED.name_in_source, tagline = EXCLUDED.tagline,
            text = EXCLUDED.text, page_from = EXCLUDED.page_from, page_to = EXCLUDED.page_to, match_score = EXCLUDED.match_score""", rows)
    log(cur, "bio_alt", before, count(cur, "mrhof.bio_alt"), d["source"][:120])


def load_towns(cur) -> None:
    f = DATA / "maine_towns.json"
    if not f.exists():
        return
    t = json.loads(f.read_text(encoding="utf-8"))
    before = count(cur, "mrhof.town")
    rows = [(x["geoid"], x["name"], x["full"], x["county_fp"], x["lat"], x["lon"], x["area_km2"]) for x in t["towns"]]
    pgx.execute_values(cur, """
        INSERT INTO mrhof.town (geoid, name, full_name, county_fp, lat, lon, area_km2) VALUES %s
        ON CONFLICT (geoid) DO UPDATE SET name = EXCLUDED.name, full_name = EXCLUDED.full_name, lat = EXCLUDED.lat,
            lon = EXCLUDED.lon, area_km2 = EXCLUDED.area_km2""", rows)
    log(cur, "town", before, count(cur, "mrhof.town"), t["source"])


def split_location(loc: str) -> tuple[str, str]:
    m = re.fullmatch(r"(.+?),\s*([A-Z]{2})", loc or "")
    return (m.group(1).strip(), m.group(2)) if m else (loc or "", "")


def load_results(cur, results_dir: Path) -> None:
    for rf in sorted(results_dir.glob("races_*.json")):
        year = int(re.search(r"(\d{4})", rf.name).group(1))
        races = json.loads(rf.read_text(encoding="utf-8"))
        before_r, before_x = count(cur, "mrhof.race"), count(cur, "mrhof.race_result")
        ids = {}
        for i, r in enumerate(races):
            town, state = split_location(r["location"])
            cur.execute("""
                INSERT INTO mrhof.race (volume_year, race_index, name, race_date, date_text, distance_text, distance_km, location,
                    town, state, timer, page_from, page_to, header, columns, method, n_rows, title_lines, parser_version)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (volume_year, race_index, parser_version) DO UPDATE SET name = EXCLUDED.name, race_date = EXCLUDED.race_date,
                    date_text = EXCLUDED.date_text, distance_text = EXCLUDED.distance_text, distance_km = EXCLUDED.distance_km,
                    location = EXCLUDED.location, town = EXCLUDED.town, state = EXCLUDED.state, timer = EXCLUDED.timer,
                    page_from = EXCLUDED.page_from, page_to = EXCLUDED.page_to, header = EXCLUDED.header, columns = EXCLUDED.columns,
                    method = EXCLUDED.method, n_rows = EXCLUDED.n_rows, title_lines = EXCLUDED.title_lines
                RETURNING race_id""", (year, i, r["name"][:300], r["date"] or None, r["date_text"], r["distance_text"], r["distance_km"],
                                       r["location"], town, state, r["timer"], r["page_from"], r["page_to"], r["header"], r["columns"],
                                       r["method"], r["n_rows"], r["title_lines"], PARSER_VERSION))
            ids[i] = cur.fetchone()[0]
        rows = []
        seen: dict[tuple, int] = {}
        with open(results_dir / f"rows_{year}.jsonl", encoding="utf-8") as fh:
            for line in fh:
                x = json.loads(line)
                key = (x["race_index"], x["page"], x["section"], x["raw_line"])
                dup = seen.get(key, 0)
                seen[key] = dup + 1
                rows.append((ids[x["race_index"]], year, x["page"], x["section"], x["place"], x["name"][:200], name_key(x["name"]),
                             x["age"], x["sex"], x["city"][:120], x["state"][:2], x["gun_s"], x["net_s"], x["time_s"], x["pace_s"],
                             x["divtot"], x["div"], x["bib"], x["team"][:120], x["raw_line"], x["method"], dup))
        for k in range(0, len(rows), 5000):
            pgx.execute_values(cur, """
                INSERT INTO mrhof.race_result (race_id, volume_year, page, section, place, name, name_key, age, sex, city, state,
                    gun_s, net_s, time_s, pace_s, divtot, div, bib, team, raw_line, method, dup_n) VALUES %s
                ON CONFLICT (race_id, page, section, raw_line, dup_n) DO UPDATE SET place = EXCLUDED.place, name = EXCLUDED.name,
                    name_key = EXCLUDED.name_key, age = EXCLUDED.age, sex = EXCLUDED.sex, city = EXCLUDED.city, state = EXCLUDED.state,
                    gun_s = EXCLUDED.gun_s, net_s = EXCLUDED.net_s, time_s = EXCLUDED.time_s, pace_s = EXCLUDED.pace_s,
                    divtot = EXCLUDED.divtot, div = EXCLUDED.div, bib = EXCLUDED.bib, team = EXCLUDED.team, method = EXCLUDED.method""",
                              rows[k:k + 5000], page_size=1000)
        log(cur, f"results {year}", before_x, count(cur, "mrhof.race_result"),
            f"races {before_r} to {count(cur, 'mrhof.race')}; parser {PARSER_VERSION}")
        print(f"{year}: races {len(races)}, rows {len(rows)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--skip-results", action="store_true")
    ap.add_argument("--results-dir", default=str(DATA / "results"))
    a = ap.parse_args(argv)
    conn = db.connect()
    try:
        db.ensure_schema(conn)
        cur = conn.cursor()
        load_inductees(cur)
        load_archive(cur)
        load_bio_alt(cur)
        load_towns(cur)
        conn.commit()
        if not a.skip_results:
            load_results(cur, Path(a.results_dir))
            conn.commit()
        cur.execute("SELECT step, rows_in, rows_after, loaded_at FROM mrhof.load_log ORDER BY load_id DESC LIMIT 12")
        for row in cur.fetchall():
            print(row)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
