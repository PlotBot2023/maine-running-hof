"""Printable trading card (look C) for one inductee: a front and a back, each 5 x 7 inches, side by side on one
US-letter landscape page with light cut marks (issue #6, item 10).

    python -X utf8 tools/print_card_C.py --pid 157

Writes build/print/C/<pid>.html (self-contained, the photo inlined), <pid>.pdf (Letter landscape) and <pid>.png
(1056 x 816 CSS pixels at device scale 2). Every word on the card comes from data/cards.json, data/metrics.json and
data/variants/times/<pid>.json, and each card is the inductee's own: its colours are the logo colours of the race they
ran most, the front carries their strongest runner type as an emblem, the back opens on the line that best sums them
up, names their signature race and marks their hometown on a small Maine. The back is fitted by measuring it in
Chromium: when it would overflow, the longest optional parts shorten first.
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
from functools import lru_cache
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from bob_review import race_key, race_name
from race_logos import colours_for

DATA = ROOT / "data"
OUT = ROOT / "build" / "print" / "C"

# the dashboard's palette (mrhof/build_page.py HALL and HUES), widened with Maine evergreen and slate
EVERGREEN, EVERGREEN_DK, SLATE, SLATE_DK = "#1F4A3A", "#143326", "#3A4753", "#262F38"
BLUE, BLUE_DK, SAND, SAND_DK, SAND_LT, INK = "#2384BD", "#1768A7", "#DDC4A5", "#B89B78", "#F1E6D6", "#1C1E22"
HUES = {"gold": "#DDC4A5", "amber": "#D9A76A", "teal": "#4FB3A9", "cyan": "#5AAEE0", "pink": "#E0A9A0",
        "lime": "#9CC27A", "coral": "#C4704F", "blue": "#2384BD", "orange": "#CF8A55", "green": "#3E8E6E",
        "violet": "#8FA3C7", "sky": "#7FC4EA", "magenta": "#B88AA8"}
STATES = {"ME": "Maine", "NH": "New Hampshire", "MA": "Massachusetts", "VT": "Vermont", "NY": "New York",
          "CT": "Connecticut", "RI": "Rhode Island"}
DIST_WORDS = {"880": "880 yards", "800m": "800 metres", "1500m": "1,500 metres", "3200m": "3,200 metres",
              "1 mile": "Mile", "Mile": "Mile"}
# the distances a reader knows best lead the table
FAVOURITE = ["Mile", "1 mile", "5K", "10K", "Half marathon", "Marathon", "10 mile", "5 mile", "50 mile", "100 mile"]


def clock(s: float | None) -> str:
    if s is None:
        return ""
    s = round(s)
    h, m, x = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{x:02d}" if h else f"{m}:{x:02d}"


def esc(s) -> str:
    return html.escape("" if s is None else str(s))


def photo_data_uri(rel: str, max_side: int = 1500) -> str | None:
    p = DATA / rel
    if not p.exists():
        return None
    try:
        from PIL import Image

        im = Image.open(p).convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        raw = buf.getvalue()
    except Exception:  # noqa: BLE001 - without Pillow the file goes in as it is
        raw = p.read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")


def faces_in(data_uri: str) -> str:
    """The faces in a photo as "x,y,w,h" fractions of the picture, joined by ";" (the owner, 2026-11-30: the tab must
    "stop covering his face and important other features"). The card's script keeps its overlays off these boxes.
    OpenCV's bundled frontal-face finder; an old scan it cannot read gives "" and the card keeps its usual corners."""
    try:
        import cv2
        import numpy as np

        raw = base64.b64decode(data_uri.split(",", 1)[1])
        im = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        h, w = im.shape
        m = max(24, int(min(h, w) * 0.05))
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
        boxes = det.detectMultiScale(cv2.equalizeHist(im), 1.08, 5, minSize=(m, m))
        return ";".join(f"{x / w:.4f},{y / h:.4f},{bw / w:.4f},{bh / h:.4f}" for x, y, bw, bh in boxes)
    except Exception:  # noqa: BLE001 - no OpenCV, or an unreadable picture: the usual corners
        return ""


def lifetime_bests(card: dict) -> list[dict]:
    """The bio's own lifetime bests; a longer distance is always slower than a shorter one (a time that matches a
    shorter distance's is a misread of the sentence and stays off the card)."""
    rows = [dict(b, key=k) for k, b in (card.get("best") or {}).items()
            if str(b.get("source") or "").startswith("bio") and b.get("time_s") and b.get("plausible", True)]
    rows.sort(key=lambda b: (b.get("distance_km") or 0, b["time_s"]))
    kept: list[dict] = []
    for b in rows:
        if any(b["time_s"] <= k["time_s"] and (b.get("distance_km") or 0) > (k.get("distance_km") or 0) for k in kept):
            continue
        kept.append(b)

    def rank(b):
        k = b["key"]
        return (FAVOURITE.index(k) if k in FAVOURITE else 99, b.get("distance_km") or 0)

    return sorted(kept, key=rank)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", text or "") if s.strip()]


# --- what makes each card their own ---------------------------------------------------------------------------------

def _lum(hexc: str) -> float:
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def darken(hexc: str, k: float) -> str:
    h = hexc.lstrip("#")
    return "#" + "".join(f"{max(0, min(255, int(int(h[i:i + 2], 16) * k))):02X}" for i in (0, 2, 4))


def deep(hexc: str, need: float = 7.0) -> str:
    """The colour darkened just enough for white words on it to reach 7 to 1."""
    k, c = 1.0, hexc
    while contrast(c, "#FFFFFF") < need and k > 0.05:
        k -= 0.03
        c = darken(hexc, k)
    return c


