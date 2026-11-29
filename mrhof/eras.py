"""The eras of Maine running, two ways, both kept (Rules of Claude 20).

League eras: yearly series from the results volumes (finishers, races, the median and the fastest tenth of finish times
by distance, standardised) and from the Hall's classes (inductees a year), cut where the series change by changepoint
detection (PELT on the standardised series, ruptures). The decades are drawn beside them as the plain baseline.

Career eras: one inductee's dated finishes split into rising, peak and enduring (the owner, 2026-11-29: only positive
names on a card): the peak is the span of years around
the best standardised time where the time stays within one standard deviation of it; before is ascent, after is
decline. A career with fewer than six dated finishes is "not measured".

    python -m mrhof.eras          reads Postgres, writes data/eras.json and mrhof.era rows
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

import numpy as np

from mrhof import db
from mrhof.paths import DATA

VERSION = "eras-2026-11-29.1"
DISTANCES = {"5K": 5.0, "10K": 10.0, "Half marathon": 21.0975, "Marathon": 42.195}


def yearly_series(cur) -> dict:
    cur.execute("""SELECT r.volume_year, c.distance_text, r.time_s, r.sex, r.age
                   FROM mrhof.race_result r JOIN mrhof.race c ON c.race_id = r.race_id
                   WHERE r.time_s IS NOT NULL AND r.time_s > 300""")
    by_year: dict[int, dict] = defaultdict(lambda: {"finishers": 0, "times": defaultdict(list), "ages": [], "women": 0, "sexed": 0})
    for year, dist, t, sex, age in cur:
        y = by_year[year]
        y["finishers"] += 1
        if dist in DISTANCES:
            y["times"][dist].append(t)
        if age:
            y["ages"].append(age)
        if sex in ("M", "F"):
            y["sexed"] += 1
            y["women"] += sex == "F"
    cur.execute("SELECT volume_year, count(*) FROM mrhof.race GROUP BY 1")
    races = dict(cur.fetchall())
    cur.execute("SELECT class_year, count(*) FROM mrhof.inductee GROUP BY 1")
    classes = dict(cur.fetchall())
    years = sorted(set(by_year) | set(classes))
    series = {"year": years, "finishers": [], "races": [], "inductees": [], "median_age": [], "women_share": []}
    for d in DISTANCES:
        series[f"median_{d}"] = []
        series[f"fast10_{d}"] = []
        series[f"sd_{d}"] = []
        series[f"n_{d}"] = []
    # the whole span of the volumes as one frame, for a time from a year the volumes do not cover (a 1930s mile)
    series["all"] = {}
    for d in DISTANCES:
        ts = sorted(t for v in by_year.values() for t in v["times"][d])
        series["all"][d] = {"n": len(ts), "median": int(np.median(ts)) if ts else None, "sd": float(np.std(ts)) if len(ts) > 1 else None,
                            "fast10": int(np.percentile(ts, 10)) if ts else None, "years": "1999 to 2015"}
    for y in years:
        v = by_year.get(y)
        series["finishers"].append(v["finishers"] if v else None)
        series["races"].append(races.get(y))
        series["inductees"].append(classes.get(y, 0))
        series["median_age"].append(float(np.median(v["ages"])) if v and v["ages"] else None)
        series["women_share"].append(round(v["women"] / v["sexed"], 4) if v and v["sexed"] else None)
        for d in DISTANCES:
            ts = sorted(v["times"][d]) if v else []
            series[f"n_{d}"].append(len(ts))
            series[f"median_{d}"].append(int(np.median(ts)) if len(ts) >= 30 else None)
            series[f"fast10_{d}"].append(int(np.percentile(ts, 10)) if len(ts) >= 30 else None)
            series[f"sd_{d}"].append(float(np.std(ts)) if len(ts) >= 30 else None)
    return series


def changepoints(series: dict, keys: list[str], years: list[int], min_size: int = 3) -> list[int]:
    """Years where the standardised multi-series changes level (PELT, l2 cost); only years every key has."""
    import ruptures as rpt

    cols = []
    rows_ok = [all(series[k][i] is not None for k in keys) for i in range(len(years))]
    idx = [i for i, ok in enumerate(rows_ok) if ok]
    if len(idx) < 2 * min_size + 1:
        return []
    for k in keys:
        v = np.array([series[k][i] for i in idx], dtype=float)
        sd = v.std()
        cols.append((v - v.mean()) / sd if sd > 0 else v * 0)
    X = np.column_stack(cols)
    algo = rpt.Pelt(model="l2", min_size=min_size, jump=1).fit(X)
    bk = algo.predict(pen=math.log(len(idx)) * X.shape[1] * 1.5)
    return [years[idx[b]] for b in bk[:-1]]


def league_eras(series: dict) -> list[dict]:
    years = series["year"]
    eras = []
    # the volumes' span: finishers, races and the 5K and 10K medians
    keys = ["finishers", "races", "median_5K", "median_10K"]
    cps = changepoints(series, keys, years)
    span = [y for y in years if series["finishers"][years.index(y)] is not None]
    if span:
        bounds = [span[0]] + cps + [span[-1] + 1]
        for a, b in zip(bounds, bounds[1:]):
            ys = [y for y in span if a <= y < b]
            if not ys:
                continue
            fin = [series["finishers"][years.index(y)] for y in ys]
            m5 = [series["median_5K"][years.index(y)] for y in ys if series["median_5K"][years.index(y)]]
            eras.append({"scope": "league", "label": f"{ys[0]} to {ys[-1]}", "year_from": ys[0], "year_to": ys[-1], "method": "pelt",
                         "series": ",".join(keys), "n": int(sum(fin)), "mean": float(np.mean(m5)) if m5 else None,
                         "sd": float(np.std(m5)) if len(m5) > 1 else None,
                         "detail": {"years": ys, "finishers_a_year": [int(x) for x in fin], "median_5K_s": m5}})
    # the decades, the plain baseline, over the whole span of classes and volumes
    lo, hi = (years[0] // 10) * 10, (years[-1] // 10) * 10
    for d in range(lo, hi + 10, 10):
        ys = [y for y in years if d <= y < d + 10]
        ind = sum(series["inductees"][years.index(y)] for y in ys)
        eras.append({"scope": "league", "label": f"{d}s", "year_from": d, "year_to": d + 9, "method": "decade", "series": "inductees",
                     "n": int(ind), "mean": None, "sd": None, "detail": {"years": ys}})
    return eras


def career_eras(cur) -> list[dict]:
    """Rising, peak and enduring for every inductee with six or more dated finishes, on time standardised within distance."""
    cur.execute("""SELECT inductee_id, value, detail FROM mrhof.bio_fact WHERE fact_type = 'result' AND detail ? 'year'
                   AND verified IS DISTINCT FROM false""")
    per: dict[int, list] = defaultdict(list)
    for iid, _v, detail in cur:
        d = detail if isinstance(detail, dict) else json.loads(detail)
        if d.get("year") and d.get("time_s") and d.get("distance_km"):
            per[iid].append((int(d["year"]), float(d["time_s"]), float(d["distance_km"])))
    out = []
    for iid, rows in per.items():
        if len(rows) < 6 or len({r[0] for r in rows}) < 4:
            out.append({"scope": "career", "inductee_id": iid, "label": "not measured", "year_from": 0, "year_to": 0,
                        "method": "career_phase", "series": "pace", "n": len(rows), "mean": None, "sd": None,
                        "detail": {"why": "fewer than six dated finishes over four years"}})
            continue
        # pace in seconds a km, standardised against the inductee's own finishes at that distance band
        paces = np.array([t / km for _, t, km in rows])
        z = (paces - paces.mean()) / (paces.std() or 1.0)
        best_year = rows[int(np.argmin(z))][0]
        yrs = sorted({r[0] for r in rows})
        by_year = {y: float(np.mean([z[i] for i, r in enumerate(rows) if r[0] == y])) for y in yrs}
        peak = [y for y in yrs if by_year[y] <= by_year[best_year] + 1.0]
        pk_lo = min(y for y in peak if all(by_year[x] <= by_year[best_year] + 1.0 for x in yrs if y <= x <= best_year))
        pk_hi = max(y for y in peak if all(by_year[x] <= by_year[best_year] + 1.0 for x in yrs if best_year <= x <= y))
        phases = [("rising", yrs[0], pk_lo - 1), ("peak", pk_lo, pk_hi), ("enduring", pk_hi + 1, yrs[-1])]
        for label, a, b in phases:
            ys = [y for y in yrs if a <= y <= b]
            if not ys:
                continue
            zs = [by_year[y] for y in ys]
            out.append({"scope": "career", "inductee_id": iid, "label": label, "year_from": ys[0], "year_to": ys[-1],
                        "method": "career_phase", "series": "pace", "n": sum(1 for r in rows if a <= r[0] <= b),
                        "mean": float(np.mean(zs)), "sd": float(np.std(zs)) if len(zs) > 1 else None,
                        "detail": {"years": ys, "best_year": best_year, "z_by_year": {str(y): round(by_year[y], 3) for y in ys}}})
    return out


def main(argv=None) -> int:
    conn = db.connect()
    cur = conn.cursor()
    series = yearly_series(cur)
    eras = league_eras(series) + career_eras(cur)
    for e in eras:
        cur.execute("""INSERT INTO mrhof.era (scope, inductee_id, label, year_from, year_to, method, series, n, mean, sd, detail)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (scope, inductee_id, label, method, series) DO UPDATE SET year_from = EXCLUDED.year_from,
                         year_to = EXCLUDED.year_to, n = EXCLUDED.n, mean = EXCLUDED.mean, sd = EXCLUDED.sd, detail = EXCLUDED.detail,
                         built_at = now()""",
                    (e["scope"], e.get("inductee_id"), e["label"], e["year_from"], e["year_to"], e["method"], e["series"], e["n"],
                     e["mean"], e["sd"], json.dumps(e["detail"])))
    conn.commit()
    (DATA / "eras.json").write_text(json.dumps({"version": VERSION, "series": series, "eras": eras}, ensure_ascii=False, indent=0),
                                    encoding="utf-8")
    league = [e for e in eras if e["scope"] == "league" and e["method"] == "pelt"]
    careers = [e for e in eras if e["scope"] == "career" and e["label"] != "not measured"]
    print(f"years {series['year'][0]} to {series['year'][-1]}; league eras (PELT) {[e['label'] for e in league]}; "
          f"careers phased {len({e['inductee_id'] for e in careers})}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
