"""The dashboard: one self-contained HTML page on the SportsAnalytics kit (Studies skin), built from data/cards.json.

    python -m mrhof.build_page --variant A        build/hall_A.html   (the gallery and card)
    python -m mrhof.build_page --variant B        build/hall_B.html   (the era ribbon)
    python -m mrhof.build_page --variant C        build/hall_C.html   (the card book)
    python -m mrhof.build_page --all

The kit is imported from the SportsAnalytics checkout on this PC (SA_ROOT, else C:\\dev\\SportsAnalytics); the page it
writes carries every style inline, so the public repository and GitHub Pages need nothing from it. Single view: the
window is the page, every tab fits its screen, detail is reached by paging and drilling (Rules of Claude 21, 32).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from mrhof.paths import BUILD, DATA, ROOT

SA_ROOT = Path(os.environ.get("SA_ROOT") or r"C:\dev\SportsAnalytics")
if str(SA_ROOT) not in sys.path and SA_ROOT.exists():
    sys.path.insert(0, str(SA_ROOT))

VARIANTS = {"A": "Gallery and card", "B": "Era ribbon", "C": "Card book"}

# The Hall's own colours, read off its site and programmes on 2026-11-29 (the owner: "Make these colors closer to the
# Maine Running Hall of Fame colors you can detect"): the site's link and button blue (#2384BD, its darker #1768A7), its
# charcoal nav bar (#333 to #32373C), white pages, a serif title face; the printed programmes' parchment (#DDC4A5) and
# brown ink. On the dark page: charcoal ground, the Hall blue for edges and the selected control, parchment for labels.
HALL = {"blue": "#2384BD", "blue_dk": "#1768A7", "blue_lt": "#5AAEE0", "charcoal": "#2B2E33", "charcoal_dk": "#1C1E22",
        "parchment": "#DDC4A5", "parchment_dk": "#B89B78", "ink": "#F5F1EA", "ink2": "#DCD3C6", "brick": "#C4704F", "pine": "#3E8E6E"}
HALL_CSS = """
/* ── the Hall's palette laid over the Studies skin (identity only; the heat scales are untouched) ── */
body.gx{--st-cy:@blue_lt@;--st-cy-rgb:90,174,224;--st-pk:@parchment@;--st-vi:@blue@;--st-or:@parchment_dk@;--st-accent:@parchment@;
  --st-ink:@ink@;--st-ink2:@ink2@;--gx-gold:@parchment@;
  background:radial-gradient(1200px 700px at 10% -10%,rgba(35,132,189,.22),transparent 60%),radial-gradient(900px 600px at 100% 0%,rgba(221,196,165,.10),transparent 60%),
  linear-gradient(rgba(221,196,165,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(221,196,165,.035) 1px,transparent 1px),@charcoal_dk@ !important;
  background-size:auto,auto,44px 44px,44px 44px,auto !important}
body.gx .gx-top h1,.mr-title b,.mr-name b,.mr-era b,.mr-lb h3{font-family:Georgia,"Times New Roman",serif !important;letter-spacing:0 !important}
body.gx .gx-top h1{color:@ink@ !important}
.mr-plate,.mr-pane,.mr-tool{border-color:rgba(90,174,224,.30) !important}
.mr-plate::before{background:linear-gradient(@blue_lt@,@blue_lt@) top 8px left 8px/18px 2px no-repeat,linear-gradient(@blue_lt@,@blue_lt@) top 8px left 8px/2px 18px no-repeat,
  linear-gradient(@parchment@,@parchment@) bottom 8px right 8px/18px 2px no-repeat,linear-gradient(@parchment@,@parchment@) bottom 8px right 8px/2px 18px no-repeat !important}
.mr-pill[aria-pressed="true"],.mr-pill.on{background:linear-gradient(180deg,#BFE3F7,@blue_lt@) !important;border-color:#D8EFFB !important;color:#0B1620 !important}
.mr-badge.founder{background:linear-gradient(135deg,#F3E6D2,@parchment@ 50%,@parchment_dk@) !important;box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 0 14px rgba(221,196,165,.7) !important}
.mr-wm{-webkit-text-stroke:2px rgba(221,196,165,.22) !important}
.mr-pin circle{fill:@blue_lt@ !important}
.mr-pin:hover circle,.mr-pin.on circle{fill:@parchment@ !important}
"""
for _k, _v in HALL.items():
    HALL_CSS = HALL_CSS.replace(f"@{_k}@", _v)

CSS = r"""
/* ── Maine Running Hall of Fame (mrhof/build_page.py) ── */
html,body{height:100%;overflow:hidden}
.gx .gx-wrap{height:100dvh;max-height:100dvh;max-width:none;display:flex;flex-direction:column;overflow:hidden;padding:0 clamp(8px,1.2vw,18px);gap:8px}
.gx .gx-top{flex:none;min-height:0;margin:8px 0 0;padding:10px 16px;border-radius:18px}
.gx .gx-top h1{font-size:clamp(22px,2.2vw,34px);line-height:1;margin:0}
.gx .gx-tabs{flex:none;min-height:56px}
.gx .gx-tab{min-height:44px}
.gx .gx-panel{flex:1 1 auto;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.gx .gx-panel:not([hidden]){display:flex}
.mr-kpis{display:flex;gap:8px;flex-wrap:nowrap}
.mr-kpi{display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:96px;min-height:52px;padding:4px 14px;border-radius:14px;
  background:#0A0E17;box-shadow:inset 0 2px 6px rgba(0,0,0,.6),0 0 0 1px rgba(140,170,210,.3)}
.mr-kpi i{font-style:normal;font:800 16px/1 var(--gx-display);letter-spacing:.1em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-kpi b{font:900 24px/1.1 var(--st-num,var(--gx-display));color:var(--st-ink,#F4F6FA);font-variant-numeric:tabular-nums}
.mr-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.mr-tool{flex:none;display:flex;gap:10px;align-items:center;padding:8px 12px;border-radius:16px;background:linear-gradient(165deg,#1B2233,#121826);
  border:1px solid rgba(140,170,210,.3);box-shadow:0 10px 24px -14px rgba(0,0,0,.8),inset 0 1px 0 rgba(255,255,255,.07)}
.mr-pill{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 16px;border-radius:999px;border:1px solid rgba(255,255,255,.22);cursor:pointer;
  font:800 16px/1 var(--gx-display);letter-spacing:.04em;color:var(--st-ink,#F4F6FA);
  background:linear-gradient(180deg,rgba(255,255,255,.18),rgba(255,255,255,.04) 50%,rgba(0,0,0,.25)),#2B3650;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.4),0 6px 14px -6px rgba(0,0,0,.85)}
.mr-pill[aria-pressed="true"],.mr-pill.on{background:linear-gradient(180deg,#D8FAFE,var(--st-cy,#6EE7F5));color:#07080C;border-color:#C9FBFF;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.7),0 0 18px -4px rgba(110,231,245,.85)}
.mr-pill.hue{border-color:var(--hue);box-shadow:inset 0 1px 0 rgba(255,255,255,.4),0 0 12px -2px var(--hue)}
.mr-search{min-height:44px;padding:0 14px;border-radius:12px;border:1px solid rgba(140,170,210,.35);background:#0A0E17;color:var(--st-ink,#F4F6FA);font:600 17px/1 var(--gx-body,system-ui)}
.mr-grow{flex:1 1 auto}
.mr-body{flex:1 1 auto;min-height:0;display:flex;gap:12px;overflow:hidden}
/* plates */
.mr-grid{flex:1 1 auto;min-height:0;display:grid;grid-template-columns:repeat(6,1fr);grid-auto-rows:1fr;gap:10px;overflow:hidden}
@media (max-width:1500px){.mr-grid{grid-template-columns:repeat(5,1fr)}}
@media (max-width:1100px){.mr-grid{grid-template-columns:repeat(3,1fr)}}
@media (max-width:600px){.mr-grid{grid-template-columns:repeat(2,1fr)}}
.mr-plate{position:relative;display:flex;flex-direction:column;gap:6px;padding:12px 12px 10px;border-radius:16px;cursor:pointer;text-align:left;
  color:var(--st-ink,#F4F6FA);border:1px solid rgba(190,170,255,.28);min-height:0;overflow:hidden;
  background:linear-gradient(160deg,color-mix(in srgb,var(--hue,#6EE7F5) 22%,transparent),transparent 55%),linear-gradient(180deg,rgba(38,41,54,.95),rgba(24,26,35,.96));
  box-shadow:0 18px 36px -16px rgba(0,0,0,.8),inset 0 1px 0 rgba(255,255,255,.14);transition:transform .18s,box-shadow .18s}
.mr-plate:hover{transform:translateY(-3px);box-shadow:0 22px 40px -14px rgba(0,0,0,.9),0 0 0 2px var(--st-cy,#6EE7F5),inset 0 1px 0 rgba(255,255,255,.14)}
.mr-plate::before{content:"";position:absolute;inset:0;pointer-events:none;border-radius:16px;
  background:linear-gradient(var(--st-cy,#6EE7F5),var(--st-cy,#6EE7F5)) top 8px left 8px/18px 2px no-repeat,linear-gradient(var(--st-cy,#6EE7F5),var(--st-cy,#6EE7F5)) top 8px left 8px/2px 18px no-repeat,
  linear-gradient(var(--st-pk,#F46BB4),var(--st-pk,#F46BB4)) bottom 8px right 8px/18px 2px no-repeat,linear-gradient(var(--st-pk,#F46BB4),var(--st-pk,#F46BB4)) bottom 8px right 8px/2px 18px no-repeat}
.mr-rail{position:absolute;left:0;top:14px;bottom:14px;width:5px;border-radius:0 4px 4px 0;background:var(--hue,#6EE7F5);box-shadow:0 0 12px var(--hue,#6EE7F5)}
.mr-head{display:flex;gap:10px;align-items:center;min-height:0}
.mr-disc{flex:none;width:64px;height:64px;border-radius:50%;overflow:hidden;display:grid;place-items:center;
  background:radial-gradient(circle at 35% 30%,#3A4154,#161922);box-shadow:0 0 0 2px #07080C,0 0 0 4px var(--hue,#6EE7F5),0 8px 16px -6px rgba(0,0,0,.9)}
.mr-disc img{width:100%;height:100%;object-fit:cover;object-position:top}
.mr-disc span{font:900 24px/1 var(--gx-display);color:var(--st-ink,#F4F6FA);letter-spacing:.02em}
.mr-name{min-width:0}
.mr-name small{display:block;font:800 16px/1.1 var(--gx-display);letter-spacing:.14em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-name b{display:block;font:900 clamp(18px,1.35vw,24px)/1.05 var(--gx-display);letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mr-badges{display:flex;gap:6px;flex-wrap:wrap;min-height:0}
.mr-badge{display:inline-flex;align-items:center;min-height:26px;padding:0 9px;border-radius:999px;font:800 16px/1 var(--gx-display);letter-spacing:.04em;color:#0B0720;
  background:var(--bg,#F2C14E);box-shadow:inset 0 1px 0 rgba(255,255,255,.55),0 2px 6px rgba(0,0,0,.5)}
.mr-badge.founder{background:linear-gradient(135deg,#FFE28A,#F2C14E 50%,#C98F12);box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 0 14px rgba(242,193,78,.7)}
.mr-arche{display:flex;gap:6px;flex-wrap:wrap;margin-top:auto}
.mr-crest{display:inline-flex;align-items:center;gap:6px;min-height:28px;padding:0 10px;border-radius:8px;font:800 16px/1 var(--gx-display);color:var(--st-ink,#F4F6FA);
  background:linear-gradient(180deg,rgba(0,0,0,.65),rgba(14,12,34,.6));box-shadow:inset 0 2px 6px rgba(0,0,0,.85),0 1px 0 rgba(255,255,255,.14),inset 0 0 0 1px color-mix(in srgb,var(--hue) 60%,transparent)}
.mr-crest i{width:10px;height:10px;border-radius:50%;background:var(--hue);box-shadow:0 0 8px var(--hue)}
.mr-foot{flex:none;display:flex;align-items:center;justify-content:space-between;gap:12px}
.mr-foot .mr-count{font:800 16px/1 var(--gx-display);letter-spacing:.06em;color:var(--st-ink2,#D3D9E4)}
/* the card drill */
.mr-card{flex:1 1 auto;min-height:0;display:grid;grid-template-columns:minmax(380px,34%) 1fr;gap:12px;overflow:hidden}
@media (max-width:1100px){.mr-card{grid-template-columns:1fr}}
.mr-pane{position:relative;min-height:0;display:flex;flex-direction:column;gap:10px;padding:14px 16px;border-radius:18px;overflow:hidden;
  border:1px solid rgba(190,170,255,.28);background:linear-gradient(180deg,rgba(38,41,54,.95),rgba(24,26,35,.96));box-shadow:0 22px 44px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.12)}
.mr-pane.bio{background:linear-gradient(160deg,color-mix(in srgb,var(--hue,#6EE7F5) 18%,transparent),transparent 50%),linear-gradient(180deg,rgba(38,41,54,.95),rgba(24,26,35,.96))}
.mr-banner{display:flex;gap:16px;align-items:center;padding:12px 14px;border-radius:14px;border-left:4px solid var(--hue,#6EE7F5);
  background:linear-gradient(90deg,color-mix(in srgb,var(--hue,#6EE7F5) 34%,transparent),color-mix(in srgb,var(--hue,#6EE7F5) 8%,transparent) 70%),repeating-linear-gradient(118deg,rgba(255,255,255,.035) 0 2px,transparent 2px 9px),rgba(12,11,30,.9)}
.mr-banner .mr-disc{width:136px;height:136px}
.mr-banner .mr-disc span{font-size:44px}
.mr-title small{display:block;font:800 16px/1.1 var(--gx-display);letter-spacing:.16em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-title b{display:block;font:900 clamp(28px,2.6vw,44px)/1 var(--gx-display);letter-spacing:-.02em;text-shadow:0 2px 0 rgba(0,0,0,.35),0 10px 26px rgba(0,0,0,.45)}
.mr-title em{display:block;font:600 18px/1.2 var(--gx-body,system-ui);font-style:italic;color:var(--st-ink2,#D3D9E4);margin-top:4px}
.mr-facts{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.mr-fact{padding:8px 12px;border-radius:12px;background:linear-gradient(180deg,rgba(0,0,0,.65),rgba(14,12,34,.6));box-shadow:inset 0 2px 6px rgba(0,0,0,.85),0 1px 0 rgba(255,255,255,.14)}
.mr-fact i{display:block;font-style:normal;font:800 16px/1 var(--gx-display);letter-spacing:.12em;text-transform:uppercase;color:var(--st-accent,#F2C14E);margin-bottom:4px}
.mr-fact b{display:block;font:800 19px/1.15 var(--gx-display);color:var(--st-ink,#F4F6FA)}
.mr-fact small{display:block;font:600 16px/1.2 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-text{flex:1 1 auto;min-height:0;overflow:hidden;font:500 18px/1.45 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4);position:relative}
.mr-text p{margin:0 0 .6em}
.mr-text::after{content:"";position:absolute;left:0;right:0;bottom:0;height:60px;background:linear-gradient(transparent,rgba(24,26,35,.98))}
.mr-sec{display:flex;align-items:center;gap:10px;font:800 16px/1 var(--gx-display);letter-spacing:.16em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-sec::after{content:"";flex:1;height:1px;background:linear-gradient(90deg,rgba(242,193,78,.5),transparent)}
.mr-caps{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px}
.mr-cap{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 10px 8px 12px;border-radius:14px;
  background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(0,0,0,.25)),rgba(12,12,30,.72);border:1px solid rgba(255,255,255,.14);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 12px 24px -14px rgba(0,0,0,.8)}
.mr-cap i{display:block;font-style:normal;font:800 16px/1.1 var(--gx-display);letter-spacing:.1em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-cap small{display:block;font:600 16px/1.2 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-cap b{font:900 30px/1 var(--st-num,var(--gx-display));color:#fff;padding:6px 12px;border-radius:12px;background:#07080C;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2),0 0 14px rgba(110,231,245,.25);font-variant-numeric:tabular-nums;white-space:nowrap}
.mr-chip{display:inline-flex;align-items:center;gap:6px;min-height:28px;padding:0 10px;border-radius:999px;font:800 16px/1 var(--gx-display);letter-spacing:.04em;color:#0B0720;background:var(--c,#BFC5D2);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.5),0 2px 6px rgba(0,0,0,.5)}
.mr-chip.nm{color:var(--st-ink2,#D3D9E4);background:rgba(255,255,255,.14);box-shadow:none}
.mr-strip{position:relative;height:120px;border-radius:12px;background:linear-gradient(180deg,rgba(0,0,0,.65),rgba(14,12,34,.6));box-shadow:inset 0 2px 6px rgba(0,0,0,.85),0 1px 0 rgba(255,255,255,.14);overflow:hidden}
.mr-strip svg{width:100%;height:100%;display:block}
.mr-table{flex:1 1 auto;min-height:0;overflow:hidden;border-radius:12px;background:rgba(0,0,0,.35)}
.mr-table table{width:100%;border-collapse:collapse;font:600 16px/1.3 var(--gx-body,system-ui);color:var(--st-ink,#F4F6FA)}
.mr-table th{font:800 16px/1 var(--gx-display);letter-spacing:.1em;text-transform:uppercase;color:var(--st-accent,#F2C14E);text-align:left;padding:8px 10px;border-bottom:1px solid rgba(255,255,255,.14)}
.mr-table td{padding:7px 10px;border-bottom:1px solid rgba(255,255,255,.07);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:260px}
.mr-table td.num{font-family:var(--st-num,var(--gx-display));font-variant-numeric:tabular-nums;text-align:right}
.mr-back{min-height:44px}
/* eras */
.mr-ribbon{flex:none;display:flex;gap:8px;overflow:hidden}
.mr-era{flex:1 1 0;min-width:0;display:flex;flex-direction:column;gap:4px;padding:10px 12px;border-radius:14px;cursor:pointer;text-align:left;color:var(--st-ink,#F4F6FA);
  border:1px solid rgba(255,255,255,.14);background:linear-gradient(180deg,color-mix(in srgb,var(--hue) 26%,transparent),transparent 60%),rgba(12,12,30,.72);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 12px 24px -14px rgba(0,0,0,.8)}
.mr-era.on{box-shadow:0 0 0 2px var(--st-cy,#6EE7F5),inset 0 1px 0 rgba(255,255,255,.22)}
.mr-era small{font:800 16px/1 var(--gx-display);letter-spacing:.12em;text-transform:uppercase;color:var(--st-accent,#F2C14E)}
.mr-era b{font:900 clamp(18px,1.4vw,24px)/1 var(--gx-display);white-space:nowrap}
.mr-era span{font:600 16px/1.2 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-chart{flex:1 1 auto;min-height:0;position:relative;border-radius:16px;overflow:hidden;background:linear-gradient(180deg,#262A31,#1A1D23 60%,#14161B);box-shadow:inset 0 0 0 1px rgba(255,255,255,.08),inset 0 0 40px rgba(0,0,0,.6)}
.mr-chart svg{width:100%;height:100%;display:block}
.mr-read{flex:none;font:700 18px/1.3 var(--gx-body,system-ui);color:var(--st-ink,#F4F6FA);padding:8px 14px;border-radius:12px;background:rgba(0,0,0,.35)}
/* map */
.mr-map{flex:1 1 auto;min-height:0;position:relative;border-radius:16px;overflow:hidden;background:#0B0D12;box-shadow:inset 0 0 0 1px rgba(255,255,255,.08)}
.mr-map img{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);height:100%;width:auto;user-select:none;pointer-events:none;filter:saturate(1.05) brightness(1.02)}
.mr-map svg{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);height:100%}
.mr-pin{cursor:pointer}
.mr-pin circle{fill:var(--st-cy,#6EE7F5);fill-opacity:.55;stroke:#fff;stroke-width:1.2;transition:fill-opacity .2s}
.mr-pin:hover circle,.mr-pin.on circle{fill:var(--st-pk,#F46BB4);fill-opacity:.95}
.mr-side{flex:0 0 380px;min-height:0;display:flex;flex-direction:column;gap:10px}
@media (max-width:1100px){.mr-side{display:none}}
.mr-list{flex:1 1 auto;min-height:0;overflow:hidden;display:flex;flex-direction:column;gap:6px}
.mr-item{display:flex;gap:10px;align-items:center;min-height:44px;padding:6px 10px;border-radius:12px;background:rgba(0,0,0,.35);color:var(--st-ink,#F4F6FA);font:700 17px/1.2 var(--gx-body,system-ui);cursor:pointer;border:1px solid transparent;text-align:left}
.mr-item:hover,.mr-item.on{border-color:var(--st-cy,#6EE7F5)}
.mr-item small{display:block;font:600 16px/1.2 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-tip{position:absolute;z-index:50;pointer-events:none;padding:8px 12px;border-radius:10px;background:#07080C;color:#F4F6FA;font:700 16px/1.3 var(--gx-body,system-ui);box-shadow:0 0 0 1px rgba(110,231,245,.5),0 12px 24px rgba(0,0,0,.8);max-width:320px;display:none}
.mr-note{font:600 16px/1.35 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-src{flex:1 1 auto;min-height:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:12px;overflow:hidden}
.mr-src .mr-pane h3{margin:0;font:900 22px/1.1 var(--gx-display);color:var(--st-ink,#F4F6FA)}
.mr-src .mr-pane p,.mr-src .mr-pane li{font:600 17px/1.4 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4)}
.mr-src .mr-pane ul{margin:0;padding-left:20px}
.mr-wm{position:absolute;right:18px;bottom:0;font:900 150px/.8 var(--gx-display);letter-spacing:-.04em;color:transparent;pointer-events:none;-webkit-text-stroke:2px rgba(157,123,255,.22);user-select:none}
/* card book */
.mr-book{flex:1 1 auto;min-height:0;display:flex;flex-direction:column;gap:10px;overflow:hidden}
.mr-booknav{flex:none;display:flex;gap:8px;align-items:center;justify-content:center}
.mr-mini{width:44px;height:44px;border-radius:50%;overflow:hidden;cursor:pointer;border:2px solid transparent;background:#161922;display:grid;place-items:center;padding:0}
.mr-mini img{width:100%;height:100%;object-fit:cover}
.mr-mini span{font:900 16px/1 var(--gx-display);color:#F4F6FA}
.mr-mini.on{border-color:var(--st-cy,#6EE7F5);box-shadow:0 0 12px var(--st-cy,#6EE7F5)}
/* a story on the card (the torch) */
.mr-storyph{display:flex;flex-direction:column;gap:6px;align-items:center}
.mr-storyph .mr-row{flex-direction:column;gap:6px}
.mr-storyph .mr-pill{min-height:44px;padding:0 10px;font-size:16px}
.mr-story{display:grid;grid-template-columns:150px 1fr;gap:12px;align-items:start;padding:10px;border-radius:14px;
  background:linear-gradient(135deg,rgba(221,196,165,.22),rgba(221,196,165,.04) 60%),rgba(12,14,20,.7);border:1px solid rgba(221,196,165,.45);box-shadow:0 0 18px -6px rgba(221,196,165,.6)}
.mr-story img{width:150px;height:166px;object-fit:cover;object-position:center 30%;border-radius:10px;filter:sepia(.25) contrast(1.05);box-shadow:0 0 0 2px #07080C,0 0 0 3px rgba(221,196,165,.7)}
.mr-story q{display:block;font:italic 600 18px/1.3 Georgia,serif;color:var(--st-ink,#F5F1EA);margin:4px 0}
.mr-story small{display:block;font:600 16px/1.3 var(--gx-body,system-ui);color:var(--st-ink2,#DCD3C6);margin-top:2px}
.mr-story a{color:#9FD2F0}
/* leaderboards */
.mr-lbs{flex:1 1 auto;min-height:0;display:grid;gap:12px;overflow:hidden}
.mr-lb{gap:8px}
.mr-lbh{display:flex;align-items:baseline;justify-content:space-between;gap:10px}
.mr-lb h3{margin:0;font:900 24px/1.1 var(--gx-display);color:var(--st-ink,#F4F6FA)}
.mr-lbl{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px;min-height:0;overflow:hidden}
.mr-lbr{width:100%;display:grid;grid-template-columns:40px 52px minmax(0,1.4fr) minmax(60px,1fr) auto;align-items:center;gap:10px;min-height:56px;padding:4px 10px;
  border-radius:14px;border:1px solid rgba(255,255,255,.12);cursor:pointer;text-align:left;color:var(--st-ink,#F4F6FA);
  background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(0,0,0,.25)),rgba(12,14,20,.72);box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 10px 20px -14px rgba(0,0,0,.8)}
.mr-lbr:hover{border-color:var(--st-cy,#5AAEE0)}
.mr-lbr .mr-disc{width:48px;height:48px;box-shadow:0 0 0 2px #07080C,0 0 0 3px rgba(221,196,165,.6)}
.mr-lbr .mr-disc span{font-size:18px}
.mr-rank{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;font:900 18px/1 var(--gx-display);color:var(--st-ink,#F4F6FA);background:#07080C;box-shadow:inset 0 0 0 1px rgba(255,255,255,.25)}
.mr-lbn{min-width:0}
.mr-lbn b{display:block;font:800 18px/1.1 var(--gx-display);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mr-lbn small{display:block;font:600 16px/1.2 var(--gx-body,system-ui);color:var(--st-ink2,#D3D9E4);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mr-lbbar{height:12px;border-radius:999px;background:rgba(0,0,0,.55);box-shadow:inset 0 1px 3px rgba(0,0,0,.8);overflow:hidden}
.mr-lbbar i{display:block;height:100%;border-radius:999px;box-shadow:0 0 10px rgba(255,255,255,.25);transform-origin:left;animation:mr-grow .6s ease-out both}
@keyframes mr-grow{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
.mr-lbv{font:900 24px/1 var(--st-num,var(--gx-display));font-variant-numeric:tabular-nums;padding:6px 10px;border-radius:10px;background:#07080C;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2);white-space:nowrap}
@media (prefers-reduced-motion:reduce){*{transition:none !important;animation:none !important}}
@keyframes mr-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.mr-anim{animation:mr-in .28s ease-out both}
"""


def fmt_js() -> str:
    return r"""
(function(){
const D = window.MRHOF;
const V = document.body.getAttribute('data-variant') || 'A';
const HEAT_POS = D.tokens.HEAT_POS, HEAT_NEG = D.tokens.HEAT_NEG, HEAT_EVEN = D.tokens.HEAT_EVEN, CUTS = D.tokens.Z_CUTS;
// the Hall's family: its blue, parchment and charcoal, widened with Maine's own pine, coast, granite and brick so
// eleven archetypes stay apart (identity only; times wear the heat scale)
const HUES = {gold:'#DDC4A5',amber:'#D9A76A',teal:'#4FB3A9',cyan:'#5AAEE0',pink:'#E0A9A0',lime:'#9CC27A',coral:'#C4704F',blue:'#2384BD',
  orange:'#CF8A55',green:'#3E8E6E',violet:'#8FA3C7',sky:'#7FC4EA',magenta:'#B88AA8'};
const CLASS_HUES = ['#5AAEE0','#DDC4A5','#4FB3A9','#C4704F','#9CC27A','#2384BD','#D9A76A','#8FA3C7','#3E8E6E','#7FC4EA'];
const words = {4:['▲▲','ELITE'],3:['▲','STRONG'],2:['▲','GOOD'],1:['▲','ABOVE AVG'],0:['≈','AVERAGE'],'-1':['▼','BELOW AVG'],'-2':['▼','WEAK'],'-3':['▼','POOR'],'-4':['▼▼','BAD']};
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function hhmmss(s){if(s==null)return '';s=Math.round(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return h?`${h}:${String(m).padStart(2,'0')}:${String(x).padStart(2,'0')}`:`${m}:${String(x).padStart(2,'0')}`;}
function step(z){if(z==null||!isFinite(z))return null;let k=0;for(const c of CUTS){if(Math.abs(z)>=c)k++;}return z<0?-k:k;}
function heatColour(st){if(st==null)return null;if(st===0)return HEAT_EVEN;return st>0?HEAT_POS[st-1]:HEAT_NEG[-st-1];}
function classHue(y){return CLASS_HUES[Math.floor((y-1989)/4)%CLASS_HUES.length];}
function initials(n){return n.split(/\s+/).filter(w=>/^[A-Z]/.test(w)).map(w=>w[0]).slice(0,2).join('');}
function photo(c,w){const p=c.photos&&c.photos[0];if(!p)return '';return p.local?'assets/'+esc(p.url):esc(p.url)+'?w='+Math.max(1200,w||0);}
function disc(c,size){const u=photo(c,size||400);return `<span class="mr-disc" aria-hidden="true">${u?`<img src="${u}" alt="">`:`<span>${esc(initials(c.name))}</span>`}</span>`;}
function hueOf(c){return c.archetypes&&c.archetypes.length?HUES[c.archetypes[0].hue]||classHue(c.class_year):classHue(c.class_year);}
function badges(c){return c.badges.map(b=>`<span class="mr-badge ${b.name==='Founder'?'founder':''}" style="--bg:${HUES[b.hue]||'#F2C14E'}" title="${esc(b.why)}">${esc(b.name)}</span>`).join('');}
function crests(c,n){return (c.archetypes||[]).slice(0,n||3).map(a=>`<span class="mr-crest" style="--hue:${HUES[a.hue]||'#6EE7F5'}" title="${esc(a.rule)}"><i aria-hidden="true"></i>${esc(a.name)}</span>`).join('');}
// a time against its frame: the year's field at that distance, else the whole 1999 to 2015 field at that distance
function frameFor(dist,year){const S=D.series;if(!S||!S.year)return null;const i=year?S.year.indexOf(year):-1;
  if(i>=0&&S['median_'+dist]&&S['median_'+dist][i]!=null&&S['sd_'+dist]&&S['sd_'+dist][i])return{median:S['median_'+dist][i],sd:S['sd_'+dist][i],n:S['n_'+dist][i],label:`${dist} fields of ${year}`};
  const a=S.all&&S.all[dist];if(a&&a.median&&a.sd)return{median:a.median,sd:a.sd,n:a.n,label:`${dist} fields, ${a.years}`};return null;}
function zOf(r){if(!r.distance_text||!r.time_s)return null;const f=frameFor(r.distance_text,r.year);if(!f)return null;return{z:(f.median-r.time_s)/f.sd,frame:f};}
function chip(zr){if(!zr)return `<span class="mr-chip nm" title="no field of that distance to compare against">NOT MEASURED</span>`;const st=step(zr.z),w=words[st]||words[0];
  return `<span class="mr-chip" style="--c:${heatColour(st)}" title="z ${zr.z.toFixed(2)} against ${esc(zr.frame.label)} (n ${zr.frame.n}); faster than the field is green">${w[0]} ${w[1]}</span>`;}
function eraOf(c){const ys=c.years_active||[];const y=ys.length?ys[Math.floor(ys.length/2)]:c.class_year;const e=(D.eras||[]).find(e=>e.scope==='league'&&e.method==='pelt'&&y>=e.year_from&&y<=e.year_to);
  if(e)return e.label;const d=(D.eras||[]).find(e=>e.scope==='league'&&e.method==='decade'&&y>=e.year_from&&y<=e.year_to);return d?d.label:'';}
const cards=D.cards.filter(c=>c.kind!=='race').sort((a,b)=>a.class_year-b.class_year||a.name.localeCompare(b.name));
const races=D.cards.filter(c=>c.kind==='race');
const classYears=[...new Set(cards.map(c=>c.class_year))].sort();
const state={page:0,cls:null,arche:null,q:'',open:null,era:null,per:18,book:0};
const PER=()=>window.innerWidth<600?6:window.innerWidth<1100?9:window.innerWidth<1500?15:18;

/* ─ the Hall ─ */
function plate(c){return `<button class="mr-plate mr-anim" data-id="${c.page_id}" style="--hue:${hueOf(c)}" aria-label="${esc(c.name)}, class of ${c.class_year}">
  <span class="mr-rail" aria-hidden="true"></span>
  <span class="mr-head">${disc(c,200)}<span class="mr-name"><small>Class of ${c.class_year}</small><b>${esc(c.name)}</b></span></span>
  <span class="mr-badges">${badges(c)}</span>
  <span class="mr-arche">${crests(c,2)}</span></button>`;}
function filtered(){let L=cards;if(state.cls)L=L.filter(c=>c.class_year===state.cls);if(state.arche)L=L.filter(c=>(c.archetypes||[]).some(a=>a.name===state.arche));
  if(state.era){const e=D.eras.find(x=>x.label===state.era&&x.scope==='league');if(e)L=L.filter(c=>{const ys=c.years_active||[];const y=ys.length?ys[Math.floor(ys.length/2)]:c.class_year;return y>=e.year_from&&y<=e.year_to;});}
  if(state.q){const q=state.q.toLowerCase();L=L.filter(c=>(c.name+' '+(c.hometown&&c.hometown.town||'')+' '+(c.high_schools||[]).map(h=>h.name).join(' ')).toLowerCase().includes(q));}return L;}
function renderHall(){const root=document.getElementById('mr-hall');if(!root)return;
  if(state.open){root.innerHTML=cardView(state.open);wire(root);return;}
  if(V==='C'){root.innerHTML=bookView();wire(root);return;}
  const L=filtered();state.per=PER();const pages=Math.max(1,Math.ceil(L.length/state.per));state.page=Math.min(state.page,pages-1);
  const slice=L.slice(state.page*state.per,(state.page+1)*state.per);
  const archeNames=Object.keys(D.racer_vocabulary||{});
  const ribbon=V==='B'?`<div class="mr-ribbon">${D.eras.filter(e=>e.scope==='league'&&e.method==='pelt').map((e,i)=>`<button class="mr-era ${state.era===e.label?'on':''}" data-era="${esc(e.label)}" style="--hue:${CLASS_HUES[i%CLASS_HUES.length]}"><small>Era</small><b>${esc(e.label)}</b><span>${e.n.toLocaleString()} finishes in the volumes</span></button>`).join('')}
     ${D.eras.filter(e=>e.scope==='league'&&e.method==='decade').map((e,i)=>`<button class="mr-era ${state.era===e.label?'on':''}" data-era="${esc(e.label)}" style="--hue:${CLASS_HUES[(i+4)%CLASS_HUES.length]}"><small>Decade</small><b>${esc(e.label)}</b><span>${e.n} inducted</span></button>`).join('')}</div>`:'';
  root.innerHTML=`${ribbon}<div class="mr-tool">
    <span class="mr-sec" style="flex:none">Class</span><div class="mr-row">${['All',...classYears].map(y=>`<button class="mr-pill" data-cls="${y}" aria-pressed="${(y==='All'&&!state.cls)||state.cls===y}">${y}</button>`).join('')}</div>
    <span class="mr-grow"></span><input class="mr-search" type="search" placeholder="Name, town or school" aria-label="Search by name, town or school" value="${esc(state.q)}"></div>
    <div class="mr-tool"><span class="mr-sec" style="flex:none">Archetype</span><div class="mr-row">${archeNames.map(a=>`<button class="mr-pill hue" data-arche="${esc(a)}" style="--hue:${HUES[D.racer_vocabulary[a][0]]||'#6EE7F5'}" aria-pressed="${state.arche===a}" title="${esc(D.racer_vocabulary[a][1])}">${esc(a)}</button>`).join('')}</div></div>
    <div class="mr-grid">${slice.map(plate).join('')}</div>
    <div class="mr-foot"><button class="mr-pill" data-pg="-1" ${state.page===0?'disabled':''}>Previous</button><span class="mr-count">${L.length} inductees, page ${state.page+1} of ${pages}</span><button class="mr-pill" data-pg="1" ${state.page>=pages-1?'disabled':''}>Next</button></div>`;
  wire(root);}
function resultsRows(c){return (c.results||[]).slice().sort((a,b)=>(a.year||9999)-(b.year||9999));}
function careerStrip(c){const rs=resultsRows(c).filter(r=>r.year&&r.time_s);if(rs.length<2)return `<div class="mr-note">Not enough dated times for a career strip (${rs.length} dated).</div>`;
  const ys=rs.map(r=>r.year),y0=Math.min(...ys),y1=Math.max(...ys),W=1000,H=120;const x=y=>20+(y-y0)/Math.max(1,y1-y0)*(W-40);
  const phases=(D.eras||[]).filter(e=>e.scope==='career'&&e.inductee_id===c.page_id&&e.label!=='not measured');
  const bands=phases.map(p=>`<rect x="${x(p.year_from)-8}" y="10" width="${Math.max(16,x(p.year_to)-x(p.year_from)+16)}" height="${H-30}" rx="8" fill="${p.label==='peak'?'rgba(74,222,128,.14)':p.label==='rising'?'rgba(110,231,245,.10)':'rgba(247,161,90,.10)'}"/><text x="${(x(p.year_from)+x(p.year_to))/2}" y="${H-8}" text-anchor="middle" font-size="16" font-weight="800" fill="#D3D9E4" font-family="var(--gx-display)">${p.label.toUpperCase()}</text>`).join('');
  const dots=rs.map(r=>{const zr=zOf(r);const st=zr?step(zr.z):null;const col=heatColour(st)||'#BFC5D2';const rad=r.distance_km?Math.min(14,5+Math.sqrt(r.distance_km)*1.6):6;
    return `<circle cx="${x(r.year)}" cy="${H/2-6}" r="${rad}" fill="${col}" fill-opacity=".92" stroke="#07080C" stroke-width="1.5"><title>${esc(r.event||r.distance_text||'time')} ${r.year}: ${hhmmss(r.time_s)}${zr?` (${words[step(zr.z)][1].toLowerCase()} against ${zr.frame.label})`:''}</title></circle>`;}).join('');
  const ticks=[y0,y1].map(y=>`<text x="${x(y)}" y="18" text-anchor="middle" font-size="16" font-weight="800" fill="#F2C14E" font-family="var(--gx-display)">${y}</text>`).join('');
  return `<div class="mr-strip"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Career strip, one dot per dated time, ${y0} to ${y1}">${bands}${ticks}${dots}</svg></div>`;}
function cardView(id){const c=cards.find(x=>x.page_id===id)||races.find(x=>x.page_id===id);if(!c)return '';const hue=hueOf(c);
  const ht=c.hometown?`${esc(c.hometown.town)}${c.hometown.state?', '+esc(c.hometown.state):''}`:'not in the bio';
  const best=Object.entries(c.best||{}).sort((a,b)=>(a[1].distance_km||0)-(b[1].distance_km||0));
  const rows=resultsRows(c);const tag=(D.taglines||{})[c.page_id]||'';
  const nav=V==='C'?`<div class="mr-booknav">${bookNav(c)}</div>`:`<button class="mr-pill mr-back" data-back="1">Back to the Hall</button>`;
  return `<div class="mr-tool">${nav}<span class="mr-grow"></span><span class="mr-note">${esc(eraOf(c)?'Era '+eraOf(c):'')}</span></div>
  <div class="mr-card">
   <section class="mr-pane bio mr-anim" style="--hue:${hue}" aria-label="Who ${esc(c.name)} is">
    <div class="mr-banner">${disc(c,600)}<div class="mr-title"><small>Class of ${c.class_year}${c.formal_name?' , '+esc(c.formal_name):''}</small><b>${esc(c.name)}</b>${tag?`<em>${esc(tag)}</em>`:''}</div></div>
    <div class="mr-badges">${badges(c)}${crests(c,4)}</div>
    <div class="mr-facts">
      <div class="mr-fact"><i>Hometown</i><b>${ht}</b>${c.hometown&&c.hometown.kind&&c.hometown.kind!=='unclear'?`<small>${esc(c.hometown.kind.replace('_',' '))}</small>`:''}</div>
      <div class="mr-fact"><i>Born</i><b>${c.born_year||'not in the bio'}</b>${c.died_year?`<small>died ${c.died_year}</small>`:''}</div>
      <div class="mr-fact"><i>High school</i><b>${c.high_schools.length?esc(c.high_schools[0].name):'not in the bio'}</b>${c.high_schools.length>1?`<small>and ${c.high_schools.length-1} more</small>`:''}</div>
      <div class="mr-fact"><i>College</i><b>${c.colleges.length?esc(c.colleges[0].name):'not in the bio'}</b>${c.colleges.length>1?`<small>and ${c.colleges.length-1} more</small>`:''}</div>
    </div>
    ${c.award_items&&c.award_items.length?`<div class="mr-sec">Honours</div><div class="mr-badges">${c.award_items.slice(0,8).map(a=>`<span class="mr-crest" style="--hue:${HUES.gold}" title="${esc(a.sentence||'')}"><i aria-hidden="true"></i>${esc(a.text||a.award_type)}${a.year?' '+a.year:''}</span>`).join('')}</div>`:''}
    ${(c.stories||[]).map((st,si)=>`<div class="mr-story"><div class="mr-storyph"><img id="mr-st${si}" src="assets/${esc(st.photo)}" alt="${esc(c.name)} carrying the Olympic torch, ${st.year}">
      ${(st.photos||[]).length>1?`<div class="mr-row" role="group" aria-label="Which picture">${st.photos.map((ph,pi)=>`<button class="mr-pill mr-phs" data-img="mr-st${si}" data-src="assets/${esc(ph.src)}" title="${esc(ph.note)}" aria-pressed="${pi===0}">${esc(ph.label)}</button>`).join('')}</div>`:''}</div><div><div class="mr-sec">${esc(st.title)}</div>
      <q>${esc(st.quote)}</q><small>${esc(st.summary)}</small><small>Where: ${esc(st.where_source)}; ${esc(st.where_family)}.</small>
      <small>${st.sources.map(x=>`<a href="${esc(x.url)}" target="_blank" rel="noopener" aria-label="${esc(x.text)}, opens in a new tab">${esc(x.text)}</a>`).join('<br>')}</small></div></div>`).join('')}
    <div class="mr-sec">Story</div><div class="mr-text">${c.bio.split('\n\n').slice(0,6).map(p=>`<p>${esc(p)}</p>`).join('')}</div>
    <span class="mr-wm" aria-hidden="true">${c.class_year}</span>
   </section>
   <section class="mr-pane mr-anim" aria-label="What ${esc(c.name)} ran">
    <div class="mr-sec">Best times by distance</div>
    <div class="mr-caps">${best.length?best.map(([d,r])=>`<div class="mr-cap"><div><i>${esc(d)}</i><small>${r.year||'year not given'}${r.event?', '+esc(r.event):''}</small>${chip(zOf(r))}</div><b>${hhmmss(r.time_s)}</b></div>`).join(''):'<div class="mr-note">No times in the bio or the volumes.</div>'}</div>
    <div class="mr-sec">Career, year by year</div>${careerStrip(c)}
    <div class="mr-sec">Every time on record (${rows.length})</div>
    <div class="mr-table"><table><thead><tr><th>Year</th><th>Event</th><th>Distance</th><th style="text-align:right">Time</th><th>Against the field</th><th>Source</th></tr></thead><tbody>
    ${rows.slice(0,14).map(r=>`<tr><td class="num">${r.year||''}</td><td title="${esc(r.sentence||'')}">${esc(r.event||'')}</td><td>${esc(r.distance_text||'')}</td><td class="num">${hhmmss(r.time_s)}</td><td>${chip(zOf(r))}</td><td>${esc(r.source)}</td></tr>`).join('')}
    ${rows.length>14?`<tr><td colspan="6" class="mr-note">and ${rows.length-14} more in the database</td></tr>`:''}</tbody></table></div>
   </section></div>`;}
document.addEventListener('click',e=>{const b=e.target.closest('.mr-phs');if(!b)return;const img=document.getElementById(b.getAttribute('data-img'));if(img)img.src=b.getAttribute('data-src');
  b.parentElement.querySelectorAll('.mr-phs').forEach(x=>x.setAttribute('aria-pressed',x===b));});
function bookNav(c){const i=cards.indexOf(c);const around=cards.slice(Math.max(0,i-6),Math.min(cards.length,i+7));
  return `<button class="mr-pill" data-book="-1">Previous</button>${around.map(x=>`<button class="mr-mini ${x===c?'on':''}" data-id="${x.page_id}" title="${esc(x.name)}">${photo(x,120)?`<img src="${photo(x,120)}" alt="">`:`<span>${esc(initials(x.name))}</span>`}</button>`).join('')}<button class="mr-pill" data-book="1">Next</button>`;}
function bookView(){const c=cards[state.book];return cardView(c.page_id);}
function wire(root){root.querySelectorAll('[data-id]').forEach(b=>b.addEventListener('click',()=>{const id=+b.getAttribute('data-id');if(V==='C'){state.book=cards.findIndex(x=>x.page_id===id);state.open=null;}else state.open=id;renderHall();}));
  root.querySelectorAll('[data-back]').forEach(b=>b.addEventListener('click',()=>{state.open=null;renderHall();}));
  root.querySelectorAll('[data-cls]').forEach(b=>b.addEventListener('click',()=>{const v=b.getAttribute('data-cls');state.cls=v==='All'?null:+v;state.page=0;renderHall();}));
  root.querySelectorAll('[data-arche]').forEach(b=>b.addEventListener('click',()=>{const v=b.getAttribute('data-arche');state.arche=state.arche===v?null:v;state.page=0;renderHall();}));
  root.querySelectorAll('[data-era]').forEach(b=>b.addEventListener('click',()=>{const v=b.getAttribute('data-era');state.era=state.era===v?null:v;state.page=0;renderHall();}));
  root.querySelectorAll('[data-pg]').forEach(b=>b.addEventListener('click',()=>{state.page+=+b.getAttribute('data-pg');renderHall();}));
  root.querySelectorAll('[data-book]').forEach(b=>b.addEventListener('click',()=>{state.book=(state.book+ +b.getAttribute('data-book')+cards.length)%cards.length;renderHall();}));
  const s=root.querySelector('.mr-search');if(s)s.addEventListener('input',()=>{state.q=s.value;state.page=0;const pos=s.selectionStart;renderHall();const n=root.querySelector('.mr-search');if(n){n.focus();n.setSelectionRange(pos,pos);}});}

/* ─ the Eras ─ */
function renderEras(){const root=document.getElementById('mr-eras');if(!root)return;const S=D.series;if(!S||!S.year){root.innerHTML='<div class="mr-note">Eras not built yet.</div>';return;}
  const W=1200,H=520,L=70,R=30,T=30,B=60;const years=S.year;const y0=1985,y1=Math.max(...years,2026);const x=y=>L+(y-y0)/(y1-y0)*(W-L-R);
  const fin=S.finishers.map(v=>v||0);const fmax=Math.max(...fin,1);const yF=v=>T+(1-v/fmax)*(H-T-B);
  const imax=Math.max(...S.inductees,1);
  const pelt=D.eras.filter(e=>e.scope==='league'&&e.method==='pelt');
  const bands=pelt.map((e,i)=>`<rect x="${x(e.year_from)-6}" y="${T}" width="${x(e.year_to)-x(e.year_from)+12}" height="${H-T-B}" fill="${CLASS_HUES[i%CLASS_HUES.length]}" fill-opacity=".12" rx="8"/><text x="${(x(e.year_from)+x(e.year_to))/2}" y="${T+22}" text-anchor="middle" font-size="18" font-weight="900" fill="#F4F6FA" font-family="var(--gx-display)">${esc(e.label)}</text>`).join('');
  const bars=years.map((y,i)=>fin[i]?`<rect x="${x(y)-7}" y="${yF(fin[i])}" width="14" height="${H-B-yF(fin[i])}" rx="3" fill="#6EE7F5" fill-opacity=".8"><title>${y}: ${fin[i].toLocaleString()} finishers in the volume</title></rect>`:'').join('');
  const dots=years.map((y,i)=>S.inductees[i]?`<circle cx="${x(y)}" cy="${H-B-24-S.inductees[i]*14}" r="${6+S.inductees[i]*1.2}" fill="#F2C14E" stroke="#07080C" stroke-width="1.5"><title>Class of ${y}: ${S.inductees[i]} inducted</title></circle><text x="${x(y)}" y="${H-B-20-S.inductees[i]*14}" text-anchor="middle" font-size="16" font-weight="900" fill="#0B0720" font-family="var(--gx-display)">${S.inductees[i]}</text>`:'').join('');
  const decades=[];for(let d=1990;d<=y1;d+=10)decades.push(`<line x1="${x(d)}" x2="${x(d)}" y1="${T}" y2="${H-B}" stroke="rgba(255,255,255,.18)" stroke-dasharray="4 6"/><text x="${x(d)}" y="${H-B+28}" text-anchor="middle" font-size="18" font-weight="800" fill="#F2C14E" font-family="var(--gx-display)">${d}</text>`);
  const med=S['median_10K'].map((v,i)=>v?`<circle cx="${x(years[i])}" cy="${T+(v-1800)/(4200-1800)*(H-T-B)}" r="6" fill="#F46BB4" stroke="#07080C" stroke-width="1.2"><title>${years[i]}: median 10K ${hhmmss(v)} (n ${S['n_10K'][i]})</title></circle>`:'').join('');
  const read=pelt.length?`The volumes split into ${pelt.length} eras where the fields and the 5K and 10K medians change level together; the gold dots are each class, the cyan bars are the finishers recorded that year, the pink dots the year's median 10K.`:'Not measured: no era cuts yet.';
  root.innerHTML=`<div class="mr-tool"><span class="mr-sec" style="flex:none">Eras</span><div class="mr-row">${pelt.map((e,i)=>`<span class="mr-pill hue" style="--hue:${CLASS_HUES[i%CLASS_HUES.length]}">${esc(e.label)}: ${e.n.toLocaleString()} finishes</span>`).join('')}</div><span class="mr-grow"></span><button class="mr-pill" data-twin="1" aria-pressed="false">Table</button></div>
  <div class="mr-chart" id="mr-erachart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Maine running by year: finishers, classes, median 10K and the eras">${bands}${decades.join('')}${bars}${med}${dots}
   <text x="${L}" y="${T-8}" font-size="16" font-weight="800" fill="#D3D9E4" font-family="var(--gx-display)">finishers recorded, each year of the volumes</text>
   <text x="${W-R}" y="${H-B+52}" text-anchor="end" font-size="16" font-weight="800" fill="#D3D9E4" font-family="var(--gx-display)">year, 1985 to ${y1}</text></svg>
   <table class="mr-twin" hidden></table></div><div class="mr-read">${read}</div>`;
  const twin=`<div class="mr-table" style="position:absolute;inset:0;padding:10px"><table><thead><tr><th>Year</th><th>Finishers</th><th>Races</th><th>Inducted</th><th>Median 5K</th><th>Median 10K</th><th>Median marathon</th><th>Women share</th></tr></thead><tbody>${years.map((y,i)=>`<tr><td class="num">${y}</td><td class="num">${fin[i]?fin[i].toLocaleString():''}</td><td class="num">${S.races[i]||''}</td><td class="num">${S.inductees[i]||''}</td><td class="num">${hhmmss(S['median_5K'][i])}</td><td class="num">${hhmmss(S['median_10K'][i])}</td><td class="num">${hhmmss(S['median_Marathon'][i])}</td><td class="num">${S.women_share[i]!=null?Math.round(S.women_share[i]*100)+' percent':''}</td></tr>`).join('')}</tbody></table></div>`;
  const btn=root.querySelector('[data-twin]');btn.addEventListener('click',()=>{const on=btn.getAttribute('aria-pressed')!=='true';btn.setAttribute('aria-pressed',on);const ch=root.querySelector('#mr-erachart');ch.querySelector('svg').style.visibility=on?'hidden':'visible';let t=ch.querySelector('.mr-table');if(on&&!t){ch.insertAdjacentHTML('beforeend',twin);}else if(t)t.remove();});}

/* ─ the map ─ */
function renderMap(){const root=document.getElementById('mr-map');if(!root)return;const M=D.basemap;const [W,S,E,N]=M.bbox;const [pw,ph]=M.px;
  const px=lon=>(lon-W)/(E-W)*pw,py=lat=>(N-lat)/(N-S)*ph;const fmax=Math.max(...D.pins.map(p=>p.finishers),1);
  const pins=D.pins.map((p,i)=>`<g class="mr-pin" data-pin="${i}" tabindex="0" role="button" aria-label="${esc(p.town)}: ${p.races} races, ${p.finishers.toLocaleString()} finishers"><circle cx="${px(p.lon)}" cy="${py(p.lat)}" r="${8+Math.sqrt(p.finishers/fmax)*46}"/></g>`).join('');
  const inducted=races.map(r=>`<button class="mr-item" data-race="${r.page_id}"><span>${esc(r.name)}<small>Inducted ${r.class_year}</small></span></button>`).join('');
  root.innerHTML=`<div class="mr-body"><div class="mr-map"><img src="${esc(D.basemap.src)}" alt="Maine, relief"><svg viewBox="0 0 ${pw} ${ph}" aria-label="Race towns, one dot per town, sized by finishers">${pins}</svg><div class="mr-tip" id="mr-tip"></div></div>
   <aside class="mr-side"><div class="mr-pane"><div class="mr-sec">The inducted races</div><div class="mr-list">${inducted}</div></div>
   <div class="mr-pane"><div class="mr-sec">On the map</div><div class="mr-note" id="mr-pininfo">${D.pins.length} towns held the ${D.pins.reduce((a,p)=>a+p.races,0).toLocaleString()} races in the 1999 to 2015 volumes. Bigger dot, more finishers. Hover or tap a dot.</div></div></aside></div>`;
  const tip=root.querySelector('#mr-tip'),info=root.querySelector('#mr-pininfo');
  root.querySelectorAll('.mr-pin').forEach(g=>{const p=D.pins[+g.getAttribute('data-pin')];const show=ev=>{tip.style.display='block';tip.innerHTML=`<b>${esc(p.town)}</b><br>${p.races} races, ${p.finishers.toLocaleString()} finishers<br>${p.years[0]} to ${p.years[p.years.length-1]}`;const r=root.querySelector('.mr-map').getBoundingClientRect();tip.style.left=(ev.clientX-r.left+14)+'px';tip.style.top=(ev.clientY-r.top-10)+'px';};
    g.addEventListener('mousemove',show);g.addEventListener('mouseleave',()=>tip.style.display='none');g.addEventListener('click',()=>{root.querySelectorAll('.mr-pin').forEach(x=>x.classList.remove('on'));g.classList.add('on');info.innerHTML=`<b>${esc(p.town)}</b>: ${p.races} races, ${p.finishers.toLocaleString()} finishers, ${p.years[0]} to ${p.years[p.years.length-1]}.<br>${p.names.map(esc).join(', ')}`;});});
  root.querySelectorAll('[data-race]').forEach(b=>b.addEventListener('click',()=>{const id=+b.getAttribute('data-race');document.querySelector('[data-tab="hall"],.gx-tab[data-id="hall"]')?.click();state.open=id;renderHall();}));}

/* ─ leaderboards: every board a best, single view, paged by group ─ */
const LB_GROUPS={'Fastest times':k=>k.startsWith('fastest_'),'Miles and years':k=>['most_finishes','longest_span','oldest_finish','most_distances'].includes(k),'Wins and honours':k=>['most_wins','most_honours'].includes(k)};
const lbState={group:'Fastest times',page:0};
function lbFmt(b,v){return b.kind==='time'?hhmmss(v):v.toLocaleString()+(b.unit&&b.unit!=='count'?' '+b.unit:'');}
function board(key,b,n){const rows=b.rows.slice(0,n);const vals=rows.map(r=>r.value);const best=b.kind==='time'?Math.min(...vals):Math.max(...vals);const worst=b.kind==='time'?Math.max(...vals):0;
  const w=v=>b.kind==='time'?(worst===best?100:30+70*(worst-v)/(worst-best)):(best?100*v/best:0);
  return `<section class="mr-lb mr-pane mr-anim" aria-label="${esc(b.title)}"><div class="mr-lbh"><h3>${esc(b.title)}</h3><span class="mr-note" title="${esc(b.rule)}">${b.rows.length} on the board</span></div>
   <ol class="mr-lbl">${rows.map((r,i)=>{const c=cards.find(x=>x.page_id===r.page_id)||{};const medal=i<3?['#E8C774','#C9D3DE','#C98F5E'][i]:null;
    return `<li><button class="mr-lbr" data-id="${r.page_id}" title="${esc(r.event||r.note||'')}${r.year?' '+r.year:''}${r.source?', '+esc(r.source):''}">
     <span class="mr-rank" style="${medal?`background:${medal};color:#14161B`:''}">${i+1}</span>${disc(c,120)}
     <span class="mr-lbn"><b>${esc(r.name)}</b><small>Class of ${r.class_year}${r.year?', '+r.year:''}${r.event?', '+esc(r.event):''}</small></span>
     <span class="mr-lbbar"><i style="width:${w(r.value).toFixed(1)}%;background:${classHue(r.class_year)}"></i></span><span class="mr-lbv">${lbFmt(b,r.value)}</span></button></li>`;}).join('')}</ol></section>`;}
function renderBoards(){const root=document.getElementById('mr-boards');if(!root)return;const B=D.leaderboards||{};
  const keys=Object.keys(B).filter(LB_GROUPS[lbState.group]);const per=window.innerWidth<1100?1:window.innerWidth<1500?2:3;const n=window.innerHeight<800?5:window.innerHeight<950?6:8;
  const pages=Math.max(1,Math.ceil(keys.length/per));lbState.page=Math.min(lbState.page,pages-1);const show=keys.slice(lbState.page*per,(lbState.page+1)*per);
  root.innerHTML=`<div class="mr-tool"><span class="mr-sec" style="flex:none">Boards</span><div class="mr-row">${Object.keys(LB_GROUPS).map(g=>`<button class="mr-pill" data-lbg="${esc(g)}" aria-pressed="${lbState.group===g}">${esc(g)}</button>`).join('')}</div>
   <span class="mr-grow"></span><button class="mr-pill" data-lbp="-1" ${lbState.page===0?'disabled':''}>Previous</button><span class="mr-count">${lbState.page+1} of ${pages}</span><button class="mr-pill" data-lbp="1" ${lbState.page>=pages-1?'disabled':''}>Next</button></div>
   <div class="mr-lbs" style="grid-template-columns:repeat(${per},1fr)">${show.map(k=>board(k,B[k],n)).join('')}</div>
   <div class="mr-read">Every board is a best. A time counts once it fits its distance; the hover names the race, the year and where the time came from.</div>`;
  root.querySelectorAll('[data-lbg]').forEach(b=>b.addEventListener('click',()=>{lbState.group=b.getAttribute('data-lbg');lbState.page=0;renderBoards();}));
  root.querySelectorAll('[data-lbp]').forEach(b=>b.addEventListener('click',()=>{lbState.page+=+b.getAttribute('data-lbp');renderBoards();}));
  root.querySelectorAll('.mr-lbr').forEach(b=>b.addEventListener('click',()=>{const id=+b.getAttribute('data-id');document.querySelector('[data-gx-tab="hall"]')?.click();state.open=id;renderHall();}));}

/* ─ sources ─ */
function renderSources(){const root=document.getElementById('mr-sources');if(!root)return;const B=D.built_from||{};const m=D.measures||{};
  root.innerHTML=`<div class="mr-src">
   <section class="mr-pane"><h3>What this page is built from</h3><ul>
    <li>The Hall of Fame's site, mainerunninghof.wordpress.com, read through the WordPress.com REST API on ${esc(B.site_fetched||'')}: ${m.pages||'not measured'} pages, ${m.inductee_pages||'not measured'} inductee pages, ${m.photos||0} photos.</li>
    <li>The Hall's archive on Digital Maine: the Results Project volumes ${(B.volumes||[]).length? (B.volumes[0]+' to '+B.volumes[B.volumes.length-1]) : ''}, ${(m.volume_pages||0).toLocaleString()} pages read into ${(m.races||0).toLocaleString()} races and ${(m.finishers||0).toLocaleString()} finisher rows, every row keeping its printed line; the Biographies through 2006 PDF (${m.bios_pdf||0} inductees).</li>
    <li>Bio facts read two ways: a rules reader on the PC and a Claude reading pass with a skeptic (${m.claude_inductees||0} inductees), both kept; the card shows the reviewed set.</li>
    <li>The Maine relief plate from the property survey project (USGS 3DEP and NOAA ETOPO elevation), the towns from the Census TIGER 2024 county subdivisions.</li></ul></section>
   <section class="mr-pane"><h3>How to read the colours</h3><ul>
    <li>A time wears the result heat against its field: the median and spread of every finish at that distance in that year of the volumes, or across 1999 to 2015 when the year is outside them; green is faster than the field, red slower, stepped at z 0.25, 0.75, 1.25 and 2. The hover names the field and its n.</li>
    <li>A badge or an archetype is a positive label with a written rule; a label whose rule does not hold on the stored facts is not shown.</li>
    <li>"Not in the bio" and "not measured" mean exactly that.</li></ul></section>
   <section class="mr-pane"><h3>Version</h3><p>${esc(D.version_label||'')}</p><p>Repository PlotBot2023/maine-running-hof, issue 1. Database running, schema mrhof.</p></section></div>`;}

renderHall();renderEras();renderMap();renderBoards();renderSources();
window.addEventListener('resize',()=>{if(!state.open)renderHall();renderBoards();});
})();
"""


def build(variant: str) -> Path:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))
    bios = json.loads((DATA / "bios_2006.json").read_text(encoding="utf-8")) if (DATA / "bios_2006.json").exists() else {"sections": []}
    taglines = {str(s["inductee_id"]): s["tagline"] for s in bios["sections"] if s.get("tagline")}
    base = json.loads((DATA / "maps" / "maine_basemap.json").read_text(encoding="utf-8"))
    summary = json.loads((DATA / "results_summary.json").read_text(encoding="utf-8")) if (DATA / "results_summary.json").exists() else {}
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "assets").mkdir(exist_ok=True)
    shutil.copy(DATA / "maps" / "maine_relief_dark.webp", BUILD / "assets" / "maine_relief_dark.webp")
    if (DATA / "media").exists():
        shutil.copytree(DATA / "media", BUILD / "assets" / "media", dirs_exist_ok=True)
    try:
        from shared.brand import render, tokens  # type: ignore
        heat = {"HEAT_POS": tokens.HEAT_POS, "HEAT_NEG": tokens.HEAT_NEG, "HEAT_EVEN": tokens.HEAT_EVEN, "Z_CUTS": list(tokens.Z_CUTS)}
        kit = True
    except Exception:  # noqa: BLE001
        render = None
        heat = {"HEAT_POS": ["#D1F2D3", "#90E199", "#6DC97A", "#389E4C"], "HEAT_NEG": ["#F7EC94", "#E9CD6B", "#F39B44", "#E8574F"],
                "HEAT_EVEN": "#FFFFFF", "Z_CUTS": [0.25, 0.75, 1.25, 2.0]}
        kit = False
    try:
        import subprocess
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        commit = ""
    measures = {
        "pages": 160, "inductee_pages": len(ind["people"]), "photos": sum(len(p["photos"]) for p in ind["people"]),
        "volume_pages": sum(v["pages"] for v in summary.values()), "races": sum(v["races"] for v in summary.values()),
        "finishers": sum(v["rows"] for v in summary.values()), "bios_pdf": len({s["inductee_id"] for s in bios["sections"]}),
        "claude_inductees": sum(1 for c in cards["cards"] if c["readers"]["claude"]),
    }
    data = {**cards, "taglines": taglines, "basemap": {**base, "src": "assets/maine_relief_dark.webp"}, "tokens": heat, "measures": measures,
            "version_label": f"Nov 29, 2026, variant {variant} ({VARIANTS[variant]}), code {commit}"}
    kpis = [("Inductees", len([c for c in cards["cards"] if c["kind"] != "race"])), ("Classes", len({c["class_year"] for c in cards["cards"]})),
            ("Races honoured", len([c for c in cards["cards"] if c["kind"] == "race"])), ("Finishes on record", f"{measures['finishers']:,}"),
            ("Years", f"{min(cards['series'].get('year') or [1989])} to 2026")]
    kpi_html = "".join(f'<div class="mr-kpi"><i>{k}</i><b>{v}</b></div>' for k, v in kpis)
    body = (f'<div class="mr-kpis" style="display:none">{kpi_html}</div>'
            '<section class="gx-panel" id="panel-hall" data-tab="hall"><div id="mr-hall" class="mr-body" style="flex-direction:column"></div></section>'
            '<section class="gx-panel" id="panel-eras" data-tab="eras" hidden><div id="mr-eras" class="mr-body" style="flex-direction:column"></div></section>'
            '<section class="gx-panel" id="panel-map" data-tab="map" hidden><div id="mr-map" class="mr-body" style="flex-direction:column"></div></section>'
            '<section class="gx-panel" id="panel-sources" data-tab="sources" hidden><div id="mr-sources" class="mr-body" style="flex-direction:column"></div></section>')
    js = f"window.MRHOF = {json.dumps(data, ensure_ascii=False)};\n" + fmt_js()
    tabs = [("hall", "The Hall", len([c for c in cards["cards"] if c["kind"] != "race"])), ("boards", "Leaderboards", len(data.get("leaderboards", {}))),
            ("eras", "Eras"), ("map", "Races and the map", len(data["pins"])), ("sources", "Sources")]
    if kit and render is not None:
        from shared.brand import components as gx  # type: ignore
        panels = "".join(gx.tab_panel(t[0], {"hall": f'<div id="mr-hall" class="mr-body" style="flex-direction:column"></div>',
                                              "boards": '<div id="mr-boards" class="mr-body" style="flex-direction:column"></div>',
                                              "eras": '<div id="mr-eras" class="mr-body" style="flex-direction:column"></div>',
                                              "map": '<div id="mr-map" class="mr-body" style="flex-direction:column"></div>',
                                              "sources": '<div id="mr-sources" class="mr-body" style="flex-direction:column"></div>'}[t[0]])
                         for t in tabs) if hasattr(gx, "tab_panel") else body
        html = render.page("Maine Running Hall of Fame", panels, sport="", tabs=tabs, subtitle=f"Every inductee, 1989 to 2026, {VARIANTS[variant]}",
                           extra_css=CSS + HALL_CSS, extra_js=js, commit=commit, skin="studies", veil=False, description="Every inductee of the Maine Running Hall of Fame")
        html = html.replace("<body", f'<body data-variant="{variant}"', 1)
    else:
        html = ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Maine Running Hall of Fame</title>"
                f"<style>{CSS}</style></head><body class=\"gx skin-studies\" data-variant=\"{variant}\"><div class=\"gx-wrap\">{body}</div>"
                f"<script>{js}</script></body></html>")
    out = BUILD / f"hall_{variant}.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB), kit {'yes' if kit else 'no'}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--variant", default="A", choices=list(VARIANTS))
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    for v in (VARIANTS if a.all else [a.variant]):
        build(v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
