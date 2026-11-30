"""Every inductee's raw numbers, efficiency and other measures by race type, and total race miles (the owner,
2026-11-29: "I want each inductees raw, efficiency and all metrics by race type", "I want a total miles count too").

Decision (written before the code):
- Counted races only: finishes in the Results Project volumes and confident Boston finishes (B.A.A. archive, magazines,
  newspapers). Lifetime bests stated in a bio stay a separate column, because they carry no date or race to count.
- Race type is the distance, snapped to the nearest standard distance within 2 percent; anything else is "Other".
- Raw: finishes, years, miles, best, median, first and last year. Efficiency: pace a mile, the share of the field
  beaten, the z against the field, age-group wins and top-three finishes, steadiness (the spread of pace, 3 or more
  finishes), and a 10K equivalent (Riegel, exponent 1.06) so different distances compare on one line.
- Total miles: the sum of counted distances. Exact repeats (same race, year and time) count once; times the cards flag as
  impossible are kept in the record and left out of bests and miles.
- Set aside as well (kept in the record, counted in "set_aside"): a time faster than the inductee's own lifetime best at
  that distance as the bio states it (1 percent slack), or a pace under three quarters of their own usual pace (their
  median pace over every counted finish), or, when one race prints the name more than once with different times, every
  row but the one whose age fits the runner's birth year (a namesake: Ron Paquette at 51 and at 61 in one race); with
  no age to decide, all of them (the 2014 Drakes Island book gives Bob Payne 4:40, 9:13 and 19:48). The cards' world-record check alone let through a
  4:39-a-mile 10K at age 70.
- Age grade (added 2026-11-29 on the owner's yes): the 2025 road standards (mrhof.agegrade) over the time, for the
  runner's sex as the results books print it most often and their age at the race (printed, or from the birth year
  their printed ages give). Over 100 percent is set aside as a reading slip, since it would beat the world best.
- Rejected: bio counts such as
  "31 marathons" in the miles (they would mix claims with counted races).

    python -m mrhof.metrics        writes data/metrics.json and, when Postgres answers, mrhof.race_type_metric
"""

from __future__ import annotations

import collections
import json
import statistics as st
import sys

from mrhof import agegrade
from mrhof.paths import DATA

MILE_KM = 1.609344
TYPES = [("Mile", 1.609344), ("2 mile", 3.218688), ("5K", 5.0), ("4 mile", 6.437376), ("8K", 8.0), ("5 mile", 8.04672),
         ("10K", 10.0), ("12K", 12.0), ("15K", 15.0), ("10 mile", 16.09344), ("20K", 20.0), ("Half marathon", 21.0975),
         ("25K", 25.0), ("30K", 30.0), ("20 mile", 32.18688), ("Marathon", 42.195)]
BOSTON_KM = 42.195
COUNTED = ("results volume", "magazine")      # printed results lists: the volumes (1999 to 2015), the magazines (1978 to 1997)


def race_type(km: float | None) -> str:
    if not km:
        return "Unknown distance"
    name, std = min(TYPES, key=lambda t: abs(t[1] - km) / t[1])
    return name if abs(std - km) / std <= 0.02 else "Other"


def ten_k_equiv(t: float, km: float) -> float:
    return t * (10.0 / km) ** 1.06


def finishes_of(card: dict) -> list[dict]:
    out, seen = [], set()
    for r in card.get("results", []):
        if r.get("source") not in COUNTED or not r.get("time_s"):
            continue
        key = (r.get("event"), r.get("year"), r["time_s"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"km": float(r["distance_km"]) if r.get("distance_km") else None, "time_s": r["time_s"], "year": r.get("year"),
                    "ok": r.get("plausible", True), "share": r.get("share_beaten"), "z": r.get("z_vs_field"), "beat": r.get("beat"),
                    "field": r.get("field"), "ag_place": r.get("age_group_place"), "age": r.get("age"), "event": r.get("event"),
                    "source": r["source"], "result_id": r.get("result_id"), "url": r.get("url"), "line": r.get("sentence"),
                    **({"issue": r.get("issue"), "page": r.get("page")} if r.get("issue") else {})})
    for b in card.get("boston") or []:
        t = b.get("official_s") or b.get("net_s")
        if not t:
            continue
        fld, pl = b.get("overall_field"), b.get("overall_place")
        share = (fld - pl) / (fld - 1) if fld and pl and fld > 1 else None
        out.append({"km": BOSTON_KM, "time_s": t, "year": b.get("race_year"), "ok": True, "share": share, "z": None,
                    "beat": (fld - pl) if fld and pl else None, "field": fld, "ag_place": b.get("age_group_place"),
                    "age": b.get("age"), "event": "Boston Marathon", "source": b.get("source"), "sex": b.get("sex"),
                    "url": b.get("source_url"), "line": b.get("line"), "also": [a.get("source") for a in b.get("also") or []]})
    return out


