"""Screenshot and measure times_C.html at 1920x1080 and 1366x768 (Playwright Chromium)."""
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = HERE / "times_C.html"

MEASURE = r"""() => {
  const de = document.documentElement;
  const scroll = Math.max(de.scrollHeight, document.body.scrollHeight) - innerHeight;
  let inner = 0, minFont = 999, minFontWhat = '', minCtl = 999, minCtlWhat = '';
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if ((cs.overflowY === 'auto' || cs.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 1) inner++;
    if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') && el.scrollWidth > el.clientWidth + 1) inner++;
  }
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (tw.nextNode()) {
    const t = tw.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (el.closest('dialog:not([open])') || el.closest('script,style')) continue;
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (r.width === 0 || r.height === 0 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (el.closest('.tip')) continue;
    const f = parseFloat(cs.fontSize); if (f < minFont) { minFont = f; minFontWhat = t.textContent.trim().slice(0, 40); }
  }
  for (const el of document.querySelectorAll('button, [role=tab], input, select, a[href]')) {
    if (el.closest('dialog:not([open])')) continue;
    const r = el.getBoundingClientRect(); if (!r.width) continue;
    if (r.height < minCtl) { minCtl = r.height; minCtlWhat = el.textContent.trim().slice(0, 30); }
  }
  // text that overflows its box (clipped words)
  let clipped = [];
  for (const el of document.querySelectorAll('.of, .race, .lane-hd h3, .pill, .cap span, .hchip, .ribbon')) {
    if (el.scrollWidth > el.clientWidth + 1) clipped.push(el.textContent.trim().slice(0, 40));
  }
  return {scroll, inner, minFont, minFontWhat, minCtl, minCtlWhat, clipped};
}"""


def empty_band(png: Path) -> float:
    im = Image.open(png).convert("L")
    w, h = im.size
    px = im.load()
    run = best = 0
    for y in range(h):
        vals = [px[x, y] for x in range(0, w, 2)]
        mean = sum(vals) / len(vals)
        dev = max(abs(v - mean) for v in vals)
        if dev < 28:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return round(100 * best / h, 2)


def main():
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE.as_uri())
            pg.wait_for_timeout(1200)
            shot = HERE / f"times_C_{w}.png"
            pg.screenshot(path=str(shot))
            m = pg.evaluate(MEASURE)
            m["empty_band_pct"] = empty_band(shot)
            out[w] = m
            if "--extra" in sys.argv:
                pg.click("#next"); pg.wait_for_timeout(1000); pg.screenshot(path=str(HERE.parent.parent / "build" / f"_scratch_{w}_p2.png"))
            pg.close()
        b.close()
    print(json.dumps(out, indent=1))


main()
