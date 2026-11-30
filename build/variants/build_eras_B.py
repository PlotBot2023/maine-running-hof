"""Eras view, direction B, "River of runners": a filled river of finishes by year and distance group over the
years the Results Project volumes cover, the two change-point eras as labelled track lanes, a lane of the Hall's
classes as finisher medals sized by the number inducted (their faces on hover or click), and a right rail of two
race bibs with three big numbers per era.

    python -X utf8 build/variants/build_eras_B.py

Reads data/cards.json, data/eras.json, data/results/races_<year>.json and data/results_summary.json; writes
build/variants/eras_B.html (self-contained apart from inductee photos, which load from the Hall's own site with
?w=400, or from build/variants/assets/ for a local file).
"""

from __future__ import annotations

import html
import json
import math
import random
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone_css import with_phone  # noqa: E402
from face_frame import FRAME_JS, faces_attr  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = Path(__file__).resolve().parent
ASSETS = OUT / "assets"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def group_of(km):
    if km is None:
        return "other"
    if abs(km - 5) < 0.3:
        return "k5"
    if abs(km - 10) < 0.4:
        return "k10"
    if km > 10.4:
        return "long"
    return "other"


def river_rows():
    summary = load(DATA / "results_summary.json")
    rows = []
    for f in sorted((DATA / "results").glob("races_*.json")):
        races = load(f)
        year = races[0]["volume_year"]
        g = defaultdict(int)
        for r in races:
            g[group_of(r.get("distance_km"))] += int(r.get("n_rows") or 0)
        first = min((r["date"] for r in races if r.get("date") and r["date"][:4] == str(year)), default=None)
        last = max((r["date"] for r in races if r.get("date") and r["date"][:4] == str(year)), default=None)
        rows.append({
            "year": year, "k5": g["k5"], "k10": g["k10"], "long": g["long"], "other": g["other"],
            "all": sum(g.values()), "races": summary[str(year)]["races"], "first": first, "last": last,
        })
    return rows


def fmt_clock(s: float) -> str:
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def contour_svg(w=1600, h=1000, seed=7) -> str:
    """Topographic contour lines: noisy closed rings around a few summits, drawn faint."""
    rnd = random.Random(seed)
    paths = []
    for cx, cy, rings in ((260, 220, 11), (1250, 330, 13), (760, 860, 12), (1500, 960, 7)):
        ph = [rnd.uniform(0, 6.28) for _ in range(4)]
        for k in range(1, rings + 1):
            r0 = 34 * k
            pts = []
            for i in range(73):
                t = i / 72 * 2 * math.pi
                r = r0 * (1 + 0.16 * math.sin(3 * t + ph[0]) + 0.09 * math.sin(5 * t + ph[1] + k * 0.15)
                          + 0.05 * math.sin(9 * t + ph[2]))
                pts.append(f"{cx + r * math.cos(t):.0f},{cy + r * 0.72 * math.sin(t):.0f}")
            op = 0.07 if k % 5 else 0.12
            paths.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="#C9B08A" stroke-opacity="{op}" stroke-width="1.4"/>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(paths)}</svg>'
    return "data:image/svg+xml," + quote(svg)


GRAIN = ("data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220"><filter id="n"><feTurbulence type="fractalNoise" '
    'baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 .8  0 0 0 0 .78  0 0 0 0 .72  0 0 0 .09 0"/>'
    '</filter><rect width="220" height="220" filter="url(#n)"/></svg>'))


def five_word(r: float) -> str:
    words = {2: "Twice", 3: "Three times", 4: "Four times", 5: "Five times", 6: "Six times"}
    return words.get(int(r), f"{r:.0f} times")


def initials(name: str) -> str:
    words = [w for w in name.replace('"', " ").replace("(", " ").replace(")", " ").split() if w[:1].isalpha()]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[-1][0]).upper()


def photo_src(card) -> str | None:
    ph = card.get("photos") or []
    if not ph:
        return None
    url = ph[0].get("url") or ""
    if url.startswith("http"):
        return url.split("?")[0] + "?w=1200"
    src = DATA / url
    if src.exists():
        ASSETS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, ASSETS / src.name)
        return "assets/" + src.name
    return None


KIND_WORD = {"race": "A Hall race", "team": "A Hall team", "pair": "A Hall pair"}


def classes(cards):
    by = defaultdict(list)
    for c in cards:
        if c.get("class_year"):
            by[c["class_year"]].append(c)
    out = []
    for y in sorted(by):
        people = []
        for c in sorted(by[y], key=lambda c: (not c.get("photos"), c["name"])):
            town = (c.get("hometown") or {}).get("town") or ""
            town = town.replace("unnamed town in ", "")
            if "Company" in town or "Club" in town:
                town = ""
            badge = (c.get("badges") or [{}])[0].get("name")
            mark = KIND_WORD.get(c["kind"]) or badge or (town and f"From {town}") or "Inducted"
            nm = c["name"].replace(" & ", " and ").replace("&", " and ")
            people.append({"name": nm, "init": initials(nm), "photo": photo_src(c), "faces": faces_attr(c["photos"][0]["url"]) if c.get("photos") else "", "mark": mark})
        out.append({"year": y, "n": len(people), "photos": sum(1 for p in people if p["photo"]), "people": people})
    return out


def main() -> int:
    cards = load(DATA / "cards.json")["cards"]
    eras = load(DATA / "eras.json")["eras"]
    river = river_rows()
    cls = classes(cards)
    pelt = [e for e in eras if e["method"] == "pelt"]
    rail = []
    for i, e in enumerate(pelt):
        yrs = [r for r in river if e["year_from"] <= r["year"] <= e["year_to"]]
        big = max(yrs, key=lambda r: r["all"])
        rail.append({
            "n": i + 1, "label": e["label"], "from": e["year_from"], "to": e["year_to"],
            "finishes": sum(r["all"] for r in yrs), "races": sum(r["races"] for r in yrs),
            "typical5k": fmt_clock(e["mean"]), "biggest": big["year"], "biggest_n": big["all"],
            "first_n": yrs[0]["all"],
        })
    data = {"river": river, "classes": cls, "eras": rail}
    first, peak = river[0], max(river, key=lambda r: r["all"])
    n_ind = sum(c["n"] for c in cls)
    page = (TEMPLATE
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False))
            .replace("@@CONTOUR@@", contour_svg())
            .replace("@@GRAIN@@", GRAIN)
            .replace("@@READ@@", html.escape(
                f"{five_word(peak['all'] / first['all'])} the finishes by {peak['year']}"))
            .replace("@@CLASSREAD@@", html.escape(f"{len(cls)} classes, {n_ind} inducted"))
            .replace("@@Y0@@", str(cls[0]["year"])).replace("@@Y1@@", str(cls[-1]["year"]))
            .replace("@@R0@@", str(river[0]["year"])).replace("@@R1@@", str(river[-1]["year"])))
    (OUT / "eras_B.html").write_text(with_phone(page, "eras_B").replace("</body>", "<script>" + FRAME_JS + "</script></body>"), encoding="utf-8")
    print("wrote", OUT / "eras_B.html", len(page), "bytes;", len(river), "river years,", len(cls), "classes")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Eras of Maine running</title>