def self_check(rows: list[dict], card: dict) -> None:
    """Measure each finish against the runner's own record: their bio lifetime bests and their usual pace."""
    bio = {}
    for b in card.get("results") or []:           # bio lines read by Claude and reviewed; the rules reader mislabels some
        if b.get("source") == "bio (Claude)" and b.get("distance_km") and b.get("time_s") and b.get("plausible", True):
            t = race_type(float(b["distance_km"]))
            bio[t] = min(bio.get(t, 10 ** 9), b["time_s"])
    seen: dict[tuple, set] = {}
    for r in rows:
        if r["source"] in COUNTED:
            seen.setdefault((r["event"], r["year"]), set()).add(r["time_s"])
    births = collections.Counter(r["year"] - r["age"] for r in rows if r.get("year") and r.get("age"))
    born = births.most_common(1)[0][0] if births else None
    groups: dict[tuple, list] = {}
    for r in rows:
        if r["source"] in COUNTED and len(seen[(r["event"], r["year"])]) > 1:
            groups.setdefault((r["event"], r["year"]), []).append(r)
    for g in groups.values():                     # one name, one race, several times: a namesake, or misread columns
        fits = [r for r in g if born and r.get("age") and r.get("year") and abs(r["year"] - r["age"] - born) <= 1]
        for r in g:
            if len(fits) == 1 and r is fits[0]:
                continue
            r["ok"] = False
            r["why"] = ("another runner of the same name (the age does not fit)" if len(fits) == 1
                        else "several different times under the name in one race, none sure to be theirs")
    for r in rows:
        age = r.get("age") or ((r["year"] - born) if born and r.get("year") else None)
        r["grade"] = agegrade.age_grade(card.get("_sex"), age, r["km"], r["time_s"])
        if r["ok"] and r["grade"] and r["grade"] > 1.0:
            r["ok"], r["why"] = False, "faster than the world best for that age"
    paces = [r["time_s"] / (r["km"] / MILE_KM) for r in rows if r["ok"] and r["km"]]
    usual = st.median(paces) if len(paces) >= 5 else None
    for r in rows:
        if not r["ok"] or not r["km"]:
            continue
        t = race_type(r["km"])
        if t in bio and r["time_s"] < bio[t] * 0.99:
            r["ok"], r["why"] = False, "faster than the lifetime best the bio states"
        elif usual and r["time_s"] / (r["km"] / MILE_KM) < 0.75 * usual:
            r["ok"], r["why"] = False, "far faster than the runner's usual pace"


HIGH_GRADE = 0.92


def confirm_high_grades(rows: list[dict]) -> None:
    """An age grade above 92 percent is confirmed only by a second, independent source printing the same race: another
    row from another source in the same year within a minute, or a Boston row whose sources merged (issue #6, item 3)."""
    for r in rows:
        if not r.get("grade") or r["grade"] <= HIGH_GRADE:
            continue
        twin = any(o is not r and o.get("source") != r.get("source") and o.get("year") == r.get("year")
                   and abs(o["time_s"] - r["time_s"]) <= 60 for o in rows)
        r["confirmed"] = bool(r.get("also")) or twin


