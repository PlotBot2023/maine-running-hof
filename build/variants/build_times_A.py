"""Bob Payne's card, direction A "Race plates": builds build/variants/times_A.html from the data files.

Reads data/variants/bob_times.json (his volume finishes and bio times) and data/cards.json (his card), copies the
torch photo into build/variants/assets/, and writes one self-contained page from times_A.template.html.
Run: python -X utf8 build/variants/build_times_A.py
"""
from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
ASSETS = HERE / "assets"

# the result heat: steps at |z| 0.25, 0.75, 1.25, 2.0; faster than the field is green
HEAT_CUTS = [-2.0, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.0]
HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
HEAT_WORDS = ["In the pack", "In the pack", "In the pack", "Near the middle", "Middle of the field",
              "Ahead of the middle", "Well ahead", "Far ahead", "Front of the field"]


def heat_step(z: float) -> int:
    i = 0
    while i < len(HEAT_CUTS) and z >= HEAT_CUTS[i]:
        i += 1
    return i


def clock(sec: int) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


SMALL = {"to", "the", "on", "of", "and", "for", "a", "in", "at"}
KEEP_CASE = {"l.l.bean": "L.L.Bean", "l/a": "L/A", "l-a": "L-A", "td": "TD", "ymca": "YMCA", "5k": "5K",
             "10k": "10K", "8k": "8K", "10m": "10 Mile"}


def tidy_name(raw: str, town: str) -> tuple[str, str]:
    """A plain display name and the edition note; the raw line is kept for the hover and the table."""
    s = raw.strip().replace("&", "and").replace("”", "").replace("“", "").replace('"', "")
    junk = (re.match(r"^\d+[:.,]", s) or s.lower().startswith("timed by") or re.match(r"^[A-Za-z .]+, ME,", s))
    if junk:
        return (f"Race in {town}" if town else "Race, place not listed"), ""
    edition = ""
    m = re.match(r"^(\d+)(st|nd|rd|th)\.?\s+(annual\s+)?", s, re.I)
    if m:
        edition = f"{m.group(1)}{m.group(2).lower()} running"
        s = s[m.end():]
    letters = [c for c in s if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) > 0.6 * len(letters):
        words = []
        for i, w in enumerate(s.lower().split()):
            if w in KEEP_CASE:
                words.append(KEEP_CASE[w])
            elif i and w in SMALL:
                words.append(w)
            else:
                words.append(w[:1].upper() + w[1:])
        s = " ".join(words)
    s = re.sub(r"\bKilometers\b", "", s)
    s = re.sub(r"\s+(Ra|Roa|Ru|D)$", "", s.strip())  # names cut short in the volumes
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace("Run/walk", "Run and Walk").replace("Run/Walk", "Run and Walk").replace(" 5k ", " 5K ")
    return s, edition


def age_words(row) -> str:
    g, p, n = row.get("age_group"), row.get("age_group_place"), row.get("age_group_field")
    if g and p and n:
        decade = g.split(" ")[0]
        return f"{ordinal(int(p))} of {n:,} in the {decade}s"
    if row.get("age"):
        return f"Age {row['age']}"
    return ""


def build_finishes(vol):
    seen, keep, set_aside, dupes = set(), [], 0, 0
    for r in vol:
        if not r.get("plausible", True) or r.get("z_vs_field") is None:
            set_aside += 1
            continue
        key = (r["race"], r["date"], r["time_s"])
        if key in seen:
            dupes += 1
            continue
        seen.add(key)
        name, edition = tidy_name(r["race"], r.get("town") or "")
        z = float(r["z_vs_field"])
        step = heat_step(z)
        keep.append({
            "name": name, "edition": edition, "raw": r["race"], "year": r.get("year"),
            "date": r.get("date") or "", "town": r.get("town") or "", "dist": r.get("distance") or "",
            "time": clock(r["time_s"]), "secs": r["time_s"], "field": r["field"], "beat": r["beat"],
            "beat_words": f"beat {r['beat']:,} of {r['field']:,}", "age_words": age_words(r),
            "age": r.get("age"), "ag_first": r.get("age_group_place") == 1,
            "z": round(z, 2), "heat": HEAT[step], "heat_words": HEAT_WORDS[step], "step": step,
        })
    return keep, set_aside, dupes


