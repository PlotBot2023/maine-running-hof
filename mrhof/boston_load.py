"""Every inductee's Boston Marathon finishes, from the B.A.A. archive (2001 to 2019) and the magazines' Maine finisher
lists (1981 to 1989 so far), into mrhof.boston_result and data/boston.json (read by the card builder).

    python -m mrhof.boston_load
"""

from __future__ import annotations

import json
import sys

import psycopg2.extras as pgx

from mrhof import db
from mrhof.paths import DATA

DDL = """
CREATE TABLE IF NOT EXISTS mrhof.boston_result (
    boston_id       SERIAL PRIMARY KEY,
    inductee_id     INTEGER NOT NULL REFERENCES mrhof.inductee(inductee_id),
    race_year       INTEGER NOT NULL,
    name_printed    TEXT NOT NULL,
    age             INTEGER,
    sex             TEXT,
    town            TEXT,
    state           TEXT,
    age_group       TEXT,
    age_group_place INTEGER,
    overall_place   INTEGER,
    overall_field   INTEGER,
    official_s      INTEGER,
    net_s           INTEGER,
    bib             TEXT,
    source          TEXT NOT NULL,
    source_url      TEXT,
    line            TEXT,
    grounds         TEXT[],
    confident       BOOLEAN NOT NULL,
    UNIQUE (inductee_id, race_year, source, official_s)
);
"""


def main(argv=None) -> int:
    baa = json.loads((DATA / "boston_baa.json").read_text(encoding="utf-8"))
    mags = json.loads((DATA / "boston_mags.json").read_text(encoding="utf-8")) if (DATA / "boston_mags.json").exists() else []
    rows = []
    for r in baa:
        op, of = (int(x) for x in r["overall"]) if r.get("overall") else (None, None)
        dp = int(r["division"][0]) if r.get("division") else None
        rows.append({"inductee_id": r["inductee_id"], "race_year": r["year"], "name_printed": r["name"], "age": r["age"], "sex": r["sex"],
                     "town": r["city"], "state": r["state"], "age_group": None, "age_group_place": dp, "overall_place": op, "overall_field": of,
                     "official_s": r["official_s"], "net_s": r["net_s"], "bib": r["bib"], "source": r["source"], "source_url": r["source_url"],
                     "line": r["raw"], "grounds": r["grounds"], "confident": r["confident"]})
    for r in mags:
        if not r.get("time_s") or not r.get("race_year"):
            continue
        rows.append({"inductee_id": r["inductee_id"], "race_year": r["race_year"], "name_printed": r["name"], "age": r.get("age"), "sex": r.get("sex"),
                     "town": r.get("town"), "state": r.get("state"), "age_group": r.get("age_group"), "age_group_place": r.get("age_group_place"),
                     "overall_place": r.get("place"), "overall_field": None, "official_s": r["time_s"], "net_s": None, "bib": None,
                     "source": f"{r.get('issue', 'Maine running magazine')}, page {r.get('page')}", "source_url": r.get("item_url"),
                     "line": r.get("line"), "grounds": r["grounds"], "confident": True})
    conn = db.connect()
    cur = conn.cursor()
    cur.execute(DDL)
    uniq = {}
    for r in rows:
        uniq[(r["inductee_id"], r["race_year"], r["source"], r["official_s"])] = r
    cols = list(next(iter(uniq.values())).keys())
    pgx.execute_values(cur, f"INSERT INTO mrhof.boston_result ({', '.join(cols)}) VALUES %s ON CONFLICT (inductee_id, race_year, source, official_s) DO UPDATE SET "
                       + ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c not in ("inductee_id", "race_year", "source", "official_s")),
                       [tuple(r[c] for c in cols) for r in uniq.values()])
    conn.commit()
    conf = [r for r in uniq.values() if r["confident"]]
    (DATA / "boston.json").write_text(json.dumps(conf, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"Boston finishes {len(uniq)}, confident {len(conf)}, inductees {len({r['inductee_id'] for r in conf})}; years {min(r['race_year'] for r in conf)} to {max(r['race_year'] for r in conf)}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
