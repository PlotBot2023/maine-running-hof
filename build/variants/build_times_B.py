"""Times B, "Track lanes to the finish": one inductee's card, for any of the 140 (variant times_B).

One lane per distance the runner has, a glowing heat dot per finish laid out as a beeswarm (dots never overlap), the
bests as race-clock capsules. With little on the lanes the bests become a wall of race clocks beside the photo and the
biography's notable lines; with no photo, a bib-style name plate.

Reads data/variants/times/<page_id>.json (mrhof/variant_data.py), data/cards.json, data/photo_versions.json,
data/variants/face_boxes.json and data/results/races_*.json. Writes build/app/times_B/<page_id>.html with its photo
copies in build/app/assets/ (named by page_id), and build/variants/times_B.html for Bob Payne (page_id 157).

Run: python -X utf8 build/variants/build_times_B.py --pid 157     (one inductee)
     python -X utf8 build/variants/build_times_B.py --all         (all 140)
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import html
import json
import math
import re
import statistics
from pathlib import Path

from PIL import Image

import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone_css import with_phone  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "build" / "variants"
APP = ROOT / "build" / "app"
PAGES = APP / "times_B"
ASSETS = APP / "assets"
BOB = 157

HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
CUTS = [-2.0, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.0]
MAX_LANES = 9            # nine lanes still fit 1366x768 at the 56 px floor; past that the rarest share one lane
FEW = 6                  # under six finishes on the lanes, the card shows the bests as clocks instead
STATES = {"ME": "Maine", "NH": "New Hampshire", "MA": "Massachusetts", "VT": "Vermont", "CT": "Connecticut",
          "RI": "Rhode Island", "NY": "New York", "PA": "Pennsylvania", "OH": "Ohio"}
# the biography's notable lines are shown only when their words are positive (the owner: "only positive and uplifting")
NOT_POSITIVE = re.compile(r"\b(bad|poor|weak|slow|slower|decline|declined|died|death|dead|illness|tuberculosis|"
                          r"injur\w*|disease|cancer|fail\w*|lost|last place|crippl\w*|arthritis|sick\w*|quit|struggl\w*|worst)\b", re.IGNORECASE)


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



from badge_marks import MARKS  # noqa: E402

GLYPHS = {
    # a Maine white pine: the founder planted the Hall
    "pine": '<path d="M50 18 L64 40 H57 L69 58 H60 L73 76 H54 V88 H46 V76 H27 L40 58 H31 L43 40 H36 Z"/>',
    # the Olympic torch, the chair and the foundry pour: shared with every badge style (badge_marks.py)
    "torch": MARKS["torch"],
    # the chair's gavel
    "gavel": '<g transform="rotate(-38 50 50)"><rect x="30" y="26" width="40" height="18" rx="4"/>'
             '<rect x="24" y="22" width="8" height="26" rx="2"/><rect x="68" y="22" width="8" height="26" rx="2"/>'
             '<rect x="46" y="44" width="8" height="40" rx="3"/></g><rect x="22" y="84" width="40" height="8" rx="3"/>',
    # the chair: a high-backed armchair with buttoned upholstery (the owner, 2026-11-29: "pic one should be a chair")
    "chair": MARKS["chair"],
    # the founder: a crucible tipped to pour into a mould that casts a star ("foundry cast that makes something")
    "foundry": MARKS["foundry"],
    # a five-point star: a national title
    "star": '<path d="M50.0 14.0 L60.0 40.2 L88.0 41.6 L66.2 59.3 L73.5 86.4 L50.0 71.0 L26.5 86.4 L33.8 59.3 '
            'L12.0 41.6 L40.0 40.2Z"/>',
    # a medal on a ribbon: a state title
    "medal": '<path d="M30 12 H46 L56 40 H40 Z"/><path d="M70 12 H54 L44 40 H60 Z"/>'
             '<circle cx="50" cy="64" r="24"/><circle cx="50" cy="64" r="14" fill="#101A16"/>'
             '<circle cx="50" cy="64" r="8"/>',
    # a stopwatch: a course record
    "watch": '<rect x="43" y="10" width="14" height="9" rx="2"/><rect x="47" y="17" width="6" height="8"/>'
             '<circle cx="50" cy="56" r="32"/><circle cx="50" cy="56" r="24" fill="#101A16"/>'
             '<path d="M48 36 H52 V56 L64 64 L62 67 L48 58 Z"/>',
    # a lightning bolt: a record set
    "bolt": '<path d="M58 10 L24 58 H46 L38 92 L76 40 H54 Z"/>',
    # the Hall: a pediment over four columns
    "hall": '<path d="M50 12 L88 34 H12 Z"/><rect x="16" y="38" width="10" height="40"/><rect x="34" y="38" width="10" '
            'height="40"/><rect x="56" y="38" width="10" height="40"/><rect x="74" y="38" width="10" height="40"/>'
            '<rect x="10" y="80" width="80" height="10" rx="2"/>',
    # a key: a seat on the board
    "key": '<circle cx="34" cy="38" r="20"/><circle cx="34" cy="38" r="9" fill="#101A16"/>'
           '<path d="M48 50 L84 86 L76 92 L70 86 L64 92 L58 86 L64 80 L42 58 Z"/>',
    # a lighthouse: New England
    "light": '<path d="M44 26 H56 L62 86 H38 Z"/><rect x="40" y="16" width="20" height="8" rx="2"/>'
             '<path d="M50 4 L58 14 H42 Z"/><path d="M62 18 L90 10 V28 Z" opacity=".7"/>'
             '<path d="M38 18 L10 10 V28 Z" opacity=".7"/><rect x="28" y="86" width="44" height="8" rx="2"/>',
    # the five rings
    "rings": '<g fill="none" stroke="#F5F1EA" stroke-width="6"><circle cx="24" cy="42" r="15"/><circle cx="50" cy="42" '
             'r="15"/><circle cx="76" cy="42" r="15"/><circle cx="37" cy="60" r="15"/><circle cx="63" cy="60" r="15"/></g>',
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



BADGE_LOOK = {   # name: (shape, hue, glyph, tier, the word under the crest)
    "Founder": ("shield", "#E3B655", "foundry", "strong", "Founder"),
    "Olympic Torchbearer": ("gem", "#F0C766", "torch", "elite", "Torchbearer"),
    "Olympian": ("gem", "#F0C766", "rings", "elite", "Olympian"),
    "Chair": ("hex", "#D99A5B", "chair", "good", "Chair"),
    "Board": ("hex", "#6FA9C9", "key", "good", "Board"),
    "National Champion": ("shield", "#7FC8E8", "star", "strong", "National champion"),
    "New England Champion": ("hex", "#7FC8E8", "light", "good", "New England champion"),
    "State Champion": ("shield", "#8FD29A", "medal", "good", "State champion"),
    "All-American": ("shield", "#9DB8F0", "star", "good", "All-American"),
    "Record Setter": ("gem", "#F2A3C4", "bolt", "strong", "Record setter"),
    "Course Record": ("hex", "#F2A3C4", "watch", "good", "Course record"),
    "Another Hall of Fame": ("shield", "#D8C3A0", "hall", "good", "Another Hall of Fame"),
}
DEFAULT_LOOK = ("hex", "#D8C3A0", "star", "good", None)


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


# ── the distances: one canonical key per distance, a sign for its lane, its length for the order of the lanes ──
def canon(dist: str) -> str:
    d = re.sub(r"\s+", " ", (dist or "").strip())
    lo = d.lower()
    if not d:
        return ""
    if lo in ("mile", "1 mile", "one mile"):
        return "1 mile"
    if lo in ("half marathon", "half-marathon"):
        return "Half marathon"
    if lo == "marathon":
        return "Marathon"
    m = re.fullmatch(r"([\d.]+) miles?", lo)
    if m:
        return f"{m.group(1)} mile"
    return d


def sign(key: str) -> str:
    if key == "1 mile":
        return "Mile"
    m = re.fullmatch(r"([\d.]+) mile", key)
    if m:
        return f"{m.group(1)} miles"
    if key == "Other":
        return "Other distances"
    return key or "Distance not given"


def km_of(key: str, fallback: float | None = None) -> float:
    if fallback:
        return float(fallback)
    m = re.fullmatch(r"([\d.]+) mile", key)
    if m:
        return float(m.group(1)) * 1.609
    m = re.fullmatch(r"([\d.,]+)\s*(K|km|m|meters|yards)", key, re.IGNORECASE)
    if m:
        v = float(m.group(1).replace(",", ""))
        u = m.group(2).lower()
        return v if u in ("k", "km") else v / 1000 if u in ("m", "meters") else v * 0.0009144
    return {"Half marathon": 21.0975, "Marathon": 42.195, "880": 0.805}.get(key, 999.0)


def result_words(r: dict) -> str:
    return f"Beat {r['beat']:,} of {r['field']:,}" if r["beat"] else f"Finished, a field of {r['field']:,}"


def inv_norm(p: float) -> float:
    """The z of a share beaten, for Boston rows where only the place and the field are printed."""
    p = min(max(p, 0.001), 0.999)
    return statistics.NormalDist().inv_cdf(p)


def age_words(ag: str, age: int | None) -> str:
    """'60 to 69' -> 'the 60s'; a printed group kept as printed otherwise."""
    m = re.match(r"\s*(\d+)", ag or "")
    if m:
        return f"the {int(m.group(1)) // 10 * 10}s" if int(m.group(1)) >= 20 else f"the {ag.strip()} group"
    if ag:
        return f"the {ag.strip()} group"
    if age:
        return f"the {age // 10 * 10}s" if age >= 20 else "the under-20s"
    return ""


# ── the photo: the enhanced copy where there is one, the face kept in the crop ──
def photo_for(pid: int, insp: dict, versions: dict, faces: dict) -> dict | None:
    srcrel = None
    pv = versions.get(str(pid))
    local = [p for p in insp.get("photos") or [] if p.get("local") and (DATA / p["url"]).exists()]
    if pv and (DATA / pv["enhanced"]).exists():
        srcrel = pv["enhanced"]
    elif local:
        srcrel = local[0]["url"]
    if not srcrel:
        return None
    first = (insp.get("photos") or [{}])[0]
    cap = (first.get("caption") or "").strip()
    alt = (first.get("alt") or "").strip()
    if " " not in alt:
        alt = f"Photo of {insp['name']}"
    pos = "50% 22%"
    fb = faces.get(srcrel) or faces.get(pv["original"] if pv else "") or {}
    if fb.get("faces"):
        meta = fb.get("meta") or []
        k = max(range(len(fb["faces"])), key=lambda j: (meta[j].get("weight", 0) if j < len(meta) else 0))
        x, y, w, h = fb["faces"][k]
        pos = f"{100 * min(1, max(0, x + w / 2)):.0f}% {100 * min(0.6, max(0, y + h / 2 - 0.04)):.0f}%"
    ASSETS.mkdir(parents=True, exist_ok=True)
    dst = ASSETS / f"{pid}.jpg"
    im = Image.open(DATA / srcrel).convert("RGB")
    im.thumbnail((1000, 1100))
    im.save(dst, quality=86)
    return {"file": dst.name, "cap": cap, "alt": alt, "pos": pos}


def story_photos(pid: int, story: dict) -> list[dict]:
    out = []
    for n, p in enumerate(story.get("photos") or ([{"label": "Photo", "src": story["photo"], "note": ""}]
                                                  if story.get("photo") else [])):
        srcp = DATA / p["src"]
        if not srcp.exists():
            continue
        dst = ASSETS / f"{pid}_story_{n}.jpg"
        im = Image.open(srcp).convert("RGB")
        im.thumbnail((1000, 1100))
        im.save(dst, quality=86)
        out.append({"label": p.get("label") or f"Photo {n + 1}", "file": dst.name,
                    "note": (p.get("note") or "").replace("&", "and")})
    return out


def load(pid: int, by_date: dict, cards: dict, versions: dict, faces: dict) -> dict:
    src = json.loads((DATA / "variants" / "times" / f"{pid}.json").read_text(encoding="utf8"))
    insp = src["inductee"]
    card = cards.get(pid, {})
    name = insp["name"]

    # the lifetime records from the biography (the file's plausible mark decides what counts)
    bio = [b for b in src.get("bio_times") or [] if b.get("plausible") and b.get("time_s")]
    life: dict[str, dict] = {}
    for b in bio:
        key = canon(b["distance_text"])
        if key and (key not in life or b["time_s"] < life[key]["time_s"]):
            life[key] = b

    # the finishes: the results books, one per printed line (repeats merged), and Boston
    seen, rows, repeats, set_aside = set(), [], 0, []
    for r in src.get("volume_finishes") or []:
        k = (r["race"], r.get("date"), r["time_s"])
        if k in seen:
            repeats += 1
            continue
        seen.add(k)
        town = display_town(r.get("town", ""))
        d = dt.date.fromisoformat(r["date"]) if r.get("date") else None
        agp, agf = r.get("age_group_place"), r.get("age_group_field")
        aw = age_words(r.get("age_group") or "", r.get("age"))
        row = {
            "race": display_race(full_name(r["race"], r.get("date"), by_date), town), "town": town,
            "year": r.get("year") or (d.year if d else None), "lane": canon(r.get("distance", "")),
            "date": f"{d:%B} {d.day}, {d.year}" if d else "", "doy": (d.timetuple().tm_yday if d else 183),
            "time_s": r["time_s"], "time": clock(r["time_s"]), "age": r.get("age"),
            "field": r.get("field"), "beat": r.get("beat"), "place": None,
            "z": r.get("z_vs_field"), "ag": (f"{ordinal(agp)} of {agf} in {aw}" if agp and agf and aw else ""),
            "km": r.get("km"), "why": r.get("set_aside_why"),
        }
        (rows if r.get("plausible") else set_aside).append(row)
    for b in src.get("boston") or []:
        place, field = b.get("overall_place"), b.get("overall_field")
        pairs = [(int(a), int(c)) for a, c in re.findall(r"(\d+)\s*/\s*(\d+)", b.get("line") or "")]
        agp = b.get("age_group_place")
        agf = pairs[2][1] if len(pairs) >= 3 and pairs[2][0] == agp else None
        aw = age_words(b.get("age_group") or "", b.get("age"))
        beat = field - place if (place and field) else None
        rows.append({
            "race": "Boston Marathon", "town": "Boston", "year": b["race_year"], "lane": "Marathon",
            "date": f"April {b['race_year']}", "doy": 108, "time_s": b["official_s"], "time": clock(b["official_s"]),
            "age": b.get("age"), "field": field, "beat": beat, "place": place,
            "z": inv_norm(beat / field) if beat is not None and field else None,
            "ag": (f"{ordinal(agp)} of {agf} in {aw}" if agp and agf and aw else ""), "km": 42.195, "why": None,
            "boston": True,
        })
    for r in rows + set_aside:
        r["pct"] = round(100 * r["beat"] / r["field"]) if r.get("field") and r.get("beat") is not None else None
        r["heat"] = heat_i(r["z"]) if r["pct"] is not None else None

    kept = [r for r in rows if r["lane"] and r["year"]]
    no_dist = [r for r in rows if not r["lane"] or not r["year"]]

    # the lanes: the distances the runner has, shortest first; past nine, the rarest share one lane
    counts: dict[str, int] = {}
    kms: dict[str, float] = {}
    for r in kept:
        counts[r["lane"]] = counts.get(r["lane"], 0) + 1
        kms.setdefault(r["lane"], km_of(r["lane"], r.get("km")))
    keys = sorted(counts, key=lambda k: kms[k])
    if len(keys) > MAX_LANES:
        top = set(sorted(keys, key=lambda k: (-counts[k], kms[k]))[:MAX_LANES - 1])
        for r in kept:
            if r["lane"] not in top:
                r["dist"] = sign(r["lane"])
                r["lane"] = "Other"
        keys = [k for k in keys if k in top] + ["Other"]
    for r in kept:
        r.setdefault("dist", sign(r["lane"]))
    for r in no_dist + set_aside:
        r["dist"] = sign(r["lane"]) if r["lane"] else "Distance not given"
    for i, r in enumerate(sorted(kept, key=lambda r: (r["year"], r["doy"]))):
        r["i"] = i
    kept.sort(key=lambda r: r["i"])
    max_beat = max([r["beat"] for r in kept if r.get("beat")] or [1])

    lanes_out = []
    for n, key in enumerate(keys, 1):
        dots = [r for r in kept if r["lane"] == key]
        since = min(dots, key=lambda r: r["time_s"]) if key != "Other" else None
        if since:
            since["best"] = True
        lr = life.get(key) if key != "Other" else None
        if lr and since and lr["time_s"] >= since["time_s"]:
            lr = None                                   # the results already hold the lifetime best
        lanes_out.append({
            "n": n, "key": key, "label": sign(key), "count": len(dots),
            "since": ({"time": since["time"], "l1": f"Age {since['age']}" if since.get("age") else str(since["year"]),
                       "l2": str(since["year"]) if since.get("age") else "",
                       "aria": f"best in the results, {since['time']}, {since['year']}"} if since else None),
            "life": ({"time": clock(lr["time_s"]), "l1": "Lifetime", "l2": "record",
                      "aria": f"lifetime record, {clock(lr['time_s'])}" + (f", {lr['event']}" if lr.get("event") else "")}
                     if lr else None),
            "other": (len({r["dist"] for r in dots}) if key == "Other" else None),
        })

    # the clocks for a card with little on the lanes: every finish and every biography time, best of each first
    tiles = []
    for r in kept + no_dist:
        key = canon(r["dist"]) if r.get("lane") == "Other" else r.get("lane") or ""
        tiles.append({"key": key, "time_s": r["time_s"], "time": r["time"], "title": r["race"], "year": r["year"],
                      "sub": (result_words(r) if r.get("pct") is not None
                              else f"Place {r['place']:,}" if r.get("place") else ""),
                      "heat": r.get("heat"), "src": "Boston results" if r.get("boston") else "Results books"})
    for b in bio:
        key = canon(b["distance_text"])
        if any(t["key"] == key and abs(t["time_s"] - b["time_s"]) <= 1 for t in tiles):
            continue
        tiles.append({"key": key, "time_s": b["time_s"], "time": clock(b["time_s"]),
                      "title": tidy_case(b.get("event") or "") or ("Personal record" if b.get("pr") else "From the biography"),
                      "year": b.get("year"), "sub": (f"{ordinal(b['place'])} place" if b.get("place") else ""),
                      "heat": None, "src": "The Hall's biography"})
    bestk: dict[str, dict] = {}
    for t in tiles:
        if t["key"] and (t["key"] not in bestk or t["time_s"] < bestk[t["key"]]["time_s"]):
            bestk[t["key"]] = t
    for t in bestk.values():
        t["best"] = True
    tiles.sort(key=lambda t: (not t.get("best"), km_of(t["key"]) if t["key"] else 9999, t["time_s"]))
    for t in tiles:
        t["dist"] = sign(t["key"]) if t["key"] else "Race time"
        t.pop("key")
        t.pop("time_s")

    mode = "lanes" if len(kept) >= FEW else "few"
    years = sorted({r["year"] for r in kept})
    if years:
        y0, y1 = years[0], years[-1] + 1
        while y1 - y0 < 6:                         # a short career still gets a readable axis, centred on it
            if (y1 - y0) % 2:
                y1 += 1
            else:
                y0 -= 1
    else:
        y0, y1 = 2000, 2006
    ages = [r["age"] for r in kept if r.get("age")]       # set-aside lines often carry a misprinted age

    # the crests, the story, the facts and the biography's notable lines: all from the data
    crests = []
    for b in insp.get("badges") or card.get("badges") or []:
        shape, hue, glyph, tier, short = BADGE_LOOK.get(b["name"], DEFAULT_LOOK)
        short = short or b["name"]
        why = b.get("why", "").replace("&", "and")
        crests.append(f'<li class="crest" title="{html.escape(b["name"] + ": " + why)}" aria-label="{html.escape(b["name"] + ", " + why)}">'
                      f'<span class="cr">{crest_svg(shape, hue, glyph, tier)}</span><span class="cr-nm">{html.escape(short)}</span></li>')
    stories = insp.get("stories") or card.get("stories") or []
    story = stories[0] if stories else None
    facts = []
    ht = insp.get("hometown") or card.get("hometown")
    if ht and ht.get("town"):
        facts.append(("Born in" if ht.get("kind") == "birthplace" else "Hometown",
                      f'{ht["town"]}, {STATES.get(ht.get("state") or "", ht.get("state") or "Maine")}'))
    hs = insp.get("high_schools") or card.get("high_schools") or []
    cols = [c for c in card.get("colleges") or [] if c.get("reader") == "claude"] or card.get("colleges") or []
    if hs:
        facts.append(("School", hs[0]["name"]))
    if cols:
        facts.append(("College", cols[0]["name"]))
    if card.get("clubs"):
        facts.append(("Club", card["clubs"][0]["name"]))
    notable = [re.sub(r"\s+", " ", n).strip() for n in card.get("notable") or [] if n and not NOT_POSITIVE.search(n)]

    return {
        "pid": pid, "name": name, "class_year": insp.get("class_year") or card.get("class_year"),
        "kind": card.get("kind", "person"), "mode": mode,
        "founder": any(b["name"] == "Founder" for b in insp.get("badges") or []),
        "photo": photo_for(pid, insp, versions, faces), "crests": crests, "story": story,
        "story_photos": story_photos(pid, story) if story else [], "facts": facts[:2],
        "notable": notable, "lanes": lanes_out, "kept": kept, "rows": rows, "no_dist": no_dist, "set_aside": set_aside,
        "repeats": repeats, "max_beat": max_beat, "y0": y0, "y1": y1, "tiles": tiles, "ages": ages,
        "n_finishes": len(rows) + len(set_aside), "n_bio": len(bio),
    }


def lanes_section(m: dict) -> str:
    """The right column with enough finishes: one lane per distance."""
    lanes_html = []
    for L in m["lanes"]:
        lanes_html.append(
            f'<div class="lane" data-lane="{html.escape(L["key"])}" style="--li:{L["n"]};flex-grow:{1 + 0.5 * min(1, L["count"] / 25):.2f}">'
            f'<div class="lh"><span class="ln" aria-hidden="true">{L["n"]}</span><span class="sign">{html.escape(L["label"])}</span></div>'
            f'<div class="tr" role="group" aria-label="{html.escape(L["label"])}, {L["count"]} finishes"><span class="cl" aria-hidden="true"></span></div>'
            f'<div class="fin" aria-hidden="true"></div>'
            f'<div class="cap" data-lane="{html.escape(L["key"])}"></div></div>')
    has_life = any(L["life"] for L in m["lanes"])
    seg = ('<div class="seg" role="group" aria-label="Best time shown at the right">'
           '<button class="btn" type="button" data-mode="since" aria-pressed="true">In the results</button>'
           '<button class="btn" type="button" data-mode="life" aria-pressed="false">Lifetime</button></div>') if has_life else ""
    ages = m["ages"]
    years = sorted({r["year"] for r in m["kept"]})
    cap = f"Ages {min(ages)} to {max(ages)}" if ages else f"{years[0]} to {years[-1]}"
    nf = any(r["pct"] is None for r in m["kept"])
    nf_key = '<span class="eg nf" aria-hidden="true"></span><span class="w">Place only</span>' if nf else ""
    sa = len(m["set_aside"])
    return f"""<section class="glass race" aria-label="Races by distance">
    <div class="head">
      <h2 class="ttl">Races by distance<small>{cap}. Tap a dot for the race.</small></h2>
      <div class="ctl">{seg}<button class="btn" id="tableBtn" type="button" aria-haspopup="dialog">Table</button></div>
    </div>
    <div class="legend" aria-label="How to read the dots">
      <span class="w">Further back</span>
      <span class="tray" aria-hidden="true" id="tray"></span>
      <span class="w">Far ahead</span>
      <span class="eg" aria-hidden="true">96</span><span class="w">percent beaten</span>{nf_key}
      <span class="w wide">Bigger dot, more runners beaten</span>
    </div>
    <div class="lanes" id="lanes">{"".join(lanes_html)}</div>
    <div class="axis" aria-hidden="true">
      <span class="aside" title="Printed times that do not fit the race are left off the lanes and the bests"><span>{f"{sa} set aside" if sa else ""}</span></span>
      <div class="yrs" id="yrs"></div><span></span><span class="bt" id="btLabel">Best in the results</span>
    </div>
    <div class="ov" id="plateOv" role="dialog" aria-modal="true" aria-labelledby="pTitle"></div>
    <div class="ov" id="tableOv" role="dialog" aria-modal="true" aria-labelledby="tTitle"></div>
  </section>"""


def few_section(m: dict) -> str:
    """The right column with little on the lanes: the bests as race clocks, and the biography's notable lines."""
    nb, nf = m["n_bio"], len(m["rows"])
    parts = []
    if nf:
        parts.append(f"{nf} finish{'es' if nf != 1 else ''} in the results")
    if nb:
        parts.append(f"{nb} time{'s' if nb != 1 else ''} from the Hall's biography")
    sub = " and ".join(parts) + "." if parts else "The Hall's biography."
    tiles = bool(m["tiles"])
    notes = bool(m["notable"])
    title = "Best times" if tiles else "In the Hall's words"
    table_btn = '<button class="btn" id="tableBtn" type="button" aria-haspopup="dialog">Table</button>' if tiles else ""
    clocks = ('<div class="clocks" id="clocks"></div>'
              '<div class="pager" id="cPager"></div>') if tiles else ""
    notes_html = ('<div class="well notes" id="notesWell"><h3 class="nt-h">From the Hall\'s biography</h3>'
                  '<ul class="nt" id="noteList"></ul><div class="pager" id="nPager"></div></div>') if notes else ""
    facts = facts_html(m)
    rows = (["auto"] + (["minmax(0,1.5fr)", "auto"] if tiles else []) + (["auto"] if facts else [])
            + (["minmax(0,1fr)"] if notes else []))
    return f"""<section class="glass race few-r" aria-label="Best times" style="grid-template-rows:{" ".join(rows)}">
    <div class="head">
      <h2 class="ttl">{title}<small>{html.escape(sub)}</small></h2>
      <div class="ctl">{table_btn}</div>
    </div>
    {clocks}{facts}{notes_html}
    <div class="ov" id="tableOv" role="dialog" aria-modal="true" aria-labelledby="tTitle"></div>
  </section>"""


