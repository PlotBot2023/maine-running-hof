"""Build build/variants/badges_B.html: the Hall's inductee plates with every honour and archetype as an enamel pin
or a hanging medal (direction B, "Enamel pins and medals"). Reads data/cards.json; writes one self-contained page.

Run: python -X utf8 build/variants/build_badges_B.py
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone_css import with_phone  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DATA = ROOT / "data"

P, S, K = "#F5F1EA", "#DDC4A5", "#0E1512"   # parchment ink, drift sand, deep ink

# ---------------------------------------------------------------- the marks
# honours: the Hall's own blue enamel with a gold, silver or bronze rim by tier; gold ones hang as medals
HONOURS = {
    "Olympian": ("gold", "laurel"),
    "Founder": ("gold", "foundry"),
    "Olympic Torchbearer": ("gold", "torch"),
    "National Champion": ("gold", "star"),
    "All-American": ("silver", "shield"),
    "New England Champion": ("silver", "compass"),
    "Record Setter": ("silver", "stopwatch"),
    "Another Hall of Fame": ("silver", "hall"),
    "Chair": ("silver", "chair"),
    "State Champion": ("bronze", "maine"),
    "Course Record": ("bronze", "road"),
    "Board": ("bronze", "table"),
}
# how they ran: a pewter rim (Maine pewter, heritage craft), an enamel field in a Maine colour (identity only)
STYLES = {
    "Olympian": ("#7E6A2E", "laurel"),
    "Trials Qualifier": ("#A87528", "stairs"),
    "Trailblazer": ("#2F5A43", "pine"),
    "Mentor": ("#3E8E6E", "whistle"),
    "Record Setter": ("#5B636B", "tape"),
    "Champion": ("#6E7F2E", "trophy"),
    "Marathon Mainstay": ("#9A7B52", "milepost"),
    "Speed": ("#9C3D54", "shoe"),
    "Endurance": ("#26435A", "mountain"),
    "Ironwill": ("#A4552F", "anchor"),
    "All-Weather": ("#5E8FB0", "cloud"), "Hill Climber": ("#6E8B5A", "mountain"),
    "Hometown Hero": ("#2E7090", "lighthouse"),
    "Keeper of the Story": ("#6B4A33", "quill"),
    "Community Builder": ("#4A7891", "bridge"),
    "Masters Standout": ("#4B4F8F", "rings"),
}
HALL_BLUE = "#1F6FA3"
TIER_WORD = {"gold": "Gold honour", "silver": "Silver honour", "bronze": "Bronze honour", "pewter": "How they ran"}
TIER_RANK = {"gold": 0, "silver": 1, "bronze": 2, "pewter": 3}


def line(d, c=P, w=4.5, extra=""):
    return (f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round"{extra}/>')


def poly(pts, c=P, extra=""):
    return f'<polygon points="{pts}" fill="{c}"{extra}/>'


def star_pts(cx, cy, ro, ri, n=5, rot=-90):
    out = []
    for i in range(n * 2):
        r = ro if i % 2 == 0 else ri
        a = math.radians(rot + i * 180 / n)
        out.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(out)


def laurel():
    g = []
    for side in (-1, 1):
        g.append(line(f"M24 45 Q{24 + side * 21} 38 {24 + side * 15} 7", S, 2.6))
        for i in range(6):
            t = i / 5
            deg = (100 + t * 150) if side < 0 else (80 - t * 150)
            a = math.radians(deg)
            cx, cy = 24 + 18 * math.cos(a), 26 + 18 * math.sin(a)
            rot = deg + 90 + side * 35
            g.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="5.4" ry="2.7" fill="{P}" '
                     f'transform="rotate({rot:.0f} {cx:.1f} {cy:.1f})"/>')
    g.append(poly(star_pts(24, 25, 7.5, 3.2), S))
    return "".join(g)


def maine_glyph():
    g = json.loads((DATA / "maine_outline.geojson").read_text(encoding="utf8"))
    geom = (g["features"][0] if "features" in g else g)["geometry"]
    rings = [p[0] for p in geom["coordinates"]] if geom["type"] == "MultiPolygon" else [geom["coordinates"][0]]
    ring = max(rings, key=len)
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    kx = math.cos(math.radians(45.2))
    w, h = (max(xs) - min(xs)) * kx, max(ys) - min(ys)
    sc = 44 / max(w, h)
    ox, oy = (48 - w * sc) / 2, (48 - h * sc) / 2
    step = max(1, len(ring) // 60)
    pts = [f"{ox + (x - min(xs)) * kx * sc:.1f},{oy + (max(ys) - y) * sc:.1f}" for x, y in ring[::step]]
    return poly(" ".join(pts), P, f' stroke="{K}" stroke-width="1" stroke-linejoin="round"')


from badge_marks import mark  # noqa: E402

GLYPHS = {
    # the owner, 2026-11-29: a chair, a proper torch, a foundry pour for Founder (shared drawings, badge_marks.py)
    "chair": mark("chair", P, 48),
    "foundry": mark("foundry", P, 48),
    "torch": mark("torch", P, 48),
    "laurel": laurel(),
    "keystone": line("M8 45V26A16 16 0 0 1 40 26V45", P, 7)
    + poly("18,3 30,3 28,15 20,15", S, f' stroke="{K}" stroke-width="1.4"') + line("M3 45H45", S, 3.5),
    "torch": f'<path d="M24 2C31 10 34 14 31 20C29 23 19 23 17 20C14 14 18 9 24 2Z" fill="{P}"/>'
    f'<path d="M24 10C27 14 28 16 27 19C26 21 22 21 21 19C20 16 22 13 24 10Z" fill="{S}"/>'
    f'<rect x="14" y="22" width="20" height="5" rx="2" fill="{S}"/>' + poly("17,27 31,27 27,46 21,46", P),
    "star": poly(star_pts(24, 23, 21, 8.8), P) + line("M10 45H38", S, 3.4),
    "shield": f'<path d="M24 3L42 9V24C42 35 34 42 24 46C14 42 6 35 6 24V9Z" fill="none" stroke="{P}" '
    'stroke-width="4.4" stroke-linejoin="round"/>' + poly(star_pts(24, 24, 11, 4.6), S),
    "compass": poly("24,1 28.5,19.5 47,24 28.5,28.5 24,47 19.5,28.5 1,24 19.5,19.5", P)
    + poly("24,24 39,9 30,26", S) + f'<circle cx="24" cy="24" r="3.6" fill="{K}"/>',
    "stopwatch": f'<circle cx="24" cy="28" r="16" fill="none" stroke="{P}" stroke-width="4.6"/>'
    f'<rect x="19.5" y="3" width="9" height="6" rx="2" fill="{P}"/>' + line("M24 9V12", P, 4)
    + line("M37 12L40.5 8.5", P, 4) + line("M24 28L31 19", S, 4) + f'<circle cx="24" cy="28" r="2.6" fill="{S}"/>'
    + line("M24 15.5V18M36.5 28H34M24 40.5V38M11.5 28H14", S, 2.4),
    "hall": poly("3,16 24,4 45,16", P)
    + "".join(f'<rect x="{x}" y="19" width="5" height="19" fill="{P}"/>' for x in (7, 16, 27, 36))
    + f'<rect x="3" y="40" width="42" height="5" rx="1" fill="{S}"/>',
    "gavel": f'<g transform="rotate(-38 22 18)"><rect x="9" y="10" width="26" height="12" rx="3" fill="{P}"/>'
    f'<rect x="7" y="9" width="5" height="14" rx="1.5" fill="{S}"/><rect x="32" y="9" width="5" height="14" '
    f'rx="1.5" fill="{S}"/></g>' + line("M24 22L41 39", P, 5)
    + f'<rect x="3" y="40" width="24" height="6" rx="2" fill="{S}"/>',
    "maine": maine_glyph(),
    "road": poly("3,46 45,46 29,6 19,6", P) + "".join(
        f'<rect x="{24 - w / 2:.1f}" y="{y}" width="{w}" height="{h}" fill="{K}"/>'
        for y, w, h in ((38, 3.4, 7), (27, 2.8, 6), (17, 2.2, 5), (9, 1.8, 4)))
    + line("M36 3V16", S, 2.6) + poly("36,3 46,6.5 36,10", S),
    "table": f'<ellipse cx="24" cy="25" rx="15" ry="10" fill="{P}"/>' + "".join(
        f'<circle cx="{x}" cy="{y}" r="4.6" fill="{S}"/>' for x, y in ((24, 7), (6, 20), (42, 20), (11, 40), (37, 40))),
    "stairs": poly("3,45 3,35 14,35 14,25 25,25 25,15 36,15 36,45", P) + line("M41 45V3", S, 3)
    + poly("41,3 41,13 30,8", S),
    "pine": poly("24,2 36,18 30,18 40,30 32,30 44,42 4,42 16,30 8,30 18,18 12,18", P)
    + f'<rect x="20" y="40" width="8" height="7" fill="{S}"/>'
    + f'<rect x="21.5" y="21" width="5" height="7" fill="{S}" stroke="{K}" stroke-width="1"/>',
    "whistle": f'<circle cx="19" cy="29" r="13" fill="{P}"/><rect x="19" y="16" width="26" height="10" rx="2.5" '
    f'fill="{P}"/>' + f'<circle cx="19" cy="29" r="4.2" fill="{K}"/>' + line("M12 18Q6 6 18 4", S, 3),
    "tape": line("M4 20Q12 24 18 22L21 19", P, 5) + line("M44 20Q36 24 30 22L27 25", P, 5)
    + line("M3 8V46M45 8V46", S, 3.4) + poly(star_pts(24, 35, 9, 4), S),
    "trophy": f'<path d="M13 4H35V16C35 24 30 28 24 28C18 28 13 24 13 16Z" fill="{P}"/>'
    + line("M13 8H6V12C6 17 9 20 13 20M35 8H42V12C42 17 39 20 35 20", P, 3.4)
    + f'<rect x="21" y="28" width="6" height="8" fill="{S}"/><rect x="13" y="36" width="22" height="9" rx="2" '
    f'fill="{S}"/>',
    "milepost": f'<rect x="21" y="22" width="6" height="25" fill="{S}"/><rect x="6" y="3" width="36" height="22" '
    f'rx="3" fill="{P}"/>' + f'<rect x="9" y="6" width="30" height="16" rx="2" fill="none" stroke="{K}" '
    f'stroke-width="2"/>' + line("M15 11H33M15 17H27", K, 3),
    "shoe": f'<path d="M14 18L22 22C28 26 34 28 42 30C46 31 47 35 45 38H6C4 38 3 35 4 32L8 20C9 17 12 16 14 18Z" '
    f'fill="{P}"/>' + f'<rect x="4" y="38" width="42" height="5" rx="2" fill="{S}"/>'
    + line("M2 10H14M6 4H18", S, 3) + line("M19 24L23 21M24 27L28 24", K, 2.2),
    "mountain": f'<circle cx="37" cy="10" r="6" fill="{S}"/>' + poly("1,44 16,18 22,26 30,12 47,44", P)
    + poly("30,12 34.5,20 31,18.5 28,21 26.5,18.3", K),
    "anchor": f'<circle cx="24" cy="7" r="4.4" fill="none" stroke="{P}" stroke-width="3.6"/>'
    + line("M24 11.5V44", P, 4.6) + line("M14 18H34", S, 4.2) + line("M6 30Q8 44 24 44Q40 44 42 30", P, 4.6)
    + poly("2,32 10,26 11,35", P) + poly("46,32 38,26 37,35", P),
    "lighthouse": poly("18,14 30,14 34,46 14,46", P) + poly("16.5,26 31.5,26 32.4,33 15.6,33", K)
    + f'<rect x="17" y="6" width="14" height="8" rx="1.5" fill="{S}"/>' + poly("19,6 24,1 29,6", P)
    + line("M33 8L46 4M33 11L46 14M15 8L2 4M15 11L2 14", S, 2.4),
    "quill": f'<path d="M42 3C26 6 14 18 10 38L13 39C17 30 22 26 29 24C26 23 24 22 23 21C30 20 35 16 38 11C35 '
    f'11 33 10 32 9C37 8 40 6 42 3Z" fill="{P}"/>' + line("M11 38L7 45", P, 3) + line("M4 46H30", S, 3),
    "bridge": f'<rect x="2" y="18" width="44" height="5" fill="{P}"/>' + line("M5 42Q24 6 43 42", P, 4.6)
    + line("M14 23V30M24 23V24M34 23V30", P, 3) + line("M2 45Q8 42 14 45T26 45T38 45T48 45", S, 2.6),
    "rings": "".join(f'<circle cx="24" cy="24" r="{r}" fill="none" stroke="{c}" stroke-width="{w}"/>'
                     for r, c, w in ((21, P, 4.2), (15, S, 3), (9.5, P, 3), (4.5, S, 3)))
    + line("M24 24L44 14", K, 2),
}
GLYPHS["torch"] = mark("torch", P, 48)   # the shared torch replaces the old one above
GLYPHS["cloud"] = mark("cloud", P, 48)

MARKS: dict[str, dict] = {}
for _n, (_tier, _glyph) in HONOURS.items():
    MARKS["h:" + _n] = {"name": _n, "tier": _tier, "enamel": HALL_BLUE, "glyph": _glyph, "word": TIER_WORD[_tier]}
for _n, (_col, _glyph) in STYLES.items():
    MARKS["s:" + _n] = {"name": _n, "tier": "pewter", "enamel": _col, "glyph": _glyph, "word": TIER_WORD["pewter"]}


def plain(s: str) -> str:
    """Plain words for screen readers: no ampersand, slash pair, middle dot, bar, arrow or dash."""
    return (s.replace(" & ", " and ").replace("&", " and ").replace(" / ", ", ").replace("·", ",")
            .replace("|", ",").replace("→", " to ").replace("–", " to ").replace("—", ", "))


def mark_list(card):
    out = []
    for b in card.get("badges") or []:
        k = "h:" + b["name"]
        if k not in MARKS:
            raise SystemExit(f"unknown badge {b['name']!r}")
        out.append({"k": k, "why": plain(b.get("why") or "")})
    for a in card.get("archetypes") or []:
        k = "s:" + a["name"]
        if k not in MARKS:
            raise SystemExit(f"unknown archetype {a['name']!r}")
        out.append({"k": k, "why": plain(a.get("rule") or "")})
    out.sort(key=lambda m: TIER_RANK[MARKS[m["k"]]["tier"]])
    return out


def initials(name: str) -> str:
    words = [w for w in name.replace("(", " ").replace(")", " ").replace('"', " ").split()
             if w[:1].isalpha() and w.lower() not in {"and", "the", "of", "du"}]
    if not words:
        return name[:2]
    if len(words) == 1:
        return words[0][:2]
    return (words[0][0] + words[-1][0]).upper()


def ground_svg() -> str:
    """Topographic contour lines, a faint map of hills, as a data URI (a fixed seed)."""
    rnd = random.Random(1820)
    paths = []
    for cx, cy, n in ((260, 220, 9), (1500, 760, 11), (980, 90, 6), (420, 980, 7), (1820, 260, 6)):
        for i in range(1, n + 1):
            r = i * 34
            ph = [rnd.uniform(0, 6.28) for _ in range(3)]
            pts = []
            for s in range(0, 73):
                a = s / 72 * 2 * math.pi
                rr = r * (1 + .10 * math.sin(3 * a + ph[0]) + .06 * math.sin(5 * a + ph[1])
                          + .04 * math.sin(2 * a + ph[2]))
                pts.append(f"{cx + rr * math.cos(a):.0f} {cy + rr * .78 * math.sin(a):.0f}")
            paths.append("M" + " L".join(pts) + "Z")
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1920 1080' preserveAspectRatio='xMidYMid slice'>"
           "<g fill='none' stroke='#C9B08A' stroke-opacity='.08' stroke-width='1.4'>"
           + "".join(f"<path d='{d}'/>" for d in paths) + "</g></svg>")
    enc = svg.replace("#", "%23").replace("<", "%3C").replace(">", "%3E")
    return 'url("data:image/svg+xml,' + enc + '")'


def padded(box):
    """A Haar box holds the eyes to the mouth; pad it to the whole head (hair above, chin below, ears beside)."""
    x, y, w, h = box
    x0, y0 = max(0.0, x - .18 * w), max(0.0, y - .32 * h)
    x1, y1 = min(1.0, x + 1.18 * w), min(1.0, y + 1.15 * h)
    return [round(x0, 4), round(y0, 4), round(x1 - x0, 4), round(y1 - y0, 4)]


def legend_rows():
    """The four medal tiers: one word each, and what they mean for the hover note."""
    rows = []
    for tier, word, sample in (("gold", "Gold", "h:National Champion"), ("silver", "Silver", "h:Another Hall of Fame"),
                               ("bronze", "Bronze", "h:State Champion"), ("pewter", "Pewter", "s:Trailblazer")):
        names = [n for n, (t, _g) in HONOURS.items() if t == tier] if tier != "pewter" else list(STYLES)
        if tier == "gold":
            tip = "The highest honours, worn as hanging medals: " + ", ".join(names[:-1]) + " and " + names[-1] + "."
        elif tier == "pewter":
            tip = "How they ran, in Maine pewter: " + ", ".join(names[:5]) + " and more."
        else:
            tip = f"{tier.title()} honours, worn as pins: " + ", ".join(names[:-1]) + " and " + names[-1] + "."
        rows.append({"k": sample, "word": word, "title": TIER_WORD[tier] if tier != "pewter" else "Pewter pins",
                     "tip": tip})
    return rows


def main():
    data = json.loads((DATA / "cards.json").read_text(encoding="utf8"))
    cards = data["cards"]
    boxes = face_boxes([c["photos"][0]["url"] for c in cards if c.get("photos")])
    assets = OUT / "assets"
    assets.mkdir(exist_ok=True)
    plates = []
    for c in cards:
        photo = None
        if c.get("photos"):
            u = c["photos"][0]["url"]
            if u.startswith("http"):
                photo = u + "?w=400"
            else:
                src = DATA / u
                if src.exists():
                    shutil.copy2(src, assets / src.name)
                    photo = "assets/" + src.name
        marks = mark_list(c)
        name = plain(c["name"])
        fb = boxes.get(c["photos"][0]["url"]) if photo else None
        plates.append({"id": c["page_id"], "name": name, "cls": c.get("class_year"), "kind": c.get("kind"),
                       "photo": photo,
                       "alt": plain((c["photos"][0].get("alt") or name) if c.get("photos") else ""),
                       "ini": initials(name), "marks": marks,
                       "medal": any(MARKS[m["k"]]["tier"] == "gold" for m in marks),
                       "iw": fb["w"] if fb else None, "ih": fb["h"] if fb else None,
                       "faces": [padded(b) for b in fb["faces"]] if fb else None,
                       "rawFaces": fb["faces"] if fb else None})
    for k in MARKS:
        MARKS[k]["count"] = sum(1 for p in plates for m in p["marks"] if m["k"] == k)
    # Bob Payne, the founder, leads the Hall; then by class year and name
    plates.sort(key=lambda p: (0 if p["name"] == "Bob Payne" else 1, p["cls"] or 0, p["name"]))
    # the how-often scale for "Every pin": z of each mark's count among the 26 marks
    counts = [m["count"] for m in MARKS.values()]
    mu = sum(counts) / len(counts)
    sd = (sum((x - mu) ** 2 for x in counts) / (len(counts) - 1)) ** .5
    for m in MARKS.values():
        m["z"] = round((m["count"] - mu) / sd, 3)
    total = sum(len(p["marks"]) for p in plates)
    payload = {"plates": plates, "marks": MARKS, "glyphs": GLYPHS, "total": total, "legend": legend_rows()}
    html = (TEMPLATE.read_text(encoding="utf8")
            .replace("/*DATA*/", json.dumps(payload, ensure_ascii=False))
            .replace("@@GT@@", "8" * len(f"{total:,}")).replace("@@GN@@", "8" * len(str(len(plates))))
            .replace("@@TOTAL@@", f"{total:,}").replace("@@N@@", str(len(plates)))
            .replace("@@GROUND@@", ground_svg()))
    (OUT / "badges_B.html").write_text(with_phone(html, "badges_B"), encoding="utf8")
    print("wrote", OUT / "badges_B.html", len(plates), "plates", total, "marks",
          sum(1 for p in plates if p["photo"]), "photos")


TEMPLATE = OUT / "badges_B_template.html"
sys.path.insert(0, str(OUT))
from face_boxes import face_boxes  # noqa: E402

if __name__ == "__main__":
    main()