def signature_race(pid: int, card: dict) -> dict | None:
    """The race they ran most (finishes in the results volumes, one key per race across the years); with none
    there, the Boston Marathon when they ran it."""
    f = DATA / "variants" / "times" / f"{pid}.json"
    finishes = json.loads(f.read_text(encoding="utf-8")).get("volume_finishes", []) if f.exists() else []
    count: dict[str, int] = {}
    years: dict[str, set] = {}
    names: dict[str, dict] = {}
    for r in finishes:
        title = r.get("race") or ""
        if not title or title.startswith("(") or r.get("plausible") is False:
            continue
        k = race_key(title)
        count[k] = count.get(k, 0) + 1
        years.setdefault(k, set()).add(r.get("year"))
        nk = names.setdefault(k, {})
        nk[title] = nk.get(title, 0) + 1
    if count:
        k = max(count, key=lambda x: (count[x], len(years[x])))
        if count[k] >= 2:
            title = max(names[k], key=names[k].get)
            ys = sorted(y for y in years[k] if y)
            return {"title": title, "name": race_name(title), "finishes": count[k], "years": len(ys),
                    "first": ys[0] if ys else None, "last": ys[-1] if ys else None}
    bys = sorted({b["race_year"] for b in card.get("boston") or [] if b.get("race_year")})
    if bys:
        return {"title": "Boston Marathon", "name": "Boston Marathon", "finishes": len(bys), "years": len(bys),
                "first": bys[0], "last": bys[-1]}
    return None


def accents(sig: dict | None) -> dict:
    """The signature race's logo colours: the logo hue for the border, a deep one under white words for the banner;
    a light logo colour (Boston's yellow) carries dark words instead. Without a logo colour: Hall blue and sand."""
    cols = colours_for(sig["title"]) if sig else None
    cols = cols or {}

    def pick(c):
        return (c.get("lightened") or c.get("hex")) if c else None

    main = pick(cols.get("primary")) or BLUE
    second = pick(cols.get("secondary")) or pick(cols.get("accent")) or SAND
    if contrast(main, INK) >= 7:
        band, ink, ink2 = main, INK, SLATE_DK
    else:
        band, ink, ink2 = deep(main), "#FFFFFF", SAND_LT
    medal = deep(second) if contrast(second, "#FFFFFF") < 7 and second not in (SAND,) else (BLUE_DK if second == SAND else second)
    if contrast(medal, "#FFFFFF") < 4.5:
        medal = BLUE_DK
    return {"main": main, "second": second, "band": band, "band_dk": darken(band, 0.8), "ink": ink, "ink2": ink2,
            "medal": medal, "from_logo": bool(cols)}


NOT_HEADLINE = re.compile(r"\b(died|death|tuberculosis|wreck|illness|injur|could no longer|hospital|psycholog)", re.IGNORECASE)
WEIGHTS = [(r"olympi", 6), (r"\brecord", 4), (r"found|creating|instrumental", 4), (r"Hall of Fame", 2), (r"\bwon\b|champion", 3),
           (r"\b(second|third|fourth)\b in", 3), (r"\d+ (hundred|fifty|marathon|race)", 3), (r"\d", 1)]


def notable_ranked(card: dict) -> list[str]:
    """The card's notable lines, the one that best sums them up first (uplifting lines only)."""
    lines = [x.strip() for x in card.get("notable") or [] if x and not NOT_HEADLINE.search(x)]

    def score(x):
        return sum(w for pat, w in WEIGHTS if re.search(pat, x, re.IGNORECASE))

    return sorted(lines, key=lambda x: -score(x))


EMBLEM_ORDER = ["Olympian", "Trials Qualifier", "Record Setter", "Champion", "Trailblazer"]


def emblem(card: dict) -> dict | None:
    ar = card.get("archetypes") or []
    for nm in EMBLEM_ORDER:
        for a in ar:
            if a["name"] == nm:
                return a
    return ar[0] if ar else None


@lru_cache(maxsize=1)
def _maine():
    g = json.loads((DATA / "maine_outline.geojson").read_text(encoding="utf-8"))
    towns = json.loads((DATA / "maine_towns.json").read_text(encoding="utf-8"))["towns"]
    return g, towns


def town_point(town: str | None):
    if not town:
        return None
    _, towns = _maine()
    bare = re.sub(r"\s*\(.*?\)", "", town).strip().lower()
    inner = [i.lower() for i in re.findall(r"\((.*?)\)", town)]
    for want in [town.lower(), bare] + inner:
        for t in towns:
            if t["name"].lower() == want:
                return t
    for t in towns:
        if bare and bare in t["name"].lower():
            return t
    return None


def maine_svg(town: str | None, mark: str) -> str:
    """A small Maine outline with the hometown marked."""
    pt = town_point(town)
    if not pt:
        return ""
    g, _ = _maine()
    lon0, lon1, lat0, lat1 = -71.15, -66.9, 42.95, 47.5
    kx = math.cos(math.radians(45.3))
    span = (lon1 - lon0) * kx

    def sx(lon):
        return (lon - lon0) * kx / span * 100

    def sy(lat):
        return (lat1 - lat) / span * 100

    d = []
    for f in g["features"]:
        geo = f["geometry"]
        polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        for poly in polys:
            ring = poly[0]
            if len(ring) < 12:
                continue
            d.append("M" + "L".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in ring[::2]) + "Z")
    vh = (lat1 - lat0) / span * 100
    cx, cy = sx(pt["lon"]), sy(pt["lat"])
    return (f'<svg class="mainemap" viewBox="-3 -3 106 {vh + 6:.0f}" role="img" aria-label="Maine, with '
            f'{esc(pt["name"])} marked"><path d="{"".join(d)}" fill="{SAND_LT}" stroke="{INK}" stroke-width="2.2" '
            f'stroke-linejoin="round"/><circle cx="{cx:.1f}" cy="{cy:.1f}" r="17" fill="{mark}" fill-opacity=".45"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="9" fill="{mark}" stroke="#fff" stroke-width="3"/></svg>')


