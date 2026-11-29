"""One times file for every inductee, in the shape the Times designs read (data/variants/times/<page_id>.json; the
first was data/variants/bob_times.json). Issue #2: the nine designs as views for every inductee.

Each volume finish carries the race, date, distance, town and the printed line from Postgres, the field and age group
from data/finish_fields.json, and a "plausible" mark from mrhof.metrics (the cards' pace check plus the runner's own
record, namesakes, and age grades over 100 percent), with the reason when it is set aside. Bio times come from the
card, read by Claude.

    python -m mrhof.variant_data
"""

from __future__ import annotations

import json
import sys

from mrhof import db, metrics
from mrhof.paths import DATA

OUT = DATA / "variants" / "times"
KEEP = ("page_id", "name", "class_year", "born_year", "hometown", "high_schools", "photos", "stories", "badges",
        "archetypes", "best")


def main(argv=None) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    sexes = metrics.sex_by_card(cards)
    rids = [r["result_id"] for c in cards for r in c.get("results", []) if r.get("result_id")]
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("""SELECT x.result_id, r.name, r.race_date::TEXT, r.distance_text, r.distance_km::FLOAT, r.town, x.raw_line
                   FROM mrhof.race_result x JOIN mrhof.race r USING (race_id) WHERE x.result_id = ANY(%s)""", (rids,))
    race = {row[0]: row[1:] for row in cur.fetchall()}
    conn.close()
    n = 0
    for c in cards:
        c["_sex"] = sexes.get(c["page_id"])
        rows = metrics.finishes_of(c)
        metrics.self_check(rows, c)
        verdict = {r["result_id"]: r for r in rows if r.get("result_id")}
        fins = []
        for r in c.get("results", []):
            rid = r.get("result_id")
            if r.get("source") not in ("results volume", "magazine") or rid not in race:
                continue
            name, date, dtext, km, town, raw = race[rid]
            v = verdict.get(rid)                     # exact repeats were merged in metrics: they stay out here too
            if v is None:
                continue
            band = r.get("age_group")
            fins.append({"race": name, "date": date, "year": r.get("year"), "distance": r.get("distance_text") or dtext,
                         "km": km, "town": town, "raw_line": raw, "time_s": r["time_s"], "age": r.get("age"),
                         "age_group": f"{band[:-1]} to {int(band[:-1]) + 9}" if band else None,
                         "age_group_field": r.get("age_group_field"), "age_group_place": r.get("age_group_place"),
                         "field": r.get("field"), "beat": r.get("beat"), "z_vs_field": r.get("z_vs_field"),
                         "age_grade": v.get("grade"), "plausible": v["ok"], "set_aside_why": v.get("why"),
                         "result_id": rid, "source": r.get("source"), "issue": r.get("issue"), "page": r.get("page"),
                         "url": r.get("url")})
        out = {"inductee": {k: c.get(k) for k in KEEP} | {"sex": c["_sex"]},
               "volume_finishes": sorted(fins, key=lambda f: (f["date"] or "", f["race"])),
               "bio_times": [r for r in c.get("results", []) if r.get("source") == "bio (Claude)"],
               "boston": c.get("boston") or []}
        (OUT / f"{c['page_id']}.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        n += 1
    print(f"times files: {n} in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
