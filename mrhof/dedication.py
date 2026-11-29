"""Dedication by race conditions, and the All-Weather and Hill Climber archetypes (issue #7; the owner, 2026-11-29: "Let's
measure dedication by weather conditions", "make an archetype moniker around elevation and another weather", then
"during?", "or race conditions? we should measure the difference in temp, rain, wind speed, humidity, etc", "Do it by
wave for marathons or big races", "factor in their finish times?", "qualifying wave vs finishing wave?").

Each counted finish gets its race conditions (mrhof.conditions): the weather from that runner's own start (the race's
start, their wave, the time from the gun to the start line, printed or estimated) to their own finish. The rules, as
written on issue #7 (amended) before the code:
- a hard-weather finish is one run in any of: heat (feels-like 80 F or more at any point), cold (feels-like 25 F or
  less), rain (0.05 in or more while they ran, or a rain code), snow (any while they ran), wind (sustained 20 mph or
  more, or gusts 30 mph or more);
- dedication: hard-weather finishes, their share of finishes with conditions, the kinds faced (of five), the toughest
  race (most kinds at once, then the furthest from a mild 55 F);
- All-Weather: finishes in 3 or more of the 5 kinds, or 10 or more hard-weather finishes;
- Hill Climber: a finish in a race that ends on a summit (named below), until measured course climb replaces it;
- Boston, seeded wave against finishing wave: the wave the bib (qualifying time) put them in, and the wave their
  finishing place among the field would have put them in; "ahead of their seed" when the second is earlier.
Only counted finishes (not set aside) count.
"""

from __future__ import annotations

import datetime as dt
import re

from mrhof import conditions

KINDS = ["Heat", "Cold", "Rain", "Snow", "Wind"]
SUMMIT = re.compile(r"sea to summit|agamenticus|great pond mountain|mount washington|mt\.? washington", re.I)

ALL_WEATHER = ("sky", "finished in heat, cold, rain, snow or wind: three or more kinds, or ten or more such races")
HILL_CLIMBER = ("green", "finished a race that climbs to a summit (Sea to Summit, Mount Agamenticus, Great Pond Mountain, Mount Washington)")


def patriots_day(y: int) -> str:
    d = dt.date(y, 4, 15)
    while d.weekday() != 0:
        d += dt.timedelta(days=1)
    return d.isoformat()


def volume_rows(result_ids: list[int]) -> dict[int, tuple]:
    """result_id -> (race_id, gun_s, net_s) from Postgres."""
    from mrhof import db
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("SELECT result_id, race_id, gun_s, net_s FROM mrhof.race_result WHERE result_id = ANY(%s)", (result_ids,))
    out = {r[0]: r[1:] for r in cur.fetchall()}
    conn.close()
    return out


