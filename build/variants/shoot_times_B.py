"""Shoot and measure the Times B cards at 1920x1080 and 1366x768 (Playwright Chromium).

python -X utf8 shoot_times_B.py                 -> build/variants/times_B.html: times_B_1920.png, times_B_1366.png (+ _plate,
                                                   _table, _story) and the measures as JSON
python -X utf8 shoot_times_B.py 157 434 383     -> build/app/times_B/<page_id>.html, shots in build/app/times_B/shots/
python -X utf8 shoot_times_B.py --all           -> every built card, measures only (no shots), one summary line each
"""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = (HERE / "times_B.html").as_uri()
APP = HERE.parent / "app" / "times_B"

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
  const ds = [...document.querySelectorAll('.dot .d')].filter(vis).map(e => { const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2, r: r.width / 2, w: r.width}; });
  let overlaps = 0, minDot = ds.length ? 1e9 : 0;
  for (let i = 0; i < ds.length; i++){ minDot = Math.min(minDot, ds[i].w); for (let j = i + 1; j < ds.length; j++){ const a = ds[i], b = ds[j];
    if (Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r - 0.5) overlaps++; } }
  const missing = (typeof D !== 'undefined' && D.mode === 'lanes') ? D.dots.length - document.querySelectorAll('.dot').length : 0;
  return { dots: ds.length, missing, overlaps, minDot: +minDot.toFixed(1), clipped, clippedList, scroll: document.documentElement.scrollHeight - H, scrollX: document.documentElement.scrollWidth - W, inner, innerList,
           minFont, minFontEl, bandPx: band, bandPct: +(100 * band / H).toFixed(2), minCtl: +minCtl.toFixed(1), minCtlEl };
}"""


def shoot(pg, url, stem, shots=True):
    m = {}
    pg.goto(url)
    pg.wait_for_timeout(2500 if shots else 1600)
    if shots:
        pg.screenshot(path=f"{stem}.png")
    m = pg.evaluate(MEASURE)
    m["fit"] = pg.evaluate("window.__fit || null")
    if not shots:
        return m
    if pg.query_selector(".dot.best"):
        pg.eval_on_selector_all(".dot.best", "els => els[Math.min(2, els.length - 1)].querySelector('.d').click()")
        pg.wait_for_timeout(700)
        pg.screenshot(path=f"{stem}_plate.png")
        m["plate"] = pg.evaluate(MEASURE)
        pg.keyboard.press("Escape")
    if pg.query_selector("#tableBtn"):
        pg.eval_on_selector("#tableBtn", "e => e.click()")
        pg.wait_for_timeout(700)
        pg.screenshot(path=f"{stem}_table.png")
        m["table"] = pg.evaluate(MEASURE)
        pg.keyboard.press("Escape")
    if pg.query_selector("#storyBtn"):
        pg.eval_on_selector("#storyBtn", "e => e.click()")
        pg.wait_for_timeout(700)
        pg.screenshot(path=f"{stem}_story.png")
        m["story"] = pg.evaluate(MEASURE)
        pg.keyboard.press("Escape")
    return m


def line(pid, w, m):
    worst = lambda k: max([m[k]] + [m[x][k] for x in ("plate", "table", "story") if x in m])
    least = lambda k: min([m[k]] + [m[x][k] for x in ("plate", "table", "story") if x in m])
    return (f"{pid:>7} {w}: scroll {m['scroll']}/{m['scrollX']} inner {worst('inner')} font {least('minFont')} "
            f"control {least('minCtl')} dots {m['dots']} missing {m['missing']} overlaps {m['overlaps']} smallest dot {m['minDot']} "
            f"clipped {worst('clipped')} band {m['bandPct']}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pids", nargs="*", type=int)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            if a.all:
                for f in sorted(APP.glob("*.html"), key=lambda f: int(f.stem)):
                    m = shoot(pg, f.as_uri(), None, shots=False)
                    out.setdefault(f.stem, {})[w] = m
                    print(line(int(f.stem), w, m), flush=True)
            elif a.pids:
                (APP / "shots").mkdir(exist_ok=True)
                for pid in a.pids:
                    m = shoot(pg, (APP / f"{pid}.html").as_uri(), str(APP / "shots" / f"{pid}_{w}"))
                    out.setdefault(str(pid), {})[w] = m
                    print(line(pid, w, m), file=sys.stderr, flush=True)
            else:
                out[w] = shoot(pg, PAGE, str(HERE / f"times_B_{w}"))
            pg.close()
        b.close()
    if not a.all:
        json.dump(out, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
