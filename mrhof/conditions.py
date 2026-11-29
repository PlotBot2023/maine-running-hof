"""Race conditions: the weather during each runner's own race (issue 7, amended 2026-11-29; the owner: "during?",
"instead of the morning of", "or race conditions? we should measure the difference in temp, rain, wind speed,
humidity, etc").

From the start to the start plus the runner's finish time, read from the Open-Meteo hourly record that mrhof.weather
already keeps per town and day (interpolated between hours): temperature, feels-like, humidity and wind at the start
and at the finish and the change between them, the highest wind and gust, and the rain and snow that fell while they ran.

Start time: the time printed in the race's title lines when there is one between 6 a.m. and 8 p.m.; otherwise 9 a.m.,
marked "assumed". Boston: noon through 2006, 10 a.m. (first wave) from 2007, as the B.A.A. announced for 2007.
"""

from __future__ import annotations

import re

from mrhof import weather

_T = re.compile(r"(?<![\d:])(\d{1,2})(?::(\d\d))?\s+(a\.\s?m\.?|p\.\s?m\.?|A\.M\.|P\.M\.|AM|PM)\b")
WET = re.compile(r"rain|drizzle|shower|downpour|thunder")
SEVERITY = {c: i for i, c in enumerate([0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 80, 63, 81, 65, 82, 66, 67, 71, 85, 73, 86,
                                         75, 77, 95, 96, 99])}


def printed_start(title_lines: list[str] | None, date_text: str | None) -> float | None:
    """The start hour printed in a race's title lines, 6 a.m. to 8 p.m.; None when none is printed."""
    text = " | ".join(title_lines or []) + " " + (date_text or "")
    for m in _T.finditer(text):
        before = text[max(0, m.start() - 40):m.start()].lower()
        if "posted" in before or "updated" in before or "printed" in before:
            continue
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3).lower()
        if h > 12 or mi > 59:
            continue
        h = h % 12 + (12 if ap.startswith("p") else 0)
        t = h + mi / 60
        if 6 <= t <= 20:
            return t
    return None


def boston_start(year: int) -> float:
    return 12.0 if year <= 2006 else 10.0


def _at(series: list, t: float):
    """Linear between the hours around t (t in hours after midnight)."""
    i = int(t)
    if i >= len(series) - 1:
        return series[-1]
    a, b = series[i], series[i + 1]
    if a is None or b is None:
        return a if a is not None else b
    return a + (b - a) * (t - i)


def during(j: dict, start: float, seconds: int) -> dict:
    """Race conditions from the cached hourly record j, for a race run from `start` (hours) for `seconds`."""
    h = j["hourly"]
    end = min(23.99, start + seconds / 3600)
    hours = [i for i in range(len(h["time"])) if i + 1 > start and i < end] or [int(start)]

    def share(i):                                  # the part of hour i the runner was out
        return max(0.0, min(i + 1, end) - max(i, start))

    def r1(x):
        return None if x is None else round(x, 1)

    temp0, temp1 = _at(h["temperature_2m"], start), _at(h["temperature_2m"], end)
    feel0, feel1 = _at(h["apparent_temperature"], start), _at(h["apparent_temperature"], end)
    hum0, hum1 = _at(h["relative_humidity_2m"], start), _at(h["relative_humidity_2m"], end)
    wind0, wind1 = _at(h["wind_speed_10m"], start), _at(h["wind_speed_10m"], end)
    feels = [x for x in (feel0, feel1, *[h["apparent_temperature"][i] for i in hours]) if x is not None]
    codes = [h["weather_code"][i] for i in hours if h["weather_code"][i] is not None]
    code = max(codes, key=lambda c: SEVERITY.get(c, 0)) if codes else None
    return {
        "start_h": round(start, 2), "finish_h": round(end, 2),
        "temp_start": r1(temp0), "temp_finish": r1(temp1), "temp_change": r1(temp1 - temp0) if None not in (temp0, temp1) else None,
        "feels_start": r1(feel0), "feels_finish": r1(feel1), "feels_max": r1(max(feels)) if feels else None,
        "feels_min": r1(min(feels)) if feels else None,
        "hum_start": r1(hum0), "hum_finish": r1(hum1), "hum_change": r1(hum1 - hum0) if None not in (hum0, hum1) else None,
        "wind_start": r1(wind0), "wind_finish": r1(wind1), "wind_change": r1(wind1 - wind0) if None not in (wind0, wind1) else None,
        "wind_max": r1(max([h["wind_speed_10m"][i] or 0 for i in hours] + [wind0 or 0, wind1 or 0])),
        "gust_max": r1(max(h["wind_gusts_10m"][i] or 0 for i in hours)),
        "rain_during": round(sum((h["rain"][i] or 0) * share(i) for i in hours), 3),
        "snow_during": round(sum((h["snowfall"][i] or 0) * share(i) for i in hours), 3),
        "weather_code": code, "sky": weather.WORDS.get(code, ""),
    }


