"""The one dashboard (issue #2; the owner, 2026-11-29: "I love all of them", "7 first"): every view in one window.

build/app/index.html is the frame: Times, Eras, Badges and Numbers, each with its styles (A, B, C) as a switch, and a
runner picker for the views about one person. The views are the built design pages, shown inside the frame:
  Times   build/app/times_{A,B,C}/<page_id>.html     (build/variants/build_times_A.py, build_times_B.py, times_C_build.py)
  Eras    build/variants/eras_{A,B,C}.html
  Badges  build/variants/badges_{A,B,C}.html
  Numbers build/app/numbers.html#<page_id>            (written here from data/metrics.json)
The choice of view, style and runner is kept in the address (#times-B-157), so a view can be bookmarked.

    python tools/build_app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
APP = ROOT / "build" / "app"


def updated_text(day=None) -> str:
    """The header's "Updated" date in plain words (29 Nov 2026); publish_site.py stamps it again on publishing."""
    import datetime as _dt
    d = day or _dt.date.today()
    return f"{d.day} {d:%b %Y}"


def people() -> list[dict]:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    out = []
    for c in cards:
        if c["page_id"] >= 900000:
            continue
        out.append({"id": c["page_id"], "name": c["name"], "cls": c.get("class_year"),
                    "town": (c.get("hometown") or {}).get("town") or "", "n": c.get("n_volume_finishes") or 0})
    return sorted(out, key=lambda p: p["name"].split()[-1].lower() + p["name"].lower())


def main() -> int:
    ppl = people()
    have = {v: sorted(int(f.stem) for f in (APP / f"times_{v}").glob("*.html")) for v in "ABC"}
    tpl = (ROOT / "tools" / "app_frame.html").read_text(encoding="utf-8")
    page = tpl.replace("@@PEOPLE@@", json.dumps(ppl, ensure_ascii=False).replace("<", "\\u003c")) \
              .replace("@@HAVE@@", json.dumps(have)) \
              .replace("@@UPDATED@@", updated_text())
    (APP / "index.html").write_text(page, encoding="utf-8")
    m = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))
    num = (ROOT / "tools" / "app_numbers.html").read_text(encoding="utf-8")
    slim = {"coverage": m.get("coverage"), "types": m["types"], "people": {str(p["page_id"]): p for p in m["people"]}}
    (APP / "numbers.html").write_text(num.replace("@@METRICS@@", json.dumps(slim, ensure_ascii=False).replace("<", "\\u003c")),
                                      encoding="utf-8")
    print("app:", APP / "index.html", {k: len(v) for k, v in have.items()}, "runners", len(ppl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