DIST_NAME = {"880": "Half mile", "800m": "800 meters", "1500m": "1500 meters", "Mile": "Mile", "3200m": "3200 meters",
             "5K": "5K", "4 mile": "4 miles", "5 mile": "5 miles", "10K": "10K", "15K": "15K", "10 mile": "10 miles",
             "Half marathon": "Half marathon", "Marathon": "Marathon"}
BEST_ORDER = ["Marathon", "Half marathon", "10 mile", "10K", "5K", "Mile", "15K", "5 mile", "4 mile", "3200m",
              "1500m", "800m", "880"]


def build_bests(bio):
    """Best time per distance from his bio; a time read again under a second distance is set aside."""
    first_dist_of_time, best, set_aside = {}, {}, 0
    for b in bio:
        t, d = b["time_s"], b["distance_text"]
        if not b.get("plausible", True):
            set_aside += 1
            continue
        if t in first_dist_of_time and first_dist_of_time[t] != d:
            set_aside += 1
            continue
        first_dist_of_time.setdefault(t, d)
        if d not in best or t < best[d]["time_s"]:
            best[d] = b
    out = []
    for d in BEST_ORDER:
        if d not in best:
            continue
        b = best[d]
        ev = b.get("event") or ""
        if "Fryeburg" in ev:
            where = "Fryeburg Academy"
        elif "Maine Coast" in ev:
            where = "Maine Coast"
        elif b.get("surface") == "indoor":
            where = "Indoors"
        else:
            where = "Personal record"
        out.append({"dist": DIST_NAME.get(d, d), "time": clock(b["time_s"]), "where": where})
    return out, set_aside


def contours_svg() -> str:
    """Topographic contour lines: rings of wobbled ellipses around a few hills, a faint background."""
    hills = [(260, 760, 9, 0.3), (1450, 260, 11, 1.7), (980, 1000, 7, 2.6), (1800, 900, 6, 4.1), (640, 100, 6, 5.0)]
    paths = []
    for cx, cy, n, ph in hills:
        for k in range(1, n + 1):
            r0 = 40 * k
            pts = []
            for i in range(73):
                th = 2 * math.pi * i / 72
                r = r0 * (1 + 0.13 * math.sin(3 * th + ph + k * .21) + 0.07 * math.sin(5 * th - ph * 1.3)
                          + 0.04 * math.sin(9 * th + k))
                pts.append(f"{cx + r * math.cos(th):.0f},{cy + r * 0.78 * math.sin(th):.0f}")
            major = k % 4 == 0
            paths.append(f"<polygon points='{' '.join(pts)}' fill='none' stroke='%23E9DDC8' "
                         f"stroke-opacity='{0.075 if major else 0.04}' stroke-width='{1.6 if major else 1}'/>")
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1920 1080' preserveAspectRatio='xMidYMid slice'>"
           + "".join(paths) + "</svg>")
    return "data:image/svg+xml;utf8," + svg.replace("<", "%3C").replace(">", "%3E")


def pines_svg() -> str:
    """A ridge of pines and spruce, two layers, for the foot of the badge panel."""
    import random
    rnd = random.Random(1998)
    paths = []
    for layer, (base, hmin, hmax, col, op) in enumerate([(200, 60, 120, "%232F5A43", .30), (200, 40, 90, "%231F3D2E", .55)]):
        x, d = -10, f"M-10 {base}"
        while x < 610:
            w = rnd.uniform(16, 30)
            h = rnd.uniform(hmin, hmax)
            d += f" L{x + w * .5:.0f} {base - h:.0f} L{x + w:.0f} {base - h * .18:.0f}"
            x += w * rnd.uniform(.55, .85)
        d += f" L620 {base} Z"
        paths.append(f"<path d='{d}' fill='{col}' fill-opacity='{op}'/>")
    svg = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 200' width='600' height='200' preserveAspectRatio='none'>" + "".join(paths) + "</svg>"
    return "data:image/svg+xml;utf8," + svg.replace("<", "%3C").replace(">", "%3E")


