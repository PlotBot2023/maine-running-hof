"""Bob Payne's card, direction B "Distance lanes" (variant times_B).

Reads data/variants/bob_times.json, data/cards.json and data/results/races_*.json, writes
build/variants/times_B.html and its photo copies in build/variants/assets/. Run: python -X utf8 build_times_B.py
"""
from __future__ import annotations

import datetime as dt
import glob
import html
import json
import math
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "build" / "variants"
ASSETS = OUT / "assets"

HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
CUTS = [-2.0, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.0]

LANES = [  # (key in the data, label on the sign, short label)
    ("Mile", "Mile"), ("5K", "5K"), ("4 mile", "4 miles"), ("5 mile", "5 miles"), ("8K", "8K"),
    ("10K", "10K"), ("10 mile", "10 miles"), ("Half marathon", "Half marathon"), ("Marathon", "Marathon"),
]
VOL_TO_LANE = {"1 mile": "Mile"}
Y0, Y1 = 1999, 2015          # the year axis: 1999 to 2014 inclusive


def heat_i(z: float | None) -> int:
    if z is None:
        return 4
    i = 0
    while i < len(CUTS) and z >= CUTS[i]:
        i += 1
    return i


def clock(s: int) -> str:
    h, rem = divmod(int(round(s)), 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


SMALL = {"to", "the", "of", "and", "on", "for", "at", "in", "a"}
KEEP = {"TD": "TD", "YMCA": "YMCA", "L/A": "L/A", "L-A": "L-A", "L.L.BEAN": "L.L.Bean", "ME": "Maine", "5K": "5K",
        "10K": "10K", "8K": "8K", "10M": "10M"}


def tidy_case(s: str) -> str:
    s = s.replace("&", " and ").replace("”", "").replace("“", "").replace('"', "")
    s = re.sub(r"\s+", " ", s).strip(" ,.-")
    letters = [ch for ch in s if ch.isalpha()]
    upper = sum(ch.isupper() for ch in letters) / max(1, len(letters))
    words = []
    for i, w in enumerate(s.split(" ")):
        wu = w.upper()
        if wu in KEEP:
            words.append(KEEP[wu])
        elif re.fullmatch(r"\d+(K|k)", w):
            words.append(w[:-1] + "K")
        elif re.fullmatch(r"\d+(ST|ND|RD|TH|st|nd|rd|th)", w):
            words.append(w.lower())
        elif upper > 0.6 or w.isupper() and len(w) > 3:
            lw = w.lower()
            words.append(lw if (lw in SMALL and i) else lw[:1].upper() + lw[1:])
        else:
            words.append(w)
    out = " ".join(words)
    out = re.sub(r"\b5k\b", "5K", out)
    out = re.sub(r"\bRun/walk\b", "Run and Walk", out, flags=re.I)
    return out


def race_names() -> dict[str, list[str]]:
    by_date: dict[str, list[str]] = {}
    for f in glob.glob(str(DATA / "results" / "races_*.json")):
        for r in json.load(open(f, encoding="utf8")):
            for t in [r.get("name", "")] + list(r.get("title_lines") or []):
                if r.get("date") and t:
                    by_date.setdefault(r["date"], []).append(t)
    return by_date


def full_name(trunc: str, date: str | None, by_date: dict[str, list[str]]) -> str:
    t = trunc.strip().upper()
    best = trunc.strip()
    for cand in by_date.get(date or "", []):
        c = cand.strip()
        if c.upper().startswith(t) and len(c) > len(best) and len(c) < 70:
            best = c
    return best


def display_race(name: str, town: str) -> str:
    n = name.strip()
    if re.match(r"^\d+[:.,]", n) or re.match(r"^[A-Za-z ]+, ME,", n) or n.lower().startswith("timed by"):
        return f"A race in {town}" if town else "A race, name not printed"
    return tidy_case(n)


def display_town(t: str) -> str:
    t = re.sub(r"^(Kilometers|Life)\s+", "", (t or "").strip())
    return tidy_case(t) if t else ""


# ── the crests (in the manner of shared/brand/badge.py: bevel facets lit from the top left, a glass face, piping) ──
SHAPES = {
    "shield": [[8, 8], [50, 1], [92, 8], [92, 54], [80, 82], [50, 108], [20, 82], [8, 54]],
    "hex": [[50, 1], [96, 28], [96, 82], [50, 109], [4, 82], [4, 28]],
    "gem": [[30, 2], [70, 2], [97, 28], [97, 72], [70, 108], [30, 108], [3, 72], [3, 28]],
}
CENTER = {"shield": [50, 50], "hex": [50, 55], "gem": [50, 55]}
LIGHT = (-0.55, -0.83)


def _mix(a: str, b: str, t: float) -> str:
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def _pts(poly) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in poly)


def _inner(poly, c, k):
    return [[c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k] for x, y in poly]


GLYPHS = {
    # a Maine white pine: the founder planted the Hall
    "pine": '<path d="M50 18 L64 40 H57 L69 58 H60 L73 76 H54 V88 H46 V76 H27 L40 58 H31 L43 40 H36 Z"/>',
    # the Olympic torch: a flame over a tapered handle
    "torch": '<path d="M50 14 C60 26 64 34 58 44 C64 40 64 34 63 30 C70 40 68 52 56 56 H44 C33 52 31 40 40 30 '
             'C40 36 42 40 45 42 C41 32 44 24 50 14 Z"/><path d="M38 59 H62 L56 66 L53 92 H47 L44 66 Z"/>',
    # the chair's gavel
    "gavel": '<g transform="rotate(-38 50 50)"><rect x="30" y="26" width="40" height="18" rx="4"/>'
             '<rect x="24" y="22" width="8" height="26" rx="2"/><rect x="68" y="22" width="8" height="26" rx="2"/>'
             '<rect x="46" y="44" width="8" height="40" rx="3"/></g><rect x="22" y="84" width="40" height="8" rx="3"/>',
}


def crest_svg(shape: str, hue: str, glyph: str, tier: str) -> str:
    poly, c = SHAPES[shape], CENTER[shape]
    inn = _inner(poly, c, 0.8)
    deep = "#101A16"
    out = ['<svg class="cr-svg" viewBox="-8 -8 116 126" aria-hidden="true" focusable="false">',
           f'<polygon class="cr-glow" points="{_pts(poly)}" fill="none" stroke="{hue}" stroke-width="6" opacity=".55"/>']
    if tier in ("strong", "elite"):
        pk = _inner(poly, c, 1.09)
        out.append(f'<polygon points="{_pts(pk)}" fill="none" stroke="{deep}" stroke-width="7" vector-effect="non-scaling-stroke"/>')
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        mx, my = (p[0] + q[0]) / 2 - c[0], (p[1] + q[1]) / 2 - c[1]
        ln = math.hypot(mx, my) or 1
        t = ((mx / ln) * LIGHT[0] + (my / ln) * LIGHT[1] + 1) / 2
        col = _mix(_mix("#000000", hue, 0.22 + 0.55 * t), "#FFFFFF", 0.32 * t ** 3)
        out.append(f'<polygon points="{_pts([p, q, inn[(i + 1) % n], inn[i]])}" fill="{col}"/>')
    ys = [y for _, y in inn]
    cut = min(ys) + 0.45 * (max(ys) - min(ys))
    sheen = [[x, min(y, cut)] for x, y in inn]
    out += [f'<polygon points="{_pts(inn)}" fill="{deep}"/>',
            f'<polygon class="cr-bloom" points="{_pts(_inner(inn, c, 0.6))}" fill="{_mix(deep, hue, 0.5)}"/>',
            f'<polygon points="{_pts(sheen)}" fill="#FFFFFF" fill-opacity=".08"/>',
            f'<polygon points="{_pts(inn)}" fill="none" stroke="{hue}" stroke-opacity=".75" stroke-width="1.4"/>',
            f'<polygon points="{_pts(poly)}" fill="none" stroke="{_mix(hue, "#FFFFFF", 0.35)}" stroke-width="2.2" stroke-linejoin="round"/>']
    if tier in ("strong", "elite"):
        pk = _inner(poly, c, 1.09)
        out.append(f'<polygon points="{_pts(pk)}" fill="none" stroke="{hue}" stroke-width="5" vector-effect="non-scaling-stroke"/>'
                   f'<polygon points="{_pts(pk)}" fill="none" stroke="{deep}" stroke-width="1" vector-effect="non-scaling-stroke"/>')
    g = GLYPHS[glyph]
    out.append(f'<g class="cr-g" fill="#F5F1EA" transform="translate({c[0] - 50 * 0.62:.1f} {c[1] - 6 - 50 * 0.62:.1f}) scale(.62)">{g}</g>')
    out.append("</svg>")
    holo = ""
    if tier == "elite":
        clip = ",".join(f"{(x + 8) / 116 * 100:.1f}% {(y + 8) / 126 * 100:.1f}%" for x, y in inn)
        holo = f'<span class="cr-holo" aria-hidden="true" style="clip-path:polygon({clip})"></span>'
    return "".join(out) + holo