def summarise(rows: list[dict], km: float | None) -> dict:
    good = [r for r in rows if r["ok"]]
    times = [r["time_s"] for r in good]
    years = sorted({r["year"] for r in good if r.get("year")})
    out = {"finishes": len(good), "set_aside": len(rows) - len(good),
           "set_aside_why": sorted({r.get("why", "the card's check: a pace no runner has run") for r in rows if not r["ok"]}),
           "unknown_distance": sum(1 for r in good if not r["km"]),
           "miles": round(sum(r["km"] for r in good if r["km"]) / MILE_KM, 1),
           "first_year": years[0] if years else None, "last_year": years[-1] if years else None, "years_raced": len(years)}
    if not good:
        return out
    shares = [r["share"] for r in good if r["share"] is not None]
    zs = [r["z"] for r in good if r["z"] is not None]
    ag = [r["ag_place"] for r in good if r["ag_place"]]
    grades = [r for r in good if r.get("grade")]
    if grades:
        # a best near the world best for that age needs a second source (issue #6, item 3)
        sure = [r for r in grades if r.get("confirmed", True)]
        top = max(sure, key=lambda r: r["grade"]) if sure else None
        if top:
            out.update({"age_grade_best": top["grade"], "age_grade_best_year": top.get("year"), "age_grade_best_event": top.get("event")})
        unsure = [r for r in grades if not r.get("confirmed", True) and (not top or r["grade"] > top["grade"])]
        if unsure:
            u = max(unsure, key=lambda r: r["grade"])
            out.update({"age_grade_unconfirmed": u["grade"], "age_grade_unconfirmed_year": u.get("year"),
                        "age_grade_unconfirmed_event": u.get("event")})
        out.update({"age_grade_median": round(st.median(r["grade"] for r in grades), 4), "age_graded": len(grades)})
    out.update({
        "age_group_wins": sum(1 for p in ag if p == 1), "age_group_top3": sum(1 for p in ag if p <= 3),
        "share_beaten_median": round(st.median(shares), 4) if shares else None,
        "share_beaten_best": round(max(shares), 4) if shares else None,
        "z_vs_field_mean": round(st.mean(zs), 3) if zs else None,
        "runners_beaten": sum(r["beat"] for r in good if r.get("beat")),
    })
    if km:                                   # one distance: times and paces mean something
        best = min(good, key=lambda r: r["time_s"])
        paces = [r["time_s"] / (km / MILE_KM) for r in good]
        out.update({"best_s": best["time_s"], "best_year": best.get("year"), "best_age": best.get("age"), "best_event": best.get("event"),
                    "median_s": round(st.median(times)), "best_pace_s": round(min(paces)), "median_pace_s": round(st.median(paces)),
                    "pace_spread_s": round(st.stdev(paces)) if len(paces) >= 3 else None,
                    "best_10k_equiv_s": round(ten_k_equiv(best["time_s"], km))})
    return out


