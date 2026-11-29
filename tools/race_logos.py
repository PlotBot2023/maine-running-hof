"""Race logos and their colours, looked up from a results title (the owner, 2026-11-29: "Use race logos if found",
then "make the colors similar to the races logos for races").

data/race_logos.json (committed) lists the 40 races with the most inductee finishes plus the Boston Marathon: the words
that pick each race out of a results title, where its logo came from, and the logo's colours with their contrast
against the dashboard's dark ground #16201D (a lightened colour of the same hue is given where one falls under 3:1).
The logo images themselves stay on this PC only, in %LOCALAPPDATA%\\SportsAnalytics\\mrhof\\race_logos; they belong to
the races and are never put in the repository. Nothing here touches the network.

    from tools.race_logos import logo_for, colours_for
    logo_for("TD Banknorth Beach To Beacon 10K")     # -> Path to the saved logo, or None
    colours_for("TD Banknorth Beach To Beacon 10K")  # -> {"primary": {...}, ...} or None
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "race_logos.json"
LOGOS = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SportsAnalytics" / "mrhof" / "race_logos"


@lru_cache(maxsize=1)
def _entries() -> list[dict]:
    if not DATA.exists():
        return []
    return json.loads(DATA.read_text(encoding="utf-8"))


def _words(title: str) -> set[str]:
    return set(re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).split())


def race_for(title: str) -> dict | None:
    """The race_logos.json entry whose match_words all appear in the title (and none of its except_words); the most
    specific match wins."""
    have = _words(title)
    best = None
    for e in _entries():
        need = set(e.get("match_words") or [])
        if not need or not need <= have or set(e.get("except_words") or []) & have:
            continue
        if best is None or len(need) > len(best["match_words"]):
            best = e
    return best


def logo_for(title: str) -> Path | None:
    """Local path of the race's logo, or None when no logo was found or the file is not on this PC."""
    e = race_for(title)
    if not e or not e.get("found") or not e.get("file"):
        return None
    p = LOGOS / e["file"]
    return p if p.exists() else None


def colours_for(title: str) -> dict | None:
    """The logo's colours ("primary", "secondary", "accent", each with hex and contrast against #16201D), or None."""
    e = race_for(title)
    if not e or not e.get("found"):
        return None
    return e.get("colours") or None


if __name__ == "__main__":
    import sys

    for t in sys.argv[1:] or ["Peoples Beach To Beacon 10K", "Hannaford Turkey Trot 5K", "Boston Marathon", "Snowy Egret 5K"]:
        print(t, "->", logo_for(t), json.dumps(colours_for(t)))