<style>
:root{
  --pine:#1F3D2E; --pine2:#2F5A43; --pine3:#3E8E6E; --sea:#2C4A5E; --sea2:#4A7891; --link:#2384BD;
  --g1:#3A3F44; --g2:#5B636B; --g3:#8B949C; --wood:#C9B08A; --sand:#DDC4A5; --drift:#E9DDC8; --ink:#F5F1EA; --ink2:#E9DDC8;
  --dark:#0A1222; --ground1:#121A17; --ground2:#1A2329;
  --disp:Georgia,"Times New Roman",serif; --num:"Bahnschrift","DIN Alternate",system-ui,sans-serif;
  --gap:clamp(14px,1.9vh,22px); --pad:clamp(14px,1.8vh,22px);
  --edge:rgba(35,132,189,.55);
  --lift:inset 0 1px 0 rgba(255,255,255,.13), inset 0 0 40px rgba(74,120,145,.06), 0 18px 34px -16px rgba(0,0,0,.85);
  --sink:inset 0 2px 12px rgba(0,0,0,.6), inset 0 0 0 1px rgba(0,0,0,.35);
  --gloss:linear-gradient(180deg,rgba(255,255,255,.28),rgba(255,255,255,0) 48%,rgba(0,0,0,.08));
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden}
body{color:var(--ink);font:600 24px/1.25 var(--disp);
  background-color:var(--ground1);
  background-image:url("@@GRAIN@@"),url("@@CONTOUR@@"),
    radial-gradient(60% 50% at 0% 0%,rgba(62,142,110,.20),transparent 70%),
    radial-gradient(55% 55% at 100% 20%,rgba(35,132,189,.16),transparent 70%),
    radial-gradient(70% 45% at 50% 100%,rgba(201,176,138,.10),transparent 70%),
    linear-gradient(160deg,var(--ground1),var(--ground2));
  background-size:220px 220px,cover,auto,auto,auto,auto;}
.app{height:100vh;display:grid;grid-template-rows:auto 1fr;gap:var(--gap);padding:clamp(10px,1.6vh,20px) var(--pad)}
.num{font-family:var(--num);font-weight:700;font-variant-numeric:tabular-nums;font-stretch:condensed}

/* header: a finish banner with the finish tape under the title */
header{position:relative;display:flex;align-items:center;justify-content:space-between;gap:24px;padding:0 6px 16px}
header::after{content:"";position:absolute;left:0;right:0;bottom:0;height:10px;border-radius:3px;
  background:repeating-linear-gradient(90deg,var(--ink) 0 10px,var(--dark) 10px 20px) 0 0/20px 5px,
             repeating-linear-gradient(90deg,var(--dark) 0 10px,var(--ink) 10px 20px) 0 5px/20px 5px;
  background-repeat:repeat-x;opacity:.75;box-shadow:0 2px 10px rgba(0,0,0,.6)}
h1{margin:0;font:700 clamp(40px,5.2vh,62px)/1.02 var(--disp);letter-spacing:-.01em;
  background:linear-gradient(180deg,var(--ink) 0 52%,var(--sand) 52% 100%);-webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:none;filter:drop-shadow(0 3px 10px rgba(0,0,0,.6))}
