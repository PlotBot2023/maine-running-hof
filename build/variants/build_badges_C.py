"""Badges, direction C: race bibs and running-club patches on the Hall's inductee plates.

Reads data/cards.json (every inductee, their honours and their running styles, their photos) and writes
build/variants/badges_C.html, one self-contained page. With --shoot it also takes the two screenshots and prints the
measures (page scroll, inner scrollbars, smallest font, tallest empty band, smallest control).

    python -X utf8 build/variants/build_badges_C.py --shoot
"""

from __future__ import annotations

import html
import json
import math
import shutil
import sys
import urllib.parse
from pathlib import Path

import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone_css import with_phone  # noqa: E402
from face_frame import FRAME_JS, faces_attr  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DATA = ROOT / "data"

# ---------------------------------------------------------------- marks: glyph and thread colour (identity only)
# Honours (from a card's badges) are race bibs; running styles (archetypes) are embroidered club patches.
TOP = {"Olympian", "Founder", "Olympic Torchbearer", "National Champion"}
HONOURS = {
    "Olympian": ("rings", "#D9BC7E"), "Founder": ("foundry", "#D9BC7E"),
    "Olympic Torchbearer": ("torch", "#D9BC7E"), "National Champion": ("star", "#5AA9DB"),
    "Chair": ("chair", "#E9DDC8"), "Another Hall of Fame": ("laurel", "#DDC4A5"),
    "New England Champion": ("compass", "#7FA7C0"), "All-American": ("flagstar", "#9DB4C8"),
    "Board": ("table", "#AEB5BC"), "Record Setter": ("bolt", "#4FA3D6"),
    "Course Record": ("stopwatch", "#8FB0C9"), "State Champion": ("pine", "#5FA884"),
}
STYLES = {
    "Olympian": ("rings", "#D9BC7E"), "Trials Qualifier": ("track", "#7FA7C0"),
    "Mentor": ("lantern", "#DDC4A5"), "Record Setter": ("bolt", "#5AA9DB"),
    "Champion": ("trophy", "#E9DDC8"), "Speed": ("shoe", "#67B7D1"),
    "Trailblazer": ("trail", "#6FAF8E"), "Marathon Mainstay": ("milepost", "#9DC3B0"),
    "Endurance": ("road", "#8FB0C9"), "Ironwill": ("mountain", "#AEB5BC"),
    "All-Weather": ("cloud", "#8FD0F5"), "Hill Climber": ("mountain", "#9CC08A"),
    "Keeper of the Story": ("book", "#C9B08A"), "Community Builder": ("bridge", "#C9B08A"),
    "Masters Standout": ("medal", "#D8C29A"), "Hometown Hero": ("home", "#5FA884"),
}
# the how-often scale (cyan less often, grey the middle, pink more often) on the kit's z cuts
TEND = ["#00BFB2", "#22D3EE", "#67E8F9", "#A5F3FC", "#BFC5D2", "#FBCFE8", "#F9A8D4", "#F57DBF", "#F5559C"]
CUTS = [0.25, 0.75, 1.25, 2.0]


def tend_step(z: float) -> int:
    a = abs(z)
    k = sum(1 for c in CUTS if a >= c)
    return 4 + k if z > 0 else 4 - k


# ---------------------------------------------------------------- glyphs on a 48 x 48 grid (drawn here, no icon font)
DK = "#0B1210"


def F(d: str, extra: str = "") -> str:
    return f'<path d="{d}" fill="currentColor"{extra}/>'


def S(d: str, w: float = 4, extra: str = "") -> str:
    return (f'<path d="{d}" fill="none" stroke="currentColor" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-linejoin="round"{extra}/>')


def leaves() -> str:
    out = S("M21 45C10 41 5 31 7 13", 3)
    for cx, cy, r in ((6.5, 13, -8), (5.5, 21.5, -28), (8, 30, -48), (13, 37.5, -68), (19.5, 42.5, -84)):
        out += f'<ellipse cx="{cx}" cy="{cy}" rx="3" ry="6.4" transform="rotate({r} {cx} {cy})" fill="currentColor"/>'
    return out


from badge_marks import mark  # noqa: E402