def hard_kinds(c: dict | None) -> list[str]:
    """Hard weather in the race conditions (issue 7, amended): heat, cold, rain, snow, wind."""
    if not c:
        return []
    k = []
    if (c.get("feels_max") or -99) >= 80:
        k.append("Heat")
    if c.get("feels_min") is not None and c["feels_min"] <= 25:
        k.append("Cold")
    if (c.get("rain_during") or 0) >= 0.05 or WET.search(c.get("sky") or ""):
        k.append("Rain")
    if (c.get("snow_during") or 0) > 0 or "snow" in (c.get("sky") or ""):
        k.append("Snow")
    if (c.get("wind_max") or 0) >= 20 or (c.get("gust_max") or 0) >= 30:
        k.append("Wind")
    return k


def race_starts() -> dict[int, tuple[float, str, float, float, str]]:
    """race_id -> (start hour, "printed" or "assumed", lat, lon, date) for every race with weather."""
    from mrhof import db
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("""SELECT r.race_id, r.title_lines, r.date_text, w.lat::FLOAT, w.lon::FLOAT, w.race_date::TEXT
                   FROM mrhof.race r JOIN mrhof.race_weather w USING (race_id)""")
    out = {}
    for rid, tl, dt, lat, lon, d in cur.fetchall():
        s = printed_start(tl, dt)
        out[rid] = (s if s is not None else 9.0, "printed" if s is not None else "assumed", lat, lon, d)
    conn.close()
    return out


def for_finish(start: tuple, seconds: int) -> dict | None:
    s, how, lat, lon, d = start
    j = weather.fetch(lat, lon, d)
    if not j:
        return None
    c = during(j, s, seconds)
    c["start_source"] = how
    return c


def for_boston(year: int, seconds: int) -> dict | None:
    if year < 1969:
        return None
    from mrhof.dedication import patriots_day
    j = weather.fetch(*weather.BOSTON, patriots_day(year))
    if not j:
        return None
    c = during(j, boston_start(year), seconds)
    c["start_source"] = "B.A.A. start time"
    return c


# ---- the wave and corral estimator (the owner, 2026-11-29: "Do it by wave for marathons or big races", "Make a wave
# conditioning estimator", "factor in their finish times?") ----
# Each runner's own start moment = the race's start + their wave's offset + the time from the gun to the start line.
# The gun-to-line time is printed (gun minus net, or Boston's official minus net) or estimated from data/start_delay.json:
# the median delay in races that print both, by field size and the runner's place in the field (their finish time's
# rank, since faster runners line up nearer the front). Boston waves: B.A.A. schedules as reported (2007 to 2010 two waves
# 10:00 and 10:30; 2011 and 2012 three from 10:00, gaps taken as 20 minutes; 2017 on four at 10:00, 10:25, 10:50, 11:15
# by bib in blocks of 8,000); 2013 to 2016 not confirmed: three waves 20 minutes apart, labelled approximate. With no
# bib, the wave comes from the runner's place share, since waves are seeded by qualifying time.
import json as _json

