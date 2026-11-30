"""Every badge and runner type an inductee wears has a drawing on each Badges page.

On 2026-11-30 the Honours page (badges_A) was found drawing one plate and stopping: All-Weather and Hill Climber
(issue #7) had been added to the data with no mark on that page, and its script threw at the first plate wearing one.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDERS = ["badges_A_build.py", "build_badges_B.py", "build_badges_C.py"]


def worn() -> set[str]:
    names = set()
    for c in json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))["cards"]:
        names |= {b["name"] for b in c.get("badges") or []}
        names |= {a["name"] if isinstance(a, dict) else a for a in c.get("archetypes") or []}
    earned = ROOT / "data" / "archetypes_earned.json"
    if earned.exists():
        for rows in json.loads(earned.read_text(encoding="utf-8")).values():
            names |= {r["name"] for r in rows if isinstance(r, dict) and r.get("name")}
    return names


def test_every_worn_badge_has_a_mark_on_each_badges_page():
    names = worn()
    assert "Founder" in names and len(names) > 15
    for b in BUILDERS:
        src = (ROOT / "build" / "variants" / b).read_text(encoding="utf-8")
        missing = sorted(n for n in names if f'"{n}"' not in src)
        assert not missing, f"{b} has no mark for {missing}"