GRAIN = ("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cfilter id='n'%3E"
         "%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix "
         "values='0 0 0 0 .91 0 0 0 0 .87 0 0 0 0 .78 0 0 0 .10 0'/%3E%3C/filter%3E%3Crect width='240' height='240' "
         "filter='url(%23n)'/%3E%3C/svg%3E")


def main() -> None:
    bt = json.loads((DATA / "variants" / "bob_times.json").read_text(encoding="utf-8"))
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))
    card = next(c for c in cards["cards"] if c.get("page_id") == bt["inductee"]["page_id"])
    ind = bt["inductee"]
    finishes, vol_aside, vol_dupes = build_finishes(bt["volume_finishes"])
    bests, bio_aside = build_bests(bt["bio_times"])

    ASSETS.mkdir(parents=True, exist_ok=True)
    photo_src = DATA / ind["photos"][0]["url"]
    photo_dst = ASSETS / photo_src.name
    try:  # a web-sized copy (900 px) keeps the page light; the full scan stays in data/media
        from PIL import Image
        im = Image.open(photo_src)
        im.thumbnail((900, 1000))
        im.save(photo_dst, quality=86)
    except ImportError:
        shutil.copyfile(photo_src, photo_dst)

    story = ind["stories"][0]
    years = sorted({f["year"] for f in finishes if f["year"]})
    roles = [{"role": r["role"].replace("_", " ").capitalize(), "where": r["where"], "years": r.get("years") or ""}
             for r in card.get("roles", [])]
    m = re.search(r"completed (\d+) marathons, (\d+) of them at Boston", card.get("bio", ""))
    payload = {
        "name": ind["name"], "class_year": ind["class_year"],
        "town": f'{ind["hometown"]["town"]}, Maine',
        "school": (ind.get("high_schools") or [{}])[0].get("name", ""),
        "occupation": card.get("occupation") or "",
        "photo": "assets/" + photo_dst.name, "photo_alt": ind["photos"][0]["alt"],
        "badges": ind["badges"],
        "archetypes": [{"name": a["name"], "rule": a["rule"]} for a in ind["archetypes"]],
        "story": {"title": story["title"], "summary": story["summary"].replace("AT&T", "AT and T"),
                  "quote": story["quote"], "source": "Maine Running, October 1984"},
        "roles": roles,
        "marathons": [int(m.group(1)), int(m.group(2))] if m else None,
        "finishes": finishes, "bests": bests,
        "stats": {"n": len(finishes), "first": years[0], "last": years[-1],
                  "ag_wins": sum(1 for f in finishes if f["ag_first"]),
                  "beaten": sum(f["beat"] for f in finishes)},
        "aside": {"volume": vol_aside, "dupes": vol_dupes, "bio": bio_aside},
        "heat": HEAT, "heat_words": HEAT_WORDS,
    }
    template = (HERE / "times_A.template.html").read_text(encoding="utf-8")
    html = (template.replace("__DATA__", json.dumps(payload, ensure_ascii=False))
            .replace("__TOPO__", contours_svg()).replace("__PINES__", pines_svg()).replace("__GRAIN__", GRAIN))
    out = HERE / "times_A.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}: {len(finishes)} finishes ({vol_aside} set aside, {vol_dupes} repeats), "
          f"{len(bests)} bests ({bio_aside} bio rows set aside)")


if __name__ == "__main__":
    main()
