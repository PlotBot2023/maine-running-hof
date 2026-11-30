"""Course maps with elevation (issue #6, item 9; the owner, 2026-11-29: "elevation", then "Yes, top 25").

A course is built from a recipe in data/courses/recipes/<key>.json, written by hand from the race's own words and map:

    {"key": "beach to beacon", "name": "Beach to Beacon 10K", "race_keys": ["beach to beacon"],
     "years": "1998 to today", "distance_m": 10000,
     "sources": [{"url": "...", "what": "course roads and elevation figures"}],
     "method": "ways",                     # "ways": OpenStreetMap road lines joined in order; "route": foot routing
     "ways": [11407297, 1444544048, ...],  # method "ways": the OSM way ids in running order
     "points": [[lat, lon], ...],          # method "route": start, the turns, finish (lat, lon)
     "profile": "foot",                    # method "route": "foot" or "car" (the car router keeps to main roads)
     "anchor": "finish",                   # keep this end fixed and trim the other to distance_m ("start", "finish", "none")
     "loop": false,                        # true when the course finishes where it starts
     "official": {"start_ft": 50, "finish_ft": 25, "high_ft": 100, "low_ft": 20, "miles": [[lat, lon], ...]},
     "notes": "anything a reader should know: where the trace is uncertain, years the course differed"}

`build(recipe)` traces the line, samples it every 25 m, asks the U.S. Geological Survey's 3D Elevation Program for the
ground height at each sample (1 m survey where flown; one batch call per 80 points), measures the climb, compares the
result with every figure the race publishes, and writes data/courses/<file>.json. A recipe with "status": "not found"
writes a record saying what was searched and that no course is drawn; nothing is guessed.

Sources: OpenStreetMap (road lines, ODbL), its Overpass servers and the FOSSGIS foot and car routers; USGS 3DEP
(public domain). Every answer is cached under %LOCALAPPDATA%\\SportsAnalytics\\mrhof\\courses, so a rebuild needs no network.

    python -m mrhof.courses                    build every recipe
    python -m mrhof.courses --key "boston marathon"
    python -m mrhof.courses --summary          one line per course
    python -m mrhof.courses --roads "Shore Road|ME 77" --bbox 43.55,-70.27,43.65,-70.19     list road pieces for a recipe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from mrhof.paths import DATA, HOME

RECIPES = DATA / "courses" / "recipes"
OUT = DATA / "courses"
CACHE = HOME / "courses"
UA = "maine-running-hof/1.0 (course maps)"
OVERPASS = ["https://overpass.kumi.systems/api/interpreter", "https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]
ROUTER = "https://routing.openstreetmap.de/routed-{p}/route/v1/{p}/{pts}?overview=full&geometries=geojson&steps=true"
USGS = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/getSamples"
FT = 3.28084
STEP = 25.0           # metres between height samples
CLIMB_MIN = 1.0       # a rise counts once it reaches 1 m (about 3 ft) after smoothing: survey noise stays out


# --------------------------------------------------------------------------------------------------- network + cache
def _curl(url: str, data: str | None = None, timeout: int = 120) -> str:
    cmd = ["curl", "-s", "--max-time", str(timeout), "-A", UA]
    if data is not None:
        cmd += ["--data-binary", data, "-H", "Content-Type: application/x-www-form-urlencoded"]
    return subprocess.run(cmd + [url], capture_output=True, text=True, encoding="utf-8").stdout


def _cached(kind: str, key: str, fetch) -> dict:
    """One JSON answer per request, kept on disk, so every course rebuilds offline and the same every time."""
    f = CACHE / kind / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    ans = fetch()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(ans), encoding="utf-8")
    return ans


def overpass(query: str) -> dict:
    """An Overpass answer, trying each public server with a growing wait (they turn queries away when busy)."""
    def get():
        body = urllib.parse.urlencode({"data": query})
        for attempt in range(6):
            for url in OVERPASS:
                out = _curl(url, body, 150)
                if out.lstrip().startswith("{"):
                    return json.loads(out)
            time.sleep(15 * (attempt + 1))
        raise RuntimeError("Overpass servers busy; try again later")
    return _cached("osm", query, get)


def way_geometry(ids: list[int]) -> dict[int, list[tuple[float, float]]]:
    q = f"[out:json][timeout:90];way(id:{','.join(str(i) for i in ids)});out geom;"
    return {e["id"]: [(p["lat"], p["lon"]) for p in e["geometry"]]
            for e in overpass(q)["elements"] if e["type"] == "way" and e.get("geometry")}


def route(points: list[list[float]], profile: str = "foot") -> list[tuple[float, float]]:
    pts = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
    url = ROUTER.format(p=profile, pts=pts)
    ans = _cached("route", url, lambda: json.loads(_curl(url, timeout=90)))
    if ans.get("code") != "Ok":
        raise RuntimeError(f"router: {ans.get('code')} {ans.get('message', '')}")
    return [(la, lo) for lo, la in ans["routes"][0]["geometry"]["coordinates"]]


def heights_m(points: list[tuple[float, float]], size: int = 80) -> list[float | None]:
    """USGS 3DEP ground heights in metres, one batch call per `size` points, each batch cached."""
    out: list[float | None] = []
    for i in range(0, len(points), size):
        chunk = [(round(la, 6), round(lo, 6)) for la, lo in points[i:i + size]]
        geom = json.dumps({"points": [[lo, la] for la, lo in chunk], "spatialReference": {"wkid": 4326}})
        body = urllib.parse.urlencode({"geometry": geom, "geometryType": "esriGeometryMultipoint",
                                       "returnFirstValueOnly": "true", "f": "json"})

        def get(body=body):
            for attempt in range(5):
                try:
                    return json.loads(_curl(USGS, body, 180))
                except ValueError:
                    time.sleep(5 * (attempt + 1))
            raise RuntimeError("USGS elevation service did not answer")
        ans = _cached("usgs", body, get)
        vals: list[float | None] = [None] * len(chunk)
        for s in ans.get("samples", []):
            try:
                vals[s["locationId"]] = float(s["value"])
            except (TypeError, ValueError):
                pass
        out += vals
    return out


# --------------------------------------------------------------------------------------------------- geometry
def hav(a, b) -> float:
    r = 6371008.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * r * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def cum(line) -> list[float]:
    d = [0.0]
    for a, b in zip(line, line[1:]):
        d.append(d[-1] + hav(a, b))
    return d


def chain(pieces: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    """Join road lines in running order: each runs from its point nearest the line so far to its point nearest the
    next piece, so a long road is used only between the turns that matter."""
    line: list[tuple[float, float]] = []
    for k, g in enumerate(pieces):
        if not line:   # the first piece starts at its end farthest from the next piece
            a = max(range(len(g)), key=lambda j: min(hav(g[j], q) for q in pieces[1])) if len(pieces) > 1 else 0
        else:
            a = min(range(len(g)), key=lambda j: hav(g[j], line[-1]))
        if k + 1 < len(pieces):
            b = min(range(len(g)), key=lambda j: min(hav(g[j], q) for q in pieces[k + 1]))
        else:
            b = len(g) - 1 if a == 0 else 0 if a == len(g) - 1 else max((0, len(g) - 1), key=lambda j: abs(j - a))
        seg = g[a:b + 1] if a <= b else g[b:a + 1][::-1]
        line += seg if not line else (seg[1:] if hav(seg[0], line[-1]) < 1 else seg)
    return line


def stitch(pieces: list[list[tuple[float, float]]], gap_m: float = 40.0) -> list[tuple[float, float]]:
    """Link whole road pieces end to end, starting from the first: at each step the unused piece with an end nearest
    the line's end comes next, turned round if it has to be. A route's members are not always stored in running
    order. A piece that would leave a gap over `gap_m` is left out (a second carriageway, a spur) and linking stops
    when only such pieces remain."""
    left = [list(g) for g in pieces[1:]]
    line = list(pieces[0])
    while left:
        best = min(((min(hav(g[0], line[-1]), hav(g[-1], line[-1])), i) for i, g in enumerate(left)))
        if best[0] > gap_m:
            break
        g = left.pop(best[1])
        if hav(g[-1], line[-1]) < hav(g[0], line[-1]):
            g = g[::-1]
        line += g[1:] if hav(g[0], line[-1]) < 1 else g
    return line


def _cut(line, d, at):
    for i in range(1, len(d)):
        if d[i] >= at:
            f = 0 if d[i] == d[i - 1] else (at - d[i - 1]) / (d[i] - d[i - 1])
            a, b = line[i - 1], line[i]
            return i, (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
    return len(line) - 1, line[-1]


def trim(line, metres: float, anchor: str):
    """Keep `metres` of the line, the anchored end fixed: the start or finish line sits exactly that far away."""
    d = cum(line)
    if anchor == "none" or not metres or d[-1] <= metres:
        return line
    if anchor == "finish":
        i, p = _cut(line, d, d[-1] - metres)
        return [p] + line[i:]
    i, p = _cut(line, d, metres)
    return line[:i] + [p]


def sample(line, step: float = STEP):
    d = cum(line)
    out, s, i = [], 0.0, 1
    while s < d[-1]:
        while i < len(d) - 1 and d[i] < s:
            i += 1
        f = 0 if d[i] == d[i - 1] else (s - d[i - 1]) / (d[i] - d[i - 1])
        a, b = line[i - 1], line[i]
        out.append((s, a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
        s += step
    out.append((d[-1], line[-1][0], line[-1][1]))
    return out


def simplify(line, tol_m: float = 4.0):
    """Douglas-Peucker in metres: the stored line keeps every bend a runner would notice and little else."""
    if len(line) < 3:
        return list(line)
    k = math.cos(math.radians(line[0][0]))
    xy = [((lo * k) * 111320, la * 110540) for la, lo in line]
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = xy[a], xy[b]
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1e-9
        best, bi = 0.0, -1
        for i in range(a + 1, b):
            dd = abs(dy * xy[i][0] - dx * xy[i][1] + x2 * y1 - y2 * x1) / n
            if dd > best:
                best, bi = dd, i
        if best > tol_m:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k2 in zip(line, keep) if k2]


# --------------------------------------------------------------------------------------------------- measures
def climb(v: list[float], th: float = CLIMB_MIN) -> float:
    """Total rise, counting a rise once it passes `th` metres from the last turn of the road: the usual way to keep
    survey noise out of a climb figure."""
    total, ref = 0.0, v[0]
    for x in v[1:]:
        if x - ref >= th:
            total += x - ref
            ref = x
        elif ref - x >= th:
            ref = x
    return total


def measure(line):
    pts = sample(line)
    hm = heights_m([(la, lo) for _, la, lo in pts])
    ok = [(s, la, lo, h) for (s, la, lo), h in zip(pts, hm) if h is not None]
    if len(ok) < max(5, 0.9 * len(pts)):
        raise RuntimeError(f"USGS heights missing for {len(pts) - len(ok)} of {len(pts)} points")
    raw = [h for *_, h in ok]
    sm = [statistics.median(raw[max(0, i - 3):i + 4]) for i in range(len(raw))]   # 175 m running median
    dist = [s for s, *_ in ok]
    steep, at = 0.0, 0.0                                                            # steepest 200 m stretch
    j = 0
    for i in range(len(dist)):
        while j < len(dist) and dist[j] - dist[i] < 200:
            j += 1
        if j < len(dist):
            g = (sm[j] - sm[i]) / (dist[j] - dist[i])
            if g > steep:
                steep, at = g, dist[i]
    hi = max(range(len(sm)), key=lambda i: sm[i])
    lo = min(range(len(sm)), key=lambda i: sm[i])
    return {
        "climb_ft": round(climb(sm) * FT), "descent_ft": round(climb([-x for x in sm]) * FT),
        "start_ft": round(sm[0] * FT), "finish_ft": round(sm[-1] * FT),
        "high_ft": round(sm[hi] * FT), "high_mile": round(dist[hi] / 1609.344, 2),
        "low_ft": round(sm[lo] * FT), "low_mile": round(dist[lo] / 1609.344, 2),
        "steepest_pct": round(steep * 100, 1), "steepest_mile": round(at / 1609.344, 2),
        "profile": [[round(s), round(h * FT, 1)] for s, h in zip(dist[::2], sm[::2])] + [[round(dist[-1]), round(sm[-1] * FT, 1)]],
    }


def checks(rec: dict, line, off: dict) -> list[dict]:
    """Every figure the race publishes, set beside what was measured. Heights agree within 10 ft; a mile marker
    within 150 m of the trace's own mile."""
    out = []
    want = rec.get("distance_m")
    if want:
        got = cum(line)[-1]
        out.append({"what": "course length", "race": f"{want / 1000:.2f} km", "measured": f"{got / 1000:.2f} km",
                    "agrees": abs(got - want) <= max(30, 0.01 * want)})
    for k, label in (("start_ft", "start height"), ("finish_ft", "finish height"),
                     ("high_ft", "highest point"), ("low_ft", "lowest point"), ("climb_ft", "total climb")):
        if off.get(k) is not None:
            tol = max(10, 0.15 * off[k]) if k == "climb_ft" else 10
            out.append({"what": label, "race": f"{off[k]} ft", "measured": f"{rec[k]} ft",
                        "agrees": abs(rec[k] - off[k]) <= tol})
    miles = off.get("miles") or []
    if miles:
        d = cum(line)
        near = 0
        for m, (la, lo) in enumerate(miles, start=1):
            _, p = _cut(line, d, m * 1609.344)
            near += hav(p, (la, lo)) <= 150
        out.append({"what": "mile markers", "race": f"{len(miles)} on the race map",
                    "measured": f"{near} within 150 m", "agrees": near == len(miles)})
    return out


