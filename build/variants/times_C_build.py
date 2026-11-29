"""Bob Payne's card, direction C: the age-group trophy room.

Reads data/variants/bob_times.json (and nothing invented), writes build/variants/times_C.html.
Run: python -X utf8 build/variants/times_C_build.py
"""
from __future__ import annotations

import html
import json
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "times_C.html"
DATA = json.loads((ROOT / "data" / "variants" / "bob_times.json").read_text(encoding="utf-8"))

# ---------- result heat (z of the time against the field; faster than the field is positive and green) ----------
HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
CUTS = [-2.0, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.0]


def heat(z: float | None) -> str | None:
    if z is None:
        return None
    i = 0
    for c in CUTS:
        if z >= c:
            i += 1
    return HEAT[i]


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def fmt_time(s: int | float | None) -> str:
    if s is None:
        return ""
    s = int(round(s))
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def n(x: int) -> str:
    return f"{x:,}"


SMALL = {"to", "on", "the", "of", "for", "and", "a", "at", "in", "by"}


def clean_race(name: str, town: str | None) -> str:
    s = name.strip()
    m = re.match(r"^([A-Za-z ]+), ME, ([A-Za-z]+) \d+, (\d{4})", s)
    if m:
        return f"{m.group(1)} race, {m.group(2)}"
    if s.lower().startswith("timed by pine tree"):
        return "A Pine Tree Race Services race"
    s = s.replace("&", "and").replace("L/A", "Lewiston Auburn").replace("L-A", "Lewiston Auburn")
    s = s.replace("”", "").replace("“", "").replace('"', "")
    s = re.sub(r"\bRun/Walk\b", "Run and Walk", s, flags=re.I)
    s = re.sub(r"^\d+(st|nd|rd|th)\s+", "", s, flags=re.I)
    s = re.sub(r"^annual\s+", "", s, flags=re.I)
    s = re.sub(r"\s+road race(\s+r.*)?$", "", s, flags=re.I)
    s = re.sub(r"\s+R$", "", s)
    s = re.sub(r"\s+\d+(st|nd|rd|th) edition", "", s, flags=re.I)
    s = re.sub(r"\s+running$", " Run", s, flags=re.I)
    letters = [c for c in s if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
        words = []
        for i, w in enumerate(s.lower().split()):
            if i and w in SMALL:
                words.append(w)
            else:
                words.append(w[:1].upper() + w[1:])
            if w.startswith("l.l.bean"):
                words[-1] = "L.L.Bean"
        s = " ".join(words)
    s = s.replace("Td ", "TD ").replace(" Td", " TD")
    s = re.sub(r"\b(\d+)k\b", r"\1K", s)
    return s.strip(" ,")


# ---------- the finishes: dedupe, the reader's flag, then a plain consistency check ----------
rows_all = DATA["volume_finishes"]
seen, rows, dupes = set(), [], 0
for r in rows_all:
    key = (r["race"], r["year"], r["time_s"])
    if key in seen:
        dupes += 1
        continue
    seen.add(key)
    rows.append(r)
flagged = [r for r in rows if not r["plausible"]]
ok = [r for r in rows if r["plausible"]]
# a time far quicker (more than a quarter) than his own middle time at that distance in that decade of life is a
# misread line (a 5K time filed under 10K, or someone else's row); it is kept out of every best and every medal
groups = defaultdict(list)
for r in ok:
    if r["distance"] and r["age_group"]:
        groups[(r["age_group"], r["distance"])].append(r["time_s"])
med = {k: statistics.median(v) for k, v in groups.items()}
suspect = [r for r in ok if r["distance"] and r["age_group"]
           and r["time_s"] < 0.75 * med[(r["age_group"], r["distance"])]]
good = [r for r in ok if r not in suspect]
set_aside = len(flagged) + len(suspect)

DEC = {"60 to 69": "60s", "70 to 79": "70s"}
decade_rows = {d: [r for r in good if r["age_group"] == g] for g, d in DEC.items()}

# ---------- the medals ----------
medals = [r for r in good if r["age_group"] and r["age_group_place"] and r["age_group_place"] <= 3]
medals.sort(key=lambda r: (r["age_group_place"], -(r["age_group_field"] or 0), r["year"] or 9999))
wins = sum(1 for r in medals if r["age_group_place"] == 1)
ORD = {1: "1st", 2: "2nd", 3: "3rd"}
MET = {1: "gold", 2: "silver", 3: "bronze"}


def medal_json(r) -> dict:
    z = r["z_vs_field"]
    return {
        "place": r["age_group_place"], "ord": ORD[r["age_group_place"]], "metal": MET[r["age_group_place"]],
        "of": r["age_group_field"], "dec": DEC[r["age_group"]], "group": r["age_group"],
        "race": clean_race(r["race"], r["town"]), "raw": r["race"].replace("&", "and"),
        "year": r["year"], "date": r["date"], "town": r["town"] or "", "dist": r["distance"] or "",
        "time": fmt_time(r["time_s"]), "field": r["field"], "beat": r["beat"], "age": r["age"],
        "z": z, "heat": heat(z),
    }


MEDALS = [medal_json(r) for r in medals]

# ---------- the three lanes ----------
bio = [b for b in DATA["bio_times"] if b["plausible"]]
prs = [b for b in bio if b["pr"]]


def bio_best(dist: str):
    c = [b for b in prs if b["distance_text"] == dist]
    return min(c, key=lambda b: b["time_s"]) if c else None


fry_mile = next((b for b in bio if b["distance_text"] == "Mile" and "Fryeburg" in b["event"]), None)
mara = bio_best("Marathon")
SHOW = ["5K", "10K"]   # his two most-run distances in both decades of the results


def decade_best(rs, dist):
    c = [r for r in rs if r["distance"] == dist]
    return min(c, key=lambda r: r["time_s"]) if c else None


LANES = []
LANES.append({
    "no": 1, "title": "Early years", "sub": "From his Hall biography",
    "stats": [(fmt_time(mara["time_s"])[:-3] if mara else "", "marathon"),
              (fmt_time(fry_mile["time_s"]) if fry_mile else "", "mile")],
    "times": [(d, bio_best(d)["time_s"], None, "his record", "his personal record, from his Hall biography")
              for d in SHOW if bio_best(d)],
})
for g, d in DEC.items():
    rs = decade_rows[d]
    ages = sorted(r["age"] for r in rs if r["age"])
    times = []
    for dist in SHOW:
        b = decade_best(rs, dist)
        if b:
            pct = round(100 * b["beat"] / b["field"]) if b["field"] else None
            times.append((dist, b["time_s"], b["z_vs_field"], f"beat {pct}%",
                          f"{clean_race(b['race'], b['town'])}, {b['year']}: beat {n(b['beat'])} of {n(b['field'])}"))
    LANES.append({
        "no": len(LANES) + 1, "title": f"His {d}", "sub": f"Ages {ages[0]} to {ages[-1]} in the results",
        "stats": [(str(len(rs)), "races"),
                  (str(sum(1 for r in rs if r['age_group_place'] == 1)), "wins"),
                  (str(sum(1 for r in rs if r['age_group_place'] and r['age_group_place'] <= 3)), "medals")],
        "times": times,
    })

# ---------- seven-segment race clock ----------
SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
       "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def _segs(x: float) -> dict[str, str]:
    w, h, t = 56, 100, 11
    g = 2.5

    def hor(y):
        return (f"{x+g+t/2},{y} {x+g+t},{y-t/2} {x+w-g-t},{y-t/2} {x+w-g-t/2},{y} "
                f"{x+w-g-t},{y+t/2} {x+g+t},{y+t/2}")

    def ver(xx, y0, y1):
        return (f"{xx},{y0+g+t/2} {xx+t/2},{y0+g+t} {xx+t/2},{y1-g-t} {xx},{y1-g-t/2} "
                f"{xx-t/2},{y1-g-t} {xx-t/2},{y0+g+t}")

    return {"a": hor(t / 2), "g": hor(h / 2), "d": hor(h - t / 2),
            "f": ver(x + t / 2, t / 2, h / 2), "b": ver(x + w - t / 2, t / 2, h / 2),
            "e": ver(x + t / 2, h / 2, h - t / 2), "c": ver(x + w - t / 2, h / 2, h - t / 2)}


def clock_svg(text: str, label: str) -> str:
    x, parts = 4.0, []
    for ch in text:
        if ch == ":":
            parts.append(f'<rect class="on" x="{x+4}" y="27" width="10" height="10" rx="2"/>'
                         f'<rect class="on" x="{x+4}" y="63" width="10" height="10" rx="2"/>')
            x += 20
            continue
        segs = _segs(x)
        for k, pts in segs.items():
            parts.append(f'<polygon class="{"on" if k in SEG[ch] else "off"}" points="{pts}"/>')
        x += 66
    wbox = x + 2
    return (f'<svg class="clk" viewBox="0 0 {wbox:.0f} 100" style="aspect-ratio:{wbox:.0f}/100" role="img" '
            f'aria-label="{esc(label)}"><g transform="skewX(-6) translate(6 0)">{"".join(parts)}</g></svg>')


# ---------- crests (the NFL kit's faceted crest, drawn again here: gem, shield, hexagon) ----------
SHAPES = {
    "shield": ([[8, 8], [50, 1], [92, 8], [92, 54], [80, 82], [50, 108], [20, 82], [8, 54]], [50, 50]),
    "hex": ([[50, 1], [96, 28], [96, 82], [50, 109], [4, 82], [4, 28]], [50, 55]),
    "gem": ([[30, 2], [70, 2], [97, 28], [97, 72], [70, 108], [30, 108], [3, 72], [3, 28]], [50, 55]),
}
LIGHT = (-0.55, -0.83)
GLYPH = {
    # founder: a cornerstone keystone with a star
    "founder": '<path d="M30 74 L36 40 H64 L70 74 Z" fill="#F5F1EA"/><path d="M50 18 l4.4 9 9.9 1.4-7.2 7 1.7 9.8'
               '-8.8-4.6-8.8 4.6 1.7-9.8-7.2-7 9.9-1.4z" fill="var(--h)"/><path d="M42 50h16M40 62h20" '
               'stroke="#1F3D2E" stroke-width="4" stroke-linecap="round"/>',
    # torch: a flame over a handle
    "torch": '<path d="M50 12 C62 26 66 34 60 44 C58 36 54 34 52 30 C52 40 44 42 42 50 C36 40 40 26 50 12 Z" '
             'fill="var(--h)"/><path d="M36 50 H64 L58 60 H42 Z" fill="#F5F1EA"/><path d="M44 60 H56 L53 92 H47 Z" '
             'fill="#F5F1EA"/>',
    # chair: a gavel
    "chair": '<g transform="rotate(-35 50 50)"><rect x="30" y="26" width="40" height="18" rx="4" fill="#F5F1EA"/>'
             '<rect x="46" y="44" width="8" height="42" rx="3" fill="var(--h)"/></g><rect x="26" y="82" width="48" '
             'height="8" rx="3" fill="#F5F1EA"/>',
}


def _inner(poly, c, k):
    return [[c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k] for p in poly]


def _pts(poly):
    return " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in poly)


def crest(shape: str, glyph: str, hue: str) -> str:
    poly, c = SHAPES[shape]
    inn = _inner(poly, c, 0.8)
    out = [f'<svg class="crest-svg" viewBox="-8 -8 116 126" aria-hidden="true" style="--h:{hue}">',
           f'<polygon points="{_pts(poly)}" fill="none" stroke="{hue}" stroke-width="7" opacity=".45" '
           'style="filter:blur(3px)"/>']
    nn = len(poly)
    for i in range(nn):
        p, q = poly[i], poly[(i + 1) % nn]
        mx, my = (p[0] + q[0]) / 2 - c[0], (p[1] + q[1]) / 2 - c[1]
        ln = math.hypot(mx, my) or 1
        t = ((mx / ln) * LIGHT[0] + (my / ln) * LIGHT[1] + 1) / 2
        quad = [p, q, inn[(i + 1) % nn], inn[i]]
        lit = round(30 * t ** 3)
        out.append(f'<polygon points="{_pts(quad)}" style="fill:color-mix(in srgb, color-mix(in srgb, {hue} '
                   f'{round(100 * (0.25 + 0.5 * t))}%, #0E1613) {100 - lit}%, #FFFFFF)"/>')
    out.append(f'<polygon points="{_pts(inn)}" fill="#13201B"/>'
               f'<polygon points="{_pts(_inner(inn, c, 0.6))}" style="fill:color-mix(in srgb,{hue} 40%,#13201B);'
               'filter:blur(6px)"/>'
               f'<polygon points="{_pts(inn)}" fill="none" stroke="{hue}" stroke-opacity=".8" stroke-width="1.4"/>'
               f'<polygon points="{_pts(poly)}" fill="none" stroke="color-mix(in srgb,{hue} 65%,#fff)" '
               'stroke-width="2.4" stroke-linejoin="round"/>'
               f'<polygon points="{_pts(poly)}" fill="none" stroke="{hue}" stroke-width="2" '
               'transform="translate(50 55) scale(1.07) translate(-50 -55)" opacity=".9"/>')
    out.append(f'<g transform="translate({c[0] - 50} {c[1] - 6 - 50}) translate(50 50) scale(.62) translate(-50 -50)">'
               f'{GLYPH[glyph]}</g></svg>')
    return "".join(out)


BADGE_LOOK = {"Founder": ("gem", "founder", "#E9C46A", True, "Founder"),
              "Olympic Torchbearer": ("shield", "torch", "#E9C46A", True, "Torchbearer"),
              "Chair": ("hex", "chair", "#DDA15E", False, "Chair")}

ind = DATA["inductee"]
crests_html = []
for b in ind["badges"]:
    shape, glyph, hue, holo, label = BADGE_LOOK.get(b["name"], ("hex", "chair", "#C9B08A", False, b["name"]))
    crests_html.append(
        f'<div class="crest{" holo" if holo else ""}" tabindex="0" aria-label="{esc(b["name"])}: {esc(b["why"])}">'
        f'<div class="crest-art">{crest(shape, glyph, hue)}</div>'
        f'<div class="ribbon">{esc(label)}</div><div class="tip" role="tooltip">{esc(b["why"].capitalize())}</div></div>')

story = next(s for s in ind["stories"] if s["kind"] == "olympic_torch")
hometown = ind["hometown"]["town"] + ", Maine"

lanes_html = []
for L in LANES:
    stats = "".join(f'<div class="cap"><b class="num">{esc(v)}</b><span>{esc(k)}</span></div>' for v, k in L["stats"])
    trows = []
    for dist, ts, z, chip, note in L["times"]:
        hc = heat(z)
        chip_html = (f'<span class="hchip" style="--hc:{hc}" title="{esc(note)}">{esc(chip)}</span>' if hc else
                     f'<span class="hchip neutral" title="{esc(note)}">{esc(chip)}</span>')
        trows.append(f'<div class="trow"><span class="dist">{esc(dist)}</span>'
                     f'<span class="housing">{clock_svg(fmt_time(ts), f"best {dist}, {fmt_time(ts)}")}</span>'
                     f'{chip_html}</div>')
    lanes_html.append(
        f'<section class="lane" aria-label="{esc(L["title"])}" title="{esc(L["sub"])}">'
        f'<div class="laneno" aria-hidden="true">{L["no"]}</div>'
        f'<h3>{esc(L["title"])}</h3><div class="caps">{stats}</div><div class="trows">{"".join(trows)}</div></section>')

aside_note = (f"Set aside: {len(flagged)} rows the reader marked as unreadable, and {len(suspect)} times far quicker "
              f"than his other races at that distance and age, likely a misread line. {dupes} repeated row counted once.")
n_dec = sum(len(v) for v in decade_rows.values())
ages_all = sorted(r["age"] for v in decade_rows.values() for r in v if r["age"])

PAGE = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bob Payne, age-group trophy room</title>
<style>
:root {{
  --ever:#1F3D2E; --ever2:#2F5A43; --ever3:#3E8E6E; --slate:#2C4A5E; --slate2:#4A7891; --link:#2384BD;
  --gr1:#3A3F44; --gr2:#5B636B; --gr3:#8B949C; --wood:#C9B08A; --sand:#DDC4A5; --drift:#E9DDC8; --ink:#F5F1EA;
  --fill-ink:#0A1222; --gold:#E9C46A; --pad:20px; --gap:18px; --medal:120px; --hdr:150px; --crest:96px; --lane:74px; --clk:34px; --torch:clamp(380px, 29vw, 570px);
  --disp:Georgia, "Times New Roman", serif; --num:Bahnschrift, "DIN Alternate", system-ui, sans-serif;
}}
@media (max-width:1600px), (max-height:900px) {{
  :root {{ --pad:12px; --gap:12px; --medal:84px; --hdr:100px; --crest:58px; --lane:58px; --clk:26px; }}
  .who h1 {{ font-size:50px !important; }}
  .bib .bib-no {{ font-size:32px !important; }}
  .lane {{ grid-template-columns:52px 170px minmax(0,1fr) auto !important; column-gap:14px !important; }}
  .lane h3 {{ font-size:28px !important; }}
  .caps {{ gap:8px !important; }} .cap {{ padding:0 12px !important; gap:6px !important; }}
  .trows {{ gap:14px !important; }} .trow .hchip {{ min-width:0 !important; }}
  .banner {{ padding:4px 12px 4px 30px !important; }}
  .banner::before {{ top:8px !important; bottom:8px !important; }}
  .tape {{ height:8px !important; background-size:8px 8px !important; }}
}}
* {{ box-sizing:border-box; }}
html, body {{ margin:0; height:100%; overflow:hidden; }}
body {{ color:var(--ink); font:600 24px/1.25 system-ui, "Segoe UI", sans-serif;
  background:
    radial-gradient(900px 600px at 12% 8%, rgba(62,142,110,.20), transparent 70%),
    radial-gradient(800px 700px at 92% 90%, rgba(74,120,145,.22), transparent 70%),
    radial-gradient(600px 400px at 70% 10%, rgba(201,176,138,.08), transparent 70%),
    linear-gradient(160deg, #121A17 0%, #16201C 45%, #1A2329 100%); }}
/* topographic contours and a granite grain: drawn once, behind everything */
.ground {{ position:fixed; inset:0; pointer-events:none; z-index:0; opacity:.55; }}
.grain {{ position:fixed; inset:0; pointer-events:none; z-index:0; opacity:.10; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .8 0 0 0 0 .8 0 0 0 0 .8 0 0 0 1.4 -.2'/></filter><rect width='240' height='240' filter='url(%23n)'/></svg>"); }}
.page {{ position:relative; z-index:1; height:100vh; padding:var(--pad); display:grid; gap:var(--gap);
  grid-template-rows:var(--hdr) minmax(0,1fr); }}

/* ---------- material ---------- */
.glass {{ position:relative; border-radius:16px;
  background:linear-gradient(180deg, rgba(47,90,67,.36), rgba(27,40,38,.82) 30%, rgba(22,32,33,.90));
  border:1px solid rgba(201,176,138,.30);
  box-shadow:0 18px 40px rgba(0,0,0,.50), 0 2px 0 rgba(0,0,0,.4), inset 0 1px 0 rgba(245,241,234,.18), inset 0 0 0 1px rgba(0,0,0,.25); }}
.glass::before {{ content:""; position:absolute; inset:0 0 auto 0; height:40%; border-radius:16px 16px 0 0; pointer-events:none;
  background:linear-gradient(180deg, rgba(245,241,234,.07), transparent); }}
.brk::after {{ content:""; position:absolute; inset:8px; pointer-events:none; border-radius:10px;
  background:
    linear-gradient(var(--sand),var(--sand)) left top/22px 3px no-repeat, linear-gradient(var(--sand),var(--sand)) left top/3px 22px no-repeat,
    linear-gradient(var(--sand),var(--sand)) right top/22px 3px no-repeat, linear-gradient(var(--sand),var(--sand)) right top/3px 22px no-repeat,
    linear-gradient(var(--slate2),var(--slate2)) left bottom/22px 3px no-repeat, linear-gradient(var(--slate2),var(--slate2)) left bottom/3px 22px no-repeat,
    linear-gradient(var(--slate2),var(--slate2)) right bottom/22px 3px no-repeat, linear-gradient(var(--slate2),var(--slate2)) right bottom/3px 22px no-repeat;
  opacity:.85; }}
.well {{ background:linear-gradient(180deg, rgba(8,12,11,.62), rgba(14,20,19,.55)); border-radius:12px;
  box-shadow:inset 0 3px 8px rgba(0,0,0,.65), inset 0 -1px 0 rgba(245,241,234,.08); }}
.num {{ font-family:var(--num); font-variant-numeric:tabular-nums; font-weight:700; font-stretch:condensed; }}
button {{ font:inherit; color:inherit; cursor:pointer; }}
:focus-visible {{ outline:4px solid var(--link); outline-offset:3px; }}

/* ---------- header: the race bib, the name, the crests, on a chip-timing mat ---------- */
.hdr {{ display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:28px; padding:0 28px 0 22px; overflow:visible; }}
.hdr .mat {{ position:absolute; left:18px; right:18px; bottom:-1px; height:9px; border-radius:0 0 8px 8px; pointer-events:none;
  background:repeating-linear-gradient(90deg, #0b0f0e 0 7px, #2b3133 7px 10px); box-shadow:inset 0 2px 3px rgba(0,0,0,.6); opacity:.9; }}
.bib {{ position:relative; height:calc(var(--hdr) - 26px); border-radius:10px; color:var(--fill-ink);
  background:linear-gradient(180deg, #F4ECDD, #E2D3BA); box-shadow:0 8px 18px rgba(0,0,0,.55), inset 0 -3px 0 rgba(0,0,0,.12), inset 0 1px 0 #fff;
  display:grid; grid-template-rows:auto 1fr; overflow:hidden; transform:rotate(-2deg); aspect-ratio:1.6; }}
.bib .bib-top {{ background:var(--ever); color:var(--ink); font:700 22px/1 var(--num); text-align:center; padding:5px 14px 4px; white-space:nowrap; }}
.bib .bib-no {{ display:grid; place-items:center; font:800 calc(var(--hdr) * .40)/1 var(--num); letter-spacing:.01em; }}
.bib i {{ position:absolute; width:11px; height:11px; border-radius:50%; background:#121A17; box-shadow:inset 0 2px 2px rgba(0,0,0,.8), 0 1px 0 rgba(255,255,255,.6); }}
.bib i:nth-of-type(1) {{ left:7px; top:7px; }} .bib i:nth-of-type(2) {{ right:7px; top:7px; }}
.bib i:nth-of-type(3) {{ left:7px; bottom:7px; }} .bib i:nth-of-type(4) {{ right:7px; bottom:7px; }}
.who h1 {{ margin:0; font:700 clamp(56px, 4.4vw, 84px)/1 var(--disp); letter-spacing:-.01em;
  background:linear-gradient(180deg, #FFFDF8 0 54%, var(--drift) 54% 100%); -webkit-background-clip:text; background-clip:text; color:transparent;
  filter:drop-shadow(0 3px 0 rgba(0,0,0,.45)); }}
.who {{ min-width:0; }}
.who .line {{ margin-top:6px; display:flex; gap:14px; flex-wrap:nowrap; white-space:nowrap; color:var(--drift); }}
.who .line span + span::before {{ content:""; display:inline-block; width:9px; height:9px; margin-right:14px; vertical-align:middle;
  transform:rotate(45deg); background:var(--wood); }}
.who .line .aside {{ text-decoration:underline dotted var(--sand) 2px; text-underline-offset:5px; cursor:help; }}
.who .line b {{ color:var(--ink); }}
.crests {{ display:flex; gap:22px; align-items:flex-start; }}
.crest {{ position:relative; display:grid; justify-items:center; outline-offset:6px; }}
.crest-art {{ position:relative; width:var(--crest); filter:drop-shadow(0 8px 10px rgba(0,0,0,.6)); }}
.crest-svg {{ display:block; width:100%; height:auto; overflow:visible; }}
.crest.holo .crest-art::after {{ content:""; position:absolute; inset:0; pointer-events:none; mix-blend-mode:screen; opacity:.55;
  clip-path:polygon(30% 4%, 70% 4%, 92% 26%, 92% 70%, 70% 92%, 30% 92%, 8% 70%, 8% 26%);
  background:linear-gradient(110deg, transparent 30%, rgba(103,232,249,.75) 42%, rgba(233,196,106,.85) 50%, rgba(144,225,153,.7) 58%, transparent 70%) 100% 0/300% 100% no-repeat;
  animation:sweep 8s ease-in-out infinite; }}
@keyframes sweep {{ 0% {{ background-position:100% 0; }} 42%, 100% {{ background-position:0% 0; }} }}
.ribbon {{ margin-top:-14px; position:relative; z-index:2; padding:5px 16px 6px; font:700 22px/1 var(--num); color:var(--fill-ink);
  background:linear-gradient(180deg, #F6E7BC, var(--gold) 55%, #C9A24A); white-space:nowrap;
  clip-path:polygon(0 0, 100% 0, calc(100% - 9px) 50%, 100% 100%, 0 100%, 9px 50%); }}
.crest .tip, .tile .tip {{ display:none; }}
.crest:hover .tip, .crest:focus .tip {{ display:block; position:absolute; top:100%; right:0; z-index:20; width:340px; margin-top:8px; padding:12px 16px;
  border-radius:12px; background:#0F1714; border:1px solid var(--wood); color:var(--ink); font-size:22px; box-shadow:0 12px 30px rgba(0,0,0,.6); }}

/* ---------- main grid ---------- */
.main {{ min-height:0; display:grid; gap:var(--gap); grid-template-columns:minmax(0,1fr) var(--torch);
  grid-template-rows:minmax(0,1fr) auto; }}

/* ---------- the trophy shelf ---------- */
.shelf {{ grid-column:1; grid-row:1; min-height:0; min-width:0; display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto auto minmax(0,1fr); }}
.banner {{ position:relative; display:flex; align-items:center; gap:14px; padding:12px 16px 10px 30px; border-radius:16px 16px 0 0;
  background:
    repeating-linear-gradient(135deg, rgba(245,241,234,.035) 0 6px, transparent 6px 14px),
    linear-gradient(90deg, rgba(233,196,106,.20), rgba(31,61,46,.0) 60%); }}
.banner::before {{ content:""; position:absolute; left:12px; top:14px; bottom:12px; width:7px; border-radius:4px;
  background:linear-gradient(180deg, #F6E7BC, var(--gold)); box-shadow:0 0 14px rgba(233,196,106,.6); }}
.banner h2 {{ margin:0; font:700 clamp(34px, 2.3vw, 44px)/1.05 var(--disp); white-space:nowrap; }}
.pill {{ min-height:56px; display:inline-flex; align-items:center; gap:10px; padding:0 18px; border-radius:999px; white-space:nowrap;
  background:linear-gradient(180deg, rgba(245,241,234,.16), rgba(245,241,234,.04) 50%, rgba(0,0,0,.12)), #22322D;
  border:1px solid rgba(233,196,106,.65); box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.25), 0 0 14px rgba(233,196,106,.18); }}
.pill .num {{ font-size:34px; color:#fff; }}
.pill.note {{ border-color:rgba(139,148,156,.8); box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.2); }}
.spacer {{ flex:1; }}
/* the mile-marker signs: the paging buttons */
.marker {{ min-height:56px; min-width:56px; padding:0 20px; border-radius:10px; border:0; color:#fff; font:700 24px/1 var(--num);
  background:linear-gradient(180deg, #3A7A5A, var(--ever2) 50%, #24493A);
  box-shadow:inset 0 0 0 3px var(--ever2), inset 0 0 0 5px #F5F1EA, 0 0 0 3px #0B110F, 0 6px 12px rgba(0,0,0,.6); }}
.marker:disabled {{ opacity:.45; cursor:default; }}
.marker:not(:disabled):hover {{ filter:brightness(1.12); }}
.pageno {{ font:700 24px/1 var(--num); color:var(--drift); min-width:118px; text-align:center; white-space:nowrap; }}
.tablebtn {{ min-height:56px; padding:0 20px; border-radius:999px; border:1px solid rgba(74,120,145,.9); font:700 24px/1 var(--num); color:var(--ink);
  background:linear-gradient(180deg, rgba(255,255,255,.14), rgba(255,255,255,.02) 50%), var(--slate);
  box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.25); }}
/* the finish-line tape */
.tape {{ height:12px; margin:0 14px; border-radius:3px;
  background:conic-gradient(#F5F1EA 25%, #1B2421 0 50%, #F5F1EA 0 75%, #1B2421 0) 0 0/12px 12px;
  box-shadow:0 2px 6px rgba(0,0,0,.6); opacity:.85; }}
.shelf-body {{ min-height:0; padding:14px 16px 16px; display:grid; gap:14px; }}
.srow {{ position:relative; min-height:0; display:grid; gap:16px; padding-bottom:14px; }}
.srow::after {{ content:""; position:absolute; left:-6px; right:-6px; bottom:0; height:14px; border-radius:4px;
  background:linear-gradient(180deg, #E3CBA4, var(--wood) 35%, #8F7550),
    repeating-linear-gradient(90deg, rgba(90,62,30,.0) 0 40px, rgba(90,62,30,.25) 40px 42px);
  box-shadow:0 6px 10px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.5); }}
.tile {{ position:relative; min-width:0; min-height:0; display:grid; grid-template-columns:var(--medal) minmax(0,1fr);
  grid-template-rows:minmax(0,1fr) auto; column-gap:14px; row-gap:8px; padding:12px 14px; align-items:center; }}
.tile.well {{ border-radius:12px 12px 4px 4px; }}
.medal {{ position:relative; width:var(--medal); align-self:center; }}
.medal .rib {{ position:absolute; left:50%; top:-10px; width:46%; height:40%; transform:translateX(-50%);
  background:linear-gradient(90deg, var(--rc) 0 33%, #F5F1EA 33% 40%, var(--rc) 40% 60%, #F5F1EA 60% 67%, var(--rc) 67%);
  clip-path:polygon(0 0, 100% 0, 78% 100%, 22% 100%); }}
.medal .disc {{ position:relative; margin-top:16%; width:100%; aspect-ratio:1; border-radius:50%; display:grid; place-items:center;
  color:var(--fill-ink); font:800 calc(var(--medal) * .40)/1 var(--num); font-variant-numeric:tabular-nums;
  background:radial-gradient(circle at 34% 28%, var(--m1), var(--m2) 46%, var(--m3) 100%);
  box-shadow:0 0 0 3px #0B110F, 0 0 0 6px var(--m3), 0 8px 14px rgba(0,0,0,.6), inset 0 -6px 10px rgba(0,0,0,.25), inset 0 4px 6px rgba(255,255,255,.55);
  clip-path:circle(75% at 50% 50%); }}
.medal .disc::after {{ content:""; position:absolute; inset:9%; border-radius:50%; border:2px dashed rgba(10,18,34,.35); }}
.gold {{ --m1:#FFF4C8; --m2:#E9C46A; --m3:#A97E22; --rc:var(--ever2); }}
.silver {{ --m1:#FFFFFF; --m2:#C9D1D8; --m3:#7E8A95; --rc:var(--slate2); }}
.bronze {{ --m1:#F6D2B0; --m2:#C98D5C; --m3:#7F5232; --rc:#7A5A3A; }}
.tinfo {{ min-width:0; display:grid; gap:4px; align-content:center; }}
.tinfo .of {{ font:700 30px/1.05 var(--num); color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.tinfo .of small {{ font-size:24px; color:var(--drift); font-weight:600; }}
.tinfo .race {{ font:700 24px/1.15 var(--disp); color:var(--drift); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.roomy .tinfo .race {{ white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; font-size:26px; }}
.roomy .tinfo .of {{ font-size:34px; }}
.roomy .tile {{ row-gap:12px; padding:16px 18px; }}
/* tall: one shelf row of taller niches (the shorter window) */
.tall .tile {{ grid-template-rows:auto auto auto minmax(0,1fr) auto; row-gap:10px; padding:14px 16px; align-items:start; }}
.tall .tinfo {{ display:contents; }}
.tall .medal {{ grid-row:1; grid-column:1; }}
.tall .of {{ grid-row:1; grid-column:2; align-self:center; font-size:42px; white-space:normal; }}
.tall .of small {{ display:block; margin-top:4px; }}
.tall .race {{ grid-row:2; grid-column:1 / -1; white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; font-size:26px; }}
.tall .when {{ grid-row:3; grid-column:1 / -1; }}
.tall .foot {{ grid-row:5; }}
.tinfo .when {{ display:flex; gap:12px; align-items:baseline; color:var(--sand); white-space:nowrap; }}
.tinfo .when .num {{ font-size:28px; color:var(--ink); }}
.tile .foot {{ grid-column:1 / -1; display:flex; justify-content:space-between; align-items:center; gap:10px; }}
.dec {{ font:700 22px/1 var(--num); padding:6px 11px; border-radius:999px; color:var(--ink);
  background:linear-gradient(180deg, rgba(255,255,255,.18), rgba(255,255,255,.02)), var(--dc); box-shadow:0 0 0 2px #0B110F, 0 3px 6px rgba(0,0,0,.5); }}
.dec.d60s {{ --dc:var(--ever2); }} .dec.d70s {{ --dc:var(--slate); }}
.hchip {{ display:inline-flex; align-items:center; min-height:36px; padding:3px 14px; border-radius:999px; white-space:nowrap;
  font:700 24px/1 var(--num); font-variant-numeric:tabular-nums; color:var(--fill-ink);
  background:linear-gradient(180deg, rgba(255,255,255,.45), rgba(255,255,255,0) 55%), var(--hc);
  box-shadow:0 0 0 2px #0B110F, 0 4px 8px rgba(0,0,0,.5); }}
.hchip.neutral {{ --hc:var(--sand); }}

/* ---------- the torch hero ---------- */
.torch {{ grid-column:2; grid-row:1; min-height:0; display:grid; grid-template-rows:minmax(0,1fr) auto; overflow:hidden; }}
.photo {{ position:relative; min-height:0; margin:12px 12px 0; border-radius:12px; overflow:hidden; background:#0b100e;
  box-shadow:inset 0 0 0 1px rgba(245,241,234,.2), 0 8px 18px rgba(0,0,0,.5); }}
.photo img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:50% 38%; transition:none; }}
.photo img.scan {{ object-fit:contain; background:#EDE6D6; }}
.photo .seg {{ position:absolute; left:14px; top:14px; display:flex; padding:5px; gap:5px; border-radius:999px;
  background:rgba(10,15,13,.78); box-shadow:0 0 0 1px rgba(245,241,234,.25), 0 6px 14px rgba(0,0,0,.6); backdrop-filter:blur(4px); }}
.seg button {{ min-height:56px; padding:0 20px; border-radius:999px; border:0; font:700 24px/1 var(--num); color:var(--drift); background:transparent; }}
.seg button[aria-pressed="true"] {{ color:var(--fill-ink); background:linear-gradient(180deg, #FFF6D8, var(--gold) 60%, #C9A24A);
  box-shadow:0 0 0 2px #0B110F, 0 3px 8px rgba(0,0,0,.5), 0 0 14px rgba(233,196,106,.45); }}
.tband {{ position:relative; padding:14px 20px 14px; display:grid; gap:4px; }}
.tband::before {{ content:""; position:absolute; left:20px; right:20px; top:6px; height:4px;
  background:repeating-linear-gradient(90deg, var(--gold) 0 26px, transparent 26px 44px); opacity:.85; border-radius:2px; }}
.tband .eyebrow {{ color:var(--gold); font:700 24px/1.1 var(--num); margin-top:6px; }}
.tband h2 {{ margin:0; font:700 clamp(34px, 2.2vw, 44px)/1.05 var(--disp); }}
.tband p {{ margin:0; color:var(--drift); }}
.tband .row {{ display:flex; gap:12px; align-items:center; flex-wrap:wrap; }}
.photo .words {{ position:absolute; right:14px; bottom:14px; background:rgba(10,15,13,.85); }}
.ghost {{ min-height:56px; padding:0 20px; border-radius:999px; font:700 24px/1 var(--num); color:var(--ink); background:rgba(245,241,234,.06);
  border:2px solid rgba(233,196,106,.75); box-shadow:0 0 0 3px #0B110F, 0 0 14px rgba(233,196,106,.2); }}

/* ---------- the three lanes: a recessed track across the page, lanes running left to right ---------- */
.strip {{ grid-column:1 / -1; grid-row:2; position:relative; padding:6px 10px; border-radius:16px; display:grid; gap:0;
  background:linear-gradient(180deg, #24404F, #1B3140); border:1px solid rgba(74,120,145,.7);
  box-shadow:inset 0 4px 12px rgba(0,0,0,.6), inset 0 -1px 0 rgba(245,241,234,.1), 0 10px 26px rgba(0,0,0,.45); }}
.lane {{ position:relative; height:var(--lane); display:grid; align-items:center; column-gap:18px;
  grid-template-columns:56px minmax(150px, 250px) minmax(0,1fr) auto; border-bottom:3px solid rgba(245,241,234,.72); }}
.lane:last-child {{ border-bottom:0; }}
.laneno {{ align-self:stretch; display:grid; place-items:center; font:800 calc(var(--lane) * .8)/1 var(--num); color:transparent;
  -webkit-text-stroke:2.5px var(--drift); }}
.lane h3 {{ margin:0; font:700 32px/1.05 var(--disp); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.caps {{ display:flex; gap:12px; min-width:0; }}
.cap {{ display:inline-flex; gap:8px; height:calc(var(--lane) - 10px); padding:0 16px; border-radius:999px; align-items:center; white-space:nowrap;
  background:linear-gradient(180deg, rgba(255,255,255,.15), rgba(255,255,255,.02) 50%, rgba(0,0,0,.15)), #1C2B33;
  border:1px solid rgba(74,120,145,.8); box-shadow:0 0 0 2px #0B110F, 0 4px 8px rgba(0,0,0,.5), inset 0 1px 0 rgba(255,255,255,.22); }}
.cap .num {{ font-size:48px; line-height:1; color:#fff; }}
.cap span {{ font:600 24px/1 var(--num); color:var(--drift); }}
.trows {{ display:flex; gap:22px; padding-right:28px; position:relative; }}
.trows::after {{ content:""; position:absolute; right:0; top:-8px; bottom:-8px; width:12px; opacity:.6;
  background:conic-gradient(#F5F1EA 25%, transparent 0 50%, #F5F1EA 0 75%, transparent 0) 0 0/6px 6px; }}
.trow {{ display:flex; align-items:center; gap:10px; }}
.trow .dist {{ font:700 24px/1 var(--num); color:var(--drift); min-width:44px; text-align:right; }}
.housing {{ display:inline-flex; align-items:center; height:calc(var(--clk) + 12px); padding:5px 10px; border-radius:8px; background:#070A09;
  box-shadow:inset 0 2px 6px rgba(0,0,0,.9), 0 0 0 2px #2B3134, 0 0 0 4px #0B110F; }}
.clk {{ height:var(--clk); width:auto; display:block; overflow:visible; }}
.clk .on {{ fill:#FFD46A; filter:drop-shadow(0 0 3px rgba(255,190,70,.75)); }}
.clk .off {{ fill:#FFD46A; opacity:.07; }}
.trow .hchip {{ min-width:126px; justify-content:center; }}

/* ---------- table twin and the words dialog ---------- */
dialog {{ max-width:min(1500px, 94vw); max-height:94vh; padding:26px 30px; border-radius:18px; color:var(--ink);
  background:linear-gradient(180deg, #1D2C27, #141D1B); border:1px solid var(--wood); box-shadow:0 30px 80px rgba(0,0,0,.8); overflow:hidden; }}
dialog::backdrop {{ background:rgba(6,9,8,.72); }}
dialog h2 {{ margin:0 0 14px; font:700 36px/1.1 var(--disp); }}
dialog table {{ border-collapse:collapse; width:100%; font:600 24px/1.2 var(--num); }}
dialog th {{ text-align:left; color:var(--gold); padding:8px 14px; border-bottom:2px solid rgba(233,196,106,.5); }}
dialog td {{ padding:7px 14px; border-bottom:1px solid rgba(245,241,234,.12); white-space:nowrap; }}
dialog .close {{ margin-top:16px; }}
dialog blockquote {{ margin:0 0 14px; font:italic 600 30px/1.35 var(--disp); max-width:1100px; }}
dialog p {{ margin:6px 0; color:var(--drift); max-width:1100px; }}
dialog a {{ color:#7CC4EE; }}

/* ---------- motion: marks draw in with clip-path ---------- */
@keyframes medal-in {{ from {{ clip-path:circle(0% at 50% 50%); }} to {{ clip-path:circle(75% at 50% 50%); }} }}
@keyframes wipe {{ from {{ clip-path:inset(0 100% 0 0); }} to {{ clip-path:inset(0 0 0 0); }} }}
.medal .disc {{ animation:medal-in .7s cubic-bezier(.2,.8,.2,1) both; animation-delay:calc(var(--i) * 60ms); }}
.hchip {{ animation:wipe .6s ease-out both; animation-delay:calc(var(--i, 0) * 60ms + .25s); }}
.clk g {{ animation:wipe .9s steps(6) both .2s; }}
@media (prefers-reduced-motion:reduce) {{
  *, *::before, *::after {{ animation:none !important; transition:none !important; }}
}}
</style></head>
<body>
<svg class="ground" aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 1920 1080" id="topo"></svg>
<div class="grain" aria-hidden="true"></div>
<div class="page">
  <header class="hdr glass brk">
    <div class="bib" role="img" aria-label="Hall of Fame class of {ind['class_year']}">
      <div class="bib-top">Class of</div><div class="bib-no">{ind['class_year']}</div><i></i><i></i><i></i><i></i>
    </div>
    <div class="who">
      <h1>{esc(ind['name'])}</h1>
      <div class="line"><span>{esc(hometown)}</span><span><b>{n_dec}</b> finishes, ages {ages_all[0]} to {ages_all[-1]}</span><span class="aside" tabindex="0" title="{esc(aside_note)}"><b>{set_aside}</b> set aside</span></div>
    </div>
    <div class="crests">{''.join(crests_html)}</div>
    <div class="mat" aria-hidden="true"></div>
  </header>
  <div class="main">
    <section class="shelf glass" aria-labelledby="shelf-h">
      <div class="banner">
        <h2 id="shelf-h">Age-group medals</h2>
        <span class="pill"><b class="num">{wins}</b> wins</span>
        <span class="spacer"></span>
        <button class="marker" id="prev" aria-label="Previous medals">Back</button>
        <span class="pageno" id="pageno" aria-live="polite"></span>
        <button class="marker" id="next" aria-label="Next medals">Next</button>
        <button class="tablebtn" id="tbl">Table</button>
      </div>
      <div class="tape" aria-hidden="true"></div>
      <div class="shelf-body" id="body"></div>
    </section>
    <section class="torch glass brk" aria-labelledby="torch-h">
      <div class="photo">
        <img id="ph" src="assets/torch_1984_photo_colour_sm.jpg" alt="{esc(story['photos'][0].get('alt', 'Bob Payne carrying the Olympic torch, 1984'))}">
        <div class="seg" role="group" aria-label="Photo version">
          <button aria-pressed="true" data-src="assets/torch_1984_photo_colour_sm.jpg" data-fit="">Colour</button>
          <button aria-pressed="false" data-src="assets/torch_1984_photo_original_sm.jpg" data-fit="scan">Original scan</button>
        </div>
        <button class="ghost words" id="words">His words</button>
      </div>
      <div class="tband">
        <div class="eyebrow">Olympic Torch Relay, {story['year']}</div>
        <h2 id="torch-h">Carried the flame</h2>
        <p>One kilometre, in Boston</p>
      </div>
    </section>
    <div class="strip">{''.join(lanes_html)}</div>
  </div>
</div>
<dialog id="twin" aria-labelledby="twin-h"><h2 id="twin-h">Age-group medals, as a table</h2><div id="twin-body"></div>
  <button class="marker close" id="twin-close">Close</button></dialog>
<dialog id="wd" aria-labelledby="wd-h"><h2 id="wd-h">In his words</h2>
  <blockquote>{esc(story['quote'])}</blockquote>
  <p>{esc(story['summary'].replace('AT&T', 'AT and T').replace('&', 'and'))}</p>
  <p>Source: {esc(story['sources'][0]['text'])}</p>
  <button class="marker close" id="wd-close">Close</button></dialog>
<script>
const MEDALS = {json.dumps(MEDALS)};
const body = document.getElementById('body');
let page = 0, per = 9, cols = 3, rows = 3;
const fmt = x => x == null ? '' : x.toLocaleString('en-US');
function esc(s) {{ return String(s).replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]); }}
function layout() {{
  const w = body.clientWidth, h = body.clientHeight;
  cols = w > 700 ? 3 : 2;
  const minH = 150, plank = 14, gap = 14, padV = 30;
  rows = Math.max(1, Math.floor((h - padV + gap) / (minH + plank + gap)));
  const tileH = (h - padV - (rows - 1) * gap) / rows - plank;
  body.classList.toggle('roomy', rows > 1 && tileH >= 200);
  body.classList.toggle('tall', rows === 1);
  per = cols * rows;
  page = Math.min(page, Math.ceil(MEDALS.length / per) - 1);
  render();
}}
function tile(m, i) {{
  const note = `${{esc(m.raw)}}, ${{m.date || 'date not given'}}${{m.town ? ', ' + esc(m.town) : ''}}. Age ${{m.age}}. ${{m.ord}} of ${{m.of}} in the ${{m.group}} group; beat ${{fmt(m.beat)}} of ${{fmt(m.field)}} overall.`;
  return `<article class="tile well" style="--i:${{i}}" title="${{note}}" aria-label="${{m.ord}} of ${{m.of}} in the ${{m.group}} group, ${{esc(m.race)}}, ${{m.year || 'year not given'}}">
    <div class="medal ${{m.metal}}"><div class="rib"></div><div class="disc">${{m.ord}}</div></div>
    <div class="tinfo"><div class="of">of ${{m.of}} <small>in his group</small></div>
      <div class="race">${{esc(m.race)}}</div>
      <div class="when"><span>${{m.year || 'Year not given'}}</span>${{m.dist ? `<span>${{esc(m.dist)}}</span>` : ''}}<b class="num">${{m.time}}</b></div></div>
    <div class="foot"><span class="hchip" style="--hc:${{m.heat}};--i:${{i}}">beat ${{fmt(m.beat)}} of ${{fmt(m.field)}}</span>
    <span class="dec d${{m.dec}}">${{m.dec}}</span></div></article>`;
}}
function render() {{
  const pages = Math.ceil(MEDALS.length / per);
  const slice = MEDALS.slice(page * per, page * per + per);
  body.style.gridTemplateRows = `repeat(${{rows}}, minmax(0,1fr))`;
  let out = '';
  for (let r = 0; r < rows; r++) {{
    const part = slice.slice(r * cols, r * cols + cols);
    out += `<div class="srow" style="grid-template-columns:repeat(${{cols}}, minmax(0,1fr))">${{part.map((m, j) => tile(m, r * cols + j)).join('')}}</div>`;
  }}
  body.innerHTML = out;
  document.getElementById('pageno').textContent = `Page ${{page + 1}} of ${{pages}}`;
  document.getElementById('prev').disabled = page === 0;
  document.getElementById('next').disabled = page >= pages - 1;
}}
document.getElementById('prev').onclick = () => {{ if (page > 0) {{ page--; render(); }} }};
document.getElementById('next').onclick = () => {{ page++; render(); }};
document.getElementById('tbl').onclick = () => {{
  const slice = MEDALS.slice(page * per, page * per + per);
  document.getElementById('twin-body').innerHTML = `<table><thead><tr><th>Place</th><th>Age group</th><th>Race</th><th>Year</th><th>Distance</th><th>Time</th><th>Overall</th></tr></thead><tbody>` +
    slice.map(m => `<tr><td>${{m.ord}} of ${{m.of}}</td><td>${{m.group}}</td><td>${{esc(m.race)}}</td><td>${{m.year || 'not given'}}</td><td>${{esc(m.dist) || 'not given'}}</td><td>${{m.time}}</td><td>beat ${{fmt(m.beat)}} of ${{fmt(m.field)}}</td></tr>`).join('') + `</tbody></table>`;
  document.getElementById('twin-h').textContent = `Age-group medals, page ${{page + 1}}, as a table`;
  document.getElementById('twin').showModal();
}};
document.getElementById('twin-close').onclick = () => document.getElementById('twin').close();
document.getElementById('words').onclick = () => document.getElementById('wd').showModal();
document.getElementById('wd-close').onclick = () => document.getElementById('wd').close();
document.querySelectorAll('.seg button').forEach(b => b.onclick = () => {{
  document.querySelectorAll('.seg button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  const ph = document.getElementById('ph'); ph.src = b.dataset.src; ph.className = b.dataset.fit;
  ph.alt = b.dataset.fit ? 'The original 1984 magazine scan of Bob Payne carrying the Olympic torch' : 'Bob Payne carrying the Olympic torch, 1984, in colour';
}});
/* topographic contour lines: nested wobbling rings around three summits */
(function topo() {{
  const svg = document.getElementById('topo'); let d = '';
  const peaks = [[260, 820, 14], [1500, 260, 16], [1080, 980, 10]];
  peaks.forEach(([cx, cy, k], pi) => {{
    for (let r = 1; r <= k; r++) {{
      const R = r * 46; let p = '';
      for (let a = 0; a <= 64; a++) {{
        const t = a / 64 * Math.PI * 2;
        const rr = R * (1 + .13 * Math.sin(3 * t + pi + r * .3) + .07 * Math.cos(5 * t + r * .5));
        p += (a ? 'L' : 'M') + (cx + rr * Math.cos(t)).toFixed(1) + ' ' + (cy + rr * .72 * Math.sin(t)).toFixed(1);
      }}
      d += p + 'Z';
    }}
  }});
  svg.innerHTML = `<path d="${{d}}" fill="none" stroke="#6FA58C" stroke-opacity=".16" stroke-width="1.4"/>`;
}})();
window.addEventListener('resize', layout);
layout();
</script>
</body></html>
"""

OUT.write_text(PAGE, encoding="utf-8")
print("wrote", OUT, "medals", len(MEDALS), "wins", wins, "set aside", set_aside, "dupes", dupes)
for L in LANES:
    print(L["title"], L["stats"], [(t[0], fmt_time(t[1]), t[2]) for t in L["times"]])
