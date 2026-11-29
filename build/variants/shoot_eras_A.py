"""Screenshot and measure build/variants/eras_A.html at 1920x1080 and 1366x768 (Playwright Chromium).
Run: python -X utf8 build/variants/shoot_eras_A.py [--detail era1]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
PAGE = (OUT / "eras_A.html").as_uri()

MEASURE = r"""
() => {
  const H = innerHeight, Wd = innerWidth;
  const scroll = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight) - H;
  const scrollX = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - Wd;
  let inner = 0, innerList = [];
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (el.offsetParent === null && cs.position !== 'fixed') continue;
    const oy = cs.overflowY, ox = cs.overflowX;
    if (((oy === 'auto' || oy === 'scroll') && el.scrollHeight > el.clientHeight + 1) ||
        ((ox === 'auto' || ox === 'scroll') && el.scrollWidth > el.clientWidth + 1)) { inner++; innerList.push(el.className); }
  }
  let minFont = 999, minEl = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const n = walker.currentNode; if (!n.textContent.trim()) continue;
    const el = n.parentElement; const r = el.getBoundingClientRect();
    if (!r.width || !r.height || r.bottom < 0 || r.top > H || r.right < 0 || r.left > Wd) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (el.closest('[hidden]')) continue;
    if (cs.color === 'rgba(0, 0, 0, 0)' || cs.color === 'transparent') continue;
    if (el.closest('[aria-hidden=true]')) continue;
    const f = parseFloat(cs.fontSize); if (f < minFont) { minFont = f; minEl = el.className + ': ' + n.textContent.trim().slice(0, 30); }
  }
  let minCtl = 999, minCtlEl = '';
  for (const el of document.querySelectorAll('button, a, input, select, [role=button], [tabindex]')) {
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    if (el.closest('[hidden]')) continue;
    if (r.height < minCtl) { minCtl = r.height; minCtlEl = el.className + ' ' + el.textContent.trim().slice(0, 20); }
  }
  return {scroll, scrollX, inner, innerList, minFont, minEl, minCtl, minCtlEl};
}
"""


def empty_band(png: Path) -> float:
    """Tallest run of screenshot rows with no content: a row whose luminance spread (after a light blur) stays under
    a small threshold, so the ground's own grain and contours count as empty."""
    im = Image.open(png).convert("L")
    w, h = im.size
    small = im.resize((w // 4, h), Image.BILINEAR)
    px = small.load()
    run = best = 0
    for y in range(h):
        vals = [px[x, y] for x in range(small.size[0])]
        if max(vals) - min(vals) < 28:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return round(best / h * 100, 2)


def main() -> None:
    detail = sys.argv[sys.argv.index("--detail") + 1] if "--detail" in sys.argv else None
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE, wait_until="networkidle")
            if detail == "table":
                pg.click("#all-table")
            elif detail and detail.endswith("-twin"):
                pg.click(f'[data-open="{detail[:-5]}"]')
                pg.click(f'#d-{detail[:-5]} [data-twin]')
            elif detail:
                pg.click(f'[data-open="{detail}"]')
            pg.wait_for_timeout(1200)
            name = f"eras_A_{w}.png" if not detail else f"eras_A_{detail}_{w}.png"
            shot = OUT / name if not detail else Path(sys.argv[-1]) / name if "--to" in sys.argv else OUT / name
            pg.screenshot(path=str(shot))
            m = pg.evaluate(MEASURE)
            m["empty_band_pct"] = empty_band(shot)
            m["shot"] = str(shot)
            res[f"{w}"] = m
            pg.close()
        b.close()
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