.sub{margin:6px 0 0;font:600 24px/1.2 var(--disp);color:var(--ink2)}
.hdr-right{display:flex;align-items:center;gap:14px}
.stop{display:flex;align-items:center;gap:12px;padding:6px 18px 6px 8px;min-height:60px;border-radius:999px;
  background:linear-gradient(180deg,#24332F,#18221F);border:1.5px solid var(--edge);box-shadow:var(--lift)}
.stop svg{width:46px;height:46px}
.stop b{font:700 24px/1.1 var(--disp);color:var(--ink)}

main{display:grid;grid-template-columns:1fr clamp(380px,24vw,470px);gap:var(--gap);min-height:0}
.left{display:grid;grid-template-rows:1fr auto;gap:var(--gap);min-height:0;position:relative}

/* level 2: glass panels with a top light, one thin edge and corner brackets (blue at the top, sand at the foot) */
.panel{position:relative;border-radius:18px;background:linear-gradient(180deg,rgba(40,56,54,.92),rgba(22,31,30,.94));
  border:1px solid var(--edge);box-shadow:var(--lift);padding:clamp(12px,1.6vh,20px) clamp(16px,1.4vw,24px);min-height:0}
.panel::before{content:"";position:absolute;inset:8px;pointer-events:none;z-index:3;opacity:.85;background:
  linear-gradient(var(--link),var(--link)) 0 0/26px 3px no-repeat,linear-gradient(var(--link),var(--link)) 0 0/3px 26px no-repeat,
  linear-gradient(var(--link),var(--link)) 100% 0/26px 3px no-repeat,linear-gradient(var(--link),var(--link)) 100% 0/3px 26px no-repeat,
  linear-gradient(var(--wood),var(--wood)) 0 100%/26px 3px no-repeat,linear-gradient(var(--wood),var(--wood)) 0 100%/3px 26px no-repeat,
  linear-gradient(var(--wood),var(--wood)) 100% 100%/26px 3px no-repeat,linear-gradient(var(--wood),var(--wood)) 100% 100%/3px 26px no-repeat}
.panel-hd{display:flex;align-items:center;justify-content:space-between;gap:18px}
.panel-hd h2{margin:0;font:700 clamp(30px,3.4vh,40px)/1.05 var(--disp);color:var(--ink)}
.panel-hd .read{margin:4px 0 0;font:600 24px/1.2 var(--disp);color:var(--ink2)}
.hd-tools{display:flex;align-items:center;gap:14px;flex:none}

/* level 3: raised capsules; the table twin button */
.btn{min-height:56px;padding:0 24px;border-radius:999px;cursor:pointer;font:700 24px/1 var(--disp);color:var(--ink);
  background:var(--gloss),linear-gradient(180deg,#355B73,#24404F);border:2px solid var(--link);
  box-shadow:0 0 0 2px var(--dark),inset 0 1px 0 rgba(255,255,255,.4),inset 0 -2px 0 rgba(0,0,0,.3),0 6px 14px -6px rgba(0,0,0,.8),0 0 16px -6px var(--link)}
.btn:hover,.btn:focus-visible{outline:none;border-color:var(--sand);box-shadow:0 0 0 2px var(--dark),0 0 0 5px rgba(221,196,165,.5),inset 0 1px 0 rgba(255,255,255,.4)}
.btn[disabled]{opacity:.45;cursor:default}

/* legend: mini race bibs on a recessed tray */
.tray{display:flex;gap:10px;padding:6px 10px;border-radius:999px;background:#0E1513;box-shadow:var(--sink)}
.bibchip{position:relative;display:flex;align-items:center;gap:9px;padding:5px 14px 5px 10px;white-space:nowrap;border-radius:9px;
  background:var(--gloss),linear-gradient(180deg,#26332F,#1B2522);font:700 24px/1.1 var(--num);font-stretch:condensed;color:var(--ink);
  box-shadow:0 0 0 2px var(--dark),inset 0 1px 0 rgba(255,255,255,.22),0 4px 8px -2px rgba(0,0,0,.7)}
.rv-title{margin:0;font:700 clamp(30px,3.6vh,42px)/1.05 var(--disp);color:var(--ink)}
.keyrow{display:flex;align-items:center;gap:18px}.keynote{font:600 24px/1.2 var(--disp);color:var(--ink2)}
.hatchchip i{background:repeating-linear-gradient(45deg,rgba(233,221,200,.55) 0 4px,#26332F 4px 9px) !important}
.bibchip i{width:22px;height:22px;border-radius:5px;background:var(--c);box-shadow:inset 0 1px 0 rgba(255,255,255,.45),0 0 0 1.5px var(--dark)}

/* the river: a recessed well inside the panel */
.river{display:flex;flex-direction:column;gap:clamp(6px,1vh,12px)}
.well{position:relative;flex:1;min-height:0;border-radius:14px;background:linear-gradient(180deg,#0D1513,#111C1B);box-shadow:var(--sink);overflow:hidden}
.well svg{position:absolute;inset:0;width:100%;height:100%;display:block}
.draw{clip-path:inset(0 100% 0 0);animation:drawin 1.1s cubic-bezier(.3,.7,.3,1) .1s forwards}
@keyframes drawin{to{clip-path:inset(0 0 0 0)}}
.tip{position:absolute;pointer-events:none;z-index:8;min-width:300px;padding:14px 18px;border-radius:14px;display:none;
  background:linear-gradient(180deg,#2A3A37,#1A2422);border:1.5px solid var(--sand);box-shadow:0 18px 30px -10px rgba(0,0,0,.9),inset 0 1px 0 rgba(255,255,255,.15)}
.tip h3{margin:0 0 6px;font:700 32px/1.1 var(--num);font-stretch:condensed;color:var(--ink)}
.tip .row{display:flex;align-items:center;gap:10px;font:600 24px/1.35 var(--disp)}
.tip .row i{width:18px;height:18px;border-radius:4px;background:var(--c);flex:none}
.tip .row b{margin-left:auto;font:700 24px/1 var(--num);font-stretch:condensed;padding-left:18px}
.tip .note{margin-top:6px;font:600 22px/1.25 var(--disp);color:var(--sand)}

/* the classes: two lanes of a blue all-weather track, medals sized by the number inducted */
.classes{display:flex;flex-direction:column;gap:clamp(6px,1vh,12px)}
.lanes{display:grid;grid-template-rows:auto auto;border-radius:12px;overflow:hidden;box-shadow:var(--sink);background:#0E1513}
.lane{position:relative;display:flex;align-items:center;min-height:calc(var(--md) + 42px);
  background:linear-gradient(180deg,rgba(255,255,255,.05),rgba(0,0,0,.12)),linear-gradient(90deg,#2C4A5E,#2B4658 60%,#2A4555);
  border-top:3px solid rgba(245,241,234,.85)}
.lane:last-child{border-bottom:3px solid rgba(245,241,234,.85)}
.lane-no{flex:none;align-self:stretch;width:clamp(64px,4.6vw,86px);display:grid;place-items:center;border-right:3px solid rgba(245,241,234,.85);
  background:linear-gradient(180deg,#24404F,#1E3644)}
.lane-no b{font:700 clamp(40px,5vh,56px)/1 var(--num);color:var(--ink);text-shadow:0 2px 0 rgba(0,0,0,.5)}
.lane-no span{display:block;font:600 22px/1 var(--disp);color:var(--ink2);text-align:center}
.medals{flex:1;display:flex;justify-content:space-around;align-items:flex-end;padding:4px 8px 6px}
.medal{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:2px;min-width:56px;min-height:56px;
  padding:0 2px;background:none;border:0;cursor:pointer;color:var(--ink);border-radius:12px}
.medal:focus-visible,.medal.on{outline:3px solid var(--sand);outline-offset:2px}
.medal .rib{width:calc(var(--d) * .62);height:calc(var(--md) * .26);margin-bottom:-4px;
  background:linear-gradient(90deg,#3E8E6E 0 50%,#2384BD 50% 100%);clip-path:polygon(0 0,38% 0,50% 70%,62% 0,100% 0,62% 100%,38% 100%)}
.medal .disc{width:var(--d);height:var(--d);border-radius:50%;display:grid;place-items:center;
  background:radial-gradient(circle at 35% 28%,#FBF3E3,#E2CBA4 45%,#B8986A 80%,#8E7350);
  box-shadow:0 0 0 2px var(--dark),inset 0 0 0 3px rgba(255,255,255,.35),inset 0 -4px 6px rgba(0,0,0,.25),0 6px 10px -3px rgba(0,0,0,.8)}
.medal .disc b{font:700 clamp(24px,calc(var(--d) * .5),40px)/1 var(--num);font-stretch:condensed;color:var(--dark)}
.medal .yr{font:700 24px/1.05 var(--num);font-stretch:condensed;color:var(--ink);text-shadow:0 2px 3px rgba(0,0,0,.6)}
.medals.draw{animation-delay:.5s}

/* the class drawer over the river */
.drawer{position:absolute;inset:0;z-index:9;display:none;flex-direction:column;gap:var(--gap);border-radius:18px;
  background:linear-gradient(180deg,#26363A,#151D1C);border:1.5px solid var(--sand);box-shadow:var(--lift);padding:inherit}
.drawer.open{display:flex}
.faces{flex:1;min-height:0;display:grid;gap:clamp(14px,1.4vw,22px)}
.face{position:relative;display:grid;grid-template-rows:minmax(60%,1fr) auto;border-radius:16px;overflow:hidden;min-height:0;
  background:linear-gradient(180deg,#2A3936,#1B2523);border:1px solid var(--edge);box-shadow:var(--lift)}
.face .pic{position:relative;min-height:0;overflow:hidden;background:#0E1513}
.face .pic img{width:100%;height:100%;object-fit:cover;object-position:50% 22%;display:block;filter:saturate(.92)}
.face .band{padding:8px 14px 10px;display:flex;align-items:center;min-height:calc(2.16em + 18px);font-size:32px;
  border-top:3px solid var(--wood)}
.face .nm{font:700 32px/1.06 var(--disp);letter-spacing:-.01em;color:var(--ink)}
.face .mk{position:absolute;left:10px;bottom:10px;z-index:2;max-width:calc(100% - 20px);padding:4px 14px;border-radius:999px;font:600 22px/1.2 var(--disp);color:var(--ink);
  background:var(--gloss),linear-gradient(180deg,#355B73,#28495C);box-shadow:0 0 0 2px var(--dark),inset 0 1px 0 rgba(255,255,255,.3)}
/* no photo: the same tile with a race bib holding the initials */
.bib{position:absolute;inset:7% 10% 24% 10%;border-radius:12px;display:flex;flex-direction:column;align-items:center;justify-content:center;
  background:linear-gradient(180deg,#F3EADA,#E2CDAE);color:var(--dark);box-shadow:inset 0 -4px 0 rgba(0,0,0,.12),0 10px 18px -8px rgba(0,0,0,.9)}
.bib::before{content:"";position:absolute;inset:0;border-radius:12px;pointer-events:none;background:
  radial-gradient(circle,#1B2523 5px,rgba(0,0,0,.35) 6px,transparent 7.5px) 10px 10px/calc(100% - 20px) calc(100% - 20px) no-repeat,
  radial-gradient(circle,#1B2523 5px,rgba(0,0,0,.35) 6px,transparent 7.5px) calc(100% - 10px) 10px/16px 16px no-repeat}
.bib .pins{position:absolute;inset:8px;pointer-events:none}
.bib .pins i{position:absolute;width:13px;height:13px;border-radius:50%;background:#1B2523;box-shadow:inset 0 1px 2px rgba(0,0,0,.8),0 1px 0 rgba(255,255,255,.6)}
.bib .top{position:absolute;top:0;left:0;right:0;height:22%;border-radius:12px 12px 0 0;background:var(--pine2)}
.bib .ini{position:relative;font:700 clamp(48px,7vh,96px)/1 var(--disp);letter-spacing:.02em;margin-top:14%}
.bib .cy{position:relative;font:700 24px/1 var(--num);font-stretch:condensed}

/* the right rail: two race bibs, one per era */
.rail{display:grid;grid-template-rows:1fr 1fr;gap:var(--gap);min-height:0}
.era{position:relative;display:flex;flex-direction:column;border-radius:20px;overflow:hidden;min-height:0;color:var(--dark);
  background:url("@@GRAIN@@"),linear-gradient(180deg,#F4ECDD,#E4D1B3);
  box-shadow:0 0 0 1px rgba(0,0,0,.5),inset 0 -6px 0 rgba(0,0,0,.08),0 22px 34px -16px rgba(0,0,0,.9)}
.era .pin{position:absolute;width:16px;height:16px;border-radius:50%;background:#18201E;z-index:2;
  box-shadow:inset 0 2px 3px rgba(0,0,0,.9),0 1px 0 rgba(255,255,255,.8),0 0 0 3px rgba(0,0,0,.08)}
.era .bandtop{display:flex;align-items:center;gap:14px;padding:clamp(10px,1.4vh,16px) 40px clamp(10px,1.4vh,16px) 40px;color:var(--ink);background:var(--eh)}
.era .laneno{flex:none;width:clamp(48px,5.4vh,60px);height:clamp(48px,5.4vh,60px);border-radius:10px;display:grid;place-items:center;
  font:700 clamp(34px,4vh,44px)/1 var(--num);color:var(--dark);background:var(--gloss),var(--drift);box-shadow:0 0 0 2px var(--dark),inset 0 1px 0 #fff}
.era .bandtop h3{margin:0;font:700 clamp(30px,3.4vh,40px)/1.02 var(--disp)}
.era .bandtop p{margin:2px 0 0;font:600 24px/1.1 var(--disp);color:var(--ink2)}
.era .body{flex:1;min-height:0;display:grid;grid-template-rows:1fr auto;gap:clamp(4px,1vh,12px);padding:clamp(6px,1.2vh,16px) 24px clamp(22px,2.4vh,28px) 30px}
.era .hero{display:flex;flex-direction:column;justify-content:center}
.era .lab{font:700 24px/1.1 var(--disp);color:#24302C}
.era .hero .v{font:700 clamp(72px,10vh,108px)/.95 var(--num);font-stretch:condensed;font-variant-numeric:tabular-nums;letter-spacing:-.01em;color:var(--dark)}
.era .pair{display:grid;grid-template-columns:1fr 1.15fr;gap:14px;align-items:end}
.era .pair .v{font:700 clamp(48px,6.2vh,66px)/1 var(--num);font-stretch:condensed;font-variant-numeric:tabular-nums;color:var(--dark)}
/* the race clock: a recessed seven-segment panel with its unlit 8s behind the time */
.clock{position:relative;border-radius:10px;padding:6px 14px 4px;background:linear-gradient(180deg,#0C1110,#18201E);
  box-shadow:inset 0 3px 8px rgba(0,0,0,.9),0 0 0 2px #3A3F44,0 1px 0 rgba(255,255,255,.7)}
.clock .v{position:relative;color:#F7EFD9 !important;text-shadow:0 0 10px rgba(247,239,217,.45);font-style:italic}
.clock .ghost{position:absolute;left:14px;bottom:4px;font:700 clamp(48px,6.2vh,66px)/1 var(--num);font-stretch:condensed;font-style:italic;
  color:rgba(247,239,217,.08);font-variant-numeric:tabular-nums}
.clock .lab2{display:block;font:600 22px/1.1 var(--disp);color:#E9DDC8}
.era .foot{font:600 24px/1.2 var(--disp);color:#24302C}

/* table twin */
.twin{position:absolute;inset:0;z-index:12;display:none;flex-direction:column;gap:clamp(8px,1.2vh,14px);background:linear-gradient(180deg,#26363A,#151D1C)}
.twin.open{display:flex}
.twin table{width:100%;border-collapse:separate;border-spacing:0 6px;font:600 24px/1 var(--disp)}
.twin th{text-align:right;font:700 24px/1.1 var(--disp);color:var(--sand);padding:6px 16px}
.twin th:first-child,.twin td:first-child{text-align:left}
.twin td{text-align:right;padding:0 16px;height:var(--rh);background:#0F1715;font:700 26px/1 var(--num);font-stretch:condensed;font-variant-numeric:tabular-nums}
.twin th.rh{text-align:left;background:#0F1715;border-radius:10px 0 0 10px;font:700 26px/1 var(--num);font-stretch:condensed;color:var(--ink);height:var(--rh)}
.twin td:first-child{border-radius:10px 0 0 10px}.twin td:last-child{border-radius:0 10px 10px 0}
.twin .tbl{flex:1;min-height:0;overflow:hidden}
.pager{display:flex;align-items:center;gap:14px}
.pager .pg{font:700 24px/1 var(--disp);color:var(--ink2);min-width:150px;text-align:center}

@media (max-width:1500px){.keynote,.hint{display:none}}
@media (max-height:900px){.era .bandtop p{display:none}.lane{min-height:calc(var(--md) + 26px)}.medal .rib{height:calc(var(--md) * .2)}}
@media (prefers-reduced-motion:reduce){*{animation:none !important;transition:none !important}.draw{clip-path:none}}
</style>
</head>
<body>
<div class="app">
  <header>
    <h1>Eras of Maine running</h1>
    <div class="hdr-right">
      <div class="stop" aria-hidden="true">
        <svg viewBox="0 0 48 48"><circle cx="24" cy="27" r="17" fill="#E9DDC8" stroke="#0A1222" stroke-width="3"/><rect x="19" y="3" width="10" height="6" rx="2" fill="#C9B08A" stroke="#0A1222" stroke-width="2"/><rect x="36" y="9" width="6" height="5" rx="1.5" transform="rotate(40 39 11)" fill="#C9B08A" stroke="#0A1222" stroke-width="2"/><path d="M24 27 L24 15" stroke="#1F3D2E" stroke-width="3.5" stroke-linecap="round"/><path d="M24 27 L32 31" stroke="#2384BD" stroke-width="3.5" stroke-linecap="round"/><circle cx="24" cy="27" r="2.6" fill="#0A1222"/></svg>
        <b>Race results @@R0@@ to @@R1@@, the Hall's classes @@Y0@@ to @@Y1@@</b>
      </div>
    </div>
  </header>
  <main>
    <div class="left">
      <section class="panel river" aria-labelledby="rv-h">
        <h2 id="rv-h" class="rv-title">@@READ@@</h2>
        <div class="keyrow">
          <div class="tray" aria-label="Key">
            <span class="bibchip" style="--c:#5DB08C"><i></i>5K</span>
            <span class="bibchip" style="--c:#6E9DB5"><i></i>10K</span>
            <span class="bibchip" style="--c:#E3CDA8"><i></i>Longer</span>
            <span class="bibchip" style="--c:#8B949C" title="Other distances, and races whose distance the volume does not print"><i></i>Other</span>
            <span class="bibchip hatchchip"><i></i>Part year</span>
          </div>
          <span class="keynote">Point at a year for its numbers</span>
          <button class="btn" id="tw-river" type="button" style="margin-left:auto">Show the table</button>
        </div>
        <div class="well" id="well"><svg id="rv" role="img" aria-label="Stacked river of finishes each year from @@R0@@ to @@R1@@, by distance group, with the two eras as bands"></svg><div class="tip" id="tip"></div></div>
        <div class="drawer" id="drawer" role="dialog" aria-modal="false" aria-labelledby="dr-h">
          <div class="panel-hd">
            <div><h2 id="dr-h">Class</h2><p class="read" id="dr-read"></p></div>
            <div class="hd-tools pager">
              <button class="btn" id="dr-prev" type="button">Earlier</button>
              <button class="btn" id="dr-next" type="button">Next</button>
              <button class="btn" id="dr-close" type="button">Back to the river</button>
            </div>
          </div>
          <div class="faces" id="faces"></div>
        </div>
      </section>
      <section class="panel classes" aria-labelledby="cl-h">
        <div class="panel-hd">
          <div><h2 id="cl-h">The Hall's classes</h2></div>
          <div class="hd-tools"><p class="read" style="margin:0;text-align:right">@@CLASSREAD@@<span class="hint"><br>Point at a medal to meet the class</span></p>
            <button class="btn" id="tw-class" type="button">Show the table</button></div>
        </div>
        <div class="lanes" id="lanes"></div>
      </section>
      <section class="panel twin" id="twin" role="dialog" aria-labelledby="tw-h">
        <div class="panel-hd">
          <h2 id="tw-h">Table</h2>
          <button class="btn" id="tw-close" type="button">Back to the picture</button>
        </div>
        <div class="tbl" id="tbl"></div>
        <div class="panel-hd">
          <p class="read" id="tw-read" style="margin:0"></p>
          <div class="hd-tools pager">
            <button class="btn" id="tw-prev" type="button">Earlier</button>
            <span class="pg" id="tw-pg"></span>
            <button class="btn" id="tw-next" type="button">Next</button>
          </div>
        </div>
      </section>
    </div>
    <aside class="rail" id="rail" aria-label="The two eras in three numbers each"></aside>
  </main>
</div>
<script>
const D = @@DATA@@;
const GROUPS = [
  {k:"k5", name:"5K", c:"#3E8E6E", c2:"#5DB08C"},
  {k:"k10", name:"10K", c:"#4A7891", c2:"#6E9DB5"},
  {k:"long", name:"Longer than 10K", c:"#C9B08A", c2:"#E3CDA8"},
  {k:"other", name:"Other distances", c:"#6B747C", c2:"#8B949C", note:"includes races whose distance the volume does not print"}
];
const ERA_HUE = ["#2F5A43", "#2C4A5E"];
const fmt = n => n.toLocaleString("en-US");
const NS = "http://www.w3.org/2000/svg";
const el = (t, a = {}, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
const NOTE = {2015:"The 2015 volume covers January to April only", 2011:"The 2011 volume prints " + 0 + " races"};
D.river.forEach(r => { if (r.year === 2011) NOTE[2011] = "The 2011 volume prints " + r.races + " races"; });

/* monotone cubic path through points (Fritsch and Carlson) */
function mono(pts) {
  const n = pts.length; if (n < 2) return "";
  const dx = [], dy = [], m = [], t = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i+1][0] - pts[i][0]; dy[i] = pts[i+1][1] - pts[i][1]; m[i] = dy[i] / dx[i]; }
  t[0] = m[0]; t[n-1] = m[n-2];
  for (let i = 1; i < n - 1; i++) t[i] = (m[i-1] * m[i] <= 0) ? 0 : (m[i-1] + m[i]) / 2;
  for (let i = 0; i < n - 1; i++) { if (m[i] === 0) { t[i] = t[i+1] = 0; continue; }
    const a = t[i] / m[i], b = t[i+1] / m[i], s = a*a + b*b; if (s > 9) { const q = 3 / Math.sqrt(s); t[i] = q*a*m[i]; t[i+1] = q*b*m[i]; } }
  let d = "";
  for (let i = 0; i < n - 1; i++) { const h = dx[i] / 3;
    d += ` C${pts[i][0]+h},${pts[i][1]+h*t[i]} ${pts[i+1][0]-h},${pts[i+1][1]-h*t[i+1]} ${pts[i+1][0]},${pts[i+1][1]}`; }
  return d;
}

function drawRiver() {
  const well = document.getElementById("well"), svg = document.getElementById("rv");
  const W = well.clientWidth, H = well.clientHeight; svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = "";
  const R = D.river, n = R.length;
  const sg = H < 300 ? 40 : 50, L = 116, Rm = 18, T = 10, B = sg + 18, pw = W - L - Rm, ph = H - T - B;
  const step = pw / n, X = i => L + (i + .5) * step;
  const max = Math.max(...R.map(r => r.all)) * 1.2;
  const Y = v => T + ph - v / max * ph;
  const defs = el("defs", {}, svg);
  GROUPS.forEach((g, i) => { const lg = el("linearGradient", {id:"g"+i, x1:0, y1:0, x2:0, y2:1}, defs);
    el("stop", {offset:"0", "stop-color":g.c2}, lg); el("stop", {offset:"1", "stop-color":g.c}, lg); });
  const pat = el("pattern", {id:"hatch", width:14, height:14, patternUnits:"userSpaceOnUse", patternTransform:"rotate(45)"}, defs);
  el("rect", {width:14, height:14, fill:"rgba(10,18,34,.35)"}, pat); el("line", {x1:0, y1:0, x2:0, y2:14, stroke:"rgba(233,221,200,.35)", "stroke-width":5}, pat);

  /* the eras as track lanes behind the river */
  D.eras.forEach((e, k) => {
    const i0 = R.findIndex(r => r.year === e.from), i1 = R.findIndex(r => r.year === e.to);
    const x0 = k === 0 ? L : L + i0 * step, x1 = k === D.eras.length - 1 ? L + pw : L + (i1 + 1) * step;
    el("rect", {x:x0, y:T, width:x1 - x0, height:ph, fill:ERA_HUE[k], "fill-opacity":.32}, svg);
    el("line", {x1:x0, y1:T, x2:x0, y2:T + ph, stroke:"rgba(245,241,234,.8)", "stroke-width":3}, svg);
    const tag = el("g", {transform:`translate(${x0 + 12},${T + 8})`}, svg);
    el("title", {}, tag).textContent = "The eras split where the yearly numbers changed course, found by a change-point test";
    el("rect", {width:40, height:40, rx:8, fill:"#E9DDC8", stroke:"#0A1222", "stroke-width":2}, tag);
    const tn = el("text", {x:20, y:30, "text-anchor":"middle", "font-family":"Bahnschrift,system-ui", "font-weight":700, "font-size":30, fill:"#0A1222"}, tag); tn.textContent = e.n;
    const tl = el("text", {x:52, y:30, "font-family":"Georgia,serif", "font-weight":700, "font-size":26, fill:"#F5F1EA"}, tag);
    tl.textContent = (k === 0 ? "Era one" : "Era two") + ((x1 - x0 > 470 && ph > 220) ? ", " + e.label : "");
  });

  /* gridlines and the y axis in plain words */
  for (let v = 0; v <= max; v += 20000) { if (Y(v) < T + 46) break;
    el("line", {x1:L, x2:L + pw, y1:Y(v), y2:Y(v), stroke:"rgba(233,221,200,.16)", "stroke-width":1.5, "stroke-dasharray": v ? "6 8" : ""}, svg);
    const t = el("text", {x:L - 14, y:Y(v) + 9, "text-anchor":"end", "font-family":"Bahnschrift,system-ui", "font-weight":700, "font-size":24, fill:"#E9DDC8"}, svg); t.textContent = fmt(v);
  }
  const ya = el("text", {x:4, y:T + 26, "text-anchor":"start", "font-family":"Georgia,serif", "font-weight":700, "font-size":24, fill:"#F5F1EA"}, svg);
  ya.textContent = "Finishes";

  /* the river, stacked from 5K at the bottom */
  const g = el("g", {class:"draw"}, svg);
  const base = R.map(() => 0);
  const tops = [];
  GROUPS.forEach((gr, gi) => {
    const lo = base.slice(), hi = R.map((r, i) => base[i] + r[gr.k]);
    const up = hi.map((v, i) => [X(i), Y(v)]), dn = lo.map((v, i) => [X(i), Y(v)]).reverse();
    const upE = [[L, up[0][1]], ...up, [L + pw, up[n-1][1]]], dnE = [[L + pw, dn[0][1]], ...dn, [L, dn[n-1][1]]];
    const d = `M${upE[0][0]},${upE[0][1]}` + mono(upE) + ` L${dnE[0][0]},${dnE[0][1]}` + mono(dnE) + " Z";
    el("path", {d, fill:`url(#g${gi})`, stroke:"rgba(10,18,34,.55)", "stroke-width":1.5}, g);
    el("path", {d:`M${upE[0][0]},${upE[0][1]}` + mono(upE), fill:"none", stroke:gr.c2, "stroke-width":2.5, "stroke-opacity":.9}, g);
    tops.push({lo, hi}); hi.forEach((v, i) => base[i] = v);
  });
  /* the partial 2015 volume, hatched */
  const last = n - 1;
  el("rect", {x:L + last * step, y:T, width:step, height:ph, fill:"url(#hatch)"}, g);

  /* direct labels: a dark capsule at each band's widest year */
  GROUPS.forEach((gr, gi) => {
    let bi = 0, bw = -1;
    for (let i = 1; i < n - 1; i++) { const w = Y(tops[gi].lo[i]) - Y(tops[gi].hi[i]); if (w > bw) { bw = w; bi = i; } }
    if (bw < 34) return;
    const cx = X(bi), cy = (Y(tops[gi].lo[bi]) + Y(tops[gi].hi[bi])) / 2;
    const txt = gr.name;
    const wpx = txt.length * 13 + 30;
    const lab = el("g", {transform:`translate(${Math.min(Math.max(cx - wpx / 2, L + 6), L + pw - wpx - 6)},${cy - 18})`}, g);
    el("rect", {width:wpx, height:36, rx:18, fill:"rgba(14,21,19,.88)", stroke:gr.c2, "stroke-width":2}, lab);
    const t = el("text", {x:wpx / 2, y:26, "text-anchor":"middle", "font-family":"Bahnschrift,system-ui", "font-weight":700, "font-size":24, fill:"#F5F1EA"}, lab); t.textContent = txt;
  });

  /* the road: asphalt with a dashed centre line and green mile-marker signs for the years */
  const ry = T + ph + 6;
  el("rect", {x:L, y:ry, width:pw, height:sg + 8, rx:8, fill:"#22282C"}, svg);
  el("line", {x1:L + 6, x2:L + pw - 6, y1:ry + (sg + 8) / 2, y2:ry + (sg + 8) / 2, stroke:"#DDC4A5", "stroke-width":4, "stroke-dasharray":"22 16", "stroke-opacity":.75}, svg);
  const every = step >= 66 ? 1 : 2;
  R.forEach((r, i) => {
    if (i % every && i !== n - 1) return;
    const sgH = sg - 2; const sgn = el("g", {transform:`translate(${X(i)},${ry + 5})`}, svg);
    el("rect", {x:-29, y:-1, width:58, height:sgH, rx:7, fill:"#1F3D2E", stroke:"#F5F1EA", "stroke-width":2.5}, sgn);
    const t = el("text", {x:0, y:sgH / 2 + 8, "text-anchor":"middle", "font-family":"Bahnschrift,system-ui", "font-weight":700, "font-size":24, fill:"#F5F1EA", "font-stretch":"condensed"}, sgn);
    t.textContent = r.year;
  });

  /* hover columns */
  const guide = el("line", {x1:0, x2:0, y1:T, y2:T + ph, stroke:"#F5F1EA", "stroke-width":2.5, "stroke-dasharray":"4 6", opacity:0}, svg);
  const tip = document.getElementById("tip");
  R.forEach((r, i) => {
    const hit = el("rect", {x:L + i * step, y:T, width:step, height:ph + B, fill:"transparent"}, svg);
    hit.addEventListener("mouseenter", () => {
      guide.setAttribute("x1", X(i)); guide.setAttribute("x2", X(i)); guide.setAttribute("opacity", .9);
      tip.innerHTML = `<h3>${r.year}: ${fmt(r.all)} finishes</h3>` + GROUPS.slice().reverse().map(gr =>
        `<div class="row"><i style="--c:${gr.c2}"></i>${gr.name}<b>${fmt(r[gr.k])}</b></div>`).join("") +
        `<div class="row">Races in the volume<b>${fmt(r.races)}</b></div>` + (NOTE[r.year] ? `<div class="note">${NOTE[r.year]}</div>` : "");
      tip.style.display = "block";
      const tw = tip.offsetWidth; let x = X(i) + 24; if (x + tw > W - 10) x = X(i) - tw - 24;
      tip.style.left = x + "px"; tip.style.top = Math.max(T, 20) + "px";
    });
    hit.addEventListener("mouseleave", () => { tip.style.display = "none"; guide.setAttribute("opacity", 0); });
  });
}

/* the classes: two lanes, medals sized by the square root of the class size */
function drawLanes() {
  const lanes = document.getElementById("lanes"); lanes.innerHTML = "";
  const C = D.classes, half = Math.ceil(C.length / 2), maxN = Math.max(...C.map(c => c.n));
  [[C.slice(0, half), 1], [C.slice(half), 2]].forEach(([set, no]) => {
    const lane = document.createElement("div"); lane.className = "lane";
    lane.innerHTML = `<div class="lane-no" title="Lane ${no}: ${set[0].year} to ${set[set.length-1].year}"><b>${no}</b></div>`;
    const m = document.createElement("div"); m.className = "medals draw";
    set.forEach(c => {
      const b = document.createElement("button"); b.type = "button"; b.className = "medal";
      b.style.setProperty("--d", `calc(var(--md) * ${(0.55 + 0.45 * Math.sqrt(c.n / maxN)).toFixed(3)})`);
      b.setAttribute("aria-label", `Class of ${c.year}, ${c.n} inducted`);
      b.innerHTML = `<span class="rib"></span><span class="disc"><b>${c.n}</b></span><span class="yr">${c.year}</span>`;
      b.addEventListener("mouseenter", () => { if (!pinned) openClass(c, false); });
      b.addEventListener("focus", () => { if (!pinned) openClass(c, false); });
      b.addEventListener("mouseleave", () => { if (!pinned) closeClass(); });
      b.addEventListener("click", () => { openClass(c, true); });
      b.dataset.year = c.year; m.appendChild(b);
    });
    lane.appendChild(m); lanes.appendChild(lane);
  });
}

let pinned = false, cur = null, page = 0;
function perPage() { const w = document.getElementById("drawer").clientWidth - 40; return Math.max(2, Math.min(6, Math.floor((w + 20) / 300))); }
function openClass(c, pin) {
  if (cur !== c) page = 0; cur = c; pinned = pin;
  document.querySelectorAll(".medal").forEach(m => m.classList.toggle("on", +m.dataset.year === c.year && pin));
  const dr = document.getElementById("drawer"); dr.classList.add("open");
  renderClass();
}
function renderClass() {
  const c = cur, pp = perPage(), pages = Math.ceil(c.people.length / pp);
  page = Math.min(page, pages - 1);
  document.getElementById("dr-h").textContent = `Class of ${c.year}`;
  document.getElementById("dr-read").textContent = `${c.n} inducted` + (pages > 1 ? `, page ${page + 1} of ${pages}` : "") + (pinned ? "" : ". Click the medal to keep this open");
  document.getElementById("dr-prev").disabled = page === 0; document.getElementById("dr-next").disabled = page >= pages - 1;
  const f = document.getElementById("faces"), set = c.people.slice(page * pp, page * pp + pp);
  f.style.gridTemplateColumns = `repeat(${pp}, 1fr)`;
  f.innerHTML = set.map(p => `<article class="face"><div class="pic">` + (p.photo ? `<img src="${p.photo}" data-faces="${p.faces || ""}" alt="${p.name.replace(/"/g, "")}">` :
    `<div class="bib"><span class="top"></span><span class="pins"><i style="left:8px;top:8px"></i><i style="right:8px;top:8px"></i><i style="left:8px;bottom:8px"></i><i style="right:8px;bottom:8px"></i></span><span class="ini">${p.init}</span><span class="cy">Class of ${c.year}</span></div>`) +
    `<span class="mk">${p.mark}</span></div><div class="band"><div class="nm">${p.name}</div></div></article>`).join("");
}
function closeClass() { pinned = false; cur = null; document.getElementById("drawer").classList.remove("open"); document.querySelectorAll(".medal").forEach(m => m.classList.remove("on")); }
document.getElementById("dr-prev").onclick = () => { page--; renderClass(); };
document.getElementById("dr-next").onclick = () => { page++; renderClass(); };
document.getElementById("dr-close").onclick = closeClass;

/* the rail: one race bib per era */
function drawRail() {
  document.getElementById("rail").innerHTML = D.eras.map((e, k) => `
  <article class="era" style="--eh:linear-gradient(180deg,${ERA_HUE[k]},${k ? "#223B4B" : "#1F3D2E"})">
    <i class="pin" style="left:12px;top:12px"></i><i class="pin" style="right:12px;top:12px"></i><i class="pin" style="left:12px;bottom:12px"></i><i class="pin" style="right:12px;bottom:12px"></i>
    <div class="bandtop"><span class="laneno">${e.n}</span><div><h3>${e.label}</h3><p>${k ? "The big-field years" : "The rising years"}</p></div></div>
    <div class="body">
      <div class="hero"><span class="lab">Finishes</span><span class="v">${fmt(e.finishes)}</span><span class="foot">Biggest year ${e.biggest}: ${fmt(e.biggest_n)}</span></div>
      <div class="pair">
        <div><span class="lab">Races</span><div class="v">${fmt(e.races)}</div></div>
        <div class="clock" title="The average of each year's middle 5K time"><span class="lab2">Typical 5K</span><span class="ghost">88:88</span><span class="v num">${e.typical5k}</span></div>
      </div>
    </div>
  </article>`).join("");
}

/* table twins, paged to the space */
let tw = null, twPage = 0;
const TW = {
  river: {title:"Finishes each year, by distance", read:"Rows printed in the Results Project volumes",
    head:["Year", "5K", "10K", "Longer", "Other", "All", "Races"],
    rows:() => D.river.map(r => [r.year, fmt(r.k5), fmt(r.k10), fmt(r.long), fmt(r.other), fmt(r.all), fmt(r.races)])},
  classes: {title:"The Hall's classes", read:"Each class and how many were inducted",
    head:["Class", "Inducted", "With a photo"],
    rows:() => D.classes.map(c => [c.year, c.n, c.photos])}
};
function openTwin(k) { tw = k; twPage = 0; document.getElementById("twin").classList.add("open"); renderTwin(); document.getElementById("tw-close").focus(); }
function renderTwin() {
  const t = TW[tw], box = document.getElementById("tbl"), rows = t.rows();
  const rh = Math.max(46, Math.min(58, window.innerHeight / 19));
  box.style.setProperty("--rh", rh + "px");
  let per = rows.length;
  const html = n => `<table><thead><tr>${t.head.map(h => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>` +
    rows.slice(twPage * n, twPage * n + n).map(r => `<tr>${r.map((v, i) => i ? `<td>${v}</td>` : `<th scope="row" class="rh">${v}</th>`).join("")}</tr>`).join("") + "</tbody></table>";
  twPage = 0 + twPage;
  box.innerHTML = html(per);
  while (per > 2 && box.firstChild.offsetHeight > box.clientHeight) { per--; box.innerHTML = html(per); }
  const pages = Math.ceil(rows.length / per);
  if (twPage > pages - 1) { twPage = pages - 1; box.innerHTML = html(per); }
  document.getElementById("tw-h").textContent = t.title; document.getElementById("tw-read").textContent = t.read;
  document.getElementById("tw-pg").textContent = `Page ${twPage + 1} of ${pages}`;
  document.getElementById("tw-prev").disabled = twPage === 0; document.getElementById("tw-next").disabled = twPage >= pages - 1;
}
document.getElementById("tw-river").onclick = () => openTwin("river");
document.getElementById("tw-class").onclick = () => openTwin("classes");
document.getElementById("tw-prev").onclick = () => { twPage--; renderTwin(); };
document.getElementById("tw-next").onclick = () => { twPage++; renderTwin(); };
document.getElementById("tw-close").onclick = () => document.getElementById("twin").classList.remove("open");
document.addEventListener("keydown", e => { if (e.key === "Escape") { closeClass(); document.getElementById("twin").classList.remove("open"); } });

function sizeMedals() { const h = window.innerHeight; document.documentElement.style.setProperty("--md", Math.round(Math.max(42, Math.min(72, h * 0.062))) + "px"); }
D.classes.forEach(c => c.people.forEach(p => { if (p.photo) { const i = new Image(); i.src = p.photo; } }));
sizeMedals(); drawRail(); drawLanes(); drawRiver();
let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { sizeMedals(); drawRiver(); if (cur) renderClass(); if (tw) renderTwin(); }, 120); });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    raise SystemExit(main())