GLYPHS = {
    # the owner, 2026-11-29: a chair, a proper torch, a foundry pour for Founder (shared drawings, badge_marks.py)
    "chair": mark("chair", 'currentColor', 48),
    "foundry": mark("foundry", 'currentColor', 48),
    "torch": mark("torch", 'currentColor', 48),
    "pine": F("M24 2L35 16H29.5L38 27H31.5L41 39H7L16.5 27H10L18.5 16H13Z") + '<rect x="21" y="39" width="6" height="7" rx="1" fill="currentColor"/>',
    "stopwatch": '<circle cx="24" cy="28" r="15.5" fill="none" stroke="currentColor" stroke-width="5"/>'
    '<rect x="18" y="2" width="12" height="6" rx="2" fill="currentColor"/><rect x="22" y="7" width="4" height="6" fill="currentColor"/>'
    + S("M38 10l4 4", 4.5) + S("M24 28L31 19", 4.5) + '<circle cx="24" cy="28" r="3.2" fill="currentColor"/>',
    "bolt": F("M29 2L9 27H22L17 46L39 19H26L29 2Z"),
    "laurel": leaves() + f'<g transform="translate(48 0) scale(-1 1)">{leaves()}</g>'
    + F("M24 9L26 14.5L31.8 14.7L27.2 18.3L28.9 23.9L24 20.6L19.1 23.9L20.8 18.3L16.2 14.7L22 14.5Z"),
    "star": F("M24 2L29.6 17.4L46 17.9L33 28L37.6 44L24 34.6L10.4 44L15 28L2 17.9L18.4 17.4Z"),
    "flagstar": F("M24 1L27.8 11.4H38.8L30 17.8L33.3 28.2L24 21.9L14.7 28.2L18 17.8L9.2 11.4H20.2Z")
    + '<rect x="3" y="31" width="42" height="5" rx="2.5" fill="currentColor"/><rect x="3" y="40" width="42" height="5" rx="2.5" fill="currentColor"/>',
    "compass": '<circle cx="24" cy="24" r="20" fill="none" stroke="currentColor" stroke-width="3.5"/>'
    + F("M24 5L28.5 19.5L43 24L28.5 28.5L24 43L19.5 28.5L5 24L19.5 19.5Z")
    + f'<circle cx="24" cy="24" r="3.4" fill="{DK}"/>',
    "rings": "".join(f'<circle cx="{x}" cy="{y}" r="7.6" fill="none" stroke="currentColor" stroke-width="3.6"/>'
                     for x, y in ((9.5, 19), (24, 19), (38.5, 19), (16.75, 28), (31.25, 28))),
    "gavel": '<g transform="rotate(-38 24 22)"><rect x="11" y="5" width="24" height="12" rx="3" fill="currentColor"/>'
    '<rect x="21" y="16" width="5.5" height="25" rx="2.5" fill="currentColor"/></g>'
    '<rect x="4" y="40" width="24" height="5.5" rx="2.5" fill="currentColor"/>',
    "lighthouse": F("M19 15H29L32.5 41H15.5Z") + f'<rect x="17" y="24" width="14" height="4.5" fill="{DK}" opacity=".55"/>'
    f'<rect x="16.2" y="33" width="15.6" height="4.5" fill="{DK}" opacity=".55"/>'
    '<rect x="18" y="7" width="12" height="7" rx="1.5" fill="currentColor"/>' + F("M16.5 6.5L24 1.5L31.5 6.5Z")
    + F("M31 8.5L46 4V15Z", ' opacity=".65"') + F("M17 8.5L2 4V15Z", ' opacity=".65"')
    + '<rect x="10" y="41" width="28" height="5" rx="2" fill="currentColor"/>',
    "torch": F("M16.5 21H31.5L26.5 46H21.5Z") + '<rect x="14.5" y="17" width="19" height="5.5" rx="2.5" fill="currentColor"/>'
    + F("M24 1C31 7 34 11 31 15.5H17C14 11 17.5 7.5 20.5 4.5C21.5 8.5 23.5 9.5 24 1Z"),
    "table": '<circle cx="24" cy="24" r="10" fill="currentColor"/>'
    + "".join(f'<circle cx="{24 + 18.5 * math.sin(a):.1f}" cy="{24 - 18.5 * math.cos(a):.1f}" r="4.6" fill="currentColor"/>'
              for a in (i * 2 * math.pi / 5 for i in range(5))),
    "bridge": S("M3 34Q24 4 45 34", 4.5) + '<rect x="2" y="33" width="44" height="5.5" rx="2" fill="currentColor"/>'
    + S("M12 22.5V33M18 17.5V33M24 16V33M30 17.5V33M36 22.5V33", 3) + S("M5 44Q10.5 41 16 44T27 44T38 44T46 43", 2.6, ' opacity=".75"'),
    "lantern": S("M18 9A6 6 0 0 1 30 9", 3.5) + '<rect x="13.5" y="9" width="21" height="5.5" rx="2.5" fill="currentColor"/>'
    '<rect x="15.5" y="14.5" width="17" height="23" rx="3" fill="none" stroke="currentColor" stroke-width="3.6"/>'
    + F("M24 18.5C28.5 23.5 28.5 28.5 24 33C19.5 28.5 19.5 23.5 24 18.5Z")
    + '<rect x="12.5" y="38" width="23" height="6.5" rx="2.5" fill="currentColor"/>',
    "mountain": F("M2 45L17 17L25 29L31.5 21L46 45Z") + S("M17 17V5", 3) + F("M18 5L27 8.5L18 12Z"),
    "trophy": F("M13 4H35V14C35 22 30 27.5 24 27.5C18 27.5 13 22 13 14Z")
    + S("M13 8.5H7.5V12C7.5 17 10.5 20 14.5 20.5M35 8.5H40.5V12C40.5 17 37.5 20 33.5 20.5", 3.5)
    + '<rect x="21" y="27" width="6" height="8" fill="currentColor"/><rect x="14" y="35" width="20" height="5" rx="2" fill="currentColor"/>'
    '<rect x="10.5" y="40.5" width="27" height="5.5" rx="2" fill="currentColor"/>',
    "home": F("M24 3L45 21.5H39.5V45H8.5V21.5H3Z")
    + F("M24 39C16.5 33.5 14.5 30.5 14.5 27.3A4.9 4.9 0 0 1 24 25.6A4.9 4.9 0 0 1 33.5 27.3C33.5 30.5 31.5 33.5 24 39Z", f' fill="{DK}" opacity=".72"'),
    "trail": S("M8 44C21 40 5 31 18 26.5S35 20 27 12", 4.2, ' stroke-dasharray="5.5 4.5"') + S("M31 3V21", 3.5)
    + F("M32 3L45 8.2L32 13.4Z") + '<circle cx="7.5" cy="44" r="3.6" fill="currentColor"/>',
    "medal": F("M11 1.5H20.5L28.5 18.5H19Z", ' opacity=".7"') + F("M37 1.5H27.5L19.5 18.5H29Z")
    + '<circle cx="24" cy="31.5" r="14.5" fill="currentColor"/>'
    + F("M24 22.5L26.6 28.8L33.4 29.1L28.1 33.3L30 39.9L24 36.1L18 39.9L19.9 33.3L14.6 29.1L21.4 28.8Z", f' fill="{DK}" opacity=".6"'),
    "book": F("M24 12C18 8 10 7.5 3 9.5V40C10 38 18 38 24 42.5Z") + F("M24 12C30 8 38 7.5 45 9.5V40C38 38 30 38 24 42.5Z", ' opacity=".78"')
    + f'<path d="M8 17C12 16 16 16 19.5 17.5M8 24C12 23 16 23 19.5 24.5M8 31C12 30 16 30 19.5 31.5M28.5 17.5C32 16 36 16 40 17M28.5 24.5C32 23 36 23 40 24M28.5 31.5C32 30 36 30 40 31" stroke="{DK}" stroke-width="2.2" opacity=".55" fill="none"/>',
    "track": '<rect x="2.5" y="9" width="43" height="30" rx="15" fill="none" stroke="currentColor" stroke-width="4.2"/>'
    '<rect x="10" y="15.5" width="28" height="17" rx="8.5" fill="none" stroke="currentColor" stroke-width="3.2"/>'
    + S("M24 5V19.5", 3.2),
    "road": F("M17.5 3H30.5L45 46H3Z") + f'<path d="M24 7V12M24 17V24.5M24 30.5V41.5" stroke="{DK}" stroke-width="3.2" stroke-linecap="round" opacity=".75" fill="none"/>',
    "milepost": '<rect x="21" y="23" width="6" height="21" rx="1.5" fill="currentColor"/>'
    '<rect x="5.5" y="3" width="37" height="21" rx="3.5" fill="currentColor"/>'
    + f'<path d="M11.5 9.5H20.5M11.5 17H20.5M27.5 9.5V17M27.5 13.2H36.5M36.5 9.5V17" stroke="{DK}" stroke-width="3" stroke-linecap="round" opacity=".62" fill="none"/>'
    + S("M11 45.5H37", 3.2),
    "shoe": F("M5 35C5 29 8.5 25.5 14.5 25L22.5 23L28.5 14.5L35 16.5L33 24.5C39 26.5 44.5 29 44.5 35V38.5H5Z")
    + '<rect x="3.5" y="39.5" width="42" height="5.5" rx="2.5" fill="currentColor"/>' + S("M2.5 12.5H17M6.5 19H19", 3.6),
    "watch": '<circle cx="24" cy="27" r="16" fill="none" stroke="currentColor" stroke-width="4.5"/>'
    '<rect x="19" y="3" width="10" height="5" rx="2" fill="currentColor"/>' + S("M24 27V17", 4),
}
GLYPHS["torch"] = mark("torch", 'currentColor', 48)   # the shared torch replaces the old one above
GLYPHS["cloud"] = mark("cloud", 'currentColor', 48)


def two_lines(name: str) -> list[str]:
    w = name.split()
    if len(w) < 2:
        if "-" in name:
            a, b = name.split("-", 1)
            return [a + "-", b]
        return [name]
    best = None
    for i in range(1, len(w)):
        a, b = " ".join(w[:i]), " ".join(w[i:])
        m = max(len(a), len(b))
        if best is None or m < best[0]:
            best = (m, [a, b])
    return best[1]


def initials(name: str, kind: str) -> str:
    if kind == "pair":
        parts = [p.strip() for p in name.replace(" & ", " and ").split(" and ")]
        return " ".join("".join(x[0] for x in p.split()[:1] + p.split()[-1:]) for p in parts)
    words = [w for w in name.replace('"', "").replace("(", "").replace(")", "").split() if w[:1].isalpha()]
    if kind == "person":
        return (words[0][0] + words[-1][0]).upper() if len(words) > 1 else words[0][:2].upper()
    small = {"and", "the", "of", "on", "a"}
    big = [w for w in words if w.lower() not in small]
    return "".join(w[0] for w in big[:3]).upper()


def build() -> Path:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf8"))["cards"]
    (OUT / "assets").mkdir(parents=True, exist_ok=True)

    marks: dict[str, dict] = {}
    for c in cards:
        for b in c["badges"]:
            mid = "h:" + b["name"]
            m = marks.setdefault(mid, {"id": mid, "name": b["name"], "kind": "h", "why": b["why"], "count": 0})
            m["count"] += 1
        for a in c["archetypes"]:
            mid = "s:" + a["name"]
            m = marks.setdefault(mid, {"id": mid, "name": a["name"], "kind": "s", "why": a["rule"], "count": 0})
            m["count"] += 1
    # Chair carries the years in its why: the key says the plain rule
    if "h:Chair" in marks:
        marks["h:Chair"]["why"] = "chaired the Hall"
    for m in marks.values():
        table = HONOURS if m["kind"] == "h" else STYLES
        m["glyph"], m["th"] = table[m["name"]]
        m["top"] = m["kind"] == "h" and m["name"] in TOP
        m["caps"] = len(m["name"].split()) <= 3
        m["lines"] = two_lines(m["name"])
    for kind in ("h", "s"):
        grp = [m for m in marks.values() if m["kind"] == kind]
        mu = sum(m["count"] for m in grp) / len(grp)
        sd = math.sqrt(sum((m["count"] - mu) ** 2 for m in grp) / len(grp)) or 1
        for m in grp:
            m["z"] = round((m["count"] - mu) / sd, 2)
            m["tc"] = TEND[tend_step(m["z"])]

    plates = []
    for c in cards:
        ids = []
        hon = sorted((("h:" + b["name"]) for b in c["badges"]),
                     key=lambda i: (not marks[i]["top"], marks[i]["count"], marks[i]["name"]))
        sty = sorted((("s:" + a["name"]) for a in c["archetypes"]), key=lambda i: (marks[i]["count"], marks[i]["name"]))
        ids = hon + sty
        top = hon[0] if hon and marks[hon[0]]["top"] else None
        photo = None
        if c["photos"]:
            ph = c["photos"][0]
            url = ph["url"]
            if url.startswith("http"):
                src = url.split("?")[0] + "?w=1200"
            else:
                srcp = DATA / url
                shutil.copy2(srcp, OUT / "assets" / srcp.name)
                src = "assets/" + srcp.name
            photo = {"src": src, "alt": ph.get("alt") or c["name"], "faces": faces_attr(ph.get("url"))}
        name = c["name"].replace(" & ", " and ")
        plates.append({
            "id": c["page_id"], "name": name, "kind": c["kind"], "year": c["class_year"],
            "ini": initials(name, c["kind"]), "photo": photo, "marks": ids, "top": top,
        })

    sprite = "".join(f'<symbol id="g-{k}" viewBox="0 0 48 48">{v}</symbol>' for k, v in GLYPHS.items())
    data = {"plates": plates, "marks": marks,
            "order": {"h": sorted([m["id"] for m in marks.values() if m["kind"] == "h"], key=lambda i: -marks[i]["count"]),
                      "s": sorted([m["id"] for m in marks.values() if m["kind"] == "s"], key=lambda i: -marks[i]["count"])},
            "n": len(plates), "nmarks": len(marks)}

    page = TEMPLATE.replace("@@SPRITE@@", sprite).replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    page = page.replace("@@TOPO@@", topo_uri()).replace("@@GRAIN@@", grain_uri()).replace("@@PIN@@", pin_uri())
    page = page.replace("@@N@@", str(len(plates))).replace("@@NM@@", str(len(marks)))
    out = OUT / "badges_C.html"
    out.write_text(with_phone(page, "badges_C").replace("</body>", "<script>" + FRAME_JS + "</script></body>"), encoding="utf8")
    return out


