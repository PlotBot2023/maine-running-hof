"""The career curve (issue #3; the owner's order, "7 then 8"): each runner's age grade by age, with their typical level,
their peak and how long they held it. Built from the dashboard's Times A parts (tools/build_boston.times_a_parts).

    python tools/build_career.py        writes build/app/career.html (opened as career.html#<page_id>)
"""

from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_boston import times_a_parts  # noqa: E402

DATA = ROOT / "data"
OUT = ROOT / "build" / "app" / "career.html"


def main() -> int:
    css, seg_js, heat, cuts = times_a_parts()
    career = json.loads((DATA / "career.json").read_text(encoding="utf-8"))
    allg = [p["grade"] for v in career.values() for p in v["points"]]
    mean, sd = st.mean(allg), st.stdev(allg)
    page = (ROOT / "tools" / "career_page.html").read_text(encoding="utf-8")
    data = {"career": career, "mean": mean, "sd": sd, "heat": heat, "cuts": cuts, "n_all": len(allg)}
    OUT.write_text(page.replace("@@CSS@@", css).replace("@@SEG@@", seg_js)
                   .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    print(OUT, f"{len(career)} runners, {len(allg)} graded finishes, mean {mean:.3f}, sd {sd:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
