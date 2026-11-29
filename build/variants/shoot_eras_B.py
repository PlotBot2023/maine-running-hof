"""Shoot and measure eras_B.html at 1920x1080 and 1366x768 (Playwright Chromium).

    python -X utf8 build/variants/shoot_eras_B.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = HERE / "eras_B.html"

MEASURE = r"""() => {
  const vis = e => { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return false;
    const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight; };
  let minFont = 999, minFontEl = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) { const t = walker.currentNode; if (!t.textContent.trim()) continue; const e = t.parentElement;
    if (!e || !vis(e) || e.closest('[aria-hidden="true"]') && !e.closest('svg')) continue;
    let o = e, hidden = false; while (o) { if (getComputedStyle(o).display === 'none') { hidden = true; break; } o = o.parentElement; } if (hidden) continue;
    const f = parseFloat(getComputedStyle(e).fontSize);
    let eff = f; if (e.closest('svg')) { const svg = e.closest('svg'); const vb = svg.viewBox.baseVal; if (vb && vb.width) eff = f * svg.clientWidth / vb.width; }
    if (eff < minFont) { minFont = eff; minFontEl = (e.className && e.className.baseVal !== undefined ? e.tagName : e.className || e.tagName) + ':' + t.textContent.trim().slice(0, 30); } }
  let inner = 0; document.querySelectorAll('*').forEach(e => { const s = getComputedStyle(e);
    if ((s.overflowY === 'auto' || s.overflowY === 'scroll' || s.overflowX === 'auto' || s.overflowX === 'scroll') && (e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1)) inner++; });
  let clipped = 0; document.querySelectorAll('.panel, .era, .lane, .face, .tbl, .faces, .band, .hero, .pair').forEach(e => { if (vis(e) && e.scrollHeight > e.clientHeight + 2) clipped++; });
  let minCtl = 999, minCtlEl = ''; document.querySelectorAll('button, a, [role=button], input, select').forEach(e => { if (!vis(e)) return;
    const r = e.getBoundingClientRect(); if (r.height < minCtl) { minCtl = r.height; minCtlEl = e.textContent.trim().slice(0, 30); } });
  return {scroll: Math.max(document.documentElement.scrollHeight - innerHeight, 0), scrollX: Math.max(document.documentElement.scrollWidth - innerWidth, 0),
    inner, clipped, minFont, minFontEl, minCtl, minCtlEl};
}"""


def empty_band(png: Path) -> float:
    a = np.asarray(Image.open(png).convert("L"), dtype=np.float32)
    std = a.std(axis=1)
    rng = a.max(axis=1) - a.min(axis=1)
    empty = (std < 4) & (rng < 30)
    best = run = 0
    for e in empty:
        run = run + 1 if e else 0
        best = max(best, run)
    return 100.0 * best / a.shape[0]


def main() -> int:
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto(PAGE.as_uri())
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(1200)
            shot = HERE / f"eras_B_{w}.png"
            pg.screenshot(path=str(shot))
            m = pg.evaluate(MEASURE)
            m["empty_band_pct"] = round(empty_band(shot), 2)
            # the class drawer (hover state) and the table twin, measured too
            pg.click('.medal[data-year="2018"]')
            pg.wait_for_timeout(600)
            try:
                pg.wait_for_function("[...document.querySelectorAll('#faces img')].every(i => i.complete)", timeout=15000)
            except Exception:
                pass
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(HERE / f"eras_B_{w}_class.png"))
            m["drawer"] = pg.evaluate(MEASURE)
            pg.click("#dr-close")
            pg.click("#tw-river")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(HERE / f"eras_B_{w}_table.png"))
            m["twin"] = pg.evaluate(MEASURE)
            out[f"{w}x{h}"] = m
            pg.close()
        b.close()
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
