"""Eras view, direction C, "Decade book": one decade per page, real data only.

    python -X utf8 build/variants/eras_C_build.py

Reads data/cards.json, data/eras.json and data/variants/bob_times.json; writes build/variants/eras_C.html and copies
the local photos it uses into build/variants/assets/. Every number on the page is computed here from those files.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DECADES = [1980, 1990, 2000, 2010, 2020]
DEFAULT = 2010

HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
TEND = ["#00BFB2", "#22D3EE", "#67E8F9", "#A5F3FC", "#BFC5D2", "#FBCFE8", "#F9A8D4", "#F57DBF", "#F5559C"]
CUTS = [0.25, 0.75, 1.25, 2.0]


def step(z: float | None) -> int:
    """-4..4 on the cuts at |z| 0.25, 0.75, 1.25, 2.0."""
    if z is None:
        return 0
    a = abs(z)
    k = sum(1 for c in CUTS if a >= c)
    return k if z > 0 else -k


def heat(z):
    return HEAT[step(z) + 4]


def tend(z):
    return TEND[step(z) + 4]


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def plain(s: str) -> str:
    """Plain words for screen readers: no ampersand, middle dot, bar or arrows in visible text."""
    s = s.replace(" & ", " and ").replace("&", " and ").replace("·", ",").replace("|", ",")
    s = re.sub(r"[←-⇿]", "to", s)
    return re.sub(r"\s+", " ", s).strip()


def clock(sec: int | None) -> str:
    if sec is None:
        return ""
    sec = int(round(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def clock_words(sec: int) -> str:
    h, r = divmod(int(round(sec)), 3600)
    m, s = divmod(r, 60)
    parts = []
    if h:
        parts.append(f"{h} hour" + ("s" if h > 1 else ""))
    parts.append(f"{m} minutes")
    parts.append(f"{s} seconds")
    return " ".join(parts)


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


# ── seven-segment race clock ──────────────────────────────────────────────────────────────────────────────────────
SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
       "8": "abcdefg", "9": "abcdfg"}


def seg_paths(x: float) -> dict[str, str]:
    w, h, t = 30, 54, 6.5
    y0, ym, y1 = 0, h / 2, h
    hx0, hx1 = x + t * .7, x + w - t * .7

    def hz(y):
        return (f"M{hx0:.1f} {y:.1f}l{t/2:.1f} {-t/2:.1f}H{hx1 - t/2:.1f}l{t/2:.1f} {t/2:.1f}"
                f"l{-t/2:.1f} {t/2:.1f}H{hx0 + t/2:.1f}Z")

    def vt(xx, ya, yb):
        return (f"M{xx:.1f} {ya + t*.7:.1f}l{t/2:.1f} {t/2:.1f}V{yb - t*.7 - t/2:.1f}l{-t/2:.1f} {t/2:.1f}"
                f"l{-t/2:.1f} {-t/2:.1f}V{ya + t*.7 + t/2:.1f}Z")
    return {"a": hz(y0 + t / 2), "g": hz(ym), "d": hz(y1 - t / 2),
            "f": vt(x + t / 2, y0, ym), "b": vt(x + w - t / 2, y0, ym),
            "e": vt(x + t / 2, ym, y1), "c": vt(x + w - t / 2, ym, y1)}


def sevenseg(text: str, label: str) -> str:
    x, on, off = 4.0, [], []
    for ch in text:
        if ch == ":":
            on.append(f'<rect x="{x+1:.1f}" y="15" width="6" height="6" rx="1"/><rect x="{x+1:.1f}" y="35" width="6" height="6" rx="1"/>')
            x += 12
            continue
        segs = seg_paths(x)
        for k, d in segs.items():
            (on if k in SEG[ch] else off).append(f'<path d="{d}"/>')
        x += 38
    wv = x
    return (f'<svg class="clk" viewBox="0 -3 {wv:.0f} 60" role="img" aria-label="{esc(label)}">'
            f'<g class="off">{"".join(off)}</g><g class="on">{"".join(on)}</g></svg>')


# ── the crests: shapes from the kit (shared/brand/badge.py SHAPES), glyphs drawn for the Hall ─────────────────────
SHAPES = {
    "shield": [[8, 8], [50, 1], [92, 8], [92, 54], [80, 82], [50, 108], [20, 82], [8, 54]],
    "hex": [[50, 1], [96, 28], [96, 82], [50, 109], [4, 82], [4, 28]],
    "kite": [[6, 4], [36, 4], [50, 14], [64, 4], [94, 4], [98, 42], [50, 108], [2, 42]],
    "chevron": [[5, 5], [95, 5], [95, 72], [50, 108], [5, 72]],
    "gem": [[30, 2], [70, 2], [97, 28], [97, 72], [70, 108], [30, 108], [3, 72], [3, 28]],
}
CENTER = {"shield": [50, 50], "hex": [50, 55], "kite": [50, 44], "chevron": [50, 50], "gem": [50, 55]}
W = "#F5F1EA"
GLYPHS = {
    "star": f'<polygon points="24,3 29.6,17.3 44.6,17.8 32.8,27.1 37,41.6 24,33.2 11,41.6 15.2,27.1 3.4,17.8 18.4,17.3" fill="{W}"/>',
    "pine": f'<polygon points="24,2 33,14 28.5,14 37,25 31.5,25 41,38 27,38 27,46 21,46 21,38 7,38 16.5,25 11,25 19.5,14 15,14" fill="{W}"/>',
    "lighthouse": (f'<polygon points="18.5,15 29.5,15 33,45 15,45" fill="{W}"/><rect x="18" y="8" width="12" height="6" fill="{W}"/>'
                   f'<polygon points="16,8 24,1.5 32,8" fill="{W}"/><path d="M19.5 24H28.5M18 34H30" stroke="#1F3D2E" stroke-width="3"/>'
                   f'<path d="M5 6L15 10M5 14L15 12M43 6L33 10M43 14L33 12" stroke="{W}" stroke-width="2.6" stroke-linecap="round"/>'),
    "stopwatch": (f'<circle cx="24" cy="28" r="15.5" stroke="{W}" stroke-width="4.6" fill="none"/><rect x="20" y="3" width="8" height="6" rx="1.5" fill="{W}"/>'
                  f'<path d="M24 28V17.5M24 28L31 32" stroke="{W}" stroke-width="4" stroke-linecap="round"/><path d="M36 11L40 7" stroke="{W}" stroke-width="4" stroke-linecap="round"/>'),
    "flag": (f'<path d="M11 3V46" stroke="{W}" stroke-width="4.2" stroke-linecap="round"/><rect x="13" y="5" width="28" height="20" fill="{W}"/>'
             '<path d="M13 5h7v5h-7zM27 5h7v5h-7zM20 10h7v5h-7zM34 10h7v5h-7zM13 15h7v5h-7zM27 15h7v5h-7zM20 20h7v5h-7zM34 20h7v5h-7z" fill="#1A2329"/>'),
    "laurel": (f'<path d="M17 44C7 38 4 26 8 12M31 44C41 38 44 26 40 12" stroke="{W}" stroke-width="3.6" fill="none" stroke-linecap="round"/>'
               + "".join(f'<ellipse cx="{x}" cy="{y}" rx="3.4" ry="6.2" transform="rotate({r} {x} {y})" fill="{W}"/>'
                         for x, y, r in [(6, 19, -20), (8, 29, -40), (12.5, 38, -60), (42, 19, 20), (40, 29, 40), (35.5, 38, 60)])
               + f'<polygon points="24,9 27,17 35,17 28.5,22 31,30 24,25 17,30 19.5,22 13,17 21,17" fill="{W}"/>'),
    "rings": "".join(f'<circle cx="{x}" cy="{y}" r="7.6" stroke="{W}" stroke-width="3" fill="none"/>'
                     for x, y in [(9, 19), (24, 19), (39, 19), (16.5, 28), (31.5, 28)]),
    "flame": (f'<path d="M24 3C31 12 36 17 36 25C36 32 30.5 36 24 36C17.5 36 12 32 12 25C12 19 16 15 19 10C20 16 22 18 24 18C25 13 25 8 24 3Z" fill="{W}"/>'
              f'<polygon points="17,37 31,37 27,47 21,47" fill="{W}"/>'),
    "key": (f'<circle cx="15" cy="15" r="10" stroke="{W}" stroke-width="4.6" fill="none"/>'
            f'<path d="M22 22L42 42M33 33L38 28M38 38L43 33" stroke="{W}" stroke-width="4.6" stroke-linecap="round"/>'),
    "compass": (f'<circle cx="24" cy="24" r="19" stroke="{W}" stroke-width="3.6" fill="none"/>'
                f'<polygon points="24,6 29,24 24,42 19,24" fill="{W}"/><circle cx="24" cy="24" r="3" fill="#1A2329"/>'),
    "gavel": (f'<rect x="20" y="4" width="22" height="12" rx="2" transform="rotate(40 31 10)" fill="{W}"/>'
              f'<path d="M24 19L7 38" stroke="{W}" stroke-width="5" stroke-linecap="round"/><rect x="22" y="40" width="22" height="5" rx="2" fill="{W}"/>'),
    "stripes": (f'<path d="M8 22H40M8 31H40M8 40H40" stroke="{W}" stroke-width="4.2" stroke-linecap="round"/>'
                f'<polygon points="24,2 26.8,9.5 34.5,9.6 28.4,14.4 30.6,21.6 24,17.3 17.4,21.6 19.6,14.4 13.5,9.6 21.2,9.5" fill="{W}"/>'),
}
# name: (shape, glyph, face hue, tier). Hues are identity (Maine palette), never a value.
BADGES = {
    "Olympian": ("gem", "rings", "#C9A15A", 1),
    "Founder": ("gem", "key", "#C9A15A", 1),
    "Olympic Torchbearer": ("gem", "flame", "#C9A15A", 1),
    "National Champion": ("shield", "star", "#2F7A5B", 2),
    "New England Champion": ("shield", "lighthouse", "#3B6C86", 2),
    "State Champion": ("shield", "pine", "#2F6B4E", 2),
    "Record Setter": ("hex", "stopwatch", "#2384BD", 3),
    "Course Record": ("hex", "flag", "#2C6F9A", 3),
    "All-American": ("chevron", "stripes", "#9C7E56", 3),
    "Hall of Famer": ("chevron", "laurel", "#A88A60", 3),
    "Chair": ("kite", "gavel", "#6E7780", 4),
    "Board": ("kite", "compass", "#5B636B", 4),
}
ORDER = list(BADGES)


def pts(poly, c=None, k=1.0):
    if c is None:
        return " ".join(f"{x:g},{y:g}" for x, y in poly)
    return " ".join(f"{c[0] + (x - c[0]) * k:.1f},{c[1] + (y - c[1]) * k:.1f}" for x, y in poly)


def crest_symbol(name: str) -> str:
    shape, glyph, hue, tier = BADGES[name]
    poly, c = SHAPES[shape], CENTER[shape]
    sid = "cr-" + re.sub(r"[^a-z]", "", name.lower())
    holo = ""
    if tier == 1:
        holo = (f'<polygon points="{pts(poly, c, .9)}" fill="url(#holo)" opacity=".55"/>')
    return (f'<symbol id="{sid}" viewBox="-8 -8 116 126">'
            f'<polygon points="{pts(poly, c, 1.09)}" fill="none" stroke="#0B100E" stroke-width="7"/>'
            f'<polygon points="{pts(poly, c, 1.09)}" fill="none" stroke="#DDC4A5" stroke-width="{3 if tier < 3 else 2}"/>'
            f'<polygon points="{pts(poly)}" fill="#0E1512"/>'
            f'<polygon points="{pts(poly, c, .93)}" fill="{hue}"/>'
            f'<polygon points="{pts(poly, c, .93)}" fill="url(#crest-shade)"/>'
            f'{holo}'
            f'<polygon points="{pts(poly, c, .93)}" fill="none" stroke="#F5F1EA" stroke-opacity=".45" stroke-width="1.6"/>'
            f'<polygon points="{pts(poly, c, .80)}" fill="none" stroke="#0B100E" stroke-opacity=".45" stroke-width="1.4"/>'
            f'<g transform="translate({c[0] - 24 * 1.08:.1f} {c[1] - 24 * 1.08:.1f}) scale(1.08)" '
            f'style="filter:drop-shadow(0 2px 1px rgba(0,0,0,.6))">{GLYPHS[glyph]}</g></symbol>')


def crest(name: str, cls: str = "cr") -> str:
    sid = "cr-" + re.sub(r"[^a-z]", "", name.lower())
    return f'<svg class="{cls}" viewBox="-8 -8 116 126" aria-hidden="true"><use href="#{sid}"/></svg>'


# ── data ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def load():
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf8"))
    eras = json.loads((DATA / "eras.json").read_text(encoding="utf8"))
    bob = json.loads((DATA / "variants" / "bob_times.json").read_text(encoding="utf8"))
    return cards, eras, bob


def initials(card) -> list[str]:
    name = plain(card["name"])
    if card["kind"] == "team":
        m = re.match(r"(\d{4})", name)
        return [m.group(1)] if m else [name[:2].upper()]
    if card["kind"] == "pair":
        out = []
        for part in re.split(r"\s+and\s+", name):
            ws = [w for w in re.findall(r"[A-Za-z][A-Za-z'.-]*", part)]
            out.append((ws[0][0] + ws[-1][0]).upper() if len(ws) > 1 else ws[0][:2].upper())
        return out
    ws = [w for w in re.findall(r"[A-Za-z][A-Za-z'.-]*", re.sub(r"\(.*?\)|\".*?\"", "", name))
          if w.lower() not in {"jr", "sr", "ii", "iii", "dr"}]
    return [(ws[0][0] + ws[-1][0]).upper()] if len(ws) > 1 else [ws[0][:2].upper()]


def photo_src(card) -> str | None:
    if not card.get("photos"):
        return None
    p = card["photos"][0]
    url = p["url"]
    if url.startswith("http"):
        return url.split("?")[0] + "?w=400"
    src = DATA / url
    if src.exists():
        dst = OUT / "assets" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return "assets/" + src.name
    return None


def badge_list(card) -> list[dict]:
    seen, out = set(), []
    for b in card.get("badges") or []:
        if b["name"] in BADGES and b["name"] not in seen:
            seen.add(b["name"])
            out.append(b)
    out.sort(key=lambda b: ORDER.index(b["name"]))
    return out


def best_record(card, lo=None, hi=None):
    best = card.get("best") or {}
    rows = [r for r in best.values() if r.get("time_s") and r.get("plausible", True)]
    if lo is not None:
        inside = [r for r in rows if r.get("year") and lo <= r["year"] <= hi]
        if inside:
            rows = inside
    if not rows:
        return None
    r = sorted(rows, key=lambda r: -(r.get("distance_km") or 0))[0]
    return r


def build_decade(d, cards, series, bob):
    lo, hi = d, d + 9
    people = [c for c in cards if c["kind"] != "race" and lo <= c["class_year"] <= hi]
    people.sort(key=lambda c: (0 if c.get("photos") else 1, c["class_year"], c["name"]))
    races_in = [c for c in cards if c["kind"] == "race" and lo <= c["class_year"] <= hi]
    races_touch = []
    for c in cards:
        if c["kind"] != "race" or c in races_in:
            continue
        yrs = sorted({y for y in (c.get("years_active") or []) if lo <= y <= hi})
        if yrs:
            races_touch.append((c, yrs))
    n_all = len(people) + len(races_in)

    tiles = []
    for c in people:
        bl = badge_list(c)
        town = (c.get("hometown") or {}).get("town")
        note = [plain(c["name"]), f"Class of {c['class_year']}"]
        if town:
            note.append(plain(town))
        if bl:
            note.append("Honours: " + ", ".join(b["name"] for b in bl))
        tiles.append({
            "name": plain(c["name"]), "cy": c["class_year"], "kind": c["kind"], "ini": initials(c),
            "photo": photo_src(c), "alt": plain((c["photos"][0].get("alt") or c["name"])) if c.get("photos") else "",
            "crests": [b["name"] for b in bl[:2]], "more": max(0, len(bl) - 2),
            "note": ". ".join(note),
        })

    race_items = []
    for c in races_in:
        r = best_record(c)
        race_items.append({"name": plain(c["name"]), "cy": c["class_year"],
                           "town": plain((c.get("hometown") or {}).get("town") or "Maine"),
                           "why": f"Inducted {c['class_year']}",
                           "rec": clock(r["time_s"]) if r else None, "rec_year": r.get("year") if r else None,
                           "rec_dist": r.get("distance_text") if r else None,
                           "note": plain(((c.get("notable") or [""])[0]) if isinstance(c.get("notable"), list) else "")})
    for c, yrs in races_touch:
        r = best_record(c, lo, hi)
        yrs_txt = " and ".join(str(y) for y in yrs) if len(yrs) < 3 else ", ".join(str(y) for y in yrs[:-1]) + " and " + str(yrs[-1])
        race_items.append({"name": plain(c["name"]), "cy": c["class_year"],
                           "town": plain((c.get("hometown") or {}).get("town") or "Maine"),
                           "why": f"Run in {yrs_txt}",
                           "rec": clock(r["time_s"]) if r and r.get("year") and lo <= r["year"] <= hi else None,
                           "rec_year": r.get("year") if r else None, "rec_dist": r.get("distance_text") if r else None,
                           "note": plain(((c.get("notable") or [""])[0]) if isinstance(c.get("notable"), list) else "")})

    # class years: inductees per class (a how-often count: cyan to pink by z among the decade's classes)
    classes = {}
    for c in cards:
        if lo <= c["class_year"] <= hi:
            classes[c["class_year"]] = classes.get(c["class_year"], 0) + 1
    vals = list(classes.values())
    mu = statistics.mean(vals) if vals else 0
    sd = statistics.pstdev(vals) if len(vals) > 1 else 0
    class_rows = [{"year": y, "n": n, "z": ((n - mu) / sd) if sd else 0.0} for y, n in sorted(classes.items())]
    for r in class_rows:
        r["fill"] = tend(r["z"])
        r["word"] = "about the middle" if step(r["z"]) == 0 else ("more than most" if r["z"] > 0 else "fewer than most")

    # the volumes: years of the decade the Results Project covers
    yrs = series["year"]
    cov = [i for i, y in enumerate(yrs) if lo <= y <= hi and series["finishers"][i]]
    vol = None
    if cov:
        cy = [yrs[i] for i in cov]
        fin = sum(series["finishers"][i] for i in cov)
        races = sum(series["races"][i] for i in cov)
        m5 = [series["median_5K"][i] for i in cov if series["median_5K"][i]]
        m10 = [series["median_10K"][i] for i in cov if series["median_10K"][i]]
        span = f"{cy[0]}" if len(cy) == 1 else f"{cy[0]} to {cy[-1]}"
        partial = [yrs[i] for i in cov if series["finishers"][i] < 10000]
        vol = {"span": span, "n_years": len(cy), "finishers": fin, "races": races,
               "m5": statistics.median(m5) if m5 else None, "m10": statistics.median(m10) if m10 else None,
               "n5": sum(series["n_5K"][i] for i in cov), "n10": sum(series["n_10K"][i] for i in cov),
               "partial": partial}

    # the founder's finishes in the decade (plausible rows only; the rest counted, never charted)
    def yr(r):
        return r.get("year") or (int(r["date"][:4]) if r.get("date") else None)
    rows = [r for r in bob["volume_finishes"] if yr(r) and lo <= yr(r) <= hi]
    ok = [r for r in rows if r.get("plausible") and r.get("z_vs_field") is not None]
    founder = None
    if ok:
        b = max(ok, key=lambda r: r["z_vs_field"])
        ag = [r for r in ok if r.get("age_group_place") and r.get("age_group_field")]
        a = min(ag, key=lambda r: (r["age_group_place"], -r["age_group_field"])) if ag else None
        top = sorted(ok, key=lambda r: -r["z_vs_field"])
        fins = [{"race": plain(r["race"].title()), "year": yr(r), "time": clock(r["time_s"]), "dist": r.get("distance") or "",
                 "beat": r["beat"], "field": r["field"], "z": r["z_vs_field"], "fill": heat(r["z_vs_field"]),
                 "ag": (f'{ordinal(r["age_group_place"])} of {r["age_group_field"]}, ages {r["age_group"]}'
                        if r.get("age_group_place") and r.get("age_group_field") else "")} for r in top]
        founder = {"n": len(ok), "set_aside": len(rows) - len(ok), "beat": b["beat"], "field": b["field"], "fins": fins,
                   "z": b["z_vs_field"], "fill": heat(b["z_vs_field"]), "race": plain(b["race"].title()),
                   "year": yr(b), "time": clock(b["time_s"]),
                   "ag": ({"place": a["age_group_place"], "of": a["age_group_field"], "grp": a["age_group"],
                           "race": plain(a["race"].title()), "year": yr(a)} if a else None)}

    # honours of the decade's inductees (counts: cyan to pink by z among the decade's honours)
    tally = {}
    for c in cards:
        if lo <= c["class_year"] <= hi:
            for b in badge_list(c):
                tally[b["name"]] = tally.get(b["name"], 0) + 1
    tv = list(tally.values())
    tmu = statistics.mean(tv) if tv else 0
    tsd = statistics.pstdev(tv) if len(tv) > 1 else 0
    honours = [{"name": k, "n": v, "fill": tend((v - tmu) / tsd if tsd else 0)}
               for k, v in sorted(tally.items(), key=lambda kv: (-kv[1], ORDER.index(kv[0])))]

    n_photo = sum(1 for t in tiles if t["photo"])
    return {"d": d, "label": f"{d}s", "lo": lo, "hi": hi, "n": n_all, "n_people": len(people),
            "n_races": len(races_in), "n_photo": n_photo, "tiles": tiles, "races": race_items,
            "classes": class_rows, "vol": vol, "founder": founder, "honours": honours}


# ── page ──────────────────────────────────────────────────────────────────────────────────────────────────────────
CSS = r"""
:root{
  --pine:#1F3D2E; --pine2:#2F5A43; --pine3:#3E8E6E; --slate:#2C4A5E; --ocean:#4A7891; --link:#2384BD;
  --g1:#3A3F44; --g2:#5B636B; --g3:#8B949C; --wood:#C9B08A; --sand:#DDC4A5; --drift:#E9DDC8; --ink:#F5F1EA;
  --inkd:#0A1222; --night1:#121A17; --night2:#1A2329; --deep:#0D1311;
  --gap:clamp(12px, 1.75vh, 22px); --ctl:clamp(56px, 6vh, 66px); --rad:18px;
  --disp:Georgia, "Times New Roman", serif; --num:Bahnschrift, "DIN Alternate", system-ui, sans-serif;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden}