def gather(pid: int) -> dict:
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    card = next((c for c in cards if c["page_id"] == pid), None)
    if card is None:
        raise SystemExit(f"no inductee with page_id {pid}")
    people = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))["people"]
    person = next((p for p in people if p.get("page_id") == pid), {})
    total = person.get("total") or {}

    photo = None
    story = (card.get("stories") or [None])[0]
    if story and story.get("photo"):
        photo = photo_data_uri(story["photo"])
    for ph in card.get("photos") or []:
        if photo:
            break
        if ph.get("local") and ph.get("url"):
            photo = photo_data_uri(ph["url"])

    ht = card.get("hometown") or {}
    hometown = ""
    if ht.get("town"):
        hometown = ht["town"] + (", " + STATES.get(ht.get("state"), ht.get("state") or "") if ht.get("state") else "")

    boston: dict[int, int] = {}
    for b in card.get("boston") or []:
        t = b.get("official_s") or b.get("net_s")
        y = b.get("race_year")
        if y and t:
            boston[y] = min(t, boston.get(y, t))
    boston_best = min(boston.items(), key=lambda kv: kv[1]) if boston else None

    lines = []
    if story:
        lines = sentences(story.get("summary") or "")
        if story.get("quote"):
            lines.append("“" + story["quote"].strip().strip("“”\"") + "”")

    emb = emblem(card)
    crests = card.get("badges") or []
    crests = [b for b in crests if not emb or b.get("name") != emb["name"]]
    ranked = notable_ranked(card)
    sig = signature_race(pid, card)
    acc = accents(sig)

    # the sources, named from the data itself
    src = ["the Hall's site"]
    rd = card.get("readers") or {}
    if rd.get("volumes"):
        src.append("results books")
    if rd.get("magazines"):
        src.append("Maine Running")
    if any("B.A.A." in str(b.get("source")) for b in card.get("boston") or []):
        src.append("B.A.A. results")
    return {"card": card, "total": total, "sex": person.get("sex"), "photo": photo, "hometown": hometown, "town": ht.get("town"),
            "boston": boston, "boston_best": boston_best, "bests": lifetime_bests(card), "story": story,
            "lines": lines, "crests": crests, "emblem": emb, "headline": ranked[0] if ranked else None,
            "highlight": ranked[1:5], "sig": sig, "acc": acc,
            "types": [a["name"] for a in card.get("archetypes") or [] if not emb or a["name"] != emb["name"]],
            "sources": src}


# --- drawing ------------------------------------------------------------------------------------------------------

STAR = ("M20 12 l3.1 6.6 7.2.8-5.4 4.9 1.5 7.1L20 27.8l-6.4 3.6 1.5-7.1-5.4-4.9 7.2-.8z")
# a few runner types get their own mark struck in the crest; the rest wear the star
GLYPH = {
    "Chair": '<path d="M13 22V12q0-3 3-3h8q3 0 3 3v10z"/><rect x="9" y="22" width="22" height="4" rx="1"/>'
             '<rect x="9" y="17" width="3" height="6"/><rect x="28" y="17" width="3" height="6"/>'
             '<path d="M11 26l-1 9h2.6l1-9zM29 26l1 9h-2.6l-1-9z"/>',
    "Olympic Torchbearer": '<path d="M20 19c-4.5-.8-6.5-4-5-7.5 1 1.6 2.4 2.3 3.4 2.3-1-3 .7-5.8 3-7.5 0 3 3 4.4 3 7.5 0 3-1.7 4.7-4.4 5.2z"/>'
                           '<path d="M12.5 20h15l-3 5h-9z"/><path d="M17 25h6l-1.5 11h-3z"/>',
    "Founder": '<path d="M9 9l9-3 3 7.5-8 3z"/><path d="M20 12.5c2 1.5 2.8 4.5 2.8 9" fill="none" stroke-width="2.6"/>'
               '<rect x="8" y="23" width="24" height="9" rx="1"/><path d="M27.5 24.3l1 2 2.2.3-1.6 1.5.4 2.2-2-1-2 1 .4-2.2-1.6-1.5 2.2-.3z" fill="#fff" stroke="none"/>',
    "Olympian": '<g fill="none" stroke-width="2.2"><circle cx="12" cy="20" r="4.6"/><circle cx="20" cy="20" r="4.6"/>'
                '<circle cx="28" cy="20" r="4.6"/><circle cx="16" cy="25" r="4.6"/><circle cx="24" cy="25" r="4.6"/></g>',
    "Trailblazer": '<path d="M20 11 C27 18 26 25 20 32 C14 25 13 18 20 11Z"/><rect x="18.4" y="30" width="3.2" height="7" rx="1"/>',
    "Record Setter": '<path d="M13 31 L20 10 L27 31 Z"/><rect x="11" y="31" width="18" height="3" rx="1"/>',
    "Champion": '<path d="M12 13h16v5a8 8 0 0 1-16 0z"/><rect x="18" y="25" width="4" height="6"/><rect x="14" y="31" width="12" height="3" rx="1"/>',
    "Endurance": '<path d="M10 22 h20 M10 22 l5-5 M10 22 l5 5 M30 22 l-5-5 M30 22 l-5 5" fill="none" stroke-width="3"/>',
}


def crest_svg(hue: str, size: float, name: str | None = None, rim: str = SAND_LT) -> str:
    """A shield in the hue, its mark struck in the face, a rim."""
    g = GLYPH.get(name or "", f'<path d="{STAR}"/>')
    return (f'<svg width="{size}" height="{size * 1.15:.0f}" viewBox="0 0 40 46" aria-hidden="true">'
            f'<path d="M20 2 L37 8 V22 C37 33 29 41 20 44 C11 41 3 33 3 22 V8 Z" fill="{hue}" stroke="{rim}" '
            f'stroke-width="3"/><path d="M20 5 L34 10 V22 C34 31 27.5 38 20 40.5" fill="none" stroke="#fff" '
            f'stroke-opacity=".35" stroke-width="1.4"/><g fill="{INK}" fill-opacity=".8" stroke="{INK}" '
            f'stroke-opacity=".8">{g}</g></svg>')


