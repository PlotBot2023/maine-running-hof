"""Fresh preview shots of the built page at 1920x1080: the Hall, Bob Payne's card with each photo version, the
Leaderboards, the Eras and the map.

    python tools/preview.py build/hall_A.html shots/preview
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def main(argv: list[str]) -> int:
    page_path, out = Path(argv[0]).resolve(), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(page_path.as_uri())
        pg.wait_for_timeout(900)
        pg.screenshot(path=str(out / "1_hall.png"))
        pg.fill(".mr-search", "Payne")
        pg.wait_for_timeout(400)
        pg.click(".mr-plate")
        pg.wait_for_timeout(800)
        btns = pg.query_selector_all(".mr-phs")
        labels = [x.inner_text().strip() for x in btns]
        if "Colourised" in labels:
            btns[labels.index("Colourised")].click()
            pg.wait_for_timeout(400)
        pg.screenshot(path=str(out / "2_bob_payne_card.png"))
        story = pg.query_selector(".mr-story")
        if story:
            story.screenshot(path=str(out / "3_bob_payne_torch.png"))
        for i, (tab, name) in enumerate((("boards", "leaderboards"), ("eras", "eras"), ("map", "map")), 4):
            pg.click(f'[data-gx-tab="{tab}"]')
            pg.wait_for_timeout(900)
            pg.screenshot(path=str(out / f"{i}_{name}.png"))
        b.close()
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