from mrhof.paths import DATA as _DATA

BOSTON_WAVES = {**{y: ([10.0, 10.5], "B.A.A. two waves") for y in range(2007, 2011)},
                **{y: ([10.0, 10 + 20 / 60, 10 + 40 / 60], "B.A.A. three waves, 20-minute gaps approximate") for y in (2011, 2012)},
                **{y: ([10.0, 10 + 20 / 60, 10 + 40 / 60], "waves not confirmed for this year: three, 20 minutes apart, approximate")
                   for y in range(2013, 2017)},
                **{y: ([10.0, 10 + 25 / 60, 10 + 50 / 60, 11.25], "B.A.A. four waves by bib") for y in range(2017, 2026)}}
_DELAY = None


def delay_estimate(field: int | None, place: int | None) -> tuple[float, str] | None:
    """Estimated seconds from the gun to the start line for a runner in `place` of `field` finishers."""
    global _DELAY
    if not field or not place:
        return None
    if _DELAY is None:
        _DELAY = _json.loads((_DATA / "start_delay.json").read_text(encoding="utf-8"))
    b = next(i for i in range(4) if _DELAY["bands"][i] <= field < _DELAY["bands"][i + 1])
    dec = min(9, int(10 * (place - 1) / field))
    cell = _DELAY["cells"].get(f"{b}-{dec}")
    if not cell:
        return None
    return float(cell["median"]), f"estimated: median of {cell['n']:,} runners at that place in fields that size ({cell['p25']} to {cell['p75']} s)"


def runner_start(race_start: float, gun: int | None, net: int | None, field: int | None, place: int | None) -> tuple[float, str]:
    """A runner's own start (hours) in a one-gun race, and how it was found."""
    if gun and net and 0 <= gun - net < 1800:
        return race_start + (gun - net) / 3600, "gun minus net, printed"
    est = delay_estimate(field, place)
    if est:
        return race_start + est[0] / 3600, est[1]
    return race_start, "the gun"


def boston_runner_start(year: int, bib: str | None, place: int | None, field: int | None, official: int | None,
                        net: int | None) -> tuple[float, str]:
    """A Boston runner's own start: noon (to 2006) or their wave (from 2007), plus official minus net when printed."""
    if year <= 2006:
        base, how = 12.0, "noon start"
    else:
        waves, note = BOSTON_WAVES.get(year, ([10.0], "first wave"))
        n = len(waves)
        b = int(bib) if bib and str(bib).isdigit() else None
        # bibs go out in order of qualifying time, fastest first (the owner, 2026-11-29: "We do avg qualifying by bib
        # number?"): the bib is the runner's place in the line-up, so it sets the wave and the place inside it
        if b and year >= 2017:
            k, inside = min(n - 1, b // 8000), (b % 8000) / 8000
            how = f"wave {k + 1} by bib, {note}"
        elif b and field:
            share = min(0.999, b / field)
            k, inside = min(n - 1, int(n * share)), (n * share) % 1
            how = f"wave {k + 1} by bib rank, {note}"
        elif place and field:
            share = (place - 1) / field
            k, inside = min(n - 1, int(n * share)), (n * share) % 1
            how = f"wave {k + 1} from finishing place, {note}"
        else:
            k, inside, how = 0, None, f"wave not known, first wave, {note}"
        base = waves[k]
    if official and net and 0 <= official - net < 1800:
        return base + (official - net) / 3600, how + "; corral time printed"
    if year <= 2006:
        b = int(bib) if bib and str(bib).isdigit() else None
        inside = (b / field) if b and field else ((place - 1) / field if place and field else None)
    if inside is None:
        return base, how
    est = delay_estimate(8000, int(inside * 8000) + 1)          # a wave or a noon field: thousands across the line
    return (base + est[0] / 3600, how + "; corral time estimated from the place in the line-up") if est else (base, how)