body{color:var(--ink);font:600 24px/1.25 var(--num);background:var(--night1);
  background-image:
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='260' height='260'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .86 0 0 0 0 .80 0 0 0 0 .70 0 0 0 .07 0'/%3E%3C/filter%3E%3Crect width='260' height='260' filter='url(%23n)'/%3E%3C/svg%3E"),
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='900' height='600' viewBox='0 0 900 600' fill='none' stroke='%23C9B08A' stroke-opacity='.075' stroke-width='1.6'%3E%3Cpath d='M-20 120C120 60 240 170 380 120S640 30 920 110'/%3E%3Cpath d='M-20 160C130 100 250 215 390 160S650 70 920 150'/%3E%3Cpath d='M-20 205C140 145 260 260 400 205S660 115 920 195'/%3E%3Cpath d='M-20 420C150 380 300 470 470 420S720 350 920 410'/%3E%3Cpath d='M-20 465C160 425 310 515 480 465S730 395 920 455'/%3E%3Cpath d='M-20 510C170 470 320 560 490 510S740 440 920 500'/%3E%3Cellipse cx='690' cy='300' rx='120' ry='60'/%3E%3Cellipse cx='690' cy='300' rx='75' ry='36'/%3E%3Cellipse cx='690' cy='300' rx='32' ry='14'/%3E%3Cellipse cx='170' cy='310' rx='90' ry='44'/%3E%3Cellipse cx='170' cy='310' rx='46' ry='20'/%3E%3C/svg%3E"),
    radial-gradient(60% 50% at 0% 0%, rgba(62,142,110,.20), transparent 70%),
    radial-gradient(55% 50% at 100% 20%, rgba(35,132,189,.16), transparent 70%),
    radial-gradient(60% 45% at 60% 100%, rgba(201,176,138,.12), transparent 70%),
    linear-gradient(160deg, #121A17, #16201D 45%, #1A2329);
  background-size:260px 260px, 900px 600px, auto, auto, auto, auto}
button{font:inherit;color:inherit;cursor:pointer}
button:focus-visible{outline:4px solid var(--sand);outline-offset:3px}
.app{height:100vh;display:grid;grid-template-rows:auto auto minmax(0,1fr);gap:var(--gap);padding:var(--gap)}

/* the road: decade mile markers on a road with a centre line */
.road{position:relative;display:flex;align-items:center;gap:14px;padding:8px 10px;border-radius:999px;
  background:linear-gradient(180deg,#2A2F33,#22272B);
  box-shadow:inset 0 2px 10px rgba(0,0,0,.6), inset 0 0 0 1px rgba(0,0,0,.5), 0 1px 0 rgba(245,241,234,.08)}
.road::before{content:"";position:absolute;left:24px;right:24px;top:50%;height:5px;margin-top:-2.5px;
  background:repeating-linear-gradient(90deg, rgba(221,196,165,.55) 0 34px, transparent 34px 60px);border-radius:3px}
.mk{position:relative;flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:var(--ctl);
  border-radius:12px;border:3px solid var(--ink);background:linear-gradient(180deg,#2B5A43,#1F3D2E);
  box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 rgba(245,241,234,.22), 0 8px 14px -6px rgba(0,0,0,.8);
  font:700 30px/1 var(--num);letter-spacing:.01em;font-variant-numeric:tabular-nums}
.mk small{font:700 22px/1 var(--num);color:var(--drift);margin-top:3px}
.mk[aria-current="page"]{background:linear-gradient(180deg,#F3EADB,#E2D2B6);color:var(--pine);border-color:var(--link);
  box-shadow:0 0 0 2px #0B100E, 0 0 0 5px rgba(35,132,189,.55), 0 0 22px 2px rgba(35,132,189,.55), inset 0 2px 0 #fff}
.mk[aria-current="page"] small{color:#24442F}
.nav{flex:none;display:inline-flex;align-items:center;gap:12px;min-height:var(--ctl);padding:0 26px;border-radius:999px;
  font:700 26px/1 var(--num);background:linear-gradient(180deg,#46505A,#2E353B);border:2px solid #0B100E;
  box-shadow:0 0 0 2px rgba(35,132,189,.7), inset 0 2px 0 rgba(245,241,234,.25), inset 0 -3px 0 rgba(0,0,0,.35), 0 0 16px -4px rgba(35,132,189,.8)}
.nav:disabled{opacity:1;color:var(--g3);box-shadow:0 0 0 2px var(--g2), inset 0 2px 0 rgba(245,241,234,.12);cursor:default}
.chev{width:0;height:0;border-top:11px solid transparent;border-bottom:11px solid transparent}
.chev.l{border-right:15px solid currentColor}.chev.r{border-left:15px solid currentColor}

/* glass panel, a level above the ground */
.glass{position:relative;border-radius:var(--rad);isolation:isolate;
  background:
    repeating-linear-gradient(118deg, rgba(245,241,234,.035) 0 2px, transparent 2px 16px),
    linear-gradient(165deg, rgba(47,90,67,.62), rgba(32,52,48,.72) 45%, rgba(28,40,48,.86));
  border:1px solid rgba(74,120,145,.55);
  box-shadow:inset 0 1px 0 rgba(245,241,234,.20), inset 0 0 0 1px rgba(0,0,0,.25), 0 22px 40px -22px rgba(0,0,0,.95)}
.hud::after{content:"";position:absolute;inset:7px;pointer-events:none;z-index:5;
  --a:#DDC4A5; --b:#4FA3D6; --l:22px; --w:3px;
  background:
   linear-gradient(var(--a),var(--a)) top left/var(--l) var(--w) no-repeat, linear-gradient(var(--a),var(--a)) top left/var(--w) var(--l) no-repeat,
   linear-gradient(var(--a),var(--a)) top right/var(--l) var(--w) no-repeat, linear-gradient(var(--a),var(--a)) top right/var(--w) var(--l) no-repeat,
   linear-gradient(var(--b),var(--b)) bottom left/var(--l) var(--w) no-repeat, linear-gradient(var(--b),var(--b)) bottom left/var(--w) var(--l) no-repeat,
   linear-gradient(var(--b),var(--b)) bottom right/var(--l) var(--w) no-repeat, linear-gradient(var(--b),var(--b)) bottom right/var(--w) var(--l) no-repeat}

/* hero banner */
.hero{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:clamp(18px,2.4vw,44px);
  padding:clamp(12px,1.9vh,24px) clamp(22px,2.4vw,40px) clamp(24px,3vh,36px) clamp(30px,2.8vw,48px);overflow:hidden;
  background:
    repeating-linear-gradient(135deg, rgba(245,241,234,.05) 0 3px, transparent 3px 18px),
    radial-gradient(60% 140% at 0% 50%, rgba(62,142,110,.45), transparent 70%),
    radial-gradient(50% 140% at 100% 40%, rgba(35,132,189,.30), transparent 70%),
    linear-gradient(165deg, rgba(47,90,67,.80), rgba(28,40,48,.92))}
.hero::before{content:"";position:absolute;left:0;top:0;bottom:0;width:12px;background:linear-gradient(180deg,#3E8E6E,#2384BD 60%,#C9B08A);
  box-shadow:0 0 18px rgba(35,132,189,.6)}
.tape{position:absolute;left:12px;right:0;bottom:0;height:14px;
  background:repeating-linear-gradient(90deg,#E9DDC8 0 14px,#1A2329 14px 28px),#1A2329;
  opacity:.9}
.tape::after{content:"";position:absolute;inset:7px 0 0 0;background:repeating-linear-gradient(90deg,#1A2329 0 14px,#E9DDC8 14px 28px)}
.eyebrow{font:700 24px/1.1 var(--num);color:var(--sand);letter-spacing:.02em}
.ttl{margin:2px 0 0;font:700 clamp(72px,10.2vh,112px)/0.95 var(--disp);letter-spacing:-.02em;color:var(--ink);
  background:linear-gradient(180deg,#FFFFFF 0 54%,#F5F1EA 54% 56%,#E9DDC8 56%);-webkit-background-clip:text;background-clip:text;
  -webkit-text-fill-color:transparent;filter:drop-shadow(0 3px 10px rgba(0,0,0,.6))}
.sub{display:flex;align-items:baseline;gap:12px;margin-top:6px;font:700 26px/1.1 var(--num);color:var(--drift)}
.sub b{font:700 56px/1 var(--num);color:var(--ink);font-variant-numeric:tabular-nums}

/* the timing mat: one chip per class year */
.mat{display:grid;grid-template-rows:auto minmax(0,1fr);gap:10px;min-width:0}
.mathead{display:flex;align-items:center;gap:16px}
.mathead .lbl{font:700 26px/1.1 var(--num);color:var(--sand)}
.mathead .cap{font:600 22px/1.1 var(--num);color:var(--drift)}
.twin{margin-left:auto;min-height:56px;padding:0 22px;border-radius:999px;font:700 24px/1 var(--num);
  background:linear-gradient(180deg,#3A4A55,#26323A);border:2px solid #0B100E;
  box-shadow:0 0 0 2px rgba(221,196,165,.65), inset 0 2px 0 rgba(245,241,234,.22)}
.lanes{display:flex;gap:10px;padding:10px;border-radius:16px;background:rgba(10,14,13,.55);
  box-shadow:inset 0 3px 12px rgba(0,0,0,.65), inset 0 0 0 1px rgba(0,0,0,.4);
  background-image:repeating-linear-gradient(90deg, rgba(245,241,234,.06) 0 2px, transparent 2px 10px)}
.cls{flex:1 1 0;min-width:0;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 10px 8px 16px;border-radius:999px;
  background:linear-gradient(180deg,#3A444C,#283037);border:2px solid #0B100E;
  box-shadow:inset 0 2px 0 rgba(245,241,234,.18), 0 6px 12px -6px rgba(0,0,0,.9);
  clip-path:inset(0 100% 0 0 round 999px);animation:wipe .7s cubic-bezier(.2,.7,.2,1) forwards}
.cls .y{font:700 26px/1 var(--num);font-variant-numeric:tabular-nums}
.cls .n{min-width:52px;text-align:center;padding:6px 10px;border-radius:999px;color:var(--inkd);font:700 30px/1 var(--num);
  font-variant-numeric:tabular-nums;box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 rgba(255,255,255,.6), inset 0 -3px 0 rgba(0,0,0,.18)}
@keyframes wipe{to{clip-path:inset(0 0 0 0 round 999px)}}

/* body */
.body{display:grid;grid-template-columns:minmax(0,1.78fr) minmax(0,1fr);gap:var(--gap);min-height:0}
.side{display:grid;grid-template-rows:minmax(0,1.12fr) minmax(0,1fr);gap:var(--gap);min-height:0}
.pnl{display:grid;grid-template-rows:auto minmax(0,1fr);min-height:0;overflow:hidden}
.ph{position:relative;display:flex;align-items:center;gap:14px;padding:12px 16px 12px 30px;
  border-bottom:1px solid rgba(74,120,145,.5);
  background:linear-gradient(90deg, rgba(221,196,165,.18), transparent 60%), rgba(16,26,24,.35);
  border-radius:var(--rad) var(--rad) 0 0}
.ph::before{content:"";position:absolute;left:0;top:10px;bottom:10px;width:9px;border-radius:0 6px 6px 0;background:var(--rail,#C9B08A);
  box-shadow:0 0 14px var(--rail,#C9B08A)}
.ph h2{margin:0;font:700 clamp(30px,3.4vh,38px)/1.05 var(--disp);white-space:nowrap}
.ph .cap{font:600 22px/1.1 var(--num);color:var(--drift);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.pager{margin-left:auto;display:flex;align-items:center;gap:10px;flex:none}
.pager .pg{font:700 24px/1 var(--num);color:var(--drift);font-variant-numeric:tabular-nums;white-space:nowrap}
.pbtn{display:inline-flex;align-items:center;gap:10px;min-height:56px;padding:0 20px;border-radius:999px;font:700 24px/1 var(--num);
  background:linear-gradient(180deg,#46505A,#2E353B);border:2px solid #0B100E;
  box-shadow:0 0 0 2px rgba(35,132,189,.7), inset 0 2px 0 rgba(245,241,234,.25), inset 0 -3px 0 rgba(0,0,0,.35)}
.pbtn:disabled{color:var(--g3);box-shadow:0 0 0 2px var(--g2);cursor:default}
.pbtn .chev{border-top-width:9px;border-bottom-width:9px}.pbtn .chev.l{border-right-width:12px}.pbtn .chev.r{border-left-width:12px}
.well{margin:14px;min-height:0;border-radius:14px;background:rgba(9,13,12,.5);
  box-shadow:inset 0 3px 14px rgba(0,0,0,.7), inset 0 0 0 1px rgba(0,0,0,.45);overflow:hidden}

/* face plates */
.grid{height:100%;display:grid;gap:18px;padding:16px}
.fp{position:relative;display:grid;grid-template-rows:minmax(0,1fr) auto;min-height:0;border-radius:16px;overflow:hidden;isolation:isolate;
  border:1.5px solid transparent;
  background:linear-gradient(170deg,#2B4A3D,#1C2C2A 60%,#17232A) padding-box,
    linear-gradient(140deg, rgba(221,196,165,.95), rgba(74,120,145,.8) 50%, rgba(35,132,189,.9)) border-box;
  box-shadow:inset 0 1px 0 rgba(245,241,234,.25), 0 16px 26px -14px rgba(0,0,0,.95);
  clip-path:inset(0 0 100% 0 round 16px);animation:draw .8s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes draw{to{clip-path:inset(0 0 0 0 round 16px)}}
.fp .media{position:relative;min-height:0;overflow:hidden}
.fp img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 22%;
  filter:saturate(.92) contrast(1.04)}
.fp .media::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,transparent 62%,rgba(10,16,14,.55));pointer-events:none}
.fp .band{position:relative;padding:10px 14px 12px;background:linear-gradient(180deg,#22352E,#18242A);
  border-top:3px solid #C9B08A;box-shadow:inset 0 1px 0 rgba(245,241,234,.18)}
.fp .nm{font:700 32px/1.08 var(--disp);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
  min-height:2.16em;text-wrap:balance}
.tag{position:absolute;left:12px;top:12px;z-index:2;padding:12px 14px 7px;border-radius:7px;color:var(--pine);
  font:700 28px/1 var(--num);font-variant-numeric:tabular-nums;background:linear-gradient(180deg,#F6EEDF,#E2D2B6);
  box-shadow:0 0 0 2px #0B100E, 0 6px 12px -4px rgba(0,0,0,.9), inset 0 -2px 0 rgba(0,0,0,.12)}
.tag::before,.tag::after{content:"";position:absolute;top:4px;width:6px;height:6px;border-radius:50%;background:#5B636B;box-shadow:inset 0 1px 1px rgba(0,0,0,.7)}
.tag::before{left:6px}.tag::after{right:6px}
.crs{position:absolute;right:10px;top:8px;z-index:2;display:flex;gap:4px;align-items:flex-start}
.cr{width:clamp(50px,5.4vh,64px);height:auto;filter:drop-shadow(0 4px 6px rgba(0,0,0,.8))}
.more{align-self:center;min-width:44px;padding:6px 8px;border-radius:999px;text-align:center;font:700 22px/1 var(--num);color:var(--ink);
  background:rgba(13,19,17,.88);box-shadow:0 0 0 2px #C9B08A}
/* the bib: a monogram tile with safety-pin holes */
.bib{position:absolute;inset:clamp(10px,1.4vh,16px);display:grid;grid-template-rows:auto minmax(0,1fr);border-radius:10px;overflow:hidden;color:var(--pine);
  background:
    radial-gradient(circle at 14px 14px, #1A2329 0 5px, #8B949C 5px 6.5px, transparent 7px),
    radial-gradient(circle at calc(100% - 14px) 14px, #1A2329 0 5px, #8B949C 5px 6.5px, transparent 7px),
    radial-gradient(circle at 14px calc(100% - 14px), #1A2329 0 5px, #8B949C 5px 6.5px, transparent 7px),
    radial-gradient(circle at calc(100% - 14px) calc(100% - 14px), #1A2329 0 5px, #8B949C 5px 6.5px, transparent 7px),
    repeating-linear-gradient(0deg, rgba(31,61,46,.035) 0 2px, transparent 2px 6px),
    linear-gradient(180deg,#F4EBDC,#E4D4B9);
  box-shadow:0 0 0 2px #0B100E, 0 10px 18px -8px rgba(0,0,0,.9), inset 0 2px 0 #fff, inset 0 -3px 0 rgba(0,0,0,.08)}
.bib .strip{margin:0 26px;margin-top:22px;padding:6px 8px;border-radius:6px;background:linear-gradient(180deg,#2C4A5E,#223B4C);color:var(--ink);
  text-align:center;font:700 24px/1 var(--num);font-variant-numeric:tabular-nums}
.bib .ini{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:0;font:700 clamp(72px,10vh,112px)/0.92 var(--disp);
  letter-spacing:-.02em;text-shadow:0 1px 0 rgba(255,255,255,.7)}
.bib .ini.two{font-size:clamp(50px,6.4vh,72px)}
.bib .ini small{font:700 26px/1 var(--num);letter-spacing:0;margin-top:4px}
.fin{grid-column:span var(--span,1);display:flex;flex-direction:column;justify-content:center;align-items:center;gap:12px;border-radius:16px;text-align:center;
  padding:16px;background:rgba(16,26,24,.4);border:2px dashed rgba(221,196,165,.5);position:relative;overflow:hidden}
.fin .ftape{position:absolute;left:0;right:0;top:50%;height:22px;margin-top:-11px;transform:none;
  background:repeating-linear-gradient(90deg,#E9DDC8 0 22px,#1A2329 22px 44px);opacity:.16}
.fin b{position:relative;font:700 clamp(36px,4.4vh,48px)/1 var(--disp);color:var(--ink)}
.fin span{position:relative;font:700 24px/1.2 var(--num);color:var(--drift)}

/* lists (races, numbers) */
.list{height:100%;display:flex;flex-direction:column;gap:14px;padding:14px;overflow:hidden}
.list > *{flex:none}
.list.fill > *{flex:1 1 auto}
.race{position:relative;display:grid;grid-template-columns:auto minmax(0,1fr);align-items:stretch;gap:0;border-radius:12px;overflow:hidden;
  background:linear-gradient(180deg,#2E5870,#244659);box-shadow:0 0 0 2px #0B100E, inset 0 1px 0 rgba(245,241,234,.25), 0 10px 16px -10px rgba(0,0,0,.9);
  clip-path:inset(0 100% 0 0 round 12px);animation:wipe2 .8s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes wipe2{to{clip-path:inset(0 0 0 0 round 12px)}}
.race::before{content:"";position:absolute;inset:0;pointer-events:none;
  background:repeating-linear-gradient(180deg, transparent 0 calc(50% - 1px), rgba(245,241,234,.35) calc(50% - 1px) calc(50% + 1px), transparent calc(50% + 1px) 100%)}
.lane{display:flex;align-items:center;justify-content:center;width:72px;background:linear-gradient(180deg,#1E3443,#18303F);
  border-right:3px solid rgba(245,241,234,.75);font:700 48px/1 var(--num);color:var(--ink);font-variant-numeric:tabular-nums}
.rb{position:relative;margin:10px 12px 10px 14px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;align-items:center;
  padding:14px 18px 12px 22px;border-radius:9px;color:var(--pine);
  background:
    radial-gradient(circle at 10px 10px, #1A2329 0 4px, #8B949C 4px 5.5px, transparent 6px),
    radial-gradient(circle at calc(100% - 10px) 10px, #1A2329 0 4px, #8B949C 4px 5.5px, transparent 6px),
    radial-gradient(circle at 10px calc(100% - 10px), #1A2329 0 4px, #8B949C 4px 5.5px, transparent 6px),
    radial-gradient(circle at calc(100% - 10px) calc(100% - 10px), #1A2329 0 4px, #8B949C 4px 5.5px, transparent 6px),
    linear-gradient(180deg,#F4EBDC,#E4D4B9);box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 #fff}
.rb .rn{grid-column:1/-1;font:700 30px/1.1 var(--disp);color:#16301F;text-wrap:balance}
.rb .rw{font:700 24px/1.15 var(--num);color:#2A3B33}
.rb .rec{display:flex;align-items:center;gap:10px;justify-self:end;padding:6px 12px;border-radius:10px;background:#141B1F;
  box-shadow:inset 0 2px 8px rgba(0,0,0,.8), 0 0 0 2px #0B100E}
.rb .rec span{font:700 22px/1.05 var(--num);color:var(--drift);text-align:right}
.rb .rec .clk{height:44px}
.clk{display:block;width:auto}
.clk .off{fill:rgba(245,241,234,.07)}
.clk .on{fill:#F8EAC8;filter:drop-shadow(0 0 3px rgba(248,234,200,.75))}

/* stat capsules: a label stack left, the big number in a raised capsule right */
.nums{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.cap2{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 12px 12px 18px;border-radius:16px;
  background:rgba(9,13,12,.45);box-shadow:inset 0 2px 10px rgba(0,0,0,.65), inset 0 0 0 1px rgba(0,0,0,.4)}
.cap2 .ls{display:flex;flex-direction:column;gap:2px;min-width:0}
.cap2 .ls b{font:700 26px/1.1 var(--num);color:var(--sand)}
.cap2 .ls span{font:600 22px/1.1 var(--num);color:var(--drift)}
.cap2 .v{padding:8px 18px;border-radius:999px;font:700 clamp(44px,5vh,56px)/1 var(--num);font-variant-numeric:tabular-nums;
  background:linear-gradient(180deg,#4A5862,#2E383F);border:2px solid #0B100E;
  box-shadow:0 0 0 2px rgba(35,132,189,.55), inset 0 2px 0 rgba(245,241,234,.3), inset 0 -3px 0 rgba(0,0,0,.3)}
.cap2 .v.clock{padding:10px 16px;border-radius:12px;background:#141B1F;box-shadow:inset 0 2px 8px rgba(0,0,0,.9), 0 0 0 2px #0B100E, 0 0 0 4px #3A3F44}
.cap2 .v.clock .clk{height:clamp(48px,5.6vh,60px)}
.full{grid-column:1/-1}
.founder{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 16px;align-items:center;padding:12px 16px;border-radius:16px;
  background:linear-gradient(90deg, rgba(201,176,138,.16), transparent 70%), rgba(9,13,12,.45);
  box-shadow:inset 0 2px 10px rgba(0,0,0,.65), inset 0 0 0 1px rgba(0,0,0,.4)}
.founder .cr{width:64px;grid-row:span 2}
.founder .who{font:700 28px/1.1 var(--disp)}
.founder .who span{font:600 22px/1 var(--num);color:var(--drift);margin-left:8px}
.chips{display:flex;flex-wrap:wrap;gap:10px}
.hchip{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:6px 16px;border-radius:999px;color:var(--inkd);font:700 24px/1.05 var(--num);
  font-variant-numeric:tabular-nums;box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 rgba(255,255,255,.65), inset 0 -3px 0 rgba(0,0,0,.18), 0 6px 10px -6px rgba(0,0,0,.9)}
.agchip{display:inline-flex;align-items:center;min-height:44px;padding:6px 16px;border-radius:999px;color:var(--pine);font:700 24px/1.05 var(--num);
  background:linear-gradient(180deg,#F3EADB,#E2D2B6);box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 #fff}
.hon{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:14px;padding:8px 14px 8px 10px;border-radius:16px;
  background:rgba(9,13,12,.45);box-shadow:inset 0 2px 10px rgba(0,0,0,.6), inset 0 0 0 1px rgba(0,0,0,.4)}
.hon .cr{width:58px}
.hon b{font:700 28px/1.1 var(--disp)}
.hon .cnt{min-width:64px;text-align:center;padding:8px 14px;border-radius:999px;color:var(--inkd);font:700 30px/1 var(--num);
  font-variant-numeric:tabular-nums;box-shadow:0 0 0 2px #0B100E, inset 0 2px 0 rgba(255,255,255,.6)}
.hons{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.note{font:600 24px/1.25 var(--num);color:var(--drift);padding:4px 6px}

/* the table twin */
dialog{border:none;padding:0;border-radius:20px;color:var(--ink);background:linear-gradient(165deg,#24403A,#1A2329);
  box-shadow:0 0 0 2px #C9B08A, 0 30px 80px rgba(0,0,0,.9);max-height:90vh}
dialog::backdrop{background:rgba(6,9,8,.75)}
.dlg{padding:24px 28px;display:flex;flex-direction:column;gap:16px}
.dlg h3{margin:0;font:700 34px/1.1 var(--disp)}
table{border-collapse:collapse;font:600 24px/1.2 var(--num)}
th,td{padding:10px 18px;text-align:left;border-bottom:1px solid rgba(221,196,165,.3)}
th{color:var(--sand);font-weight:700}
td.r{text-align:right;font-variant-numeric:tabular-nums}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (prefers-reduced-motion: reduce){
  *,*::before,*::after{animation:none !important;transition:none !important}
  .fp,.cls,.race{clip-path:none}
}
"""

JS = r"""
const D = window.__DATA__;
const byDec = Object.fromEntries(D.decades.map(d => [d.d, d]));
const order = D.decades.map(d => d.d);
const st = {d: D.start, fp: 0, rp: 0, np: 0};
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmt = n => Number(n).toLocaleString('en-US');
function chev(dir){ return `<span class="chev ${dir}" aria-hidden="true"></span>`; }

function crest(name, cls='cr'){ const id='cr-'+name.toLowerCase().replace(/[^a-z]/g,''); return `<svg class="${cls}" viewBox="-8 -8 116 126" aria-hidden="true"><use href="#${id}"/></svg>`; }

function road(){
  const i = order.indexOf(st.d);
  $('#prev').disabled = i === 0; $('#next').disabled = i === order.length - 1;
  $('#prev').setAttribute('aria-label', i ? `Previous decade, the ${byDec[order[i-1]].label}` : 'Previous decade');
  $('#next').setAttribute('aria-label', i < order.length-1 ? `Next decade, the ${byDec[order[i+1]].label}` : 'Next decade');
  document.querySelectorAll('.mk').forEach(b => b.toggleAttribute('aria-current', +b.dataset.d === st.d) || b.removeAttribute('aria-current'));
  document.querySelectorAll('.mk').forEach(b => { if (+b.dataset.d === st.d) b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current'); });
}

function hero(){
  const d = byDec[st.d];
  $('#ttl').textContent = `The ${d.label}`;
  const parts = [];
  if (d.n_races) parts.push(`${d.n_races} of them races`);
  $('#sub').innerHTML = `<b>${d.n}</b><span>inductees${parts.length ? ', ' + parts.join(', ') : ''}</span>`;
  $('#matcap').textContent = d.classes.length === 1 ? `one class, ${d.classes[0].year}` : `${d.classes.length} classes, ${d.classes[0].year} to ${d.classes[d.classes.length-1].year}`;
  $('#lanes').innerHTML = d.classes.map((c, k) => `<div class="cls" style="animation-delay:${k*60}ms" title="Class of ${c.year}: ${c.n} inductees, ${c.word} for the decade" aria-label="Class of ${c.year}, ${c.n} inductees"><span class="y">${c.year}</span><span class="n" style="background:${c.fill}">${c.n}</span></div>`).join('');
  $('#twbody').innerHTML = d.classes.map(c => `<tr><td>Class of ${c.year}</td><td class="r">${c.n}</td><td>${c.word}</td></tr>`).join('');
  $('#twtitle').textContent = `Inductees by class, the ${d.label}`;
}

/* face plates: the grid picks its columns and rows from the room it has */
function layoutGrid(n, W, H){
  const gap = 18, minW = 228, minH = Math.max(270, Math.min(330, H*0.46));
  const maxC = Math.max(1, Math.floor((W + gap) / (minW + gap)));
  const maxR = Math.max(1, Math.floor((H + gap) / (minH + gap)));
  let best = null;
  for (let r = 1; r <= maxR; r++) for (let c = 1; c <= maxC; c++) {
    const cap = r*c, pages = Math.ceil(n / cap), empty = pages*cap - n;
    const asp = ((W - gap*(c-1))/c) / ((H - gap*(r-1))/r);
    const score = pages*12 + empty*1.2 + Math.abs(Math.log(asp/0.78))*6;
    if (!best || score < best.score) best = {r, c, cap, pages, score};
  }
  return best;
}
function tileHTML(t, k){
  const crs = t.crests.map(n => crest(n)).join('') + (t.more ? `<span class="more" aria-hidden="true">+${t.more}</span>` : '');
  let media;
  if (t.photo) {
    media = `<div class="media"><img src="${esc(t.photo)}" alt="${esc(t.alt || t.name)}" loading="eager"><span class="tag" aria-hidden="true">${t.cy}</span><div class="crs">${crs}</div></div>`;
  } else {
    const two = t.ini.length > 1 || t.ini[0].length > 2;
    const ini = t.kind === 'team' ? `${esc(t.ini[0])}<small>Team</small>` : t.ini.map(esc).join('<br>');
    media = `<div class="media"><div class="bib" aria-hidden="true"><div class="strip">Class of ${t.cy}</div><div class="ini${two ? ' two' : ''}">${ini}</div></div><div class="crs">${crs}</div></div>`;
  }
  return `<article class="fp" style="animation-delay:${k*55}ms" title="${esc(t.note)}" aria-label="${esc(t.note)}">${media}<div class="band"><div class="nm">${esc(t.name)}</div></div></article>`;
}
function faces(){
  const d = byDec[st.d], well = $('#fwell');
  const W = well.clientWidth - 32, H = well.clientHeight - 32;
  const L = layoutGrid(d.tiles.length, W, H);
  st.fpages = L.pages; st.fp = Math.min(st.fp, L.pages - 1);
  const g = $('#fgrid');
  g.style.gridTemplateColumns = `repeat(${L.c}, minmax(0,1fr))`;
  g.style.gridTemplateRows = `repeat(${L.r}, minmax(0,1fr))`;
  const items = d.tiles.slice(st.fp*L.cap, (st.fp+1)*L.cap);
  let h = items.map(tileHTML).join('');
  const empty = L.cap - items.length;
  if (empty > 0) {
    const lastRow = items.length % L.c === 0 ? 0 : L.c - (items.length % L.c);
    if (lastRow) h += `<div class="fin" style="--span:${lastRow}"><span class="ftape"></span><b>Finish</b><span>${d.n_people} inductees of the ${d.label}</span></div>`;
    const rest = empty - lastRow;
    if (rest > 0) h += `<div class="fin" style="grid-column:1/-1;grid-row:span ${Math.round(rest / L.c)}"><span class="ftape"></span><b>Finish</b><span>${d.n_people} inductees of the ${d.label}</span></div>`;
  }
  g.innerHTML = h;
  $('#fcap').textContent = `${d.n_people} people and teams, ${d.n_photo} with photos`;
  pagerSet('f', st.fp, L.pages);
}
function pagerSet(p, i, n){
  $('#'+p+'pg').textContent = n > 1 ? `Page ${i+1} of ${n}` : 'All on one page';
  $('#'+p+'back').disabled = i <= 0; $('#'+p+'more').disabled = i >= n - 1;
  $('#'+p+'pager').style.visibility = 'visible';
}

/* lists page by measure: add items until the next one would overflow */
function paginate(box, items){
  const pages = []; let s = 0;
  box.classList.remove('fill');
  while (s < items.length) {
    box.innerHTML = ''; let n = 0;
    for (let i = s; i < items.length; i++) {
      box.insertAdjacentHTML('beforeend', items[i]);
      if (box.scrollHeight > box.clientHeight + 1 && n > 0) { box.lastElementChild.remove(); break; }
      n++;
    }
    pages.push([s, s+n]); s += n;
  }
  return pages;
}
function showPage(box, items, pages, i, fillMax){
  const [a, b] = pages[i];
  box.innerHTML = items.slice(a, b).join('');
  box.classList.toggle('fill', (b - a) <= (fillMax || 2) && pages.length === 1);
}

function raceHTML(r, k){
  const rec = r.rec ? `<div class="rec"><span>Record<br>${esc(r.rec_year || '')}</span>${clockSVG(r.rec, 'record ' + r.rec + (r.rec_year ? ' in ' + r.rec_year : ''))}</div>` : '';
  return `<div class="race" style="animation-delay:${k*90}ms" title="${esc(r.note)}"><div class="lane" aria-hidden="true">${k+1}</div><div class="rb"><div class="rn">${esc(r.name)}</div><div class="rw">${esc(r.town)}, ${esc(r.why)}${r.why.startsWith('Inducted') ? '' : ', inducted ' + r.cy}</div>${rec}</div></div>`;
}
function races(){
  const d = byDec[st.d], box = $('#rlist');
  const items = d.races.map(raceHTML);
  st.rpages = paginate(box, items); st.rp = Math.min(st.rp, st.rpages.length - 1);
  showPage(box, items, st.rpages, st.rp, 1);
  $('#rcap').textContent = d.n_races ? `${d.n_races} inducted this decade` : `inducted later, run in the ${d.label}`;
  pagerSet('r', st.rp, st.rpages.length);
}

function clockSVG(t, label){ return D.clocks[t] ? D.clocks[t].replace('__L__', esc(label)) : `<b>${esc(t)}</b>`; }
function numbers(){
  const d = byDec[st.d], box = $('#nlist'), items = [];
  if (d.vol) {
    const v = d.vol;
    const span = v.n_years > 1 ? `${v.span}, ${v.n_years} years` : `${v.span} only`;
    let g = `<div class="nums">`;
    g += `<div class="cap2" title="Finishers in the Results Project volumes, ${v.span}"><div class="ls"><b>Finishers</b><span>${span}</span></div><div class="v">${fmt(v.finishers)}</div></div>`;
    g += `<div class="cap2" title="Races in the volumes, ${v.span}"><div class="ls"><b>Races</b><span>in the volumes</span></div><div class="v">${fmt(v.races)}</div></div>`;
    if (v.m5) g += `<div class="cap2" title="The middle of the yearly median 5K times, ${v.span}, from ${fmt(v.n5)} 5K finishes"><div class="ls"><b>Median 5K</b><span>${fmt(v.n5)} finishes</span></div><div class="v clock">${clockSVG(v.m5t, 'median 5K ' + v.m5t)}</div></div>`;
    if (v.m10) g += `<div class="cap2" title="The middle of the yearly median 10K times, ${v.span}, from ${fmt(v.n10)} 10K finishes"><div class="ls"><b>Median 10K</b><span>${fmt(v.n10)} finishes</span></div><div class="v clock">${clockSVG(v.m10t, 'median 10K ' + v.m10t)}</div></div>`;
    g += `</div>`;
    items.push(g);
  } else {
    items.push(`<div class="note">The race results volumes run from 1999 to 2015, so this decade is told by its honours.</div>`);
  }
  if (d.founder) {
    const f = d.founder;
    const ag = f.ag ? `<span class="agchip" title="${esc(f.ag.race)}, ${f.ag.year}">${ordinal(f.ag.place)} of ${f.ag.of}, ages ${esc(f.ag.grp)}</span>` : '';
    items.push(`<div class="founder"><span>${crest('Founder')}</span><div class="who">Bob Payne<span>our founder, ${f.n} finishes${f.set_aside ? ', ' + f.set_aside + ' set aside' : ''}</span></div>
      <div class="chips"><span class="hchip" style="background:${f.fill}" title="${esc(f.race)}, ${f.year}, ${esc(f.time)}; z ${f.z.toFixed(2)} against the field">Beat ${fmt(f.beat)} of ${fmt(f.field)}</span>${ag}</div></div>`);
  }
  const hons = d.honours.map(h => `<div class="hon" title="${h.n} of the decade's inductees hold this honour">${crest(h.name)}<b>${esc(h.name)}</b><span class="cnt" style="background:${h.fill}">${h.n}</span></div>`);
  // honours go in rows of the hons grid, chunked so the measure pager can break between rows
  const per = $('#nwell').clientWidth > 640 ? 2 : 1;
  for (let i = 0; i < hons.length; i += per) items.push(`<div class="hons">${hons.slice(i, i+per).join('')}</div>`);
  st.npages = paginate(box, items); st.np = Math.min(st.np, st.npages.length - 1);
  showPage(box, items, st.npages, st.np, 0);
  $('#ncap').textContent = d.vol ? `volumes ${d.vol.span}` : 'honours of the decade';
  pagerSet('n', st.np, st.npages.length);
  st.nitems = items;
}
function ordinal(n){ const s = (n%100>=11 && n%100<=13) ? 'th' : ({1:'st',2:'nd',3:'rd'}[n%10] || 'th'); return n + s; }

function render(){ road(); hero(); faces(); races(); numbers(); }
function go(d){ st.d = d; st.fp = st.rp = st.np = 0; render(); history.replaceState(null, '', '?d=' + d); }
document.addEventListener('DOMContentLoaded', () => {
  const q = +(new URLSearchParams(location.search).get('d')); if (byDec[q]) st.d = q;
  document.querySelectorAll('.mk').forEach(b => b.addEventListener('click', () => go(+b.dataset.d)));
  $('#prev').onclick = () => { const i = order.indexOf(st.d); if (i > 0) go(order[i-1]); };
  $('#next').onclick = () => { const i = order.indexOf(st.d); if (i < order.length-1) go(order[i+1]); };
  $('#fback').onclick = () => { st.fp = Math.max(0, st.fp-1); faces(); };
  $('#fmore').onclick = () => { st.fp = Math.min(st.fpages-1, st.fp+1); faces(); };
  $('#rback').onclick = () => { st.rp = Math.max(0, st.rp-1); races(); };
  $('#rmore').onclick = () => { st.rp = Math.min(st.rpages.length-1, st.rp+1); races(); };
  $('#nback').onclick = () => { st.np = Math.max(0, st.np-1); numbers(); };
  $('#nmore').onclick = () => { st.np = Math.min(st.npages.length-1, st.np+1); numbers(); };
  $('#twin').onclick = () => $('#tw').showModal();
  $('#twclose').onclick = () => $('#tw').close();
  document.addEventListener('keydown', e => { if (e.key === 'ArrowRight' && !$('#tw').open) $('#next').click(); if (e.key === 'ArrowLeft' && !$('#tw').open) $('#prev').click(); });
  let t; window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(render, 150); });
  render();
});
"""


def page(decades, clocks) -> str:
    marks = "".join(
        f'<button class="mk" data-d="{d["d"]}" aria-label="The {d["label"]}, {d["n"]} inductees">{d["label"]}'
        f'<small>{d["n"]} inductees</small></button>' for d in decades)
    symbols = "".join(crest_symbol(n) for n in BADGES)
    defs = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
            '<linearGradient id="crest-shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".30"/>'
            '<stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".40"/></linearGradient>'
            '<linearGradient id="holo" x1="0" y1="0" x2="1" y2="1"><stop offset=".25" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".42" stop-color="#A5F3FC" stop-opacity=".9"/><stop offset=".52" stop-color="#F7EC94" stop-opacity=".9"/>'
            '<stop offset=".62" stop-color="#DDC4A5" stop-opacity=".8"/><stop offset=".75" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'</defs>{symbols}</svg>')

    def pager(p, what):
        return (f'<div class="pager" id="{p}pager"><button class="pbtn" id="{p}back" aria-label="Previous page of {what}">{chev_html("l")}Back</button>'
                f'<span class="pg" id="{p}pg" aria-live="polite"></span>'
                f'<button class="pbtn" id="{p}more" aria-label="Next page of {what}">More{chev_html("r")}</button></div>')
    data = {"decades": decades, "start": DEFAULT, "clocks": clocks}
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Maine Running Hall of Fame, the decade book</title>
<style>{CSS}</style></head>
<body>{defs}
<div class="app">
  <nav class="road" aria-label="Decades">
    <button class="nav" id="prev">{chev_html("l")}Previous decade</button>
    {marks}
    <button class="nav" id="next">Next decade{chev_html("r")}</button>
  </nav>
  <header class="hero glass hud">
    <div>
      <div class="eyebrow">Maine Running Hall of Fame, the decade book</div>
      <h1 class="ttl" id="ttl"></h1>
      <div class="sub" id="sub"></div>
    </div>
    <div class="mat">
      <div class="mathead"><span class="lbl">Inductees by class</span><span class="cap" id="matcap"></span>
        <button class="twin" id="twin" aria-haspopup="dialog">Show as a table</button></div>
      <div class="lanes" id="lanes"></div>
    </div>
    <span class="tape" aria-hidden="true"></span>
  </header>
  <main class="body">
    <section class="pnl glass hud" style="--rail:#C9B08A" aria-label="Inductees">
      <div class="ph"><h2>Inductees</h2><span class="cap" id="fcap"></span>{pager("f", "inductees")}</div>
      <div class="well" id="fwell"><div class="grid" id="fgrid"></div></div>
    </section>
    <div class="side">
      <section class="pnl glass hud" style="--rail:#4A7891" aria-label="Signature races">
        <div class="ph"><h2>Signature races</h2><span class="cap" id="rcap"></span>{pager("r", "races")}</div>
        <div class="well"><div class="list" id="rlist"></div></div>
      </section>
      <section class="pnl glass hud" style="--rail:#3E8E6E" aria-label="The decade in numbers">
        <div class="ph"><h2>In numbers</h2><span class="cap" id="ncap"></span>{pager("n", "numbers")}</div>
        <div class="well" id="nwell"><div class="list" id="nlist"></div></div>
      </section>
    </div>
  </main>
</div>
<dialog id="tw" aria-labelledby="twtitle"><div class="dlg"><h3 id="twtitle"></h3>
  <table><thead><tr><th>Class</th><th>Inductees</th><th>For the decade</th></tr></thead><tbody id="twbody"></tbody></table>
  <button class="pbtn" id="twclose" style="align-self:flex-end">Close the table</button></div></dialog>
<script>window.__DATA__={json.dumps(data, ensure_ascii=False)};</script>
<script>{JS}</script>
</body></html>"""


def chev_html(d):
    return f'<span class="chev {d}" aria-hidden="true"></span>'


def main():
    cards, eras, bob = load()
    series = eras["series"]
    decades = [build_decade(d, cards["cards"], series, bob) for d in DECADES]
    clocks = {}
    for d in decades:
        v = d["vol"]
        if v:
            v["m5t"] = clock(v["m5"]) if v["m5"] else None
            v["m10t"] = clock(v["m10"]) if v["m10"] else None
            for t in (v["m5t"], v["m10t"]):
                if t:
                    clocks[t] = sevenseg(t, "__L__")
        for r in d["races"]:
            if r["rec"]:
                clocks[r["rec"]] = sevenseg(r["rec"], "__L__")
    out = OUT / "eras_C.html"
    out.write_text(page(decades, clocks), encoding="utf8")
    for d in decades:
        print(d["label"], d["n"], "tiles", len(d["tiles"]), "photos", d["n_photo"], "races", len(d["races"]),
              "vol", bool(d["vol"]), "founder", bool(d["founder"]), "honours", len(d["honours"]))
    print("wrote", out)


if __name__ == "__main__":
    main()
