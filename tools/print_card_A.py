"""Printable card, look A, "the certificate" (issue #6, item 10).

One US-letter portrait page, light enough for a home printer: a framed certificate with the inductee's photo, name,
class, hometown on a small Maine outline, drawn crests for the runner type and the badges, the key numbers on race
bibs, a one-line headline, the signature race, the story or a bio highlight, the lifetime bests from the biography and
one line naming the sources. Every card is its own (the owner, 2026-11-29): the accent colours are the logo colours of
the race the inductee ran most, falling back to the Hall's blue #2384BD and parchment #DDC4A5. Everything comes from
data/; nothing is typed in.

    python -X utf8 tools/print_card_A.py --pid 157

writes build/print/A/<pid>.html (self-contained), <pid>.pdf (Letter) and <pid>.png (816x1056 CSS px, scale 2).
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.bob_review import race_key, race_name
from tools.race_logos import colours_for

DATA = ROOT / "data"
OUT = ROOT / "build" / "print" / "A"

HALL_BLUE = "#2384BD"   # the Hall's link blue
PARCH = "#DDC4A5"       # programme parchment
PAPER = "#FFFCF6"
INK = "#1D2730"

STATES = {"ME": "Maine", "NH": "New Hampshire", "MA": "Massachusetts", "VT": "Vermont", "CT": "Connecticut",
          "RI": "Rhode Island", "NY": "New York", "CA": "California", "CO": "Colorado", "FL": "Florida"}
SOFT = re.compile(r"\b(wreck|poor|weak|slow|bad|declin|injur|hospital|heart attack|lost|last place|failed|"
                  r"could no longer|overweight)", re.IGNORECASE)
EMBLEM_ORDER = ["Olympian", "Trials Qualifier", "Record Setter", "Champion", "Trailblazer"]


# ---------------------------------------------------------------- colour
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(c):
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in c)


def _lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ra, rb)])


def ink_of(h, ratio=7.0):
    """The colour deepened toward black until it reads at the ratio on the paper (text in the race's hue)."""
    for i in range(101):
        c = mix(h, "#000000", i / 100)
        if contrast(c, PAPER) >= ratio:
            return c
    return "#000000"


def _pick(c):
    return (c.get("lightened") or c.get("hex")) if c else None


def palette(colours: dict | None) -> dict:
    """acc: the race's main logo colour (lightened where the data gives one); acc2: its second colour or the Hall's
    parchment; ink: acc deepened to 7:1 on paper for text; line: acc, or acc toward the ink when too pale to hold a
    rule on paper."""
    acc = _pick((colours or {}).get("primary")) or HALL_BLUE
    acc2 = None
    for k in ("secondary", "accent"):
        h = _pick((colours or {}).get(k))
        if h and contrast(h, acc) > 1.4:
            acc2 = h
            break
    acc2 = acc2 or PARCH
    ink = ink_of(acc)
    line = acc if contrast(acc, PAPER) >= 2.2 else mix(acc, ink, .55)
    line2 = acc2 if contrast(acc2, PAPER) >= 1.25 else mix(acc2, ink, .35)
    tint = mix(acc, PAPER, .88)
    return {"acc": acc, "acc2": acc2, "ink": ink, "line": line, "line2": line2, "tint": tint,
            "label_fg": "#FFFFFF", "from_logo": bool(colours)}


# ---------------------------------------------------------------- crests (after times_A.template.html)
SHAPE = {"shield": [(8, 8), (50, 1), (92, 8), (92, 54), (80, 82), (50, 108), (20, 82), (8, 54)],
         "hex": [(50, 1), (96, 28), (96, 82), (50, 109), (4, 82), (4, 28)],
         "gem": [(30, 2), (70, 2), (97, 28), (97, 72), (70, 108), (30, 108), (3, 72), (3, 28)],
         "round": [(50 + 47 * math.cos(a / 24 * math.tau - math.pi / 2),
                    55 + 52 * math.sin(a / 24 * math.tau - math.pi / 2)) for a in range(24)]}
CEN = {"shield": (50, 48), "hex": (50, 55), "gem": (50, 55), "round": (50, 55)}


def _w(k):
    return f'fill="none" stroke="{k}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"'


GLYPH = {
    "building": lambda h, k: f'<path {_w(k)} d="M12 42V7h24v35"/><path {_w(h)} d="M18 14h4M26 14h4M18 22h4M26 22h4M18 30h4M26 30h4"/><path {_w(k)} d="M8 42h32"/>',
    "flame": lambda h, k: f'<path {_w(k)} d="M24 42c-9 0-14-6-14-13 0-9 8-12 8-21 6 4 9 9 9 14 2-2 3-5 3-8 5 4 8 9 8 15 0 7-5 13-14 13z"/><path {_w(h)} d="M24 42c-3 0-5-2-5-5 0-4 5-6 5-10 3 3 5 6 5 10 0 3-2 5-5 5z"/>',
    "star": lambda h, k: f'<path {_w(k)} d="M24 6l5.3 11.6 12.7 1.4-9.5 8.6 2.7 12.4L24 33.6 12.8 40l2.7-12.4L6 19l12.7-1.4z"/><circle cx="24" cy="24" r="4" fill="{h}"/>',
    "rings": lambda h, k: f'<circle {_w(k)} cx="11" cy="20" r="7"/><circle {_w(k)} cx="24" cy="20" r="7"/><circle {_w(k)} cx="37" cy="20" r="7"/><circle {_w(h)} cx="17.5" cy="28" r="7"/><circle {_w(h)} cx="30.5" cy="28" r="7"/>',
    "hall": lambda h, k: f'<path {_w(k)} d="M7 17L24 7l17 10z"/><path {_w(h)} d="M12 21v14M20 21v14M28 21v14M36 21v14"/><path {_w(k)} d="M8 40h32"/>',
    "trophy": lambda h, k: f'<path {_w(k)} d="M15 7h18v9a9 9 0 0 1-18 0z"/><path {_w(h)} d="M15 10H9a6 6 0 0 0 6 8M33 10h6a6 6 0 0 1-6 8"/><path {_w(k)} d="M24 25v8M16 41h16M19 33h10"/>',
    "watch": lambda h, k: f'<circle {_w(k)} cx="24" cy="27" r="14"/><path {_w(h)} d="M24 27v-8M24 27l6 4"/><path {_w(k)} d="M20 6h8M24 6v7"/>',
    "arrow": lambda h, k: f'<path {_w(k)} d="M24 40V9M13 20l11-11 11 11"/><path {_w(h)} d="M12 41h24"/>',
    "people": lambda h, k: f'<circle {_w(k)} cx="17" cy="15" r="6"/><circle {_w(h)} cx="32" cy="15" r="6"/><path {_w(k)} d="M6 41c0-8 4-14 11-14s11 6 11 14"/><path {_w(h)} d="M28 28c1-1 3-1 4-1 7 0 11 6 11 14"/>',
    "pine": lambda h, k: f'<path {_w(k)} d="M24 5l-9 12h5l-8 10h6l-9 11h30l-9-11h6l-8-10h5z"/><path {_w(h)} d="M24 38v6"/>',
    "road": lambda h, k: f'<path {_w(k)} d="M15 42L21 6M33 42L27 6"/><path {_w(h)} d="M24 36v6M24 22v6M24 9v5"/>',
    "cloud": lambda h, k: f'<path {_w(k)} d="M13 30a8 8 0 0 1 1-16 11 11 0 0 1 21 3 6.5 6.5 0 0 1-1 13z"/><path {_w(h)} d="M16 36l-2 5M24 36l-2 5M32 36l-2 5"/>',
    "peak": lambda h, k: f'<path {_w(k)} d="M4 40l14-24 8 12 6-8 12 20z"/><path {_w(h)} d="M14 23l4 3 4-3"/>',
    "book": lambda h, k: f'<path {_w(k)} d="M24 12c-5-4-12-4-17-2v28c5-2 12-2 17 2 5-4 12-4 17-2V10c-5-2-12-2-17 2z"/><path {_w(h)} d="M24 12v28"/>',
    "home": lambda h, k: f'<path {_w(k)} d="M7 22L24 8l17 14M11 19v21h26V19"/><path {_w(h)} d="M20 40V29h8v11"/>',
    "medal": lambda h, k: f'<path {_w(h)} d="M15 5l9 14 9-14"/><circle {_w(k)} cx="24" cy="30" r="11"/><path {_w(h)} d="M24 25v10"/>',
    # the owner, 2026-11-29: "pic one should be a chair", the torch "underwhelming", "Founder should be something like
    # foundry cast that makes something"; the same drawings as the dashboard's (build/variants/times_A.template.html)
    "chair": lambda h, k: (f'<path d="M18 9h12v13H18z" fill="{h}" fill-opacity=".38"/>' + "".join(
        f'<circle cx="{x}" cy="{y}" r="1.5" fill="{h}"/>' for x, y in ((21, 12.5), (27, 12.5), (21, 18.5), (27, 18.5)))
        + f'<path {_w(k)} d="M14 24V9q0-4 4-4h12q4 0 4 4v15"/><path {_w(k)} d="M9 17h7M32 17h7M11 17v8M37 17v8"/>'
        f'<path {_w(k)} d="M9 25h30v5H9z"/><path {_w(k)} d="M12 30l-1 11M36 30l1 11"/>'),
    "torch": lambda h, k: (f'<path d="M24 20c-6.5-1-9.5-6-7.5-11 1.5 2.5 3.5 3.5 5 3.5-1.5-4.5 1-8.5 4.5-11 0 4.5 4.5 6.5 4.5 11 0 4.5-2.5 7-6.5 7.5z" '
        f'fill="{h}" fill-opacity=".9" stroke="{k}" stroke-width="2.5" stroke-linejoin="round"/>'
        f'<path d="M24 19c-2.5-.8-3.5-3-2.5-5.2 1 1.2 2 1.4 2.8 1.4-.5-2.2.6-4 2.2-5 .3 2.4 2 3.6 2 5.6 0 2-1.6 3-4.5 3.2z" fill="#FFF3D6"/>'
        f'<path {_w(k)} d="M13 21h22l-4.5 7h-13z"/><path {_w(h)} d="M16 24.5h16"/><path {_w(k)} d="M19.5 28l2.2 15h4.6l2.2-15"/>'
        f'<path {_w(h)} stroke-width="3" d="M20.9 33.5h6.2"/><path {_w(h)} stroke-width="3" d="M8 8l3 2.5M40 8l-3 2.5M6 17h3.5M42 17h-3.5"/>'),
    "foundry": lambda h, k: (f'<g transform="translate(10 3) rotate(50)"><path d="M1 1.2h15l-.6 2.6H1.6z" fill="{h}"/>'
        f'<path {_w(k)} d="M0 0h17l-3.5 15h-10z"/><path {_w(k)} d="M1.8 7.5H-7"/></g>'
        f'<path d="M21.5 16c2.5 1.8 3.5 6 3.5 12" fill="none" stroke="{h}" stroke-width="4" stroke-linecap="round"/>'
        f'<circle cx="30" cy="21" r="1.5" fill="{h}"/><circle cx="32.5" cy="26" r="1.1" fill="{h}"/><circle cx="20" cy="25" r="1.1" fill="{h}"/>'
        f'<path {_w(k)} d="M6 31h36v11H6z"/><path {_w(k)} d="M21.5 31l2-3h3l2 3"/>'
        f'<rect x="29.5" y="33.5" width="10.5" height="6.5" rx="1" fill="{k}" fill-opacity=".85"/>'
        f'<path d="M34.75 33.4l1.15 2.35 2.6.35-1.9 1.8.45 2.6-2.3-1.25-2.3 1.25.45-2.6-1.9-1.8 2.6-.35z" fill="{h}"/>'
        f'<path {_w(h)} stroke-width="2" stroke-opacity=".75" d="M9 36.5h17"/>'),
}
LOOK = {  # badge or runner type -> (shape, glyph)
    "Founder": ("shield", "foundry"), "Olympic Torchbearer": ("gem", "torch"), "Chair": ("hex", "chair"),
    "Olympian": ("gem", "rings"), "Another Hall of Fame": ("shield", "hall"), "National Champion": ("shield", "trophy"),
    "New England Champion": ("hex", "trophy"), "State Champion": ("gem", "trophy"), "All-American": ("shield", "star"),
    "Record Setter": ("gem", "arrow"), "Course Record": ("hex", "watch"), "Board": ("hex", "people"),
    "Trailblazer": ("round", "pine"), "Trials Qualifier": ("round", "medal"), "Champion": ("round", "trophy"),
    "Mentor": ("round", "people"), "Speed": ("round", "watch"), "Endurance": ("round", "road"),
    "Ironwill": ("round", "star"), "Hometown Hero": ("round", "home"), "Community Builder": ("round", "people"),
    "Masters Standout": ("round", "medal"), "All-Weather": ("round", "cloud"), "Hill Climber": ("round", "peak"),
    "Keeper of the Story": ("round", "book"), "Marathon Mainstay": ("round", "road"),
}
# print hues for the badges: the screen hues deepened so they hold on paper
HUE = {"gold": "#B8892E", "amber": "#B06A2C", "green": "#2F8A57", "orange": "#C2702A", "pink": "#B9557F",
       "violet": "#6E5BA8", "cyan": "#1F8FA8", "lime": "#6F8F2A", "teal": "#2A8A7C", "sky": HALL_BLUE,
       "magenta": "#A2508F"}


def _pts(p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def _inner(p, c, k):
    return [(c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k) for x, y in p]


def crest_svg(name: str, hue: str, rim: str, glyph_ink: str, uid: str) -> str:
    shape, glyph = LOOK.get(name, ("hex", "star"))
    p, c = SHAPE[shape], CEN[shape]
    return (f'<svg viewBox="-6 -6 112 122" aria-hidden="true"><defs>'
            f'<linearGradient id="f{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFDF8"/>'
            f'<stop offset=".6" stop-color="#F5EADA"/><stop offset="1" stop-color="{PARCH}"/></linearGradient></defs>'
            f'<polygon points="{_pts(p)}" fill="url(#f{uid})" stroke="{rim}" stroke-width="5.5"/>'
            f'<polygon points="{_pts(_inner(p, c, .86))}" fill="none" stroke="{hue}" stroke-width="2.6"/>'
            f'<polygon points="{_pts(_inner(p, c, .79))}" fill="none" stroke="{hue}" stroke-width="1" stroke-opacity=".6"/>'
            f'<g transform="translate({c[0] - 30} {c[1] - 31}) scale(1.25)">{GLYPH[glyph](hue, glyph_ink)}</g></svg>')


# ---------------------------------------------------------------- data
def load(pid: int):
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    card = next((c for c in cards if c.get("page_id") == pid), None)
    if card is None:
        sys.exit(f"no card with page_id {pid}")
    people = json.loads((DATA / "metrics.json").read_text(encoding="utf-8")).get("people", [])
    met = next((p for p in people if p.get("page_id") == pid), {}) or {}
    tf = DATA / "variants" / "times" / f"{pid}.json"
    times = json.loads(tf.read_text(encoding="utf-8")) if tf.is_file() else {}
    return card, met, times


def fmt_time(s: int) -> str:
    s = int(s)
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def dist_label(d: str) -> str:
    m = re.fullmatch(r"(\d+)m", d or "")
    if m:
        return f"{int(m.group(1)):,} meters"
    if d == "880":
        return "880 yards"
    m = re.fullmatch(r"([\d.]+) mile", d or "")
    if m:
        return "1 mile" if m.group(1) == "1" else f"{m.group(1)} miles"
    return d or ""


def bio_bests(card: dict) -> list[dict]:
    """Lifetime bests from the biography: the card's bio rows as the careful reader took them (the fastest per
    distance), so a distance the race results beat still shows the bio's own figure."""
    rows = [r for r in card.get("results", []) if (r.get("source") or "").startswith("bio (Claude)")
            and r.get("plausible", True) and r.get("time_s") and r.get("distance_text")]
    if not rows:
        rows = [b for b in (card.get("best") or {}).values() if (b.get("source") or "").startswith("bio")
                and b.get("time_s") and b.get("distance_text")]
    best: dict[str, dict] = {}
    for r in rows:
        k = r["distance_text"]
        if k not in best or r["time_s"] < best[k]["time_s"]:
            best[k] = r
    out = []
    # the road distances a reader knows come first, so they are what stays when space runs short (the marathon before
    # a schoolboy 880); then everything else by distance
    known = [42.195, 21.0975, 16.093, 10.0, 8.047, 5.0, 1.609]
    def order(kv):
        km = kv[1].get("distance_km") or 0
        rank = next((i for i, d in enumerate(known) if abs(km - d) / d < 0.02), len(known))
        return (rank, km, kv[1]["time_s"])
    for k, r in sorted(best.items(), key=order):
        ev = (r.get("event") or "").strip()
        note = f"{ev}, {r['year']}" if ev and r.get("year") else ev
        if not note and r.get("surface") == "indoor":
            note = "indoors"
        out.append({"dist": dist_label(k), "time": fmt_time(r["time_s"]), "note": note})
    return out


def town_name(card: dict) -> str:
    h = card.get("hometown") or {}
    if not h.get("town"):
        h = next((p for p in card.get("places", []) if p.get("town") and p.get("kind") in
                  ("residence", "grew_up", "born")), {})
    return h.get("town") or "", h.get("state") or ""


def hometown(card: dict) -> str:
    t, st = town_name(card)
    if not t:
        return ""
    st = STATES.get(st, st)
    return f"{t}, {st}" if st else t


def signature_race(card: dict, times: dict) -> dict | None:
    """The race run most: volume finishes counted by race_key; with none, the Boston Marathon from the card's list."""
    cnt, title, years, towns = Counter(), {}, {}, {}
    for r in times.get("volume_finishes", []):
        rn = r.get("race") or ""
        if not rn or rn.startswith("("):
            continue
        k = race_key(rn)
        cnt[k] += 1
        title.setdefault(k, rn)
        years.setdefault(k, set()).add(r.get("year"))
        if r.get("town"):
            towns.setdefault(k, Counter())[r["town"].title().replace("Company ", "")] += 1
    if cnt:
        k = max(cnt, key=lambda x: (cnt[x], len(years[x])))
        t = title[k]
        return {"name": race_name(t), "title": t, "finishes": cnt[k], "years": len(years[k] - {None}),
                "town": (towns.get(k) or Counter()).most_common(1)[0][0] if towns.get(k) else ""}
    by = {b.get("race_year") for b in card.get("boston", []) if b.get("race_year")}
    if by:
        return {"name": "Boston Marathon", "title": "Boston Marathon", "finishes": len(by), "years": len(by),
                "town": "", "span": f"{min(by)} to {max(by)}" if len(by) > 1 else str(min(by))}
    return None


def emblem(card: dict) -> dict | None:
    arch = card.get("archetypes") or []
    for want in EMBLEM_ORDER:
        for a in arch:
            if a.get("name") == want:
                return a
    return arch[0] if arch else None


def key_numbers(card: dict, met: dict) -> list[tuple[str, str]]:
    t = met.get("total") or {}
    nums = []
    miles = t.get("miles") or 0
    if miles >= 1:
        nums.append((f"{miles:,.0f}" if miles >= 100 else f"{miles:,.1f}".rstrip("0").rstrip("."), "race miles"))
    boston = len({b.get("race_year") for b in card.get("boston", [])})
    fin = t.get("finishes") or 0
    if fin >= 2 and fin >= boston:
        nums.append((f"{fin:,}", "race finishes"))
    if boston:
        nums.append((str(boston), "Boston Marathon" + ("s" if boston > 1 else "")))
    if t.get("age_group_wins"):
        n = t["age_group_wins"]
        nums.append((f"{n:,}", "age-group win" + ("s" if n > 1 else "")))
    if t.get("age_grade_median"):
        nums.append((f"{t['age_grade_median'] * 100:.0f}%", "typical age grade"))
    if len(nums) < 3 and t.get("years_raced", 0) >= 2:
        nums.append((str(t["years_raced"]), f"years racing, {t['first_year']} to {t['last_year']}"))
    return nums[:5]


def sources_line(card: dict, story: dict | None) -> str:
    s = []
    if card.get("n_volume_finishes"):
        s.append("Results Project volumes")
    mags = bool(card.get("n_magazine_finishes")) or any("Maine Running" in (b.get("source") or "")
                                                         for b in card.get("boston", []))
    if story and any("Maine Running" in (x.get("text") or "") for x in story.get("sources", [])):
        mags = True
    if mags:
        s.append("Maine running magazines")
    if any("B.A.A." in (b.get("source") or "") for b in card.get("boston", [])):
        s.append("B.A.A. results")
    if card.get("bio"):
        s.append("Hall of Fame biography")
    if not s:
        return ""
    return "Sources: " + (s[0] if len(s) == 1 else ", ".join(s[:-1]) + " and " + s[-1]) + "."


def photo_path(card: dict) -> tuple[Path | None, str]:
    story = (card.get("stories") or [None])[0]
    cands, cap = [], ""
    if story:
        cands += [p.get("src") for p in story.get("photos", []) if p.get("label") == "Touched up"]
        cands.append(story.get("photo"))
    for p in card.get("photos", []):
        if p.get("local"):
            cands.append(p.get("url"))
            cap = cap or p.get("caption") or ""
    for c in cands:
        if c and (DATA / c).is_file():
            return DATA / c, cap
    return None, ""


def embed_photo(path: Path) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((1400, 1600))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------- the Maine outline
def _find_town(name: str):
    towns = json.loads((DATA / "maine_towns.json").read_text(encoding="utf-8"))["towns"]
    if not name:
        return None
    low = {t["name"].lower(): t for t in towns}
    tries = [name] + re.findall(r"\(([^)]+)\)", name) + [re.sub(r"\s*\(.*\)", "", name)]
    for t in tries:
        if t.strip().lower() in low:
            return low[t.strip().lower()]
    for t in tries:  # every word of the name inside one town's name ("Indian Island")
        w = set(re.findall(r"[a-z]+", t.lower()))
        for tn in towns:
            if w and w <= set(re.findall(r"[a-z]+", tn["name"].lower())):
                return tn
    return None


def maine_svg(town: dict | None, label: str, pal: dict) -> str:
    g = json.loads((DATA / "maine_outline.geojson").read_text(encoding="utf-8"))
    polys = [ring for f in g["features"] for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] ==
             "MultiPolygon" else [f["geometry"]["coordinates"]]) for ring in poly[:1]]
    xs = [x for r in polys for x, _ in r]
    ys = [y for r in polys for _, y in r]
    k = math.cos(math.radians(45.2))
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    W = 100.0
    sc = W / ((x1 - x0) * k)
    H = (y1 - y0) * sc

    def pj(x, y):
        return ((x - x0) * k * sc, (y1 - y) * sc)
    d = " ".join("M" + " L".join(f"{pj(x, y)[0]:.1f} {pj(x, y)[1]:.1f}" for x, y in r) + "Z" for r in polys)
    mark = ""
    if town:
        cx, cy = pj(town["lon"], town["lat"])
        mark = (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="8" fill="none" stroke="{pal["ink"]}" stroke-width="2"/>'
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.2" fill="{pal["ink"]}"/>')
    return (f'<svg viewBox="-6 -6 {W + 12:.0f} {H + 12:.0f}" aria-label="Maine, with {html.escape(label)} marked">'
            f'<path d="{d}" fill="{pal["tint"]}" stroke="{pal["line"]}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'{mark}</svg>')


# ---------------------------------------------------------------- page
def css(p: dict) -> str:
    return f"""
@page {{ size: Letter; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ background: #fff; }}
body {{ font-family: Georgia, "Times New Roman", serif; color: {INK}; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.sans {{ font-family: "Segoe UI", Arial, Helvetica, sans-serif; }}
.sheet {{ width: 8.5in; height: 11in; padding: 0.5in; overflow: hidden; background: {PAPER}; }}
.frame {{ position: relative; height: 100%; border: 3.5pt solid {p['line']}; outline: 1pt solid {p['ink']}; outline-offset: -7pt;
  padding: 0.16in 0.28in 0.14in; display: flex; flex-direction: column; gap: 0.075in;
  background: linear-gradient(180deg, #FFFDF9 0%, {mix(p['tint'], PAPER, .5)} 100%); }}
.corner {{ position: absolute; width: 0.42in; height: 0.42in; }}
.corner.tl {{ top: 5pt; left: 5pt; }} .corner.tr {{ top: 5pt; right: 5pt; transform: scaleX(-1); }}
.corner.bl {{ bottom: 5pt; left: 5pt; transform: scaleY(-1); }} .corner.br {{ bottom: 5pt; right: 5pt; transform: scale(-1,-1); }}

/* the finish tape across the head, in the signature race's colours */
.tape {{ text-align: center; flex: none; }}
.tape .hall {{ font-size: 14pt; letter-spacing: .32em; text-transform: uppercase; color: {ink_of(HALL_BLUE)}; font-weight: 700; }}
.tape .rule {{ height: 12pt; margin-top: 4pt; background:
  repeating-linear-gradient(90deg, {p['line']} 0 8pt, transparent 8pt 16pt) top/100% 4pt no-repeat,
  repeating-linear-gradient(90deg, transparent 0 8pt, {p['line']} 8pt 16pt) bottom/100% 4pt no-repeat,
  linear-gradient({p['line2']}, {p['line2']}) center/100% 4pt no-repeat; }}
.headline {{ flex: none; text-align: center; font-size: 18pt; line-height: 1.25; font-style: italic; color: {p['ink']};
  padding: 0 0.2in; text-wrap: balance; }}

.hero {{ display: flex; gap: 0.2in; align-items: stretch; flex: none; min-height: 3.5in; }}
.photo {{ flex: none; width: 2.8in; display: flex; flex-direction: column; gap: 4pt; }}
.photo .mat {{ flex: 1; min-height: 0; background: #fff; border: 1pt solid {PARCH}; padding: 6pt; box-shadow: 0 0 0 2.5pt {p['line']}; }}
.photo img {{ display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 15%; }}
.photo .cap {{ font-size: 14pt; font-style: italic; text-align: center; line-height: 1.2; }}
.who {{ flex: 1; display: flex; flex-direction: column; gap: 0.09in; min-width: 0; }}
.eyebrow {{ font-size: 14pt; font-style: italic; color: {p['ink']}; }}
.name {{ font-size: 40pt; line-height: 1.02; font-weight: 700; letter-spacing: -.01em; margin-top: 2pt; }}
.name.long {{ font-size: 34pt; }}
.idrow {{ display: flex; align-items: center; gap: 10pt; flex-wrap: wrap; margin-top: 6pt; }}
.idrow .bib {{ position: relative; background: #fff; border: 2pt solid {p['line']}; border-radius: 5pt; padding: 3pt 16pt;
  font-size: 21pt; font-weight: 700; color: {p['ink']}; }}
.idrow .yrs {{ font-size: 16pt; }}
.pin {{ position: absolute; width: 5pt; height: 5pt; border-radius: 50%; border: 1pt solid {p['line']}; background: {PAPER}; }}
.pin.a {{ top: 3pt; left: 4pt; }} .pin.b {{ top: 3pt; right: 4pt; }} .pin.c {{ bottom: 3pt; left: 4pt; }} .pin.d {{ bottom: 3pt; right: 4pt; }}
.place {{ display: flex; gap: 10pt; align-items: center; }}
.place svg {{ width: 0.5in; height: 0.64in; flex: none; }}
.place .k {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 700; color: {p['ink']}; text-transform: uppercase; letter-spacing: .08em; }}
.place .v {{ font-size: 18pt; font-weight: 700; line-height: 1.15; }}
.place .s {{ font-size: 14pt; line-height: 1.2; }}
/* the signature race: a finish tape in the race's own colours */
.sigtape {{ flex: none; display: flex; align-items: center; gap: 10pt; padding: 4pt 14pt; border-radius: 4pt;
  background: linear-gradient(180deg, #fff 0%, {p['tint']} 100%); border: 2pt solid {p['line']};
  box-shadow: inset 0 5pt 0 {p['acc']}, inset 0 -5pt 0 {p['acc2']}; min-height: 0.62in; }}
.sigtape .k {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 700; color: {p['ink']}; text-transform: uppercase; letter-spacing: .08em; white-space: nowrap; }}
.sigtape .n {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 30pt; font-weight: 800; color: {p['ink']}; line-height: 1; }}
.sigtape .l {{ font-size: 16pt; line-height: 1.2; }}
.crests {{ margin-top: auto; display: flex; justify-content: space-evenly; flex-wrap: nowrap; align-items: flex-start; gap: 3pt; padding-top: 4pt;
  border-top: 1.5pt solid {p['line2']}; }}
.crest {{ display: flex; flex-direction: column; align-items: center; gap: 3pt; flex: 0 1 auto; min-width: min-content; }}
.crest .cw {{ position: relative; height: 1.0in; display: flex; align-items: flex-end; justify-content: center; }}
.crest svg {{ width: 0.68in; height: auto; display: block; }}
.crest.lead svg {{ width: 0.8in; }}
.crest .lbl {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 700; color: #fff; background: {p['ink']};
  padding: 2pt 4pt; border-radius: 3pt; text-align: center; line-height: 1.1; max-width: 1.25in; }}
.crest .tag {{ position: absolute; top: 0; left: 50%; transform: translateX(-50%); white-space: nowrap; font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 600; font-style: italic; color: {p['ink']}; line-height: 1; }}

/* key numbers on race bibs */
.bibs {{ display: flex; gap: 0.1in; flex: none; }}
.bibs .bib {{ position: relative; flex: 1 1 0; min-width: 0; background: #fff; border: 2pt solid {p['line']}; border-radius: 6pt; text-align: center;
  padding: 8pt 5pt 4pt; }}
.bibs .bib::before {{ content: ""; position: absolute; left: 0; right: 0; top: 0; height: 6pt; background: {p['line2']}; border-radius: 4pt 4pt 0 0; }}
.bibs .n {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 30pt; font-weight: 800; color: {p['ink']}; line-height: 1.1; margin-top: 2pt; }}
.bibs .l {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 600; line-height: 1.15; }}

.lower {{ flex: 1 0 auto; display: flex; flex-direction: column; justify-content: space-around; gap: 0.1in; min-height: 0; }}
h2 {{ font-size: 18pt; color: {p['ink']}; font-weight: 700; display: flex; align-items: center; gap: 10pt; margin-bottom: 4pt; }}
h2::after {{ content: ""; flex: 1; height: 1.5pt; background: {p['line2']}; }}
.story p {{ font-size: 14.5pt; line-height: 1.33; }}
.story blockquote {{ margin-top: 5pt; padding: 5pt 12pt; border-left: 4pt solid {p['line']}; background: {p['tint']};
  font-size: 15pt; font-style: italic; line-height: 1.3; }}
.story blockquote cite {{ display: block; font-style: normal; font-size: 14pt; margin-top: 2pt; color: {p['ink']}; }}
.facts ul {{ list-style: none; display: flex; flex-direction: column; gap: 4pt; }}
.facts li {{ font-size: 14.5pt; line-height: 1.3; padding-left: 18pt; position: relative; }}
.facts li::before {{ content: ""; position: absolute; left: 2pt; top: 6pt; width: 8pt; height: 8pt; background: {p['line']}; transform: rotate(45deg); }}
.bests .grid {{ display: grid; grid-template-columns: repeat(var(--cols, 3), minmax(0, 1fr)); grid-auto-flow: row; column-gap: 0.22in; row-gap: 1pt; }}
.bests .cell {{ display: flex; align-items: baseline; gap: 5pt; border-bottom: 1pt solid {PARCH}; padding: 1pt 2pt 2pt; }}
.bests .d {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 14pt; font-weight: 600; white-space: nowrap; }}
.bests .dots {{ flex: 1; border-bottom: 1.5pt dotted {p['line']}; transform: translateY(-4pt); min-width: 6pt; }}
.bests .t {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 17pt; font-weight: 800; color: {p['ink']}; white-space: nowrap; }}
.foot {{ flex: none; border-top: 1.5pt solid {p['line2']}; padding-top: 4pt; font-size: 14pt; font-style: italic; text-align: center; }}
section:not(:has(li, .cell, p, blockquote)) {{ display: none; }}
.bests .tight .d {{ font-size: 12.5pt; }}
.bests .tight .t {{ font-size: 15pt; }}
.nophoto .who {{ gap: 0.14in; }}
.nophoto .name {{ font-size: 50pt; }}
"""


def corner(c: str, p: dict) -> str:
    return (f'<svg class="corner {c}" viewBox="0 0 40 40" aria-hidden="true"><path d="M2 38V2h36" fill="none" '
            f'stroke="{p["line"]}" stroke-width="2.5"/><path d="M8 38V8h30" fill="none" stroke="{p["line2"]}" '
            f'stroke-width="2"/><path d="M14 14l6 0 0 6-6 0z" fill="{p["ink"]}" transform="rotate(45 17 17)"/></svg>')


# Fit: the headline takes the first notable line that sits in two lines; then optional items leave, lowest priority
# first (data-pri, highest number first), until the frame holds everything.
FIT = """<script>
(function(){
  const h = document.querySelector('.headline');
  if (h) {
    const c = JSON.parse(h.dataset.cands || '[]');
    const lh = parseFloat(getComputedStyle(h).lineHeight);
    let pick = '';
    for (const t of c) { h.textContent = t; if (h.scrollHeight <= lh * 2 + 2) { pick = t; break; } }
    if (pick) h.textContent = pick; else h.remove();
    document.body.dataset.headline = pick;
  }
  const f = document.querySelector('.frame');
  const pb = parseFloat(getComputedStyle(f).paddingBottom);
  const over = () => f.scrollHeight > f.clientHeight + 1 ||
    f.lastElementChild.getBoundingClientRect().bottom > f.getBoundingClientRect().bottom - pb + 1;
  let guard = 60; const out = [];
  while (over() && guard--) {
    const opt = [...document.querySelectorAll('[data-pri]')];
    if (!opt.length) break;
    opt.sort((a, b) => (+b.dataset.pri) - (+a.dataset.pri));
    const last = opt[0], mark = document.createComment('fit');
    last.replaceWith(mark); out.push([last, mark]);
  }
  // then put back, highest priority first, any removed item that still fits (a shorter one after a longer one)
  for (let i = out.length - 1; i >= 0; i--) {
    const [el, mark] = out[i];
    mark.replaceWith(el);
    if (over()) el.replaceWith(mark);
  }
  // last resort when the optional parts are gone: a little less photo height at a time, never below half
  const ph = document.querySelector('.photo');
  if (ph) { const h0 = ph.getBoundingClientRect().height; let h = h0;
    while (over() && h > h0 * 0.5) { h -= 12; ph.style.height = h + 'px'; ph.style.flex = '0 0 auto'; } }
  document.body.dataset.fit = over() ? 'over' : 'ok';
})();
</script>"""


def e(s) -> str:
    return html.escape(str(s or ""), quote=True)


def build_html(pid: int) -> tuple[str, dict]:
    card, met, times = load(pid)
    story = (card.get("stories") or [None])[0]
    name = card.get("name") or ""
    sig = signature_race(card, times)
    pal = palette(colours_for(sig["title"]) if sig else None)
    photo, cap = photo_path(card)
    if story and cap == story.get("title"):
        cap = ""  # the story's own heading says it below
    emb = emblem(card)
    badges = list(card.get("badges") or [])
    if not badges and not emb and card.get("class_year"):
        badges = [{"name": "Another Hall of Fame", "hue": "gold", "why": f"inducted {card['class_year']}"}]
    nums = key_numbers(card, met)
    bests = bio_bests(card)
    town = hometown(card)
    tname, _ = town_name(card)
    # the Maine map marks a Maine hometown only (Tim Wakeland is from Bellevue, Nebraska)
    hstate = ((card.get("hometown") or {}).get("state") or "ME").upper()
    tpt = _find_town(tname) if hstate in ("ME", "MAINE") else None
    years = ""
    if card.get("born_year") and card.get("died_year"):
        years = f"{card['born_year']} to {card['died_year']}"
    elif card.get("born_year"):
        years = f"Born {card['born_year']}"

    notable = [f for f in card.get("notable", []) if not SOFT.search(f)]
    cands = notable[:]
    if story:
        cands = [f for f in cands if "torch" not in f.lower()] or cands

    parts = ['<div class="sheet"><div class="frame">'] + [corner(c, pal) for c in ("tl", "tr", "bl", "br")]
    parts.append('<div class="tape"><div class="hall">Maine Running Hall of Fame</div><div class="rule"></div></div>')
    # no achievement line under the title (the owner, 2026-11-29: "banner should be simpler, these should be details"):
    # the biography's lines stay in the facts below

    # the person
    who = ['<div class="who"><div>', '<div class="eyebrow">Inducted into the Hall of Fame</div>',
           f'<div class="name{" long" if len(name) > 18 else ""}">{e(name)}</div><div class="idrow">']
    if card.get("class_year"):
        who.append(f'<div class="bib"><i class="pin a"></i><i class="pin b"></i><i class="pin c"></i>'
                   f'<i class="pin d"></i>Class of {card["class_year"]}</div>')
    if years:
        who.append(f'<div class="yrs">{e(years)}</div>')
    who.append("</div></div>")
    # place: hometown on the Maine outline; with no hometown, the signature race's town
    mark_town, mark_k = (tpt, "Hometown") if tpt else (_find_town(sig["town"]) if sig and sig.get("town") else None,
                                                       "Signature race town")
    if town or mark_town:
        label = town or (sig["town"] + ", Maine")
        who.append(f'<div class="place">{maine_svg(mark_town, label, pal) if mark_town else ""}'
                   f'<div><div class="k">{"Hometown" if town else mark_k}</div><div class="v">{e(label)}</div>'
                   + (f'<div class="s">{e(sig["name"])}</div>' if not town and sig else "") + '</div></div>')
    crest_items = []
    if emb:
        crest_items.append(("lead", emb["name"], pal["acc"] if contrast(pal["acc"], PAPER) >= 1.8 else pal["ink"],
                            "Runner type"))
    badges = [b for b in badges if not emb or b["name"] != emb["name"]]
    for b in badges[: (3 if emb else 4)]:
        crest_items.append(("", b["name"], HUE.get(b.get("hue"), HUE["gold"]), ""))
    if crest_items:
        who.append('<div class="crests">' + "".join(
            f'<div class="crest {cls}"><div class="cw">' + (f'<div class="tag">{e(tag)}</div>' if tag else "")
            + crest_svg(nm, hue, pal["line"], INK, f"{pid}_{i}") + "</div>"
            + f'<div class="lbl">{e(nm)}</div></div>'
            for i, (cls, nm, hue, tag) in enumerate(crest_items)) + "</div>")
    who.append("</div>")
    if photo:
        parts.append('<div class="hero"><div class="photo"><div class="mat">'
                     f'<img src="{embed_photo(photo)}" alt="{e(name)}"></div>'
                     + (f'<div class="cap">{e(cap)}</div>' if cap else "") + "</div>" + "".join(who) + "</div>")
    else:
        parts.append('<div class="hero nophoto">' + "".join(who) + "</div>")

    if sig:  # the signature race: a finish tape in the race's own colours
        yrs = "year" if sig["years"] == 1 else "years"
        span = f' ({sig["span"]})' if sig.get("span") else ""
        parts.append(f'<div class="sigtape"><span class="k">Signature race</span><span class="n">{sig["years"]}</span>'
                     f'<span class="l">{yrs}{e(span)} at the <b>{e(sig["name"])}</b></span></div>')
    if nums:
        parts.append('<div class="bibs">' + "".join(
            f'<div class="bib"><i class="pin a"></i><i class="pin b"></i><div class="n">{e(n)}</div>'
            f'<div class="l">{e(lab)}</div></div>' for n, lab in nums) + "</div>")

    lower = ['<div class="lower">']
    if story:
        quote = (story.get("quote") or "").strip()
        lower.append(f'<section class="story"><h2>{e(story.get("title"))}</h2><p>{e(story.get("summary"))}</p>'
                     + (f'<blockquote data-pri="5">“{e(quote)}”<cite>{e(name)}</cite></blockquote>'
                        if quote else "") + "</section>")
    # a bio highlight (or several when there is no story); the headline's line is left out
    facts = [f for f in notable if not (story and "torch" in f.lower())]
    n_facts = 2 if story else (6 if len(bests) <= 5 else 4)
    if not photo:
        n_facts += 2
    if facts:
        title = "From the Hall of Fame biography" if not story else "More from the biography"
        lower.append(f'<section class="facts" data-headskip="1"><h2>{title}</h2><ul>' + "".join(
            f'<li data-pri="{(8 if story else 3) + i}">{e(f)}</li>' for i, f in enumerate(facts[:n_facts + 1]))
            + "</ul></section>")
    if bests:
        cols = 3 if len(bests) > 4 else 2
        rows = "".join(
            '<div class="cell"' + (f' data-pri="{40 - i}"' if i >= cols else "") + f' title="{e(b["note"])}">'
            f'<span class="d">{e(b["dist"])}</span><span class="dots"></span><span class="t">{e(b["time"])}</span></div>'
            for i, b in enumerate(bests[:15]))
        # a long label beside a long time (Half marathon 1:22:32) overflows a third of the card: set that grid smaller
        tight = " tight" if cols == 3 and max(len(b["dist"]) + len(b["time"]) for b in bests[:15]) > 18 else ""
        lower.append(f'<section class="bests"><h2>Lifetime bests</h2><div class="grid{tight}" style="--cols:{cols}">'
                     f'{rows}</div></section>')
    lower.append("</div>")
    parts += lower
    src = sources_line(card, story)
    if src:
        parts.append(f'<div class="foot">{e(src)}</div>')
    parts.append("</div></div>")
    # the headline is not repeated in the facts list: the page script removes the matching item
    dedupe = ("<script>(function(){const h=document.querySelector('.headline');if(!h)return;"
              "document.querySelectorAll('.facts li').forEach(li=>{if(li.textContent===h.textContent)li.remove();});"
              "const ul=document.querySelector('.facts ul');if(ul){const max=" + str(n_facts) + ";"
              "[...ul.children].slice(max).forEach(x=>x.remove());if(!ul.children.length)ul.closest('section').remove();}"
              "})();</script>")
    info = {"race": sig["name"] if sig else None, "accent": pal["acc"], "second": pal["acc2"], "ink": pal["ink"],
            "from_logo": pal["from_logo"], "emblem": emb["name"] if emb else None,
            "place": town or (sig or {}).get("town"), "story": bool(story)}
    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(name)}, Maine Running Hall of '
           f'Fame</title><style>{css(pal)}</style></head><body>{"".join(parts)}'
           f'{FIT.replace("<script>", "<script>" + dedupe[8:-9] + ";", 1)}</body></html>')
    return doc, info


def render(pid: int) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    doc, info = build_html(pid)
    page = OUT / f"{pid}.html"
    page.write_text(doc, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 816, "height": 1056}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(page.as_uri())
        pg.wait_for_load_state("networkidle")
        fit = pg.evaluate("document.body.dataset.fit")
        head = pg.evaluate("document.body.dataset.headline || ''")
        pg.screenshot(path=str(OUT / f"{pid}.png"), full_page=False)
        pg.emulate_media(media="print")
        pg.pdf(path=str(OUT / f"{pid}.pdf"), format="Letter", print_background=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, prefer_css_page_size=True)
        b.close()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", (OUT / f"{pid}.pdf").read_bytes()))
    return {"pid": pid, "fit": fit, "pdf_pages": pages, "headline": head, **info}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pid", type=int, default=157)
    a = ap.parse_args(argv)
    r = render(a.pid)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r["fit"] == "ok" and r["pdf_pages"] == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
