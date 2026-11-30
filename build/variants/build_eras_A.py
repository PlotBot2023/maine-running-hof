"""Builder for the Eras view, design variant A, "Era plates".

Reads data/cards.json, data/eras.json and data/variants/bob_times.json and writes build/variants/eras_A.html, one
self-contained page (inline CSS and JS, photos from the Hall's site at ?w=1200 or copied into build/variants/assets).

Every size is written at the 1366 x 768 design and grows with the window height (v()), so 1920 x 1080 is the same
picture 1.4 times larger and nothing scrolls. Run: python -X utf8 build/variants/build_eras_A.py
"""
from __future__ import annotations

import re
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


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "variants"
ASSETS = OUT / "assets"


def v(px: float) -> str:
    """A size at the 768 px tall design that grows with the window height, never below its 768 value."""
    return f"max({px}px,{px / 7.68:.3f}vh)"


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def clock(sec: float) -> str:
    sec = int(round(sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ── the two value scales (hard rules) ─────────────────────────────────────────────────────────────────────────────
HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
TEND = ["#00BFB2", "#22D3EE", "#67E8F9", "#A5F3FC", "#BFC5D2", "#FBCFE8", "#F9A8D4", "#F57DBF", "#F5559C"]
CUTS = [0.25, 0.75, 1.25, 2.0]


def step(z: float) -> int:
    """Index 0..8 into a nine-step scale: 4 is the middle; steps at |z| 0.25, 0.75, 1.25, 2.0."""
    a = abs(z)
    k = sum(1 for c in CUTS if a >= c)
    return 4 + k if z >= 0 else 4 - k


def heat(z: float) -> str:
    return HEAT[step(z)]


def tend(z: float) -> str:
    return TEND[step(z)]


# ── badge crests: Maine metals, identity only ─────────────────────────────────────────────────────────────────────
SHAPES = {
    "shield": [[8, 8], [50, 1], [92, 8], [92, 54], [80, 82], [50, 108], [20, 82], [8, 54]],
    "hex": [[50, 1], [96, 28], [96, 82], [50, 109], [4, 82], [4, 28]],
    "gem": [[30, 2], [70, 2], [97, 28], [97, 72], [70, 108], [30, 108], [3, 72], [3, 28]],
}
CENTER = {"shield": [50, 50], "hex": [50, 55], "gem": [50, 55]}
W = "#F5F1EA"
GLYPH = {
    "lighthouse": f'<path d="M43 30h14l4 44H39z" fill="{W}"/><path d="M41 22h18v8H41z" fill="{W}"/>'
                  f'<path d="M46 14h8v8h-8z" fill="#F7EC94"/><path d="M30 18l12 4M70 18l-12 4" stroke="{W}" stroke-width="3"/>'
                  f'<path d="M40 44h20M39 58h22" stroke="#1F3D2E" stroke-width="4"/><path d="M30 76h40" stroke="{W}" stroke-width="5"/>',
    "medal": f'<path d="M38 14l12 22 12-22" fill="none" stroke="{W}" stroke-width="6" stroke-linejoin="round"/>'
             f'<circle cx="50" cy="54" r="17" fill="{W}"/><circle cx="50" cy="54" r="10" fill="none" stroke="#1F3D2E" stroke-width="3"/>',
    "flame": f'<path d="M50 14c10 14 18 22 18 36a18 18 0 0 1-36 0c0-10 6-14 8-22 4 6 6 10 10 12 2-8 0-16 0-26z" fill="{W}"/>'
             f'<path d="M46 74h8v12h-8z" fill="{W}"/>',
    "star": f'<polygon points="50,14 59,40 86,40 64,56 72,82 50,66 28,82 36,56 14,40 41,40" fill="{W}"/>',
    "pine": f'<polygon points="50,12 66,36 58,36 72,56 60,56 76,76 24,76 40,56 28,56 42,36 34,36" fill="{W}"/>'
            f'<path d="M45 76h10v12H45z" fill="{W}"/>',
    "stars": f'<polygon points="34,30 38,42 50,42 40,49 44,61 34,54 24,61 28,49 18,42 30,42" fill="{W}"/>'
             f'<polygon points="66,30 70,42 82,42 72,49 76,61 66,54 56,61 60,49 50,42 62,42" fill="{W}"/>'
             f'<path d="M24 72h52" stroke="{W}" stroke-width="5"/>',
    "watch": f'<circle cx="50" cy="56" r="24" fill="none" stroke="{W}" stroke-width="6"/><path d="M44 22h12v8H44z" fill="{W}"/>'
             f'<path d="M50 56V40M50 56l10 6" stroke="{W}" stroke-width="5" stroke-linecap="round"/>',
    "flag": f'<path d="M32 16v70" stroke="{W}" stroke-width="5"/><path d="M34 18h36v26H34z" fill="{W}"/>'
            f'<path d="M34 18h9v9h-9zM52 18h9v9h-9zM43 27h9v9h-9zM61 27h9v9h-9zM34 36h9v8h-9zM52 36h9v8h-9z" fill="#1F3D2E"/>',
    "peak": f'<path d="M14 78L38 34l10 16 10-22 28 50z" fill="{W}"/><path d="M33 43l5-9 5 8" fill="#1F3D2E"/>',
    "bib": f'<rect x="22" y="26" width="56" height="46" rx="6" fill="{W}"/><circle cx="30" cy="34" r="3" fill="#1F3D2E"/>'
           f'<circle cx="70" cy="34" r="3" fill="#1F3D2E"/><circle cx="30" cy="64" r="3" fill="#1F3D2E"/>'
           f'<circle cx="70" cy="64" r="3" fill="#1F3D2E"/><path d="M38 49h24" stroke="#1F3D2E" stroke-width="6"/>',
}
# badge name -> (shape, hue, glyph, top tier)
CREST = {
    "Founder": ("gem", "#D8B25A", "lighthouse", True),
    "Olympian": ("gem", "#D8B25A", "medal", True),
    "Olympic Torchbearer": ("gem", "#D8B25A", "flame", True),
    "National Champion": ("shield", "#C9B08A", "star", False),
    "Record Setter": ("hex", "#DDC4A5", "watch", False),
    "All-American": ("shield", "#4A7891", "stars", False),
    "New England Champion": ("shield", "#4A7891", "pine", False),
    "State Champion": ("shield", "#2384BD", "pine", False),
    "Course Record": ("hex", "#8B949C", "flag", False),
    "Another Hall of Fame": ("gem", "#C9B08A", "peak", False),
    "Chair": ("gem", "#8B949C", "bib", False),
    "Board": ("gem", "#5B636B", "bib", False),
}
ORDER = list(CREST)


def _pts(p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def _inner(p, c, k):
    return [[c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k] for x, y in p]


def crest(name: str) -> str:
    shape, hue, glyph, top = CREST[name]
    poly, c = SHAPES[shape], CENTER[shape]
    inn = _inner(poly, c, 0.8)
    out = [f'<span class="crest{" holo" if top else ""}" role="img" aria-label="{esc(name)} badge" title="{esc(name)}">'
           f'<svg viewBox="-8 -8 116 126" aria-hidden="true">'
           f'<polygon points="{_pts(poly)}" fill="none" stroke="{hue}" stroke-width="6" opacity=".55" class="cglow"/>']
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        mx, my = (p[0] + q[0]) / 2 - c[0], (p[1] + q[1]) / 2 - c[1]
        ln = math.hypot(mx, my) or 1
        t = ((mx / ln) * -0.55 + (my / ln) * -0.83 + 1) / 2
        quad = [p, q, inn[(i + 1) % n], inn[i]]
        out.append(f'<polygon points="{_pts(quad)}" style="fill:color-mix(in srgb,{hue} {int(30 + 60 * t)}%,#0B1110)"/>')
    out.append(f'<polygon points="{_pts(inn)}" fill="#13201B"/>'
               f'<polygon points="{_pts(_inner(inn, c, 0.6))}" style="fill:color-mix(in srgb,{hue} 40%,#13201B)" class="cbloom"/>'
               f'<polygon points="{_pts(poly)}" fill="none" style="stroke:color-mix(in srgb,{hue} 70%,#FFFFFF)" stroke-width="2.5" stroke-linejoin="round"/>'
               f'<g transform="translate({c[0] - 50 * 0.78:.1f},{c[1] - 52 * 0.78:.1f}) scale(.78)">{GLYPH[glyph]}</g></svg>'
               + ('<span class="holo-sweep" aria-hidden="true"></span>' if top else "") + "</span>")
    return "".join(out)


def top_badge(card: dict) -> str | None:
    names = [b["name"] for b in card.get("badges") or [] if b["name"] in CREST]
    return min(names, key=ORDER.index) if names else None


# ── data ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def photo_src(card: dict) -> str | None:
    ph = card.get("photos") or []
    if not ph:
        return None
    url = ph[0]["url"]
    if url.startswith("http"):
        return url + ("&" if "?" in url else "?") + "w=1200"
    src = ROOT / "data" / url
    if src.exists():
        ASSETS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, ASSETS / src.name)
        return f"assets/{src.name}"
    return None


def initials(name: str) -> str:
    words = [w for w in name.replace('"', " ").replace("(", " ").replace(")", " ").split() if w[:1].isalpha()]
    if not words:
        return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()


def fame(card: dict) -> int:
    return len(card.get("award_items") or []) + 2 * len(card.get("badges") or [])


def load() -> dict:
    cards_doc = json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))
    eras_doc = json.loads((ROOT / "data" / "eras.json").read_text(encoding="utf-8"))
    bob = json.loads((ROOT / "data" / "variants" / "bob_times.json").read_text(encoding="utf-8"))
    s = eras_doc["series"]
    years = s["year"]
    res_years = [(y, i) for i, y in enumerate(years) if s["finishers"][i] is not None]
    yr = {}
    for y, i in res_years:
        yr[y] = {k: s[k][i] for k in ("finishers", "races", "women_share", "median_5K", "median_10K", "median_age")}
    shares = [yr[y]["women_share"] for y in yr]
    sh_mu, sh_sd = statistics.mean(shares), statistics.pstdev(shares)
    classes = {}
    cards = cards_doc["cards"]
    for c in cards:
        classes.setdefault(c["class_year"], []).append(c)
    sizes = [len(v) for v in classes.values()]
    cl_mu, cl_sd = statistics.mean(sizes), statistics.pstdev(sizes)
    for c in cards:
        c["_src"] = photo_src(c)
        c["_faces"] = faces_attr(c["photos"][0]["url"]) if c.get("photos") else ""
    return dict(cards=cards, eras=eras_doc["eras"], yr=yr, sh=(sh_mu, sh_sd), classes=classes, cl=(cl_mu, cl_sd),
                bob=bob, version=eras_doc.get("version", ""), cards_version=cards_doc.get("version", ""))


