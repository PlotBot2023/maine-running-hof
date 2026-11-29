"""Race-morning weather for every dated race with a town (the owner, 2026-11-29: "the weather report that day for that
area", "Let's measure dedication by weather conditions"). Issue #7.

Source: Open-Meteo's historical weather (archive-api.open-meteo.com, the ERA5 reanalysis, about 9 to 25 km cells, free,
no key; Open-Meteo asks for attribution, CC BY 4.0). Place: the town's centre from the Census towns file
(data/maine_towns.json); a town printed with noise ("Kilometers Norway") is matched on its last words. Time: race start
times are not printed, so the morning, 7 to 11 a.m. Eastern, stands for the race: the mean and the highest "feels like"
temperature, the rain and snow that fell, the strongest wind and the commonest weather code. Every answer is cached on
disk (one file per town and day), so an interrupted run loses nothing, and rows are upserted into mrhof.race_weather.

    python -m mrhof.weather            fetch what is missing and load
"""

from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from mrhof import db
from mrhof.paths import DATA

CACHE = Path(os.environ.get("LOCALAPPDATA", ".")) / "SportsAnalytics" / "mrhof" / "weather"
CURL = r"C:\Program Files\Git\mingw64\bin\curl.exe"
URL = ("https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={d}&end_date={d}"
       "&hourly=temperature_2m,apparent_temperature,precipitation,rain,snowfall,wind_speed_10m,wind_gusts_10m,relative_humidity_2m,weather_code"
       "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=America%2FNew_York")
SOURCE = "Open-Meteo historical weather (ERA5 reanalysis), archive-api.open-meteo.com, CC BY 4.0"
BOSTON = (42.3496, -71.0786)
# WMO weather codes in plain words
WORDS = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "freezing fog", 51: "light drizzle",
         53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain",
         65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
         80: "showers", 81: "showers", 82: "downpours", 85: "snow showers", 86: "snow showers", 95: "thunderstorms",
         96: "thunderstorms with hail", 99: "thunderstorms with hail"}

DDL = """CREATE TABLE IF NOT EXISTS mrhof.race_weather (
    race_id INTEGER PRIMARY KEY REFERENCES mrhof.race(race_id), race_date DATE NOT NULL, town TEXT NOT NULL,
    lat NUMERIC(8,5), lon NUMERIC(8,5), temp_f NUMERIC(5,1), feels_max_f NUMERIC(5,1), feels_min_f NUMERIC(5,1),
    humidity NUMERIC(5,1), rain_in NUMERIC(6,3), snow_in NUMERIC(6,3), wind_mph NUMERIC(5,1), gust_mph NUMERIC(5,1),
    weather_code INTEGER, sky TEXT, day_high_f NUMERIC(5,1), day_low_f NUMERIC(5,1), time_window TEXT NOT NULL, source TEXT NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT now())"""


def towns() -> dict[str, tuple[float, float]]:
    t = json.loads((DATA / "maine_towns.json").read_text(encoding="utf-8"))["towns"]
    out = {}
    for x in sorted(t, key=lambda x: -x.get("area_km2", 0)):      # the bigger of two same-named places wins
        out.setdefault(x["name"].lower(), (x["lat"], x["lon"]))
    return out


def place(town: str, state: str, tw: dict) -> tuple[float, float] | None:
    if not town:
        return None
    if (state or "ME").upper() not in ("ME", ""):
        return BOSTON if town.lower() == "boston" else None
    words = re.sub(r"[^A-Za-z .'-]", " ", town).split()
    for k in range(min(3, len(words)), 0, -1):                   # "Kilometers Norway" -> Norway, "Cape Elizabeth" kept whole
        key = " ".join(words[-k:]).lower()
        if key in tw:
            return tw[key]
    return None


def fetch(lat: float, lon: float, d: str) -> dict | None:
    f = CACHE / f"{lat:.3f}_{lon:.3f}_{d}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for wait in (1, 4, 15, 60):
        r = subprocess.run([CURL, "-s", "-A", "maine-running-hof/1.0", URL.format(lat=lat, lon=lon, d=d)],
                           capture_output=True, text=True, timeout=60)
        try:
            j = json.loads(r.stdout)
        except json.JSONDecodeError:
            j = {}
        if "hourly" in j:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(j), encoding="utf-8")
            return j
        time.sleep(wait)                                          # a busy minute at the service: wait and ask again
    return None


def morning(j: dict) -> dict:
    h = j["hourly"]
    idx = [i for i, t in enumerate(h["time"]) if 7 <= int(t[11:13]) <= 11]
    pick = lambda k: [h[k][i] for i in idx if h[k][i] is not None]
    temp, feels = pick("temperature_2m"), pick("apparent_temperature")
    codes = collections.Counter(pick("weather_code"))
    wet = [c for c in codes if c >= 51]
    code = max(wet, key=lambda c: (codes[c], c)) if wet else (codes.most_common(1)[0][0] if codes else None)
    allt = [x for x in h["temperature_2m"] if x is not None]
    return {"temp_f": round(sum(temp) / len(temp), 1) if temp else None, "feels_max_f": max(feels) if feels else None,
            "feels_min_f": min(feels) if feels else None,
            "humidity": round(sum(pick("relative_humidity_2m")) / max(1, len(pick("relative_humidity_2m"))), 1),
            "rain_in": round(sum(pick("rain")), 3), "snow_in": round(sum(pick("snowfall")), 3),
            "wind_mph": max(pick("wind_speed_10m") or [0]), "gust_mph": max(pick("wind_gusts_10m") or [0]),
            "weather_code": code, "sky": WORDS.get(code, ""), "day_high_f": max(allt) if allt else None,
            "day_low_f": min(allt) if allt else None}


def main(argv=None) -> int:
    tw = towns()
    conn = db.connect()
    cur = conn.cursor()
    cur.execute(DDL)
    conn.commit()
    cur.execute("""SELECT race_id, race_date::TEXT, town, state FROM mrhof.race r WHERE race_date IS NOT NULL
                   AND NOT EXISTS (SELECT 1 FROM mrhof.race_weather w WHERE w.race_id = r.race_id) ORDER BY race_date""")
    todo = cur.fetchall()
    cols = ["temp_f", "feels_max_f", "feels_min_f", "humidity", "rain_in", "snow_in", "wind_mph", "gust_mph", "weather_code",
            "sky", "day_high_f", "day_low_f"]
    sql = (f"INSERT INTO mrhof.race_weather (race_id, race_date, town, lat, lon, {', '.join(cols)}, time_window, source) "
           f"VALUES (%s, %s, %s, %s, %s, {', '.join(['%s'] * len(cols))}, %s, %s) ON CONFLICT (race_id) DO UPDATE SET "
           + ", ".join(f"{c} = EXCLUDED.{c}" for c in cols) + ", loaded_at = now()")
    done = skipped = failed = 0
    for i, (rid, d, town, state) in enumerate(todo):
        p = place(town or "", state or "", tw)
        if not p:
            skipped += 1
            continue
        j = fetch(p[0], p[1], d)
        if not j:
            failed += 1
            continue
        m = morning(j)
        cur.execute(sql, [rid, d, town, p[0], p[1]] + [m[c] for c in cols] + ["7 to 11 a.m. Eastern", SOURCE])
        done += 1
        if done % 50 == 0:
            conn.commit()
            print(f"{i + 1} of {len(todo)}: {done} loaded, {skipped} with no town to place, {failed} not answered", flush=True)
    conn.commit()
    conn.close()
    print(f"race weather: {done} loaded, {skipped} with no town to place, {failed} not answered, of {len(todo)} to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