def main(argv=None) -> int:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    sexes = sex_by_card(cards)
    for c in cards:
        c["_sex"] = sexes.get(c["page_id"])
    from mrhof import conditions
    from mrhof import dedication as ded_mod
    try:
        vol = ded_mod.volume_rows([r["result_id"] for c in cards for r in c.get("results", []) if r.get("result_id")])
        starts = conditions.race_starts()
    except Exception as e:
        print("race conditions not read:", str(e).splitlines()[0])
        vol, starts = {}, {}
    people, earned_all, cond_all, career_all = [], {}, {}, {}
    for c in cards:
        rows = finishes_of(c)
        self_check(rows, c)
        confirm_high_grades(rows)
        ded_mod.attach(rows, c, vol, starts)
        for r in rows:                              # every finish's race conditions, for the cards and the check list
            if r.get("cond"):
                key = str(r["result_id"]) if r.get("result_id") else f"boston-{c['page_id']}-{r['year']}"
                cond_all[key] = r["cond"]
        ded = ded_mod.dedication(rows)
        earned_all[str(c["page_id"])] = ded_mod.earned(rows, ded)
        # the career curve (issue #3): every counted finish with an age grade, at the runner's age
        births = collections.Counter(r["year"] - r["age"] for r in rows if r.get("year") and r.get("age"))
        born = births.most_common(1)[0][0] if births else None
        pts = []
        for r in rows:
            age = r.get("age") or ((r["year"] - born) if born and r.get("year") else None)
            if r["ok"] and r.get("grade") and age:
                pts.append({"age": age, "year": r.get("year"), "grade": r["grade"], "event": r.get("event"),
                            "type": race_type(r["km"]), "time_s": r["time_s"], "age_printed": bool(r.get("age")),
                            "confirmed": r.get("confirmed", True)})
        if pts:
            career_all[str(c["page_id"])] = {"name": c["name"], "sex": c.get("_sex"), "born": born, "points": pts}
        by: dict[str, list] = {}
        for r in rows:
            by.setdefault(race_type(r["km"]), []).append(r)
        types = {}
        for t, rr in by.items():
            std = next((k for n, k in TYPES if n == t), None)
            types[t] = summarise(rr, std)
        total = summarise(rows, None)
        eq = [ten_k_equiv(r["time_s"], r["km"]) for r in rows
              if r["ok"] and r["km"] and race_type(r["km"]) not in ("Other", "Unknown distance")]
        total["best_10k_equiv_s"] = round(min(eq)) if eq else None
        total["race_types"] = sum(1 for t in types if t not in ("Other", "Unknown distance"))
        bio_best = {}
        for b in c.get("results") or []:
            if b.get("source") == "bio (Claude)" and b.get("distance_km") and b.get("time_s") and b.get("plausible", True):
                t = race_type(float(b["distance_km"]))
                if t not in bio_best or b["time_s"] < bio_best[t]["time_s"]:
                    bio_best[t] = {"time_s": b["time_s"], "sentence": b.get("sentence")}
        # a source on every number (issue #6, item 1): each finish behind the race-type rows, with where it was printed
        srcs = []
        for r in sorted(rows, key=lambda r: (r.get("year") or 0, r["time_s"])):
            where = (f"{r['issue']}, page {r['page']}" if r.get("issue") else
                     f"Results Project volume, {r['year']}" if r["source"] == "results volume" else (r.get("source") or ""))
            srcs.append([race_type(r["km"]), r.get("year"), r.get("event") or "", r["time_s"], r.get("grade"), r["ok"],
                         r.get("why") or "", where + (" (and " + ", ".join(r["also"]) + ")" if r.get("also") else ""),
                         r.get("url") or "", (r.get("line") or "")[:120]])
        people.append({"page_id": c["page_id"], "name": c["name"], "sex": c["_sex"], "sources": srcs, "total": total, "by_type": types, "bio_bests": bio_best,
                       "dedication": ded, "earned": earned_all[str(c["page_id"])]})
    # z of each best pace against the other inductees at the same race type (lower pace is better, so the sign is flipped)
    for t, _ in TYPES:
        vals = [p["by_type"][t]["best_pace_s"] for p in people if p["by_type"].get(t, {}).get("best_pace_s")]
        if len(vals) >= 3:
            m, s = st.mean(vals), st.stdev(vals)
            for p in people:
                v = p["by_type"].get(t, {}).get("best_pace_s")
                if v and s:
                    p["by_type"][t]["best_pace_z"] = round((m - v) / s, 3)
                    p["by_type"][t]["inductees_at_type"] = len(vals)
    miles = [p["total"]["miles"] for p in people]
    out = {"types": [n for n, _ in TYPES] + ["Other", "Unknown distance"],
           "inductees": len(people), "with_finishes": sum(1 for p in people if p["total"]["finishes"]),
           "total_race_miles_all": round(sum(miles), 1), "people": people}
    out["coverage"] = ("Counted races: the results printed in the Maine running magazines, 1978 to 1997 (issue #4), the Results "
                       "Project volumes, 1999 to 2015, and Boston finishes from the B.A.A. archive (2001 to 2019), Maine Running "
                       "magazine (1981 to 1989) and Maine newspapers. Miles raced outside these lists are not in the totals.")
    (DATA / "career.json").write_text(json.dumps(career_all, ensure_ascii=False), encoding="utf-8")
    (DATA / "race_conditions.json").write_text(json.dumps(cond_all, ensure_ascii=False), encoding="utf-8")
    (DATA / "archetypes_earned.json").write_text(json.dumps(earned_all, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    app = DATA.parent / "build" / "app"
    if app.exists():                         # the dashboard reads it beside data.js
        (app / "metrics.js").write_text("window.MRHOF_METRICS = " + json.dumps(out, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"inductees {len(people)}, with counted finishes {out['with_finishes']}, race miles in all {out['total_race_miles_all']}")
    try:
        load(people)
    except Exception as e:                   # the page data is written either way; the database load can run again
        print("Postgres load skipped:", str(e).splitlines()[0])
    return 0


def sex_by_card(cards: list[dict]) -> dict:
    """The sex the results books print most often beside each inductee's own finishes; Boston rows when none."""
    ids = {r["result_id"]: c["page_id"] for c in cards for r in c.get("results", []) if r.get("result_id")}
    votes: dict[int, collections.Counter] = {}
    try:
        from mrhof import db
        conn = db.connect()
        cur = conn.cursor()
        cur.execute("SELECT result_id, upper(left(sex, 1)) FROM mrhof.race_result WHERE result_id = ANY(%s) AND sex IS NOT NULL",
                    (list(ids),))
        for rid, sx in cur.fetchall():
            if sx in ("M", "F"):
                votes.setdefault(ids[rid], collections.Counter())[sx] += 1
        conn.close()
    except Exception as e:
        print("sex from the results books skipped:", str(e).splitlines()[0])
    for c in cards:
        for b in c.get("boston") or []:
            if b.get("sex") in ("M", "F"):
                votes.setdefault(c["page_id"], collections.Counter())[b["sex"]] += 1
    return {pid: v.most_common(1)[0][0] for pid, v in votes.items()}


COLS = ["finishes", "set_aside", "miles", "first_year", "last_year", "years_raced", "age_group_wins", "age_group_top3",
        "share_beaten_median", "share_beaten_best", "z_vs_field_mean", "runners_beaten", "best_s", "best_year", "best_age",
        "best_event", "median_s", "best_pace_s", "median_pace_s", "pace_spread_s", "best_10k_equiv_s", "best_pace_z",
        "inductees_at_type", "age_grade_best", "age_grade_best_year", "age_grade_best_event", "age_grade_median", "age_graded"]


def load(people: list[dict]) -> None:
    from mrhof import db
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS mrhof.race_type_metric (
        page_id INTEGER NOT NULL, race_type TEXT NOT NULL, finishes INTEGER, set_aside INTEGER, miles NUMERIC(9,1),
        first_year INTEGER, last_year INTEGER, years_raced INTEGER, age_group_wins INTEGER, age_group_top3 INTEGER,
        share_beaten_median NUMERIC(6,4), share_beaten_best NUMERIC(6,4), z_vs_field_mean NUMERIC(7,3), runners_beaten INTEGER,
        best_s INTEGER, best_year INTEGER, best_age INTEGER, best_event TEXT, median_s INTEGER, best_pace_s INTEGER,
        median_pace_s INTEGER, pace_spread_s INTEGER, best_10k_equiv_s INTEGER, best_pace_z NUMERIC(7,3), inductees_at_type INTEGER,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (page_id, race_type))""")
    for col, typ in (("age_grade_best", "NUMERIC(6,4)"), ("age_grade_best_year", "INTEGER"), ("age_grade_best_event", "TEXT"),
                     ("age_grade_median", "NUMERIC(6,4)"), ("age_graded", "INTEGER")):
        cur.execute(f"ALTER TABLE mrhof.race_type_metric ADD COLUMN IF NOT EXISTS {col} {typ}")
    sql = (f"INSERT INTO mrhof.race_type_metric (page_id, race_type, {', '.join(COLS)}) "
           f"VALUES (%s, %s, {', '.join(['%s'] * len(COLS))}) "
           f"ON CONFLICT (page_id, race_type) DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in COLS)}, updated_at = now()")
    n = 0
    for p in people:
        for t, m in [("All races", p["total"])] + list(p["by_type"].items()):
            cur.execute(sql, [p["page_id"], t] + [m.get(c) for c in COLS])
            n += 1
    conn.commit()
    conn.close()
    print(f"Postgres: {n} rows upserted into mrhof.race_type_metric")


if __name__ == "__main__":
    sys.exit(main())