def vol_finishes(card: dict, lo: int, hi: int) -> int:
    return sum(1 for r in card["results"] if r.get("source") == "results volume" and r.get("plausible")
               and r.get("year") and lo <= r["year"] <= hi)


def bob_span(bob: dict, lo: int, hi: int) -> dict:
    rows = [r for r in bob["volume_finishes"] if r.get("year") and lo <= r["year"] <= hi]
    ok = [r for r in rows if r.get("plausible") and r.get("z_vs_field") is not None]
    held = len(rows) - len(ok)
    top = sorted(ok, key=lambda r: -r["z_vs_field"])[:3]
    ag = [r for r in ok if r.get("age_group_place")]
    best_ag = min(ag, key=lambda r: (r["age_group_place"], -r["age_group_field"])) if ag else None
    return dict(n=len(ok), held=held, top=top, best_ag=best_ag)


# ── page parts ───────────────────────────────────────────────────────────────────────────────────────────────────
def capsule(label: str, sub: str, value: str, cls: str = "", title: str = "") -> str:
    t = f' title="{esc(title)}"' if title else ""
    b = f'<span class="cap-b">{esc(sub)}</span>' if sub else ""
    return (f'<div class="cap {cls}"{t}><div class="cap-l"><span class="cap-a">{esc(label)}</span>{b}</div>'
            f'<div class="cap-n">{esc(value)}</div></div>')


def race_clock(value: str, label: str) -> str:
    ghost = "".join("8" if ch.isdigit() else ch for ch in value)
    return (f'<div class="clock" title="{esc(label)}"><span class="clock-l"><svg class="watch" viewBox="0 0 40 44" aria-hidden="true">'
            '<circle cx="20" cy="25" r="15" fill="none" stroke="currentColor" stroke-width="4"/>'
            '<path d="M15 3h10v5H15zM20 25V15M32 10l3-3" stroke="currentColor" stroke-width="4" fill="none" stroke-linecap="round"/></svg>'
            f'{esc(label)}</span><span class="clock-d"><span class="clock-g" aria-hidden="true">{esc(ghost)}</span>'
            f'<span class="clock-v">{esc(value)}</span></span></div>')


def face(card: dict, big: bool = False) -> str:
    nm = esc(card["name"])
    if card["_src"]:
        inner = f'<img src="{esc(card["_src"])}" data-faces="{card.get("_faces", "")}" alt="" loading="eager" decoding="async">'
    else:
        # no photo: a name tag with the surname (the owner, 2026-11-29: "names not initials"); the full name on hover
        surname = re.split(r"\s+(?:and|&)\s+", card["name"])[0].replace('"', "").split()[-1]
        return f'<span class="face tag{" big" if big else ""}" role="img" aria-label="{nm}" title="{nm}"><span class="tg">{esc(surname)}</span></span>'
    return f'<span class="face{" big" if big else ""}" role="img" aria-label="{nm}" title="{nm}">{inner}</span>'


def spark(points: list[tuple[int, float]], hue: str, gid: str) -> str:
    """A filled sparkline on a 0..100 x 0..40 box; labels are drawn in HTML beside it."""
    if len(points) < 2:
        return ""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1, ymax = min(xs), max(xs), max(ys) * 1.08
    def X(x):
        return (x - x0) / (x1 - x0) * 100
    def Y(y):
        return 40 - y / ymax * 38
    line = " ".join(f"{X(x):.2f},{Y(y):.2f}" for x, y in points)
    area = f"0,40 {line} 100,40"
    return (f'<svg class="spark" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">'
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{hue}" stop-opacity=".95"/>'
            f'<stop offset="1" stop-color="{hue}" stop-opacity=".18"/></linearGradient></defs>'
            f'<polygon class="draw" points="{area}" fill="url(#{gid})"/>'
            f'<polyline class="draw" points="{line}" fill="none" stroke="#F5F1EA" stroke-width="2.2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>')


def bars(rows: list[dict], fmt, title: str, gid: str) -> str:
    """Bars drawn in HTML (labels stay crisp): rows = [{lab, val, fill, note, sub}]."""
    mx = max(r["val"] for r in rows) or 1
    cols = []
    for r in rows:
        h = max(2.0, r["val"] / mx * 100)
        note = f' title="{esc(r["note"])}"' if r.get("note") else ""
        sub = f'<span class="bar-sub" style="background:{r["subfill"]}">{esc(r["sub"])}</span>' if r.get("sub") else ""
        cols.append(f'<div class="bar-col"{note}><span class="bar-v">{esc(fmt(r["val"]))}</span>'
                    f'<span class="bar-track"><span class="bar draw-up{" part" if r.get("part") else ""}" style="height:{h:.1f}%;background:{r["fill"]}"></span></span>'
                    f'<span class="bar-y">{esc(r["lab"])}</span>{sub}</div>')
    return f'<div class="bars" role="img" aria-label="{esc(title)}">{"".join(cols)}</div>'


