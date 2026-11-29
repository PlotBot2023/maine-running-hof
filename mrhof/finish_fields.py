"""Every inductee finish in the results volumes and the magazines (issue #4), with its race's field: how many finished,
how many the inductee beat, the age group (by decade of age) and the place in it. Positive framing on the page: "beat 1,130 of 1,180",
"1st of 60 in the 60s" (the owner, 2026-11-29). One SQL pass, all inductees.

    python -m mrhof.finish_fields       writes data/finish_fields.json  {result_id: {...}}
"""

from __future__ import annotations

import json
import sys
from statistics import NormalDist

from mrhof import db
from mrhof.paths import DATA

SQL = """
WITH mine AS (
    SELECT DISTINCT (f.detail->>'result_id')::BIGINT AS result_id, f.inductee_id
    FROM mrhof.bio_fact f WHERE f.reader IN ('volumes', 'magazines') AND f.detail ? 'result_id' AND f.verified IS DISTINCT FROM false
), me AS (
    SELECT m.inductee_id, r.result_id, r.race_id, r.time_s, r.age, (r.age / 10) * 10 AS band
    FROM mine m JOIN mrhof.race_result r USING (result_id)
    WHERE r.time_s IS NOT NULL
)
SELECT me.inductee_id, me.result_id, me.age, me.band,
       (SELECT count(*) FROM mrhof.race_result x WHERE x.race_id = me.race_id AND x.time_s IS NOT NULL) AS field,
       (SELECT count(*) FROM mrhof.race_result x WHERE x.race_id = me.race_id AND x.time_s IS NOT NULL AND x.time_s < me.time_s) AS faster,
       (SELECT count(*) FROM mrhof.race_result x WHERE x.race_id = me.race_id AND x.time_s IS NOT NULL
            AND me.age IS NOT NULL AND x.age BETWEEN me.band AND me.band + 9) AS band_field,
       (SELECT count(*) FROM mrhof.race_result x WHERE x.race_id = me.race_id AND x.time_s IS NOT NULL
            AND me.age IS NOT NULL AND x.age BETWEEN me.band AND me.band + 9 AND x.time_s < me.time_s) AS band_faster
FROM me
"""


def main(argv=None) -> int:
    conn = db.connect()
    cur = conn.cursor()
    cur.execute(SQL)
    out = {}
    nd = NormalDist()
    for iid, rid, age, band, field, faster, bfield, bfaster in cur.fetchall():
        beat = field - faster - 1
        share = beat / max(1, field - 1) if field > 1 else None
        z = nd.inv_cdf(min(max(share, 0.01), 0.99)) if share is not None else None
        out[str(rid)] = {"inductee_id": iid, "field": field, "beat": beat, "share_beaten": round(share, 4) if share is not None else None,
                         "z_vs_field": round(z, 3) if z is not None else None,
                         "age_group": f"{band}s" if age is not None else None,
                         "age_group_field": bfield if age is not None else None,
                         "age_group_place": (bfaster + 1) if age is not None else None}
    (DATA / "finish_fields.json").write_text(json.dumps(out), encoding="utf-8")
    wins = sum(1 for v in out.values() if v["age_group_place"] == 1)
    print(f"finishes {len(out)}, inductees {len({v['inductee_id'] for v in out.values()})}, age-group wins {wins}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