# ---------------------------------------------------------------- textures
def svg_uri(svg: str) -> str:
    return "url(\"data:image/svg+xml," + urllib.parse.quote(svg, safe=" =:/,;'") + "\")"


def topo_uri() -> str:
    """Faint contour lines, as on a trail map of the Maine woods."""
    paths = []
    centres = [(260, 300, 0.0), (1180, 180, 1.3), (900, 820, 2.1), (1700, 760, 0.7), (180, 1000, 2.8)]
    for cx, cy, ph in centres:
        for k in range(1, 10):
            r0 = 34 * k
            pts = []
            for i in range(73):
                t = i / 72 * 2 * math.pi
                r = r0 * (1 + 0.13 * math.sin(3 * t + ph + k * 0.25) + 0.07 * math.sin(5 * t - ph * 1.7))
                pts.append(f"{cx + r * math.cos(t):.0f},{cy + r * 0.78 * math.sin(t):.0f}")
            paths.append("M" + "L".join(pts) + "Z")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1200" preserveAspectRatio="xMidYMid slice">'
           f'<path d="{" ".join(paths)}" fill="none" stroke="#E9DDC8" stroke-opacity=".055" stroke-width="1.6"/></svg>')
    return svg_uri(svg)


def grain_uri() -> str:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220"><filter id="n"><feTurbulence type="fractalNoise" '
           'baseFrequency=".9" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 .9  0 0 0 0 .88  0 0 0 0 .84  0 0 0 .07 0"/>'
           '</filter><rect width="220" height="220" filter="url(#n)"/></svg>')
    return svg_uri(svg)


