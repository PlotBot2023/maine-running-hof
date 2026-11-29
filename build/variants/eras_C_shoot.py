"""Shoot and measure build/variants/eras_C.html at 1920x1080 and 1366x768, every decade and every page.

    python -X utf8 build/variants/eras_C_shoot.py
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PAGE = HERE / "eras_C.html"
MEASURE = r"""
() => {
  const H = innerHeight, W = innerWidth;
  const out = {scroll: Math.max(document.documentElement.scrollHeight, document.body.scrollHeight) - H,
               hscroll: document.documentElement.scrollWidth - W};
  let inner = 0, innerList = [];
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (/(auto|scroll)/.test(cs.overflowY + cs.overflowX) && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) { inner++; innerList.push(el.className || el.tagName); }
  }
  out.inner = inner; out.innerList = innerList;
  const vis = el => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && r.bottom > 0 && r.top < H && !el.closest('dialog:not([open])'); };
  let minF = 999, minEl = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const boxes = [];
  while (walker.nextNode()) {
    const t = walker.currentNode; if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (!vis(el) || el.closest('.sr')) continue;
    const f = parseFloat(getComputedStyle(el).fontSize); if (f < minF) { minF = f; minEl = el.className + ':' + t.textContent.trim().slice(0,30); }
    const rg = document.createRange(); rg.selectNodeContents(t); for (const r of rg.getClientRects()) boxes.push([r.top, r.bottom]);
  }
  for (const el of document.querySelectorAll('img,svg.clk,svg.cr,.bib,.cls,.mk,.nav,.pbtn,.tag,.fp,.race,.cap2,.hon,.frun,.fhead,.fin,.tape,.seg')) if (vis(el)) { const r = el.getBoundingClientRect(); boxes.push([r.top, r.bottom]); }
  // svg text sizes (clocks): height counts as the numeral size
  let minClock = 999; for (const s of document.querySelectorAll('svg.clk')) if (vis(s)) minClock = Math.min(minClock, s.getBoundingClientRect().height);
  out.minFont = minF; out.minFontEl = minEl; out.minClockH = minClock;
  boxes.sort((a,b) => a[0]-b[0]); let cur = 0, gap = 0;
  for (const [a,b] of boxes) { if (a > cur) gap = Math.max(gap, a - cur); cur = Math.max(cur, b); }
  gap = Math.max(gap, H - Math.min(cur, H));
  out.emptyBand = gap; out.emptyPct = 100 * gap / H;
  let minC = 999, minCEl = '';
  for (const el of document.querySelectorAll('button,a,[role=button],select,input')) if (vis(el)) { const h = el.getBoundingClientRect().height; if (h < minC) { minC = h; minCEl = el.id || el.className; } }
  out.minControl = minC; out.minControlEl = minCEl;
  // overflow of clipped content in lists/grid (content cut off)
  let cut = []; for (const el of document.querySelectorAll('.list,.grid,.hero,.ph,.lanes,.caps,.cap2 .in,.road')) if (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2) cut.push((el.id || el.className) + ' ' + el.scrollWidth + '>' + el.clientWidth + ' ' + el.scrollHeight + '>' + el.clientHeight);
  for (const el of document.querySelectorAll('.cap')) if (el.scrollWidth > el.clientWidth + 1) cut.push('cap-ellipsis:' + el.textContent);
  out.cut = cut;
  // photo share of tile
  let minPhoto = 1; for (const fp of document.querySelectorAll('.fp')) { if (!fp.querySelector('img')) continue; const m = fp.querySelector('.media').getBoundingClientRect(), r = fp.getBoundingClientRect(); minPhoto = Math.min(minPhoto, (m.width*m.height)/(r.width*r.height)); }
  out.minMediaShare = minPhoto;
  out.truncList = [...document.querySelectorAll('.nm,.rb .rn,.frun .rn')].filter(e => e.scrollHeight > e.clientHeight + 1).map(e => e.textContent.slice(0,40)); out.trunc = out.truncList.length;
  out.pages = {f: document.getElementById('fpg').textContent, s: document.getElementById('spg').textContent};
  return out;
}
"""

def main():
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for (w, h) in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            worst = {"scroll": 0, "inner": 0, "minFont": 999, "emptyPct": 0, "minControl": 999, "minMediaShare": 1, "cut": [], "trunc": 0, "states": 0}
            for d in (1980, 1990, 2000, 2010, 2020):
                pg.goto(PAGE.as_uri() + f"?d={d}")
                pg.wait_for_timeout(1200)
                if d == 2010:
                    pg.screenshot(path=str(HERE / f"eras_C_{w}.png"))
                # walk every page of every panel
                for panel in ("f", "s:races", "s:honours", "s:founder"):
                    if ":" in panel:
                        seg = panel.split(":")[1]; panel = "s"
                        pg.goto(PAGE.as_uri() + f"?d={d}&s={seg}"); pg.wait_for_timeout(900)
                    k = 0
                    while True:
                        m = pg.evaluate(MEASURE)
                        if m["cut"] or m["trunc"] or m["minMediaShare"] < .6 or m["scroll"] or m["inner"] or m["minControl"] < 56 or m["minFont"] < 22 or m["emptyPct"] >= 6: print(w, d, panel, k, json.dumps({x: m[x] for x in ("scroll","inner","minFont","emptyPct","minControl","cut","minMediaShare","minClockH","pages","truncList")}))
                        worst["scroll"] = max(worst["scroll"], m["scroll"]); worst["inner"] = max(worst["inner"], m["inner"])
                        worst["minFont"] = min(worst["minFont"], m["minFont"]); worst["emptyPct"] = max(worst["emptyPct"], m["emptyPct"])
                        worst["minControl"] = min(worst["minControl"], m["minControl"]); worst["minMediaShare"] = min(worst["minMediaShare"], m["minMediaShare"])
                        worst["cut"] += [c for c in m["cut"] if c not in worst["cut"]]
                        worst["trunc"] += m["trunc"]; worst["states"] += 1
                        more = pg.query_selector(f"#{panel}more")
                        if more.is_disabled() or k > 20: break
                        more.click(); pg.wait_for_timeout(250); k += 1
                    if k: pg.goto(PAGE.as_uri() + f"?d={d}"); pg.wait_for_timeout(300)
            if len(sys.argv) > 1:
                for d in (1980, 1990, 2020):
                    pg.goto(PAGE.as_uri() + f"?d={d}"); pg.wait_for_timeout(1200)
                    pg.screenshot(path=str(HERE.parent.parent / "shots" / f"eras_C_{w}_{d}.png"))
            res[f"{w}x{h}"] = worst
            pg.close()
        b.close()
    print(json.dumps(res, indent=1))

main()