# --------------------------------------------------------------------------------------------------- build
def file_for(key: str) -> Path:
    return OUT / (re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_") + ".json")


def build(r: dict) -> dict:
    base = {k: r.get(k) for k in ("key", "name", "race_keys", "years", "valid_from", "sources", "notes", "distance_m")}
    if r.get("status") == "not found":
        rec = {**base, "status": "not found", "searched": r.get("searched", [])}
        file_for(r["key"]).write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        return rec
    if r["method"] == "ways":
        geo = way_geometry(r["ways"])
        missing = [w for w in r["ways"] if w not in geo]
        if missing:
            raise RuntimeError(f"OSM ways not found: {missing}")
        line = chain([geo[w] for w in r["ways"]])
    elif r["method"] == "relation":   # a course already mapped in OpenStreetMap as a running route (Boston)
        rel = overpass(f"[out:json][timeout:120];relation({r['relation']});out geom;")["elements"][0]
        line = stitch([[(p["lat"], p["lon"]) for p in m["geometry"]]
                       for m in rel["members"] if m["type"] == "way" and m.get("geometry")])
        if r.get("reverse"):
            line = line[::-1]
    else:
        line = route(r["points"], r.get("profile", "foot"))
    line = trim(line, r.get("distance_m") or 0, r.get("anchor", "none"))
    rec = {**base, "status": "traced", "method": r["method"], **measure(line)}
    rec["checks"] = checks(rec, line, r.get("official") or {})
    rec["distance_m"] = round(cum(line)[-1])
    rec["line"] = [[round(la, 5), round(lo, 5)] for la, lo in simplify(line)]
    file_for(r["key"]).write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


def roads(names: str, bbox: str) -> list[dict]:
    """The OpenStreetMap road pieces with one of these names (a|b|c) or route numbers inside south,west,north,east:
    what a recipe's "ways" list is written from. Each row: id, name, ref, metres, first and last point."""
    q = (f'[out:json][timeout:90];(way({bbox})["highway"]["name"~"^({names})$",i];'
         f'way({bbox})["highway"]["ref"~"^({names})$",i];);out geom;')
    out = []
    for e in overpass(q)["elements"]:
        g = [(p["lat"], p["lon"]) for p in e["geometry"]]
        t = e.get("tags", {})
        out.append({"id": e["id"], "name": t.get("name", ""), "ref": t.get("ref", ""), "m": round(cum(g)[-1]),
                    "from": [round(g[0][0], 5), round(g[0][1], 5)], "to": [round(g[-1][0], 5), round(g[-1][1], 5)]})
    return sorted(out, key=lambda r: (r["name"], r["from"]))


def summary_line(rec: dict) -> str:
    if rec.get("status") != "traced":
        return f"{rec['name']:<38} not found"
    ok = sum(c["agrees"] for c in rec.get("checks", []))
    return (f"{rec['name']:<38} {rec['distance_m'] / 1000:6.2f} km  climb {rec['climb_ft']:>5} ft  high {rec['high_ft']:>5} ft"
            f"  steepest {rec['steepest_pct']:>4}%  checks {ok}/{len(rec.get('checks', []))}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", action="append")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--roads", help='road names or route numbers, a|b|c; needs --bbox')
    ap.add_argument("--bbox", help="south,west,north,east")
    a = ap.parse_args(argv)
    if a.roads:
        for r in roads(a.roads, a.bbox):
            print(r["id"], r["name"] or "-", r["ref"] or "-", f'{r["m"]} m', r["from"], "->", r["to"])
        return 0
    if a.summary:
        for f in sorted(OUT.glob("*.json")):
            print(summary_line(json.loads(f.read_text(encoding="utf-8"))))
        return 0
    bad = 0
    for f in sorted(RECIPES.glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        if a.key and r["key"] not in a.key:
            continue
        try:
            print(summary_line(build(r)))
        except Exception as e:   # one course failing never stops the others
            bad += 1
            print(f"{r.get('name', f.stem):<38} FAILED: {e}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