def pin_uri() -> str:
    """A small silver safety pin, closed, lying across a bib's corner."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 34 12"><path d="M4 6H29A4 4 0 0 0 29 2H8" fill="none" '
           'stroke="#2A2F33" stroke-width="3.2" stroke-linecap="round"/><path d="M4 6H29A4 4 0 0 0 29 2H8" fill="none" '
           'stroke="#D7DCE0" stroke-width="1.6" stroke-linecap="round"/><circle cx="4" cy="6" r="2.6" fill="#D7DCE0" '
           'stroke="#2A2F33" stroke-width="1"/><rect x="5" y="3.5" width="6" height="5" rx="1.5" fill="#AEB5BC" stroke="#2A2F33" stroke-width=".8"/></svg>')
    return svg_uri(svg)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Hall of Fame, patches and race bibs</title>
<style>
:root{
  --ink:#F5F1EA; --ink2:#DCD4C6; --sand:#E9DDC8; --sand2:#DDC4A5; --wood:#C9B08A;
  --ever:#1F3D2E; --ever2:#2F5A43; --ever3:#3E8E6E; --slate:#2C4A5E; --ocean:#4A7891; --link:#2384BD;
  --g1:#3A3F44; --g2:#5B636B; --g3:#8B949C; --pink:#14201B; --fink:#0A1222;
  --disp:Georgia,"Times New Roman",serif;
  --num:"Bahnschrift",system-ui,sans-serif;
  --cond:"Bahnschrift Condensed","Bahnschrift",system-ui,sans-serif;
  --paper:linear-gradient(180deg,#F1E8D8,#E3D4BC);
  --gap:22px;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden}
body{color:var(--ink);font:600 24px/1.25 var(--num);
  background-color:#141D1A;
  background-image:@@GRAIN@@,@@TOPO@@,
    radial-gradient(60% 55% at 0% 0%,rgba(62,142,110,.22),transparent 70%),
    radial-gradient(55% 50% at 100% 25%,rgba(35,132,189,.16),transparent 70%),
    radial-gradient(60% 45% at 55% 100%,rgba(201,176,138,.12),transparent 70%),
    linear-gradient(160deg,#121A17,#1A2329);
  background-size:220px 220px,cover,auto,auto,auto,auto;}
button{font:inherit;color:inherit;cursor:pointer}
.app{height:100vh;display:flex;flex-direction:column}

/* the header: title, the race clock, the pager */
.top{display:flex;align-items:center;gap:28px;padding:14px 28px 12px;position:relative;
  background:linear-gradient(180deg,rgba(31,61,46,.82),rgba(20,32,28,.72));
  box-shadow:inset 0 1px 0 rgba(255,255,255,.10),0 10px 24px -14px rgba(0,0,0,.8)}
.ttl{flex:1;min-width:0}
.ttl h1{margin:0;font:700 60px/1.02 var(--disp);letter-spacing:-.01em;text-shadow:0 2px 14px rgba(0,0,0,.55);white-space:nowrap}
.ttl .sub{margin-top:6px;font:600 24px/1.2 var(--num);color:var(--sand2);white-space:nowrap}
.clock{display:flex;align-items:center;gap:14px;padding:10px 18px;border-radius:14px;background:#090E0D;
  box-shadow:inset 0 3px 12px rgba(0,0,0,.85),0 0 0 1px rgba(245,241,234,.14),0 1px 0 rgba(255,255,255,.06)}
.clock .lab{display:flex;align-items:center;gap:8px;font:700 24px/1 var(--num);color:var(--sand2)}
.clock .lab svg{width:34px;height:34px;color:var(--sand2)}
.clock .to{font:700 24px/1 var(--num);color:var(--ink2)}
.clock svg.seg{height:56px;width:auto;overflow:visible}
.seg .on{fill:#F5F1EA;filter:drop-shadow(0 0 4px rgba(245,241,234,.55))}
.seg .off{fill:rgba(245,241,234,.07)}
.pager{display:flex;align-items:center;gap:12px}
.btn{min-height:60px;padding:0 24px;border-radius:999px;border:0;font:700 26px/1 var(--num);color:var(--ink);
  background:linear-gradient(180deg,#2B4A3B,#1C3328);
  box-shadow:0 0 0 2px #070B0A,0 0 0 3.5px rgba(62,142,110,.85),inset 0 1px 0 rgba(255,255,255,.28),inset 0 -3px 0 rgba(0,0,0,.3),0 8px 14px -6px rgba(0,0,0,.8)}
.btn:hover{box-shadow:0 0 0 2px #070B0A,0 0 0 3.5px #8FD3B4,inset 0 1px 0 rgba(255,255,255,.3),0 0 18px -2px rgba(62,142,110,.8)}
.btn:focus-visible,.lane:focus-visible,.tab:focus-visible,.more:focus-visible{outline:4px solid #F5F1EA;outline-offset:3px}
.pgno{min-height:60px;display:flex;align-items:center;gap:8px;padding:0 20px;border-radius:999px;background:#0C1311;
  box-shadow:inset 0 2px 8px rgba(0,0,0,.8),0 0 0 1px rgba(245,241,234,.12);font:700 24px/1 var(--num);color:var(--ink2);white-space:nowrap}
.pgno b{font:700 34px/1 var(--num);color:var(--ink);font-variant-numeric:tabular-nums}
.keybtn{display:none}
.filt{display:none;align-items:center;gap:10px}
.filt.on{display:flex}
.filt .fl{font:700 24px/1.1 var(--num);color:var(--sand);white-space:nowrap}
/* the finish tape under the header */
.tape{height:18px;flex:none;position:relative;background:repeating-linear-gradient(-45deg,#EDE3D1 0 16px,#C9B08A 16px 32px);
  box-shadow:0 4px 10px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.6),inset 0 -1px 0 rgba(0,0,0,.25)}
.tape::after{content:"";position:absolute;left:0;right:0;top:50%;border-top:2px dashed rgba(20,32,27,.45)}

main{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:24px;padding:22px 26px 24px}
body.nokey main{grid-template-columns:minmax(0,1fr)}
.plates{display:grid;gap:var(--gap);min-height:0;grid-template-columns:repeat(var(--cols,3),minmax(0,1fr));grid-template-rows:repeat(var(--rows,2),minmax(0,1fr))}

/* the plate: glass above the ground, a top light, a thin edge, HUD brackets */
.plate{position:relative;display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,61fr) minmax(0,39fr);min-width:0;min-height:0;border-radius:18px;isolation:isolate;
  background:repeating-linear-gradient(118deg,rgba(245,241,234,.035) 0 2px,transparent 2px 14px),linear-gradient(165deg,#24402F,#1C2E2B 55%,#192634);
  border:1px solid rgba(245,241,234,.18);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 24px 38px -18px rgba(0,0,0,.85),0 0 0 1px rgba(0,0,0,.4)}
.tall .plate{grid-template-rows:minmax(0,60fr) minmax(0,40fr)}
.plate::after{content:"";position:absolute;inset:7px;z-index:5;pointer-events:none;--a:#4FA3D6;--b:#DDC4A5;background:
  linear-gradient(var(--a),var(--a)) top left/22px 3px no-repeat,linear-gradient(var(--a),var(--a)) top left/3px 22px no-repeat,
  linear-gradient(var(--a),var(--a)) top right/22px 3px no-repeat,linear-gradient(var(--a),var(--a)) top right/3px 22px no-repeat,
  linear-gradient(var(--b),var(--b)) bottom left/22px 3px no-repeat,linear-gradient(var(--b),var(--b)) bottom left/3px 22px no-repeat,
  linear-gradient(var(--b),var(--b)) bottom right/22px 3px no-repeat,linear-gradient(var(--b),var(--b)) bottom right/3px 22px no-repeat}
.ph{position:relative;min-height:0;overflow:hidden;border-radius:17px 17px 0 0;background:#0D1412;
  box-shadow:inset 0 -1px 0 rgba(245,241,234,.15)}
.ph img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 22%}
.ph.logo{background:var(--paper)}
.ph.logo img{object-fit:contain;object-position:50% 50%;padding:20px 20px 20px clamp(150px,40%,200px)}
.ph::before{content:"";position:absolute;inset:0;z-index:1;pointer-events:none;
  background:linear-gradient(180deg,transparent 62%,rgba(8,12,11,.55)),linear-gradient(0deg,rgba(255,255,255,.05),transparent 40%)}

/* pin holes and safety pins: every bib wears them */
.pins{position:absolute;inset:0;pointer-events:none;border-radius:inherit;background:
  radial-gradient(circle at 11px 11px,#3A3F44 0 3.4px,rgba(0,0,0,.25) 3.6px 4.6px,transparent 5px),
  radial-gradient(circle at calc(100% - 11px) 11px,#3A3F44 0 3.4px,rgba(0,0,0,.25) 3.6px 4.6px,transparent 5px),
  radial-gradient(circle at 11px calc(100% - 11px),#3A3F44 0 3.4px,rgba(0,0,0,.25) 3.6px 4.6px,transparent 5px),
  radial-gradient(circle at calc(100% - 11px) calc(100% - 11px),#3A3F44 0 3.4px,rgba(0,0,0,.25) 3.6px 4.6px,transparent 5px)}
.pins::before,.pins::after{content:"";position:absolute;top:-5px;width:40px;height:14px;background:@@PIN@@ center/contain no-repeat;
  filter:drop-shadow(0 2px 1px rgba(0,0,0,.55))}
.pins::before{left:2px;transform:rotate(-14deg)}
.pins::after{right:2px;transform:rotate(14deg) scaleX(-1)}

/* the class bib: on the name band, left of the name, never on the photo */
.cb{position:relative;flex:none;align-self:center;height:56px;padding:3px 18px 2px;border-radius:9px;background:var(--paper);color:var(--pink);
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;
  box-shadow:0 0 0 2px #050807,inset 0 1px 0 rgba(255,255,255,.85),inset 0 -3px 0 rgba(120,100,70,.18),0 7px 10px -4px rgba(0,0,0,.85)}
.cb .k{font:700 22px/1 var(--cond);font-stretch:condensed;letter-spacing:.01em;color:#2C3A33;white-space:nowrap}
.cb .y{font:700 29px/1 var(--num);font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.cb .pins{background:
  radial-gradient(circle at 8px 9px,#3A3F44 0 2.8px,transparent 3.4px),
  radial-gradient(circle at calc(100% - 8px) 9px,#3A3F44 0 2.8px,transparent 3.4px),
  radial-gradient(circle at 8px calc(100% - 9px),#3A3F44 0 2.8px,transparent 3.4px),
  radial-gradient(circle at calc(100% - 8px) calc(100% - 9px),#3A3F44 0 2.8px,transparent 3.4px)}
.cb .pins::before,.cb .pins::after{width:30px;height:11px;top:-5px}
.cb .pins::before{left:-3px}
.cb .pins::after{right:-3px}

/* the big bib, when there is no photo: the class year and the initials, the same size as a photo */
.big{position:absolute;inset:14px 14px 12px;border-radius:12px;background:var(--paper);color:var(--pink);display:grid;grid-template-rows:auto minmax(0,1fr) auto auto;
  overflow:hidden;box-shadow:0 0 0 2px #070B0A,inset 0 1px 0 rgba(255,255,255,.8),0 12px 18px -8px rgba(0,0,0,.85)}
.big::before{content:"";position:absolute;inset:0;pointer-events:none;background:repeating-linear-gradient(0deg,rgba(120,100,70,.05) 0 1px,transparent 1px 3px)}
.big .strip{padding:10px 40px 9px;text-align:center;font:700 24px/1.1 var(--num);color:var(--ink);background:linear-gradient(180deg,#24473A,#1A3529);
  box-shadow:inset 0 -2px 0 rgba(0,0,0,.25)}
.big .ini{display:flex;align-items:center;justify-content:center;font:700 var(--inis,110px)/1 var(--disp);color:#1F3D2E;letter-spacing:-.02em;min-height:0;white-space:nowrap}
.has-top .big .ini{justify-content:flex-start;padding-left:26px}
.has-top .big .yr{justify-content:flex-start;padding-left:26px}
.big .yr{display:flex;align-items:baseline;justify-content:center;gap:12px;padding:0 16px 8px}
.big .yr .k{font:700 24px/1 var(--num);color:#2C3A33}
.big .yr .y{font:700 var(--yrs,56px)/1 var(--num);font-variant-numeric:tabular-nums}
.big .chip{height:14px;margin:0 22px 18px;border-radius:3px;background:repeating-linear-gradient(90deg,#7E878F 0 2px,#C9CFD4 2px 3px,#7E878F 3px 5px,#DDE2E6 5px 8px);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.6)}

/* the top honour: a large round club patch with a gold merrow edge, a woven face and a slow sheen */
.tp{position:absolute;top:12px;right:12px;z-index:4;width:var(--ts,120px);display:flex;flex-direction:column;align-items:center;
  filter:drop-shadow(0 10px 12px rgba(0,0,0,.7))}
.tp .disc{position:relative;width:var(--ts,120px);height:var(--ts,120px);border-radius:50%;display:grid;place-items:center;overflow:hidden;
  background:repeating-linear-gradient(45deg,rgba(255,255,255,.06) 0 1.5px,transparent 1.5px 4px),repeating-linear-gradient(-45deg,rgba(0,0,0,.2) 0 1.5px,transparent 1.5px 4px),
    radial-gradient(circle at 35% 28%,#2F5A43,#1A3427 70%);
  border:6px solid transparent;
  background-clip:padding-box;
  box-shadow:0 0 0 3px #B8964F,0 0 0 6px #E9D29C,0 0 0 8px #070B0A,inset 0 3px 0 rgba(255,255,255,.22),inset 0 -6px 12px rgba(0,0,0,.45)}
.tp .disc::before{content:"";position:absolute;inset:6px;border-radius:50%;border:2.5px dashed rgba(233,210,156,.8)}
.tp .disc .gl{width:58%;height:58%;color:var(--th,#E3C98F);filter:drop-shadow(0 2px 0 rgba(0,0,0,.65))}
.tp .holo{position:absolute;inset:0;border-radius:50%;pointer-events:none;mix-blend-mode:screen;
  background:linear-gradient(115deg,transparent 34%,rgba(233,221,200,.55) 44%,rgba(103,183,209,.32) 50%,rgba(217,188,126,.5) 56%,transparent 66%);
  background-size:320% 100%;background-position:100% 0;animation:sweep 7s ease-in-out infinite}
@keyframes sweep{0%{background-position:100% 0}45%,100%{background-position:0% 0}}
.tp .rib{margin-top:-16px;position:relative;z-index:2;max-width:calc(var(--ts,120px) * 1.55);padding:8px 22px 9px;text-align:center;
  font:700 24px/1 var(--cond);font-stretch:condensed;letter-spacing:.03em;text-transform:uppercase;color:var(--pink);
  background:linear-gradient(180deg,#F4E7C9,#D9BC7E);
  clip-path:polygon(0 0,100% 0,calc(100% - 12px) 50%,100% 100%,0 100%,12px 50%)}

/* the band under the photo: the name and the tray of patches */
.band{display:flex;flex-direction:column;gap:8px;padding:10px 16px 16px;min-height:0;min-width:0}
.nrow{display:flex;align-items:center;gap:12px;min-width:0;flex:none;min-height:56px}
.nrow .more[hidden]{display:none}
.band h3{margin:0;font:700 34px/1.14 var(--disp);color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0;
  text-shadow:0 2px 8px rgba(0,0,0,.5)}
.band h3.cond{font:700 34px/1.12 var(--cond);font-stretch:condensed;letter-spacing:.005em}
.band h3.wrap{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.tray{flex:1;min-height:0;display:flex;flex-wrap:wrap;align-content:center;align-items:center;justify-content:center;gap:12px 12px;padding:7px 8px;border-radius:14px;overflow:hidden;
  background:linear-gradient(180deg,#0B1110,#101917);
  box-shadow:inset 0 3px 12px rgba(0,0,0,.7),inset 0 0 0 1px rgba(0,0,0,.45),0 1px 0 rgba(255,255,255,.07)}
.tray .none{font:600 24px/1.2 var(--num);color:var(--ink2);padding:0 8px}

/* a running style: an embroidered club patch (merrowed edge, a stitch line, a woven face) */
.pt{--th:#67B7D1;position:relative;display:inline-flex;align-items:center;gap:10px;height:var(--ph,72px);padding:0 16px 0 9px;border-radius:16px;flex:none;
  background:repeating-linear-gradient(45deg,rgba(255,255,255,.05) 0 1.5px,transparent 1.5px 4px),repeating-linear-gradient(-45deg,rgba(0,0,0,.2) 0 1.5px,transparent 1.5px 4px),
    linear-gradient(180deg,color-mix(in srgb,var(--th) 24%,#141C19),color-mix(in srgb,var(--th) 12%,#0C1210));
  border:3.5px solid color-mix(in srgb,var(--th) 78%,#0C1210);
  box-shadow:0 0 0 2px #050807,inset 0 1px 0 rgba(255,255,255,.25),inset 0 -2px 0 rgba(0,0,0,.35),0 7px 10px -4px rgba(0,0,0,.85)}
.pt::before{content:"";position:absolute;inset:3px;border-radius:11px;border:2px dashed color-mix(in srgb,var(--th) 85%,#fff);opacity:.62;pointer-events:none}
.pt .gl{flex:none;width:calc(var(--ph,72px) * .56);height:calc(var(--ph,72px) * .56);color:var(--th);filter:drop-shadow(0 1.5px 0 rgba(0,0,0,.75))}
.pt .nm{font:700 24px/1 var(--cond);font-stretch:condensed;letter-spacing:.01em;text-transform:uppercase;color:var(--ink);white-space:nowrap}
.pt.nc .nm,.bb.nc .nm{text-transform:none;letter-spacing:.01em}
/* an honour: a race bib (paper, a colour block, four pin holes, two safety pins) */
.bb{--th:#5FA884;position:relative;display:inline-flex;align-items:stretch;height:var(--ph,72px);border-radius:9px;flex:none;background:var(--paper);
  box-shadow:0 0 0 2px #050807,inset 0 1px 0 rgba(255,255,255,.85),0 7px 10px -4px rgba(0,0,0,.85)}
.bb .blk{flex:none;width:calc(var(--ph,72px) * .78);display:grid;place-items:center;border-radius:9px 0 0 9px;
  background:linear-gradient(180deg,color-mix(in srgb,var(--th) 100%,#fff 18%),var(--th));box-shadow:inset -2px 0 0 rgba(0,0,0,.2),inset 0 1px 0 rgba(255,255,255,.4)}
.bb .blk .gl{width:58%;height:58%;color:var(--fink)}
.bb .nm{display:flex;align-items:center;padding:0 16px 0 11px;font:700 24px/1 var(--cond);font-stretch:condensed;letter-spacing:.01em;text-transform:uppercase;color:var(--pink);white-space:nowrap}
.bb .pins{background:
  radial-gradient(circle at calc(100% - 9px) 9px,#3A3F44 0 2.8px,transparent 3.4px),
  radial-gradient(circle at calc(100% - 9px) calc(100% - 9px),#3A3F44 0 2.8px,transparent 3.4px)}
.bb .pins::before{display:none}
.bb .pins::after{width:30px;height:11px;top:-5px;right:-3px}
.bb.gold .blk{background:linear-gradient(135deg,#F4E7C9,#D9BC7E 45%,#B8964F)}
.more{flex:none;min-height:56px;padding:0 16px;border-radius:999px;border:0;font:700 24px/1 var(--num);color:var(--ink);white-space:nowrap;
  background:linear-gradient(180deg,#22384A,#172736);
  box-shadow:0 0 0 2px #050807,0 0 0 3.5px rgba(79,163,214,.8),inset 0 1px 0 rgba(255,255,255,.25),0 6px 10px -4px rgba(0,0,0,.85)}

/* the key: every patch, how many inductees wear it, on running lanes */
.key{display:flex;flex-direction:column;gap:12px;min-height:0;padding:16px;border-radius:18px;position:relative;
  background:repeating-linear-gradient(118deg,rgba(245,241,234,.03) 0 2px,transparent 2px 14px),linear-gradient(165deg,#1E3329,#18262A 60%,#16222D);
  border:1px solid rgba(245,241,234,.18);box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 24px 38px -18px rgba(0,0,0,.85)}
.key::after{content:"";position:absolute;inset:7px;pointer-events:none;--a:#4FA3D6;--b:#DDC4A5;background:
  linear-gradient(var(--a),var(--a)) top left/22px 3px no-repeat,linear-gradient(var(--a),var(--a)) top left/3px 22px no-repeat,
  linear-gradient(var(--a),var(--a)) top right/22px 3px no-repeat,linear-gradient(var(--a),var(--a)) top right/3px 22px no-repeat,
  linear-gradient(var(--b),var(--b)) bottom left/22px 3px no-repeat,linear-gradient(var(--b),var(--b)) bottom left/3px 22px no-repeat,
  linear-gradient(var(--b),var(--b)) bottom right/22px 3px no-repeat,linear-gradient(var(--b),var(--b)) bottom right/3px 22px no-repeat}
.key .ban{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 14px 8px 16px;border-radius:12px;border-left:8px solid #4FA3D6;
  background:linear-gradient(90deg,rgba(35,132,189,.28),rgba(201,176,138,.10) 60%,transparent),repeating-linear-gradient(118deg,rgba(245,241,234,.05) 0 2px,transparent 2px 12px),#13201C;
  box-shadow:inset 0 1px 0 rgba(255,255,255,.12)}
.key h2{margin:0;font:700 38px/1.05 var(--disp)}
.key .x{display:none}
.tabs{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:6px;border-radius:999px;background:#0B1110;box-shadow:inset 0 2px 8px rgba(0,0,0,.75)}
.tab{min-height:56px;border:0;border-radius:999px;background:transparent;font:700 24px/1 var(--num);color:var(--ink2)}
.tab[aria-selected="true"]{color:var(--ink);background:linear-gradient(180deg,#1B5278,#123A55);
  box-shadow:0 0 0 2px #050807,0 0 0 3.5px rgba(79,163,214,.85),inset 0 1px 0 rgba(255,255,255,.3),0 0 18px -4px rgba(35,132,189,.9)}
.legend{display:flex;align-items:center;gap:10px;font:600 22px/1.1 var(--num);color:var(--ink2);padding:0 4px}
.legend .ramp{flex:1;height:14px;border-radius:7px;background:linear-gradient(90deg,#00BFB2,#22D3EE,#67E8F9,#A5F3FC,#BFC5D2,#FBCFE8,#F9A8D4,#F57DBF,#F5559C);
  box-shadow:0 0 0 2px #050807}
.lanes{flex:1;min-height:0;display:flex;flex-direction:column;gap:8px}
.lane{--tc:#BFC5D2;position:relative;min-height:60px;max-height:78px;flex:1 1 0;display:grid;grid-template-columns:44px 46px minmax(0,1fr) auto;align-items:center;gap:10px;
  padding:0 10px 6px 8px;border:0;text-align:left;border-radius:6px;
  background:linear-gradient(180deg,#1A2A30,#14211F);
  box-shadow:inset 0 2px 0 rgba(245,241,234,.55),inset 0 -2px 0 rgba(245,241,234,.25),0 0 0 1px rgba(0,0,0,.5)}
.lane:hover{background:linear-gradient(180deg,#203540,#182826)}
.lane[aria-pressed="true"]{background:linear-gradient(180deg,#1B4766,#133246);box-shadow:inset 0 2px 0 #F5F1EA,0 0 0 3px rgba(79,163,214,.9),0 0 18px -4px rgba(35,132,189,.9)}
.lane .no{width:40px;height:40px;display:grid;place-items:center;border-radius:6px;border:2.5px solid rgba(245,241,234,.8);font:700 26px/1 var(--num);color:var(--ink)}
.lane .gl{width:42px;height:42px;color:var(--th)}
.lane .nm{font:700 25px/1 var(--cond);font-stretch:condensed;letter-spacing:.01em;color:var(--ink)}
.lane .ct{min-width:72px;padding:3px 12px;border-radius:999px;text-align:right;font:700 32px/1.1 var(--num);font-variant-numeric:tabular-nums;color:var(--ink);
  background:#080C0B;box-shadow:0 0 0 3px var(--tc),inset 0 2px 6px rgba(0,0,0,.8)}
.lane .bar{position:absolute;left:8px;bottom:3px;height:7px;width:calc((100% - 16px) * var(--w));border-radius:4px;background:var(--tc);
  box-shadow:0 0 8px -1px var(--tc)}
.kfoot{display:flex;gap:10px}
.kfoot .btn{flex:none;min-height:56px;padding:0 16px;font-size:24px;white-space:nowrap}
.kfoot #twin{flex:1}
.ktable{flex:1;min-height:0;display:none}
.key.tbl .lanes{display:none}
.key.tbl .ktable{display:block}
.key.tbl .legend{visibility:hidden}
.ktable table{width:100%;border-collapse:collapse;font:600 24px/1.2 var(--num)}
.ktable th{font:700 24px/1.2 var(--num);color:var(--sand2);text-align:left;padding:6px 8px;border-bottom:2px solid rgba(245,241,234,.4)}
.ktable td{padding:8px;border-bottom:1px solid rgba(245,241,234,.16);color:var(--ink)}
.ktable td.n,.ktable th.n{text-align:right;font-variant-numeric:tabular-nums}

/* a narrow window: the key opens over the plates from a header button */
body.nokey .keybtn{display:inline-flex;align-items:center}
body.nokey .key{display:none;position:fixed;z-index:30;right:20px;top:var(--keytop,130px);bottom:20px;width:430px}
body.nokey.keyopen .key{display:flex}
body.nokey .key .x{display:inline-flex;align-items:center;min-height:56px}

/* the sizes of a laptop window */
body.small .ttl h1{font-size:44px}
body.small .pw{display:none}
body.small .ttl .sub{font-size:22px}
body.small .top{gap:18px;padding:10px 22px 10px}
body.small .clock{padding:8px 14px;gap:10px}
body.small .clock svg.seg{height:40px}
body.small .clock .lab span{display:none}
body.small .btn{min-height:58px;padding:0 20px;font-size:24px}
body.small .pgno{min-height:58px}
body.small main{padding:16px 20px 18px;gap:18px}

/* motion: marks draw in (clip-path only); all of it stops under reduced motion */
.anim{animation:drawin .6s cubic-bezier(.2,.7,.2,1) both;animation-delay:var(--d,0ms)}
@keyframes drawin{from{clip-path:inset(-24px 100% -24px -24px)}to{clip-path:inset(-24px -24px -24px -24px)}}
.tp.anim{animation-name:popin}
@keyframes popin{from{clip-path:circle(0% at 50% 40%)}to{clip-path:circle(120% at 50% 40%)}}
.lane .bar{animation:drawin .8s cubic-bezier(.2,.7,.2,1) both;animation-delay:var(--d,0ms)}
@media (prefers-reduced-motion:reduce){
  .anim,.lane .bar,.tp.anim{animation:none!important}
  .tp .holo{animation:none;background-position:50% 0}
}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">@@SPRITE@@</svg>
<div class="app">
  <header class="top">
    <div class="ttl">
      <h1>The Hall of Fame</h1>
      <div class="sub" id="sub">@@N@@ inductees, @@NM@@ patches and bibs</div>
    </div>
    <div class="filt" id="filt"><span class="fl" id="fl"></span><button class="btn" id="clear" type="button">Show everyone</button></div>
    <div class="clock" role="img" id="clock" aria-label="Classes on this page">
      <span class="lab"><svg aria-hidden="true"><use href="#g-watch"/></svg><span>Classes</span></span>
      <span id="clockdigits" style="display:flex;align-items:center;gap:12px"></span>
    </div>
    <nav class="pager" aria-label="Pages of plates">
      <button class="btn" id="prev" type="button">Previous</button>
      <span class="pgno" id="pgno" aria-live="polite"></span>
      <button class="btn" id="next" type="button">Next</button>
      <button class="btn keybtn" id="keybtn" type="button" aria-expanded="false" aria-controls="key">Patch key</button>
    </nav>
  </header>
  <div class="tape" aria-hidden="true"></div>
  <main>
    <section class="plates" id="plates" aria-label="Inductee plates"></section>
    <aside class="key" id="key" aria-label="The patches and how many wear each">
      <div class="ban"><h2>The patches</h2><button class="btn x" id="keyx" type="button">Close</button></div>
      <div class="tabs" role="tablist">
        <button class="tab" role="tab" id="tab-h" aria-selected="true" type="button">Honours</button>
        <button class="tab" role="tab" id="tab-s" aria-selected="false" type="button">How they ran</button>
      </div>
      <div class="legend" aria-hidden="true"><span>Fewer wear it</span><span class="ramp"></span><span>More</span></div>
      <div class="lanes" id="lanes"></div>
      <div class="ktable" id="ktable"></div>
      <div class="kfoot">
        <button class="btn" id="twin" type="button" aria-pressed="false">Show table</button>
        <button class="btn" id="kprev" type="button">Back</button>
        <button class="btn" id="knext" type="button">More</button>
      </div>
    </aside>
  </main>
</div>
<script>
const D = @@DATA@@;
const M = D.marks;
const S = {page:0, per:6, filter:null, tab:'h', kpage:0, kper:8, table:false, off:{}};
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

/* the race clock: seven segments per digit */
const SEG = {0:'abcdef',1:'bc',2:'abged',3:'abgcd',4:'fgbc',5:'afgcd',6:'afgedc',7:'abc',8:'abcdefg',9:'abcdfg'};
const R = {a:[3,0,14,4],b:[16,3,4,14.5],c:[16,19.5,4,14.5],d:[3,34,14,4],e:[0,19.5,4,14.5],f:[0,3,4,14.5],g:[3,17,14,4]};
function clock(str){
  let x = 0, out = '';
  for (const ch of str){ const on = SEG[ch] || '';
    for (const k in R){ const r = R[k]; out += `<rect x="${x+r[0]}" y="${r[1]}" width="${r[2]}" height="${r[3]}" rx="1.8" class="${on.includes(k)?'on':'off'}"/>`; }
    x += 26; }
  return `<svg class="seg" viewBox="-3 -2 ${x+2} 42" aria-hidden="true"><g transform="skewX(-7)">${out}</g></svg>`;
}
const use = g => `<svg class="gl" aria-hidden="true" viewBox="0 0 48 48"><use href="#g-${g}"/></svg>`;

function list(){ return S.filter ? D.plates.filter(p => p.marks.includes(S.filter)) : D.plates; }

function layout(){
  const W = innerWidth, H = innerHeight;
  const keyOn = W >= 1600;
  document.body.classList.toggle('nokey', !keyOn);
  document.body.classList.toggle('small', H < 900 || W < 1500);
  if (keyOn) document.body.classList.remove('keyopen');
  const box = $('plates').getBoundingClientRect();
  const g = 22;
  let rows = H >= 900 ? 2 : 1;
  const minW = rows === 2 ? 400 : 380;
  let cols = Math.max(1, Math.floor((box.width + g) / (minW + g)));
  const pw = (box.width - g*(cols-1)) / cols;
  const ph = (box.height - g*(rows-1)) / rows;
  const pl = $('plates');
  pl.style.setProperty('--cols', cols); pl.style.setProperty('--rows', rows);
  pl.classList.toggle('tall', rows === 1);
  const first = S.at != null ? S.at : S.page * S.per;
  S.at = null;
  S.per = cols * rows;
  S.page = Math.floor(first / S.per);
  S.pw = pw; S.ph = ph;
  $('key').style.setProperty('--keytop', ($('plates').getBoundingClientRect().top) + 'px');
  document.body.style.setProperty('--keytop', ($('plates').getBoundingClientRect().top) + 'px');
}

function patchHTML(m, i){
  const lab = m.lines.map(esc).join('<br>');
  const words = `${m.name}: ${m.why}`;
  const nc = m.caps ? '' : ' nc';
  if (m.kind === 'h')
    return `<span class="bb anim${nc}${m.top?' gold':''}" style="--th:${m.th};--d:${120+i*90}ms" role="img" aria-label="${esc(words)}" title="${esc(words)}"><span class="blk">${use(m.glyph)}</span><span class="nm">${lab}</span><span class="pins"></span></span>`;
  return `<span class="pt anim${nc}" style="--th:${m.th};--d:${120+i*90}ms" role="img" aria-label="${esc(words)}" title="${esc(words)}">${use(m.glyph)}<span class="nm">${lab}</span></span>`;
}

function plateHTML(p, i){
  const top = p.top ? M[p.top] : null;
  const kindWord = p.kind === 'person' ? 'Hall of Fame' : `Hall of Fame ${p.kind}`;
  let face;
  if (p.photo){
    face = `<div class="ph${p.kind==='race'?' logo':''}"><img src="${esc(p.photo.src)}" data-faces="${esc(p.photo.faces || '')}" data-box=".plate" alt="${esc(p.photo.alt)}" loading="eager" onerror="this.closest('.plate').classList.add('nophoto')"></div>`;
  } else {
    face = `<div class="ph"><div class="big"><div class="strip">${esc(kindWord)}</div><div class="ini" aria-hidden="true">${esc(p.ini)}</div>
      <div class="yr"><span class="k">Class of</span><span class="y">${p.year}</span></div><div class="chip"></div><span class="pins"></span></div></div>`;
  }
  const tp = top ? `<div class="tp anim" style="--th:${top.th};--d:${60+i*60}ms" role="img" aria-label="${esc(top.name+': '+top.why)}" title="${esc(top.name+': '+top.why)}">
      <div class="disc">${use(top.glyph)}<span class="holo"></span></div><div class="rib">${esc(top.name)}</div></div>` : '';
  const said = p.marks.map(id => M[id].name).join(', ');
  const cb = p.photo ? `<div class="cb" role="img" aria-label="Class of ${p.year}"><span class="k">Class of</span><span class="y">${p.year}</span><span class="pins"></span></div>` : '';
  return `<article class="plate${top?' has-top':''}" data-i="${i}" aria-label="${esc(p.name)}, class of ${p.year}${said?', wears '+esc(said):''}">
    ${face}${tp}
    <div class="band"><div class="nrow">${cb}<h3 title="${esc(p.name)}">${esc(p.name)}</h3><button class="more" type="button" hidden></button></div><div class="tray"></div></div></article>`;
}

/* a name never loses a letter: the serif first, then the condensed face, then two lines */
function textOver(h){
  const r = document.createRange(); r.selectNodeContents(h);
  const t = r.getBoundingClientRect(), b = h.getBoundingClientRect();
  return t.width > b.width - 0.5 || h.scrollHeight > h.clientHeight + 2;
}
function fitName(h){
  h.classList.remove('cond', 'wrap');
  if (!textOver(h)) return;
  h.classList.add('cond');
  if (!textOver(h)) return;
  h.classList.add('wrap');
}

/* the tray's pages: each page takes, in order, every patch that still fits, so no row is left half empty */
function trayPages(tray, ids){
  const over = () => tray.scrollHeight > tray.clientHeight + 1 || tray.scrollWidth > tray.clientWidth + 1;
  const pages = []; let rest = ids.slice();
  while (rest.length){
    tray.innerHTML = tray.dataset.bib || ''; const page = [], left = [];
    for (const id of rest){
      const tmp = document.createElement('span'); tmp.innerHTML = patchHTML(M[id], page.length);
      const node = tmp.firstChild; tray.appendChild(node);
      if (over()){ node.remove(); left.push(id); } else page.push(id);
    }
    if (!page.length) page.push(left.shift());
    pages.push(page); rest = left;
  }
  return pages;
}

function sizeTray(tray){
  const cs = getComputedStyle(tray);
  const inner = tray.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const gap = 12;
  const rows = Math.max(1, Math.floor((inner + gap) / (64 + gap)));
  const ph = Math.max(64, Math.min(88, Math.floor((inner - gap*(rows-1)) / rows)));
  tray.style.setProperty('--ph', ph + 'px');
}

/* the class bib sits left of the name; when that pushes the name onto a second line, it goes first in the tray instead
   (a name that needs two lines anyway keeps the bib beside it, in the taller name row) */
function placeBib(el, tray, h){
  fitName(h);
  const cb = el.querySelector('.nrow .cb');
  if (!cb || !h.classList.contains('wrap')) return;
  const nx = cb.nextSibling; cb.remove(); fitName(h);
  if (h.classList.contains('wrap')){ h.parentElement.insertBefore(cb, nx); fitName(h); return; }
  tray.dataset.bib = cb.outerHTML;
}

function fillTray(el, p){
  const tray = el.querySelector('.tray');
  const more = el.querySelector('.more');
  const h = el.querySelector('h3');
  const ids = p.marks.filter(id => id !== p.top);
  tray.innerHTML = '';
  if (!ids.length){
    more.hidden = true; placeBib(el, tray, h);
    tray.innerHTML = (tray.dataset.bib || '') + `<span class="none">${p.top ? 'Their honour is the patch above' : (p.kind === 'race' ? 'A Maine race in the Hall' : 'In the Hall since ' + p.year)}</span>`;
    return;
  }
  more.hidden = false; more.textContent = ids.length + ' more';
  placeBib(el, tray, h);
  sizeTray(tray);
  let pages = trayPages(tray, ids);
  if (pages.length === 1){
    more.hidden = true; const bibAt = () => h.className + (tray.dataset.bib || '');
    const was = bibAt(); placeBib(el, tray, h);
    if (bibAt() !== was){ sizeTray(tray); pages = trayPages(tray, ids); }
  }
  const k = (S.off[p.id] || 0) % pages.length;
  tray.innerHTML = (tray.dataset.bib || '') + pages[k].map((id, i) => patchHTML(M[id], i)).join('');
  if (pages.length === 1){ more.hidden = true; return; }
  const after = pages.slice(k + 1).reduce((a, pg) => a + pg.length, 0);
  more.textContent = after ? after + ' more' : 'From the first';
  more.setAttribute('aria-label', after ? `Show ${after} more patches of ${p.name}` : `Show the first patches of ${p.name} again`);
  fitName(h);
  more.onclick = () => { S.off[p.id] = after ? k + 1 : 0; fillTray(el, p); };
}

function render(){
  layout();
  const L = list();
  const pages = Math.max(1, Math.ceil(L.length / S.per));
  S.page = ((S.page % pages) + pages) % pages;
  const slice = L.slice(S.page * S.per, S.page * S.per + S.per);
  const pl = $('plates');
  pl.innerHTML = slice.map((p, i) => plateHTML(p, i)).join('');
  /* sizes from the plate */
  pl.querySelectorAll('.plate').forEach((el, i) => {
    const p = slice[i];
    const face = el.querySelector('.ph');
    const fh = face.clientHeight, fw = face.clientWidth;
    el.style.setProperty('--ts', Math.round(Math.max(96, Math.min(150, fw * 0.32, fh * 0.48))) + 'px');
    const big = el.querySelector('.big');
    if (big){
      const bh = fh - 26;
      const ts = parseFloat(getComputedStyle(el).getPropertyValue('--ts')) || 120;
      const avail = fw - 28 - (p.top ? ts * 1.15 : 0) - 52;
      el.style.setProperty('--inis', Math.round(Math.max(64, Math.min(bh * 0.42, avail / (p.ini.length * 0.74)))) + 'px');
      el.style.setProperty('--yrs', Math.round(Math.max(48, Math.min(72, bh * 0.2))) + 'px');
    }
    fillTray(el, p);
  });
  $('pgno').innerHTML = `<span class="pw">Page</span> <b>${S.page+1}</b> of <b>${pages}</b>`;
  const ys = slice.map(p => p.year);
  const a = Math.min(...ys), b = Math.max(...ys);
  $('clockdigits').innerHTML = a === b ? clock(String(a)) : clock(String(a)) + '<span class="to">to</span>' + clock(String(b));
  $('clock').setAttribute('aria-label', a === b ? `Class of ${a} on this page` : `Classes ${a} to ${b} on this page`);
  const f = S.filter ? M[S.filter] : null;
  $('filt').classList.toggle('on', !!f);
  $('fl').textContent = f ? `${f.name}, worn by ${L.length}` : '';
  renderKey();
}

function renderKey(){
  const key = $('key');
  if (getComputedStyle(key).display === 'none'){ return; }
  const ids = D.order[S.tab];
  $('tab-h').setAttribute('aria-selected', S.tab === 'h'); $('tab-s').setAttribute('aria-selected', S.tab === 's');
  key.classList.toggle('tbl', S.table);
  $('twin').textContent = S.table ? 'Show lanes' : 'Show table';
  $('twin').setAttribute('aria-pressed', S.table);
  const lanes = $('lanes');
  const avail = (S.table ? $('ktable') : lanes).clientHeight;
  const rowH = S.table ? 48 : 68;
  S.kper = Math.max(3, Math.floor((avail - (S.table ? 48 : 0) + (S.table ? 0 : 8)) / rowH));
  const kpages = Math.ceil(ids.length / S.kper);
  S.kpage = ((S.kpage % kpages) + kpages) % kpages;
  const sl = ids.slice(S.kpage * S.kper, S.kpage * S.kper + S.kper);
  const max = Math.max(...ids.map(id => M[id].count));
  if (!S.table){
    lanes.innerHTML = sl.map((id, i) => { const m = M[id]; const n = S.kpage * S.kper + i + 1;
      return `<button class="lane" type="button" style="--tc:${m.tc};--th:${m.th};--w:${(m.count/max).toFixed(3)};--d:${150+i*70}ms" aria-pressed="${S.filter===id}"
        title="${esc(m.name+': '+m.why)}" aria-label="${esc(m.name)}, worn by ${m.count}. Show only those who wear it">
        <span class="no" aria-hidden="true">${n}</span>${use(m.glyph)}<span class="nm">${esc(m.name)}</span><span class="ct">${m.count}</span><span class="bar"></span></button>`; }).join('');
    lanes.querySelectorAll('.lane').forEach((b, i) => b.onclick = () => { const id = sl[i]; S.filter = S.filter === id ? null : id; S.page = 0; render(); });
  } else {
    $('ktable').innerHTML = `<table><caption class="sr">${S.tab==='h'?'Honours':'How they ran'}, how many inductees wear each</caption><thead><tr><th>Patch</th><th class="n">Worn by</th></tr></thead><tbody>` +
      sl.map(id => `<tr><td title="${esc(M[id].why)}">${esc(M[id].name)}</td><td class="n">${M[id].count}</td></tr>`).join('') + '</tbody></table>';
  }
  $('kprev').style.visibility = kpages > 1 ? 'visible' : 'hidden';
  $('knext').style.visibility = kpages > 1 ? 'visible' : 'hidden';
}

$('prev').onclick = () => { S.page--; render(); };
$('next').onclick = () => { S.page++; render(); };
$('clear').onclick = () => { S.filter = null; S.page = 0; render(); };
$('tab-h').onclick = () => { S.tab = 'h'; S.kpage = 0; renderKey(); };
$('tab-s').onclick = () => { S.tab = 's'; S.kpage = 0; renderKey(); };
$('twin').onclick = () => { S.table = !S.table; S.kpage = 0; renderKey(); };
$('kprev').onclick = () => { S.kpage--; renderKey(); };
$('knext').onclick = () => { S.kpage++; renderKey(); };
$('keybtn').onclick = () => { const o = !document.body.classList.contains('keyopen'); document.body.classList.toggle('keyopen', o); $('keybtn').setAttribute('aria-expanded', o); renderKey(); };
$('keyx').onclick = () => { document.body.classList.remove('keyopen'); $('keybtn').setAttribute('aria-expanded', false); };
document.addEventListener('keydown', e => { if (e.key === 'ArrowRight') { S.page++; render(); } if (e.key === 'ArrowLeft') { S.page--; render(); } });
let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(render, 120); });
const q = new URLSearchParams(location.search);
if (q.get('page')) S.page = Math.max(0, parseInt(q.get('page'), 10) - 1);
if (q.get('at')) { S.at = parseInt(q.get('at'), 10); }
if (q.get('wear')) S.filter = q.get('wear');
if (q.get('key') === 'open') document.body.classList.add('keyopen');
document.fonts && document.fonts.ready ? document.fonts.ready.then(render) : render();
</script>
</body>
</html>
"""


