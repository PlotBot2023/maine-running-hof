"""badges_A_build.py -- design variant A ("Crests") of the Hall's badges and archetype marks.

Reads data/cards.json, data/eras.json and data/variants/bob_times.json and writes build/variants/badges_A.html: a full
Hall screen of inductee plates, each wearing drawn SVG crests (laurel wreath = an honour, shield = a role in the Hall,
gem = a running style), with a hero plate that shows every mark large with its name. Run: python -X utf8 badges_A_build.py
"""

from __future__ import annotations

import html
import json
import math
import shutil
import statistics
from pathlib import Path

import sys as _sys  # noqa: E402
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from phone_css import with_phone  # noqa: E402
from face_frame import FRAME_JS, faces_attr  # noqa: E402


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
ASSETS = HERE / "assets"

# ── the marks ──────────────────────────────────────────────────────────────────────────────────────────────────────
# family: "hon" laurel wreath (an honour won), "role" shield (a role in the Hall), "sty" gem (a running style).
# tier: 1 gold with a holographic sweep and double piping, 2 silver with single piping, 3 bronze, 0 pewter (styles).
BADGE_MARKS = {
    "Founder": ("role", 1, "foundry"),
    "Olympic Torchbearer": ("hon", 1, "torch"),
    "Olympian": ("hon", 1, "cauldron"),
    "Chair": ("role", 2, "chair"),
    "Board": ("role", 3, "clipboard"),
    "Record Setter": ("hon", 2, "stopwatch"),
    "National Champion": ("hon", 2, "podium"),
    "All-American": ("hon", 2, "star"),
    "Another Hall of Fame": ("hon", 2, "hall"),
    "New England Champion": ("hon", 3, "compass"),
    "State Champion": ("hon", 3, "pine"),
    "Course Record": ("hon", 3, "flagroad"),
}
STYLE_MARKS = {  # archetype -> glyph, accent (identity colour only, never a value)
    "Olympian": ("cauldron", "#F2C54B"),
    "Trials Qualifier": ("rosette", "#E3B866"),
    "Trailblazer": ("blaze", "#B48A5E"),
    "Mentor": ("whistle", "#7FC4B8"),
    "Record Setter": ("stopwatch", "#F2C54B"),
    "Champion": ("trophy", "#F2C54B"),
    "Marathon Mainstay": ("milepost", "#C9B08A"),
    "Speed": ("wingshoe", "#8FC3E0"),
    "Endurance": ("mountain", "#A9C9A4"),
    "Ironwill": ("flame", "#F0A646"),
    "Hometown Hero": ("house", "#E39A7A"),
    "Keeper of the Story": ("quill", "#DDC4A5"),
    "Community Builder": ("handshake", "#7FB0D9"),
    "Masters Standout": ("medal", "#E3C08D"),
    # the two runner types of issue #7 had no mark here, and the page stopped drawing at the first plate that wore one
    "All-Weather": ("cloud", "#8FD0F5"),
    "Hill Climber": ("mountain", "#9CC08A"),
}
TIER_ACCENT = {1: "#F6C94E", 2: "#D6E6F0", 3: "#E5AC7C"}
METAL = {1: "gold", 2: "silver", 3: "bronze", 0: "pewter"}
FAMILY_WORD = {"hon": "Honour", "role": "Role in the Hall", "sty": "Running style"}

W, H, K = "var(--gw)", "var(--gh)", "var(--gk)"


def star(cx, cy, r_out, r_in, n=5, rot=-90):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180 / n)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)


