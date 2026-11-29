"""Shoot and measure build/variants/badges_B.html at 1920x1080 and 1366x768 (Playwright Chromium).

Run: python -X utf8 build/variants/shoot_badges_B.py [extra-state]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
PAGE = (OUT / "badges_B.html").as_uri()

MEASURE = r"""
() => {
  const H = innerHeight, W = innerWidth;
  const scroll = document.documentElement.scrollHeight - H;
  let inner = 0;
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (/(auto|scroll)/.test(cs.overflowY + cs.overflowX) &&
        (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) inner++;
  }
  // smallest visible font: every element that owns a non-empty text node and is on screen
  let minFont = 999, minWhere = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const t = walker.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.closest('.sr,[hidden],#tip')) continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1 || r.bottom < 0 || r.top > H) continue;
    const f = parseFloat(cs.fontSize); if (f < minFont) { minFont = f; minWhere = el.className + ':' + t.textContent.trim().slice(0, 20); }
  }
  // smallest control
  let minCtl = 999, ctlWhere = '';
  for (const el of document.querySelectorAll('button,[role=tab],a,input,select')) {
    if (el.hidden) continue; const r = el.getBoundingClientRect(); if (r.width < 1) continue;
    if (r.height < minCtl) { minCtl = r.height; ctlWhere = el.id || el.className; }
  }
  // tallest empty band: rows of the window that no content box covers
  const boxes = [...document.querySelectorAll('header h1, header .sub, header .ctrls, header .legend, .tape, .plate, .case')]
     .map(e => e.getBoundingClientRect()).filter(r => r.width > 0);
  const cov = new Uint8Array(H);
  for (const r of boxes) for (let y = Math.max(0, Math.floor(r.top)); y < Math.min(H, Math.ceil(r.bottom)); y++) cov[y] = 1;
  let best = 0, run = 0; for (let y = 0; y < H; y++) { if (cov[y]) run = 0; else { run++; best = Math.max(best, run); } }
  // photo share of each photo tile
  const shares = [...document.querySelectorAll('.plate')].filter(p => p.querySelector('img')).map(p => {
    const a = p.getBoundingClientRect(), b = p.querySelector('.ph').getBoundingClientRect();
    return +(b.width * b.height / (a.width * a.height)).toFixed(3); });
  const pins = [...document.querySelectorAll('.plate .pin, .plate .more')].map(e => e.getBoundingClientRect().width);
  const medals = [...document.querySelectorAll('.plate .medal')].map(e => e.getBoundingClientRect().width);
  const imgs = [...document.images].map(i => i.complete && i.naturalWidth > 0);
  const overflowNames = [...document.querySelectorAll('.nm span')].filter(s => s.scrollHeight > s.clientHeight + 2).map(s => s.textContent);
  return {scroll, inner, minFont, minWhere, minCtl, ctlWhere, emptyBandPx: best, emptyBandPct: +(best / H * 100).toFixed(2),
          photoShareMin: shares.length ? Math.min(...shares) : null, minPin: Math.min(...pins), minMedal: medals.length ? Math.min(...medals) : null,
          imagesLoaded: imgs.filter(Boolean).length + '/' + imgs.length, clampedNames: overflowNames};
}
"""


def main():
    state = sys.argv[1] if len(sys.argv) > 1 else ""
    res = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE, wait_until="networkidle")
            if state == "all":
                pg.click("#tAll")
            elif state == "table":
                pg.click("#tAll")
                pg.click("#tTable")
            elif state == "page2":
                pg.click("#gNext")
                pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(1200)
            suffix = f"_{state}" if state else ""
            pg.screenshot(path=str(OUT / f"badges_B{suffix}_{w}.png"))
            res[f"{w}x{h}"] = pg.evaluate(MEASURE)
            pg.close()
        b.close()
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