BADGE_LOOK = {
    "Founder": ("shield", "#E3B655", "pine", "strong", "Founder"),
    "Olympic Torchbearer": ("gem", "#F0C766", "torch", "elite", "Torchbearer"),
    "Chair": ("hex", "#D99A5B", "gavel", "good", "Chair"),
}


# ── the ground: topographic contour lines and a granite grain, as data URIs ──
def contours_svg() -> str:
    paths = []
    centres = [(330, 260, 1.0), (1240, 760, 1.3), (1420, 140, 0.8)]
    for cx, cy, k in centres:
        for ring in range(1, 15):
            r = ring * 34 * k
            pts = []
            for a in range(0, 361, 6):
                th = math.radians(a)
                wob = 1 + 0.16 * math.sin(3 * th + ring * 0.7 + cx) + 0.08 * math.sin(5 * th - ring * 0.4)
                pts.append((cx + r * wob * math.cos(th) * 1.25, cy + r * wob * math.sin(th)))
            d = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in pts) + "Z"
            paths.append(f'<path d="{d}"/>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice">'
           '<g fill="none" stroke="#C9B08A" stroke-opacity=".075" stroke-width="1.6">' + "".join(paths) + "</g></svg>")
    return "data:image/svg+xml," + svg.replace("#", "%23").replace('"', "'").replace("<", "%3C").replace(">", "%3E")


def grain_svg() -> str:
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'>"
           "<feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
           "<feColorMatrix values='0 0 0 0 .86  0 0 0 0 .83  0 0 0 0 .78  0 0 0 .55 0'/></filter>"
           "<rect width='240' height='240' filter='url(%23n)' opacity='.35'/></svg>")
    return "data:image/svg+xml," + svg.replace("<", "%3C").replace(">", "%3E")


def main() -> None:
    src = json.load(open(DATA / "variants" / "bob_times.json", encoding="utf8"))
    cards = json.load(open(DATA / "cards.json", encoding="utf8"))
    card = next(c for c in cards["cards"] if c["name"] == "Bob Payne")
    insp = src["inductee"]
    by_date = race_names()

    # lifetime records from the bio (the sentences Claude read; the rule reader's half marathon is the 10 mile time)
    life: dict[str, dict] = {}
    for b in src["bio_times"]:
        if b["source"] != "bio (Claude)" or not b.get("plausible"):
            continue
        lane = {"Mile": "Mile"}.get(b["distance_text"], b["distance_text"])
        if lane in dict(LANES) and (lane not in life or b["time_s"] < life[lane]["time_s"]):
            life[lane] = b

    # the volume finishes: one per printed line, repeats merged, misprints set aside (kept as a count)
    seen, rows, repeats, set_aside = set(), [], 0, []
    best_card = insp.get("best", {})
    for r in src["volume_finishes"]:
        key = (r["race"], r["date"], r["time_s"])
        if key in seen:
            repeats += 1
            continue
        seen.add(key)
        year = r.get("year")
        if year is None and r["distance"] in best_card and best_card[r["distance"]].get("time_s") == r["time_s"]:
            year = best_card[r["distance"]].get("year")
        lane = VOL_TO_LANE.get(r["distance"], r["distance"]) or None
        reason = None
        if not r.get("plausible"):
            reason = "the printed time does not fit the race"
        elif lane in life and r["time_s"] < life[lane]["time_s"]:
            reason = "the printed time is faster than his lifetime record at the distance"
        town = display_town(r.get("town", ""))
        name = display_race(full_name(r["race"], r.get("date"), by_date), town)
        d = dt.date.fromisoformat(r["date"]) if r.get("date") else None
        ag = r.get("age_group") or ""
        agp, agf = r.get("age_group_place"), r.get("age_group_field")
        decade = ag.split(" ")[0] if ag else ""
        row = {
            "race": name, "town": town, "year": year, "lane": lane,
            "date": f"{d:%B} {d.day}, {d.year}" if d else "",
            "doy": (d.timetuple().tm_yday if d else 183), "time_s": r["time_s"], "time": clock(r["time_s"]),
            "age": r.get("age"), "field": r["field"], "beat": r["beat"],
            "pct": round(100 * r["beat"] / r["field"]) if r["field"] else None,
            "z": r.get("z_vs_field"), "heat": heat_i(r.get("z_vs_field")),
            "ag": (f"{ordinal(agp)} of {agf} in his {decade}s" if agp and agf and decade else ""),
            "km": r.get("km"),
        }
        if reason:
            row["reason"] = reason
            set_aside.append(row)
            continue
        rows.append(row)

    kept = [r for r in rows if r["lane"] and r["year"]]
    no_dist = [r for r in rows if not r["lane"]]
    for i, r in enumerate(sorted(kept, key=lambda r: (r["year"], r["doy"]))):
        r["i"] = i
    kept.sort(key=lambda r: r["i"])
    max_beat = max(r["beat"] for r in kept)

    lanes_out = []
    for n, (key, label) in enumerate(LANES, 1):
        dots = [r for r in kept if r["lane"] == key]
        since = min(dots, key=lambda r: r["time_s"]) if dots else None
        if since:
            since["best"] = True
        lr = life.get(key)
        lanes_out.append({
            "n": n, "key": key, "label": label, "count": len(dots),
            "since": ({"time": since["time"], "l1": f"Age {since['age']}", "l2": str(since["year"]),
                       "aria": f"best since age 60, {since['time']}, at age {since['age']}, {since['year']}"} if since else None),
            "life": ({"time": clock(lr["time_s"]), "l1": "Lifetime", "l2": "record",
                      "aria": f"lifetime record, {clock(lr['time_s'])}" + (f", {lr['event']}" if lr.get("event") else "")} if lr else None),
        })

    dots_js = [{k: r.get(k) for k in ("i", "lane", "year", "doy", "race", "town", "date", "time", "age", "field", "beat",
                                       "pct", "z", "heat", "ag", "best")} for r in kept]
    table_rows = [{k: r.get(k) for k in ("year", "lane", "race", "time", "field", "beat", "heat", "ag", "doy")}
                  for r in sorted(rows, key=lambda r: ((r["year"] or 9999), r["doy"]))]
    for t in table_rows:
        t["lane"] = dict(LANES).get(t["lane"], "Unlisted") if t["lane"] else "Unlisted"

    # photos: resized copies for the page
    ASSETS.mkdir(parents=True, exist_ok=True)
    story = insp["stories"][0]
    versions = []
    for p in story["photos"]:
        srcp = DATA / p["src"]
        dst = ASSETS / f"times_B_{srcp.stem}.jpg"
        im = Image.open(srcp).convert("RGB")
        im.thumbnail((1000, 1100))
        im.save(dst, quality=86)
        versions.append({"label": p["label"], "src": f"assets/{dst.name}", "note": p["note"].replace("&", "and")})
    hero_photo = versions[0]["src"]

    n_finishes = len(rows) + len(set_aside)
    years = sorted({r["year"] for r in kept})
    ages = [r["age"] for r in rows + set_aside if r.get("age")]

    crests = []
    for b in insp["badges"]:
        shape, hue, glyph, tier, short = BADGE_LOOK[b["name"]]
        why = b["why"].replace("&", "and")
        crests.append(f'<li class="crest" title="{html.escape(b["name"] + ": " + why)}" aria-label="{html.escape(b["name"] + ", " + why)}">'
                      f'<span class="cr">{crest_svg(shape, hue, glyph, tier)}</span><span class="cr-nm">{html.escape(short)}</span></li>')

    school = insp["high_schools"][0]["name"] if insp.get("high_schools") else ""
    hometown = f'{insp["hometown"]["town"]}, Maine'
    marathon_note = "31 marathons, 15 at Boston"

    lanes_html = []
    for L in lanes_out:
        cap = L["since"] or L["life"]
        note = f'<span class="lane-note">{marathon_note}</span>' if L["key"] == "Marathon" and not L["count"] else ""
        lanes_html.append(
            f'<div class="lane" data-lane="{html.escape(L["key"])}" style="--li:{L["n"]};flex-grow:{1 + 0.5 * min(1, L["count"] / 25):.2f}">'
            f'<div class="lh"><span class="ln" aria-hidden="true">{L["n"]}</span><span class="sign">{html.escape(L["label"])}</span></div>'
            f'<div class="tr" role="group" aria-label="{html.escape(L["label"])}, {L["count"]} finishes"><span class="cl" aria-hidden="true"></span>{note}</div>'
            f'<div class="fin" aria-hidden="true"></div>'
            f'<div class="cap" data-lane="{html.escape(L["key"])}"></div></div>')

    data = {"lanes": lanes_out, "dots": dots_js, "table": table_rows, "maxBeat": max_beat, "y0": Y0, "y1": Y1,
            "heat": HEAT, "versions": versions, "setAside": len(set_aside), "repeats": repeats, "noDist": len(no_dist),
            "story": {"title": story["title"], "summary": story["summary"].replace("&", " and ").replace("AT and T", "AT and T"),
                      "quote": story["quote"], "where": story["where_source"],
                      "source": story["sources"][0]["text"].replace("&", "and")}}
    data["story"]["summary"] = re.sub(r"\s+", " ", data["story"]["summary"]).replace("AT  and  T", "AT and T")

    page = (TEMPLATE
            .replace("@@CONTOURS@@", contours_svg())
            .replace("@@GRAIN@@", grain_svg())
            .replace("@@PHOTO@@", hero_photo)
            .replace("@@N_FINISHES@@", str(n_finishes))
            .replace("@@CRESTS@@", "".join(crests))
            .replace("@@HOMETOWN@@", html.escape(hometown))
            .replace("@@SCHOOL@@", html.escape(school))
            .replace("@@CLASS@@", str(insp["class_year"]))
            .replace("@@YEARS@@", f"{years[0]} to {years[-1]}")
            .replace("@@AGES_CAP@@", f"Ages {min(ages)} to {max(ages)}")
            .replace("@@STORY_TITLE@@", html.escape(story["title"]))
            .replace("@@QUOTE@@", html.escape(story["quote"]))
            .replace("@@LANES@@", "".join(lanes_html))
            .replace("@@SETASIDE@@", str(len(set_aside)))
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (OUT / "times_B.html").write_text(page, encoding="utf8")
    print(f"kept dots {len(kept)}, no distance {len(no_dist)}, set aside {len(set_aside)}, repeats {repeats}, "
          f"finishes {n_finishes}")
    for s in set_aside:
        print("  set aside:", s["year"], s["lane"], s["race"], s["time"], s["reason"])


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bob Payne, races by distance. Maine Running Hall of Fame</title>
<style>
:root{
  --ever:#1F3D2E; --ever2:#2F5A43; --ever3:#3E8E6E; --slate:#2C4A5E; --ocean:#4A7891; --link:#2384BD;
  --gr1:#3A3F44; --gr2:#5B636B; --gr3:#8B949C; --wood:#C9B08A; --sand:#DDC4A5; --drift:#E9DDC8;
  --ink:#F5F1EA; --ink2:#E6D9C4; --dk:#0A1222; --ground1:#121A17; --ground2:#1A2329;
  --gap:16px; --pad:14px; --lw:clamp(370px, 26vw, 520px);
  --hw:160px; --cw:250px; --clockh:32px; --pillh:50px; --rdot:18px; --rgap:10px;
  --fs:24px; --fs-s:24px; --name:42px; --title:40px; --hero:72px;
  --num:"Bahnschrift Condensed","Bahnschrift",system-ui,sans-serif;
  --serif:Georgia,"Times New Roman",serif;
  --sans:"Segoe UI",system-ui,sans-serif;
}
@media (min-width:1600px) and (min-height:900px){
  :root{ --gap:20px; --pad:18px; --hw:190px; --cw:300px; --clockh:40px; --pillh:56px; --rdot:20px; --fs:26px; --fs-s:24px; --name:60px; --title:52px; --hero:84px; }
}
@media (max-height:899px){ :root{ --gap:10px; --pad:12px; --rgap:5px; --title:36px; --pillh:48px; } }
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden}
body{
  font:600 var(--fs)/1.25 var(--sans); color:var(--ink);
  background-color:var(--ground1);
  background-image:url("@@GRAIN@@"), url("@@CONTOURS@@"),
    radial-gradient(60% 70% at 12% 10%, rgba(47,90,67,.55), transparent 70%),
    radial-gradient(55% 60% at 88% 92%, rgba(44,74,94,.6), transparent 70%),
    radial-gradient(40% 40% at 70% 20%, rgba(201,176,138,.10), transparent 70%),
    linear-gradient(160deg, var(--ground1), var(--ground2));
  background-size:240px 240px, cover, auto, auto, auto, auto;
}
.page{height:100vh;display:grid;grid-template-columns:var(--lw) minmax(0,1fr);gap:var(--gap);padding:var(--gap)}
/* glass panel: a level above the ground, a top light, one thin edge, HUD brackets */
.glass{position:relative;min-height:0;min-width:0;border-radius:16px;padding:var(--pad);
  background:linear-gradient(180deg, rgba(47,90,67,.34), rgba(22,32,30,.86) 38%, rgba(20,30,36,.92));
  border:1px solid rgba(221,196,165,.26);
  box-shadow:0 24px 48px -12px rgba(0,0,0,.65), 0 2px 0 rgba(0,0,0,.4), inset 0 1px 0 rgba(245,241,234,.16), inset 0 0 0 1px rgba(10,18,34,.5);}