def ln(d, c=W, w=4, extra=""):
    return (f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round"{extra}/>')


FLAME = ("M24 3C31 9 33 14 30 19C29 21 27 22 24 22C20 22 17 20 17 16C17 12 21 10 21 6"
         "C23 8 23 10 24 11C25 8 25 6 24 3Z")

from badge_marks import mark  # noqa: E402

GLYPHS = {
    # the owner, 2026-11-29: a chair, a proper torch, a foundry pour for Founder (shared drawings, badge_marks.py)
    "chair": mark("chair", W, 48),
    "foundry": mark("foundry", W, 48),
    "torch": mark("torch", W, 48),
    "torch": f'<path d="{FLAME}" fill="{H}"/><path d="M24 11C27 14 27.5 17 26 19C25 20 23 20 22 19C21 17 22 15 24 11Z" fill="{W}"/>'
             f'<rect x="16.5" y="22" width="15" height="5" rx="2" fill="{H}"/><path d="M18.5 27H29.5L26.5 46H21.5Z" fill="{W}"/>'
             + ln("M20.5 33H27.5M21 39H27", K, 1.8),
    "cauldron": f'<path d="{FLAME}" fill="{H}" transform="translate(0 -1)"/><rect x="5" y="21" width="38" height="5" rx="2" fill="{W}"/>'
                f'<path d="M8 26H40C39 34 33 38 24 38C15 38 9 34 8 26Z" fill="{W}"/>' + ln("M17 38L13 46M31 38L35 46M24 38V46", W, 3.4)
                + ln("M12 30H36", K, 1.6),
    "lighthouse": f'<path d="M18 44L20.5 18H27.5L30 44Z" fill="{W}"/><path d="M19.6 27H28.4L28.9 33H19.1Z" fill="{H}"/>'
                  f'<path d="M18.6 37.5H29.4L29.8 42H18.2Z" fill="{H}"/><rect x="16" y="15" width="16" height="3.4" rx="1" fill="{W}"/>'
                  f'<rect x="19.5" y="8" width="9" height="7" rx="1" fill="{H}"/><path d="M18 8L24 2.5L30 8Z" fill="{W}"/>'
                  + ln("M31 10L45 5M31 12.5L46 14M17 10L3 5M17 12.5L2 14", H, 2.4) + f'<rect x="7" y="44" width="34" height="3.4" rx="1.5" fill="{W}"/>',
    "gavel": f'<g transform="rotate(-38 21 14)"><rect x="9" y="8" width="24" height="12" rx="3" fill="{W}"/>'
             f'<rect x="7" y="7" width="4" height="14" rx="1.5" fill="{H}"/><rect x="31" y="7" width="4" height="14" rx="1.5" fill="{H}"/></g>'
             + ln("M25 21L41 38", H, 5) + f'<rect x="4" y="38" width="25" height="7" rx="2" fill="{W}"/>',
    "clipboard": f'<rect x="9" y="7" width="30" height="39" rx="4" fill="{W}"/><rect x="16.5" y="3" width="15" height="8" rx="2.5" fill="{H}"/>'
                 + ln("M15 20H33M15 28H33M15 36H27", K, 3) + ln("M30 37L33 40L39 32", H, 3.2),
    "stopwatch": f'<circle cx="24" cy="28" r="17" fill="{W}"/><circle cx="24" cy="28" r="13" fill="{K}"/>'
                 f'<rect x="19.5" y="3" width="9" height="5" rx="1.6" fill="{H}"/><rect x="22.3" y="7.5" width="3.4" height="4" fill="{W}"/>'
                 f'<rect x="35" y="9" width="6" height="4" rx="1.2" fill="{H}" transform="rotate(42 38 11)"/>'
                 + ln("M24 18V20.5M34 28H31.5M24 38V35.5M14 28H16.5", W, 2.2) + ln("M24 28L31 19", H, 3.6)
                 + f'<circle cx="24" cy="28" r="2.6" fill="{H}"/>',
    "podium": f'<rect x="17" y="30" width="14" height="16" rx="1" fill="{H}"/><rect x="4" y="36" width="13" height="10" rx="1" fill="{H}" opacity=".78"/>'
              f'<rect x="31" y="39" width="13" height="7" rx="1" fill="{H}" opacity=".62"/><polygon points="{star(24, 15, 13, 5.4)}" fill="{W}"/>',
    "star": f'<polygon points="{star(24, 19, 18, 7.4)}" fill="{W}"/><rect x="6" y="38" width="36" height="3.6" rx="1.8" fill="{H}"/>'
            f'<rect x="11" y="43.5" width="26" height="3.4" rx="1.7" fill="{H}"/>',
    "hall": f'<polygon points="24,3 45,15 3,15" fill="{W}"/><rect x="5" y="15.5" width="38" height="4" fill="{H}"/>'
            + "".join(f'<rect x="{x}" y="21" width="5" height="18" fill="{W}"/>' for x in (8.5, 17, 26, 34.5))
            + f'<rect x="4" y="39.5" width="40" height="4" fill="{H}"/><rect x="2" y="44" width="44" height="3" fill="{W}"/>',
    "compass": f'<circle cx="24" cy="24" r="20" stroke="{W}" stroke-width="3" fill="none"/>'
               f'<polygon points="24,6 26.5,21.5 24,24 21.5,21.5" fill="{W}"/><polygon points="24,42 26.5,26.5 24,24 21.5,26.5" fill="{W}" opacity=".7"/>'
               f'<polygon points="6,24 21.5,21.5 24,24 21.5,26.5" fill="{W}" opacity=".7"/><polygon points="42,24 26.5,26.5 24,24 26.5,21.5" fill="{W}" opacity=".7"/>'
               f'<polygon points="37.4,10.6 26.8,25.4 24,24 22.6,21.2" fill="{H}"/><circle cx="24" cy="24" r="2.8" fill="{K}"/>',
    "pine": f'<polygon points="24,2 34,15 29,15 38,27 32,27 42,39 6,39 16,27 10,27 19,15 14,15" fill="{W}"/>'
            f'<rect x="20.5" y="39" width="7" height="8" rx="1" fill="{H}"/>' + ln("M20 21L24 18L28 21M17 32L24 28L31 32", K, 1.8),
    "flagroad": f'<polygon points="5,47 43,47 27.5,16 20.5,16" fill="{W}"/>' + ln("M24 44V39.5M24 34.5V30.5M24 26V22.5M24 19.5V17", K, 2.4)
                + ln("M31 17V2", W, 2.6) + f'<polygon points="31,2 45,6.5 31,11" fill="{H}"/>',
    "rosette": f'<polygon points="13,28 21,31 17,47 13.5,42.5 8,45" fill="{H}" opacity=".8"/><polygon points="35,28 27,31 31,47 34.5,42.5 40,45" fill="{H}" opacity=".8"/>'
               f'<polygon points="{star(24, 19, 17, 13.5, 12)}" fill="{H}"/><circle cx="24" cy="19" r="10.5" fill="{W}"/>' + ln("M18.5 19L22.5 23L29.5 15", K, 3.4),
    "blaze": f'<rect x="14" y="2" width="20" height="45" rx="3" fill="{H}"/>' + ln("M18 5V11M30 31V40M18 34V43M30 6V10", K, 1.8, ' opacity=".55"')
             + f'<rect x="19" y="14" width="10" height="15" rx="1" fill="{W}"/>' + ln("M2 46Q8 41 14 44M34 44Q40 41 46 46", W, 2.4),
    "whistle": ln("M9 21Q3 9 14 5Q22 3 27 14", H, 3.2) + f'<circle cx="19" cy="29" r="13" fill="{W}"/>'
               f'<rect x="19" y="16" width="26" height="10" rx="2.5" fill="{W}"/><circle cx="19" cy="29" r="4.4" fill="{K}"/>'
               + ln("M36 21H42", K, 2.2),
    "trophy": f'<path d="M12 5H36V15C36 24 31 29 24 29C17 29 12 24 12 15Z" fill="{W}"/>'
              + ln("M12 9H6V12C6 18 9 21 13 21M36 9H42V12C42 18 39 21 35 21", W, 3.2)
              + f'<rect x="21" y="29" width="6" height="7" fill="{H}"/><rect x="14" y="36" width="20" height="4" rx="1" fill="{W}"/>'
              f'<rect x="11" y="40" width="26" height="6.5" rx="1.2" fill="{H}"/><polygon points="{star(24, 15, 6, 2.6)}" fill="{H}"/>',
    "milepost": f'<polygon points="2,47 25,47 16,18 12,18" fill="{H}"/>' + ln("M13.6 44V40M13.8 35V31.5M14 27V24.5M14 21V19.5", K, 2)
                + f'<rect x="27" y="5" width="18" height="15" rx="2.5" fill="{W}"/><rect x="29.3" y="7.3" width="13.4" height="10.4" rx="1.5" fill="none" stroke="{H}" stroke-width="1.6"/>'
                + ln("M33 10.5H39M33 14.5H39", K, 2) + f'<rect x="34.6" y="20" width="2.8" height="27" fill="{W}"/>',
    "wingshoe": f'<path d="M14 26C10 18 12 11 4 6C11 6 16 10 18 16C18 11 16 7 13 4C19 6 22 12 22 18C23 14 22 11 21 8C26 12 27 20 23 26Z" fill="{H}"/>'
                f'<path d="M6 34C6 29 9 26 14 26H23C25 30 30 31 36 31L42 33C45 34 45 40 42 40H8C6 40 6 38 6 34Z" fill="{W}"/>'
                f'<rect x="6" y="40" width="38" height="4.2" rx="2" fill="{H}"/>' + ln("M27 31L29 28M31 32L33 29", K, 1.8),
    "mountain": f'<circle cx="37" cy="11" r="6" fill="{H}"/><polygon points="1,45 17,17 24,28 31,20 47,45" fill="{W}"/>'
                + ln("M11.7 26.5L14.5 28.5L17 25.5L19.8 28.5L21.8 25.2", K, 2) + ln("M2 45H46", H, 2.6),
    "flame": f'<path d="M24 45C14 45 9 38 9 31C9 21 18 17 18 7C25 11 28 17 28 22C30 20 31 16 31 13C37 17 39 23 39 30C39 38 33 45 24 45Z" fill="{W}"/>'
             f'<path d="M24 45C20.5 45 18.5 42.5 18.5 39C18.5 34.5 24 32 24 27C27.5 30.5 29.5 34 29.5 38.5C29.5 42.5 27 45 24 45Z" fill="{H}"/>',
    "house": f'<polygon points="24,4 45,22 40,22 40,45 8,45 8,22 3,22" fill="{W}"/><rect x="32" y="8" width="5" height="9" fill="{W}"/>'
             f'<path d="M24 40C18 35.5 14 32.5 14 28C14 25 16 23 19 23C21 23 23 24.5 24 26.5C25 24.5 27 23 29 23C32 23 34 25 34 28C34 32.5 30 35.5 24 40Z" fill="{H}"/>',
    "quill": f'<path d="M43 3C30 5 18 14 13.5 31L12 37L17 33C31 29 40 18 43 3Z" fill="{H}"/>' + ln("M40 7L15 33", K, 1.8)
             + ln("M14 33L8 43", W, 3.2) + ln("M18 45H44", W, 2.4, ' stroke-dasharray="4 3"'),
    "handshake": f'<rect x="1" y="17" width="10" height="15" rx="2" fill="{H}"/><rect x="37" y="17" width="10" height="15" rx="2" fill="{H}"/>'
                 f'<path d="M11 19L21 15L27 18L33 17L37 19V30L29 36L21 36L11 30Z" fill="{W}"/>'
                 + ln("M18 25L26 20.5M20 30L29 24.5M24 34L31 29", K, 2.2) + ln("M27 18L21 23", K, 2.2),
    "medal": f'<polygon points="11,2 21,2 28,19 20,21" fill="{H}"/><polygon points="37,2 27,2 20,19 28,21" fill="{H}" opacity=".72"/>'
             f'<circle cx="24" cy="32" r="13.5" fill="{W}"/><circle cx="24" cy="32" r="9.6" fill="none" stroke="{H}" stroke-width="2"/>'
             f'<polygon points="{star(24, 32, 6.4, 2.7)}" fill="{K}"/>',
}
GLYPHS["torch"] = mark("torch", W, 48)   # the shared torch replaces the old one above
GLYPHS["cloud"] = mark("cloud", W, 48)   # All-Weather (issue #7)

SHIELD = [[10, 6], [50, 0], [90, 6], [90, 54], [79, 82], [50, 106], [21, 82], [10, 54]]
GEM = [[30, 2], [70, 2], [97, 28], [97, 76], [70, 104], [30, 104], [3, 76], [3, 28]]
LIGHT = (-0.55, -0.83)


def pts(p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def inset(poly, c, k):
    return [[c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k] for x, y in poly]


def glyph(g, cx, cy, size):
    s = size / 48
    return f'<g transform="translate({cx - size / 2:.1f} {cy - size / 2:.1f}) scale({s:.3f})">{GLYPHS[g]}</g>'


def pipe(shape_svg_fn, tier):
    """Neon piping just outside the edge: double for tier 1, single for tier 2."""
    if tier == 1:
        return shape_svg_fn('class="pp pp-u" stroke-width="9"') + shape_svg_fn('class="pp pp-2" stroke-width="6"') \
            + shape_svg_fn('class="pp pp-gap" stroke-width="1.6"')
    if tier == 2:
        return shape_svg_fn('class="pp pp-u" stroke-width="6"') + shape_svg_fn('class="pp pp-1" stroke-width="2.6"')
    return ""


def laurel_leaves(cx, cy, R, metal):
    out = []
    for side in (-1, 1):
        for i in range(9):
            th = math.radians(28 + i * 16.5)       # from the foot up each side
            x = cx + side * R * math.sin(th)
            y = cy + R * math.cos(th)
            # the leaf lies along the tangent, tilted outward
            tang = math.degrees(math.atan2(-math.sin(th), side * math.cos(th)))
            for off, tilt in ((4.2, -28), (-3.2, 28)):
                ox = x + side * off * math.sin(th)
                oy = y + off * math.cos(th)
                out.append(f'<ellipse cx="{ox:.1f}" cy="{oy:.1f}" rx="6.4" ry="2.7" '
                           f'transform="rotate({tang + side * tilt:.1f} {ox:.1f} {oy:.1f})" fill="url(#m-{metal})" '
                           f'stroke="#1a140a" stroke-opacity=".45" stroke-width=".6"/>')
        # the stem
        a0, a1 = math.radians(28), math.radians(28 + 8 * 16.5)
        x0, y0 = cx + side * R * math.sin(a0), cy + R * math.cos(a0)
        x1, y1 = cx + side * R * math.sin(a1), cy + R * math.cos(a1)
        sweep = 1 if side > 0 else 0
        out.append(f'<path d="M{x0:.1f} {y0:.1f}A{R} {R} 0 0 {1 - sweep} {x1:.1f} {y1:.1f}" stroke="url(#m-{metal})" '
                   'stroke-width="1.8" fill="none"/>')
    return "".join(out)


def crest_svg(fam, tier, g, accent):
    metal = METAL[tier]
    style = f'--gw:#F7F3EC;--gh:{accent};--gk:#13201A'
    out = [f'<svg class="cr-svg" viewBox="-12 -10 124 130" style="{style}" aria-hidden="true" focusable="false">']
    if fam == "hon":
        cx, cy = 50, 50
        circ = lambda a, r=48: f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" {a}/>'  # noqa: E731
        out.append(f'<circle cx="{cx}" cy="{cy}" r="44" class="cr-glow"/>')
        out.append(pipe(circ, tier))
        # the ribbon tails in the Hall's own blue
        out.append('<polygon points="36,80 48,86 38,112 33,104 26,108" fill="#2384BD" stroke="#0d2233" stroke-width="1.2"/>'
                   '<polygon points="64,80 52,86 62,112 67,104 74,108" fill="#1b6a99" stroke="#0d2233" stroke-width="1.2"/>')
        out.append(laurel_leaves(cx, cy, 43, metal))
        out.append(f'<circle cx="{cx}" cy="{cy}" r="36" fill="url(#m-{metal})" stroke="#140e06" stroke-opacity=".5" stroke-width="1"/>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="30.5" fill="url(#e-hon)" stroke="#0b1712" stroke-width="1.6"/>')
        out.append(f'<circle cx="{cx}" cy="{cy}" r="27.5" fill="none" stroke="{accent}" stroke-opacity=".55" stroke-width="1"/>')
        out.append(f'<path d="M{cx - 26} {cy - 6}A27 27 0 0 1 {cx + 26} {cy - 6}Q{cx} {cy - 16} {cx - 26} {cy - 6}Z" fill="#fff" fill-opacity=".10"/>')
        out.append(glyph(g, cx, cy + 1, 40))
    elif fam == "role":
        c = [50, 48]
        poly = SHIELD
        shp = lambda a, k=1.1: f'<polygon points="{pts(inset(poly, c, k))}" fill="none" stroke-linejoin="round" {a}/>'  # noqa: E731
        out.append(f'<polygon points="{pts(poly)}" class="cr-glow"/>')
        out.append(pipe(shp, tier))
        out.append(f'<polygon points="{pts(poly)}" fill="url(#m-{metal})" stroke="#140e06" stroke-opacity=".55" stroke-width="1"/>')
        inner = inset(poly, c, 0.8)
        out.append(f'<polygon points="{pts(inner)}" fill="url(#e-role)" stroke="#0a1720" stroke-width="1.6"/>')
        # the chief: a metal band across the top, like a club shield
        out.append(f'<clipPath id="__CLIP__"><polygon points="{pts(inner)}"/></clipPath>')
        out.append(f'<rect x="0" y="0" width="100" height="23" fill="url(#m-{metal})" opacity=".9" clip-path="url(#__CLIP__)"/>')
        for x, y in ((24, 15), (76, 15)):
            out.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#1c2329" opacity=".55"/><circle cx="{x - .6}" cy="{y - .6}" r="1.4" fill="#fff" opacity=".6"/>')
        out.append(f'<polygon points="{pts(inset(poly, c, 0.86))}" fill="none" stroke="{accent}" stroke-opacity=".5" stroke-width="1"/>')
        out.append(glyph(g, 50, 57, 44))
    else:
        c = [50, 53]
        poly = GEM
        shp = lambda a, k=1.1: f'<polygon points="{pts(inset(poly, c, k))}" fill="none" stroke-linejoin="round" {a}/>'  # noqa: E731
        out.append(f'<polygon points="{pts(poly)}" class="cr-glow" style="stroke:{accent}"/>')
        inn = inset(poly, c, 0.84)
        ar, ag_, ab = int(accent[1:3], 16), int(accent[3:5], 16), int(accent[5:7], 16)
        n = len(poly)
        for i in range(n):
            p, q = poly[i], poly[(i + 1) % n]
            mx, my = (p[0] + q[0]) / 2 - c[0], (p[1] + q[1]) / 2 - c[1]
            L = math.hypot(mx, my) or 1
            t = ((mx / L) * LIGHT[0] + (my / L) * LIGHT[1] + 1) / 2
            lum = 40 + 175 * t
            col = (f"rgb({int(lum * .72 + ar * .28 * (.35 + .65 * t))},{int(lum * .72 + ag_ * .28 * (.35 + .65 * t))},"
                   f"{int(lum * .72 + ab * .28 * (.35 + .65 * t))})")
            out.append(f'<polygon points="{pts([p, q, inn[(i + 1) % n], inn[i]])}" fill="{col}"/>')
        seams = "".join(f"M{poly[i][0]} {poly[i][1]}L{inn[i][0]:.1f} {inn[i][1]:.1f}" for i in range(n))
        out.append(f'<path d="{seams}" stroke="#fff" stroke-opacity=".25" stroke-width=".8"/>')
        out.append(f'<polygon points="{pts(inn)}" fill="url(#e-sty)"/>')
        out.append(f'<polygon points="{pts(inset(poly, c, 0.6))}" class="cr-bloom" style="fill:{accent}"/>')
        out.append(f'<polygon points="{pts(inn)}" fill="none" stroke="{accent}" stroke-opacity=".75" stroke-width="1.4"/>')
        out.append(f'<polygon points="{pts(poly)}" fill="none" stroke="#0c1013" stroke-width="1.4" stroke-linejoin="round"/>')
        out.append(glyph(g, 50, 53, 52))
    out.append("</svg>")
    return "".join(out)


DEFS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>
<linearGradient id="m-gold" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#FFF4C2"/><stop offset=".28" stop-color="#F0C75A"/>
<stop offset=".55" stop-color="#A87420"/><stop offset=".78" stop-color="#F6D57E"/><stop offset="1" stop-color="#8A5C18"/></linearGradient>
<linearGradient id="m-silver" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".3" stop-color="#CBD3DA"/>
<stop offset=".58" stop-color="#7B858E"/><stop offset=".8" stop-color="#E9EEF2"/><stop offset="1" stop-color="#66707A"/></linearGradient>
<linearGradient id="m-bronze" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#FBD6B0"/><stop offset=".3" stop-color="#C9864A"/>
<stop offset=".58" stop-color="#7A4A22"/><stop offset=".8" stop-color="#E2A878"/><stop offset="1" stop-color="#5E3818"/></linearGradient>
<linearGradient id="m-pewter" x1="0" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#E4E9EC"/><stop offset=".4" stop-color="#8B949C"/>
<stop offset="1" stop-color="#3A3F44"/></linearGradient>
<radialGradient id="e-hon" cx=".45" cy=".35" r=".75"><stop offset="0" stop-color="#3E8E6E"/><stop offset=".6" stop-color="#2F5A43"/><stop offset="1" stop-color="#16301F"/></radialGradient>
<radialGradient id="e-role" cx=".45" cy=".35" r=".8"><stop offset="0" stop-color="#4A7891"/><stop offset=".6" stop-color="#2C4A5E"/><stop offset="1" stop-color="#15263A"/></radialGradient>
<radialGradient id="e-sty" cx=".45" cy=".35" r=".8"><stop offset="0" stop-color="#4C545C"/><stop offset=".65" stop-color="#2E3439"/><stop offset="1" stop-color="#1A1E22"/></radialGradient>
</defs></svg>"""


def clip_css(fam):
    """The holographic sweep's clip, in per cent of the crest's box (viewBox -12 -10 124 130)."""
    def pc(x, y):
        return f"{(x + 12) / 124 * 100:.1f}% {(y + 10) / 130 * 100:.1f}%"
    if fam == "hon":
        return "ellipse(29% 27.7% at 50% 46.2%)"
    poly = SHIELD if fam == "role" else GEM
    return "polygon(" + ", ".join(pc(x, y) for x, y in poly) + ")"


def topo_uri():
    """Faint topographic contour lines for the ground (a data URI)."""
    paths = []
    for cx, cy, n, base in ((380, 260, 9, 40), (1250, 640, 11, 36), (1700, 120, 6, 44), (820, 980, 7, 40)):
        for k in range(1, n + 1):
            r = base * k
            d = []
            for i in range(0, 73):
                a = i / 72 * 2 * math.pi
                wob = 1 + 0.10 * math.sin(3 * a + k * 0.7) + 0.06 * math.sin(5 * a + cx * 0.01 + k)
                x = cx + r * 1.35 * wob * math.cos(a)
                y = cy + r * wob * math.sin(a)
                d.append(f"{'M' if i == 0 else 'L'}{x:.0f} {y:.0f}")
            paths.append("".join(d) + "Z")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">'
           '<g fill="none" stroke="#C9B08A" stroke-opacity=".075" stroke-width="1.4">'
           + "".join(f'<path d="{d}"/>' for d in paths) + "</g></svg>")
    from urllib.parse import quote
    return "url(\"data:image/svg+xml," + quote(svg) + "\")"


# ── data ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def clean(s):
    return (s or "").replace(" & ", " and ").replace("&", " and ").replace("·", ",").replace("|", ",").strip()


def title_case(s):
    small = {"to", "and", "of", "the", "on", "in", "a"}
    words = s.lower().split()
    out = []
    for i, w in enumerate(words):
        if w[:1].isdigit():
            out.append(w.upper() if w.endswith("k") else w)
        elif i and w in small:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def ordinal(n):
    n = int(n)
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def heat_step(z):
    """Result heat by z: steps at |z| .25 .75 1.25 2.0 (worst to best, 9 colours)."""
    cols = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
    cuts = [0.25, 0.75, 1.25, 2.0]
    s = sum(1 for c in cuts if z >= c) - sum(1 for c in cuts if z <= -c)
    return cols[s + 4], s


def tend_step(z):
    cols = ["#00BFB2", "#22D3EE", "#67E8F9", "#A5F3FC", "#BFC5D2", "#FBCFE8", "#F9A8D4", "#F57DBF", "#F5559C"]
    cuts = [0.25, 0.75, 1.25, 2.0]
    s = sum(1 for c in cuts if z >= c) - sum(1 for c in cuts if z <= -c)
    return cols[s + 4], s


HEAT_WORDS = {4: "far ahead of the field", 3: "well ahead of the field", 2: "ahead of the field",
              1: "a step ahead of the field", 0: "right with the field", -1: "in the heart of the field",
              -2: "in the heart of the field", -3: "racing in the pack", -4: "racing in the pack"}
TEND_WORDS = {4: "far more often than most", 3: "much more often than most", 2: "more often than most",
              1: "a little more often than most", 0: "about as often as most", -1: "a little less often than most",
              -2: "less often than most", -3: "much less often than most", -4: "far less often than most"}


def hms(s):
    s = int(round(s))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def initials(name, kind):
    words = [w for w in name.replace('"', "").replace("(", "").replace(")", "").split() if w[:1].isalpha()]
    if kind in ("race", "team"):
        return "".join(w[0] for w in words[:2]).upper()
    if kind == "pair":
        return (words[0][0] + "M").upper() if "Mazzeo" in name else (words[0][0] + words[-1][0]).upper()
    return (words[0][0] + words[-1][0]).upper() if len(words) > 1 else words[0][:2].upper()


def main():
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf8"))["cards"]
    eras = json.loads((DATA / "eras.json").read_text(encoding="utf8"))
    bob = json.loads((DATA / "variants" / "bob_times.json").read_text(encoding="utf8"))
    per_year = dict(zip(eras["series"]["year"], eras["series"]["inductees"]))

    # every mark drawn once
    marks = {}
    for name, (fam, tier, g) in BADGE_MARKS.items():
        marks["b:" + name] = {"name": name, "fam": fam, "tier": tier,
                              "svg": crest_svg(fam, tier, g, TIER_ACCENT[tier])}
    for name, (g, acc) in STYLE_MARKS.items():
        marks["s:" + name] = {"name": name, "fam": "sty", "tier": 0, "svg": crest_svg("sty", 0, g, acc)}
    for i, k in enumerate(marks):
        marks[k]["svg"] = marks[k]["svg"].replace("__CLIP__", f"clp{i}")
        marks[k]["clip"] = clip_css(marks[k]["fam"])

    # how often in the results books: z among inductees with any volume finishes (cyan to pink)
    vols = [c["n_volume_finishes"] for c in cards if c.get("n_volume_finishes")]
    v_mean, v_sd = statistics.mean(vols), statistics.pstdev(vols)

    people = []
    for c in cards:
        badge_names = [b["name"] for b in c["badges"]]
        mk = []
        for b in sorted(c["badges"], key=lambda b: (BADGE_MARKS[b["name"]][1], list(BADGE_MARKS).index(b["name"]))):
            mk.append(["b:" + b["name"], clean(b.get("why", ""))])
        for a in c["archetypes"]:
            if a["name"] in badge_names:
                continue
            mk.append(["s:" + a["name"], clean(a.get("rule", ""))])
        photo = None
        if c["photos"]:
            u = c["photos"][0]["url"]
            if u.startswith("http"):
                photo = u.split("?")[0] + "?w=400"
            else:
                src = DATA / u
                if src.exists():
                    shutil.copy2(src, ASSETS / src.name)
                    photo = "assets/" + src.name
        # the race clock: the best finish against the field (Bob Payne), else the best Hall rank, else the class year
        clock = None
        if c["name"] == "Bob Payne":
            fin = bob["volume_finishes"]
            good = [r for r in fin if r.get("plausible") and r.get("z_vs_field") is not None]
            held = len(fin) - len(good)
            r = max(good, key=lambda r: r["z_vs_field"])
            col, st = heat_step(r["z_vs_field"])
            ag = f'{ordinal(r["age_group_place"])} of {r["age_group_field"]} in the {r["age_group"].split(" to ")[0]}s'
            vz = (c["n_volume_finishes"] - v_mean) / v_sd
            tcol, tst = tend_step(vz)
            clock = {"t": hms(r["time_s"]), "race": f'{title_case(r["race"])}, {r["year"]}',
                     "dist": r["distance"], "heat": col, "step": st,
                     "chip": f'Beat {r["beat"]:,} of {r["field"]:,}',
                     "words": HEAT_WORDS[st], "ag": ag, "z": round(r["z_vs_field"], 2),
                     "vol": c["n_volume_finishes"], "vol_col": tcol, "vol_words": TEND_WORDS[tst],
                     "vol_z": round(vz, 2), "vol_n": len(vols), "held": held, "kind": "field"}
        else:
            best = {k: v for k, v in (c.get("best") or {}).items() if v.get("plausible", True) and v.get("time_s")}
            ranks = c.get("ranks") or {}
            pick = None
            for key, rk in sorted(ranks.items(), key=lambda kv: kv[1]["rank"]):
                dist = key.replace("fastest_", "")
                if dist in best:
                    pick = (dist, rk, best[dist])
                    break
            if pick:
                dist, rk, r = pick
                ev = clean(r.get("event") or "")
                lab = ", ".join(x for x in [ev or dist, str(r["year"]) if r.get("year") else ""] if x)
                clock = {"t": hms(r["time_s"]), "race": lab, "dist": dist, "kind": "rank",
                         "chip": f'{ordinal(rk["rank"])} fastest of {rk["of"]} in the Hall at {dist.lower() if dist[0].isalpha() else dist}'}
        n_cls = per_year.get(c["class_year"])
        top_why = mk[0][1] if mk else ""
        people.append({
            "id": c["page_id"], "name": clean(c["name"]), "cls": c["class_year"], "kind": c["kind"],
            "photo": photo, "faces": faces_attr(c["photos"][0]["url"]) if c["photos"] else "", "ini": initials(c["name"], c["kind"]), "marks": mk, "clock": clock,
            "why": (top_why[:1].upper() + top_why[1:]).split(" (")[0] if top_why else "",
            "ncls": n_cls, "dup": [a["name"] for a in c["archetypes"] if a["name"] in badge_names],
        })

    data = {"marks": {k: {kk: vv for kk, vv in v.items()} for k, v in marks.items()}, "people": people,
            "family": FAMILY_WORD}
    tpl = (HERE / "badges_A_template.html").read_text(encoding="utf8")
    out = tpl.replace("/*__DATA__*/", "const D = " + json.dumps(data, ensure_ascii=False) + ";").replace("<!--__DEFS__-->", DEFS).replace("/*__TOPO__*/", topo_uri())
    (HERE / "badges_A.html").write_text(with_phone(out, "badges_A").replace("</body>", "<script>" + FRAME_JS + "</script></body>"), encoding="utf8")
    print("wrote", HERE / "badges_A.html", len(out) // 1024, "KB;", len(people), "plates;", len(marks), "marks")


if __name__ == "__main__":
    main()