def facts_html(m: dict) -> str:
    facts = "".join(f'<div class="well fact"><span class="k">{html.escape(k)}</span>'
                    f'<span class="v fit" data-lines="2" data-min="22">{html.escape(v)}</span></div>' for k, v in m["facts"])
    return f'<div class="facts" style="--fc:{len(m["facts"])}">{facts}</div>' if facts else ""


def who_section(m: dict, prefix: str) -> str:
    """The left column: the photo (or a bib-style name plate), the name, the crests, the story and the facts."""
    name = html.escape(m["name"])
    cls = f'Class of <b>{m["class_year"]}</b>' + (", the founder" if m["founder"] else "") if m["class_year"] else ""
    nfin = m["n_finishes"]
    bib = (f'<div class="bib" role="img" aria-label="{nfin} race finishes in the results">'
           f'<span class="strip">Finishes</span><span class="big">{nfin}</span>'
           f'<i class="pin a"></i><i class="pin b"></i><i class="pin c"></i><i class="pin d"></i></div>') if nfin else ""
    ph = m["photo"]
    if ph:
        capt = f'<span class="ph-cap">{html.escape(ph["cap"])}</span>' if ph["cap"] else ""
        top = (f'<div class="photo"><img src="{prefix}{ph["file"]}" alt="{html.escape(ph["alt"])}" '
               f'style="object-position:{ph["pos"]}">{capt}{bib}</div>'
               f'<div class="band"><div><h1 class="nm fit" data-lines="2">{name}</h1><span class="cls">{cls}</span></div></div>')
    else:
        num, lab = (nfin, "Finishes") if nfin else (m["n_bio"], "Times on record") if m["n_bio"] else (None, "")
        foot = (f'<span class="pb-foot"><span class="pb-k">{lab}</span><span class="pb-n">{num}</span></span>'
                if num else '<span class="pb-foot"><span class="pb-k">Maine Running Hall of Fame</span></span>')
        top = (f'<div class="nameplate" role="img" aria-label="{name}, {html.escape(cls.replace("<b>", "").replace("</b>", ""))}">'
               f'<span class="pb-strip">{cls or "Maine Running Hall of Fame"}</span>'
               f'<h1 class="pb-name fit" data-lines="4">{name}</h1>{foot}<span class="pb-tape" aria-hidden="true"></span>'
               f'<i class="pin a"></i><i class="pin b"></i><i class="pin c"></i><i class="pin d"></i></div>')
    crests = (f'<ul class="crests" aria-label="Badges" style="--n:{min(3, len(m["crests"]))}">{"".join(m["crests"])}</ul>'
              if m["crests"] else "")
    story = ""
    if m["story"]:
        story = (f'<div class="well story"><div class="tt"><b>{html.escape(m["story"]["title"])}</b></div>'
                 f'<button class="btn" id="storyBtn" type="button">The story</button></div>')
    facts = facts_html(m) if m["mode"] == "lanes" else ""
    return f'<section class="glass who" aria-label="{name}">{top}{crests}{story}{facts}</section>'


