"""Road age grading with the 2025 standards of Alan Jones and Tom Bernhard, approved by USATF Masters Long Distance
Running on 2025-01-10 (github.com/AlanLyttonJones/Age-Grade-Tables, "2025 Files", CC0 1.0; the owner's yes of
2026-11-29). The spreadsheets sit in data/agegrade/; this module turns their "AgeStanSec" sheet (the age standard in
seconds, for each age 5 to 100 and each road distance) into data/agegrade/road_standards_2025.json once.

Age grade = the age standard / the runner's time. 100 percent is the world best for that age and sex; a time over 100
percent is a reading slip. A distance between two columns is interpolated on the log of the distance, as the tables'
own readme does.

    python -m mrhof.agegrade        writes road_standards_2025.json from the two spreadsheets
"""

from __future__ import annotations

import json
import math
import sys
from functools import lru_cache

from mrhof.paths import DATA

DIR = DATA / "agegrade"
OUT = DIR / "road_standards_2025.json"
SOURCE = ("Alan Jones and Tom Bernhard, 2025 road age-grading standards (USATF Masters Long Distance Running, approved "
          "2025-01-10), github.com/AlanLyttonJones/Age-Grade-Tables, CC0")


def build() -> dict:
    import openpyxl
    out = {"source": SOURCE}
    for sex, f in (("M", "maleRoad2025.xlsx"), ("F", "femaleRoad2025.xlsx")):
        ws = openpyxl.load_workbook(DIR / f, read_only=True, data_only=True)["AgeStanSec"]
        rows = list(ws.iter_rows(values_only=True))
        km = [float(x) for x in rows[2][1:] if x is not None]
        ages = {}
        for r in rows[4:]:
            if isinstance(r[0], (int, float)) and r[1] is not None:
                ages[str(int(r[0]))] = [float(x) for x in r[1:1 + len(km)]]
        out[sex] = {"km": km, "ages": ages, "version": rows[0][0]}
    OUT.write_text(json.dumps(out), encoding="utf-8")
    return out


@lru_cache(maxsize=1)
def table() -> dict:
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else build()


def standard_s(sex: str, age: int, km: float) -> float | None:
    t = table().get(sex)
    if not t or not km:
        return None
    row = t["ages"].get(str(int(max(5, min(100, age)))))
    if not row:
        return None
    ks = t["km"]
    if km <= ks[0]:
        return row[0] * (km / ks[0]) ** 1.06
    for i in range(1, len(ks)):
        if km <= ks[i]:
            u = (math.log(km) - math.log(ks[i - 1])) / (math.log(ks[i]) - math.log(ks[i - 1]))
            return row[i - 1] * (1 - u) + row[i] * u
    return row[-1] * (km / ks[-1]) ** 1.06


def age_grade(sex: str | None, age: int | None, km: float | None, time_s: float | None) -> float | None:
    if sex not in ("M", "F") or not age or not km or not time_s:
        return None
    s = standard_s(sex, age, km)
    return round(s / time_s, 4) if s else None


if __name__ == "__main__":
    t = build()
    print("standards written:", {k: len(v["ages"]) for k, v in t.items() if k in ("M", "F")}, "ages;", OUT)
    print("check: man 64, 10K in 41:35 ->", age_grade("M", 64, 10.0, 2495))
    sys.exit(0)
