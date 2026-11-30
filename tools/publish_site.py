"""Publish the dashboard as its own public website (the owner, 2026-11-29: "or make it it's own site", "Do it").

GitHub Pages serves the repository's `gh-pages` branch at https://plotbot2023.github.io/maine-running-hof/. This copies
only what the dashboard's pages need from build/ (app/, the Eras and Badges pages and their assets), never code, design
screenshots or race logos, into a worktree of `gh-pages`, commits the change and pushes it (a normal push: the branch
keeps its history). The main branch is untouched.

    python tools/publish_site.py            build the folder, commit and push gh-pages
    python tools/publish_site.py --dry-run  build the folder only and report its size
"""

from __future__ import annotations

import argparse
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
WT = Path(os.environ.get("LOCALAPPDATA", ".")) / "SportsAnalytics" / "mrhof" / "site_gh_pages"
URL = "https://plotbot2023.github.io/maine-running-hof/"
KEEP_VARIANTS = [f"{v}_{s}.html" for v in ("eras", "badges") for s in "ABC"]
SKIP = {".png"}                                   # design screenshots are not part of the site

INDEX = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url=app/index.html"><title>Maine Running Hall of Fame</title></head>
<body style="background:#121A17;color:#F5F1EA;font:24px Segoe UI,sans-serif;padding:40px">
<a href="app/index.html" style="color:#8FD0F5">Open the Maine Running Hall of Fame dashboard</a></body></html>
"""


def git(*a, cwd=ROOT, check=True):
    return subprocess.run(["git", *a], cwd=cwd, check=check, capture_output=True, text=True)


def worktree() -> None:
    if (WT / ".git").exists():
        git("fetch", "-q", "origin", "gh-pages", check=False)
        git("reset", "-q", "--hard", "origin/gh-pages", cwd=WT, check=False)
        return
    WT.parent.mkdir(parents=True, exist_ok=True)
    remote = git("ls-remote", "--heads", "origin", "gh-pages").stdout.strip()
    if remote:
        git("fetch", "-q", "origin", "gh-pages")
        git("worktree", "add", "-q", "-B", "gh-pages", str(WT), "origin/gh-pages")
    else:                                         # the first publish: an empty branch of its own
        git("worktree", "add", "-q", "--detach", str(WT))
        git("checkout", "-q", "--orphan", "gh-pages", cwd=WT)
        git("rm", "-rq", "--cached", ".", cwd=WT, check=False)


def stamp(page: Path) -> None:
    """Set the header's "Updated" date to the day of publishing, so the live site says how fresh it is."""
    sys.path.insert(0, str(ROOT / "tools"))
    from build_app import updated_text
    html = page.read_text(encoding="utf-8")
    page.write_text(re.sub(r"(<time data-upd>)[^<]*(</time>)", lambda m: m[1] + updated_text() + m[2], html), encoding="utf-8")


def fill() -> int:
    for p in WT.iterdir():                        # start clean every time, so a page taken off the dashboard leaves the site
        if p.name == ".git":
            continue
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(BUILD / "app", WT / "app", ignore=shutil.ignore_patterns("*.png", "shots"))
    stamp(WT / "app" / "index.html")
    (WT / "variants").mkdir()
    for f in KEEP_VARIANTS:
        if (BUILD / "variants" / f).exists():
            shutil.copy2(BUILD / "variants" / f, WT / "variants" / f)
    shutil.copytree(BUILD / "variants" / "assets", WT / "variants" / "assets")
    (WT / "index.html").write_text(INDEX, encoding="utf-8")
    (WT / ".nojekyll").write_text("", encoding="utf-8")   # serve files as they are
    return sum(f.stat().st_size for f in WT.rglob("*") if f.is_file() and ".git" not in f.parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    worktree()
    size = fill()
    print(f"site folder {WT}: {size / 1e6:.0f} MB")
    if a.dry_run:
        return 0
    git("add", "-A", cwd=WT)
    if not git("status", "--porcelain", cwd=WT).stdout.strip():
        print("nothing changed")
        return 0
    git("commit", "-q", "-m", "Publish the dashboard", cwd=WT)
    git("push", "-q", "origin", "gh-pages", cwd=WT)
    print("published:", URL)
    return 0


if __name__ == "__main__":
    sys.exit(main())