def front_html(d: dict, n_crests: int) -> str:
    c, a = d["card"], d["acc"]
    name = esc(c["name"])
    yr = esc(c.get("class_year") or "")
    t = d["total"]
    home = d["hometown"]
    if not home and t.get("first_year"):
        home = f'Raced {t["first_year"]}' + (f' to {t["last_year"]}' if (t.get("last_year") or 0) > t["first_year"] else "")
    crests = "".join(
        f'<span class="crest">{crest_svg(HUES.get(b.get("hue"), SAND), 30, b.get("name"))}<b>{esc(b["name"])}</b></span>'
        for b in d["crests"][:n_crests])
    emb = ""
    if d["emblem"]:
        e = d["emblem"]
        emb = (f'<div class="emblem">{crest_svg(HUES.get(e.get("hue"), SAND), 74, e["name"], rim=a["main"])}'
               f'<b>{esc(e["name"])}</b></div>')
    if d["photo"]:
        art = f'<div class="photo" data-faces="{faces_in(d["photo"])}" style="background-image:url({d["photo"]})"></div>'
    else:
        # no photo: a race bib with their name on it, pinned at four corners
        art = (f'<div class="bibwrap"><div class="bib"><i class="pin a"></i><i class="pin b"></i><i class="pin c"></i>'
               f'<i class="pin d"></i><div class="bibnum">{yr}</div><div class="bibname">{name}</div></div></div>')
    return f"""<section class="card front">
  <div class="frame">
    <div class="art">{art}
      <div class="tab">Maine Running<br>Hall of Fame</div>
      <div class="medal"><span>Class of</span><b>{yr}</b></div>
      {emb}
    </div>
    <div class="banner">
      <div class="tape"></div>
      <div class="name">{name}</div>
      <div class="home">{esc(home)}</div>
      <div class="crests">{crests}</div>
    </div>
  </div>
</section>"""


def back_html(d: dict, lv: dict) -> str:
    c, t, a = d["card"], d["total"], d["acc"]
    tiles = []

    def tile(num, label):
        tiles.append(f'<div class="tile"><b>{esc(num)}</b><span>{esc(label)}</span></div>')

    if t.get("miles"):
        tile(f'{t["miles"]:,.0f}', "race miles")
    if t.get("finishes"):
        tile(f'{t["finishes"]:,}', "finish" + ("es" if t["finishes"] != 1 else ""))
    if t.get("age_group_wins"):
        tile(f'{t["age_group_wins"]:,}', "age‑group wins")
    if t.get("age_grade_median"):
        tile(f'{t["age_grade_median"] * 100:.0f}%', "typical age grade")
    if lv["extra"]:
        if t.get("runners_beaten"):
            tile(f'{t["runners_beaten"]:,}', "runners finished behind")
        if t.get("age_group_top3"):
            tile(f'{t["age_group_top3"]:,}', "age-group top threes")
        if t.get("age_grade_best"):
            tile(f'{t["age_grade_best"] * 100:.0f}%', "best age grade")
    if (t.get("finishes") or 0) < len(d["boston"]):
        tiles = []          # the results books hold fewer of their races than Boston alone: the race lines tell it
    tiles = tiles[:lv["tiles"]]
    if len(tiles) == 5:
        tiles = tiles[:4]

    head = f'<div class="headline">{esc(d["headline"])}</div>' if d["headline"] and lv["headline"] else ""

    sig = d["sig"]
    sig_html = ""
    pron = {"M": "his", "F": "her"}.get(d.get("sex"), "their")
    if sig:
        span = (f'{sig["first"]} to {sig["last"]}' if sig["first"] and sig["last"] and sig["last"] > sig["first"]
                else str(sig["first"] or ""))
        sig_html = (f'<div class="sig" title="{esc(span)}"><em>{sig["years"]}</em><div><span class="k">year{"s" if sig["years"] != 1 else ""}'
                    f' at {pron} signature race</span><b>{esc(sig["name"])}</b></div></div>')

    # lifetime bests from the biography, and the Boston Marathon from the B.A.A. and the magazines
    rows = "".join(
        f'<tr><td>{esc(DIST_WORDS.get(b["key"], b["key"]))}</td><td class="t">{clock(b["time_s"])}</td>'
        f'<td class="w">{esc(b.get("event") or "")}</td></tr>' for b in [b for b in d["bests"] if not d["boston_best"] or b["time_s"] != d["boston_best"][1]][:lv["bests"]])
    table = (f'<div class="sec"><h3>Lifetime bests</h3><span>from the biography</span></div>'
             f'<table class="bests">{rows}</table>') if rows else ""
    if d["boston"]:
        n = len(d["boston"])
        y, sec = d["boston_best"]
        count = "" if sig and sig["name"] == "Boston Marathon" else (
            f'<b>{n}</b><span>Boston finish{"es" if n != 1 else ""}</span>')
        table += (f'<div class="bq">{count}<b>{clock(sec)}</b>'
                  f'<span>{"best Boston" if not count else "best"}, {y}</span></div>')

    types = ""
    if d["types"] and lv["types"]:
        shown = d["types"][:lv["types"]]
        more = len(d["types"]) - len(shown)
        chips = "".join(f'<span class="chip">{esc(x)}</span>' for x in shown)
        if more:
            chips += f'<span class="chip more">and {more} more</span>'
        types = f'<div class="chips"><span class="ck">Also</span>{chips}</div>'

    # highlights as bullets (the owner, 2026-11-30: "bullet point highlights with style"): the biography's best lines,
    # or the story's own sentences when the biography gives none, under the story's title
    story = ""
    bl = bullets_of(d)
    if bl and lv["lines"]:
        story = (f'<div class="story">{"<h4>Highlights</h4>" if lv["title"] else ""}<ul>'
                 + "".join(f"<li>{esc(x)}</li>" for x in bl[:lv["lines"]]) + "</ul></div>")

    mp = maine_svg(d["town"], "#B5452A") if lv["map"] else ""
    sources = list(d["sources"])
    if a["from_logo"] and sig:
        sources.append("race logo")
    return f"""<section class="card back">
  <div class="bframe">
    <header><div class="hcol"><div class="bname">{esc(c["name"])}</div>
      <div class="bsub">Class of {esc(c.get("class_year"))}{(" · " + esc(d["hometown"])) if d["hometown"] else ""}</div></div>
      {mp}<div class="lanes"></div></header>
    <div class="body" id="body">
      {head}
      <div class="tiles n{len(tiles)}">{"".join(tiles)}</div>
      {sig_html}
      {story}
      {table}
      {types}
    </div>
    <footer>Sources: {esc(", ".join(sources))}.</footer>
  </div>
</section>"""


