"""Times, direction C: the age-group trophy room, for any inductee (issue #2).

Reads data/variants/times/<page_id>.json (written by mrhof/variant_data.py), data/cards.json (bio, notable facts),
data/photo_versions.json and data/variants/face_boxes.json; invents nothing. Writes build/app/times_C/<page_id>.html,
with resized photo copies in build/app/assets/ named by page_id; Bob Payne's page is also written to
build/variants/times_C.html.

The finishes counted are the ones the times file marks plausible; the rest are named in the header as set aside, with
the file's own reasons. The shelf pages through tabs that have something in them: age-group medals, best finishes
(when there are no medals), best times from the Hall story, and highlights. The lanes along the foot are the Hall
story's best times, each decade of age in the results, and Boston; they page three at a time.

Run: python -X utf8 build/variants/times_C_build.py --pid 157     (one inductee)
     python -X utf8 build/variants/times_C_build.py --all         (all 140)
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
HERE = Path(__file__).resolve().parent
APP = ROOT / "build" / "app"
OUT_DIR = APP / "times_C"
ASSETS = APP / "assets"
BOB = 157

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


def plain(s: str) -> str:
    """The owner's plain-English rule: no ampersands or abbreviations the page prints."""
    s = (s or "").replace("AT&T", "AT and T").replace("&", "and")
    s = re.sub(r"\bvs\.?\s", "against ", s)
    s = re.sub(r"\bvia\b", "by way of", s)
    s = re.sub(r"\be\.g\.,?\s*", "for example ", s)
    s = re.sub(r",?\s*etc\.?", "", s)
    return s


ORDS = {1: "1st", 2: "2nd", 3: "3rd"}


def ordinal(k: int) -> str:
    if k in ORDS:
        return ORDS[k]
    if 10 <= k % 100 <= 20:
        return f"{k}th"
    return f"{k}{({1: 'st', 2: 'nd', 3: 'rd'}).get(k % 10, 'th')}"


SMALL = {"to", "on", "the", "of", "for", "and", "a", "at", "in", "by"}


def clean_race(name: str, town: str | None = None) -> str:
    s = (name or "").strip()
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
    return s.strip(" ,") or (town or "A race")


# ---------- distances: the medal disc's label, and an order for the lanes ----------
PRIORITY = ["Marathon", "Mile", "5K", "10K", "Half marathon", "10 mile", "5 mile", "4 mile", "15K", "2 mile", "8K",
            "3 mile", "1500m", "800m", "880", "3000m", "5000m", "10,000m", "50 mile", "50K"]


def dist_key(d: str) -> str:
    low = (d or "").strip().lower()
    if low in ("1 mile", "mile", "one mile"):
        return "Mile"
    return (d or "").strip()


def dist_rank(d: str) -> int:
    d = dist_key(d)
    return PRIORITY.index(d) if d in PRIORITY else len(PRIORITY)


def lane_dist(d: str) -> str:
    """The short word beside a lane's race clock."""
    low = (d or "").strip().lower()
    return {"half marathon": "Half", "marathon": "Marathon"}.get(low, d)


def disc_label(d: str) -> tuple[str, str]:
    low = (d or "").strip().lower()
    if low == "marathon":
        return "26.2", "miles"
    if low.startswith("half mar"):
        return "13.1", "miles"
    if low in ("mile", "1 mile"):
        return "1", "mile"
    if low == "half mile":
        return "880", "yards"
    m = re.match(r"^([\d.,]+)\s*(k|m|miles?|yards?)?(\b|$)", low)
    if m:
        num, unit = m.group(1).replace(",", ""), m.group(2)
        if unit == "k":
            return num + "K", ""
        if unit == "m":
            return num, "metres"
        if unit and unit.startswith("mile"):
            return num, "mile" if num == "1" else "miles"
        if unit and unit.startswith("yard"):
            return num, "yards"
        if num in ("880", "440", "220", "100"):
            return num, "yards"
        return num, ""
    return "Run", ""


# ---------- crests (the NFL kit's faceted crest, drawn again here: gem, shield, hexagon) ----------
SHAPES = {
    "shield": ([[8, 8], [50, 1], [92, 8], [92, 54], [80, 82], [50, 108], [20, 82], [8, 54]], [50, 50]),
    "hex": ([[50, 1], [96, 28], [96, 82], [50, 109], [4, 82], [4, 28]], [50, 55]),
    "gem": ([[30, 2], [70, 2], [97, 28], [97, 72], [70, 108], [30, 108], [3, 72], [3, 28]], [50, 55]),
}
LIGHT = (-0.55, -0.83)
STAR = ('<path d="M50 14 l9.4 19 21 3-15.2 14.8 3.6 20.9L50 61.8 31.2 71.7l3.6-20.9L19.6 36l21-3z" '
        'fill="var(--h)"/>')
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
    # Olympian: five rings
    "rings": "".join(f'<circle cx="{x}" cy="{y}" r="13" fill="none" stroke="{c}" stroke-width="5"/>'
                     for x, y, c in ((22, 42, "#F5F1EA"), (50, 42, "var(--h)"), (78, 42, "#F5F1EA"),
                                     (36, 58, "var(--h)"), (64, 58, "#F5F1EA"))),
    # record setter: a stopwatch with a bolt
    "record": '<circle cx="50" cy="56" r="28" fill="none" stroke="#F5F1EA" stroke-width="7"/><rect x="43" y="14" '
              'width="14" height="10" rx="3" fill="#F5F1EA"/><path d="M54 34 L38 60 H50 L46 78 L62 52 H50 Z" '
              'fill="var(--h)"/>',
    # course record: a flag on a course line
    "course": '<path d="M30 86 V16" stroke="#F5F1EA" stroke-width="7" stroke-linecap="round"/><path d="M33 18 H74 '
              'L64 32 L74 46 H33 Z" fill="var(--h)"/><path d="M16 86 H84" stroke="#F5F1EA" stroke-width="6" '
              'stroke-linecap="round" stroke-dasharray="8 7"/>',
    # state champion: a pine
    "pine": '<path d="M50 10 L68 36 H59 L74 56 H63 L80 76 H20 L37 56 H26 L41 36 H32 Z" fill="var(--h)"/>'
            '<rect x="45" y="76" width="10" height="14" rx="2" fill="#F5F1EA"/>',
    # New England champion: a lighthouse
    "light": '<path d="M41 30 H59 L65 84 H35 Z" fill="#F5F1EA"/><rect x="38" y="46" width="24" height="8" '
             'fill="var(--h)"/><rect x="36" y="64" width="28" height="8" fill="var(--h)"/><path d="M40 30 L50 16 '
             'L60 30 Z" fill="var(--h)"/><path d="M62 22 L86 14 M62 26 L88 30" stroke="var(--h)" stroke-width="4" '
             'stroke-linecap="round"/>',
    # national champion: a star on a ribbon
    "star": STAR + '<path d="M30 74 L38 90 L44 80 L50 90 L56 80 L62 90 L70 74" fill="none" stroke="#F5F1EA" '
                   'stroke-width="5" stroke-linejoin="round"/>',
    # All-American: a star in a ring
    "allam": '<circle cx="50" cy="46" r="34" fill="none" stroke="#F5F1EA" stroke-width="6"/>' + STAR.replace(
        'M50 14', 'M50 20'),
    # another hall of fame: a column with a laurel
    "hall": '<path d="M24 30 L50 14 L76 30 Z" fill="var(--h)"/><rect x="28" y="34" width="44" height="6" '
            'fill="#F5F1EA"/><rect x="32" y="42" width="8" height="34" fill="#F5F1EA"/><rect x="46" y="42" '
            'width="8" height="34" fill="#F5F1EA"/><rect x="60" y="42" width="8" height="34" fill="#F5F1EA"/>'
            '<rect x="24" y="78" width="52" height="8" rx="2" fill="var(--h)"/>',
    # board: a table of three seats
    "board": '<rect x="20" y="50" width="60" height="10" rx="3" fill="#F5F1EA"/><circle cx="30" cy="34" r="8" '
             'fill="var(--h)"/><circle cx="50" cy="30" r="8" fill="var(--h)"/><circle cx="70" cy="34" r="8" '
             'fill="var(--h)"/><path d="M28 60 V82 M72 60 V82" stroke="#F5F1EA" stroke-width="6" '
             'stroke-linecap="round"/>',
}
HUES = {"gold": "#E9C46A", "amber": "#DDA15E", "pink": "#F28DB2", "lime": "#B5D96A", "sky": "#7CC4EE",
        "green": "#6DC97A", "violet": "#B9A3E8", "cyan": "#67E8F9", "orange": "#F39B44", "teal": "#4FC1B0",
        "magenta": "#E58BD0"}
# badge name: shape, glyph, holo sheen, the ribbon's word
BADGE_LOOK = {"Founder": ("gem", "founder", True, "Founder"),
              "Olympic Torchbearer": ("shield", "torch", True, "Torchbearer"),
              "Olympian": ("gem", "rings", True, "Olympian"),
              "Chair": ("hex", "chair", False, "Chair"),
              "Board": ("hex", "board", False, "Board"),
              "Record Setter": ("shield", "record", False, "Record setter"),
              "Course Record": ("hex", "course", False, "Course record"),
              "National Champion": ("shield", "star", False, "National champion"),
              "All-American": ("shield", "allam", False, "All-American"),
              "New England Champion": ("hex", "light", False, "New England champion"),
              "State Champion": ("hex", "pine", False, "State champion"),
              "Hall of Famer": ("gem", "hall", False, "Hall of Famer")}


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


def crest_html(b: dict) -> str:
    shape, glyph, holo, label = BADGE_LOOK.get(b["name"], ("hex", "star", False, b["name"]))
    hue = HUES.get(b.get("hue"), "#C9B08A")
    why = plain(b.get("why") or b["name"])
    return (f'<div class="crest{" holo" if holo else ""}" tabindex="0" aria-label="{esc(b["name"])}: {esc(why)}">'
            f'<div class="crest-art">{crest(shape, glyph, hue)}</div>'
            f'<div class="ribbon">{esc(label)}</div><div class="tip" role="tooltip">{esc(why[:1].upper() + why[1:])}'
            f'</div></div>')


def honour_row(b: dict) -> str:
    shape, glyph, _holo, label = BADGE_LOOK.get(b["name"], ("hex", "star", False, b["name"]))
    hue = HUES.get(b.get("hue"), "#C9B08A")
    why = plain(b.get("why") or b["name"])
    return (f'<div class="honour"><div class="crest-art">{crest(shape, glyph, hue)}</div>'
            f'<div><b>{esc(label)}</b><p>{esc(why[:1].upper() + why[1:])}</p></div></div>')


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
        if ch not in SEG:
            continue
        segs = _segs(x)
        for k, pts in segs.items():
            parts.append(f'<polygon class="{"on" if k in SEG[ch] else "off"}" points="{pts}"/>')
        x += 66
    wbox = x + 2
    return (f'<svg class="clk" viewBox="0 0 {wbox:.0f} 100" style="aspect-ratio:{wbox:.0f}/100" role="img" '
            f'aria-label="{esc(label)}"><g transform="skewX(-6) translate(6 0)">{"".join(parts)}</g></svg>')