SHORT_SRC = {"The Hall's biography": "Biography", "Results books": "Results", "Boston results": "Boston"}


def page_data(m: dict, prefix: str) -> dict:
    if m["mode"] == "lanes":
        dots = [{k: r.get(k) for k in ("i", "lane", "dist", "year", "doy", "race", "town", "date", "time", "age",
                                        "field", "beat", "place", "pct", "z", "heat", "ag", "best")} for r in m["kept"]]
        table = {"title": "Every finish", "note": f'{len(m["rows"])} finishes. {len(m["set_aside"])} printed times set aside',
                 "cols": [["Year", "8%"], ["Distance", "14%"], ["Race", ""], ["Time", "10%"], ["Result", "18%"],
                          ["Age group", "15%"]],
                 "rows": [{"c": [r["year"] or "Unlisted", r["dist"], r["race"], r["time"],
                                 (result_words(r) if r["pct"] is not None
                                  else f'Place {r["place"]:,}' if r.get("place") else "Not printed"),
                                 re.sub(r" in .*", "", r["ag"]) or "Not printed"], "h": r["heat"], "hc": 4}
                          for r in sorted(m["rows"], key=lambda r: ((r["year"] or 9999), r["doy"]))]}
    else:
        dots = []
        table = {"title": "Every time on record", "note": f'{len(m["tiles"])} times',
                 "cols": [["Distance", "15%"], ["Time", "12%"], ["Race or event", ""], ["Year", "10%"],
                          ["Result", "18%"], ["From", "15%"]],
                 "rows": [{"c": [t["dist"], t["time"], t["title"], t["year"] or "Not given", t["sub"] or "Finished",
                                 SHORT_SRC.get(t["src"], t["src"])], "h": t["heat"], "hc": 4} for t in m["tiles"]]}
    st = m["story"]
    story = None
    if st:
        story = {"title": st["title"], "summary": re.sub(r"\s+", " ", st.get("summary", "").replace("&", " and ")),
                 "quote": st.get("quote", ""), "who": m["name"],
                 "source": ((st.get("sources") or [{}])[0].get("text") or "").replace("&", "and"),
                 "alt": (m["photo"] or {}).get("alt", m["name"]),
                 "versions": [{"label": v["label"], "src": prefix + v["file"], "note": v["note"]} for v in m["story_photos"]]}
        story["summary"] = story["summary"].replace("AT  and  T", "AT and T")
    return {"mode": m["mode"], "name": m["name"], "lanes": m["lanes"] if m["mode"] == "lanes" else [], "dots": dots,
            "table": table, "maxBeat": m["max_beat"], "y0": m["y0"], "y1": m["y1"], "heat": HEAT,
            "tiles": m["tiles"], "oneSrc": len({t["src"] for t in m["tiles"]}) == 1, "notable": m["notable"], "story": story}