def css(a: dict) -> str:
    return f"""
@page {{ size: 11in 8.5in; margin: 0 }}
* {{ box-sizing: border-box; margin: 0; padding: 0 }}
html, body {{ width: 11in; height: 8.5in; background: #fff; -webkit-print-color-adjust: exact; print-color-adjust: exact }}
body {{ font-family: "Segoe UI", Arial, sans-serif; font-weight: 600; color: {INK}; position: relative; overflow: hidden }}
.sheet {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: .5in }}
.slot {{ position: relative; width: 5in; height: 7in }}
.cut {{ position: absolute; background: #9A9A9A }}
.cut.h {{ width: .22in; height: .5pt }} .cut.v {{ width: .5pt; height: .22in }}
.card {{ position: absolute; inset: 0; overflow: hidden; border-radius: .14in }}

/* front: a border in the signature race's logo colour, a sand keyline, the photo filling most of the card */
.front {{ background: {a["main"]};
  background-image: repeating-linear-gradient(135deg, rgba(255,255,255,.16) 0 2px, transparent 2px 7px) }}
.frame {{ position: absolute; inset: .17in; border-radius: .08in; background: {a["band_dk"]};
  box-shadow: 0 0 0 3px {a["band_dk"]}, 0 0 0 5px {SAND_LT}; display: flex; flex-direction: column; overflow: hidden }}
.art {{ position: relative; flex: 1 1 auto; overflow: hidden; background: {SLATE_DK} }}
.photo {{ position: absolute; inset: 0; background-size: cover; background-position: center 22% }}
.art::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 26%;
  background: linear-gradient(transparent, rgba(0,0,0,.45)) }}
.tab {{ position: absolute; left: 0; top: .18in; z-index: 2; background: {EVERGREEN_DK}; color: #fff;
  font: 800 14pt/1.1 Rockwell, Georgia, serif; letter-spacing: .02em; padding: .07in .16in .07in .14in;
  border-radius: 0 .2in .2in 0; box-shadow: 0 2px 0 {SAND_LT}, 0 6px 12px rgba(0,0,0,.45) }}
.tab.at-tr {{ left: auto; right: 0; border-radius: .2in 0 0 .2in; text-align: right; padding: .07in .14in .07in .16in }}
.tab.at-bl {{ top: auto; bottom: .18in }}
.tab.at-br {{ top: auto; bottom: .18in; left: auto; right: 0; border-radius: .2in 0 0 .2in; text-align: right; padding: .07in .14in .07in .16in }}
.medal.at-tl {{ right: auto; left: .14in }}
.medal.at-bl {{ right: auto; left: .14in; top: auto; bottom: .14in }}
.medal.at-br {{ top: auto; bottom: .14in }}
.emblem.at-tr {{ bottom: auto; top: .1in }}
.emblem.at-tl {{ bottom: auto; top: .1in; right: auto; left: .12in }}
.emblem.at-bl {{ right: auto; left: .12in }}
.medal {{ position: absolute; right: .14in; top: .1in; z-index: 2; width: 1.26in; height: 1.26in; border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, rgba(255,255,255,.28), transparent 55%), {a["medal"]};
  border: 4px solid {SAND}; box-shadow: 0 0 0 2px {INK}, inset 0 0 0 5px rgba(255,255,255,.16), inset 0 0 0 6.5px rgba(0,0,0,.25), 0 8px 16px rgba(0,0,0,.5);
  display: flex; flex-direction: column; align-items: center; justify-content: center; color: #fff }}
.medal span {{ font: 800 13pt/1 "Segoe UI", Arial, sans-serif; letter-spacing: .02em }}
.medal b {{ font: 800 24pt/1 Rockwell, Georgia, serif; margin-top: 3px }}
.emblem {{ position: absolute; right: .12in; bottom: .1in; z-index: 2; display: flex; flex-direction: column; align-items: center;
  filter: drop-shadow(0 6px 8px rgba(0,0,0,.6)) }}
.emblem b {{ margin-top: -.05in; font: 800 14pt/1 Rockwell, Georgia, serif; color: {INK}; background: {SAND_LT};
  border: 2px solid {a["main"]}; padding: .04in .1in; border-radius: 1in }}
.banner {{ position: relative; flex: 0 0 auto; padding: .2in .2in .16in; color: {a["ink2"]};
  background: linear-gradient(180deg, {a["band"]} 0%, {a["band_dk"] if a["ink"] == "#FFFFFF" else a["band"]} 100%);
  border-top: 4px solid {a["second"]} }}
.tape {{ position: absolute; left: 0; right: 0; top: -4px; height: 4px;
  background: repeating-linear-gradient(90deg, {a["second"]} 0 .3in, #fff 0 .6in) }}
.name {{ font: 800 34pt/1.02 Rockwell, Georgia, serif; color: {a["ink"]} }}
.home {{ font: 700 16pt/1.2 "Segoe UI", Arial, sans-serif; color: {a["ink2"]}; margin-top: .05in }}
.crests {{ display: flex; flex-wrap: wrap; gap: .06in .14in; margin-top: .1in }}
.crests:empty {{ display: none }}
.crest {{ display: inline-flex; align-items: center; gap: .05in; font: 800 14pt/1 "Segoe UI", Arial, sans-serif; color: {a["ink"]} }}
.crest svg {{ filter: drop-shadow(0 2px 2px rgba(0,0,0,.45)) }}

/* no photo: a race bib */
.bibwrap {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  background: repeating-linear-gradient(90deg, {SLATE} 0 .62in, {SLATE_DK} .62in .66in) }}
.bib {{ position: absolute; left: 7%; right: 7%; top: 1.35in; bottom: 1.3in; overflow: hidden; background: #FBF8F2; border-radius: .1in;
  box-shadow: 0 10px 24px rgba(0,0,0,.55); display: flex; flex-direction: column; align-items: center;
  justify-content: center; gap: .08in; padding: .2in .16in .18in; text-align: center; transform: rotate(-2deg);
  border-top: .2in solid {deep(a["main"])} }}
.pin {{ position: absolute; width: .13in; height: .13in; border-radius: 50%; background: #A9B0B6; box-shadow: inset 0 0 0 2px #6C757D }}
.pin.a {{ left: .1in; top: .1in }} .pin.b {{ right: .1in; top: .1in }} .pin.c {{ left: .1in; bottom: .1in }} .pin.d {{ right: .1in; bottom: .1in }}
.bibtop {{ font: 800 14pt/1.1 "Segoe UI", Arial, sans-serif; color: #fff; background: {deep(a["main"])}; padding: .06in .14in; border-radius: .05in }}
.bibnum {{ font: 800 46pt/1 Rockwell, Georgia, serif; color: {deep(a["main"])}; letter-spacing: -.01em }}
.bibname {{ font: 800 21pt/1.05 Rockwell, Georgia, serif; color: {INK} }}
.bibfoot {{ font: 700 14pt/1 "Segoe UI", Arial, sans-serif; color: {SLATE} }}

/* back: card stock, a header in the race colour with track lanes, the stats */
.back {{ background: {a["main"]} }}
.bframe {{ position: absolute; inset: .13in; border-radius: .08in; background: {SAND_LT}; border: 3px solid {a["band_dk"]};
  display: flex; flex-direction: column; overflow: hidden }}
.back header {{ position: relative; background: {a["band"]}; color: {a["ink"]}; padding: .1in .14in .18in .16in;
  display: flex; align-items: center; gap: .1in }}
.hcol {{ flex: 1 1 auto; min-width: 0 }}
.back header .mainemap {{ flex: 0 0 auto; width: .62in; height: auto; filter: drop-shadow(0 2px 3px rgba(0,0,0,.35)) }}
.bname {{ font: 800 26pt/1.05 Rockwell, Georgia, serif }}
.bsub {{ font: 700 14pt/1.25 "Segoe UI", Arial, sans-serif; color: {a["ink2"]}; margin-top: .03in }}
.lanes {{ position: absolute; left: 0; right: 0; bottom: 0; height: .1in;
  background: repeating-linear-gradient(180deg, {a["second"]} 0 .03in, {SAND_LT} .03in .05in) }}
.body {{ flex: 1 1 auto; min-height: 0; overflow: hidden; padding: .08in .13in .07in; display: flex; flex-direction: column; gap: .075in;
  justify-content: space-between }}
.headline {{ font: 700 14pt/1.22 "Segoe UI", Arial, sans-serif; font-style: italic; color: {EVERGREEN_DK};
  border-left: .08in solid {a["main"]}; padding: .02in 0 .02in .1in }}
.tiles {{ display: flex; gap: .05in }} .tiles > .tile {{ flex: 1 1 auto }}
.tiles.n6 {{ display: grid }}
.tiles.n0 {{ display: none }} .tiles.n1 {{ grid-template-columns: 1fr }} .tiles.n2 {{ grid-template-columns: 1fr 1fr }}
.tiles.n3, .tiles.n6 {{ grid-template-columns: repeat(3, 1fr) }}
.tile {{ background: #fff; border: 2px solid {SLATE}; border-left: .08in solid {a["band"]}; border-radius: .06in;
  padding: .03in .06in .04in .06in; display: flex; flex-direction: column; align-items: center; text-align: center; justify-content: center }}
.tile b {{ font: 700 25pt/1 Bahnschrift, "Arial Narrow", sans-serif; font-stretch: condensed; color: {EVERGREEN_DK} }}
.tile span {{ font: 700 14pt/1.05 "Segoe UI", Arial, sans-serif; color: {SLATE_DK} }}
.place {{ display: flex; gap: .1in; align-items: stretch }}
.mainemap {{ flex: 0 0 auto; width: 1.0in; height: auto; align-self: center }}
.pcol {{ flex: 1 1 auto; display: flex; flex-direction: column; gap: .05in; min-width: 0 }}
.sig {{ background: #fff; border: 2px solid {a["band"]}; border-radius: .06in; padding: .04in .1in; display: flex;
  align-items: center; justify-content: center; gap: .1in }}
.sig .k {{ display: block; font: 700 14pt/1.1 "Segoe UI", Arial, sans-serif; color: {SLATE_DK} }}
.sig b {{ display: block; font: 800 15pt/1.15 Rockwell, Georgia, serif; color: {INK} }}
.sig em {{ font: 700 34pt/1 Bahnschrift, "Arial Narrow", sans-serif; font-stretch: condensed; font-style: normal; color: {EVERGREEN_DK} }}
.bq {{ background: {SLATE}; color: #fff; border-radius: .06in; padding: .04in .1in; display: flex; align-items: center;
  justify-content: center; gap: .07in }}
.bq b {{ font: 700 26pt/1 Bahnschrift, "Arial Narrow", sans-serif; font-stretch: condensed; color: #fff }}
.bq span {{ font: 700 14pt/1.05 "Segoe UI", Arial, sans-serif; color: {SAND}; margin-right: .08in }}
.sec {{ display: flex; align-items: baseline; gap: .1in; white-space: nowrap; border-bottom: 2px solid {EVERGREEN}; padding-bottom: .02in }}
.sec h3 {{ font: 800 15pt/1 Rockwell, Georgia, serif; color: {EVERGREEN_DK}; text-transform: uppercase; letter-spacing: .05em }}
.sec span {{ font: 700 14pt/1 "Segoe UI", Arial, sans-serif; color: {SLATE} }}
table.bests {{ width: 100%; border-collapse: collapse; font: 700 14pt/1.2 "Segoe UI", Arial, sans-serif }}
.bests td {{ padding: .015in .04in; border-bottom: 1px solid {SAND_DK}; white-space: nowrap }}
.bests tr:nth-child(odd) td {{ background: rgba(221,196,165,.45) }}
.bests tr.bos td {{ background: {SLATE}; color: #fff }} .bests tr.bos td.t {{ color: #fff }} .bests tr.bos td.w {{ color: {SAND} }}
.bests td.t {{ font: 800 15pt/1.2 Consolas, "Courier New", monospace; color: {EVERGREEN_DK}; text-align: right }}
.bests td.w {{ color: {SLATE}; white-space: normal; width: 100% }}
.chips {{ display: flex; flex-wrap: wrap; gap: .05in; align-items: center }}
.chips .ck {{ font: 800 14pt/1 Rockwell, Georgia, serif; color: {EVERGREEN_DK}; text-transform: uppercase; letter-spacing: .05em }}
.chip {{ font: 800 14pt/1 "Segoe UI", Arial, sans-serif; color: #fff; background: {EVERGREEN}; border-radius: 1in;
  padding: .05in .12in; box-shadow: inset 0 1px 0 rgba(255,255,255,.3) }}
.chip.more {{ background: {SLATE} }}
.story {{ background: #fff; border-left: .08in solid {a["main"]}; border-radius: .06in; padding: .06in .12in }}
.story h4 {{ font: 800 15pt/1.15 Rockwell, Georgia, serif; color: {EVERGREEN_DK}; padding-left: .3in }}
.story ul {{ list-style: none; margin: .04in 0 0; padding: 0 }}
.story li {{ position: relative; font: 600 13.5pt/1.2 "Segoe UI", Arial, sans-serif; padding: .04in 0 .04in .3in;
  border-top: 1px solid {SAND} }}
.story li:first-child {{ border-top: 0 }}
.story li::before {{ content: ""; position: absolute; left: .07in; top: calc(.04in + .6em - .06in); width: .12in; height: .12in;
  background: {a["main"]}; transform: rotate(45deg); box-shadow: 0 0 0 2px #fff, 0 0 0 3.5px {a["main"]} }}
.back footer {{text-align: center;  flex: 0 0 auto; padding: .05in .16in .08in; font: 600 14pt/1.15 "Segoe UI", Arial, sans-serif; color: {SLATE};
  border-top: 2px solid {SAND} }}
"""