.glass::before,.glass::after{content:"";position:absolute;width:30px;height:30px;pointer-events:none}
.glass::before{left:7px;top:7px;border-left:3px solid var(--sand);border-top:3px solid var(--sand);border-radius:6px 0 0 0;opacity:.9}
.glass::after{right:7px;bottom:7px;border-right:3px solid var(--ocean);border-bottom:3px solid var(--ocean);border-radius:0 0 6px 0;opacity:.95}

/* ── the left column: the person ── */
.who{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto auto auto auto;gap:12px}
.photo{position:relative;min-height:0;border-radius:12px;overflow:hidden;
  border:3px solid #0B120F;box-shadow:0 0 0 1px rgba(221,196,165,.45), 0 14px 28px -10px rgba(0,0,0,.7)}
.photo img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 22%;display:block}
.photo::after{z-index:1;content:"";position:absolute;inset:0;background:linear-gradient(180deg, transparent 62%, rgba(10,16,14,.55));pointer-events:none}
.ph-cap{position:absolute;left:12px;top:12px;z-index:1;padding:6px 14px;border-radius:999px;font-size:var(--fs-s);
  background:rgba(12,20,17,.86);border:1px solid rgba(221,196,165,.45);color:var(--ink)}
.band{display:flex;align-items:center;justify-content:space-between;gap:12px}
.nm{font:700 var(--name)/1.02 var(--serif);margin:0;letter-spacing:-.01em;
  background:linear-gradient(180deg,#FFFFFF 0 55%, var(--drift) 56%);-webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 2px 14px rgba(0,0,0,.35)}
.cls{display:block;margin-top:6px;color:var(--sand);font-size:var(--fs)}
.cls b{font:700 calc(var(--fs) + 4px)/1 var(--num);color:var(--ink)}
/* a race bib, the hero number: four safety-pin holes, a printed strip */
.bib{position:absolute;right:12px;bottom:12px;z-index:2;flex:none;width:136px;transform:rotate(-3deg);border-radius:8px;color:#13201A;text-align:center;
  background:linear-gradient(180deg,#F3EBDD,#E2D4BE);box-shadow:0 10px 18px -8px rgba(0,0,0,.7), inset 0 -2px 0 rgba(0,0,0,.12), 0 0 0 2px #0B120F}
.bib .strip{display:block;background:var(--ever);color:var(--ink);font-size:var(--fs-s);padding:3px 0 4px;border-radius:8px 8px 0 0;letter-spacing:.01em}
.bib .big{display:block;font:700 var(--hero)/1 var(--num);font-variant-numeric:tabular-nums;padding:2px 0 6px;color:#0E1813}
.pin{position:absolute;width:11px;height:11px;border-radius:50%;background:#1B2420;box-shadow:inset 0 2px 2px rgba(0,0,0,.8), 0 1px 0 rgba(255,255,255,.6)}
.pin.a{left:8px;top:38px}.pin.b{right:8px;top:38px}.pin.c{left:8px;bottom:8px}.pin.d{right:8px;bottom:8px}
.crests{list-style:none;margin:0;padding:6px 4px;display:grid;grid-template-columns:repeat(3,1fr);gap:8px;
  border-radius:12px;background:rgba(8,13,11,.55);box-shadow:inset 0 2px 8px rgba(0,0,0,.6), inset 0 -1px 0 rgba(245,241,234,.06)}
.crest{display:flex;flex-direction:column;align-items:center;gap:2px;cursor:help}
.cr{position:relative;display:block;width:68px;filter:drop-shadow(0 8px 10px rgba(0,0,0,.55))}
.cr-svg{display:block;width:100%;height:auto;overflow:visible}
.cr-glow{filter:blur(2.6px)} .cr-bloom{filter:blur(6px)}
.cr-g{filter:drop-shadow(0 1.5px 1px rgba(0,0,0,.8))}
.cr-holo{position:absolute;left:0;top:0;width:100%;aspect-ratio:116/126;pointer-events:none;mix-blend-mode:screen;opacity:.6;
  background-image:linear-gradient(110deg, transparent 34%, rgba(103,232,249,.7) 43%, rgba(240,199,102,.75) 50%, rgba(249,168,212,.6) 57%, transparent 66%);
  background-size:300% 100%;background-repeat:no-repeat;background-position:100% 0;animation:sweep 8s ease-in-out infinite}
@keyframes sweep{0%{background-position:100% 0}42%,100%{background-position:0% 0}}
.cr-nm{font-size:var(--fs-s);color:var(--drift);text-align:center;line-height:1.1}
.well{border-radius:12px;background:linear-gradient(180deg, rgba(6,10,9,.72), rgba(14,22,20,.62));
  box-shadow:inset 0 3px 10px rgba(0,0,0,.7), inset 0 -1px 0 rgba(245,241,234,.07);padding:10px 14px}
.story{display:flex;align-items:center;gap:12px}
.story .tt{flex:1;min-width:0}
.story .tt b{display:block;font:700 var(--fs)/1.15 var(--serif);color:var(--ink)}
.facts{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.fact{padding:8px 14px}
.fact .k{display:block;font-size:var(--fs-s);color:var(--sand)}
.fact .v{display:block;font:700 calc(var(--fs) + 2px)/1.15 var(--serif);color:var(--ink)}

/* ── buttons: raised capsules, a gloss, a thin dark ring ── */
.btn{position:relative;min-height:56px;padding:0 22px;border-radius:999px;cursor:pointer;font:700 var(--fs)/1 var(--sans);color:var(--ink);
  background:linear-gradient(180deg,#34403C,#1D2724);border:2px solid #070C0A;
  box-shadow:0 0 0 1px rgba(221,196,165,.55), 0 0 14px -4px rgba(221,196,165,.55), 0 8px 14px -6px rgba(0,0,0,.7), inset 0 1px 0 rgba(255,255,255,.22);white-space:nowrap}
.btn::before{content:"";position:absolute;left:14%;right:14%;top:3px;height:40%;border-radius:999px;background:linear-gradient(180deg,rgba(255,255,255,.16),transparent);pointer-events:none}
.btn:hover{background:linear-gradient(180deg,#3E4C47,#24302C)}
.btn:focus-visible,.dot:focus-visible{outline:4px solid var(--link);outline-offset:3px}
.btn[aria-pressed="true"]{background:linear-gradient(180deg,#EADCC6,#CDB28C);color:var(--dk);box-shadow:0 0 0 1px rgba(255,255,255,.4),0 0 18px -2px rgba(221,196,165,.75),inset 0 1px 0 rgba(255,255,255,.6)}
.btn[disabled]{opacity:.5;cursor:default}
.seg{display:flex;gap:0;padding:4px;border-radius:999px;background:rgba(6,10,9,.7);box-shadow:inset 0 2px 8px rgba(0,0,0,.7)}
.seg .btn{padding:0 18px;box-shadow:none;border-color:transparent;background:transparent}
.seg .btn[aria-pressed="true"]{background:linear-gradient(180deg,#EADCC6,#CDB28C);border-color:#070C0A;box-shadow:0 0 0 1px rgba(255,255,255,.35),0 6px 12px -6px rgba(0,0,0,.8),inset 0 1px 0 rgba(255,255,255,.6)}

/* ── the right column: the lanes ── */
.race{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto minmax(0,1fr) auto;gap:var(--rgap)}
.head{display:flex;align-items:center;justify-content:space-between;gap:16px;padding-left:22px}
.ttl{margin:0;flex:1;min-width:0;font:700 var(--title)/1 var(--serif);color:var(--ink);white-space:nowrap}
.ttl small{display:block;font:600 var(--fs-s)/1.2 var(--sans);color:var(--sand);margin-top:6px}
.ctl{display:flex;align-items:center;gap:12px}
.legend{display:flex;align-items:center;gap:14px;padding-left:22px;flex-wrap:nowrap;white-space:nowrap}
.tray{display:flex;gap:5px;padding:5px;border-radius:999px;background:rgba(5,9,8,.75);box-shadow:inset 0 2px 6px rgba(0,0,0,.8)}
.tray i{width:26px;height:26px;border-radius:50%;background:var(--c);border:2px solid #0A1222;box-shadow:0 0 0 1px rgba(255,255,255,.25),0 0 10px -2px var(--c),inset 0 2px 2px rgba(255,255,255,.5)}
.legend .w{font-size:var(--fs-s);color:var(--drift)}
.legend .eg{flex:none;display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:50%;background:#90E199;color:var(--dk);
  font:700 22px/1 var(--num);border:2px solid #0A1222;box-shadow:0 0 12px -2px #90E199}
.legend .wide{display:none;margin-left:12px;padding-left:16px;border-left:2px solid rgba(221,196,165,.3)}
@media (min-width:1600px){ .legend .wide{display:inline} }
.lanes{position:relative;isolation:isolate;z-index:0;display:flex;flex-direction:column;min-height:0;border-radius:12px;overflow:clip;
  background:linear-gradient(180deg,#0C1411,#0F1815);box-shadow:inset 0 4px 14px rgba(0,0,0,.75), inset 0 -1px 0 rgba(245,241,234,.06)}
.lane{flex:1 1 0;min-height:0;--px0:30px;--colw:calc((100% - 60px) / 16);display:grid;grid-template-columns:var(--hw) minmax(0,1fr) 16px var(--cw);align-items:stretch;position:relative}
.lane + .lane{border-top:2px solid rgba(245,241,234,.30)}
.lane:nth-child(odd) .tr{background:rgba(47,90,67,.16)}
.lane:nth-child(even) .tr{background:rgba(44,74,94,.13)}
.lh{display:flex;align-items:center;gap:8px;padding:0 8px 0 10px}
.ln{flex:none;width:22px;font:700 30px/1 var(--num);font-variant-numeric:tabular-nums;color:transparent;-webkit-text-stroke:1.5px rgba(245,241,234,.8);text-align:center}
.sign{flex:1;min-width:0;display:flex;align-items:center;justify-content:center;text-align:center;min-height:44px;padding:3px 4px;border-radius:8px;
  background:var(--ever);color:#FFFFFF;font:700 var(--fs-s)/1 var(--sans);
  box-shadow:inset 0 0 0 2px var(--ever), inset 0 0 0 4px #F5F1EA, 0 4px 8px -3px rgba(0,0,0,.8)}
.tr{position:relative;min-width:0;
  background-image:linear-gradient(90deg, rgba(245,241,234,.08) 0 1px, transparent 1px) !important;
  background-size:var(--colw) 100% !important;background-position:var(--px0) 0 !important;background-repeat:repeat-x !important}
.lane:nth-child(odd) .tr{background-color:rgba(47,90,67,.17)} .lane:nth-child(even) .tr{background-color:rgba(44,74,94,.15)}
.cl{position:absolute;left:0;right:0;top:var(--spine,50%);height:0;border-top:3px dashed rgba(201,176,138,.30);
  clip-path:inset(0 100% 0 0);animation:lay .9s ease-out forwards;animation-delay:calc(var(--li) * 60ms)}
@keyframes lay{to{clip-path:inset(0 0 0 0)}}
.lane-note{position:absolute;left:var(--px0);top:var(--spine,50%);translate:0 -50%;color:var(--drift);font:italic 600 var(--fs)/1 var(--serif)}
.fin{background:conic-gradient(#F5F1EA 25%, #121A17 0 50%, #F5F1EA 0 75%, #121A17 0) 0 0/16px 16px;opacity:.85;box-shadow:0 0 10px rgba(245,241,234,.25)}
.cap{display:flex;align-items:center;padding:0 8px}
.pill{flex:1;min-width:0;display:flex;align-items:center;justify-content:space-between;gap:6px;height:var(--pillh);padding:0 12px 0 16px;border-radius:999px;position:relative;
  background:linear-gradient(180deg,#4A5157,#2A2F33 55%,#1F2427);border:2px solid #050807;
  box-shadow:0 0 0 1px rgba(221,196,165,.5),0 0 16px -6px rgba(221,196,165,.6),0 8px 14px -8px rgba(0,0,0,.9),inset 0 1px 0 rgba(255,255,255,.28)}
.pill::before{content:"";position:absolute;left:12%;right:12%;top:3px;height:38%;border-radius:999px;background:linear-gradient(180deg,rgba(255,255,255,.15),transparent);pointer-events:none}
.pill .lb{display:flex;flex-direction:column;justify-content:center;line-height:1;font-size:var(--fs-s);color:var(--sand);white-space:nowrap}
.pill .lb b{color:var(--ink);font-weight:700}
.pill.life{background:linear-gradient(180deg,#3E5A4C,#22352C 55%,#1A2922)}
.clk{display:block;height:var(--clockh);width:auto;overflow:visible}
.pill .clk{flex:none;margin-left:auto}
.clk .off{fill:rgba(245,241,234,.07)} .clk .on{fill:#FBF6EC;filter:drop-shadow(0 0 3px rgba(251,246,236,.7))}
.axis{display:grid;grid-template-columns:var(--hw) minmax(0,1fr) 16px var(--cw);align-items:start;min-height:36px}
.axis .yrs{position:relative;height:36px}
.axis .yr{position:absolute;top:0;translate:-50% 0;font:700 22px/1 var(--num);color:var(--drift);padding-top:12px;font-variant-numeric:tabular-nums;white-space:nowrap}
.axis .yr::before{content:"";position:absolute;left:50%;top:0;width:3px;height:8px;background:var(--wood);translate:-50% 0}
.axis .aside{display:flex;gap:8px;padding:12px 8px 0 10px;font:600 22px/1 var(--sans);color:var(--sand);white-space:nowrap}
.axis .aside::before{content:"";flex:none;width:22px}
.axis .aside span{flex:1;text-align:center}
.axis .bt{display:flex;justify-content:center;padding:12px 8px 0;font:600 22px/1 var(--sans);color:var(--sand);white-space:nowrap}

/* the dots: one finish each, the heat by z, the size by runners beaten, the percent beaten written on it */
.dot{position:absolute;height:56px;padding:0;margin:0;border:0;background:transparent;cursor:pointer;display:flex;align-items:center;justify-content:center;z-index:1;pointer-events:none}
.dot .d{pointer-events:auto;position:relative}
.dot .d::after{content:"";position:absolute;left:50%;top:50%;width:max(100%, 56px);height:max(100%, 56px);translate:-50% -50%;border-radius:50%}
.dot .d{display:flex;align-items:center;justify-content:center;border-radius:50%;background:radial-gradient(circle at 38% 30%, rgba(255,255,255,.55), transparent 42%), var(--c);
  color:#0A1222;font:700 22px/1 var(--num);font-variant-numeric:tabular-nums;border:2px solid #0A1222;
  box-shadow:0 0 0 1px rgba(255,255,255,.3), 0 0 16px -2px var(--c), 0 0 30px -10px var(--c), 0 4px 6px rgba(0,0,0,.6);
  clip-path:circle(0% at 50% 50%);animation:pop .55s cubic-bezier(.2,.8,.3,1) forwards;animation-delay:var(--dl)}
.dot.big .d{font-size:24px}
@keyframes pop{to{clip-path:circle(150% at 50% 50%)}}
.dot.best .d{box-shadow:0 0 0 3px #0A1222, 0 0 0 6px var(--sand), 0 0 22px 0 rgba(221,196,165,.6), 0 4px 6px rgba(0,0,0,.6)}
/* a short screen: the best's ring drawn inside a slightly larger dot, so it needs no room around it */
@media (max-height:899px){
  .dot.best .d{box-shadow:inset 0 0 0 3px var(--sand), inset 0 0 0 4px #0A1222, 0 0 0 1px rgba(255,255,255,.3), 0 0 22px 0 rgba(221,196,165,.6), 0 4px 6px rgba(0,0,0,.6)}
  .ttl small{font-size:22px;margin-top:2px}
  .tray i{width:22px;height:22px} .legend .eg{width:36px;height:36px}
  .axis{min-height:32px} .axis .yrs{height:32px} .axis .yr{padding-top:10px} .axis .yr::before{height:6px}
  .axis .aside,.axis .bt{padding-top:10px}
  .sign{font-size:22px;line-height:1;padding:2px 4px}
}
.dot.sel .d{box-shadow:0 0 0 3px #0A1222, 0 0 0 7px #FFFFFF, 0 0 26px 2px rgba(255,255,255,.7)}
.dot:hover{z-index:80 !important}
.tip{position:fixed;z-index:30;pointer-events:none;padding:10px 16px;border-radius:12px;max-width:520px;font-size:var(--fs-s);line-height:1.25;
  background:rgba(12,20,17,.97);border:1px solid rgba(221,196,165,.6);box-shadow:0 12px 24px rgba(0,0,0,.6);display:none}
.tip b{display:block;font:700 var(--fs)/1.15 var(--serif)}

/* the overlays: the race plate (a bib) and the table twin, over the lanes */
.race > *{grid-column:1}
.race > .head{grid-row:1}.race > .legend{grid-row:2}.race > .lanes{grid-row:3}.race > .axis{grid-row:4}
.ov{grid-row:2 / 5;grid-column:1;z-index:10;display:none;align-items:stretch;justify-content:center;min-height:0;border-radius:12px;
  background:rgba(8,13,11,.78);backdrop-filter:blur(3px);padding:10px}
.ov.open{display:flex}
.plate{position:relative;width:100%;display:grid;grid-template-rows:auto minmax(0,1fr) auto;border-radius:14px;color:#13201A;
  background:linear-gradient(180deg,#F4ECDF,#E6D8C2);box-shadow:0 0 0 3px #0B120F,0 30px 60px -10px rgba(0,0,0,.85), inset 0 -3px 0 rgba(0,0,0,.1);
  clip-path:inset(0 0 100% 0 round 14px);animation:unroll .45s ease-out forwards}
@keyframes unroll{to{clip-path:inset(0 0 0 0 round 14px)}}
.plate .pin{width:16px;height:16px;z-index:3}
.plate .pin.a{left:14px;top:auto;bottom:auto}
.p-top{display:flex;align-items:center;gap:16px;padding:12px 22px 12px 44px;background:linear-gradient(180deg,var(--ever2),var(--ever));color:var(--ink);border-radius:14px 14px 0 0;
  border-bottom:4px solid #0B120F;position:relative}
.p-top h2{margin:0;flex:1;min-width:0;font:700 clamp(34px, 4.2vh, 46px)/1.1 var(--serif)}
.p-top .dist{flex:none;padding:6px 16px;border-radius:8px;background:#0B120F;color:#FFFFFF;font:700 var(--fs)/1 var(--sans);box-shadow:inset 0 0 0 2px #F5F1EA}
.tape{position:absolute;left:0;right:0;bottom:-14px;height:10px;background:repeating-linear-gradient(90deg,#F5F1EA 0 18px,var(--link) 18px 36px);opacity:.9}
.p-body{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:clamp(18px,3vw,48px);padding:clamp(24px,4vh,56px) clamp(28px,3vw,56px) 10px;min-height:0;align-items:center}
.clockwell{border-radius:14px;padding:clamp(14px,3vh,34px) 22px clamp(12px,2.4vh,28px);background:linear-gradient(180deg,#0C1210,#18211E);box-shadow:inset 0 4px 14px rgba(0,0,0,.9),0 0 0 3px #3A3F44,0 0 0 5px #0B120F;
  display:flex;flex-direction:column;align-items:center;gap:10px}
.clockwell .clk{height:clamp(90px, 26vh, 290px);max-width:100%}
.clockwell .clk .on{fill:#FFF8EA;filter:drop-shadow(0 0 6px rgba(255,248,234,.8))}
.clockwell .lbl{color:var(--sand);font-size:var(--fs-s)}
.clockwell .mat{width:100%;height:16px;border-radius:4px;background:repeating-linear-gradient(90deg,#2A3030 0 10px,#3A4242 10px 12px);box-shadow:inset 0 2px 3px rgba(0,0,0,.8)}
.pf{display:flex;flex-direction:column;gap:clamp(12px,2.2vh,26px);min-width:0}
.fbar{position:relative;height:clamp(30px,4vh,44px);border-radius:999px;background:#2A3030;box-shadow:inset 0 3px 6px rgba(0,0,0,.8),0 0 0 2px #0B120F;overflow:hidden}
.fbar i{position:absolute;left:0;top:0;bottom:0;width:var(--w);background:linear-gradient(180deg,rgba(255,255,255,.45),transparent 60%),var(--c);border-right:4px solid #0A1222;clip-path:inset(0 100% 0 0);animation:lay .8s .2s ease-out forwards}
.fbar b{position:absolute;right:12px;top:50%;translate:0 -50%;font:700 22px/1 var(--sans);color:#F5F1EA}
.fbar-k{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 16px;white-space:nowrap;font:600 var(--fs)/1.1 var(--sans);color:#33423A}
.beat{align-self:flex-start;padding:10px 24px;border-radius:999px;background:var(--c);color:#0A1222;font:700 clamp(40px, 5.2vh, 60px)/1.05 var(--num);
  border:2px solid #0A1222;box-shadow:0 0 0 2px rgba(10,18,34,.25),0 6px 12px -6px rgba(0,0,0,.6),inset 0 2px 0 rgba(255,255,255,.55)}
.pf .row{font:700 clamp(28px, 3.4vh, 38px)/1.2 var(--sans);color:#13201A}
.pf .row span{display:block;font:600 var(--fs)/1.25 var(--sans);color:#33423A}
.p-foot{display:flex;gap:12px;justify-content:flex-end;padding:10px 22px 16px}
.plate .btn{color:var(--ink)}
/* the table twin */
.tbl{width:100%;display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:10px;padding:14px 18px;border-radius:14px;
  background:linear-gradient(180deg,#1C2925,#121B18);box-shadow:0 0 0 1px rgba(221,196,165,.35),0 24px 50px rgba(0,0,0,.8);
  clip-path:inset(0 0 100% 0 round 14px);animation:unroll .4s ease-out forwards}
.tbl h2{margin:0;font:700 calc(var(--fs) + 8px)/1.1 var(--serif)}
.tbl h2 span{font:600 var(--fs-s)/1 var(--sans);color:var(--sand);margin-left:12px}
.tbl table{width:100%;border-collapse:separate;border-spacing:0 4px;table-layout:fixed;font-size:var(--fs)}
.tbl th{text-align:left;color:var(--sand);font-weight:700;padding:4px 8px;white-space:nowrap}
.tbl td{padding:7px 8px;background:rgba(6,10,9,.5);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tbl td.h{color:#0A1222;font-weight:700;text-align:center}
.tbl .num{font-family:var(--num);font-variant-numeric:tabular-nums}
.tbl .tf{display:flex;align-items:center;gap:12px}
.tbl .tf .pg{flex:1;color:var(--sand);font-size:var(--fs-s)}
/* the story, over the whole page */
.sov{position:fixed;inset:0;z-index:40;display:none;align-items:center;justify-content:center;background:rgba(10,15,13,.97);padding:var(--gap)}
.sov.open{display:flex}
.sbox{width:100%;height:100%;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:var(--gap);
  clip-path:inset(0 0 100% 0 round 16px);animation:unroll .45s ease-out forwards}
.sbox .photo{height:100%}
.sbox .glass{background-color:#141D1A}
.stext{justify-content:center}
@media (min-height:900px){ .stext p{font-size:32px !important} .stext blockquote{font-size:36px !important} .stext h2{font-size:60px !important} }
.sbox .vs{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}
.stext{display:flex;flex-direction:column;gap:16px;min-height:0}
.stext h2{margin:0;font:700 calc(var(--title) - 4px)/1.05 var(--serif)}
.stext p{margin:0;font-size:calc(var(--fs) + 4px);line-height:1.4}
.stext blockquote{margin:0;padding:14px 20px;border-left:6px solid var(--sand);font:italic 600 calc(var(--fs) + 6px)/1.35 var(--serif);color:var(--drift)}
.stext .src{font-size:var(--fs-s);color:var(--sand)}
.sleft{display:grid;grid-template-rows:minmax(0,1fr) auto;min-height:0}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none !important;transition:none !important}
  .dot .d,.cl,.plate,.tbl,.sbox{clip-path:none !important}
}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
</style>
</head>
<body>
<main class="page">
  <section class="glass who" aria-label="Bob Payne">
    <div class="photo"><img src="@@PHOTO@@" alt="Bob Payne carrying the Olympic torch, 1984"><span class="ph-cap">Olympic torch, 1984</span>
      <div class="bib" role="img" aria-label="@@N_FINISHES@@ race finishes in the results books, @@YEARS@@">
        <span class="strip">Finishes</span><span class="big">@@N_FINISHES@@</span>
        <i class="pin a"></i><i class="pin b"></i><i class="pin c"></i><i class="pin d"></i></div></div>
    <div class="band">
      <div><h1 class="nm">Bob Payne</h1><span class="cls">Class of <b>@@CLASS@@</b>, the founder</span></div>
    </div>
    <ul class="crests" aria-label="Badges">@@CRESTS@@</ul>
    <div class="well story">
      <div class="tt"><b>@@STORY_TITLE@@</b></div>
      <button class="btn" id="storyBtn" type="button">The story</button>
    </div>
    <div class="facts">
      <div class="well fact"><span class="k">Hometown</span><span class="v">@@HOMETOWN@@</span></div>
      <div class="well fact"><span class="k">School</span><span class="v">@@SCHOOL@@</span></div>
    </div>
  </section>

  <section class="glass race" aria-label="Races by distance">
    <div class="head">
      <h2 class="ttl">Races by distance<small>@@AGES_CAP@@. Tap a dot for the race.</small></h2>
      <div class="ctl">
        <div class="seg" role="group" aria-label="Best time shown at the right">
          <button class="btn" type="button" data-mode="since" aria-pressed="true">Since age 60</button>
          <button class="btn" type="button" data-mode="life" aria-pressed="false">Lifetime</button>
        </div>
        <button class="btn" id="tableBtn" type="button" aria-haspopup="dialog">Table</button>
      </div>
    </div>
    <div class="legend" aria-label="How to read the dots">
      <span class="w">Further back</span>
      <span class="tray" aria-hidden="true" id="tray"></span>
      <span class="w">Far ahead</span>
      <span class="eg" aria-hidden="true">96</span><span class="w">percent he beat</span>
      <span class="w wide">Bigger dot, more runners beaten</span>
    </div>
    <div class="lanes" id="lanes">@@LANES@@</div>
    <div class="axis" aria-hidden="true">
      <span class="aside" title="Printed times that do not fit the race are left off the lanes and the bests"><span>@@SETASIDE@@ set aside</span></span>
      <div class="yrs" id="yrs"></div><span></span><span class="bt" id="btLabel">Best since 60</span>
    </div>
    <div class="ov" id="plateOv" role="dialog" aria-modal="true" aria-labelledby="pTitle"></div>
    <div class="ov" id="tableOv" role="dialog" aria-modal="true" aria-labelledby="tTitle"></div>
  </section>
</main>
<div class="sov" id="storyOv" role="dialog" aria-modal="true" aria-labelledby="sTitle"></div>
<div class="tip" id="tip" role="tooltip"></div>
<script>
const D = @@DATA@@;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = n => Number(n).toLocaleString("en-US");
const laneLabel = Object.fromEntries(D.lanes.map(l => [l.key, l.label]));

/* a seven-segment race clock, drawn in SVG */
const SEG = {a:[[10,6],[46,6]], g:[[10,50],[46,50]], d:[[10,94],[46,94]]};
const VSEG = {f:[6,8,48], b:[50,8,48], e:[6,52,92], c:[50,52,92]};
const DIG = {"0":"abcdef","1":"bc","2":"abged","3":"abgcd","4":"fgbc","5":"afgcd","6":"afgedc","7":"abc","8":"abcdefg","9":"abcdfg"};
function hseg(x1, x2, y){const t=5;return `${x1},${y} ${x1+t},${y-t} ${x2-t},${y-t} ${x2},${y} ${x2-t},${y+t} ${x1+t},${y+t}`;}
function vseg(x, y1, y2){const t=5;return `${x},${y1} ${x+t},${y1+t} ${x+t},${y2-t} ${x},${y2} ${x-t},${y2-t} ${x-t},${y1+t}`;}
function clockSVG(str, label, face){
  let x = 0, parts = [];
  if (face && face.length > str.length) str = face.slice(0, face.length - str.length).replace(/8/g, "~").replace(/:/g, "!") + str;
  for (const ch of str){
    if (ch === ":" || ch === "!"){ const k = ch === ":" ? "on" : "off";
      parts.push(`<g transform="translate(${x} 0)"><rect class="${k}" x="3" y="28" width="9" height="9" rx="1.5"/><rect class="${k}" x="3" y="64" width="9" height="9" rx="1.5"/></g>`); x += 16; continue; }
    const on = DIG[ch] || "";
    let g = `<g transform="translate(${x} 0) skewX(-6)">`;
    for (const k of "agd") g += `<polygon class="${on.includes(k)?"on":"off"}" points="${hseg(SEG[k][0][0], SEG[k][1][0], SEG[k][0][1])}"/>`;
    for (const k of "fbec") g += `<polygon class="${on.includes(k)?"on":"off"}" points="${vseg(...VSEG[k])}"/>`;
    parts.push(g + "</g>"); x += 62;
  }
  return `<svg class="clk" viewBox="-4 0 ${x + 4} 100" role="img" aria-label="${esc(label || str)}">${parts.join("")}</svg>`;
}

/* the heat key */
$("#tray").innerHTML = D.heat.map(c => `<i style="--c:${c}"></i>`).join("");

/* the best capsules */
let mode = "since";
function drawCaps(){
  for (const L of D.lanes){
    const el = document.querySelector(`.cap[data-lane="${CSS.escape(L.key)}"]`);
    const c = (mode === "since" ? (L.since || L.life) : (L.life || L.since));
    if (!c){ el.innerHTML = ""; continue; }
    const isLife = c === L.life;
    el.innerHTML = `<div class="pill ${isLife ? "life" : ""}" role="img" aria-label="${esc(L.label + ", " + c.aria)}"><span class="lb"><b>${esc(c.l1)}</b>${esc(c.l2)}</span>${clockSVG(c.time, c.time, "8:88:88")}</div>`;
  }
  $("#btLabel").textContent = mode === "since" ? "Best since 60" : "Lifetime record";
  document.querySelectorAll(".seg .btn").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
}
document.querySelectorAll(".seg .btn").forEach(b => b.addEventListener("click", () => { mode = b.dataset.mode; drawCaps(); }));
drawCaps();

/* the year axis: the ticks sit on the same x mapping as the dots (G.px0 + fraction of the span times the plotting width) */
const span = D.y1 - D.y0;
const xf = (y, doy) => (y - D.y0 + (doy - 0.5) / 366) / span;
const G = {px0: 30, pw: 600};
function drawAxis(){
  const yrs = $("#yrs"), colw = G.pw / span;
  yrs.innerHTML = `<span class="yr" style="visibility:hidden">2000</span>`;
  const lw = yrs.firstChild.getBoundingClientRect().width, every = colw >= lw + 12 ? 1 : 2;
  let h = "";
  for (let y = D.y0; y < D.y1; y++){ if ((y - D.y0) % every) continue; h += `<span class="yr" style="left:${(G.px0 + (y - D.y0 + 0.5) * colw).toFixed(1)}px">${y}</span>`; }
  yrs.innerHTML = h;
}

/* the dots: a beeswarm in each lane. Every dot keeps its date on x and takes the free spot nearest the lane's spine,
   up or down, with a clear gap to every other dot (and room for the ring on a lane's best). */
const GAP = 3;
const SHORT = () => innerHeight < 900, INSET = () => SHORT() ? 5 : 8;
let HALO = 7;
function items(dots, rmin, rmax){
  const colw = G.pw / span;
  /* the best of a lane wears a ring: outside the dot on a tall screen (room kept around it), inside a dot 3 px larger on a short one */
  return dots.map(d => ({d, r: rmin + (rmax - rmin) * Math.sqrt(d.beat / D.maxBeat) + (d.best && SHORT() ? 3 : 0), h: d.best && !SHORT() ? HALO : 0,
                         x0: G.px0 + xf(d.year, d.doy) * G.pw, lo: G.px0 + (d.year - D.y0 + 0.08) * colw, hi: G.px0 + (d.year - D.y0 + 0.92) * colw}))
             .sort((a, b) => a.x0 - b.x0);
}
function spots(placed, it, x){
  const near = placed.filter(p => Math.abs(p.x - x) < p.r + it.r + GAP + p.h + it.h);
  const cands = [0];
  for (const p of near){ const R = p.r + it.r + GAP + p.h + it.h, dy = Math.sqrt(Math.max(0, R * R - (p.x - x) ** 2)) + 0.01;
    cands.push(p.y + dy, p.y - dy); }
  return cands.filter(y => near.every(p => Math.hypot(p.x - x, p.y - y) >= p.r + it.r + GAP + p.h + it.h - 0.001));
}
function box(placed){
  return {placed, top: Math.min(0, ...placed.map(p => p.y - p.r - p.h)), bot: Math.max(0, ...placed.map(p => p.y + p.r + p.h))};
}
/* the swarm on a big screen: every dot stays inside its own year column and takes the free spot nearest the spine */
function swarm(dots, rmin, rmax){
  const placed = []; let up = 0, dn = 0;
  for (const it of items(dots, rmin, rmax)){
    const xs = [it.x0]; for (let k = 1; k <= 4; k++) xs.push(it.x0 - k * (it.x0 - it.lo) / 4, it.x0 + k * (it.hi - it.x0) / 4);
    let best = null;
    for (const x of xs) for (const y of spots(placed, it, x)){
      const ext = y < 0 ? Math.max(up, -y + it.r + it.h) + dn : Math.max(dn, y + it.r + it.h) + up;
      const c = Math.abs(y) + ext * 0.25 + Math.abs(x - it.x0) * 0.05;
      if (!best || c < best.c) best = {x, y, c};
    }
    it.x = best.x; it.y = best.y;
    if (it.y < 0) up = Math.max(up, -it.y + it.r + it.h); else dn = Math.max(dn, it.y + it.r + it.h);
    placed.push(it);
  }
  return box(placed);
}
/* the swarm in a lane of fixed height (a small screen): a dot keeps its date if it can, and otherwise takes the nearest
   free spot sideways, inside its year column first, never more than two years away */
function swarmIn(dots, rmin, rmax, half, cap){
  const placed = [], colw = G.pw / span;
  for (const it of items(dots, rmin, rmax)){
    let best = null;
    const reach = Math.ceil(cap * colw + (it.hi - it.lo) / 2);
    for (let k = 0; k <= reach; k += 2){
      for (const x of (k ? [it.x0 - k, it.x0 + k] : [it.x0])){
        if (x < G.px0 || x > G.px0 + G.pw) continue;
        const out = Math.max(0, it.lo - x, x - it.hi);           /* how far outside its own year */
        if (out > cap * colw) continue;
        for (const y of spots(placed, it, x)){ if (Math.abs(y) + it.r + it.h > half) continue;
          const c = out * 2 + k * 0.05 + Math.abs(y) * 0.1; if (!best || c < best.c) best = {x, y, c}; }
      }
    }
    if (!best) return null;
    it.x = best.x; it.y = best.y; placed.push(it);
  }
  return box(placed);
}
function leastHalf(ds, rmin, rmax, lo, cap){
  if (!ds.length) return 0;
  let a = lo, b = 160;
  if (!swarmIn(ds, rmin, rmax, b, cap)) return 999;
  while (b - a > 0.5){ const m = (a + b) / 2; if (swarmIn(ds, rmin, rmax, m, cap)) b = m; else a = m; }
  return Math.ceil(b);
}

/* the lanes take the height their swarm needs (never under 56 px, never tighter than the sign and the clock),
   and the spare height is shared out, half evenly and half by load, so the board fills with no dead band */
function layout(){
  const root = getComputedStyle(document.documentElement);
  const rBase = parseFloat(root.getPropertyValue("--rdot")), pillH = parseFloat(root.getPropertyValue("--pillh"));
  const lanesEl = $("#lanes"), laneEls = [...lanesEl.querySelectorAll(".lane")], ins = INSET();
  HALO = SHORT() ? 3 : 7;
  laneEls.forEach(l => l.style.flex = "");
  const total = lanesEl.clientHeight, W = laneEls[0].querySelector(".tr").clientWidth;
  const bd = i => (i ? 2 : 0);
  const floor = laneEls.map((l, i) => Math.max(56, l.querySelector(".sign").offsetHeight + 8 + bd(i), pillH + 6 + bd(i)));
  const laneDots = laneEls.map(l => D.dots.filter(d => d.lane === l.dataset.lane));
  let pick = null;
  for (let rmin = rBase; rmin >= 15; rmin -= 0.5){
    const rmax = rmin * 1.2;
    G.px0 = Math.ceil(rmax + HALO + 2); G.pw = W - 2 * G.px0;
    const sw = laneDots.map(ds => swarm(ds, rmin, rmax));
    const need = sw.map((s, i) => Math.max(floor[i], s.bot - s.top + 2 * ins + bd(i)));
    pick = {rmin, rmax, sw, need, px0: G.px0, pw: G.pw, mode: "year"};
    if (need.reduce((a, b) => a + b, 0) <= total) break;
  }
  let hs;
  const sumNeed = pick.need.reduce((a, b) => a + b, 0);
  if (sumNeed <= total){
    const spare = total - sumNeed;
    hs = pick.need.map(n => n + spare * 0.5 / laneEls.length + spare * 0.5 * n / sumNeed);
  } else {
    /* too tight for every dot in its own year (a short screen): each lane gets the least height its swarm can live in
       with dots sliding sideways only as far as they must, the dots' size range narrows if it has to, and the spare
       height is shared out as above */
    /* the smallest sideways slide that fits wins, tried first with the full size range, then narrower */
    let got = null;
    search: for (const ratio of [1.2, 1.1, 1.0]) for (const cap of [0, 0.25, 0.5, 0.75, 1, 1.5, 2, 2.5, 3]){
      const rmin = 15, rmax = rmin * ratio;
      G.px0 = Math.ceil(rmax + HALO + 2); G.pw = W - 2 * G.px0;
      const halfs = laneDots.map(ds => leastHalf(ds, rmin, rmax, rmax + HALO, cap));
      const need = halfs.map((hf, i) => Math.max(floor[i], hf ? 2 * hf + 2 * ins + bd(i) : 0));
      got = {rmin, rmax, ratio, need, halfs, cap, px0: G.px0, pw: G.pw};
      if (need.reduce((x, y) => x + y, 0) <= total) break search;
    }
    G.px0 = got.px0; G.pw = got.pw;
    const sumN = got.need.reduce((x, y) => x + y, 0), spare = Math.max(0, total - sumN);
    hs = got.need.map(n => n + spare * 0.5 / laneEls.length + spare * 0.5 * n / sumN);
    const sw = laneDots.map((ds, i) => swarmIn(ds, got.rmin, got.rmax, Math.max(got.halfs[i], (Math.floor(hs[i]) - bd(i)) / 2 - ins), got.cap) || box([]));
    pick = {...pick, rmin: got.rmin, rmax: got.rmax, need: got.need, sw, px0: G.px0, pw: G.pw, mode: "slid " + got.cap + " ratio " + got.ratio};
  }
  window.__fit = {rmin: pick.rmin, mode: pick.mode, need: pick.need.map(Math.round), total, hs: hs.map(Math.round)};
  let acc = 0;
  laneEls.forEach((l, i) => { const h = Math.round(acc + hs[i]) - Math.round(acc); acc += hs[i]; l.style.flex = `0 0 ${h}px`; });
  drawAxis();
  laneEls.forEach((lane, li) => {
    const tr = lane.querySelector(".tr"); tr.querySelectorAll(".dot").forEach(e => e.remove());
    tr.style.setProperty("--px0", G.px0 + "px"); tr.style.setProperty("--colw", (G.pw / span) + "px");
    const H = tr.clientHeight, s = pick.sw[li];
    const spine = (H - (s.bot - s.top)) / 2 - s.top;     /* the swarm's box centred: the same inset above and below */
    tr.style.setProperty("--spine", spine.toFixed(1) + "px");
    for (const it of s.placed){
      const d = it.d, r = it.r, x = it.x, y = spine + it.y, bw = Math.max(r, 20);
      const b = document.createElement("button");
      b.type = "button"; b.className = "dot" + (d.best ? " best" : "") + (r > 23 ? " big" : "");
      b.dataset.i = d.i;
      b.style.cssText = `z-index:${d.best ? 70 : Math.round(60 - r)};left:${(x - bw).toFixed(1)}px;top:${(y - 28).toFixed(1)}px;width:${(2 * bw).toFixed(1)}px;--c:${D.heat[d.heat]};--dl:${(250 + xf(d.year, d.doy) * 900 + (+lane.style.getPropertyValue("--li")) * 40).toFixed(0)}ms`;
      b.setAttribute("aria-label", `${laneLabel[d.lane]}, ${d.year}, ${d.race}, ${d.time}, beat ${fmt(d.beat)} of ${fmt(d.field)}`);
      b.innerHTML = `<span class="d" style="width:${(2 * r).toFixed(1)}px;height:${(2 * r).toFixed(1)}px">${d.pct}</span>`;
      b.addEventListener("click", () => openPlate(d.i));
      b.addEventListener("mouseenter", e => showTip(e, d)); b.addEventListener("mousemove", moveTip); b.addEventListener("mouseleave", hideTip);
      b.addEventListener("focus", e => showTip(e, d)); b.addEventListener("blur", hideTip);
      tr.appendChild(b);
    }
  });
}
const tip = $("#tip");
function showTip(e, d){ tip.innerHTML = `<b>${esc(d.race)}</b>${d.year}, ${esc(d.time)}. Beat ${fmt(d.beat)} of ${fmt(d.field)}`; tip.style.display = "block"; moveTip(e); }
function moveTip(e){ const r = e.target.getBoundingClientRect(); const x = e.clientX || r.left + r.width / 2, y = e.clientY || r.top;
  const w = tip.offsetWidth, h = tip.offsetHeight; tip.style.left = Math.min(innerWidth - w - 12, Math.max(12, x - w / 2)) + "px"; tip.style.top = Math.max(12, y - h - 24) + "px"; }
function hideTip(){ tip.style.display = "none"; }

/* the race plate */
let cur = null;
function openPlate(i){
  hideTip();
  const d = D.dots.find(x => x.i === i); cur = d;
  const same = D.dots.filter(x => x.lane === d.lane), k = same.indexOf(d);
  document.querySelectorAll(".dot.sel").forEach(e => e.classList.remove("sel"));
  const btn = document.querySelector(`.dot[data-i="${i}"]`); if (btn) btn.classList.add("sel");
  const ov = $("#plateOv");
  ov.innerHTML = `<article class="plate" style="--c:${D.heat[d.heat]}">
    <i class="pin a" style="left:14px;top:14px"></i><i class="pin b" style="right:14px;top:14px"></i><i class="pin c" style="left:14px;bottom:14px"></i><i class="pin d" style="right:14px;bottom:14px"></i>
    <header class="p-top"><h2 id="pTitle">${esc(d.race)}</h2><span class="dist">${esc(laneLabel[d.lane])}</span><span class="tape" aria-hidden="true"></span></header>
    <div class="p-body">
      <div class="clockwell"><span class="lbl">Finish time</span>${clockSVG(d.time, "finish time " + d.time)}<span class="mat" aria-hidden="true"></span></div>
      <div class="pf">
        <span class="beat">Beat ${fmt(d.beat)} of ${fmt(d.field)}</span>
        <div class="fbar" role="img" aria-label="ahead of ${d.pct} percent of the field" style="--w:${d.pct}%"><i></i></div>
        <div class="fbar-k"><span>Runners he beat, ${d.pct} percent</span>${d.best ? "<span>His best in this lane</span>" : ""}</div>
        <div class="row">${d.ag ? esc(d.ag) : "Not printed"}<span>Age group place</span></div>
        <div class="row">${esc(d.date || d.year)}${d.town ? ", " + esc(d.town) : ""}<span>${d.age ? "Age " + d.age : "Race day"}</span></div>
      </div>
    </div>
    <footer class="p-foot">
      <button class="btn" type="button" id="pPrev" ${k ? "" : "disabled"}>Earlier race</button>
      <button class="btn" type="button" id="pNext" ${k < same.length - 1 ? "" : "disabled"}>Later race</button>
      <button class="btn" type="button" id="pClose">Close</button>
    </footer></article>`;
  ov.classList.add("open");
  $("#pPrev").onclick = () => k && openPlate(same[k - 1].i);
  $("#pNext").onclick = () => k < same.length - 1 && openPlate(same[k + 1].i);
  $("#pClose").onclick = closePlate;
  $("#pClose").focus();
}
function closePlate(){ $("#plateOv").classList.remove("open"); document.querySelectorAll(".dot.sel").forEach(e => e.classList.remove("sel"));
  if (cur){ const b = document.querySelector(`.dot[data-i="${cur.i}"]`); b && b.focus(); } }

/* the table twin, paged to fit */
let page = 0;
function openTable(){ page = 0; $("#tableOv").classList.add("open"); drawTable(); }
function drawTable(){
  const ov = $("#tableOv");
  ov.innerHTML = `<div class="tbl"><h2 id="tTitle">Every finish<span>${D.table.length} finishes. ${D.setAside} printed times set aside</span></h2><div id="tWrap" style="min-height:0;overflow:hidden"></div>
    <div class="tf"><span class="pg" id="tPg"></span><button class="btn" id="tPrev" type="button">Previous page</button><button class="btn" id="tNext" type="button">Next page</button><button class="btn" id="tClose" type="button">Close table</button></div></div>`;
  const wrap = $("#tWrap");
  const render = (rows) => `<table><colgroup><col style="width:8%"><col style="width:14%"><col><col style="width:10%"><col style="width:18%"><col style="width:15%"></colgroup>
    <thead><tr><th scope="col">Year</th><th scope="col">Distance</th><th scope="col">Race</th><th scope="col">Time</th><th scope="col">Beat</th><th scope="col">In his age</th></tr></thead><tbody>` +
    rows.map(r => `<tr><td class="num">${r.year || "Unlisted"}</td><td>${esc(r.lane)}</td><td title="${esc(r.race)}">${esc(r.race)}</td><td class="num">${esc(r.time)}</td>
      <td class="h num" style="background:${D.heat[r.heat]}">${fmt(r.beat)} of ${fmt(r.field)}</td><td>${esc((r.ag || "").replace(/ in his .*/, "")) || "Unlisted"}</td></tr>`).join("") + `</tbody></table>`;
  wrap.innerHTML = render(D.table.slice(0, 2));
  const trs = wrap.querySelectorAll("tbody tr"), th = wrap.querySelector("thead").getBoundingClientRect().height;
  const rowH = trs[1].getBoundingClientRect().top - trs[0].getBoundingClientRect().top;
  const per = Math.max(3, Math.floor((wrap.clientHeight - th - 8) / rowH));
  const pages = Math.ceil(D.table.length / per); page = Math.min(page, pages - 1);
  wrap.innerHTML = render(D.table.slice(page * per, page * per + per));
  $("#tPg").textContent = `Page ${page + 1} of ${pages}`;
  $("#tPrev").disabled = page === 0; $("#tNext").disabled = page >= pages - 1;
  $("#tPrev").onclick = () => { page--; drawTable(); }; $("#tNext").onclick = () => { page++; drawTable(); };
  $("#tClose").onclick = () => { ov.classList.remove("open"); $("#tableBtn").focus(); };
  $("#tClose").focus();
}
$("#tableBtn").addEventListener("click", openTable);

/* the story */
function openStory(){
  const s = D.story, ov = $("#storyOv");
  ov.innerHTML = `<div class="sbox"><div class="glass sleft"><div class="photo"><img id="sImg" src="${D.versions[0].src}" alt="Bob Payne carrying the Olympic torch, 1984"></div>
    <div class="vs" role="group" aria-label="Photo version">${D.versions.map((v, i) => `<button class="btn" type="button" data-v="${i}" aria-pressed="${i === 0}" title="${esc(v.note)}">${esc(v.label)}</button>`).join("")}</div></div>
    <div class="glass stext"><h2 id="sTitle">${esc(s.title)}</h2><p>${esc(s.summary)}</p><blockquote>"${esc(s.quote)}"<br><span class="src">Bob Payne, in Maine Running, October 1984</span></blockquote>
    <span class="src">${esc(s.source)}</span><div><button class="btn" type="button" id="sClose">Close the story</button></div></div></div>`;
  ov.classList.add("open");
  ov.querySelectorAll("[data-v]").forEach(b => b.onclick = () => { $("#sImg").src = D.versions[+b.dataset.v].src;
    ov.querySelectorAll("[data-v]").forEach(x => x.setAttribute("aria-pressed", x === b)); });
  $("#sClose").onclick = () => { ov.classList.remove("open"); $("#storyBtn").focus(); };
  $("#sClose").focus();
}
$("#storyBtn").addEventListener("click", openStory);
document.addEventListener("keydown", e => { if (e.key !== "Escape") return;
  if ($("#storyOv").classList.contains("open")) $("#sClose").click();
  else if ($("#tableOv").classList.contains("open")) $("#tClose").click();
  else if ($("#plateOv").classList.contains("open")) closePlate(); });

(document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(layout);
let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { layout(); if ($("#tableOv").classList.contains("open")) drawTable(); }, 120); });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
