"""Shoot and measure badges_A.html at 1920x1080 and 1366x768 (Playwright Chromium). python -X utf8 badges_A_shoot.py"""
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = (HERE / "badges_A.html").as_uri()

MEASURE = r"""
() => {
  const vh = innerHeight, vw = innerWidth;
  const scroll = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight) - vh;
  let inner = 0; const innerList = [];
  for (const e of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(e);
    if (['auto','scroll'].includes(cs.overflowY) && e.scrollHeight > e.clientHeight + 1) { inner++; innerList.push(e.className); }
    if (['auto','scroll'].includes(cs.overflowX) && e.scrollWidth > e.clientWidth + 1) { inner++; innerList.push(e.className); }
  }
  // smallest visible font among elements with their own text
  let minFont = 999, minWho = '';
  for (const e of document.querySelectorAll('body *')) {
    const own = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!own) continue;
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    if (r.width < 1 || r.height < 1 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (e.closest('.twin') && !e.closest('.twin.open')) continue;
    if (r.bottom < 0 || r.top > vh) continue;
    const f = parseFloat(cs.fontSize); if (f < minFont) { minFont = f; minWho = e.className + ':' + e.textContent.trim().slice(0, 30); }
  }
  // text clipped or overflowing its box
  const over = [];
  for (const e of document.querySelectorAll('.name,.hname,.hwhy,.words,.lab,.race,.lbl,.ag,.tx,.btn,.mile b,h1')) {
    const r = e.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 1 || r.right > vw + 1 || r.bottom > vh + 1) over.push(e.className + ':' + e.textContent.trim().slice(0, 24));
  }
  // smallest control
  let minCtl = 999, ctlWho = '';
  for (const e of document.querySelectorAll('button,[role=button],a,input,select')) {
    const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    if (getComputedStyle(e).display === 'none') continue;
    if (r.height < minCtl) { minCtl = r.height; ctlWho = e.id || e.className; }
  }
  // photo share of each photo plate, crest sizes, plates clipped
  const photo = [...document.querySelectorAll('.plate')].filter(b => b.querySelector('img')).map(b => {
    const t = b.querySelector('.top').getBoundingClientRect(), r = b.getBoundingClientRect();
    return Math.round(100 * t.width * t.height / (r.width * r.height));
  });
  const heroTop = document.querySelector('.hcard .top').getBoundingClientRect(), hc = document.querySelector('.hcard').getBoundingClientRect();
  const crestMin = Math.min(...[...document.querySelectorAll('.plate .crest, .case .crest')].map(e => e.getBoundingClientRect().width));
  const bandOverflow = [...document.querySelectorAll('.plate, .hcard, .case, .case-b, .clock, .band, .twin.open')].filter(b => b.scrollHeight > b.clientHeight + 1).map(b => b.className);
  // DOM empty band: the largest vertical gap not covered by a content box
  const boxes = [...document.querySelectorAll('header, .road, .panel')].map(e => e.getBoundingClientRect()).filter(r => r.height > 0);
  const cov = new Uint8Array(vh);
  for (const r of boxes) for (let y = Math.max(0, Math.floor(r.top)); y < Math.min(vh, Math.ceil(r.bottom)); y++) cov[y] = 1;
  let run = 0, maxRun = 0; for (let y = 0; y < vh; y++) { run = cov[y] ? 0 : run + 1; maxRun = Math.max(maxRun, run); }
  return {scroll, inner, innerList, minFont, minWho, over, minCtl, ctlWho, photo, heroPhotoPct: Math.round(100 * heroTop.height * heroTop.width / (hc.height * hc.width)),
          crestMin, bandOverflow, domEmptyBand: maxRun, plates: document.querySelectorAll('.plate').length};
}
"""


def pixel_empty_band(png, h):
    """Tallest run of screenshot rows with no content: rows whose luminance spread is tiny (the bare ground)."""
    im = Image.open(png).convert("L")
    w, hh = im.size
    px = im.load()
    run = best = 0
    for y in range(hh):
        vals = [px[x, y] for x in range(0, w, 4)]
        spread = max(vals) - min(vals)
        run = run + 1 if spread < 14 else 0
        best = max(best, run)
    return best


def main():
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = br.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE, wait_until="networkidle")
            pg.wait_for_timeout(1200)
            png = HERE / f"badges_A_{w}.png"
            pg.screenshot(path=str(png))
            m = pg.evaluate(MEASURE)
            m["pixelEmptyBand"] = pixel_empty_band(png, h)
            m["emptyBandPct"] = round(100 * max(m["pixelEmptyBand"], m["domEmptyBand"]) / h, 1)
            out[w] = m
            if "--list" in sys.argv:
                pg.click("#listbtn")
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(HERE / f"badges_A_{w}_list.png"))
                out[f"{w}_list"] = pg.evaluate(MEASURE)
                pg.click("#listbtn")
            if "--other" in sys.argv:
                pg.locator(".plate").nth(2).click()
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(HERE / f"badges_A_{w}_other.png"))
                out[f"{w}_other"] = pg.evaluate(MEASURE)
            pg.close()
        br.close()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
