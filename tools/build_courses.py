"""The Courses view (issue #6, item 9): each traced course on a map, its height mile by mile, the inductees who ran it
most, and the race's own figures beside what was measured. Built from the dashboard's Times A parts.

    python -m mrhof.courses          traces and measures the courses (data/courses/*.json)
    python tools/build_courses.py    writes build/app/courses.html (opened as courses.html#c<index>)
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from bob_review import race_key  # noqa: E402
from build_boston import times_a_parts  # noqa: E402

from mrhof.courses import CLIMB_MIN, FT, _cut, climb, cum  # noqa: E402
from mrhof.metrics import finishes_of  # noqa: E402

DATA = ROOT / "data"
OUT = ROOT / "build" / "app" / "courses.html"
MI = 1609.344
HOW = {"ways": "traced along the roads the race names, on OpenStreetMap's road lines",
       "relation": "the route as mapped in OpenStreetMap",
       "route": "traced between the race's start, turns and finish on OpenStreetMap's roads"}


def per_mile(profile: list[list[float]]) -> list[dict]:
    """Height at the end of each mile and the climb and drop inside it (rises of 3 ft or more, as the total)."""
    out, total = [], profile[-1][0]
    m = 1
    while (m - 1) * MI < total - 50:
        seg = [h / FT for d, h in profile if (m - 1) * MI <= d <= m * MI]
        if len(seg) > 1:
            last = m * MI > total
            out.append({"mile": f"{total / MI:.1f}" if last else str(m), "end_ft": round(seg[-1] * FT),
                        "climb_ft": round(climb(seg, CLIMB_MIN) * FT), "drop_ft": round(climb([-x for x in seg], CLIMB_MIN) * FT)})
        m += 1
    return out


def runners(cards: list[dict], keys: set[str], climb_ft: int, valid_from: int | None) -> list[dict]:
    out = []
    for c in cards:
        if c["page_id"] >= 900000:
            continue
        fs = [f for f in finishes_of(c) if race_key(f.get("event") or "") in keys]
        if not fs:
            continue
        ys = sorted(int(f["year"]) for f in fs if f.get("year"))
        ts = [f["time_s"] for f in fs if f.get("ok") and f.get("time_s")]
        out.append({"name": c["name"], "n": len(fs), "first": ys[0] if ys else "", "last": ys[-1] if ys else "",
                    "best": min(ts) if ts else None,
                    # feet climbed counts only the years run on the traced line
                    "climb": climb_ft * sum(1 for f in fs if not valid_from or int(f.get("year") or 0) >= valid_from)})
    return sorted(out, key=lambda r: (-r["n"], r["best"] or 9e9))


def course(rec: dict, cards: list[dict]) -> dict:
    line = [tuple(p) for p in rec["line"]]
    d = cum(line)
    miles = [list(_cut(line, d, m * MI)[1]) for m in range(1, int(d[-1] // MI) + 1)]
    sa = rec["steepest_mile"] * MI
    i0, p0 = _cut(line, d, sa)
    i1, p1 = _cut(line, d, min(d[-1], sa + 200))
    lats = [p[0] for p in line]
    lons = [p[1] for p in line]
    import math
    wide = (max(lons) - min(lons)) * math.cos(math.radians(lats[0]))
    rs = runners(cards, set(rec["race_keys"]), rec["climb_ft"], rec.get("valid_from"))
    return {**{k: rec[k] for k in ("name", "years", "notes", "distance_m", "climb_ft", "descent_ft", "start_ft", "finish_ft",
                                    "high_ft", "high_mile", "low_ft", "steepest_pct", "steepest_mile", "profile", "checks", "line")},
            "short": rec["name"].replace(" 10K", "").replace(" Marathon", ""), "how": HOW[rec["method"]],
            "tall": (max(lats) - min(lats)) > wide,
            "marks": {"miles": miles, "high": list(_cut(line, d, rec["high_mile"] * MI)[1]), "steep": [list(p0), *map(list, line[i0:i1]), list(p1)]},
            "miles": per_mile(rec["profile"]), "runners": rs, "n_runners": len(rs), "n_finishes": sum(r["n"] for r in rs)}


def main() -> int:
    css, seg_js, _heat, _cuts = times_a_parts()
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    recs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "courses").glob("*.json"))]
    cs = sorted((course(r, cards) for r in recs if r.get("status") == "traced"), key=lambda c: -c["n_finishes"])
    today = dt.date.today()
    data = {"courses": cs, "as_of": f"{today.day} {today:%b %Y}"}
    page = (ROOT / "tools" / "courses_page.html").read_text(encoding="utf-8")
    OUT.write_text(page.replace("@@CSS@@", css).replace("@@SEG@@", seg_js)
                   .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    for c in cs:
        print(f"{c['name']}: {c['n_runners']} inductees, {c['n_finishes']} finishes, {len(c['miles'])} mile rows")
    print(OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