def table(head: list[str], rows: list[list[str]], caption: str) -> str:
    th = "".join(f"<th scope=\"col\">{esc(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="twin"><caption>{esc(caption)}</caption><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def tile(card: dict, chip: str) -> str:
    nm = card["name"]
    b = top_badge(card)
    cr = crest(b) if b else ""
    photo = (f'<div class="t-photo"><img src="{esc(card["_src"])}" data-faces="{card.get("_faces", "")}" alt="" loading="eager" decoding="async">{cr}</div>' if card["_src"] else
             f'<div class="t-photo t-type"><div class="bib-big"><span class="pin p1"></span><span class="pin p2"></span>'
             f'<span class="pin p3"></span><span class="pin p4"></span><span class="bb-ini">{esc(initials(nm))}</span>'
             f'<span class="bb-yr">{card["class_year"]}</span></div>{cr}</div>')
    return (f'<article class="tile" title="{esc(nm)}">{photo}<div class="t-band"><h4 class="t-name">{esc(nm)}</h4>'
            f'<div class="t-row">{chip}</div></div></article>')


def founder_lane(bob: dict, lo: int, hi: int, photo: str | None) -> str:
    fs = bob_span(bob, lo, hi)
    if not fs["n"]:
        return ""
    chips = []
    for r in fs["top"]:
        z = r["z_vs_field"]
        chips.append(f'<span class="hchip" style="background:{heat(z)}" title="{esc(r["race"].title())}, {r["year"]}, '
                     f'{clock(r["time_s"])}, z {z:+.2f} against the field">beat {r["beat"]:,} of {r["field"]:,}</span>')
    ag = fs["best_ag"]
    agtxt = ""
    if ag:
        agtxt = (f'<span class="ag" title="{esc(ag["race"].title())}, {ag["year"]}">'
                 f'{ordinal(ag["age_group_place"])} of {ag["age_group_field"]:,} in the {ag["age_group"].split(" ")[0]}s</span>')
    held = (f'<span class="held" title="Rows whose time does not match the distance are kept in the data and left out here">'
            f'{fs["held"]} set aside for checking</span>') if fs["held"] else ""
    img = f'<img src="{esc(photo)}" alt="">' if photo else ""
    return (f'<div class="founder"><div class="f-face" role="img" aria-label="Bob Payne">{img}</div>'
            f'<div class="f-body"><div class="f-top"><span class="f-name">Bob Payne, the founder</span>'
            f'<span class="f-n"><b>{fs["n"]}</b> finish{"es" if fs["n"] != 1 else ""}</span>{held}</div>'
            f'<div class="f-chips">{"".join(chips)}{agtxt}</div></div></div>')


def ordinal(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


ERA_HUE = ["#4A7891", "#3E8E6E"]
DEC_HUE = ["#8B949C", "#C9B08A", "#4A7891", "#3E8E6E", "#DDC4A5"]
ERA_NAME = ["Fields grow", "Big fields"]


def build() -> str:
    d = load()
    cards, yr, classes = d["cards"], d["yr"], d["classes"]
    persons = [c for c in cards if c["kind"] == "person"]
    bob_card = next(c for c in cards if c["name"] == "Bob Payne")
    sh_mu, sh_sd = d["sh"]
    cl_mu, cl_sd = d["cl"]
    leagues = [e for e in d["eras"] if e["scope"] == "league"]
    pelt = [e for e in leagues if e["method"] == "pelt"]
    decades = [e for e in leagues if e["method"] == "decade"]

    plates_era, plates_dec, details = [], [], []
    order = []  # detail ids in reading order

    # ── the two detected eras ──
    for k, e in enumerate(pelt):
        lo, hi = e["year_from"], e["year_to"]
        ys = [y for y in yr if lo <= y <= hi]
        fin = sum(yr[y]["finishers"] for y in ys)
        races = sum(yr[y]["races"] for y in ys)
        share = sum(yr[y]["women_share"] * yr[y]["finishers"] for y in ys) / fin
        zsh = (share - sh_mu) / sh_sd
        m5 = e["mean"]
        racing = sorted([(c, vol_finishes(c, lo, hi)) for c in persons], key=lambda t: (-bool(t[0]["_src"]), -t[1]))
        racing = [t for t in racing if t[1]]
        peak = max(ys, key=lambda y: yr[y]["finishers"])
        hue = ERA_HUE[k]
        pid = f"era{k + 1}"
        order.append(pid)
        faces = "".join(face(c) for c, _ in [t for t in racing if t[0]["_src"]][:6])
        part = " (part)" if hi == 2015 else ""
        plates_era.append(f'''
<div class="plate era" role="button" tabindex="0" data-open="{pid}" style="--hue:{hue}" aria-label="Open the era {lo} to {hi}">
  <span class="brk tl"></span><span class="brk tr"></span><span class="brk bl"></span><span class="brk br"></span>
  <div class="p-strip">
    <div class="bib"><span class="pin p1"></span><span class="pin p2"></span><span class="pin p3"></span><span class="pin p4"></span>
      <span class="bib-a">Era</span><span class="bib-n">{k + 1}</span></div>
    <div class="p-ttl"><h2>{lo} to {hi}</h2><span class="p-sub">{ERA_NAME[k]}</span></div>
    {race_clock(clock(m5), "Median 5K")}
  </div>
  <div class="caps row">
      {capsule("Finishes", "", f"{fin:,}", "st", "Finishes in the Results Project, " + str(lo) + " to " + str(hi))}
      {capsule("Races", "", f"{races:,}", "st", "Races with results in the archive")}
      {capsule("Inductees", "", f"{len(racing)}", "st", "Hall of Famers with finishes in these years")}
  </div>
  <div class="p-low">
      <div class="well sparkwell" title="Finishes each year in the Results Project, {lo} to {hi}{'; 2015 holds 30 races so far' if part else ''}">
        <span class="w-lab">Finishes</span>
        <span class="tchip" style="background:{tend(zsh)}" title="Share of finishers who were women; colour shows how often against all results years">{share * 100:.0f}% women</span>
        {spark([(y, yr[y]["finishers"]) for y in ys], hue, f"g{pid}")}
        <span class="w-peak">{yr[peak]["finishers"]:,} in {peak}</span>
        <span class="w-x0">{lo}</span><span class="w-x1">{hi}{part}</span>
      </div>
      <div class="facegrid" title="Hall of Famers who raced in these years">{faces}</div>
  </div>
</div>''')
        # detail page
        brows = []
        for y in ys:
            z = (yr[y]["women_share"] - sh_mu) / sh_sd
            brows.append(dict(lab=str(y), val=yr[y]["finishers"], fill=hue, part=(y == 2015),
                              note=f"{y}: {yr[y]['finishers']:,} finishes in {yr[y]['races']} races",
                              sub=f"{yr[y]['women_share'] * 100:.0f}%", subfill=tend(z)))
        chart = bars(brows, lambda x: f"{x:,}", f"Finishes each year {lo} to {hi}", pid)
        twin = table(["Year", "Finishes", "Races", "Median 5K", "Women"],
                     [[str(y), f"{yr[y]['finishers']:,}", str(yr[y]["races"]), clock(yr[y]["median_5K"]),
                       f"{yr[y]['women_share'] * 100:.0f}%"] for y in ys],
                     f"Results Project, {lo} to {hi}")
        tiles = "".join(tile(c, f'<span class="nchip" style="background:{tend(0)}" data-n="{n}">{n} finishes</span>') for c, n in racing)
        details.append(detail_page(pid, f"{lo} to {hi}", ERA_NAME[k], hue, f'<div class="bib small"><span class="pin p1"></span><span class="pin p2"></span><span class="pin p3"></span><span class="pin p4"></span><span class="bib-a">Era</span><span class="bib-n">{k + 1}</span></div>',
                                   [capsule("Finishes", "", f"{fin:,}", "st"), capsule("Races", "", f"{races:,}", "st"),
                                    race_clock(clock(m5), "Median 5K")],
                                   "Finishes and share of women", chart, twin,
                                   founder_lane(d["bob"], lo, hi, bob_card["_src"]),
                                   "Raced in these years", tiles, len(racing)))

    # ── the decades of the Hall's classes ──
    for k, e in enumerate(decades):
        lo, hi = e["year_from"], e["year_to"]
        cls_years = sorted(y for y in classes if lo <= y <= hi)
        members = [c for y in cls_years for c in classes[y]]
        members.sort(key=lambda c: (-bool(c["_src"]), -fame(c)))
        ys = [y for y in yr if lo <= y <= hi]
        fin = sum(yr[y]["finishers"] for y in ys)
        first = min((min(c["years_active"]) for c in members if c.get("years_active")), default=None)
        runners = sum(1 for c in members if c["kind"] == "person")
        hue = DEC_HUE[k]
        pid = f"dec{lo}"
        order.append(pid)
        label = f"{lo}s"
        # photos first (up to three); a decade with no photos shows two name tags, the shortest names, so one row fits
        with_photo = [c for c in members if c["_src"]]
        if with_photo:
            faces = "".join(face(c) for c in with_photo[:3])
        else:
            short = sorted(members, key=lambda c: len(c["name"].split()[-1]))[:2]
            faces = "".join(face(c) for c in short)
        if fin:
            span = f"{ys[0]}" if len(ys) == 1 else f"{ys[0]} to {ys[-1]}"
            fact_a = "Finishes"
            fact_b, fact_n = span, f"{fin:,}"
            fact_t = f"Finishes in the Results Project, {span}"
            sp = spark([(y, yr[y]["finishers"]) for y in ys], hue, f"g{pid}") if len(ys) > 1 else ""
        else:
            fact_a, fact_b, fact_n = "First race", "", str(first)
            fact_t = "The earliest race year on record among this group"
            sp = ""
        plates_dec.append(f'''
<div class="plate dec" role="button" tabindex="0" data-open="{pid}" style="--hue:{hue}" aria-label="Open the {label}">
  <span class="brk tl"></span><span class="brk tr"></span><span class="brk bl"></span><span class="brk br"></span>
  <div class="d-top"><div class="mm"><span class="mm-t">{label}</span></div>
    <div class="d-count"><span class="d-n" title="Inductees">{len(members)}</span>
    <span class="d-cls" title="{len(cls_years)} class{'es' if len(cls_years) != 1 else ''}: {', '.join(map(str, cls_years))}">inductees</span></div></div>
  <div class="well factwell">{sp}<span class="fw-a" title="{fact_t}">{fact_a}</span><span class="fw-n">{fact_n}</span></div>
</div>''')
        brows = []
        for y in cls_years:
            n = len(classes[y])
            z = (n - cl_mu) / cl_sd
            brows.append(dict(lab=str(y), val=n, fill=tend(z), note=f"Class of {y}: {n} inductees"))
        chart = bars(brows, str, f"Inductees in each class of the {label}", pid)
        twin = table(["Class", "Inductees", "Runners", "Races and teams"],
                     [[str(y), str(len(classes[y])), str(sum(1 for c in classes[y] if c["kind"] == "person")),
                       str(sum(1 for c in classes[y] if c["kind"] != "person"))] for y in cls_years],
                     f"The classes of the {label}")
        tiles = "".join(tile(c, f'<span class="cchip">Class of {c["class_year"]}</span>') for c in members)
        caps = [capsule("Inductees", "", str(len(members)), "st"), capsule("Runners", "", str(runners), "st", "People among the inductees")]
        caps.append(capsule("Finishes", "", f"{fin:,}", "st", fact_t) if fin else capsule("First race", "", str(first), "st", fact_t))
        details.append(detail_page(pid, f"Classes {cls_years[0]} to {cls_years[-1]}" if len(cls_years) > 1 else f"The class of {cls_years[0]}", f"{len(cls_years)} class{'es' if len(cls_years) != 1 else ''}, {len(members)} inductees", hue,
                                   f'<div class="mm small"><span class="mm-t">{label}</span></div>', caps,
                                   "Inductees in each class", chart, twin,
                                   founder_lane(d["bob"], lo, hi, bob_card["_src"]),
                                   f"The {label} inductees", tiles, len(members)))

    # ── the view's own table twin ──
    allyrs = sorted(yr)
    half = (len(allyrs) + 1) // 2
    def rrow(y):
        return [str(y), f"{yr[y]['finishers']:,}", str(yr[y]["races"]), clock(yr[y]["median_5K"]),
                clock(yr[y]["median_10K"]) if yr[y]["median_10K"] else "none", f"{yr[y]['women_share'] * 100:.0f}%"]
    hd = ["Year", "Finishes", "Races", "Median 5K", "Median 10K", "Women"]
    t1 = (table(hd, [rrow(y) for y in allyrs[:half]], f"Results Project, {allyrs[0]} to {allyrs[half - 1]}")
          + table(hd, [rrow(y) for y in allyrs[half:]], f"Results Project, {allyrs[half]} to {allyrs[-1]}"))
    cys = sorted(classes)
    ch = (len(cys) + 1) // 2
    def crow(y):
        ppl = [c["name"].split()[-1] for c in classes[y] if c["kind"] == "person"][:2]
        rest = len(classes[y]) - len(ppl)
        return [str(y), str(len(classes[y])), " and ".join(ppl) if not rest else ", ".join(ppl) + f" and {rest} more"]
    t2 = (table(["Class", "Inductees", "Among them"], [crow(y) for y in cys[:ch]], f"Classes {cys[0]} to {cys[ch - 1]}")
          + table(["Class", "Inductees", "Among them"], [crow(y) for y in cys[ch:]], f"Classes {cys[ch]} to {cys[-1]}"))

    n_ind = len(cards)
    n_fin = sum(yr[y]["finishers"] for y in yr)
    data_js = json.dumps({"order": order})
    page = TEMPLATE
    for key, val in {
        "@@CSS@@": CSS, "@@ERA@@": "".join(plates_era), "@@DEC@@": "".join(plates_dec), "@@DETAILS@@": "".join(details),
        "@@T1@@": t1, "@@T2@@": t2, "@@NIND@@": f"{n_ind}", "@@NFIN@@": f"{n_fin:,}", "@@DATA@@": data_js, "@@JS@@": JS,
        "@@ASOF@@": esc(f"Data {d['version']}, cards version {d['cards_version']}"),
    }.items():
        page = page.replace(key, val)
    return page


def detail_page(pid, title, sub, hue, mark, caps, chart_title, chart, twin, founder, tiles_title, tiles, n) -> str:
    return f'''
<section class="dpage" id="d-{pid}" data-id="{pid}" style="--hue:{hue}" hidden aria-label="{esc(title)}">
  <div class="d-strip">{mark}<div class="p-ttl"><h2>{esc(title)}</h2><span class="p-sub">{esc(sub)}</span></div>
    <div class="d-nav"><button class="btn" data-step="-1">Earlier</button><button class="btn" data-step="1">Later</button>
    <button class="btn gold" data-close>All eras</button></div></div>
  <div class="d-body">
    <div class="d-left panel">
      <span class="brk tl"></span><span class="brk tr"></span><span class="brk bl"></span><span class="brk br"></span>
      <div class="caps row">{"".join(caps)}</div>
      <div class="well chartwell">
        <div class="cw-head"><span class="w-lab">{esc(chart_title)}</span><button class="btn ghost" data-twin aria-pressed="false">Table</button></div>
        <div class="cw-chart">{chart}</div><div class="cw-table" hidden>{twin}</div>
      </div>
      {founder}
    </div>
    <div class="d-right panel">
      <span class="brk tl"></span><span class="brk tr"></span><span class="brk bl"></span><span class="brk br"></span>
      <div class="tr-head"><h3>{esc(tiles_title)}</h3><span class="pg-lab" aria-live="polite"></span>
        <button class="btn" data-pg="-1">Back</button><button class="btn" data-pg="1">More</button></div>
      <div class="tiles" data-n="{n}">{tiles}</div>
    </div>
  </div>
</section>'''


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Maine running across the years</title><style>@@CSS@@</style></head>
<body><div class="app">
<header class="top">
  <div class="ttl"><h1>Maine running <span>across the years</span></h1>
    <p class="sub">Classes 1989 to 2026, results 1999 to 2015</p></div>
  <div class="top-r">
    <div class="mat" title="Every inductee: runners, coaches, races and teams"><span class="mat-l">Inductees</span><span class="mat-n">@@NIND@@</span></div>
    <div class="mat" title="Every finish in the Results Project, 1999 to 2015"><span class="mat-l">Finishes</span><span class="mat-n">@@NFIN@@</span></div>
    <button class="btn gold" id="all-table" aria-pressed="false">Table</button>
  </div>
</header>
<div class="tape" aria-hidden="true"></div>
<main class="board" title="@@ASOF@@">
  <section class="row r-eras" aria-label="The two eras found in the results">@@ERA@@</section>
  <div class="road" aria-hidden="true"></div>
  <section class="row r-decs" aria-label="The Hall's classes by decade">@@DEC@@</section>
  @@DETAILS@@
  <section class="dpage tpage" id="d-table" hidden aria-label="Every year as a table">
    <div class="d-strip"><div class="p-ttl"><h2>Every year as a table</h2></div>
      <div class="d-nav"><button class="btn" data-tp="0" aria-pressed="true">Race results</button><button class="btn" data-tp="1" aria-pressed="false">Hall classes</button>
      <button class="btn gold" data-close>All eras</button></div></div>
    <div class="t-body panel"><div class="tp" data-tp-page="0">@@T1@@</div><div class="tp" data-tp-page="1" hidden>@@T2@@</div></div>
  </section>
</main></div>
<script>const DATA=@@DATA@@;@@JS@@</script></body></html>"""


CSS = f"""
:root{{--ever:#1F3D2E;--ever2:#2F5A43;--ever3:#3E8E6E;--slate:#2C4A5E;--ocean:#4A7891;--link:#2384BD;
--g1:#3A3F44;--g2:#5B636B;--g3:#8B949C;--wood:#C9B08A;--sand:#DDC4A5;--drift:#E9DDC8;--ink:#F5F1EA;--fill-ink:#0A1222;
--gap:{v(16)};--disp:Georgia,'Times New Roman',serif;--num:'Bahnschrift SemiCondensed','Bahnschrift',system-ui,sans-serif}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{height:100%;overflow:hidden}}
body{{color:var(--ink);font:600 {v(24)}/1.2 var(--disp);background-color:#121A17;
background-image:
 radial-gradient(60% 50% at 8% 0%,rgba(62,142,110,.22),transparent 70%),
 radial-gradient(55% 55% at 100% 30%,rgba(35,132,189,.16),transparent 70%),
 radial-gradient(60% 45% at 50% 100%,rgba(201,176,138,.10),transparent 70%),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='640' height='420' viewBox='0 0 640 420'%3E%3Cg fill='none' stroke='%23E9DDC8' stroke-opacity='.05' stroke-width='1.3'%3E%3Cpath d='M-20 60C80 20 160 110 260 70S440 10 520 60 660 90 680 40'/%3E%3Cpath d='M-20 95C90 55 160 150 270 105S430 45 520 98 650 128 680 80'/%3E%3Cpath d='M-20 135C100 95 170 190 280 142S420 85 520 140 640 168 680 122'/%3E%3Cpath d='M-20 180C110 140 180 230 290 185S410 130 520 185 630 210 680 168'/%3E%3Cpath d='M-20 230C120 190 190 270 300 232S400 180 520 232 620 255 680 215'/%3E%3Cpath d='M-20 285C130 245 200 315 310 282S390 235 520 285 610 300 680 265'/%3E%3Cpath d='M-20 340C140 300 210 360 320 334S380 290 520 340 600 350 680 318'/%3E%3Cpath d='M-20 395C150 355 220 410 330 388S370 345 520 395 590 400 680 372'/%3E%3C/g%3E%3C/svg%3E"),
 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .85 0 0 0 0 .85 0 0 0 0 .82 0 0 0 .07 0'/%3E%3C/filter%3E%3Crect width='220' height='220' filter='url(%23n)'/%3E%3C/svg%3E"),
 linear-gradient(160deg,#121A17 0%,#16201C 45%,#1A2329 100%);
background-size:auto,auto,auto,{v(760)} auto,220px 220px,auto}}
.app{{height:100vh;display:grid;grid-template-rows:auto auto 1fr}}
button{{font:inherit;color:inherit}}

/* header */
.top{{display:flex;align-items:center;gap:var(--gap);padding:{v(10)} {v(20)} {v(8)};}}
.ttl{{flex:1;min-width:0;position:relative;padding-left:{v(20)}}}
.ttl::before{{content:"";position:absolute;left:0;top:{v(4)};bottom:{v(4)};width:{v(8)};border-radius:{v(4)};
background:linear-gradient(180deg,#D98A68,#C4704F 55%,#8E4A33);box-shadow:0 0 16px rgba(196,112,79,.55)}}
h1{{font:700 {v(42)}/1.05 var(--disp);letter-spacing:-.01em;color:var(--ink);text-shadow:0 3px 18px rgba(0,0,0,.6);white-space:nowrap}}
h1 span{{color:var(--sand)}}
.sub{{font:600 {v(22)}/1.25 var(--disp);color:var(--drift);margin-top:{v(4)}}}
.top-r{{display:flex;align-items:center;gap:{v(12)}}}
.mat{{display:flex;align-items:center;gap:{v(10)};min-height:{v(56)};padding:{v(4)} {v(8)} {v(4)} {v(14)};border-radius:{v(10)};
background:repeating-linear-gradient(90deg,#0D1311 0 {v(5)},#18201D {v(5)} {v(8)});border:2px solid #E9CD6B00;
box-shadow:inset 0 0 0 2px #2A322F,inset 0 2px 8px rgba(0,0,0,.6),0 0 0 2px #0A0F0D;outline:3px solid var(--wood);outline-offset:-1px}}
.mat-l{{font:700 {v(22)}/1.05 var(--disp);color:var(--drift);max-width:{v(110)}}}
.mat-n{{font:700 {v(36)}/1 var(--num);font-variant-numeric:tabular-nums;color:var(--ink);padding:{v(4)} {v(12)};border-radius:999px;
background:linear-gradient(180deg,#3A4A44,#24302C);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 0 0 2px #0A0F0D,0 4px 10px rgba(0,0,0,.5)}}
.tape{{height:{v(10)};margin:0 {v(20)};border-radius:3px;
background:repeating-conic-gradient(#F5F1EA 0 25%,#121A17 0 50%) 0 0/{v(10)} {v(10)};box-shadow:0 0 0 1px #0A0F0D,0 4px 12px rgba(0,0,0,.5);
clip-path:inset(0 0 0 0);animation:tape 1s ease-out both}}
@keyframes tape{{from{{clip-path:inset(0 50% 0 50%)}}to{{clip-path:inset(0 0 0 0)}}}}

/* buttons: raised capsules, 56 px at least */
.btn{{min-height:{v(56)};padding:0 {v(22)};border-radius:999px;border:0;cursor:pointer;font:700 {v(24)}/1 var(--disp);color:var(--ink);
background:linear-gradient(180deg,#3B5A4C,#22382E);box-shadow:inset 0 1px 0 rgba(255,255,255,.3),inset 0 -3px 0 rgba(0,0,0,.25),0 0 0 2px #0A0F0D,0 0 0 4px rgba(35,132,189,.65),0 6px 14px rgba(0,0,0,.55)}}
.btn:hover,.btn:focus-visible{{box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 0 0 2px #0A0F0D,0 0 0 5px #67B7E4,0 0 18px rgba(35,132,189,.8);outline:none}}
.btn.gold{{color:#1A1A12;background:linear-gradient(180deg,#F1DFC0,#C9B08A);box-shadow:inset 0 1px 0 rgba(255,255,255,.7),inset 0 -3px 0 rgba(0,0,0,.18),0 0 0 2px #0A0F0D,0 0 0 4px rgba(201,176,138,.6),0 6px 14px rgba(0,0,0,.55)}}
.btn.ghost{{background:rgba(10,18,15,.55)}}
.btn[aria-pressed=true]{{color:#06202C;background:linear-gradient(180deg,#BDE6FA,#67B7E4)}}
.btn:disabled{{cursor:default;color:#C9C3B8;background:linear-gradient(180deg,#2E3532,#232927);box-shadow:0 0 0 2px #0A0F0D}}

/* the board */
.board{{position:relative;min-height:0;display:grid;grid-template-rows:1.12fr {v(16)} .88fr;padding:{v(16)} {v(20)} {v(20)}}}
.row{{display:grid;gap:var(--gap);min-height:0}}
.r-eras{{grid-template-columns:1fr 1fr}}
.r-decs{{grid-template-columns:repeat(5,1fr);position:relative}}
.road{{position:relative}}
.road::before{{content:"";position:absolute;left:0;right:0;top:50%;height:{v(4)};transform:translateY(-50%);
background:repeating-linear-gradient(90deg,#E9CD6B 0 {v(34)},transparent {v(34)} {v(58)});opacity:.75;border-radius:2px}}

/* plate: glass a level above the ground */
.plate,.panel{{position:relative;min-height:0;border-radius:{v(16)};
background:linear-gradient(180deg,color-mix(in srgb,var(--hue,#3E8E6E) 16%,rgba(54,84,72,.6)),
 color-mix(in srgb,var(--hue,#3E8E6E) 12%,rgba(28,40,40,.82)) 40%,color-mix(in srgb,var(--hue,#3E8E6E) 9%,rgba(20,29,31,.92)));
border:1px solid rgba(233,221,200,.16);
box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 0 0 1px rgba(0,0,0,.25),0 0 0 1px rgba(35,132,189,.35),0 22px 40px -18px rgba(0,0,0,.85)}}
.plate{{cursor:pointer;overflow:hidden;clip-path:inset(0 0 0 0 round {v(16)});animation:wipe .9s ease-out both}}
.plate::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:{v(8)};background:linear-gradient(180deg,var(--hue),color-mix(in srgb,var(--hue) 40%,#0A0F0D));
box-shadow:0 0 18px color-mix(in srgb,var(--hue) 70%,transparent)}}
.plate::after{{content:"";position:absolute;inset:0;pointer-events:none;border-radius:inherit;
background:radial-gradient(70% 60% at 85% 0%,color-mix(in srgb,var(--hue) 22%,transparent),transparent 70%)}}
.plate:hover,.plate:focus-visible{{outline:none;box-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 0 0 3px #67B7E4,0 0 26px rgba(35,132,189,.55),0 22px 40px -18px rgba(0,0,0,.85)}}
.plate .brk.tl,.plate .brk.bl{{left:{v(15)}}}
@keyframes wipe{{from{{clip-path:inset(0 100% 0 0 round {v(16)})}}to{{clip-path:inset(0 0 0 0 round {v(16)})}}}}
.brk{{position:absolute;width:{v(22)};height:{v(22)};pointer-events:none;z-index:2}}
.brk.tl{{left:{v(7)};top:{v(7)};border-left:3px solid #67B7E4;border-top:3px solid #67B7E4}}
.brk.tr{{right:{v(7)};top:{v(7)};border-right:3px solid #67B7E4;border-top:3px solid #67B7E4}}
.brk.bl{{left:{v(7)};bottom:{v(7)};border-left:3px solid var(--wood);border-bottom:3px solid var(--wood)}}
.brk.br{{right:{v(7)};bottom:{v(7)};border-right:3px solid var(--wood);border-bottom:3px solid var(--wood)}}

.era{{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto 1fr;gap:{v(8)};padding:{v(18)} {v(18)} {v(18)} {v(26)}}}
.era .p-strip{{align-items:stretch}}
.era .p-ttl{{justify-content:center}}
.era .bib{{height:auto;min-height:{v(64)}}}
.era .clock{{justify-content:space-between}}
.p-strip,.d-strip{{display:flex;align-items:center;gap:{v(14)};position:relative;z-index:1}}
.p-ttl{{flex:1;min-width:0;display:flex;flex-direction:column}}
.p-ttl h2{{font:700 {v(40)}/1 var(--disp);color:var(--ink);white-space:nowrap;text-shadow:0 2px 12px rgba(0,0,0,.5)}}
.p-sub{{font:700 {v(22)}/1.2 var(--disp);color:var(--sand);margin-top:{v(2)}}}

/* the race bib, pinned at four corners */
.bib{{position:relative;flex:none;display:flex;flex-direction:column;align-items:center;justify-content:center;
width:{v(78)};height:{v(64)};border-radius:{v(8)};color:var(--ever);background:linear-gradient(180deg,#F5EDDD,#DCCAA9);
box-shadow:inset 0 -3px 0 rgba(0,0,0,.12),0 0 0 2px #0A0F0D,0 6px 14px rgba(0,0,0,.55)}}
.bib::before{{content:"";position:absolute;left:{v(14)};right:{v(14)};top:{v(3)};height:{v(5)};border-radius:0 0 3px 3px;background:var(--hue)}}
.bib-a{{font:700 {v(22)}/1 var(--disp);color:#1F3D2E;margin-top:{v(8)}}}
.bib-n{{font:700 {v(34)}/1 var(--num);color:#0F2219}}
.pin{{position:absolute;width:{v(7)};height:{v(7)};border-radius:50%;background:#59605E;box-shadow:inset 0 1px 1px rgba(0,0,0,.7),0 1px 0 rgba(255,255,255,.6)}}
.p1{{left:{v(5)};top:{v(5)}}}.p2{{right:{v(5)};top:{v(5)}}}.p3{{left:{v(5)};bottom:{v(5)}}}.p4{{right:{v(5)};bottom:{v(5)}}}

/* the race clock */
.clock{{flex:none;display:flex;flex-direction:column;align-items:flex-end;gap:{v(2)}}}
.clock-l{{display:flex;align-items:center;gap:{v(6)};font:700 {v(22)}/1 var(--disp);color:var(--drift)}}
.watch{{width:{v(22)};height:{v(24)};color:var(--sand)}}
.clock-d{{position:relative;padding:{v(4)} {v(14)};border-radius:{v(8)};background:linear-gradient(180deg,#070A09,#111614);
box-shadow:inset 0 2px 8px rgba(0,0,0,.9),0 0 0 2px #3A3F44,0 0 0 4px #0A0F0D;font:700 {v(44)}/1 var(--num);font-variant-numeric:tabular-nums;letter-spacing:.04em}}
.clock-g{{position:absolute;left:{v(14)};top:{v(4)};color:#1C2421}}
.clock-v{{position:relative;color:#FFF6E2;text-shadow:0 0 10px rgba(255,236,190,.7),0 0 2px #fff}}

.caps{{display:grid;grid-auto-rows:1fr;gap:{v(8)};min-height:0}}
.caps.row{{grid-auto-flow:column;grid-auto-columns:1fr;grid-auto-rows:auto;position:relative;z-index:1}}
.cap{{display:flex;align-items:center;justify-content:space-between;gap:{v(8)};padding:{v(6)} {v(8)} {v(6)} {v(14)};border-radius:{v(12)};
background:linear-gradient(180deg,color-mix(in srgb,var(--hue,#3E8E6E) 10%,rgba(8,13,12,.6)),rgba(8,13,12,.35));box-shadow:inset 0 2px 8px rgba(0,0,0,.55),inset 0 0 0 1px rgba(0,0,0,.4),0 1px 0 rgba(255,255,255,.06);min-height:0}}
.cap.st{{flex-direction:column;align-items:stretch;gap:{v(3)};padding:{v(5)} {v(8)} {v(7)}}}
.era .cap-n{{font-size:{v(44)};padding:{v(2)} {v(12)}}}
.cap.st .cap-l{{align-items:center}}
.cap.st .cap-a{{text-align:center}}
.cap.st .cap-n{{text-align:center}}
.cap-l{{display:flex;flex-direction:column;min-width:0}}
.cap-a{{font:700 {v(24)}/1.05 var(--disp);color:var(--ink);white-space:nowrap}}
.cap-b{{font:600 {v(22)}/1.1 var(--disp);color:var(--sand)}}
.cap-n{{font:700 {v(48)}/1 var(--num);font-variant-numeric:tabular-nums;padding:{v(3)} {v(12)};border-radius:999px;white-space:nowrap;
background:linear-gradient(180deg,color-mix(in srgb,var(--hue) 55%,#2A3A34),color-mix(in srgb,var(--hue) 28%,#16201C));
box-shadow:inset 0 1px 0 rgba(255,255,255,.35),inset 0 -2px 0 rgba(0,0,0,.3),0 0 0 2px #0A0F0D,0 5px 12px rgba(0,0,0,.55),0 0 14px -4px var(--hue)}}
.p-low{{display:grid;grid-template-columns:1fr auto;gap:{v(12)};min-height:0;position:relative;z-index:1}}
.facegrid{{display:grid;grid-template-columns:repeat(3,auto);grid-template-rows:repeat(2,minmax(0,1fr));gap:{v(10)};padding:{v(6)};
align-content:center;justify-content:center;min-height:0}}
.facegrid .face{{width:auto;height:100%;aspect-ratio:1}}
.p-right{{display:grid;grid-template-rows:1fr auto;gap:{v(8)};min-height:0}}

/* recessed wells */
.well{{position:relative;border-radius:{v(12)};background:linear-gradient(180deg,#0B1210,#101917);
box-shadow:inset 0 3px 12px rgba(0,0,0,.75),inset 0 0 0 1px rgba(0,0,0,.5),0 1px 0 rgba(255,255,255,.08);min-height:0;overflow:hidden}}
.well::before{{content:"";position:absolute;inset:0;pointer-events:none;
background:linear-gradient(rgba(233,221,200,.05) 1px,transparent 1px) 0 0/100% {v(24)}}}
.sparkwell .spark{{position:absolute;left:{v(12)};right:{v(12)};top:{v(62)};bottom:{v(34)};width:calc(100% - {v(24)});height:calc(100% - {v(96)})}}
.w-lab{{position:absolute;left:{v(12)};top:{v(11)};font:700 {v(22)}/1 var(--disp);color:var(--drift)}}
.tchip,.hchip,.nchip{{display:inline-flex;align-items:center;font:700 {v(22)}/1 var(--num);font-variant-numeric:tabular-nums;color:var(--fill-ink);
padding:{v(5)} {v(12)};border-radius:999px;white-space:nowrap;box-shadow:inset 0 1px 0 rgba(255,255,255,.7),inset 0 -2px 0 rgba(0,0,0,.12),0 0 0 2px #0A0F0D,0 4px 10px rgba(0,0,0,.5)}}
.sparkwell .tchip{{position:absolute;right:{v(12)};top:{v(8)}}}
.w-peak{{position:absolute;left:{v(12)};top:{v(38)};font:700 {v(22)}/1 var(--num);color:var(--ink)}}
.w-x0,.w-x1{{position:absolute;bottom:{v(8)};font:700 {v(22)}/1 var(--num);color:var(--drift)}}
.w-x0{{left:{v(12)}}}.w-x1{{right:{v(12)}}}
.draw{{animation:draw 1.1s ease-out both}}
@keyframes draw{{from{{clip-path:inset(0 100% 0 0)}}to{{clip-path:inset(0 0 0 0)}}}}

/* faces */
.faces{{display:flex;align-items:center;gap:{v(8)};min-width:0;overflow:hidden;height:{v(64)}}}
.face{{flex:none;width:{v(60)};height:{v(60)};border-radius:50%;overflow:hidden;display:grid;place-items:center;
background:linear-gradient(180deg,#2F5A43,#1F3D2E);box-shadow:0 0 0 3px var(--drift),0 0 0 5px #0A0F0D,0 6px 12px rgba(0,0,0,.6)}}
.face img{{width:100%;height:100%;object-fit:cover;object-position:50% 22%}}
.ini{{font:700 {v(24)}/1 var(--disp);color:var(--ink)}}
.face.tag{{width:auto;border-radius:{v(10)};padding:0 {v(12)};background:linear-gradient(180deg,#F5F1EA,#DDC4A5)}}
.tg{{font:700 {v(22)}/1 var(--disp);color:#1F3D2E;white-space:nowrap}}
.facegrid .face.tag{{aspect-ratio:auto;height:auto;min-height:{v(48)}}}
.faces .more{{flex:none;font:700 {v(22)}/1 var(--disp);color:var(--sand);padding-left:{v(6)};white-space:nowrap}}
.faces .face.cut{{display:none}}

/* decade plates: lanes of a track, a mile-marker sign on each */
.r-decs::before{{content:"";position:absolute;inset:{v(-4)} 0 0;pointer-events:none}}
.dec{{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr auto;gap:{v(7)};padding:{v(18)} {v(18)} {v(18)} {v(26)}}}
.lane-n{{position:absolute;right:{v(8)};bottom:{v(-20)};font:700 {v(140)}/1 var(--num);color:transparent;-webkit-text-stroke:2px rgba(233,221,200,.12);pointer-events:none}}
.d-top{{display:flex;flex-direction:column;align-items:center;gap:{v(3)};position:relative;z-index:1}}
.d-count{{display:flex;align-items:baseline;justify-content:center;gap:{v(10)}}}
.mm{{display:inline-flex;align-items:center;padding:{v(4)} {v(10)};border-radius:{v(9)};background:linear-gradient(180deg,color-mix(in srgb,var(--hue,#2B6A4C) 22%,#2B6A4C),#1F4F38);
box-shadow:inset 0 0 0 {v(3)} #F5F1EA,inset 0 0 0 {v(5)} #1F4F38,0 0 0 2px #0A0F0D,0 6px 12px rgba(0,0,0,.6)}}
.mm-t{{font:700 {v(28)}/1.05 var(--disp);color:#FFFFFF;padding:{v(1)} {v(2)}}}
.d-n{{font:700 {v(84)}/.92 var(--num);font-variant-numeric:tabular-nums;color:var(--ink);text-shadow:0 0 16px color-mix(in srgb,var(--hue) 70%,transparent)}}
.d-cls{{font:700 {v(22)}/1.1 var(--disp);color:var(--drift);white-space:nowrap}}
.dec .faces{{position:relative;z-index:1;height:{v(52)};justify-content:center}}
.dec .face{{width:{v(48)};height:{v(48)}}}
.dec .face.tag{{width:auto;height:{v(44)};padding:0 {v(12)}}}
.dec .faces.named{{flex-wrap:wrap;height:auto;max-height:{v(100)};row-gap:{v(6)};align-content:center}}
.faces .face.tag{{width:auto;padding:0 {v(12)}}}
.factwell{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:{v(4)};padding:{v(6)} {v(6)};z-index:1;text-align:center;
background:linear-gradient(180deg,color-mix(in srgb,var(--hue,#3E8E6E) 8%,#0B1210),#101917)}}
.factwell .spark{{position:absolute;left:0;right:0;bottom:0;width:100%;height:55%;opacity:.35}}
.fw-a{{position:relative;font:700 {v(22)}/1.1 var(--disp);color:var(--sand);white-space:nowrap}}
.fw-n{{position:relative;font:700 {v(44)}/1 var(--num);font-variant-numeric:tabular-nums;color:var(--ink);text-shadow:0 2px 8px rgba(0,0,0,.9)}}

/* detail pages, laid over the board */
.dpage{{position:absolute;inset:{v(12)} {v(20)} {v(16)};display:grid;grid-template-rows:auto 1fr;gap:{v(12)};z-index:5;
background:linear-gradient(180deg,rgba(18,26,23,.97),rgba(22,31,33,.97));border-radius:{v(16)};padding:{v(4)} 0 0}}
.dpage[hidden]{{display:none}}
.board.open>.row,.board.open>.road{{visibility:hidden}}
.d-strip .bib.small,.d-strip .mm.small{{flex:none}}
.d-nav{{display:flex;gap:{v(12)}}}
.d-body{{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:var(--gap);min-height:0}}
.d-left{{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr auto;gap:{v(12)};padding:{v(16)} {v(18)};min-height:0}}
.d-left .cap{{padding:{v(6)} {v(8)} {v(6)} {v(12)}}}
.d-left .cap-n{{font-size:{v(40)}}}
.d-left .clock{{justify-content:center;align-items:center;padding:{v(4)};border-radius:{v(12)};background:rgba(8,13,12,.45);box-shadow:inset 0 2px 8px rgba(0,0,0,.55)}}
.d-left .clock-d{{font-size:{v(40)}}}
.chartwell{{display:grid;grid-template-rows:auto 1fr;padding:{v(8)} {v(12)} {v(10)}}}
.cw-head{{display:flex;align-items:center;justify-content:space-between;position:relative;z-index:1}}
.cw-head .w-lab{{position:static;font-size:{v(24)}}}
.cw-chart,.cw-table{{min-height:0;position:relative}}
.cw-table[hidden],.cw-chart[hidden]{{display:none}}
.cw-table table.twin{{height:100%}}
.cw-table caption{{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}
.d-left.twin-on .founder{{display:none}}
.bars{{height:100%;display:flex;align-items:stretch;gap:{v(3)};padding-top:{v(6)}}}
.bar-col{{flex:1;min-width:0;display:grid;grid-template-rows:auto 1fr auto auto;justify-items:center;gap:{v(4)}}}
.bar-v{{font:700 {v(22)}/1 var(--num);font-variant-numeric:tabular-nums;color:var(--ink);white-space:nowrap}}
.bar-track{{width:100%;display:flex;align-items:flex-end;justify-content:center;min-height:0}}
.bar{{width:78%;border-radius:{v(6)} {v(6)} 0 0;box-shadow:inset 0 1px 0 rgba(255,255,255,.5),inset 0 -6px 12px rgba(0,0,0,.25),0 0 14px -4px currentColor}}
.bar.part{{background-image:repeating-linear-gradient(135deg,rgba(10,18,34,.35) 0 6px,transparent 6px 12px)!important}}
.draw-up{{animation:up 1s ease-out both}}
@keyframes up{{from{{clip-path:inset(100% 0 0 0)}}to{{clip-path:inset(0 0 0 0)}}}}
.bar-y{{font:700 {v(22)}/1 var(--num);color:var(--drift)}}
.bar-sub{{font:700 {v(22)}/1 var(--num);color:var(--fill-ink);padding:{v(3)} {v(6)};border-radius:999px;box-shadow:0 0 0 2px #0A0F0D}}
table.twin{{width:100%;border-collapse:separate;border-spacing:0;font:700 {v(22)}/1.2 var(--num);font-variant-numeric:tabular-nums}}
table.twin caption{{text-align:left;font:700 {v(22)}/1.2 var(--disp);color:var(--sand);padding:{v(4)} 0}}
table.twin th{{white-space:nowrap;text-align:left;font:700 {v(22)}/1.1 var(--disp);color:var(--drift);padding:{v(4)} {v(8)};border-bottom:2px solid rgba(233,221,200,.3)}}
table.twin td{{padding:{v(2)} {v(8)};white-space:nowrap;border-bottom:1px solid rgba(233,221,200,.12);color:var(--ink)}}
table.twin tr:nth-child(even) td{{background:rgba(233,221,200,.04)}}

.founder{{display:flex;gap:{v(12)};align-items:center;padding:{v(8)} {v(12)};border-radius:{v(12)};
background:linear-gradient(90deg,rgba(216,178,90,.16),rgba(8,13,12,.35));box-shadow:inset 0 2px 8px rgba(0,0,0,.5),inset 0 0 0 1px rgba(216,178,90,.35)}}
.f-face{{flex:none;width:{v(72)};height:{v(72)};border-radius:50%;overflow:hidden;box-shadow:0 0 0 3px #D8B25A,0 0 0 5px #0A0F0D}}
.f-face img{{width:100%;height:100%;object-fit:cover;object-position:50% 25%}}
.f-body{{display:flex;flex-direction:column;gap:{v(6)};min-width:0}}
.f-top{{display:flex;align-items:baseline;gap:{v(12)};flex-wrap:wrap}}
.f-name{{font:700 {v(24)}/1.1 var(--disp);color:var(--ink)}}
.f-n{{font:700 {v(22)}/1 var(--disp);color:var(--sand)}} .f-n b{{font:700 {v(28)}/1 var(--num);color:var(--ink)}}
.held{{font:600 {v(22)}/1 var(--disp);color:var(--drift)}}
.f-chips{{display:flex;gap:{v(8)};flex-wrap:wrap;align-items:center}}
.ag{{font:700 {v(22)}/1 var(--disp);color:var(--ink);padding:{v(5)} {v(12)};border-radius:999px;background:linear-gradient(180deg,#3B5A4C,#22382E);box-shadow:inset 0 1px 0 rgba(255,255,255,.3),0 0 0 2px #0A0F0D}}

.d-right{{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr;gap:{v(12)};padding:{v(14)} {v(18)} {v(18)};min-height:0}}
.tr-head{{display:flex;align-items:center;gap:{v(12)};position:relative;z-index:1}}
.tr-head h3{{flex:1;min-width:0;font:700 {v(30)}/1.05 var(--disp);color:var(--ink)}}
.pg-lab{{font:700 {v(22)}/1 var(--num);color:var(--sand);white-space:nowrap}}
.tiles{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));grid-template-rows:minmax(0,1fr);gap:{v(16)};min-height:0}}
.tile{{display:grid;grid-template-rows:60% 1fr;min-height:0;border-radius:{v(14)};overflow:hidden;
background:linear-gradient(180deg,#26372F,#18221F);box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 0 0 1px rgba(233,221,200,.2),0 0 0 3px #0A0F0D,0 14px 26px -12px rgba(0,0,0,.85)}}
.tile[hidden]{{display:none}}
.t-photo{{position:relative;min-height:0;overflow:hidden;background:#0E1513}}
.t-photo img{{width:100%;height:100%;object-fit:cover;object-position:50% 20%;display:block;animation:draw .9s ease-out both}}
.t-photo::after{{content:"";position:absolute;left:0;right:0;bottom:0;height:{v(6)};background:var(--hue)}}
.t-type{{display:grid;place-items:center;background:radial-gradient(80% 70% at 50% 30%,#2F5A43,#16261E)}}
.bib-big{{position:relative;width:76%;height:76%;border-radius:{v(10)};display:flex;flex-direction:column;align-items:center;justify-content:center;
background:linear-gradient(180deg,#F5EDDD,#DCCAA9);box-shadow:inset 0 -4px 0 rgba(0,0,0,.12),0 0 0 2px #0A0F0D,0 10px 18px rgba(0,0,0,.6)}}
.bib-big::before{{content:"";position:absolute;left:0;right:0;top:12%;height:9%;background:var(--hue)}}
.bb-ini{{font:700 {v(64)}/1 var(--disp);color:#1F3D2E;margin-top:12%}}
.bb-yr{{font:700 {v(26)}/1 var(--num);color:#2C4A5E}}
.t-band{{display:flex;flex-direction:column;justify-content:space-between;gap:{v(4)};padding:{v(8)} {v(10)} {v(10)};min-height:0}}
.t-name{{font:700 {v(32)}/1.05 var(--disp);color:var(--ink);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
.t-row{{display:flex;align-items:center;justify-content:space-between;gap:{v(8)}}}
.cchip{{font:700 {v(22)}/1 var(--disp);color:#1F3D2E;padding:{v(6)} {v(12)};border-radius:{v(6)};background:linear-gradient(180deg,#F5EDDD,#DCCAA9);box-shadow:0 0 0 2px #0A0F0D,inset 0 -2px 0 rgba(0,0,0,.12);white-space:nowrap}}
.crest{{position:relative;flex:none;width:{v(46)};height:{v(50)};display:inline-block;line-height:0}}
.t-photo .crest{{position:absolute;right:{v(8)};top:{v(8)};width:{v(56)};height:{v(61)};filter:drop-shadow(0 4px 6px rgba(0,0,0,.7))}}
.crest svg{{width:100%;height:100%;overflow:visible}}
.cglow{{filter:blur(2.5px)}} .cbloom{{filter:blur(5px)}}
.holo-sweep{{position:absolute;inset:0;clip-path:polygon(30% 2%,70% 2%,97% 28%,97% 72%,70% 98%,30% 98%,3% 72%,3% 28%);mix-blend-mode:screen;
background:linear-gradient(110deg,transparent 30%,rgba(103,232,249,.55) 42%,rgba(245,241,234,.7) 50%,rgba(216,178,90,.6) 58%,transparent 70%) 0 0/300% 100%;
animation:sweep 6s linear infinite}}
@keyframes sweep{{from{{background-position:120% 0}}to{{background-position:-120% 0}}}}

.tpage .t-body{{padding:{v(16)} {v(20)};display:grid;grid-template-rows:minmax(0,1fr);min-height:0;overflow:hidden}}
.tp{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:{v(18)};align-items:stretch;min-height:0}}
.tp table.twin th{{padding:{v(4)} {v(6)}}}
.tp table.twin{{height:calc(100% - {v(40)});font-size:{v(24)}}}
.tp table.twin td{{padding:0 {v(6)}}}
.tp[hidden]{{display:none}}

@media (prefers-reduced-motion: reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
"""

JS = r"""
(function(){
const board=document.querySelector('.board');
const order=DATA.order;let cur=null;
function show(id){document.querySelectorAll('.dpage').forEach(p=>p.hidden=true);board.classList.add('open');
  const p=document.getElementById('d-'+id);if(!p)return;p.hidden=false;cur=id;paginate(p,0);
  const i=order.indexOf(id);p.querySelectorAll('[data-step]').forEach(b=>{const j=i+ +b.dataset.step;b.disabled=(i<0||j<0||j>=order.length);});
  const f=p.querySelector('[data-close]');if(f)f.focus();}
function close(){document.querySelectorAll('.dpage').forEach(p=>p.hidden=true);board.classList.remove('open');
  const back=cur&&document.querySelector('[data-open="'+cur+'"]');cur=null;document.getElementById('all-table').setAttribute('aria-pressed','false');if(back)back.focus();}
document.querySelectorAll('[data-open]').forEach(el=>{el.addEventListener('click',()=>show(el.dataset.open));
  el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show(el.dataset.open);}});});
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',close));
document.querySelectorAll('[data-step]').forEach(b=>b.addEventListener('click',()=>{const i=order.indexOf(cur);const j=i+ +b.dataset.step;if(j>=0&&j<order.length)show(order[j]);}));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&cur)close();});
document.getElementById('all-table').addEventListener('click',function(){show('table');this.setAttribute('aria-pressed','true');});
document.querySelectorAll('[data-tp]').forEach(b=>b.addEventListener('click',()=>{const n=b.dataset.tp;
  document.querySelectorAll('[data-tp]').forEach(x=>x.setAttribute('aria-pressed',x===b?'true':'false'));
  document.querySelectorAll('[data-tp-page]').forEach(p=>p.hidden=(p.dataset.tpPage!==n));}));
// table twins
document.querySelectorAll('[data-twin]').forEach(b=>b.addEventListener('click',()=>{const w=b.closest('.chartwell');
  const on=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',on?'true':'false');b.textContent=on?'Chart':'Table';
  w.querySelector('.cw-chart').hidden=on;w.querySelector('.cw-table').hidden=!on;w.closest('.d-left').classList.toggle('twin-on',on);}));
// finish-count chips: how often, cyan to pink by z within the page
const TEND=['#00BFB2','#22D3EE','#67E8F9','#A5F3FC','#BFC5D2','#FBCFE8','#F9A8D4','#F57DBF','#F5559C'];
function stepz(z){const a=Math.abs(z);let k=0;[0.25,0.75,1.25,2].forEach(c=>{if(a>=c)k++;});return z>=0?4+k:4-k;}
document.querySelectorAll('.dpage').forEach(p=>{const cs=[...p.querySelectorAll('.nchip')];if(!cs.length)return;
  const ns=cs.map(c=>+c.dataset.n);const mu=ns.reduce((a,b)=>a+b,0)/ns.length;const sd=Math.sqrt(ns.reduce((a,b)=>a+(b-mu)**2,0)/ns.length)||1;
  cs.forEach(c=>{const z=(+c.dataset.n-mu)/sd;c.style.background=TEND[stepz(z)];c.title='How often against the others on this page: z '+z.toFixed(2);});});
// tile paging
const PER=3;
function paginate(p,pg){const ts=[...p.querySelectorAll('.tile')];if(!ts.length)return;const pages=Math.ceil(ts.length/PER);
  pg=Math.max(0,Math.min(pages-1,pg));p.dataset.pg=pg;
  ts.forEach((t,i)=>t.hidden=!(i>=pg*PER&&i<(pg+1)*PER));
  const lab=p.querySelector('.pg-lab');if(lab)lab.textContent='Page '+(pg+1)+' of '+pages;
  p.querySelectorAll('[data-pg]').forEach(b=>{const j=pg+ +b.dataset.pg;b.disabled=(j<0||j>=pages);});}
document.querySelectorAll('[data-pg]').forEach(b=>b.addEventListener('click',()=>{const p=b.closest('.dpage');paginate(p,(+p.dataset.pg||0)+ +b.dataset.pg);}));
// faces: show only the discs that fit whole
function fit(){document.querySelectorAll('.plate .faces').forEach(f=>{const fs=[...f.querySelectorAll('.face')];fs.forEach(x=>x.classList.remove('cut'));
  f.style.justifyContent='flex-start';
  const right=f.getBoundingClientRect().right;fs.forEach(x=>{if(x.getBoundingClientRect().right>right+0.5)x.classList.add('cut');});
  f.style.justifyContent='';});}
fit();window.addEventListener('resize',fit);document.fonts&&document.fonts.ready.then(fit);
window.addEventListener('load',fit);
})();
"""


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "eras_A.html").write_text(with_phone(build(), "eras_A").replace("</body>", "<script>" + FRAME_JS + "</script></body>"), encoding="utf-8")
    print("wrote", OUT / "eras_A.html")
