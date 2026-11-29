"""Load the Claude reading pass (the verified batch files) into mrhof.bio_fact as reader "claude".

    python -m mrhof.load_claude [--dir data/facts_claude]

Every fact keeps its sentence, its verified flag and whether the skeptic added it. Refuted facts are loaded too
(verified false), so the record shows what was read and turned down.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import psycopg2.extras as pgx

from mrhof import db
from mrhof.paths import DATA

READER_VERSION = "claude-fable-5-1 wf_5b6b57dd-62c 2026-11-29"


def rows_for(ind: dict) -> list[tuple]:
    pid = int(ind["page_id"])
    out = []

    def add(ftype, value, detail, sentence, verified, conf=0.9):
        if value is None or value == "":
            return
        out.append((pid, ftype, str(value)[:300], json.dumps(detail, ensure_ascii=False), (sentence or "")[:1000], "claude", READER_VERSION,
                    conf, verified))

    checks = ind.get("checks") or {}
    for key in ("formal_name", "occupation", "born_year", "died_year"):
        if ind.get(key) is not None:
            v = checks.get(key, {}).get("verified", True)
            add(key, ind[key], {}, "", v)
    if ind.get("hometown"):
        h = ind["hometown"]
        add("hometown", h.get("town"), {k: h.get(k) for k in ("state", "country", "kind")}, h.get("sentence"), h.get("verified", True))
    for p in ind.get("places") or []:
        add("place", p.get("town"), {k: p.get(k) for k in ("state", "kind", "years")}, p.get("sentence"), p.get("verified", True), 0.8)
    for s in ind.get("high_schools") or []:
        add("high_school", s.get("name"), {k: s.get(k) for k in ("town", "years")}, s.get("sentence"), s.get("verified", True))
    for s in ind.get("colleges") or []:
        add("college", s.get("name"), {k: s.get(k) for k in ("years", "degree")}, s.get("sentence"), s.get("verified", True))
    for r in ind.get("roles") or []:
        add("role", r.get("role"), {k: r.get(k) for k in ("where", "years")}, r.get("sentence"), r.get("verified", True))
    for c in ind.get("clubs") or []:
        add("club", c.get("name"), {}, c.get("sentence"), c.get("verified", True))
    for a in ind.get("awards") or []:
        add("award", a.get("award_type"), {k: a.get(k) for k in ("text", "year", "count")}, a.get("sentence"), a.get("verified", True))
    for r in ind.get("results") or []:
        if r.get("time_s"):
            add("result" if not r.get("pr") else "pr", r.get("time_text") or str(r["time_s"]),
                {k: r.get(k) for k in ("event", "distance_text", "distance_km", "time_s", "year", "place", "surface")}, r.get("sentence"),
                r.get("verified", True))
    for n in ind.get("notable") or []:
        add("notable", n, {}, n, True, 0.7)
    for nk in ind.get("nicknames") or []:
        add("nickname", nk, {}, "", True, 0.7)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(DATA / "facts_claude"))
    a = ap.parse_args(argv)
    files = sorted(Path(a.dir).glob("verified_*.json"))
    rows, n_ind = [], 0
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        for ind in d.get("inductees", []):
            n_ind += 1
            rows.extend(rows_for(ind))
    conn = db.connect()
    cur = conn.cursor()
    db.ensure_schema(conn)
    cur.execute("SELECT count(*) FROM mrhof.bio_fact WHERE reader = 'claude'")
    before = cur.fetchone()[0]
    # one row per (inductee, type, value, reader, version): a repeated sentence keeps the first
    uniq = {}
    for r in rows:
        uniq.setdefault((r[0], r[1], r[2]), r)
    pgx.execute_values(cur, """INSERT INTO mrhof.bio_fact (inductee_id, fact_type, value, detail, sentence, reader, reader_version, confidence, verified)
                               VALUES %s ON CONFLICT (inductee_id, fact_type, value, reader, reader_version) DO UPDATE SET detail = EXCLUDED.detail,
                               sentence = EXCLUDED.sentence, confidence = EXCLUDED.confidence, verified = EXCLUDED.verified""", list(uniq.values()), page_size=1000)
    cur.execute("SELECT count(*) FROM mrhof.bio_fact WHERE reader = 'claude'")
    after = cur.fetchone()[0]
    cur.execute("INSERT INTO mrhof.load_log (step, rows_in, rows_after, note) VALUES (%s,%s,%s,%s)",
                ("bio_fact claude", before, after, f"{len(files)} batch files, {n_ind} inductees, {len(rows)} facts read, {len(uniq)} distinct"))
    conn.commit()
    conn.close()
    print(f"files {len(files)}, inductees {n_ind}, facts {len(rows)} ({len(uniq)} distinct); claude rows {before} to {after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