# ---------- shared inputs ----------
CARDS = {c["page_id"]: c for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]}
PHOTO_VERSIONS = json.loads((DATA / "photo_versions.json").read_text(encoding="utf-8"))
_fb = DATA / "variants" / "face_boxes.json"
FACES = json.loads(_fb.read_text(encoding="utf-8")) if _fb.exists() else {}

DEC_NAME = {0: "under 10", 10: "teens"}
DEC_COLOURS = ["#2C4A5E", "#2F5A43", "#5B4A33", "#2C4A5E", "#2F5A43", "#5B4A33", "#2C4A5E", "#2F5A43", "#5B4A33"]


def decade_of(r) -> int | None:
    g = r.get("age_group")
    if g:
        m = re.match(r"(\d+)", g)
        if m:
            return int(m.group(1)) // 10 * 10
    if r.get("age"):
        return int(r["age"]) // 10 * 10
    return None


def dec_short(d: int) -> str:
    return DEC_NAME.get(d, f"{d}s")


def asset_copy(src: Path, name: str, long_side: int = 1400) -> str | None:
    """A resized copy in build/app/assets; returns its file name."""
    if not src.exists():
        return None
    ASSETS.mkdir(parents=True, exist_ok=True)
    dst = ASSETS / f"{name}.jpg"
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        im = Image.open(src)
        im = im.convert("RGB")
        im.thumbnail((long_side, long_side))
        im.save(dst, "JPEG", quality=86, optimize=True)
    return dst.name


def face_y(pid: int) -> int:
    """The vertical focus of the cover crop: the strongest face the face finder kept, else a third of the way down."""
    pv = PHOTO_VERSIONS.get(str(pid)) or {}
    fb = FACES.get(pv.get("original", ""))
    if fb and fb.get("faces"):
        best = max(zip(fb["faces"], fb.get("meta") or [{}] * len(fb["faces"])),
                   key=lambda fm: (fm[1].get("votes", 0), fm[0][2] * fm[0][3]))[0]
        cy = best[1] + best[3] / 2
        return max(5, min(70, round(cy * 100)))
    return 30