def render(m: dict, prefix: str) -> str:
    right = lanes_section(m) if m["mode"] == "lanes" else few_section(m)
    data = page_data(m, prefix)
    body_cls = " ".join(c for c in ("few" if m["mode"] == "few" else "", "" if m["photo"] else "nophoto") if c)
    return (TEMPLATE
            .replace("@@CONTOURS@@", contours_svg())
            .replace("@@GRAIN@@", grain_svg())
            .replace("@@TITLE@@", html.escape(f'{m["name"]}, races by distance. Maine Running Hall of Fame'))
            .replace("@@BODYCLASS@@", body_cls)
            .replace("@@WHO@@", who_section(m, prefix))
            .replace("@@RIGHT@@", right)
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))


def all_pids() -> list[int]:
    return sorted(int(Path(f).stem) for f in glob.glob(str(DATA / "variants" / "times" / "*.json")))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--pid", type=int, action="append", help="a page_id (repeat for more)")
    g.add_argument("--all", action="store_true", help="all 140 inductees")
    a = ap.parse_args()
    pids = all_pids() if a.all else (a.pid or [BOB])
    cards = {c["page_id"]: c for c in json.loads((DATA / "cards.json").read_text(encoding="utf8"))["cards"]}
    versions = json.loads((DATA / "photo_versions.json").read_text(encoding="utf8"))
    fpath = DATA / "variants" / "face_boxes.json"
    faces = json.loads(fpath.read_text(encoding="utf8")) if fpath.exists() else {}
    by_date = race_names()
    PAGES.mkdir(parents=True, exist_ok=True)
    built = 0
    for pid in pids:
        m = load(pid, by_date, cards, versions, faces)
        (PAGES / f"{pid}.html").write_text(with_phone(render(m, "../assets/"), "times_B"), encoding="utf8")
        if pid == BOB:
            (OUT / "times_B.html").write_text(with_phone(render(m, "../app/assets/"), "times_B"), encoding="utf8")
        built += 1
        print(f"{pid:>7} {m['mode']:<5} lanes {len(m['lanes']):>2} dots {len(m['kept']):>3} clocks {len(m['tiles']):>3} "
              f"set aside {len(m['set_aside']):>2} photo {'yes' if m['photo'] else 'no '} {m['name']}")
    print(f"built {built} of {len(pids)}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>@@TITLE@@</title>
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
.who{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr);grid-auto-rows:auto;gap:12px}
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
.crests{list-style:none;margin:0;padding:6px 4px;display:grid;grid-template-columns:repeat(var(--n,3),minmax(0,1fr));gap:4px 8px;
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
.facts{display:grid;grid-template-columns:repeat(var(--fc,2),minmax(0,1fr));gap:10px}
.fact .v{overflow-wrap:break-word}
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
.legend:has(.eg.nf) .wide{display:none !important}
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
/* ── every shape of card: a name that fits, a bib-style plate with no photo, a field not printed, the clocks wall ── */
.nm.fit{white-space:normal;overflow-wrap:break-word}
.pill .cnt{flex:none;margin-left:auto;font:700 calc(var(--clockh) * 1.15)/1 var(--num);color:#FBF6EC;text-shadow:0 0 6px rgba(251,246,236,.6)}
.dot.nf .d{background:radial-gradient(circle at 38% 30%, rgba(255,255,255,.18), transparent 46%), #1A2420;
  box-shadow:inset 0 0 0 3px var(--sand), 0 0 0 1px rgba(255,255,255,.25), 0 0 14px -4px var(--sand), 0 4px 6px rgba(0,0,0,.6)}
.dot.nf.best .d{box-shadow:inset 0 0 0 3px var(--sand), 0 0 0 3px #0A1222, 0 0 0 6px var(--sand), 0 4px 6px rgba(0,0,0,.6)}
.legend .eg.nf{background:#1A2420;box-shadow:inset 0 0 0 3px var(--sand)}
.nameplate{position:relative;min-height:0;display:flex;flex-direction:column;border-radius:14px;color:#13201A;overflow:hidden;
  background:linear-gradient(180deg,#F4ECDF,#E2D4BE);box-shadow:0 0 0 3px #0B120F,0 18px 36px -12px rgba(0,0,0,.8),inset 0 -3px 0 rgba(0,0,0,.1)}
.pb-strip{display:block;background:linear-gradient(180deg,var(--ever2),var(--ever));color:var(--ink);text-align:center;
  font:700 calc(var(--fs) + 4px)/1.1 var(--sans);padding:18px 48px 16px;border-bottom:4px solid #0B120F}
.pb-strip b{font-family:var(--num);font-size:calc(var(--fs) + 10px)}
.pb-name{flex:1;min-height:0;margin:0;display:flex;align-items:center;justify-content:center;text-align:center;padding:8px 34px;
  font:700 72px/1.06 var(--serif);color:#13201A;overflow:hidden;overflow-wrap:break-word}
.pb-foot{display:flex;align-items:baseline;justify-content:center;gap:18px;padding:0 20px 34px}
.pb-k{font:700 var(--fs)/1 var(--sans);color:#33423A}
.pb-n{font:700 var(--hero)/1 var(--num);font-variant-numeric:tabular-nums;color:#0E1813}
.pb-tape{position:absolute;left:0;right:0;bottom:12px;height:10px;background:repeating-linear-gradient(90deg,#F5F1EA 0 18px,var(--link) 18px 36px);opacity:.9}
.nameplate .pin{width:16px;height:16px;z-index:2}
.nameplate .pin.a{left:16px;top:16px}.nameplate .pin.b{right:16px;top:16px}
.nameplate .pin.c{left:16px;bottom:32px}.nameplate .pin.d{right:16px;bottom:32px}
body.few{--lw:clamp(440px, 36vw, 700px)}
body.few .nm{font-size:calc(var(--name) + 6px)}
.few-r{display:grid;grid-template-columns:minmax(0,1fr);gap:var(--rgap)}
.few-r{position:relative}
.few-r > .ov{position:absolute;inset:var(--pad);z-index:10}
.clocks{min-height:0;display:grid;gap:14px}
.ck{position:relative;min-width:0;min-height:0;display:flex;flex-direction:column;justify-content:center;gap:8px;padding:12px 18px 14px;border-radius:14px;overflow:hidden;
  background:linear-gradient(180deg,#0C1411,#0F1815);box-shadow:inset 0 4px 14px rgba(0,0,0,.75), inset 0 -1px 0 rgba(245,241,234,.06), 0 0 0 1px rgba(221,196,165,.18)}
.ck::after{content:"";position:absolute;right:0;top:0;bottom:0;width:12px;opacity:.75;
  background:conic-gradient(#F5F1EA 25%, #121A17 0 50%, #F5F1EA 0 75%, #121A17 0) 0 0/12px 12px}
.ck-top{display:flex;align-items:center;gap:10px;padding-right:12px}
.ck .sign{flex:none;padding:4px 16px}
.ck-best{flex:none;padding:6px 14px;border-radius:999px;font:700 var(--fs-s)/1 var(--sans);color:#13201A;
  background:linear-gradient(180deg,#F3D98A,#D9B055);border:2px solid #0A1222;box-shadow:0 0 12px -3px #E3B655, inset 0 1px 0 rgba(255,255,255,.6)}
.ck-clock{flex:none;min-height:0;display:flex;align-items:center;padding-right:12px}
.ck-clock .clk{height:var(--ckh,64px);max-width:100%}
.ck-t{font:700 var(--fs)/1.15 var(--serif);color:var(--ink);padding-right:12px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ck-s{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:var(--fs-s);color:var(--sand);padding-right:12px}
.ck-s .hc{padding:3px 12px;border-radius:999px;background:var(--c);color:#0A1222;font-weight:700;border:2px solid #0A1222}
.pager{display:flex;align-items:center;justify-content:flex-end;gap:12px}
.pager .pg{flex:1;color:var(--sand);font-size:var(--fs-s)}
.notes{min-height:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:10px;padding:14px 22px}
.nt-h{margin:0;font:700 var(--fs)/1.1 var(--sans);color:var(--sand)}
.nt{--ntf:30px;list-style:none;margin:0;padding:0;min-height:0;overflow:hidden;display:flex;flex-direction:column;justify-content:space-evenly;gap:12px}
.nt li{position:relative;padding-left:36px;font:600 var(--ntf,30px)/1.3 var(--serif);color:var(--ink)}
.nt li::before{content:"";position:absolute;left:4px;top:.42em;width:18px;height:18px;border-radius:50%;background:var(--wood);
  border:2px solid #0A1222;box-shadow:0 0 10px -2px var(--wood)}
@media (max-height:899px){ .nt{--ntf:26px} }
</style>
</head>
<body class="@@BODYCLASS@@">
<main class="page">
  @@WHO@@
  @@RIGHT@@
</main>
<div class="sov" id="storyOv" role="dialog" aria-modal="true" aria-labelledby="sTitle"></div>
<div class="tip" id="tip" role="tooltip"></div>
<script>
const D = @@DATA@@;
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = n => Number(n).toLocaleString("en-US");
const laneLabel = Object.fromEntries(D.lanes.map(l => [l.key, l.label]));
const heatC = d => d.heat == null ? "#1A2420" : D.heat[d.heat];
const res = d => d.pct != null ? (d.beat ? `Beat ${fmt(d.beat)} of ${fmt(d.field)}` : `Finished, a field of ${fmt(d.field)}`) : d.place ? `Place ${fmt(d.place)}` : "Finished";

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
if ($("#tray")) $("#tray").innerHTML = D.heat.map(c => `<i style="--c:${c}"></i>`).join("");

/* the best capsules */
let mode = "since";
function drawCaps(){
  for (const L of D.lanes){
    const el = document.querySelector(`.cap[data-lane="${CSS.escape(L.key)}"]`);
    if (L.other){ el.innerHTML = `<div class="pill" role="img" aria-label="${esc(L.label + ", " + L.count + " finishes at " + L.other + " distances")}"><span class="lb"><b>${L.other} more</b>distances</span><span class="cnt">${L.count}</span></div>`; continue; }
    const c = (mode === "since" ? (L.since || L.life) : (L.life || L.since));
    if (!c){ el.innerHTML = ""; continue; }
    const isLife = c === L.life;
    el.innerHTML = `<div class="pill ${isLife ? "life" : ""}" role="img" aria-label="${esc(L.label + ", " + c.aria)}"><span class="lb"><b>${esc(c.l1)}</b>${esc(c.l2)}</span>${clockSVG(c.time, c.time, "8:88:88")}</div>`;
  }
  const bt = $("#btLabel"); if (bt) bt.textContent = mode === "since" ? "Best in the results" : "Lifetime record";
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
  const lw = yrs.firstChild.getBoundingClientRect().width, every = [1, 2, 5, 10].find(e => colw * e >= lw + 12) || 10;   /* a long career labels every 2, 5 or 10 years */
  let h = "";
  for (let y = D.y0; y < D.y1; y++){ if ((every >= 5 ? y : y - D.y0) % every) continue; h += `<span class="yr" style="left:${(G.px0 + (y - D.y0 + 0.5) * colw).toFixed(1)}px">${y}</span>`; }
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
  let a = lo, b = 400;
  if (!swarmIn(ds, rmin, rmax, b, cap)) return 999;
  while (b - a > 0.5){ const m = (a + b) / 2; if (swarmIn(ds, rmin, rmax, m, cap)) b = m; else a = m; }
  return b;                                      /* the exact half that was tried and fits */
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
    /* a crowded card (ten or twenty finishes in one year of one lane) takes smaller dots, then wider slides */
    search: for (const rmin of [15, 13, 11, 9, 7, 5]) for (const ratio of [1.2, 1.0]) for (const cap of [0, 0.25, 0.5, 1, 1.5, 2, 3, 5]){
      const rmax = rmin * ratio;
      G.px0 = Math.ceil(rmax + HALO + 2); G.pw = W - 2 * G.px0;
      const halfs = laneDots.map(ds => leastHalf(ds, rmin, rmax, rmax + HALO, cap));
      const need = halfs.map((hf, i) => Math.max(floor[i], hf ? 2 * hf + 2 * ins + bd(i) : 0));
      got = {rmin, rmax, ratio, need, halfs, cap, px0: G.px0, pw: G.pw};
      if (need.reduce((x, y) => x + y, 0) <= total) break search;
    }
    G.px0 = got.px0; G.pw = got.pw;
    const sumN = got.need.reduce((x, y) => x + y, 0), spare = Math.max(0, total - sumN);
    hs = got.need.map(n => n + spare * 0.5 / laneEls.length + spare * 0.5 * n / sumN);
    const sw = laneDots.map((ds, i) => swarmIn(ds, got.rmin, got.rmax, Math.max(got.halfs[i], (Math.floor(hs[i]) - bd(i)) / 2 - ins), got.cap)
      || swarmIn(ds, got.rmin, got.rmax, got.halfs[i], got.cap) || box([]));   /* the greedy swarm is not monotonic in its room */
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
      b.type = "button"; b.className = "dot" + (d.best ? " best" : "") + (r > 23 ? " big" : "") + (d.pct == null ? " nf" : "");
      b.dataset.i = d.i;
      b.style.cssText = `z-index:${d.best ? 70 : Math.round(60 - r)};left:${(x - bw).toFixed(1)}px;top:${(y - 28).toFixed(1)}px;width:${(2 * bw).toFixed(1)}px;--c:${heatC(d)};--dl:${(250 + xf(d.year, d.doy) * 900 + (+lane.style.getPropertyValue("--li")) * 40).toFixed(0)}ms`;
      b.setAttribute("aria-label", `${d.dist}, ${d.year}, ${d.race}, ${d.time}, ${res(d).toLowerCase()}`);
      b.innerHTML = `<span class="d" style="width:${(2 * r).toFixed(1)}px;height:${(2 * r).toFixed(1)}px">${r >= 13 && d.pct != null ? d.pct : ""}</span>`;
      b.addEventListener("click", () => openPlate(d.i));
      b.addEventListener("mouseenter", e => showTip(e, d)); b.addEventListener("mousemove", moveTip); b.addEventListener("mouseleave", hideTip);
      b.addEventListener("focus", e => showTip(e, d)); b.addEventListener("blur", hideTip);
      tr.appendChild(b);
    }
  });
}
const tip = $("#tip");
function showTip(e, d){ tip.innerHTML = `<b>${esc(d.race)}</b>${d.year}, ${esc(d.time)}. ${res(d)}`; tip.style.display = "block"; moveTip(e); }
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
  ov.innerHTML = `<article class="plate" style="--c:${heatC(d)}">
    <i class="pin a" style="left:14px;top:14px"></i><i class="pin b" style="right:14px;top:14px"></i><i class="pin c" style="left:14px;bottom:14px"></i><i class="pin d" style="right:14px;bottom:14px"></i>
    <header class="p-top"><h2 id="pTitle">${esc(d.race)}</h2><span class="dist">${esc(d.dist)}</span><span class="tape" aria-hidden="true"></span></header>
    <div class="p-body">
      <div class="clockwell"><span class="lbl">Finish time</span>${clockSVG(d.time, "finish time " + d.time)}<span class="mat" aria-hidden="true"></span></div>
      <div class="pf">
        <span class="beat">${res(d)}</span>
        ${d.pct != null ? `<div class="fbar" role="img" aria-label="ahead of ${d.pct} percent of the field" style="--w:${d.pct}%"><i></i></div>` : ""}
        <div class="fbar-k">${d.pct != null ? `<span>Ahead of ${d.pct} percent of the field</span>` : "<span>The field size was not printed</span>"}${d.best ? "<span>Best in this lane</span>" : ""}</div>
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
  const ov = $("#tableOv"), T = D.table;
  ov.innerHTML = `<div class="tbl"><h2 id="tTitle">${esc(T.title)}<span>${esc(T.note)}</span></h2><div id="tWrap" style="min-height:0;overflow:hidden"></div>
    <div class="tf"><span class="pg" id="tPg"></span><button class="btn" id="tPrev" type="button">Previous page</button><button class="btn" id="tNext" type="button">Next page</button><button class="btn" id="tClose" type="button">Close table</button></div></div>`;
  const wrap = $("#tWrap");
  const render = (rows) => `<table><colgroup>${T.cols.map(c => `<col${c[1] ? ` style="width:${c[1]}"` : ""}>`).join("")}</colgroup>
    <thead><tr>${T.cols.map(c => `<th scope="col">${esc(c[0])}</th>`).join("")}</tr></thead><tbody>` +
    rows.map(r => `<tr>${r.c.map((v, j) => j === r.hc && r.h != null
        ? `<td class="h num" style="background:${D.heat[r.h]}">${esc(v)}</td>`
        : `<td${/^[\d:]+$/.test(String(v)) ? ' class="num"' : ""} title="${esc(v)}">${esc(v)}</td>`).join("")}</tr>`).join("") + `</tbody></table>`;
  wrap.innerHTML = render(T.rows.slice(0, 2));
  const trs = wrap.querySelectorAll("tbody tr"), th = wrap.querySelector("thead").getBoundingClientRect().height;
  const rowH = trs.length > 1 ? trs[1].getBoundingClientRect().top - trs[0].getBoundingClientRect().top : (trs[0] ? trs[0].getBoundingClientRect().height + 4 : 40);
  const per = Math.max(3, Math.floor((wrap.clientHeight - th - 8) / rowH));
  const pages = Math.max(1, Math.ceil(T.rows.length / per)); page = Math.min(page, pages - 1);
  wrap.innerHTML = render(T.rows.slice(page * per, page * per + per));
  $("#tPg").textContent = `Page ${page + 1} of ${pages}`;
  $("#tPrev").disabled = page === 0; $("#tNext").disabled = page >= pages - 1;
  $("#tPrev").onclick = () => { page--; drawTable(); }; $("#tNext").onclick = () => { page++; drawTable(); };
  $("#tClose").onclick = () => { ov.classList.remove("open"); $("#tableBtn").focus(); };
  $("#tClose").focus();
}
if ($("#tableBtn")) $("#tableBtn").addEventListener("click", openTable);

/* the story */
function openStory(){
  const s = D.story, ov = $("#storyOv"), vs = s.versions || [];
  const left = vs.length ? `<div class="glass sleft"><div class="photo"><img id="sImg" src="${esc(vs[0].src)}" alt="${esc(s.alt)}"></div>
    ${vs.length > 1 ? `<div class="vs" role="group" aria-label="Photo version">${vs.map((v, i) => `<button class="btn" type="button" data-v="${i}" aria-pressed="${i === 0}" title="${esc(v.note)}">${esc(v.label)}</button>`).join("")}</div>` : ""}</div>` : "";
  ov.innerHTML = `<div class="sbox" style="${vs.length ? "" : "grid-template-columns:minmax(0,1fr)"}">${left}
    <div class="glass stext"><h2 id="sTitle">${esc(s.title)}</h2>${s.summary ? `<p>${esc(s.summary)}</p>` : ""}
    ${s.quote ? `<blockquote>"${esc(s.quote)}"<br><span class="src">${esc(s.who)}</span></blockquote>` : ""}
    ${s.source ? `<span class="src">${esc(s.source)}</span>` : ""}<div><button class="btn" type="button" id="sClose">Close the story</button></div></div></div>`;
  ov.classList.add("open");
  ov.querySelectorAll("[data-v]").forEach(b => b.onclick = () => { $("#sImg").src = vs[+b.dataset.v].src;
    ov.querySelectorAll("[data-v]").forEach(x => x.setAttribute("aria-pressed", x === b)); });
  $("#sClose").onclick = () => { ov.classList.remove("open"); $("#storyBtn").focus(); };
  $("#sClose").focus();
}
if ($("#storyBtn")) $("#storyBtn").addEventListener("click", openStory);
document.addEventListener("keydown", e => { if (e.key !== "Escape") return;
  if ($("#storyOv").classList.contains("open")) $("#sClose").click();
  else if ($("#tableOv").classList.contains("open")) $("#tClose").click();
  else if ($("#plateOv") && $("#plateOv").classList.contains("open")) closePlate(); });

/* a name of any length: the largest size (never under 32 px) at which it stays inside its box and its line count */
function fitText(el){
  const lines = +(el.dataset.lines || 2);
  el.style.overflowWrap = "normal"; el.style.fontSize = ""; let fs = parseFloat(getComputedStyle(el).fontSize);
  const lh = () => parseFloat(getComputedStyle(el).lineHeight) || fs * 1.06;
  const bad = () => {
    const kids = el.firstChild && el.childNodes.length === 1 ? (() => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect(); })() : el.getBoundingClientRect();
    return kids.height > lines * lh() + 2 || kids.height > el.clientHeight + 4 || el.scrollWidth > el.clientWidth + 1;
  };
  const lo = +(el.dataset.min || 32);
  while (fs > lo && bad()){ fs -= 2; el.style.fontSize = fs + "px"; }
}

/* the clocks wall: as many race clocks as fit at a size older eyes read, paged */
let cPage = 0, nPage = 0;
function grid(n, W, H, gap){
  const minW = innerWidth >= 1600 ? 330 : 290, minH = innerHeight >= 900 ? 204 : 190;
  const maxC = Math.max(1, Math.floor((W + gap) / (minW + gap))), maxR = Math.max(1, Math.floor((H + gap) / (minH + gap)));
  const per = Math.min(n, maxC * maxR);
  let best = null;
  for (let c = 1; c <= maxC; c++){ const r = Math.ceil(per / c); if (r > maxR) continue;
    const tw = (W - (c - 1) * gap) / c, th = (H - (r - 1) * gap) / r;
    const score = (c * r - per) * 10 + Math.abs(Math.log((tw / th) / 1.9));
    if (!best || score < best.score) best = {c, r, per, tw, th, score}; }
  return best;
}
function drawClocks(){
  const box = $("#clocks"); if (!box) return;
  const T = D.tiles, gap = 14;
  box.innerHTML = ""; box.style.gridTemplateColumns = ""; box.style.gridTemplateRows = "";
  const g = grid(T.length, box.clientWidth, box.clientHeight, gap);
  const pages = Math.ceil(T.length / g.per); cPage = Math.min(cPage, pages - 1);
  box.style.gridTemplateColumns = `repeat(${g.c}, minmax(0,1fr))`; box.style.gridTemplateRows = `repeat(${g.r}, minmax(0,1fr))`;
  const ckh = Math.max(56, Math.min(g.th - 150, (g.tw - 56) / 4.1, 200));   /* the clock face is about 4.1 wide to 1 tall */
  box.style.setProperty("--ckh", ckh.toFixed(0) + "px");
  /* tiles taller than their clock needs hand the spare height to the biography's lines below */
  const sec = box.closest(".few-r"), need = g.r * (ckh + 168) + (g.r - 1) * gap;
  if (sec && $("#notesWell") && need < box.clientHeight - 24 && !sec.dataset.shrunk){
    sec.dataset.rows = sec.dataset.rows || sec.style.gridTemplateRows;
    sec.style.gridTemplateRows = sec.dataset.rows.replace(/minmax\(0(px)?,\s*1\.5fr\)/,Math.ceil(need) + "px");
    sec.dataset.shrunk = "1"; return drawClocks();
  }
  box.innerHTML = T.slice(cPage * g.per, cPage * g.per + g.per).map(t => `<article class="ck" aria-label="${esc(t.dist + ", " + t.time + ", " + t.title + (t.year ? ", " + t.year : ""))}">
    <div class="ck-top"><span class="sign">${esc(t.dist)}</span>${t.best ? '<span class="ck-best">Best</span>' : ""}</div>
    <div class="ck-clock">${clockSVG(t.time, t.time, "8:88:88")}</div>
    <div class="ck-t">${esc(t.title)}</div>
    <div class="ck-s">${t.year ? `<span>${t.year}</span>` : ""}${t.sub ? (t.heat != null ? `<span class="hc" style="--c:${D.heat[t.heat]}">${esc(t.sub)}</span>` : `<span>${esc(t.sub)}</span>`) : ""}${D.oneSrc ? "" : `<span>${esc(t.src)}</span>`}</div></article>`).join("");
  pager($("#cPager"), cPage, pages, p => { cPage = p; drawClocks(); }, "times");
}
function pager(el, p, pages, go, what){
  if (!el) return;
  if (pages <= 1){ el.innerHTML = ""; return; }
  el.innerHTML = `<span class="pg">Page ${p + 1} of ${pages}</span><button class="btn" type="button" data-d="-1" ${p ? "" : "disabled"}>Earlier ${what}</button><button class="btn" type="button" data-d="1" ${p < pages - 1 ? "" : "disabled"}>More ${what}</button>`;
  el.querySelectorAll("[data-d]").forEach(b => b.onclick = () => go(p + +b.dataset.d));
}
/* the biography's notable lines: as many as fit, paged */
let nStarts = [0];
function drawNotes(){
  const ul = $("#noteList"); if (!ul) return;
  const N = D.notable, item = s => `<li>${esc(s)}</li>`;
  pager($("#nPager"), 0, 2, () => {}, "lines");           /* the pager's room is held while the pages are counted */
  nStarts = [0];
  for (let s = 0; s < N.length;){
    ul.innerHTML = ""; let k = s;
    while (k < N.length){ ul.insertAdjacentHTML("beforeend", item(N[k])); if (ul.scrollHeight > ul.clientHeight + 1 && k > s){ ul.lastChild.remove(); break; } k++; }
    if (k >= N.length) break; nStarts.push(k); s = k;
  }
  const pages = nStarts.length; nPage = Math.min(nPage, pages - 1);
  const a = nStarts[nPage], b = nPage + 1 < pages ? nStarts[nPage + 1] : N.length;
  ul.innerHTML = N.slice(a, b).map(item).join("");
  ul.style.removeProperty("--ntf");
  if (pages === 1){ let f = parseFloat(getComputedStyle(ul.firstChild).fontSize);
    while (f < 40){ ul.style.setProperty("--ntf", (f + 2) + "px"); if (ul.scrollHeight > ul.clientHeight + 1){ ul.style.setProperty("--ntf", f + "px"); break; } f += 2; } }
  /* a line taller than the box on its own (a page always keeps its first line) steps the type down until it fits, never under 20 px */
  for (let f = parseFloat(getComputedStyle(ul.firstChild).fontSize); ul.scrollHeight > ul.clientHeight + 1 && f > 20;){
    f -= 2; ul.style.setProperty("--ntf", f + "px"); }
  pager($("#nPager"), nPage, pages, p => { nPage = p; drawNotes(); }, "lines");
}
function start(){
  const sec = document.querySelector(".few-r");
  if (sec && sec.dataset.rows){ sec.style.gridTemplateRows = sec.dataset.rows; delete sec.dataset.shrunk; }
  document.querySelectorAll(".fit").forEach(fitText);
  if (D.mode === "lanes") layout(); else { drawClocks(); drawNotes(); }
}
(document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(start);
let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { start(); if ($("#tableOv").classList.contains("open")) drawTable(); }, 120); });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
