"""Screenshots of a built page at the bench sizes (1920x1080, 1536x864, 1366x768 and 400 wide): the Hall, an open card, the
Eras and the map. Playwright Chromium.

    python tools/shoot.py build/hall_A.html shots/A
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = [(1920, 1080), (1536, 864), (1366, 768), (400, 860)]


def main(argv: list[str]) -> int:
    page_path = Path(argv[0]).resolve()
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in SIZES:
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto(page_path.as_uri())
            pg.wait_for_timeout(900)
            pg.screenshot(path=str(out / f"hall_{w}.png"))
            scroll = pg.evaluate("Math.max(document.documentElement.scrollHeight - innerHeight, 0)")
            inner = pg.evaluate("""() => { let n = 0; document.querySelectorAll('*').forEach(e => { const s = getComputedStyle(e);
              if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && e.scrollHeight > e.clientHeight + 2) n++; }); return n; }""")
            small = pg.evaluate("""() => { let n = 0; document.querySelectorAll('body *').forEach(e => { if (!e.children.length && e.textContent.trim()) {
              const s = getComputedStyle(e); if (parseFloat(s.fontSize) < 16 && s.visibility !== 'hidden' && s.display !== 'none') n++; } }); return n; }""")
            print(f"{w}x{h}: page scroll {scroll}px, inner scrollers {inner}, text under 16px {small}")
            if w >= 1366:
                first = pg.query_selector(".mr-plate, .mr-mini")
                if first:
                    first.click()
                    pg.wait_for_timeout(700)
                    pg.screenshot(path=str(out / f"card_{w}.png"))
                for tab, name in (("eras", "eras"), ("map", "map")):
                    btn = pg.query_selector(f'[data-gx-tab="{tab}"]')
                    if btn:
                        btn.click()
                        pg.wait_for_timeout(700)
                        pg.screenshot(path=str(out / f"{name}_{w}.png"))
            pg.close()
        b.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