# ---------- the page: style and template (placeholders are filled in render) ----------
CSS = r''':root {
  --ever:#1F3D2E; --ever2:#2F5A43; --ever3:#3E8E6E; --slate:#2C4A5E; --slate2:#4A7891; --link:#2384BD;
  --gr1:#3A3F44; --gr2:#5B636B; --gr3:#8B949C; --wood:#C9B08A; --sand:#DDC4A5; --drift:#E9DDC8; --ink:#F5F1EA;
  --fill-ink:#0A1222; --gold:#E9C46A; --pad:20px; --gap:18px; --medal:120px; --hdr:150px; --crest:96px; --lane:74px; --clk:34px; --torch:__TORCH__;
  --disp:Georgia, "Times New Roman", serif; --num:Bahnschrift, "DIN Alternate", system-ui, sans-serif;
}
@media (max-width:1600px), (max-height:900px) {
  :root { --pad:12px; --gap:12px; --medal:84px; --hdr:100px; --crest:58px; --lane:58px; --clk:26px; }
  .who h1 { font-size:50px; }
  .bib .bib-no { font-size:32px !important; }
  .lane { grid-template-columns:52px 170px minmax(0,1fr) auto !important; column-gap:14px !important; }
  .lane h3 { font-size:28px !important; }
  .caps { gap:8px !important; } .cap { padding:0 12px !important; gap:6px !important; }
  .trows { gap:14px !important; } .trow .hchip { min-width:0 !important; }
  .banner { padding:4px 12px 4px 30px !important; }
  .banner::before { top:8px !important; bottom:8px !important; }
  .tape { height:8px !important; background-size:8px 8px !important; }
}
* { box-sizing:border-box; }
html, body { margin:0; height:100%; overflow:hidden; }
body { color:var(--ink); font:600 24px/1.25 system-ui, "Segoe UI", sans-serif;
  background:
    radial-gradient(900px 600px at 12% 8%, rgba(62,142,110,.20), transparent 70%),
    radial-gradient(800px 700px at 92% 90%, rgba(74,120,145,.22), transparent 70%),
    radial-gradient(600px 400px at 70% 10%, rgba(201,176,138,.08), transparent 70%),
    linear-gradient(160deg, #121A17 0%, #16201C 45%, #1A2329 100%); }
/* topographic contours and a granite grain: drawn once, behind everything */
.ground { position:fixed; inset:0; pointer-events:none; z-index:0; opacity:.55; }
.grain { position:fixed; inset:0; pointer-events:none; z-index:0; opacity:.10; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .8 0 0 0 0 .8 0 0 0 0 .8 0 0 0 1.4 -.2'/></filter><rect width='240' height='240' filter='url(%23n)'/></svg>"); }
.page { position:relative; z-index:1; height:100vh; padding:var(--pad); display:grid; gap:var(--gap);
  grid-template-rows:var(--hdr) minmax(0,1fr); }

/* ---------- material ---------- */
.glass { position:relative; border-radius:16px;
  background:linear-gradient(180deg, rgba(47,90,67,.36), rgba(27,40,38,.82) 30%, rgba(22,32,33,.90));
  border:1px solid rgba(201,176,138,.30);
  box-shadow:0 18px 40px rgba(0,0,0,.50), 0 2px 0 rgba(0,0,0,.4), inset 0 1px 0 rgba(245,241,234,.18), inset 0 0 0 1px rgba(0,0,0,.25); }
.glass::before { content:""; position:absolute; inset:0 0 auto 0; height:40%; border-radius:16px 16px 0 0; pointer-events:none;
  background:linear-gradient(180deg, rgba(245,241,234,.07), transparent); }
.brk::after { content:""; position:absolute; inset:8px; pointer-events:none; border-radius:10px;
  background:
    linear-gradient(var(--sand),var(--sand)) left top/22px 3px no-repeat, linear-gradient(var(--sand),var(--sand)) left top/3px 22px no-repeat,
    linear-gradient(var(--sand),var(--sand)) right top/22px 3px no-repeat, linear-gradient(var(--sand),var(--sand)) right top/3px 22px no-repeat,
    linear-gradient(var(--slate2),var(--slate2)) left bottom/22px 3px no-repeat, linear-gradient(var(--slate2),var(--slate2)) left bottom/3px 22px no-repeat,
    linear-gradient(var(--slate2),var(--slate2)) right bottom/22px 3px no-repeat, linear-gradient(var(--slate2),var(--slate2)) right bottom/3px 22px no-repeat;
  opacity:.85; }
.well { background:linear-gradient(180deg, rgba(8,12,11,.62), rgba(14,20,19,.55)); border-radius:12px;
  box-shadow:inset 0 3px 8px rgba(0,0,0,.65), inset 0 -1px 0 rgba(245,241,234,.08); }
.num { font-family:var(--num); font-variant-numeric:tabular-nums; font-weight:700; font-stretch:condensed; }
button { font:inherit; color:inherit; cursor:pointer; }
:focus-visible { outline:4px solid var(--link); outline-offset:3px; }

/* ---------- header: the race bib, the name, the crests, on a chip-timing mat ---------- */
.hdr { display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:28px; padding:0 28px 0 22px; overflow:visible; }
.hdr .mat { position:absolute; left:18px; right:18px; bottom:-1px; height:9px; border-radius:0 0 8px 8px; pointer-events:none;
  background:repeating-linear-gradient(90deg, #0b0f0e 0 7px, #2b3133 7px 10px); box-shadow:inset 0 2px 3px rgba(0,0,0,.6); opacity:.9; }
.bib { position:relative; height:calc(var(--hdr) - 26px); border-radius:10px; color:var(--fill-ink);
  background:linear-gradient(180deg, #F4ECDD, #E2D3BA); box-shadow:0 8px 18px rgba(0,0,0,.55), inset 0 -3px 0 rgba(0,0,0,.12), inset 0 1px 0 #fff;
  display:grid; grid-template-rows:auto 1fr; overflow:hidden; transform:rotate(-2deg); aspect-ratio:1.6; }
.bib .bib-top { background:var(--ever); color:var(--ink); font:700 22px/1 var(--num); text-align:center; padding:5px 14px 4px; white-space:nowrap; }
.bib .bib-no { display:grid; place-items:center; font:800 calc(var(--hdr) * .40)/1 var(--num); letter-spacing:.01em; }
.bib i { position:absolute; width:11px; height:11px; border-radius:50%; background:#121A17; box-shadow:inset 0 2px 2px rgba(0,0,0,.8), 0 1px 0 rgba(255,255,255,.6); }
.bib i:nth-of-type(1) { left:7px; top:7px; } .bib i:nth-of-type(2) { right:7px; top:7px; }
.bib i:nth-of-type(3) { left:7px; bottom:7px; } .bib i:nth-of-type(4) { right:7px; bottom:7px; }
.who h1 { margin:0; font:700 clamp(56px, 4.4vw, 84px)/1 var(--disp); letter-spacing:-.01em;
  background:linear-gradient(180deg, #FFFDF8 0 54%, var(--drift) 54% 100%); -webkit-background-clip:text; background-clip:text; color:transparent;
  filter:drop-shadow(0 3px 0 rgba(0,0,0,.45)); }
.who { min-width:0; }
.who .line { margin-top:6px; display:flex; gap:14px; flex-wrap:nowrap; white-space:nowrap; color:var(--drift); }
.who .line span + span::before { content:""; display:inline-block; width:9px; height:9px; margin-right:14px; vertical-align:middle;
  transform:rotate(45deg); background:var(--wood); }
.who .line .aside { text-decoration:underline dotted var(--sand) 2px; text-underline-offset:5px; cursor:help; }
.who .line b { color:var(--ink); }
.crests { display:flex; gap:22px; align-items:flex-start; }
.crest { position:relative; display:grid; justify-items:center; outline-offset:6px; }
.crest-art { position:relative; width:var(--crest); filter:drop-shadow(0 8px 10px rgba(0,0,0,.6)); }
.crest-svg { display:block; width:100%; height:auto; overflow:visible; }
.crest.holo .crest-art::after { content:""; position:absolute; inset:0; pointer-events:none; mix-blend-mode:screen; opacity:.55;
  clip-path:polygon(30% 4%, 70% 4%, 92% 26%, 92% 70%, 70% 92%, 30% 92%, 8% 70%, 8% 26%);
  background:linear-gradient(110deg, transparent 30%, rgba(103,232,249,.75) 42%, rgba(233,196,106,.85) 50%, rgba(144,225,153,.7) 58%, transparent 70%) 100% 0/300% 100% no-repeat;
  animation:sweep 8s ease-in-out infinite; }
@keyframes sweep { 0% { background-position:100% 0; } 42%, 100% { background-position:0% 0; } }
.ribbon { margin-top:-14px; position:relative; z-index:2; padding:5px 16px 6px; font:700 22px/1 var(--num); color:var(--fill-ink);
  background:linear-gradient(180deg, #F6E7BC, var(--gold) 55%, #C9A24A); white-space:nowrap;
  clip-path:polygon(0 0, 100% 0, calc(100% - 9px) 50%, 100% 100%, 0 100%, 9px 50%); }
.crest .tip, .tile .tip { display:none; }
.crest:hover .tip, .crest:focus .tip { display:block; position:absolute; top:100%; right:0; z-index:20; width:340px; margin-top:8px; padding:12px 16px;
  border-radius:12px; background:#0F1714; border:1px solid var(--wood); color:var(--ink); font-size:22px; box-shadow:0 12px 30px rgba(0,0,0,.6); }

/* ---------- main grid ---------- */
.main { min-height:0; display:grid; gap:var(--gap); grid-template-columns:minmax(0,1fr) var(--torch);
  grid-template-rows:minmax(0,1fr) auto; }

/* ---------- the trophy shelf ---------- */
.shelf { grid-column:1; grid-row:1; min-height:0; min-width:0; display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto auto minmax(0,1fr); }
.banner { position:relative; display:flex; align-items:center; gap:14px; padding:12px 16px 10px 30px; border-radius:16px 16px 0 0;
  background:
    repeating-linear-gradient(135deg, rgba(245,241,234,.035) 0 6px, transparent 6px 14px),
    linear-gradient(90deg, rgba(233,196,106,.20), rgba(31,61,46,.0) 60%); }
.banner::before { content:""; position:absolute; left:12px; top:14px; bottom:12px; width:7px; border-radius:4px;
  background:linear-gradient(180deg, #F6E7BC, var(--gold)); box-shadow:0 0 14px rgba(233,196,106,.6); }
.banner h2 { margin:0; font:700 clamp(34px, 2.3vw, 44px)/1.05 var(--disp); white-space:nowrap; }
.pill { min-height:56px; display:inline-flex; align-items:center; gap:10px; padding:0 18px; border-radius:999px; white-space:nowrap;
  background:linear-gradient(180deg, rgba(245,241,234,.16), rgba(245,241,234,.04) 50%, rgba(0,0,0,.12)), #22322D;
  border:1px solid rgba(233,196,106,.65); box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.25), 0 0 14px rgba(233,196,106,.18); }
.pill .num { font-size:34px; color:#fff; }
.pill.note { border-color:rgba(139,148,156,.8); box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.2); }
.spacer { flex:1; }
/* the mile-marker signs: the paging buttons */
.marker { min-height:56px; min-width:56px; padding:0 20px; border-radius:10px; border:0; color:#fff; font:700 24px/1 var(--num);
  background:linear-gradient(180deg, #3A7A5A, var(--ever2) 50%, #24493A);
  box-shadow:inset 0 0 0 3px var(--ever2), inset 0 0 0 5px #F5F1EA, 0 0 0 3px #0B110F, 0 6px 12px rgba(0,0,0,.6); }
.marker:disabled { opacity:.45; cursor:default; }
.marker:not(:disabled):hover { filter:brightness(1.12); }
.pageno { font:700 24px/1 var(--num); color:var(--drift); min-width:118px; text-align:center; white-space:nowrap; }
.tablebtn { min-height:56px; padding:0 20px; border-radius:999px; border:1px solid rgba(74,120,145,.9); font:700 24px/1 var(--num); color:var(--ink);
  background:linear-gradient(180deg, rgba(255,255,255,.14), rgba(255,255,255,.02) 50%), var(--slate);
  box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.25); }
/* the finish-line tape */
.tape { height:12px; margin:0 14px; border-radius:3px;
  background:conic-gradient(#F5F1EA 25%, #1B2421 0 50%, #F5F1EA 0 75%, #1B2421 0) 0 0/12px 12px;
  box-shadow:0 2px 6px rgba(0,0,0,.6); opacity:.85; }
.shelf-body { min-height:0; padding:14px 16px 16px; display:grid; gap:14px; }
.srow { position:relative; min-height:0; display:grid; gap:16px; padding-bottom:14px; }
.srow::after { content:""; position:absolute; left:-6px; right:-6px; bottom:0; height:14px; border-radius:4px;
  background:linear-gradient(180deg, #E3CBA4, var(--wood) 35%, #8F7550),
    repeating-linear-gradient(90deg, rgba(90,62,30,.0) 0 40px, rgba(90,62,30,.25) 40px 42px);
  box-shadow:0 6px 10px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.5); }
.tile { position:relative; min-width:0; min-height:0; display:grid; grid-template-columns:var(--medal) minmax(0,1fr);
  grid-template-rows:minmax(0,1fr) auto; column-gap:14px; row-gap:8px; padding:12px 14px; align-items:center; }
.tile.well { border-radius:12px 12px 4px 4px; }
.medal { position:relative; width:var(--medal); align-self:center; }
.medal .rib { position:absolute; left:50%; top:-10px; width:46%; height:40%; transform:translateX(-50%);
  background:linear-gradient(90deg, var(--rc) 0 33%, #F5F1EA 33% 40%, var(--rc) 40% 60%, #F5F1EA 60% 67%, var(--rc) 67%);
  clip-path:polygon(0 0, 100% 0, 78% 100%, 22% 100%); }
.medal .disc { position:relative; margin-top:16%; width:100%; aspect-ratio:1; border-radius:50%; display:grid; place-items:center;
  color:var(--fill-ink); font:800 calc(var(--medal) * .40)/1 var(--num); font-variant-numeric:tabular-nums;
  background:radial-gradient(circle at 34% 28%, var(--m1), var(--m2) 46%, var(--m3) 100%);
  box-shadow:0 0 0 3px #0B110F, 0 0 0 6px var(--m3), 0 8px 14px rgba(0,0,0,.6), inset 0 -6px 10px rgba(0,0,0,.25), inset 0 4px 6px rgba(255,255,255,.55);
  clip-path:circle(75% at 50% 50%); }
.medal .disc::after { content:""; position:absolute; inset:9%; border-radius:50%; border:2px dashed rgba(10,18,34,.35); }
.gold { --m1:#FFF4C8; --m2:#E9C46A; --m3:#A97E22; --rc:var(--ever2); }
.silver { --m1:#FFFFFF; --m2:#C9D1D8; --m3:#7E8A95; --rc:var(--slate2); }
.bronze { --m1:#F6D2B0; --m2:#C98D5C; --m3:#7F5232; --rc:#7A5A3A; }
.tinfo { min-width:0; display:grid; gap:4px; align-content:center; }
.tinfo .of { font:700 30px/1.05 var(--num); color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.tinfo .of small { font-size:24px; color:var(--drift); font-weight:600; }
.tinfo .race { font:700 24px/1.15 var(--disp); color:var(--drift); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.roomy .tinfo .race { white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; font-size:26px; }
.roomy .tinfo .of { font-size:34px; }
.roomy .tile { row-gap:12px; padding:16px 18px; }
/* tall: one shelf row of taller niches (the shorter window) */
.tall .tile { grid-template-rows:auto auto auto minmax(0,1fr) auto; row-gap:10px; padding:14px 16px; align-items:start; }
.tall .tinfo { display:contents; }
.tall .medal { grid-row:1; grid-column:1; }
.tall .of { grid-row:1; grid-column:2; align-self:center; font-size:42px; white-space:normal; }
.tall .of small { display:block; margin-top:4px; }
.tall .race { grid-row:2; grid-column:1 / -1; white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; font-size:26px; }
.tall .when { grid-row:3; grid-column:1 / -1; }
.tall .foot { grid-row:5; }
.tinfo .when { display:flex; gap:12px; align-items:baseline; color:var(--sand); white-space:nowrap; }
.tinfo .when .num { font-size:28px; color:var(--ink); }
.tile .foot { grid-column:1 / -1; display:flex; justify-content:space-between; align-items:center; gap:10px; }
.dec { font:700 22px/1 var(--num); padding:6px 11px; border-radius:999px; color:var(--ink);
  background:linear-gradient(180deg, rgba(255,255,255,.18), rgba(255,255,255,.02)), var(--dc); box-shadow:0 0 0 2px #0B110F, 0 3px 6px rgba(0,0,0,.5); }
.dec.d60s { --dc:var(--ever2); } .dec.d70s { --dc:var(--slate); }
.hchip { display:inline-flex; align-items:center; min-height:36px; padding:3px 14px; border-radius:999px; white-space:nowrap;
  font:700 24px/1 var(--num); font-variant-numeric:tabular-nums; color:var(--fill-ink);
  background:linear-gradient(180deg, rgba(255,255,255,.45), rgba(255,255,255,0) 55%), var(--hc);
  box-shadow:0 0 0 2px #0B110F, 0 4px 8px rgba(0,0,0,.5); }
.hchip.neutral { --hc:var(--sand); }

/* ---------- the torch hero ---------- */
.torch { grid-column:2; grid-row:1; min-height:0; display:grid; grid-template-rows:minmax(0,1fr) auto; overflow:hidden; }
.photo { position:relative; min-height:0; margin:12px 12px 0; border-radius:12px; overflow:hidden; background:#0b100e;
  box-shadow:inset 0 0 0 1px rgba(245,241,234,.2), 0 8px 18px rgba(0,0,0,.5); }
.photo img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; object-position:50% 38%; transition:none; }
.photo img.scan { object-fit:contain; background:#EDE6D6; }
.photo .seg { position:absolute; left:14px; top:14px; display:flex; padding:5px; gap:5px; border-radius:999px;
  background:rgba(10,15,13,.78); box-shadow:0 0 0 1px rgba(245,241,234,.25), 0 6px 14px rgba(0,0,0,.6); backdrop-filter:blur(4px); }
.seg button { min-height:56px; padding:0 20px; border-radius:999px; border:0; font:700 24px/1 var(--num); color:var(--drift); background:transparent; }
.seg button[aria-pressed="true"] { color:var(--fill-ink); background:linear-gradient(180deg, #FFF6D8, var(--gold) 60%, #C9A24A);
  box-shadow:0 0 0 2px #0B110F, 0 3px 8px rgba(0,0,0,.5), 0 0 14px rgba(233,196,106,.45); }
.tband { position:relative; padding:14px 20px 14px; display:grid; gap:4px; }
.tband::before { content:""; position:absolute; left:20px; right:20px; top:6px; height:4px;
  background:repeating-linear-gradient(90deg, var(--gold) 0 26px, transparent 26px 44px); opacity:.85; border-radius:2px; }
.tband .eyebrow { color:var(--gold); font:700 24px/1.1 var(--num); margin-top:6px; }
.tband h2 { margin:0; font:700 clamp(34px, 2.2vw, 44px)/1.05 var(--disp); }
.tband p { margin:0; color:var(--drift); }
.tband .row { display:flex; gap:12px; align-items:center; flex-wrap:wrap; }
.photo .words { position:absolute; right:14px; bottom:14px; background:rgba(10,15,13,.85); }
.ghost { min-height:56px; padding:0 20px; border-radius:999px; font:700 24px/1 var(--num); color:var(--ink); background:rgba(245,241,234,.06);
  border:2px solid rgba(233,196,106,.75); box-shadow:0 0 0 3px #0B110F, 0 0 14px rgba(233,196,106,.2); }

/* ---------- the three lanes: a recessed track across the page, lanes running left to right ---------- */
.strip { grid-column:1 / -1; grid-row:2; position:relative; padding:6px 10px; border-radius:16px; display:grid; gap:0;
  background:linear-gradient(180deg, #24404F, #1B3140); border:1px solid rgba(74,120,145,.7);
  box-shadow:inset 0 4px 12px rgba(0,0,0,.6), inset 0 -1px 0 rgba(245,241,234,.1), 0 10px 26px rgba(0,0,0,.45); }
.lane { position:relative; height:var(--lane); display:grid; align-items:center; column-gap:18px;
  grid-template-columns:56px minmax(150px, 250px) minmax(0,1fr) auto; border-bottom:3px solid rgba(245,241,234,.72); }
.lane:last-child { border-bottom:0; }
.laneno { align-self:stretch; display:grid; place-items:center; font:800 calc(var(--lane) * .8)/1 var(--num); color:transparent;
  -webkit-text-stroke:2.5px var(--drift); }
.lane h3 { margin:0; font:700 32px/1.05 var(--disp); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.caps { display:flex; gap:12px; min-width:0; }
.cap { display:inline-flex; gap:8px; height:calc(var(--lane) - 10px); padding:0 16px; border-radius:999px; align-items:center; white-space:nowrap;
  background:linear-gradient(180deg, rgba(255,255,255,.15), rgba(255,255,255,.02) 50%, rgba(0,0,0,.15)), #1C2B33;
  border:1px solid rgba(74,120,145,.8); box-shadow:0 0 0 2px #0B110F, 0 4px 8px rgba(0,0,0,.5), inset 0 1px 0 rgba(255,255,255,.22); }
.cap .num { font-size:48px; line-height:1; color:#fff; }
.cap span { font:600 24px/1 var(--num); color:var(--drift); }
.trows { display:flex; gap:22px; padding-right:28px; position:relative; }
.trows::after { content:""; position:absolute; right:0; top:-8px; bottom:-8px; width:12px; opacity:.6;
  background:conic-gradient(#F5F1EA 25%, transparent 0 50%, #F5F1EA 0 75%, transparent 0) 0 0/6px 6px; }
.trow { display:flex; align-items:center; gap:10px; }
.trow .dist { font:700 24px/1 var(--num); color:var(--drift); min-width:44px; text-align:right; }
.housing { display:inline-flex; align-items:center; height:calc(var(--clk) + 12px); padding:5px 10px; border-radius:8px; background:#070A09;
  box-shadow:inset 0 2px 6px rgba(0,0,0,.9), 0 0 0 2px #2B3134, 0 0 0 4px #0B110F; }
.clk { height:var(--clk); width:auto; display:block; overflow:visible; }
.clk .on { fill:#FFD46A; filter:drop-shadow(0 0 3px rgba(255,190,70,.75)); }
.clk .off { fill:#FFD46A; opacity:.07; }
.trow .hchip { min-width:126px; justify-content:center; }

/* ---------- table twin and the words dialog ---------- */
dialog { max-width:min(1500px, 94vw); max-height:94vh; padding:26px 30px; border-radius:18px; color:var(--ink);
  background:linear-gradient(180deg, #1D2C27, #141D1B); border:1px solid var(--wood); box-shadow:0 30px 80px rgba(0,0,0,.8); overflow:hidden; }
dialog::backdrop { background:rgba(6,9,8,.72); }
dialog h2 { margin:0 0 14px; font:700 36px/1.1 var(--disp); }
dialog table { border-collapse:collapse; width:100%; font:600 24px/1.2 var(--num); }
dialog th { text-align:left; color:var(--gold); padding:8px 14px; border-bottom:2px solid rgba(233,196,106,.5); }
dialog td { padding:7px 14px; border-bottom:1px solid rgba(245,241,234,.12); white-space:nowrap; }
dialog .close { margin-top:16px; }
dialog blockquote { margin:0 0 14px; font:italic 600 30px/1.35 var(--disp); max-width:1100px; }
dialog p { margin:6px 0; color:var(--drift); max-width:1100px; }
dialog a { color:#7CC4EE; }

/* ---------- motion: marks draw in with clip-path ---------- */
@keyframes medal-in { from { clip-path:circle(0% at 50% 50%); } to { clip-path:circle(75% at 50% 50%); } }
@keyframes wipe { from { clip-path:inset(0 100% 0 0); } to { clip-path:inset(0 0 0 0); } }
.medal .disc { animation:medal-in .7s cubic-bezier(.2,.8,.2,1) both; animation-delay:calc(var(--i) * 60ms); }
.hchip { animation:wipe .6s ease-out both; animation-delay:calc(var(--i, 0) * 60ms + .25s); }
.clk g { animation:wipe .9s steps(6) both .2s; }
@media (prefers-reduced-motion:reduce) {
  *, *::before, *::after { animation:none !important; transition:none !important; }
}

/* ---------- for every inductee (issue #2) ---------- */
.main.nolanes { grid-template-rows:minmax(0,1fr); }
.main.noshelf { grid-template-columns:minmax(0,1fr); }
.main.noshelf .torch { grid-column:1; }
.who h1 { white-space:nowrap; }
.who h1.wrap { white-space:normal; line-height:1.02; }
.who .line { overflow:hidden; }
.crests { flex:none; }
.crest[hidden] { display:none; }
.morebtn { align-self:center; min-height:56px; padding:0 18px; border-radius:999px; font:700 24px/1 var(--num); color:var(--ink);
  background:linear-gradient(180deg, rgba(255,255,255,.14), rgba(255,255,255,.02) 50%), #3A3024;
  border:1px solid rgba(233,196,106,.75); box-shadow:0 0 0 3px #0B110F, 0 5px 10px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.25); white-space:nowrap; }
.morebtn[hidden] { display:none; }
/* the shelf's tabs: raised capsules, the chosen one gold */
.tabs { display:flex; gap:8px; padding:5px; border-radius:999px; background:rgba(8,12,11,.55);
  box-shadow:inset 0 3px 8px rgba(0,0,0,.65), inset 0 -1px 0 rgba(245,241,234,.08); min-width:0; }
.tabs button { min-height:56px; padding:0 18px; border-radius:999px; border:0; display:inline-flex; gap:10px; align-items:center;
  font:700 24px/1 var(--num); color:var(--drift); background:transparent; white-space:nowrap; }
.tabs button .num { font-size:24px; padding:4px 10px; border-radius:999px; background:rgba(245,241,234,.12); color:var(--ink); }
.tabs button[aria-selected="true"] { color:var(--fill-ink); background:linear-gradient(180deg, #FFF6D8, var(--gold) 60%, #C9A24A);
  box-shadow:0 0 0 2px #0B110F, 0 3px 8px rgba(0,0,0,.5), 0 0 14px rgba(233,196,106,.45); }
.tabs button[aria-selected="true"] .num { background:rgba(10,18,34,.16); color:var(--fill-ink); }
.pgr[hidden] { display:none; }
.pgr { display:contents; }
/* other medals on the shelf: a finisher's medal, a track medal, a wooden mile marker */
.finisher { --m1:#E7F1F6; --m2:#8DB6CC; --m3:#3E6378; --rc:var(--slate2); }
.track { --m1:#F4E6CF; --m2:#D2A979; --m3:#8A6235; --rc:var(--ever2); }
.wood { --m1:#F1DFC0; --m2:#C9B08A; --m3:#7A5A3A; --rc:#5B4A33; }
.medal .disc { overflow:hidden; }
.medal .disc .dn { display:grid; justify-items:center; line-height:.95; }
.medal .disc .dn .u { font:700 22px/1 var(--num); letter-spacing:0; }
.medal .disc.l4 { font-size:max(22px, calc(var(--medal) * .32)); }
.medal .disc.l5 { font-size:max(22px, calc(var(--medal) * .26)); }
.tile.fact { grid-template-rows:minmax(0,1fr); }
.tile.fact .ftext { min-width:0; align-self:stretch; display:flex; align-items:center; overflow:hidden; }
.tile.fact .ftext p { margin:0; font:600 30px/1.3 var(--disp); color:var(--ink); }
.tall .tile.fact { grid-template-rows:auto minmax(0,1fr); }
.tall .tile.fact .ftext { grid-row:1 / -1; grid-column:2; }
.tinfo .of .t { font-family:var(--num); }
/* the lanes page three at a time */
.strip { grid-template-columns:minmax(0,1fr) auto; column-gap:12px; align-items:stretch; }
.lanes { min-width:0; display:grid; }
.lane[hidden] { display:none; }
.lanes .lane.last { border-bottom:0; }
.lpager { display:flex; flex-direction:column; justify-content:center; gap:8px; padding:4px 0; }
/* the photo's band */
.clamp2 { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.tband h2.fact { font:700 34px/1.15 var(--disp); max-height:160px; overflow:hidden; }
.tinfo .of { white-space:normal !important; text-overflow:clip !important; }
.tile .foot { flex-wrap:wrap; row-gap:6px; }
.tband .row { margin-top:6px; }
/* a name plate when there is no photo: a race bib */
.plate { position:relative; min-height:0; margin:14px 14px 0; border-radius:14px; color:var(--fill-ink); overflow:hidden;
  background:linear-gradient(180deg, #F4ECDD, #E2D3BA); box-shadow:0 10px 22px rgba(0,0,0,.55), inset 0 -4px 0 rgba(0,0,0,.12), inset 0 1px 0 #fff;
  display:grid; grid-template-rows:auto minmax(0,1fr) auto; }
.plate-top { background:var(--ever); color:var(--ink); font:700 26px/1 var(--num); text-align:center; padding:16px 20px 14px; }
.plate-name { min-height:0; display:grid; place-items:center; padding:12px 26px; text-align:center; overflow:hidden; }
.plate-name .fitname { font:700 96px/1.02 var(--disp); color:var(--fill-ink); }
.plate-foot { display:flex; justify-content:space-between; gap:16px; flex-wrap:wrap; padding:14px 26px 22px; font:700 26px/1.1 var(--num);
  border-top:4px dashed rgba(10,18,34,.35); }
.plate-foot { align-items:center; }
.plate.compact .plate-foot > span { display:none; }
.plate-foot .num { font-size:48px; }
.plate .words2 { color:var(--fill-ink); background:rgba(10,18,34,.06); border-color:var(--ever2); box-shadow:0 0 0 3px rgba(10,18,34,.15); }
.plate i { position:absolute; width:16px; height:16px; border-radius:50%; background:#121A17; box-shadow:inset 0 2px 2px rgba(0,0,0,.8), 0 1px 0 rgba(255,255,255,.6); }
.plate i:nth-of-type(1) { left:12px; top:66px; } .plate i:nth-of-type(2) { right:12px; top:66px; }
.plate i:nth-of-type(3) { left:12px; bottom:12px; } .plate i:nth-of-type(4) { right:12px; bottom:12px; }
/* dialogs */
dialog .biotext p { font-size:24px; color:var(--ink); line-height:1.4; }
dialog .drow { display:flex; gap:16px; align-items:center; margin-top:16px; }
dialog .drow .close { margin-top:0; }
.linkbtn { display:inline-flex; align-items:center; text-decoration:none; color:var(--ink) !important; }
.honours { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:14px 28px; }
.honour { display:grid; grid-template-columns:84px minmax(0,1fr); gap:16px; align-items:center; }
.honour .crest-art { width:84px; }
.honour b { font:700 28px/1.1 var(--disp); }
.honour p { margin:4px 0 0; }
.tabs { flex:none; }
.banner.tight { gap:10px; padding-right:12px; }
.banner.tight .tabs button { padding:0 13px; }
.banner.tight .tabs button .num { display:none; }
.banner.tight .pageno { min-width:0; }
.banner.tighter .pageno { display:none; }
.banner.tighter .marker, .banner.tighter .tablebtn { padding:0 14px; }
.tinfo .race { white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }
.tall .tile { grid-template-rows:auto auto auto auto; align-content:space-between; }
.tile { container-type:inline-size; }
.hchip .cs { display:none; }
@container (max-width:330px) { .hchip .cf { display:none; } .hchip .cs { display:inline; } }
.tall .foot { grid-row:4; }
.strip.tight .lane { grid-template-columns:150px minmax(0,1fr) auto !important; column-gap:12px !important; }
.strip.tight .laneno { display:none; }
.strip.tight .trows { padding-right:0; gap:12px !important; }
.strip.tight .trows::after { display:none; }
.strip.tight .caps { gap:6px !important; }
.strip.tighter .cap { padding:0 10px !important; gap:5px !important; }
.strip.tighter .cap .num { font-size:44px; }
.strip.tighter .trow { gap:6px; }
.strip.tighter .trow .hchip { padding:3px 10px; }
.strip.tighter .lane { grid-template-columns:140px minmax(0,1fr) auto !important; }
.strip.tighter .lane h3 { font-size:26px !important; }
@media (max-width:1600px), (max-height:900px) {
  .tabs button { padding:0 14px; }
  .tband h2.fact { font-size:28px; max-height:132px; }
  .plate-name .fitname { font-size:72px; }
  .plate-foot { padding:8px 20px 14px; }
  .plate-foot .num { font-size:40px; }
  .plate-top { padding:12px 16px 10px; }
  .plate i:nth-of-type(1), .plate i:nth-of-type(2) { top:56px; }
}
'''

