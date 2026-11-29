"""The Boston Marathon board (the owner, 2026-11-29: "Produce an entire Boston Marathon board too"): every inductee's
Boston finishes, Maine's finishers by year from the B.A.A.'s 1897 to 2000 file, leaderboards, and each finish's race
conditions. Built from the dashboard's own Times A parts (its style block, race clocks and textures, read from
build/variants/times_A.template.html and build_times_A.py), so it matches the rest of the project.

    python tools/build_boston.py        writes build/app/boston.html
"""

from __future__ import annotations

import importlib.util
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
VAR = ROOT / "build" / "variants"
OUT = ROOT / "build" / "app" / "boston.html"


def times_a_parts() -> tuple[str, str]:
    """Times A's style block (textures filled in) and its race-clock script, so the board never drifts from it."""
    spec = importlib.util.spec_from_file_location("bta", VAR / "build_times_A.py")
    bta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bta)
    t = (VAR / "times_A.template.html").read_text(encoding="utf-8")
    css = t[t.index("<style>") + 7:t.index("</style>")]
    css = css.replace("__GRAIN__", bta.GRAIN).replace("__TOPO__", bta.contours_svg()).replace("__PINES__", bta.pines_svg())
    js = t[t.index("const SEGS"):t.index("/* ---------- the crests")]
    return css, js, bta.HEAT, bta.HEAT_CUTS


def clock(s):
    if s is None:
        return ""
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def main() -> int:
    css, seg_js, heat, cuts = times_a_parts()
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    cond = json.loads((DATA / "race_conditions.json").read_text(encoding="utf-8"))
    maine = json.loads((DATA / "boston_maine_by_year.json").read_text(encoding="utf-8"))
    likely = json.loads((DATA / "boston_likely.json").read_text(encoding="utf-8")) if (DATA / "boston_likely.json").exists() else []
    fin = []
    for c in cards:
        for b in c.get("boston") or []:
            t = b.get("official_s") or b.get("net_s")
            if not t:
                continue
            pl, fd = b.get("overall_place"), b.get("overall_field")
            share = (fd - pl) / (fd - 1) if pl and fd and fd > 1 else None
            k = cond.get(f"boston-{c['page_id']}-{b['race_year']}")
            fin.append({"pid": c["page_id"], "name": c["name"], "year": b["race_year"], "time": clock(t), "s": t,
                        "age": b.get("age"), "place": pl, "field": fd, "share": share,
                        "src": b.get("source"), "url": b.get("source_url"), "also": len(b.get("also") or []),
                        "cond": {x: k.get(x) for x in ("start_h", "finish_h", "temp_start", "temp_finish", "feels_max", "feels_min",
                                                       "hum_start", "hum_finish", "wind_max", "gust_max", "rain_during", "snow_during",
                                                       "sky", "start_how", "waves")} if k else None})
    fin.sort(key=lambda f: (f["year"], f["s"]))
    by_person = Counter(f["pid"] for f in fin)
    names = {f["pid"]: f["name"] for f in fin}
    span = {p: (min(f["year"] for f in fin if f["pid"] == p), max(f["year"] for f in fin if f["pid"] == p)) for p in by_person}
    best = {}
    for f in fin:
        if f["pid"] not in best or f["s"] < best[f["pid"]]["s"]:
            best[f["pid"]] = f
    leaders = {
        "most": [{"pid": p, "name": names[p], "v": n, "label": f"{n} Bostons", "sub": f"{span[p][0]} to {span[p][1]}"}
                 for p, n in by_person.most_common(8)],
        "fast": [{"pid": f["pid"], "name": f["name"], "v": f["s"], "label": f["time"], "sub": str(f["year"])}
                 for f in sorted(best.values(), key=lambda f: f["s"])[:8]],
        "span": [{"pid": p, "name": names[p], "v": span[p][1] - span[p][0], "label": f"{span[p][1] - span[p][0] + 1} years",
                  "sub": f"{span[p][0]} to {span[p][1]}"} for p in sorted(span, key=lambda p: -(span[p][1] - span[p][0]))[:8]],
        "weather": [{"pid": f["pid"], "name": f["name"], "v": 0, "label": f["time"], "sub": f"{f['year']}, " + (
                     f"{round(f['cond']['temp_start'])} to {round(f['cond']['temp_finish'])}°F, {f['cond']['sky'] or 'fair'}")}
                    for f in sorted([f for f in fin if f["cond"]], key=lambda f: -abs((f["cond"]["feels_max"] or 55) - 55)
                                    - 20 * (f["cond"]["rain_during"] or 0))[:8]],
    }
    years = {int(y): v for y, v in maine["years"].items()}
    data = {"fin": fin, "leaders": leaders, "years": years, "heat": heat, "cuts": cuts,
            "likely": len(likely), "src": maine["source"], "url": maine["url"],
            "n_people": len(by_person), "n_fin": len(fin), "fastest": min(fin, key=lambda f: f["s"]),
            "most": leaders["most"][0], "maine_total": sum(v["maine"] for v in years.values())}
    page = (ROOT / "tools" / "boston_board.html").read_text(encoding="utf-8")
    page = page.replace("@@CSS@@", css).replace("@@SEG@@", seg_js) \
               .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))
    OUT.write_text(page, encoding="utf-8")
    print(OUT, f"{len(fin)} finishes, {len(by_person)} inductees, Maine finishers 1897 to 2000: {data['maine_total']:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