def cut_marks() -> str:
    """Light corner marks just outside each card edge (they never touch the card)."""
    out = []
    off, ln = 0.06, 0.22
    for x0, y0 in ((0, 0), (5, 0), (0, 7), (5, 7)):
        hx = x0 + (off if x0 else -off - ln)
        vy = y0 + (off if y0 else -off - ln)
        out.append(f'<i class="cut h" style="left:{hx}in;top:{y0}in"></i>')
        out.append(f'<i class="cut v" style="left:{x0}in;top:{vy}in"></i>')
    return "".join(out)


PLACE_JS = """
/* Keep the tab, the Class-of medal and the emblem off the faces in the photo: every way of giving the three a
   corner each is scored by how much face it covers, at three photo heights; the least covering wins, and a tie
   keeps the usual corners (tab top left, medal top right, emblem bottom right). */
(function () {
  const ph = document.querySelector('.front .photo'); if (!ph || !ph.dataset.faces) return;
  const art = ph.parentElement, A = art.getBoundingClientRect();
  const img = new Image();
  img.onload = () => {
    const faces = ph.dataset.faces.split(';').map(f => f.split(',').map(Number));
    const els = ['tab', 'medal', 'emblem'].map(c => art.querySelector('.' + c)).filter(Boolean);
    const corners = ['tl', 'tr', 'bl', 'br'], usual = { tab: 'tl', medal: 'tr', emblem: 'br' };
    const kind = e => ['tab', 'medal', 'emblem'].find(c => e.classList.contains(c));
    const set = (e, c) => { corners.forEach(k => e.classList.remove('at-' + k)); if (c !== usual[kind(e)]) e.classList.add('at-' + c); };
    const box = {};
    els.forEach(e => { box[kind(e)] = {}; corners.forEach(c => { set(e, c); const r = e.getBoundingClientRect();
      box[kind(e)][c] = [r.left - A.left, r.top - A.top, r.width, r.height]; }); });
    const s = Math.max(A.width / img.naturalWidth, A.height / img.naturalHeight), dw = img.naturalWidth * s, dh = img.naturalHeight * s;
    const faceBoxes = py => faces.map(([x, y, w, h]) => {           /* a head is wider and taller than its face */
      const gx = w * dw * 0.35, gt = h * dh * 0.45, gb = h * dh * 0.3;
      return [(A.width - dw) * 0.5 + x * dw - gx, (A.height - dh) * py + y * dh - gt, w * dw + 2 * gx, h * dh + gt + gb]; });
    const over = (a, b) => Math.max(0, Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]));
    const perms = []; (function go(i, used, cur) { if (i === els.length) return perms.push(cur.slice());
      corners.forEach(c => { if (!used.includes(c)) go(i + 1, used.concat(c), cur.concat(c)); }); })(0, [], []);
    let best = null;
    for (const py of [0.22, 0.08, 0.4, 0]) { const fb = faceBoxes(py);
      for (const pm of perms) {
        let cover = 0, moved = 0;
        pm.forEach((c, i) => { const k = kind(els[i]); fb.forEach(f => cover += over(box[k][c], f)); moved += c !== usual[k]; });
        /* a face cut off by the frame is as bad as a face under a badge */
        fb.forEach(f => { const vis = over(f, [0, 0, A.width, A.height]); cover += f[2] * f[3] - vis; });
        const score = cover * 1000 + moved * 10 + (py !== 0.22);
        if (!best || score < best.score) best = { score, pm, py };
      } }
    best.pm.forEach((c, i) => set(els[i], c));
    ph.style.backgroundPosition = 'center ' + (best.py * 100) + '%';
    document.body.dataset.placed = best.pm.join(',') + ' y' + best.py;
  };
  img.src = ph.style.backgroundImage.slice(5, -2);
})();
"""