TEMPLATE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
__CSS__
</style></head>
<body>
<svg class="ground" aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 1920 1080" id="topo"></svg>
<div class="grain" aria-hidden="true"></div>
<div class="page">
  <header class="hdr glass brk" id="hdr">
    <div class="bib" role="img" aria-label="Hall of Fame class of __CLASS__">
      <div class="bib-top">Class of</div><div class="bib-no">__CLASS__</div><i></i><i></i><i></i><i></i>
    </div>
    <div class="who" id="who">
      <h1 id="name">__NAME__</h1>
      <div class="line" id="line">__LINE__</div>
    </div>
    <div class="crests" id="crests">__CRESTS__<button class="morebtn" id="more" hidden>More</button></div>
    <div class="mat" aria-hidden="true"></div>
  </header>
  <div class="main__NOLANES____NOSHELF__">
    <section class="shelf glass" aria-labelledby="shelf-h">
      <div class="banner">
        __SHELFHEAD__
        <span class="spacer"></span>
        <span class="pgr" id="pgr">
          <button class="marker" id="prev" aria-label="Previous page">Back</button>
          <span class="pageno" id="pageno" aria-live="polite"></span>
          <button class="marker" id="next" aria-label="Next page">Next</button>
        </span>
        <button class="tablebtn" id="tbl">Table</button>
      </div>
      <div class="tape" aria-hidden="true"></div>
      <div class="shelf-body" id="body"></div>
    </section>
    <section class="torch glass brk" aria-labelledby="torch-h">
      __HERO__
      <div class="tband">__BAND__</div>
    </section>
    __STRIP__
  </div>
