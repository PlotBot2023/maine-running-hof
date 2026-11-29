"""Where things live: the repository, the committed data, and the raw cache outside git."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BUILD = ROOT / "build"

HOME = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "SportsAnalytics" / "mrhof"
RAW_SITE = HOME / "site"          # the WordPress REST answers, one JSON file per endpoint page
RAW_ARCHIVE = HOME / "archive"    # the Digital Maine PDFs, one folder per collection
PHOTOS = HOME / "photos"          # the inductee photos as the site serves them
TEXT = HOME / "text"              # text pulled out of the PDFs, one file per PDF

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) maine-running-hof/1.0 (research; public sources)"


def ensure_dirs() -> None:
    for p in (DATA, BUILD, RAW_SITE, RAW_ARCHIVE, PHOTOS, TEXT):
        p.mkdir(parents=True, exist_ok=True)