def page_html(d: dict, lv: dict) -> str:
    marks = cut_marks()
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{esc(d["card"]["name"])}, trading card, Maine Running Hall of Fame</title><style>{css(d["acc"])}</style></head>
<body><div class="sheet">
<div class="slot">{front_html(d, lv["crests"])}{marks}</div>
<div class="slot">{back_html(d, lv)}{marks}</div>
</div><script>{PLACE_JS}</script></body></html>"""


def short_points(text: str) -> list[str]:
    """One sentence as bullet-length points: split at semicolons, and a long clause keeps its main part (up to the
    first comma) when that part can stand alone. No word is rewritten; a point is always the biography's own words."""
    out = []
    for part in re.split(r";\s+", text.strip()):
        part = part.strip().rstrip(".")
        if len(part) > 72:
            head = part.split(", ")[0]
            if len(head) >= 24:
                part = head
        if part:
            out.append(part[0].upper() + part[1:])
    return out


def bullets_of(d: dict) -> list[str]:
    """The back's bullets: the story's title first, then the biography's best lines as short points (the story's own
    sentences when the biography gives none). Nothing repeats the headline above them."""
    out = []
    if d["story"] and d["story"].get("title"):
        out.append(d["story"]["title"])
    for line in (d["highlight"] or d["lines"] or []):
        out += short_points(line)
    seen, keep = {re.sub(r"\W+", "", (d.get("headline") or "").lower())[:40]}, []
    for b in out:
        k = re.sub(r"\W+", "", b.lower())[:40]
        if k and k not in seen:
            seen.add(k)
            keep.append(b)
    return keep


