"""Screenshot and measure the Times C page at 1920x1080 and 1366x768 (Playwright Chromium).

    python -X utf8 build/variants/times_C_shoot.py                  Bob Payne's build/variants/times_C.html
    python -X utf8 build/variants/times_C_shoot.py 157 434 383      build/app/times_C/<page_id>.html each
Pictures of the page ids go to build/variants/shots_C/times_C_<page_id>_<width>.png.
"""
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
  for (const el of document.querySelectorAll('.of, .race, .lane h3, .pill, .cap span, .hchip, .ribbon, .tabs button, #name, .line, .who, .plate-name, .tband h2, .ftext, .tile, .lane, .crests, .banner, .tband p')) {
    const r = el.getBoundingClientRect(); if (!r.width || el.closest('[hidden]')) continue;
    if (el.scrollWidth > el.clientWidth + 1 || (!el.classList.contains('clamp2') && !el.classList.contains('race') && el.id !== 'name' && el.scrollHeight > el.clientHeight + 2))
      clipped.push(el.className + ': ' + el.textContent.trim().slice(0, 40));
  }
  // anything drawn past the window's edge
  let off = [];
  for (const el of document.querySelectorAll('.page *')) {
    const r = el.getBoundingClientRect(); if (!r.width || el.closest('[hidden]')) continue;
    if (r.right > innerWidth + 1 || r.bottom > innerHeight + 1) off.push(el.className || el.tagName);
  }
  clipped = clipped.slice(0, 12); off = [...new Set(off)].slice(0, 8);
  return {scroll, inner, minFont, minFontWhat, minCtl, minCtlWhat, clipped, off};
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
    pids = [a for a in sys.argv[1:] if a.isdigit()]
    targets = [(f"{pid}", HERE.parent / "app" / "times_C" / f"{pid}.html", HERE / "shots_C" / f"times_C_{pid}_")
               for pid in pids] or [("bob", PAGE, HERE / "times_C_")]
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for key, page, stem in targets:
            stem.parent.mkdir(parents=True, exist_ok=True)
            for w, h in ((1920, 1080), (1366, 768)):
                pg = b.new_page(viewport={"width": w, "height": h})
                pg.goto(page.as_uri())
                pg.wait_for_timeout(1200)
                shot = Path(f"{stem}{w}.png")
                pg.screenshot(path=str(shot))
                m = pg.evaluate(MEASURE)
                m["empty_band_pct"] = empty_band(shot)
                out[f"{key} {w}"] = m
                if "--extra" in sys.argv:
                    for i, t in enumerate(pg.query_selector_all(".tabs [role=tab]")[1:], start=2):
                        t.click(); pg.wait_for_timeout(900); pg.screenshot(path=f"{stem}{w}_tab{i}.png")
                        mm = pg.evaluate(MEASURE); out[f"{key} {w} tab{i}"] = mm
                    if pg.query_selector("#lnext"):
                        pg.click("#lnext"); pg.wait_for_timeout(1400); pg.screenshot(path=f"{stem}{w}_lanes2.png")
                        out[f"{key} {w} lanes2"] = pg.evaluate(MEASURE)
                pg.close()
        b.close()
    for k, m in out.items():
        print(k, json.dumps(m))


main()
