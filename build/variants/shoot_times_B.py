"""Shoot and measure build/variants/times_B.html at 1920x1080 and 1366x768 (Playwright Chromium).

python -X utf8 shoot_times_B.py  -> times_B_1920.png, times_B_1366.png (+ _plate, _table checks) and the measures as JSON.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = (HERE / "times_B.html").as_uri()

MEASURE = r"""() => {
  const H = innerHeight, W = innerWidth;
  const vis = el => { const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return false;
    const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < H && r.right > 0 && r.left < W; };
  let inner = 0, innerList = [];
  for (const el of document.querySelectorAll('*')){ const cs = getComputedStyle(el);
    const oy = cs.overflowY, ox = cs.overflowX;
    if (((oy === 'auto' || oy === 'scroll') && el.scrollHeight > el.clientHeight + 1) || ((ox === 'auto' || ox === 'scroll') && el.scrollWidth > el.clientWidth + 1)) { inner++; innerList.push(el.className || el.tagName); } }
  let minFont = 1e9, minFontEl = '', rows = new Uint8Array(H);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()){ const t = walker.currentNode; if (!t.textContent.trim()) continue; const el = t.parentElement; if (!vis(el)) continue;
    if (el.closest('.sr')) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize); if (fs < minFont){ minFont = fs; minFontEl = (el.className || el.tagName) + ': ' + t.textContent.trim().slice(0, 30); }
    const rg = document.createRange(); rg.selectNodeContents(t); for (const r of rg.getClientRects()) for (let y = Math.max(0, Math.floor(r.top)); y < Math.min(H, Math.ceil(r.bottom)); y++) rows[y] = 1; }
  for (const el of document.querySelectorAll('img,svg,button,.dot,.fin,.tray i,.photo')){ if (!vis(el)) continue; const r = el.getBoundingClientRect();
    for (let y = Math.max(0, Math.floor(r.top)); y < Math.min(H, Math.ceil(r.bottom)); y++) rows[y] = 1; }
  let band = 0, run = 0; for (let y = 0; y < H; y++){ if (rows[y]) run = 0; else { run++; band = Math.max(band, run); } }
  let minCtl = 1e9, minCtlEl = '';
  for (const el of document.querySelectorAll('button,a[href],input,select,[role=button],[tabindex]')){ if (!vis(el)) continue; const h = el.getBoundingClientRect().height;
    if (h < minCtl){ minCtl = h; minCtlEl = el.className + ' ' + (el.textContent || '').trim().slice(0, 20); } }
  let clipped = 0, clippedList = [];
  for (const el of document.querySelectorAll('body *')){ const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.closest('.ov:not(.open),.sov:not(.open),.tip')) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    if (r.right > W + 1 || r.bottom > H + 1 || r.left < -1 || r.top < -1){ clipped++; if (clippedList.length < 6) clippedList.push((el.className && el.className.baseVal === undefined ? el.className : el.tagName) + ' ' + Math.round(r.right) + 'x' + Math.round(r.bottom)); } }
  return { clipped, clippedList, scroll: document.documentElement.scrollHeight - H, scrollX: document.documentElement.scrollWidth - W, inner, innerList,
           minFont, minFontEl, bandPx: band, bandPct: +(100 * band / H).toFixed(2), minCtl: +minCtl.toFixed(1), minCtlEl };
}"""


def main() -> None:
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE)
            pg.wait_for_timeout(1200)
            pg.wait_for_timeout(1300)
            pg.screenshot(path=str(HERE / f"times_B_{w}.png"))
            m = pg.evaluate(MEASURE)
            # the plate open on his best finish (the Bridgton 4 miler, 2000), and the table twin
            pg.eval_on_selector_all(".dot.best", "els => els[2].click()")
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(HERE / f"times_B_{w}_plate.png"))
            m["plate"] = pg.evaluate(MEASURE)
            pg.keyboard.press("Escape")
            pg.eval_on_selector("#tableBtn", "e => e.click()")
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(HERE / f"times_B_{w}_table.png"))
            m["table"] = pg.evaluate(MEASURE)
            pg.keyboard.press("Escape")
            pg.eval_on_selector("#storyBtn", "e => e.click()")
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(HERE / f"times_B_{w}_story.png"))
            m["story"] = pg.evaluate(MEASURE)
            out[w] = m
            pg.close()
        b.close()
    json.dump(out, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