def levels(d: dict):
    """From the fullest back to the leanest; the first that fits is printed. The runner types go first, then
    lifetime bests down to two, then the second story sentence; the headline, numbers, signature race, map, story
    and Boston stay."""
    has_story = bool(d["story"] and d["lines"])
    base = {"lines": max(1, min(5, len(bullets_of(d)))), "bests": 5, "types": 6, "extra": not has_story,
            "headline": True, "map": True, "tiles": 4 if has_story else 6, "crests": 3, "title": True}
    # the bullets outlast the lifetime bests: the bests are on the certificate and the race plate too
    steps = [{}, {"types": 4}, {"types": 3}, {"bests": 4}, {"types": 2}, {"bests": 3}, {"types": 0}, {"tiles": 4},
             {"bests": 2}, {"lines": 4}, {"bests": 1}, {"bests": 0}, {"lines": 3}, {"lines": 2}, {"title": False},
             {"lines": 1}, {"lines": 0}, {"headline": False}]
    lv = dict(base)
    for st in steps:
        lv.update(st)
        lv["lines"] = min(lv["lines"], base["lines"])
        yield dict(lv)


def build(pid: int) -> dict:
    d = gather(pid)
    OUT.mkdir(parents=True, exist_ok=True)
    html_path, pdf_path, png_path = OUT / f"{pid}.html", OUT / f"{pid}.pdf", OUT / f"{pid}.png"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1056, "height": 816}, device_scale_factor=2)
        chosen = None
        for lv in levels(d):
            html_path.write_text(page_html(d, lv), encoding="utf-8")
            pg.goto(html_path.as_uri())
            pg.wait_for_timeout(120)
            fit = pg.evaluate("""() => {
              const b = document.getElementById('body');
              const kids = [...b.children].filter(k => k.getBoundingClientRect().height > 0);
              const last = kids[kids.length - 1];
              const back = b.scrollHeight > b.clientHeight + 1 ||
                (last && last.getBoundingClientRect().bottom > b.getBoundingClientRect().bottom + 1);
              const ban = document.querySelector('.banner').getBoundingClientRect().height;
              const card = document.querySelector('.front').getBoundingClientRect().height;
              return {back, banner_share: ban / card};
            }""")
            if not fit["back"] and fit["banner_share"] < 0.4:
                chosen = lv
                break
        chosen = chosen or lv
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(png_path))
        pg.emulate_media(media="print")
        pg.pdf(path=str(pdf_path), format="Letter", landscape=True, print_background=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        b.close()
    return {"pid": pid, "name": d["card"]["name"], "level": chosen, "photo": bool(d["photo"]),
            "signature_race": d["sig"], "colours": d["acc"], "emblem": (d["emblem"] or {}).get("name"),
            "headline": d["headline"], "html": str(html_path), "pdf": str(pdf_path), "png": str(png_path)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pid", type=int, default=157, help="the inductee's page_id (Bob Payne is 157)")
    a = ap.parse_args(argv)
    print(json.dumps(build(a.pid), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
