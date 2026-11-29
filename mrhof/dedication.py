"""Dedication by weather, and the All-Weather and Hill Climber archetypes (issue #7; the owner, 2026-11-29: "Let's measure
dedication by weather conditions", "make an archetype moniker around elevation and another weather, if they are there").

The rules, as written on issue #7 before the code:
- a hard-weather finish is one run in any of: heat (feels-like 80 F or more), cold (feels-like 25 F or less), rain (0.05 in
  or more, or a rain code), snow (any snowfall or a snow code), wind (sustained 20 mph or more, or gusts 30 mph or more),
  on the race morning (7 to 11 a.m.) at the race town (mrhof.weather), or Boston's Back Bay on Patriots' Day;
- dedication: hard-weather finishes, their share of finishes with weather, the kinds faced (of five), the toughest morning;
- All-Weather: finishes in 3 or more of the 5 kinds, or 10 or more hard-weather finishes;
- Hill Climber: a finish in a race that ends on a summit (named below), until measured course climb replaces it.
Only counted finishes (not set aside) count.
"""

from __future__ import annotations

import datetime as dt
import re

KINDS = ["Heat", "Cold", "Rain", "Snow", "Wind"]
WET = re.compile(r"rain|drizzle|shower|downpour|thunder")
SUMMIT = re.compile(r"sea to summit|agamenticus|great pond mountain|mount washington|mt\.? washington", re.I)

ALL_WEATHER = ("sky", "finished in heat, cold, rain, snow or wind: three or more kinds, or ten or more such mornings")
HILL_CLIMBER = ("green", "finished a race that climbs to a summit (Sea to Summit, Mount Agamenticus, Great Pond Mountain, Mount Washington)")


def hard_kinds(w: dict | None) -> list[str]:
    if not w:
        return []
    k = []
    if (w.get("feels_max") or -99) >= 80:
        k.append("Heat")
    if w.get("feels_min") is not None and w["feels_min"] <= 25:
        k.append("Cold")
    if (w.get("rain") or 0) >= 0.05 or WET.search(w.get("sky") or ""):
        k.append("Rain")
    if (w.get("snow") or 0) > 0 or "snow" in (w.get("sky") or ""):
        k.append("Snow")
    if (w.get("wind") or 0) >= 20 or (w.get("gust") or 0) >= 30:
        k.append("Wind")
    return k


def patriots_day(y: int) -> str:
    d = dt.date(y, 4, 15)
    while d.weekday() != 0:
        d += dt.timedelta(days=1)
    return d.isoformat()


def weather_by_result(result_ids: list[int]) -> dict[int, dict]:
    from mrhof import db
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("""SELECT x.result_id, w.temp_f::FLOAT, w.feels_max_f::FLOAT, w.feels_min_f::FLOAT, w.rain_in::FLOAT, w.snow_in::FLOAT,
                          w.wind_mph::FLOAT, w.gust_mph::FLOAT, w.sky
                   FROM mrhof.race_result x JOIN mrhof.race_weather w USING (race_id) WHERE x.result_id = ANY(%s)""", (result_ids,))
    out = {r[0]: dict(zip(["temp", "feels_max", "feels_min", "rain", "snow", "wind", "gust", "sky"], r[1:])) for r in cur.fetchall()}
    conn.close()
    return out


def boston_weather(year: int) -> dict | None:
    if year < 1969:
        return None
    from mrhof import weather
    j = weather.fetch(*weather.BOSTON, patriots_day(year))
    if not j:
        return None
    m = weather.morning(j)
    return {"temp": m["temp_f"], "feels_max": m["feels_max_f"], "feels_min": m["feels_min_f"], "rain": m["rain_in"],
            "snow": m["snow_in"], "wind": m["wind_mph"], "gust": m["gust_mph"], "sky": m["sky"]}


def attach(rows: list[dict], wx: dict[int, dict]) -> None:
    for r in rows:
        if r.get("result_id") in wx:
            r["wx"] = wx[r["result_id"]]
        elif r.get("event") == "Boston Marathon" and r.get("year"):
            r["wx"] = boston_weather(int(r["year"]))


def dedication(rows: list[dict]) -> dict:
    good = [r for r in rows if r["ok"]]
    withwx = [r for r in good if r.get("wx")]
    hard = [(r, hard_kinds(r["wx"])) for r in withwx]
    hard = [(r, k) for r, k in hard if k]
    kinds = sorted({x for _, k in hard for x in k}, key=KINDS.index)
    tough = max(hard, key=lambda rk: (len(rk[1]), abs((rk[0]["wx"].get("temp") or 55) - 55)), default=None)
    out = {"with_weather": len(withwx), "hard_weather_finishes": len(hard),
           "hard_share": round(len(hard) / len(withwx), 4) if withwx else None, "kinds_faced": kinds,
           "by_kind": {k: sum(1 for _, ks in hard if k in ks) for k in KINDS}}
    if tough:
        r, k = tough
        out["toughest"] = {"event": r.get("event"), "year": r.get("year"), "kinds": k, "temp_f": r["wx"].get("temp"),
                           "feels_max_f": r["wx"].get("feels_max"), "feels_min_f": r["wx"].get("feels_min"),
                           "wind_mph": r["wx"].get("wind"), "rain_in": r["wx"].get("rain"), "snow_in": r["wx"].get("snow"),
                           "sky": r["wx"].get("sky")}
    return out


def earned(rows: list[dict], ded: dict) -> list[dict]:
    out = []
    if len(ded["kinds_faced"]) >= 3 or ded["hard_weather_finishes"] >= 10:
        out.append({"name": "All-Weather", "hue": ALL_WEATHER[0], "rule": ALL_WEATHER[1],
                    "evidence": [f"{ded['hard_weather_finishes']} hard-weather finishes",
                                 "faced " + ", ".join(k.lower() for k in ded["kinds_faced"])]})
    climbs = sorted({f"{r['event']} {r['year']}" for r in rows if r["ok"] and SUMMIT.search(r.get("event") or "")})
    if climbs:
        out.append({"name": "Hill Climber", "hue": HILL_CLIMBER[0], "rule": HILL_CLIMBER[1], "evidence": climbs[:4]})
    return out
