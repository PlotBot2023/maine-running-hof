"""Shoot and measure build/variants/times_A.html at 1920x1080 and 1366x768 (Playwright Chromium)."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = HERE / "times_A.html"
JS = r"""
() => {
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth; };
  let minFont = 999, minEl = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) { const t = walker.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (!el || el.closest('.sr') || el.closest('script,style')) continue;
    let p = el, hidden = false; while (p) { const cs = getComputedStyle(p); if (cs.display === 'none' || cs.visibility === 'hidden') { hidden = true; break; } p = p.parentElement; }
    if (hidden || !vis(el)) continue;
    const f = parseFloat(getComputedStyle(el).fontSize); if (f < minFont) { minFont = f; minEl = el.className + ' ' + t.textContent.trim().slice(0, 30); } }
  let inner = 0, clipped = [];
  for (const el of document.querySelectorAll('body *')) { if (!vis(el)) continue; const cs = getComputedStyle(el);
    const sy = /(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 1;
    const sx = /(auto|scroll)/.test(cs.overflowX) && el.scrollWidth > el.clientWidth + 1;
    if (sy || sx) inner++;
    if (el.matches('.pname,.town,.sign,.hp,.ap,.ft,.quote,.stat span,.ribbon,.btn,.lane,.nameband h1,.bestrow,.mat,.tpane.on,.where') && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2))
      clipped.push(el.className + ': ' + (el.textContent || '').trim().slice(0, 30) + ' ' + el.scrollWidth + '/' + el.clientWidth + ' ' + el.scrollHeight + '/' + el.clientHeight); }
  let minCtl = 999, minCtlEl = '';
  for (const el of document.querySelectorAll('button,[role=tab],a,input,select')) { if (!vis(el)) continue;
    const h = el.getBoundingClientRect().height; if (h < minCtl) { minCtl = h; minCtlEl = el.textContent.trim().slice(0, 20); } }
  const plates = document.querySelectorAll('.plate').length;
  const ph = document.querySelector('.portrait .ph') || document.getElementById('photo'); const pt = document.getElementById('portrait');
  const photoShare = Math.round(100 * ph.getBoundingClientRect().height * ph.getBoundingClientRect().width / (pt.getBoundingClientRect().height * pt.getBoundingClientRect().width));
  return { scroll: Math.max(document.documentElement.scrollHeight - innerHeight, document.documentElement.scrollWidth - innerWidth),
    inner, minFont, minEl, minCtl, minCtlEl, clipped, plates, photoShare, page: document.getElementById('pageof').textContent };
}
"""


def empty_band(png: Path) -> float:
    a = np.asarray(Image.open(png).convert("L"), dtype=np.float32)
    # a row is empty when it carries no structure: its luminance spread stays at the level of the ground's grain
    spread = a.std(axis=1)
    edges = np.abs(np.diff(a, axis=1)).max(axis=1)
    empty = (spread < 6) & (edges < 40)
    best = run = 0
    for e in empty:
        run = run + 1 if e else 0
        best = max(best, run)
    return 100.0 * best / a.shape[0]


def main():
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in [(1920, 1080), (1366, 768)]:
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE.as_uri())
            pg.wait_for_timeout(1200)
            shot = HERE / f"times_A_{w}.png"
            pg.screenshot(path=str(shot))
            m = pg.evaluate(JS)
            m["empty_band_pct"] = round(empty_band(shot), 2)
            if "--extra" in sys.argv:
                for name, sel in [("table", "#tbl"), ("key", "#keyb")]:
                    pg.click(sel); pg.wait_for_timeout(300)
                    pg.screenshot(path=str(HERE.parent.parent / "shots" / f"times_A_{w}_{name}.png") if False else str(Path(sys.argv[-1]) / f"times_A_{w}_{name}.png"))
                    m[name] = pg.evaluate(JS)
                    pg.click(sel); pg.wait_for_timeout(200)
                for i in (1, 2):
                    pg.click(f"#tab{i}"); pg.wait_for_timeout(200)
                    m[f"tab{i}"] = pg.evaluate(JS)
                    pg.screenshot(path=str(Path(sys.argv[-1]) / f"times_A_{w}_tab{i}.png"))
                pg.click("#o-year"); pg.wait_for_timeout(900)
                m["year"] = pg.evaluate(JS)
                pg.screenshot(path=str(Path(sys.argv[-1]) / f"times_A_{w}_year.png"))
            out[f"{w}x{h}"] = m
            pg.close()
        b.close()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