</div>
<dialog id="twin" aria-labelledby="twin-h"><h2 id="twin-h">As a table</h2><div id="twin-body"></div>
  <button class="marker close" data-close="twin">Close</button></dialog>
__DIALOG__
<dialog id="hon" aria-labelledby="hon-h"><h2 id="hon-h">Honours</h2><div class="honours">__HONOURS__</div>
  <button class="marker close" data-close="hon">Close</button></dialog>
<script>
const TABS = __TABS__;
const HIS = '__HIS__';
const body = document.getElementById('body');
let tab = 0, page = 0, per = 9, cols = 3, rows = 3;
const fmt = x => x == null ? '' : x.toLocaleString('en-US');
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]); }
function items() { return TABS.length ? TABS[tab].items : []; }
function kind() { return TABS.length ? TABS[tab].key : ''; }
/* shrink a box's text until it fits the box (never under the floor) */
function fit(el, box, max, min, step) {
  if (!el) return;
  let s = max; el.style.fontSize = s + 'px';
  while (s > min && (box.scrollHeight > box.clientHeight + 1 || box.scrollWidth > box.clientWidth + 1)) { s -= step || 2; el.style.fontSize = s + 'px'; }
}
function layout(capR, capC) {
  if (!TABS.length) return;
  const w = body.clientWidth, h = body.clientHeight;
  const facts = kind() === 'facts';
  const medalPx = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--medal')) || 120;
  const minW = facts ? 560 : 270, minH = facts ? Math.max(120, medalPx * 1.3) : 150, plank = 14, gap = 14, padV = 30;
  const n = items().length;
  const maxC = Math.max(1, Math.min(capC || 3, 3, Math.floor((w - 32 + 16) / (minW + 16))));
  const maxR = Math.max(1, Math.min(capR || 99, Math.floor((h - padV + gap) / (minH + plank + gap))));
  cols = maxC; rows = maxR;
  if (n < maxC * maxR) {
    // never more slots than there are things to show: the fewest empty slots, then the squarest tiles
    let best = null;
    for (let c = 1; c <= maxC; c++) {
      const r = Math.ceil(n / c); if (r > maxR) continue;
      const tw = (w - 32) / c, th = (h - padV) / r - plank;
      const score = (c * r - n) * 10 + Math.abs(Math.log((tw / th) / (facts ? 3.2 : 1.9)));
      if (!best || score < best.score) best = {c, r, score};
    }
    if (best) { cols = best.c; rows = best.r; }
  }
  const tileH = (h - padV - (rows - 1) * gap) / rows - plank;
  body.classList.toggle('roomy', rows > 1 && tileH >= 200);
  body.classList.toggle('tall', rows === 1 && !facts);
  per = cols * rows;
  page = Math.max(0, Math.min(page, Math.ceil(n / per) - 1));
  render();
  // a tile whose words do not fit at the smallest type gets more room: one row fewer
  const over = [...body.querySelectorAll('.tile')].some(t => t.scrollHeight > t.clientHeight + 2 || t.scrollWidth > t.clientWidth + 2);
  if (over && rows > 1) layout(rows - 1, capC);
  else if (over && cols > 1) layout(capR, cols - 1);
}
/* the shelf's banner: short labels when the full ones do not fit */
function fitBanner(pages) {
  const ban = document.querySelector('.banner'), pn = document.getElementById('pageno');
  ban.classList.remove('tight', 'tighter');
  pn.textContent = `Page ${page + 1} of ${pages}`;
  if (ban.scrollWidth > ban.clientWidth + 1) { ban.classList.add('tight'); pn.textContent = `${page + 1} of ${pages}`; }
  if (ban.scrollWidth > ban.clientWidth + 1) ban.classList.add('tighter');
}
function disc(m) {
  const len = String(m.big).length;
  const cls = len >= 5 ? 'l5' : len === 4 ? 'l4' : '';
  const inner = m.unit ? `<span class="dn"><span>${esc(m.big)}</span><span class="u">${esc(m.unit)}</span></span>` : esc(m.big);
  return `<div class="medal ${m.metal}"><div class="rib"></div><div class="disc ${cls}">${inner}</div></div>`;
}
function tile(m, i) {
  if (m.k === 'fact') {
    return `<article class="tile well fact" style="--i:${i}" title="${esc(m.note)}">${disc(m)}<div class="ftext"><p>${esc(m.text)}</p></div></article>`;
  }
  const when = m.when.filter(Boolean).map(x => `<span>${esc(x)}</span>`).join('');
  const txt = m.chip2 ? `<span class="cf">${esc(m.chip)}</span><span class="cs">${esc(m.chip2)}</span>` : esc(m.chip);
  const chip = m.chip ? (m.heat ? `<span class="hchip" style="--hc:${m.heat};--i:${i}" title="${esc(m.chip)}">${txt}</span>`
                                : `<span class="hchip neutral" style="--i:${i}">${txt}</span>`) : '<span></span>';
  const pill = m.pill ? `<span class="dec" style="--dc:${m.pc}">${esc(m.pill)}</span>` : '';
  const head = m.k === 'medal' ? `${esc(m.head)} <small>${esc(m.small)}</small>` : `<span class="t">${esc(m.head)}</span> <small>${esc(m.small)}</small>`;
  return `<article class="tile well" style="--i:${i}" title="${esc(m.note)}" aria-label="${esc(m.big + ' ' + m.head + ' ' + m.small + ', ' + m.race)}">
    ${disc(m)}
    <div class="tinfo"><div class="of">${head}</div>
      <div class="race">${esc(m.race)}</div>
      <div class="when">${when}${m.num ? `<b class="num">${esc(m.num)}</b>` : ''}</div></div>
    <div class="foot">${chip}${pill}</div></article>`;
}
function render() {
  const all = items();
  const pages = Math.max(1, Math.ceil(all.length / per));
  const slice = all.slice(page * per, page * per + per);
  const used = Math.max(1, Math.ceil(slice.length / cols));
  body.style.gridTemplateRows = `repeat(${used}, minmax(0,1fr))`;
  let out = '';
  for (let r = 0; r < used; r++) {
    const part = slice.slice(r * cols, r * cols + cols);
    out += `<div class="srow" style="grid-template-columns:repeat(${part.length}, minmax(0,1fr))">${part.map((m, j) => tile(m, r * cols + j)).join('')}</div>`;
  }
  body.innerHTML = out;
  document.getElementById('prev').disabled = page === 0;
  document.getElementById('next').disabled = page >= pages - 1;
  document.getElementById('pgr').hidden = pages < 2;
  fitBanner(pages);
  body.querySelectorAll('.tile.fact').forEach(t => fit(t.querySelector('p'), t.querySelector('.ftext'), 40, 22, 2));
}
document.getElementById('prev').onclick = () => { if (page > 0) { page--; render(); } };
document.getElementById('next').onclick = () => { page++; render(); };
document.querySelectorAll('.tabs [role=tab]').forEach(b => b.onclick = () => {
  tab = +b.dataset.tab; page = 0;
  document.querySelectorAll('.tabs [role=tab]').forEach(x => x.setAttribute('aria-selected', String(x === b)));
  layout();
});
document.getElementById('tbl').onclick = () => {
  const t = TABS[tab]; if (!t) return;
  const slice = t.items.slice(page * per, page * per + per);
  document.getElementById('twin-body').innerHTML = `<table><thead><tr>${t.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>` +
    slice.map(m => `<tr>${m.cells.map((c, j) => `<td${t.key === 'facts' && j === 1 ? ' style="white-space:normal"' : ''}>${esc(c)}</td>`).join('')}</tr>`).join('') + `</tbody></table>`;
  document.getElementById('twin-h').textContent = `${t.title}, page ${page + 1}, as a table`;
  document.getElementById('twin').showModal();
};
document.querySelectorAll('[data-close]').forEach(b => b.onclick = () => document.getElementById(b.dataset.close).close());
const words = document.getElementById('words');
if (words) words.onclick = () => document.getElementById('wd').showModal();
document.getElementById('more').onclick = () => document.getElementById('hon').showModal();
document.querySelectorAll('.seg button').forEach(b => b.onclick = () => {
  document.querySelectorAll('.seg button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  const ph = document.getElementById('ph'); ph.src = b.dataset.src; ph.className = b.dataset.fit; ph.alt = b.dataset.alt;
});
/* the lanes: three at a time */
const lanes = [...document.querySelectorAll('.lane')];
let lp = 0;
function showLanes() {
  const per = 3, pages = Math.ceil(lanes.length / per);
  lanes.forEach((l, i) => { l.hidden = Math.floor(i / per) !== lp; l.classList.remove('last'); });
  const vis = lanes.filter(l => !l.hidden); if (vis.length) vis[vis.length - 1].classList.add('last');
  const a = document.getElementById('lprev'), b = document.getElementById('lnext');
  if (a) { a.disabled = lp === 0; b.disabled = lp >= pages - 1; }
}
if (document.getElementById('lprev')) {
  document.getElementById('lprev').onclick = () => { if (lp > 0) { lp--; showLanes(); fitLanes(); layout(); } };
  document.getElementById('lnext').onclick = () => { lp++; showLanes(); fitLanes(); layout(); };
}
showLanes();
function fitLanes() {
  const strip = document.getElementById('strip'); if (!strip) return;
  strip.classList.remove('tight');
  const over = () => lanes.some(l => !l.hidden && [l, ...l.querySelectorAll('.caps, .trows')].some(e => e.scrollWidth > e.clientWidth + 1));
  if (over()) strip.classList.add('tight');
  if (over()) strip.classList.add('tighter');
}
/* the header: crests take at most two fifths of it (the rest wait behind a More button); the name fits the rest */
function fitHeader() {
  const hdr = document.getElementById('hdr'), who = document.getElementById('who');
  const box = document.getElementById('crests'), more = document.getElementById('more');
  const cs = [...box.querySelectorAll('.crest')];
  cs.forEach(c => c.hidden = false); more.hidden = true;
  let hidden = 0;
  while (cs.length && box.offsetWidth > hdr.clientWidth * 0.4 && hidden < cs.length) {
    hidden++; cs[cs.length - hidden].hidden = true; more.hidden = false;
    more.textContent = hidden === cs.length ? 'Honours' : `${hidden} more`;
  }
  const line = document.getElementById('line');
  line.querySelectorAll('span[data-full]').forEach(x => x.innerHTML = x.dataset.full);
  if (line.scrollWidth > line.clientWidth + 1) line.querySelectorAll('span[data-full]').forEach(x => x.innerHTML = x.dataset.short);
  const h1 = document.getElementById('name');
  h1.classList.remove('wrap');
  const big = innerWidth > 1600 && innerHeight > 900 ? 84 : 50;
  fit(h1, who, big, 32, 2);
  if (who.scrollWidth > who.clientWidth + 1) {
    h1.classList.add('wrap');
    let s = big; h1.style.fontSize = s + 'px';
    const room = () => who.clientHeight;
    while (s > 32 && (h1.scrollHeight + line.offsetHeight + 6 > hdr.clientHeight - 8 || h1.scrollWidth > h1.clientWidth + 1)) { s -= 2; h1.style.fontSize = s + 'px'; }
  }
}
function fitHero() {
  const pn = document.querySelector('.plate-name');
  if (pn) {
    const plate = pn.closest('.plate'); plate.classList.remove('compact');
    const go = () => fit(pn.querySelector('.fitname'), pn, innerWidth > 1600 && innerHeight > 900 ? 110 : 80, 32, 2);
    go();
    // the class year is on the header's bib too: when the name needs the room, the plate gives it up
    if (pn.scrollHeight > pn.clientHeight + 1) { plate.classList.add('compact'); go(); }
  }
  const f = document.querySelector('.tband h2.fact');
  if (f) fit(f.querySelector('.fitfact'), f, innerWidth > 1600 && innerHeight > 900 ? 34 : 28, 22, 1);
}
/* topographic contour lines: nested wobbling rings around three summits */
(function topo() {
  const svg = document.getElementById('topo'); let d = '';
  const peaks = [[260, 820, 14], [1500, 260, 16], [1080, 980, 10]];
  peaks.forEach(([cx, cy, k], pi) => {
    for (let r = 1; r <= k; r++) {
      const R = r * 46; let p = '';
      for (let a = 0; a <= 64; a++) {
        const t = a / 64 * Math.PI * 2;
        const rr = R * (1 + .13 * Math.sin(3 * t + pi + r * .3) + .07 * Math.cos(5 * t + r * .5));
        p += (a ? 'L' : 'M') + (cx + rr * Math.cos(t)).toFixed(1) + ' ' + (cy + rr * .72 * Math.sin(t)).toFixed(1);
      }
      d += p + 'Z';
    }
  });
  svg.innerHTML = `<path d="${d}" fill="none" stroke="#6FA58C" stroke-opacity=".16" stroke-width="1.4"/>`;
})();
function all() { fitHeader(); fitHero(); fitLanes(); layout(); }
window.addEventListener('resize', all);
all();
</script>
</body></html>
'''


# ---------- one inductee's page ----------
def build(pid: int) -> dict:
    D = json.loads((DATA / "variants" / "times" / f"{pid}.json").read_text(encoding="utf-8"))
    ind = D["inductee"]
    card = CARDS.get(pid, {})
    kind = card.get("kind", "person")
    sex = ind.get("sex")
    his = {"M": "his", "F": "her"}.get(sex, "their")
    His = his.capitalize()
    name = ind["name"]

    rows = D["volume_finishes"]
    good = [r for r in rows if r["plausible"]]
    aside = [r for r in rows if not r["plausible"]]
    why = Counter((r.get("set_aside_why") or "outside the pace check for that distance and age") for r in aside)
    aside_note = ("Set aside, by the reader's checks: " + "; ".join(f"{k} ({v})" for k, v in why.most_common()) + "."
                  if aside else "")

    # ---- the medals: age-group places 1 to 3 ----
    medals = [r for r in good if r["age_group"] and r["age_group_place"] and r["age_group_place"] <= 3]
    medals.sort(key=lambda r: (r["age_group_place"], -(r["age_group_field"] or 0), r["year"] or 9999))
    wins = sum(1 for r in medals if r["age_group_place"] == 1)
    MET = {1: "gold", 2: "silver", 3: "bronze"}
    grp = f"in {his} group" if sex else "in the group"

    def dec_pill(r):
        d = decade_of(r)
        return (dec_short(d), DEC_COLOURS[(d // 10) % len(DEC_COLOURS)]) if d is not None else ("", "")

    def beat_text(r):
        return f"beat {n(r['beat'])} of {n(r['field'])}" if r.get("field") and r.get("beat") is not None else ""

    def beat_pct(r):
        return f"beat {round(100 * r['beat'] / r['field'])}%" if r.get("field") and r.get("beat") is not None else ""

    def note_of(r):
        bits = [plain(r["race"]), r.get("date") or (str(r["year"]) if r.get("year") else "date not given")]
        if r.get("town"):
            bits.append(r["town"])
        s = ", ".join(bits) + "."
        if r.get("age"):
            s += f" Age {r['age']}."
        if r.get("age_group_place") and r.get("age_group_field"):
            s += f" {ordinal(r['age_group_place'])} of {r['age_group_field']} in the {r['age_group']} group."
        if beat_text(r):
            s += f" Beat {n(r['beat'])} of {n(r['field'])} overall."
        return s

    medal_items = []
    for r in medals:
        p, c = dec_pill(r)
        medal_items.append({
            "k": "medal", "metal": MET[r["age_group_place"]], "big": ordinal(r["age_group_place"]), "unit": "",
            "head": f"of {r['age_group_field']}" if r["age_group_field"] else "in the group",
            "small": grp if r["age_group_field"] else "",
            "race": clean_race(r["race"], r["town"]), "when": [str(r["year"] or "Year not given"), r["distance"] or ""],
            "num": fmt_time(r["time_s"]), "chip": beat_text(r), "chip2": beat_pct(r), "heat": heat(r["z_vs_field"]),
            "pill": p, "pc": c, "note": note_of(r),
            "cells": [f"{ordinal(r['age_group_place'])} of {r['age_group_field'] or 'not given'}", r["age_group"],
                      clean_race(r["race"], r["town"]), r["year"] or "not given", r["distance"] or "not given",
                      fmt_time(r["time_s"]), beat_text(r) or "not given"]})

    # ---- best finishes (shown when there are no medals): the share of the field beaten, then the age grade ----
    def finish_rank(r):
        share = (r["beat"] / r["field"]) if r.get("field") and r.get("beat") is not None else -1
        return (-share, -(r.get("age_grade") or 0))

    finish_items = []
    if not medals:
        for r in sorted(good, key=finish_rank):
            p, c = dec_pill(r)
            big, unit = disc_label(r["distance"])
            finish_items.append({
                "k": "finish", "metal": "finisher", "big": big, "unit": unit, "head": fmt_time(r["time_s"]),
                "small": f"at age {r['age']}" if r.get("age") else "",
                "race": clean_race(r["race"], r["town"]), "when": [str(r["year"] or "Year not given"), r["distance"] or ""],
                "num": "", "chip2": beat_pct(r), "chip": beat_text(r) or (f"age grade {round(100 * r['age_grade'])}%" if r.get("age_grade")
                                                   else ""),
                "heat": heat(r["z_vs_field"]), "pill": p, "pc": c, "note": note_of(r),
                "cells": [clean_race(r["race"], r["town"]), r["year"] or "not given", r["distance"] or "not given",
                          fmt_time(r["time_s"]), r.get("age") or "not given", beat_text(r) or "not given"]})

    # ---- best times from the Hall story (bio times the reader kept) ----
    bio = [b for b in D["bio_times"] if b.get("plausible") and b.get("time_s")]
    seen, bio_u = set(), []
    for b in bio:
        k = (b.get("event"), dist_key(b.get("distance_text")), b["time_s"], b.get("year"))
        if k not in seen:
            seen.add(k)
            bio_u.append(b)
    bio_u.sort(key=lambda b: (b.get("year") is None, b.get("year") or 0, dist_rank(b.get("distance_text")),
                              b["time_s"]))
    record = f"{his} record" if sex else "record"
    best_items = []
    for b in bio_u:
        big, unit = disc_label(b.get("distance_text"))
        place = f"{ordinal(b['place'])} place" if b.get("place") else ""
        chip = record if b.get("pr") else (place or (str(b["year"]) if b.get("year") else "from the story"))
        best_items.append({
            "k": "best", "metal": "track", "big": big, "unit": unit, "head": fmt_time(b["time_s"]),
            "small": "",
            "race": plain(b.get("event") or "") or "From the Hall story",
            "when": [str(b["year"]) if b.get("year") else "", place if chip != place else ""],
            "num": "", "chip": chip, "heat": None, "pill": (b.get("surface") or "").capitalize() if b.get("surface") in ("road", "track", "indoor", "cross country", "trail") else "", "pc": "#2C4A5E",
            "note": plain(b.get("sentence") or ""),
            "cells": [plain(b.get("event") or "") or "not given", b.get("distance_text") or "not given",
                      fmt_time(b["time_s"]), b.get("year") or "not given", place or "not given",
                      "a record" if b.get("pr") else ""]})

    # ---- highlights: the card's notable facts (the first one goes on the photo's band) ----
    notable = [plain(x) for x in (card.get("notable") or [])]
    stories = ind.get("stories") or []
    story = stories[0] if stories else None
    # the photo's band holds one fact: the first, unless it is too long for the band, then the shortest
    band_fact = None
    if not story and notable:
        band_fact = notable[0] if len(notable[0]) <= 110 else min(notable, key=len)
    facts = [f for f in notable if f != band_fact]
    fact_items = [{"k": "fact", "metal": "wood", "big": str(i + 1), "unit": "", "text": f, "note": f,
                   "cells": [i + 1, f]} for i, f in enumerate(facts)]

    tabs = []
    if medal_items:
        tabs.append({"key": "medals", "label": "Medals", "title": "Age-group medals", "items": medal_items,
                     "cols": ["Place", "Age group", "Race", "Year", "Distance", "Time", "Overall"]})
    if finish_items and len(finish_items) >= 3:
        tabs.append({"key": "finishes", "label": "Best finishes", "title": "Best finishes", "items": finish_items,
                     "cols": ["Race", "Year", "Distance", "Time", "Age", "Overall"]})
    if best_items:
        tabs.append({"key": "best", "label": "Best times", "title": "Best times from the Hall story",
                     "items": best_items, "cols": ["Race", "Distance", "Time", "Year", "Place", "Record"]})
    if fact_items:
        tabs.append({"key": "facts", "label": "Highlights", "title": "Highlights", "items": fact_items,
                     "cols": ["", "Highlight"]})

    # ---- the lanes ----
    lanes = []
    bests = {}
    for b in bio_u:
        k = dist_key(b.get("distance_text"))
        if k and (k not in bests or b["time_s"] < bests[k]["time_s"]):
            bests[k] = b
    if bests:
        order = sorted(bests, key=lambda k: (dist_rank(k), -(bests[k].get("distance_km") or 0)))
        caps, clocks = [], []
        if len(order) >= 3:
            standout = [k for k in ("Marathon", "Mile") if k in bests] or order[:1]
            for k in order:
                if len(standout) >= 2:
                    break
                if k not in standout:
                    standout.append(k)
            for k in standout[:2]:
                t = fmt_time(bests[k]["time_s"])
                caps.append((t, "mile" if k == "Mile" else k.lower() if k.isalpha() else k))
            rest = [k for k in order if k not in standout]
        else:
            caps.append((str(len(bio_u)), "times" if len(bio_u) != 1 else "time"))
            rest = order
        for k in rest[:2]:
            b = bests[k]
            place = f"{ordinal(b['place'])} place" if b.get("place") else ""
            chip = record if b.get("pr") else (place or (str(b["year"]) if b.get("year") else "best"))
            clocks.append((lane_dist(k), b["time_s"], None, chip, plain(f"{b.get('event') or k}: {fmt_time(b['time_s'])}")))
        lanes.append({"title": "Best times", "sub": "From the Hall story", "stats": caps, "times": clocks})

    by_dec = defaultdict(list)
    for r in good:
        d = decade_of(r)
        if d is not None:
            by_dec[d].append(r)
    run = Counter(r["distance"] for r in good if r["distance"])
    top2 = [d for d, _ in run.most_common(2)]
    for d in sorted(by_dec):
        rs = by_dec[d]
        ages = sorted(r["age"] for r in rs if r.get("age"))
        dists = [x for x in top2 if any(r["distance"] == x for r in rs)]
        for x, _ in Counter(r["distance"] for r in rs if r["distance"]).most_common():
            if len(dists) >= 2:
                break
            if x not in dists:
                dists.append(x)
        times = []
        for dist in dists:
            b = min((r for r in rs if r["distance"] == dist), key=lambda r: r["time_s"])
            pct = round(100 * b["beat"] / b["field"]) if b.get("field") and b.get("beat") is not None else None
            chip = f"beat {pct}%" if pct is not None else (str(b["year"]) if b.get("year") else "best")
            times.append((lane_dist(dist), b["time_s"], b["z_vs_field"] if pct is not None else None, chip,
                          f"{clean_race(b['race'], b['town'])}, {b['year'] or 'year not given'}"
                          + (f": beat {n(b['beat'])} of {n(b['field'])}" if pct is not None else "")))
        w = sum(1 for r in rs if r["age_group_place"] == 1)
        m = sum(1 for r in rs if r["age_group_place"] and r["age_group_place"] <= 3)
        stats = [(str(len(rs)), "races" if len(rs) != 1 else "race")]
        if w:
            stats.append((str(w), "wins" if w != 1 else "win"))
        if m:
            stats.append((str(m), "medals" if m != 1 else "medal"))
        label = {0: "Under 10", 10: f"{His} teens"}.get(d, f"{His} {d}s")
        sub = f"Ages {ages[0]} to {ages[-1]} in the results" if ages else "In the results"
        lanes.append({"title": label, "sub": sub, "stats": stats, "times": times})

    bos = [b for b in D.get("boston") or [] if (b.get("official_s") or b.get("net_s"))]
    if bos:
        t = lambda b: b.get("official_s") or b.get("net_s")  # noqa: E731
        best_b = min(bos, key=t)
        first_b = min(bos, key=lambda b: b.get("race_year") or 9999)
        yrs = sorted(b["race_year"] for b in bos if b.get("race_year"))
        stats = [(str(len(bos)), "Bostons" if len(bos) != 1 else "Boston")]
        times = [("Best", t(best_b), None, str(best_b.get("race_year") or "best"),
                  f"Best Boston: {fmt_time(t(best_b))}, {best_b.get('race_year')}")]
        if first_b is not best_b:
            times.append(("First", t(first_b), None, str(first_b.get("race_year")),
                          f"First Boston: {fmt_time(t(first_b))}, {first_b.get('race_year')}"))
        sub = f"{yrs[0]} to {yrs[-1]}" if len(yrs) > 1 else (str(yrs[0]) if yrs else "")
        lanes.append({"title": "Boston", "sub": f"Boston Marathon finishes, {sub}", "stats": stats, "times": times})
    for i, L in enumerate(lanes):
        L["no"] = i + 1

    # ---- the header line ----
    ht = ind.get("hometown") or {}
    line = []
    # each item has a full and a short form; the page uses the short ones when the full line does not fit
    if ht.get("town"):
        line.append((esc(ht["town"] + (", Maine" if ht.get("state") in (None, "ME") else f", {ht['state']}")),
                     esc(ht["town"])))
    if card.get("born_year") and card.get("died_year"):
        line.append((f'{card["born_year"]} to {card["died_year"]}',) * 2)
    ages_all = sorted(r["age"] for r in good if r.get("age"))
    if good:
        s = f"<b>{len(good)}</b> finish{'es' if len(good) != 1 else ''}"
        full = s
        if ages_all:
            full += f", ages {ages_all[0]} to {ages_all[-1]}" if ages_all[0] != ages_all[-1] else f", age {ages_all[0]}"
        line.append((full, s))
    if wins:
        line.append((f"<b>{wins}</b> age-group win{'s' if wins != 1 else ''}", f"<b>{wins}</b> win{'s' if wins != 1 else ''}"))
    if aside:
        a = f'<span class="aside" tabindex="0" title="{esc(aside_note)}"><b>{len(aside)}</b> set aside</span>'
        line.append((a, a))
    if not good and bio_u:
        line.append((f"<b>{len(bio_u)}</b> time{'s' if len(bio_u) != 1 else ''} in the Hall story",
                     f"<b>{len(bio_u)}</b> time{'s' if len(bio_u) != 1 else ''}"))
    if not line:
        line.append((esc({"race": "A Maine race", "team": "A Maine team"}.get(kind, "Maine runner")),) * 2)

    # ---- the photo ----
    photos = []
    if story and story.get("photos"):
        vs = story["photos"]
        prim = next((v for v in vs if v["label"].lower().startswith("colour")), vs[0])
        orig = next((v for v in vs if v["label"].lower().startswith("original") and v is not prim), None)
        for v, fit in ((prim, ""), (orig, "scan")):
            if not v:
                continue
            slug = re.sub(r"[^a-z]+", "_", v["label"].lower()).strip("_")
            a = asset_copy(DATA / v["src"], f"{pid}_{slug}")
            if a:
                lab = "Colour" if v["label"].lower().startswith("colour") else v["label"]
                photos.append({"src": a, "label": lab, "fit": fit, "pos": 38,
                               "alt": f"{name}, {plain(story['title'])}" + (", the original scan" if fit else "")})
    if not photos:
        pv = PHOTO_VERSIONS.get(str(pid))
        src = DATA / pv["enhanced"] if pv else None
        if not src:
            loc = next((p for p in ind.get("photos") or [] if p.get("local")), None)
            src = DATA / loc["url"] if loc else None
        if src:
            a = asset_copy(src, str(pid))
            if a:
                cap = next((p.get("caption") for p in ind.get("photos") or [] if p.get("caption")), "")
                photos.append({"src": a, "label": "Photo", "fit": "", "pos": face_y(pid),
                               "alt": plain(cap) or f"{name}, from the Hall's site"})

    n_tiles = sum(len(t["items"]) for t in tabs if t["key"] in ("medals", "finishes"))
    return {"pid": pid, "name": name, "kind": kind, "class_year": ind.get("class_year") or card.get("class_year"),
            "his": his, "His": His, "line": line, "badges": ind.get("badges") or [], "tabs": tabs, "lanes": lanes,
            "story": story, "band_fact": band_fact, "photos": photos, "bio": card.get("bio") or "",
            "url": card.get("url") or "", "sparse": n_tiles < 4, "n_good": len(good), "n_aside": len(aside),
            "medals": len(medal_items), "wins": wins}


def lane_html(L: dict) -> str:
    stats = "".join(f'<div class="cap"><b class="num">{esc(v)}</b><span>{esc(k)}</span></div>' for v, k in L["stats"])
    trows = []
    for dist, ts, z, chip, note in L["times"]:
        hc = heat(z)
        chip_html = (f'<span class="hchip" style="--hc:{hc}" title="{esc(note)}">{esc(chip)}</span>' if hc else
                     f'<span class="hchip neutral" title="{esc(note)}">{esc(chip)}</span>')
        trows.append(f'<div class="trow"><span class="dist">{esc(dist)}</span>'
                     f'<span class="housing">{clock_svg(fmt_time(ts), f"{dist}, {fmt_time(ts)}")}</span>'
                     f'{chip_html}</div>')
    return (f'<section class="lane" aria-label="{esc(L["title"])}" title="{esc(L["sub"])}">'
            f'<div class="laneno" aria-hidden="true">{L["no"]}</div>'
            f'<h3>{esc(L["title"])}</h3><div class="caps">{stats}</div><div class="trows">{"".join(trows)}</div>'
            f'</section>')


def bio_paras(bio: str, limit: int = 1100) -> list[str]:
    out, total = [], 0
    for para in [p.strip() for p in plain(bio).split("\n") if p.strip()]:
        if total + len(para) > limit:
            sents = re.split(r"(?<=[.!?])\s+", para)
            keep = ""
            for s in sents:
                if total + len(keep) + len(s) > limit:
                    break
                keep += (" " if keep else "") + s
            if keep:
                out.append(keep)
            break
        out.append(para)
        total += len(para)
    return out or [plain(bio)[:limit]]


def render(M: dict, prefix: str) -> str:
    name, his, His = M["name"], M["his"], M["His"]
    story = M["story"]
    crests = "".join(crest_html(b) for b in M["badges"])
    honours = "".join(honour_row(b) for b in M["badges"])

    # the photo, or a bib-style name plate when there is none
    if M["photos"]:
        p0 = M["photos"][0]
        seg = ""
        if len(M["photos"]) > 1:
            seg = ('<div class="seg" role="group" aria-label="Photo version">' + "".join(
                f'<button aria-pressed="{"true" if i == 0 else "false"}" data-src="{prefix}{p["src"]}" '
                f'data-fit="{p["fit"]}" data-alt="{esc(p["alt"])}">{esc(p["label"])}</button>'
                for i, p in enumerate(M["photos"])) + "</div>")
        hero = (f'<div class="photo"><img id="ph" class="{p0["fit"]}" src="{prefix}{p0["src"]}" '
                f'style="object-position:50% {p0["pos"]}%" alt="{esc(p0["alt"])}">{seg}'
                f'<button class="ghost words" id="words">__WORDS__</button></div>')
        words_in_band = False
    else:
        hero = (f'<div class="plate" role="group" aria-label="{esc(name)}, Hall of Fame class of {M["class_year"]}">'
                f'<div class="plate-top">Maine Running Hall of Fame</div>'
                f'<div class="plate-name"><span class="fitname">{esc(name)}</span></div>'
                f'<div class="plate-foot"><span>Class of <b class="num">{M["class_year"]}</b></span>'
                f'<button class="ghost words2" id="words">__WORDS__</button></div>'
                f'<i></i><i></i><i></i><i></i></div>')
        words_in_band = False

    if story:
        title = re.sub(r",\s*\d{4}$", "", plain(story["title"]))
        words_label = f"{His} words" if story.get("quote") else "The story"
        band = (f'<div class="eyebrow">The story, {story.get("year") or ""}</div>'
                f'<h2 id="torch-h">{esc(title)}</h2><p class="clamp2">{esc(plain(story.get("summary") or ""))}</p>')
        src = story.get("sources") or []
        dialog = (f'<dialog id="wd" aria-labelledby="wd-h"><h2 id="wd-h">{esc(title)}</h2>'
                  + (f'<blockquote>{esc(plain(story["quote"]))}</blockquote>' if story.get("quote") else "")
                  + f'<p>{esc(plain(story.get("summary") or ""))}</p>'
                  + (f'<p>Source: {esc(plain(src[0]["text"]))}</p>' if src else "")
                  + '<button class="marker close" data-close="wd">Close</button></dialog>')
    else:
        words_label = "Read the story"
        band = ('<div class="eyebrow">From the Hall story</div>'
                f'<h2 id="torch-h" class="fact"><span class="fitfact">{esc(M["band_fact"] or name)}</span></h2>')
        paras = "".join(f"<p>{esc(p)}</p>" for p in bio_paras(M["bio"]))
        link = (f'<a class="ghost linkbtn" href="{esc(M["url"])}" target="_blank" rel="noopener">The full story on the '
                f"Hall's site</a>" if M["url"] else "")
        dialog = (f'<dialog id="wd" aria-labelledby="wd-h"><h2 id="wd-h">{esc(name)}, from the Hall story</h2>'
                  f'<div class="biotext">{paras}</div><div class="drow">'
                  f'<button class="marker close" data-close="wd">Close</button>{link}</div></dialog>')
    hero = hero.replace("__WORDS__", esc(words_label))
    band_btn = f'<button class="ghost" id="words">{esc(words_label)}</button>' if words_in_band else ""

    lanes = "".join(lane_html(L) for L in M["lanes"])
    pager = ('<div class="lpager"><button class="marker" id="lprev" aria-label="Earlier lanes">Earlier</button>'
             '<button class="marker" id="lnext" aria-label="Later lanes">Later</button></div>'
             if len(M["lanes"]) > 3 else "")
    strip = f'<div class="strip" id="strip"><div class="lanes">{lanes}</div>{pager}</div>' if M["lanes"] else ""

    torch_w = ("clamp(460px, 40vw, 800px)" if M["photos"] and M["sparse"] else "clamp(380px, 29vw, 570px)")
    tabs_js = [{k: t[k] for k in ("key", "label", "title", "items", "cols")} for t in M["tabs"]]
    if len(tabs_js) > 1:
        head = ('<div class="tabs" role="tablist" aria-label="What the shelf shows">' + "".join(
            f'<button role="tab" data-tab="{i}" aria-selected="{"true" if i == 0 else "false"}">{esc(t["label"])}'
            f'<b class="num">{len(t["items"])}</b></button>' for i, t in enumerate(tabs_js)) + "</div>")
    else:
        head = f'<h2 id="shelf-h">{esc(tabs_js[0]["title"]) if tabs_js else ""}</h2>'

    page = TEMPLATE
    for k, v in {
        "__TITLE__": esc(f"{name}, age-group trophy room"), "__CSS__": CSS.replace("__TORCH__", torch_w),
        "__CLASS__": esc(M["class_year"]), "__NAME__": esc(name),
        "__LINE__": "".join(f'<span data-full="{esc(f)}" data-short="{esc(sh)}">{f}</span>' for f, sh in M["line"]),
        "__CRESTS__": crests, "__HONOURS__": honours, "__NBADGE__": str(len(M["badges"])),
        "__SHELFHEAD__": head, "__HERO__": hero, "__BAND__": band + (f'<div class="row">{band_btn}</div>' if band_btn
                                                                     else ""),
        "__STRIP__": strip, "__DIALOG__": dialog, "__TABS__": json.dumps(tabs_js, ensure_ascii=False),
        "__HIS__": his, "__NOLANES__": "" if M["lanes"] else " nolanes",
        "__NOSHELF__": "" if tabs_js else " noshelf",
    }.items():
        page = page.replace(k, v)
    return page


def write(pid: int) -> dict:
    M = build(pid)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{pid}.html").write_text(render(M, "../assets/"), encoding="utf-8")
    if pid == BOB:
        (HERE / "times_C.html").write_text(render(M, "../app/assets/"), encoding="utf-8")
    return M


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--pid", type=int, action="append", help="one page id (repeat for more)")
    g.add_argument("--all", action="store_true", help="every inductee with a times file")
    a = ap.parse_args(argv)
    if a.all:
        pids = sorted(int(p.stem) for p in (DATA / "variants" / "times").glob("*.json"))
    else:
        pids = a.pid or [BOB]
    bad = []
    for pid in pids:
        try:
            M = write(pid)
            print(f"{pid:>7} {M['name'][:34]:<34} finishes {M['n_good']:>4} set aside {M['n_aside']:>3} medals "
                  f"{M['medals']:>3} tabs {','.join(t['key'] for t in M['tabs']):<28} lanes {len(M['lanes'])} "
                  f"photo {len(M['photos'])}")
        except Exception as e:  # report every failure, keep building the rest
            bad.append(pid)
            print(f"{pid:>7} FAILED {type(e).__name__}: {e}")
    print(f"built {len(pids) - len(bad)} of {len(pids)} into {OUT_DIR}" + (f"; failed {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
