"""Screenshot one inductee's card and the Leaderboards tab at 1920x1080 and 1366x768.

    python tools/shoot_card.py build/hall_A.html "Bob Payne" shots/payne
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def main(argv: list[str]) -> int:
    page_path, name, out = Path(argv[0]).resolve(), argv[1], Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(page_path.as_uri())
            pg.wait_for_timeout(800)
            s = pg.query_selector(".mr-search")
            if s:
                s.fill(name)
                pg.wait_for_timeout(500)
            plate = pg.query_selector(".mr-plate")
            if plate:
                plate.click()
                pg.wait_for_timeout(700)
            pg.screenshot(path=str(out / f"card_{w}.png"))
            orig = pg.query_selector('.mr-phs[aria-pressed="false"]')
            if orig:
                orig.click()
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(out / f"card_original_{w}.png"))
            t = pg.query_selector('[data-gx-tab="boards"]')
            if t:
                t.click()
                pg.wait_for_timeout(900)
                pg.screenshot(path=str(out / f"boards_{w}.png"))
            scroll = pg.evaluate("Math.max(document.documentElement.scrollHeight - innerHeight, 0)")
            print(f"{w}x{h}: page scroll {scroll}px")
            pg.close()
        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