MEASURE_JS = r"""() => {
  const H = innerHeight;
  const scroll = Math.max(0, document.documentElement.scrollHeight - H);
  let inner = 0;
  document.querySelectorAll('*').forEach(e => { const s = getComputedStyle(e);
    if (((s.overflowY === 'auto' || s.overflowY === 'scroll') && e.scrollHeight > e.clientHeight + 1) ||
        ((s.overflowX === 'auto' || s.overflowX === 'scroll') && e.scrollWidth > e.clientWidth + 1)) inner++; });
  const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return false;
    for (let n = e; n; n = n.parentElement){ const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || s.opacity === '0') return false; }
    return r.bottom > 0 && r.top < H; };
  let minFont = 999, minEl = '';
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()){ const t = walker.currentNode; if (!t.textContent.trim()) continue; const e = t.parentElement;
    if (!e || e.closest('script,style,.sr') || !vis(e)) continue;
    const f = parseFloat(getComputedStyle(e).fontSize); if (f < minFont){ minFont = f; minEl = e.className + ' ' + t.textContent.trim().slice(0, 30); } }
  let minCtl = 999, ctlEl = '';
  document.querySelectorAll('button,a[href],input,select,[role=tab]').forEach(e => { if (!vis(e)) return; const h = e.getBoundingClientRect().height;
    if (h < minCtl){ minCtl = h; ctlEl = e.id || e.className; } });
  const blocks = [...document.querySelectorAll('header.top,.tape,.plate,.key')].filter(vis).map(e => e.getBoundingClientRect());
  const cov = new Uint8Array(H);
  blocks.forEach(r => { for (let y = Math.max(0, Math.floor(r.top)); y < Math.min(H, Math.ceil(r.bottom)); y++) cov[y] = 1; });
  let run = 0, best = 0; for (let y = 0; y < H; y++){ if (!cov[y]) { run++; best = Math.max(best, run); } else run = 0; }
  const plates = [...document.querySelectorAll('.plate')].map(p => { const a = p.getBoundingClientRect(); const f = p.querySelector('.ph').getBoundingClientRect();
    return Math.round(100 * f.width * f.height / (a.width * a.height)); });
  const marks = [...document.querySelectorAll('.bb,.pt,.tp .disc')].filter(vis).map(e => Math.round(e.getBoundingClientRect().height));
  let clipped = 0;
  document.querySelectorAll('.band h3,.lane .nm,.more,.bb .nm,.pt .nm,.rib').forEach(e => { if (!vis(e)) return; const r = document.createRange(); r.selectNodeContents(e); if (r.getBoundingClientRect().width > e.getBoundingClientRect().width + 0.5 || e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 2) clipped++; });
  let outside = 0;
  document.querySelectorAll('.plate').forEach(p => { const a = p.getBoundingClientRect(); p.querySelectorAll('.band *').forEach(e => { const r = e.getBoundingClientRect();
    if (r.width && (r.right > a.right + 1 || r.left < a.left - 1)) outside++; }); });
  const hscroll = Math.max(0, document.documentElement.scrollWidth - innerWidth);
  return {scroll, hscroll, clipped, outside, inner, minFont, minEl, minCtl: Math.round(minCtl*10)/10, ctlEl, emptyBandPx: best, emptyBandPct: Math.round(1000*best/H)/10,
          photoPct: plates, minMark: Math.min(...marks), nMarks: marks.length};
}"""


def shoot(page: Path, extra: list[tuple[str, str]] | None = None) -> dict:
    from playwright.sync_api import sync_playwright
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto(page.as_uri())
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(OUT / f"badges_C_{w}.png"))
            res[w] = pg.evaluate(MEASURE_JS)
            for q, name in (extra or []):
                pg.goto(page.as_uri() + q)
                pg.wait_for_load_state("networkidle")
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(OUT / f"badges_C_{w}_{name}.png"))
                res[f"{w}_{name}"] = pg.evaluate(MEASURE_JS)
            pg.close()
        b.close()
    return res


if __name__ == "__main__":
    out = build()
    print("wrote", out)
    if "--shoot" in sys.argv:
        extra = [("?at=41", "founder"), ("?at=113", "photos"), ("?key=open&at=95", "key")]
        r = shoot(out, extra)
        for k, v in r.items():
            print(k, json.dumps(v))