def seeded_vs_finished(year: int, bib, place, field) -> dict | None:
    """Boston: the wave the bib (qualifying time) seeded, and the wave the finishing place would have earned."""
    if not (bib and str(bib).isdigit() and place and field):
        return None
    b = int(bib)
    if year >= 2007:
        n = len(conditions.BOSTON_WAVES.get(year, ([10.0], ""))[0])
        seeded = min(n - 1, b // 8000) if year >= 2017 else min(n - 1, int(n * min(0.999, b / field)))
        finished = min(n - 1, int(n * (place - 1) / field))
        unit = "wave"
    else:                                          # one start: tenths of the field
        n, unit = 10, "tenth of the field"
        seeded, finished = min(9, int(10 * min(0.999, b / field))), min(9, int(10 * (place - 1) / field))
    return {"unit": unit, "seeded": seeded + 1, "finished": finished + 1, "of": n, "ahead_by": seeded - finished}


def attach(rows: list[dict], card: dict, vol: dict[int, tuple], starts: dict[int, tuple]) -> None:
    """Race conditions on every counted finish that has a race with weather (or is a Boston finish)."""
    bos = {b["race_year"]: b for b in card.get("boston") or []}
    for r in rows:
        if r["source"] in ("results volume", "magazine") and r.get("result_id") in vol:
            race_id, gun, net = vol[r["result_id"]]
            st = starts.get(race_id)
            if not st or not r.get("time_s"):
                continue
            field, beat = r.get("field"), r.get("beat")
            place = (field - beat) if field and beat is not None else None
            s, how = conditions.runner_start(st[0], gun, net, field, place)
            run = net if net else max(60, r["time_s"] - int((s - st[0]) * 3600))
            c = conditions.for_finish((s, st[1], st[2], st[3], st[4]), run)
            if c:
                c["start_how"] = ("printed start, " if st[1] == "printed" else "start not printed, 9 a.m. assumed, ") + how
                r["cond"] = c
        elif r.get("event") == "Boston Marathon" and r.get("year"):
            y = int(r["year"])
            b = bos.get(y, {})
            s, how = conditions.boston_runner_start(y, b.get("bib"), b.get("overall_place"), b.get("overall_field"),
                                                    b.get("official_s"), b.get("net_s"))
            run = b.get("net_s") or r["time_s"]
            from mrhof import weather
            j = weather.fetch(*weather.BOSTON, patriots_day(y)) if y >= 1969 else None
            if j:
                c = conditions.during(j, s, run)
                c["start_source"] = "B.A.A. start time"
                c["start_how"] = how
                c["waves"] = seeded_vs_finished(y, b.get("bib"), b.get("overall_place"), b.get("overall_field"))
                r["cond"] = c


def dedication(rows: list[dict]) -> dict:
    good = [r for r in rows if r["ok"]]
    withc = [r for r in good if r.get("cond")]
    hard = [(r, conditions.hard_kinds(r["cond"])) for r in withc]
    hard = [(r, k) for r, k in hard if k]
    kinds = sorted({x for _, k in hard for x in k}, key=KINDS.index)
    tough = max(hard, key=lambda rk: (len(rk[1]), abs((rk[0]["cond"].get("temp_start") or 55) - 55)), default=None)
    swings = [r["cond"]["temp_change"] for r in withc if r["cond"].get("temp_change") is not None]
    out = {"with_conditions": len(withc), "hard_weather_finishes": len(hard),
           "hard_share": round(len(hard) / len(withc), 4) if withc else None, "kinds_faced": kinds,
           "by_kind": {k: sum(1 for _, ks in hard if k in ks) for k in KINDS},
           "biggest_temp_swing": max(swings, key=abs) if swings else None,
           "starts_printed": sum(1 for r in withc if r["cond"].get("start_source") in ("printed", "B.A.A. start time"))}
    if tough:
        r, k = tough
        out["toughest"] = {"event": r.get("event"), "year": r.get("year"), "kinds": k, **{x: r["cond"].get(x) for x in (
            "temp_start", "temp_finish", "feels_max", "feels_min", "hum_start", "hum_finish", "wind_max", "gust_max",
            "rain_during", "snow_during", "sky", "start_how")}}
    w = [r["cond"]["waves"] for r in withc if (r.get("cond") or {}).get("waves")]
    if w:
        out["boston_seed"] = {"races": len(w), "ahead_of_seed": sum(1 for x in w if x["ahead_by"] > 0),
                              "best": max(w, key=lambda x: x["ahead_by"])}
    return out


def earned(rows: list[dict], ded: dict) -> list[dict]:
    out = []
    if len(ded["kinds_faced"]) >= 3 or ded["hard_weather_finishes"] >= 10:
        out.append({"name": "All-Weather", "hue": ALL_WEATHER[0], "rule": ALL_WEATHER[1],
                    "evidence": [f"{ded['hard_weather_finishes']} hard-weather races",
                                 "faced " + ", ".join(k.lower() for k in ded["kinds_faced"])]})
    climbs = sorted({f"{r['event']} {r['year']}" for r in rows if r["ok"] and SUMMIT.search(r.get("event") or "")})
    if climbs:
        out.append({"name": "Hill Climber", "hue": HILL_CLIMBER[0], "rule": HILL_CLIMBER[1], "evidence": climbs[:4]})
    return out
