"""Printable card, look B "the race plate" (issue #6, item 10): one US-letter landscape page for an inductee's family to
frame, in the dashboard's own look. The style block, the seven-segment race clocks, the plates, the bib and the crests
are read from build/variants/times_A.template.html (tools/build_boston.times_a_parts plus the template's crest script),
never copied, so the card never drifts from the dashboard.

Every part is the inductee's own (the owner: each card unique to them, not names swapped):
  accent colours   the logo colours of the race they ran most (tools/race_logos.colours_for), else Hall blue and sand
  headline         the first line of the card's "notable" list that fits two lines
  emblem           their strongest runner type (card "archetypes") as a crest, and their signature race with its years
  place            a Maine outline with their hometown marked (data/maine_outline.geojson, data/maine_towns.json)
  story            the card's story where there is one, otherwise highlights from "notable"
  bests            lifetime bests from the Hall's story (card results read from the bio), as race clocks
  numbers          race miles, finishes and age-group wins (data/metrics.json), Boston finishes and best Boston time
  career curve     age grade by age (data/career.json): every race as a dot, the typical line through them

    python -X utf8 tools/print_card_B.py              Bob Payne (157)
    python -X utf8 tools/print_card_B.py --pid 434    any inductee; writes build/print/B/<pid>.html, .pdf and .png
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from bob_review import race_key
from build_boston import VAR, times_a_parts
from race_logos import colours_for

DATA = ROOT / "data"
OUT = ROOT / "build" / "print" / "B"
HALL_BLUE, SAND = "#2384BD", "#DDC4A5"
WANT = ["Mile", "5K", "10K", "Half marathon", "Marathon"]
TYPE_ORDER = ["Olympian", "Trials Qualifier", "Record Setter", "Champion", "Trailblazer"]
BADGE_RANK = ["Olympic Torchbearer", "Founder", "Olympian", "Another Hall of Fame", "National Champion", "Chair",
              "All-American", "New England Champion", "State Champion", "Record Setter", "Course Record", "Board"]
EVIDENCE_WORDS = {"founder": "Founder", "race_director": "Race director", "coach": "Coach", "olympian": "Olympian"}


def rj(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def clock(s) -> str:
    s = round(s)
    h, m, x = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{x:02d}" if h else f"{m}:{x:02d}"


def crest_js() -> str:
    """The template's crest drawing (shapes, glyphs, hues, crestSVG, ribbonLabel), read as it stands."""
    t = (VAR / "times_A.template.html").read_text(encoding="utf-8")
    return t[t.index("/* ---------- the crests"):t.index("let crestPage")]


def photo_data(card) -> str | None:
    """The card's first local photo (for Bob Payne, the 1984 torch photo) as a base64 JPEG, about print size."""
    for ph in card.get("photos") or []:
        p = DATA / ph["url"]
        if ph.get("local") and p.exists():
            from PIL import Image
            im = Image.open(p).convert("RGB")
            im.thumbnail((1400, 1400))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=86, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    return None


def lifetime_bests(card) -> list[dict]:
    """Bests from the Hall's story: the card's best entry where it was read from the bio by the sentence reader,
    otherwise the fastest plausible bio time at that distance (the sentence reader first, the pattern reader after)."""
    by = defaultdict(list)
    for r in card.get("results") or []:
        if (r.get("source") or "").startswith("bio") and r.get("plausible", True) and r.get("time_s") and r.get("distance_text"):
            by[r["distance_text"]].append(r)

    def pick(d):
        b = (card.get("best") or {}).get(d)
        if b and b.get("source") == "bio (Claude)":
            return b
        rows = [r for r in by.get(d, []) if r["source"] == "bio (Claude)"] or by.get(d, [])
        return min(rows, key=lambda r: r["time_s"]) if rows else None

    out = [(d, pick(d)) for d in WANT]
    out = [(d, b) for d, b in out if b]
    if len(out) < 3:  # few of the five: the story's other distances, longest first
        extra = sorted((d for d in by if d not in WANT), key=lambda d: -max(r.get("distance_km") or 0 for r in by[d]))
        out += [(d, pick(d)) for d in extra][:5 - len(out)]
    res = []
    for d, b in out:
        where = (b.get("event") or "").strip()
        if b.get("year") and str(b["year"]) not in where:
            where = f"{where}, {b['year']}" if where else str(b["year"])
        res.append({"dist": d, "time": clock(b["time_s"]), "where": where})
    return res


def signature_race(pid, card):
    """(name, years, colours): the race they ran most in the results volumes and magazines; Boston when none."""
    p = DATA / "variants" / "times" / f"{pid}.json"
    vf = rj(p).get("volume_finishes", []) if p.exists() else []
    cnt, yrs, titles = Counter(), defaultdict(set), defaultdict(Counter)
    for f in vf:
        r = (f.get("race") or "").strip()
        if not r or r.startswith("("):
            continue
        k = race_key(r)
        cnt[k] += 1
        titles[k][r] += 1
        if f.get("year"):
            yrs[k].add(f["year"])
    def named(k, title):  # a race's own name, not a bare distance or a date line from a magazine page
        bare = re.sub(r"\b(\d+(\.\d+)?\s*(k|km|m|mi|mile|miles|miler)|half|marathon|road|race|run|the)\b", "", k).strip()
        return len(bare) >= 3 and not re.match(r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d", title, re.IGNORECASE)
    cnt = Counter({k: n for k, n in cnt.items() if len(yrs[k]) >= 2 and named(k, titles[k].most_common(1)[0][0])})
    if cnt:
        k = max(cnt, key=lambda k: (len(yrs[k]), cnt[k]))
        title = titles[k].most_common(1)[0][0]
        return tidy(title), len(yrs[k]) or cnt[k], colours_for(title)
    bos = card.get("boston") or []
    if bos:
        return "Boston Marathon", len({b["race_year"] for b in bos}), colours_for("Boston Marathon")
    return None, 0, None


SMALL = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to"}


def tidy(n: str) -> str:
    n = re.sub(r"^(?:(?:19|20)\d\d\s+)?(?:\d{1,2}(?:st|nd|rd|th)\.?\s+)?(?:annual\s+)?", "", n.strip(), flags=re.IGNORECASE)
    if n != n.upper():
        return n
    w = n.lower().split()
    s = " ".join(x if i and x in SMALL else x[:1].upper() + x[1:] for i, x in enumerate(w))
    return re.sub(r"(\d+)k\b", r"\1K", s)


def accents(col) -> list[str]:
    hexes = []
    for k in ("primary", "secondary", "accent"):
        c = (col or {}).get(k)
        if c:
            hexes.append(c.get("lightened") or c["hex"])
    hexes = [h for h in hexes if not h.upper().startswith(("#FFF", "#FEF", "#E8D", "#C2B"))] or hexes  # near-white tints read as sand
    if not hexes:
        return [HALL_BLUE, SAND]
    if len(hexes) == 1:
        hexes.append(SAND)
    return hexes[:2]


def runner_type(card):
    arch = card.get("archetypes") or []
    for name in TYPE_ORDER:
        for a in arch:
            if a["name"] == name:
                return a
    return arch[0] if arch else None


def type_words(a) -> str:
    ev = []
    for e in a.get("evidence") or []:
        ev.append(EVIDENCE_WORDS.get(e, e.replace("_", " ")).lower())
    w = " and ".join(dict.fromkeys(ev[:2]))
    return w[:1].upper() + w[1:]


def maine_map(card):
    """The Maine outline as an SVG path in a 100-wide box, and the hometown's point in it."""
    g = rj(DATA / "maine_outline.geojson")
    x0, y0, x1, y1 = g["bbox"]
    k = math.cos(math.radians((y0 + y1) / 2))
    W = 100.0
    s = W / ((x1 - x0) * k)
    H = (y1 - y0) * s
    P = lambda lon, lat: ((lon - x0) * k * s, (y1 - lat) * s)
    d = []
    for f in g["features"]:
        geo = f["geometry"]
        polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
        for poly in polys:
            ring = [P(*c) for c in poly[0]]
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            if (max(xs) - min(xs)) * (max(ys) - min(ys)) < 0.6:  # the smallest islands are below a printed dot
                continue
            pts, last = [], None
            for x, y in ring:
                q = (round(x, 1), round(y, 1))
                if q != last:
                    pts.append(q)
                    last = q
            d.append("M" + "L".join(f"{x},{y}" for x, y in pts) + "Z")
    town = None
    ht = (card.get("hometown") or {}).get("town")
    if ht:
        towns = {t["name"].lower(): t for t in rj(DATA / "maine_towns.json")["towns"]}
        tries = [ht, re.sub(r"\s*\(.*?\)", "", ht)] + re.findall(r"\((.*?)\)", ht)
        for t in tries:
            hit = towns.get(t.strip().lower())
            if hit:
                x, y = P(hit["lon"], hit["lat"])
                town = {"x": round(x, 1), "y": round(y, 1), "name": hit["name"]}
                break
    return {"d": "".join(d), "w": W, "h": round(H, 1), "town": town}


def career(pid, heat, cuts):
    c = rj(DATA / "career.json")
    allg = [p["grade"] for v in c.values() for p in v["points"]]
    mean, sd = st.mean(allg), st.stdev(allg)
    me = c.get(str(pid))
    if not me or len(me["points"]) < 5:
        return None
    by = defaultdict(list)
    for p in me["points"]:
        by[p["age"]].append(p["grade"])
    typ = [{"age": a, "g": st.median(v)} for a, v in sorted(by.items()) if len(v) >= 2]

    def hz(g):
        z, i = (g - mean) / sd, 0
        while i < len(cuts) and z >= cuts[i]:
            i += 1
        return heat[i]
    pts = [{"age": p["age"], "g": p["grade"], "h": hz(p["grade"])} for p in me["points"]]
    best = max(me["points"], key=lambda p: p["grade"])
    return {"pts": pts, "typ": typ, "n": len(pts), "best": {"age": best["age"], "g": best["grade"]},
            "green": hz(mean + 1.5 * sd), "mid": hz(mean)}


def sources_line(card, met, sig, col, mp, cur) -> str:
    s = ["the Hall's inductee page"]
    src = [x[7] or "" for x in (met or {}).get("sources") or []]
    if any("Results Project" in x for x in src):
        s.append("Results Project volumes")
    if any(re.search(r"Running|Journal|Magazine", x) for x in src) or card.get("n_magazine_finishes"):
        s.append("Maine running magazines (Digital Maine)")
    bos = sorted({re.split(r",\s*page\b", b.get("source") or "")[0] for b in card.get("boston") or [] if b.get("source")})
    s += sorted({"B.A.A. Boston results" if b.startswith("B.A.A.") else b for b in bos
                 if b and "Magazine" not in b and "Maine Running" not in b})
    if cur:
        s.append("2025 age-grading standards")
    if col:
        s.append(f"{sig} logo colours")
    if mp.get("town"):
        s.append("US Census map")
    return "Sources: " + "; ".join(s) + "."


def payload(pid: int) -> dict:
    css, seg_js, heat, cuts = times_a_parts()
    cards = {c["page_id"]: c for c in rj(DATA / "cards.json")["cards"]}
    card = cards[pid]
    met = next((p for p in rj(DATA / "metrics.json")["people"] if p["page_id"] == pid), {})
    tot = met.get("total") or {}
    bos = [b for b in card.get("boston") or [] if b.get("official_s") or b.get("net_s")]
    bt = [b.get("official_s") or b.get("net_s") for b in bos]
    nums = []
    if (tot.get("finishes") or 0) >= max(5, len(bos)):
        if tot.get("miles"):
            nums.append({"v": f"{round(tot['miles']):,}", "l": "race miles"})
        nums.append({"v": f"{tot['finishes']:,}", "l": "finishes"})
    if tot.get("age_group_wins"):
        nums.append({"v": f"{tot['age_group_wins']:,}", "l": "age-group wins"})
    if bos:
        nums.append({"v": str(len(bos)), "l": "Boston finishes"})
    sig, sig_years, col = signature_race(pid, card)
    acc = accents(col)
    ht = card.get("hometown") or {}
    home = f"{ht['town']}, {'Maine' if (ht.get('state') or 'ME') == 'ME' else ht['state']}" if ht.get("town") else ""
    badges = sorted(card.get("badges") or [], key=lambda b: BADGE_RANK.index(b["name"]) if b["name"] in BADGE_RANK else 99)
    rt = runner_type(card)
    story = None
    if card.get("stories"):
        s0 = card["stories"][0]
        story = {"title": s0.get("title") or "", "text": s0.get("summary") or "", "quote": s0.get("quote") or ""}
    mp = maine_map(card)
    cur = career(pid, heat, cuts)
    return {"css": css, "seg": seg_js, "data": {
        "pid": pid, "name": card["name"], "class_year": card.get("class_year"), "home": home or (card.get("occupation") or ""),
        "photo": photo_data(card), "photo_alt": next((p.get("alt") for p in card.get("photos") or [] if p.get("alt")), "") or f"Photo of {card['name']}",
        "badges": [{"name": b["name"], "hue": b["hue"], "why": b.get("why") or ""} for b in badges],
        "type": {"name": rt["name"], "hue": rt["hue"], "words": type_words(rt)} if rt else None,
        "sig": {"name": sig, "years": sig_years} if sig else None, "acc": acc,
        "notable": card.get("notable") or [], "story": story, "bests": lifetime_bests(card), "nums": nums,
        "boston_best": clock(min(bt)) if bt else None, "map": mp, "curve": None,   # the owner, 2026-11-30: "Dont show that chart here"; its room goes to the story
        
        "sources": sources_line(card, met, sig, col, mp, cur)}}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>@@TITLE@@, Maine Running Hall of Fame</title>
<style>
@@CSS@@
</style>
<style>
/* ---------- the printed card: US letter landscape, 0.4 in margins; print floors 14 pt text, 28 pt key numbers ---------- */
@page { size: 11in 8.5in; margin: 0; }
html, body { width: 11in; height: 8.5in; overflow: hidden; }
body { font: 600 14pt/1.25 var(--body); -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.card { --a1: @@A1@@; --a2: @@A2@@; --g: 10px; position: relative; width: 11in; height: 8.5in; padding: 0.4in;
  display: flex; flex-direction: column; gap: var(--g); }
.card::before { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: radial-gradient(7in 4in at 100% 0%, color-mix(in srgb, var(--a1) 24%, transparent), transparent 70%),
              radial-gradient(5in 4in at 0% 100%, color-mix(in srgb, var(--a2) 13%, transparent), transparent 70%); }
.card > * { position: relative; min-width: 0; }
.panel.acc { box-shadow: inset 0 1px 0 rgba(255,255,255,.10), inset 0 0 0 1px color-mix(in srgb, var(--a1) 50%, transparent),
  0 18px 36px rgba(0,0,0,.48), 0 2px 0 rgba(0,0,0,.4); }
.card .brk { --c1: var(--ink2); --c2: var(--a1); --L: 18px; }
.rail-t { display: flex; align-items: center; gap: 9px; font: 700 14pt/1 var(--body); letter-spacing: .06em;
  text-transform: uppercase; color: var(--ink2); white-space: nowrap; }
.rail-t::before { content: ""; flex: none; width: 6px; height: 1.05em; border-radius: 3px; background: linear-gradient(180deg, var(--a1), var(--a2)); }

/* the banner: the headline in the race's colours */
.head { flex: none; padding: 8px 22px 9px 30px; overflow: hidden;
  background-image: repeating-linear-gradient(135deg, rgba(233,221,200,.05) 0 2px, transparent 2px 9px),
    linear-gradient(180deg, rgba(233,221,200,.07), rgba(233,221,200,0) 28%), linear-gradient(160deg, #22302c 0%, #18221f 60%, #172024 100%); }
.head::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 10px; border-radius: var(--r) 0 0 var(--r);
  background: linear-gradient(180deg, var(--a1), var(--a2)); box-shadow: 0 0 16px color-mix(in srgb, var(--a1) 70%, transparent); }
/* the banner: a raised Hall medallion, the Hall's name in spaced capitals over finish tape, the class year on a pinned bib */
.head { display: grid; grid-template-columns: auto minmax(0,1fr) auto; align-items: center; gap: 18px; padding: 10px 18px 14px 30px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.22), inset 0 -10px 18px rgba(0,0,0,.35), 0 10px 22px rgba(0,0,0,.55),
    0 0 0 1px color-mix(in srgb, var(--a1) 45%, transparent), 0 0 26px color-mix(in srgb, var(--a1) 28%, transparent); }
.head::after { content: ""; position: absolute; left: 12px; right: 12px; top: 2px; height: 42%; border-radius: var(--r) var(--r) 40% 40%;
  background: linear-gradient(rgba(255,255,255,.10), rgba(255,255,255,0)); pointer-events: none; }
.medal { width: 64px; height: 64px; border-radius: 50%; display: grid; place-items: center; position: relative;
  background: radial-gradient(circle at 34% 28%, #fbf3e3 0, #E9DDC8 26%, var(--a2) 64%, color-mix(in srgb, var(--a2) 60%, #000) 100%);
  box-shadow: 0 0 0 3px #0a0f10, 0 0 0 5px var(--a1), 0 0 18px color-mix(in srgb, var(--a1) 70%, transparent),
    inset 0 -5px 9px rgba(0,0,0,.35), inset 0 3px 3px rgba(255,255,255,.65), 0 6px 12px rgba(0,0,0,.6); }
.medal svg { width: 54px; height: 54px; }
.hof { display: grid; gap: 5px; min-width: 0; }
.hof b { display: block; overflow: hidden; font: 700 25pt/1 var(--disp); letter-spacing: .14em; text-transform: uppercase; color: var(--ink); white-space: nowrap;
  text-shadow: 0 2px 0 rgba(0,0,0,.55), 0 0 18px color-mix(in srgb, var(--a1) 45%, transparent); }
.hof .split { display: block; height: 3px; width: 100%;
  background: linear-gradient(90deg, var(--a1) 0 50%, var(--a2) 50% 100%); border-radius: 2px; box-shadow: 0 0 8px color-mix(in srgb, var(--a1) 60%, transparent); }
.hof .tape { display: block; height: 10px; width: 100%; border-radius: 2px;
  background: repeating-conic-gradient(#F3EBDC 0 25%, #14201B 0 50%) 0 0/10px 10px; box-shadow: inset 0 2px 0 rgba(0,0,0,.4); }
.hbib { position: relative; display: grid; justify-items: center; padding: 10px 22px 7px; border-radius: 8px; border-top: 10px solid var(--a1);
  color: #14201B; background: repeating-linear-gradient(0deg, rgba(120,95,60,.05) 0 2px, transparent 2px 5px), linear-gradient(#F4ECDD, #E2D3BA);
  box-shadow: 0 0 0 1px rgba(0,0,0,.45), 0 8px 16px rgba(0,0,0,.6), inset 0 1px 0 rgba(255,255,255,.7); transform: rotate(-2deg); }
.hbib small { font: 700 14pt/1 var(--body); letter-spacing: .12em; text-transform: uppercase; }
.hbib strong { font: 700 30pt/1 var(--num); font-variant-numeric: tabular-nums; }
.hbib i { position: absolute; width: 8px; height: 8px; border-radius: 50%; background: #8B949C; box-shadow: inset 0 1px 1px rgba(0,0,0,.6); }
.hbib i:nth-of-type(1) { left: 6px; top: 4px; } .hbib i:nth-of-type(2) { right: 6px; top: 4px; }
.hbib i:nth-of-type(3) { left: 6px; bottom: 6px; } .hbib i:nth-of-type(4) { right: 6px; bottom: 6px; }

.body { flex: 1 1 0; min-height: 0; display: flex; gap: var(--g); }
.left { flex: 0 0 272px; min-width: 0; display: flex; flex-direction: column; gap: var(--g); min-height: 0; }
.rest { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; gap: var(--g); min-height: 0; }
.mid { flex: 1 1 0; min-height: 0; display: flex; gap: var(--g); }

/* the photo leads; the bib name plate (with the Maine map) under it */
.photo { flex: 1 1 0; overflow: hidden; padding: 0; min-height: 0; }
.photo img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 22%; border-radius: var(--r); }
.photo::after { content: ""; position: absolute; inset: 0; border-radius: var(--r); pointer-events: none;
  box-shadow: inset 0 0 0 1px rgba(233,221,200,.25), inset 0 -60px 60px -30px rgba(10,16,14,.5); }
.plateb { flex: none; position: relative; color: var(--k); border-radius: 14px; padding: 20px 18px 14px;
  background: linear-gradient(180deg, #fbf7ee, #efe6d4); box-shadow: 0 0 0 3px rgba(10,18,34,.85), 0 14px 24px rgba(0,0,0,.55), inset 0 -4px 0 rgba(0,0,0,.08);
  transform: rotate(-.6deg); }
.plateb::before { content: ""; position: absolute; inset: 0; border-radius: 14px; pointer-events: none;
  background: radial-gradient(circle at 13px 24px, #2a2f33 0 4px, #a7afb6 4px 6.5px, transparent 7px),
    radial-gradient(circle at calc(100% - 13px) 24px, #2a2f33 0 4px, #a7afb6 4px 6.5px, transparent 7px),
    radial-gradient(circle at 13px calc(100% - 13px), #2a2f33 0 4px, #a7afb6 4px 6.5px, transparent 7px),
    radial-gradient(circle at calc(100% - 13px) calc(100% - 13px), #2a2f33 0 4px, #a7afb6 4px 6.5px, transparent 7px); }
.plateb .stripe { position: absolute; left: 0; right: 0; top: 0; height: 11px; border-radius: 14px 14px 0 0;
  background: linear-gradient(90deg, var(--ever) 0 60%, var(--a1) 60% 83%, var(--a2) 83%); }
.plateb .org { font: 800 14pt/1.1 var(--body); letter-spacing: .02em; text-transform: uppercase; color: #1F3D2E; text-align: center; }
.plateb h1 { font: 700 32pt/1.04 var(--disp); text-align: center; margin: 4px 0 6px; color: var(--k); }
.plateb .row { display: flex; align-items: center; gap: 12px; border-top: 3px dashed rgba(10,18,34,.35); padding-top: 8px; }
.plateb .who2 { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.plateb .cls { font: 800 30pt/1 var(--num); font-stretch: condensed; font-variant-numeric: tabular-nums; white-space: nowrap; }
.plateb .cls small { font: 700 14pt/1 var(--body); color: #2C4A5E; margin-right: 8px; font-stretch: normal; }
.plateb .home { font: 700 15pt/1.15 var(--body); color: #2C4A5E; }
.plateb .mapb { flex: none; }
.plateb .mapb svg { display: block; height: 84px; width: auto; overflow: visible; }

/* no photo: the bib carries the whole column */
.bigplate { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; justify-content: safe center; padding: 34px 22px 22px; overflow: hidden; }
.bigplate h1 { font-size: 44pt; margin: 22px 0 22px; }
.bigplate .row { flex-direction: column; text-align: center; padding-top: 18px; }
.bigplate .who2 { align-items: center; }
.bigplate .cls { font-size: 66pt; }
.bigplate .cls small { display: block; margin: 0 0 6px; font-size: 16pt; }
.bigplate .home { font-size: 18pt; }
.bigplate .mapb svg { height: 150px; margin-top: 10px; }

/* the emblem: runner type, badges and the signature race */
.emblem { flex: none; padding: 8px 14px 10px; display: flex; align-items: stretch; gap: 12px; overflow: hidden; }
.crestrow { flex: none; display: flex; align-items: flex-end; gap: 8px; }
.emtext { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 8px; }
.crestrow .grp { display: flex; flex-direction: column; align-items: center; gap: 4px; }
.crestrow .grp + .grp { border-left: 2px solid rgba(233,221,200,.14); padding-left: 10px; }
.crestrow .set { display: flex; align-items: flex-end; gap: 4px; }
.card .crest .cw { width: var(--cw, 64px); }
.card .crest.hero .cw { --cw: 78px; }
.crestrow .grp:only-child .crest.hero .cw { --cw: 96px; }
.card .ribbon { margin-top: -11px; font: 700 14pt/1.02 var(--num); padding: 5px 13px 6px; }
.tw { font: 600 14pt/1.2 var(--body); color: var(--ink2); }
.emtext { min-width: 200px; }
.tw b { color: var(--ink); }
.sigl { display: flex; flex-direction: column; gap: 4px; padding: 7px 10px 8px; border-radius: 12px; }
.sigl .sgr { display: flex; align-items: center; gap: 10px; }
.sigl .flag { flex: none; width: 30px; height: 30px; }
.sigl b { font: 800 28pt/1 var(--num); font-stretch: condensed; color: var(--ink); }
.sigl span { font: 700 14pt/1.15 var(--body); color: var(--ink); }
.sigl span em { font-style: normal; color: var(--ink2); }

/* story or highlights */
.story { flex: 1 1 0; min-height: 0; padding: 8px 16px 8px; display: flex; flex-direction: column; gap: 4px; overflow: hidden; }
.story .tt { font: 700 17pt/1.15 var(--disp); padding-left: 14px; border-left: 6px solid var(--a1); border-radius: 2px; }
.story p { font: 600 var(--sf, 14pt)/1.27 var(--body); color: var(--ink); }
.story q { display: block; font: 700 italic var(--sf, 14pt)/1.27 var(--disp); color: var(--ink); padding-left: 14px; border-left: 5px solid var(--a1); }
.story ul { list-style: none; display: flex; flex-direction: column; gap: 7px; }
.story li { font: 600 14pt/1.25 var(--body); padding-left: 22px; position: relative; }
.story li::before { content: ""; position: absolute; left: 2px; top: .4em; width: 10px; height: 10px; transform: rotate(45deg);
  background: var(--a1); box-shadow: 0 0 0 2px #0a0f10; }

/* bests as race clocks */
.bests { flex: none; display: flex; align-items: stretch; gap: 12px; padding: 0 12px 0 0; overflow: hidden; }
.bests .finish { flex: none; width: 16px; border-radius: 16px 0 0 16px; background-size: 16px 16px; }
.bests .bin { flex: 1 1 0; min-width: 0; display: flex; flex-direction: column; gap: 5px; padding: 7px 0 8px; }
.blist { display: flex; justify-content: space-between; align-items: flex-end; gap: 4px; }
.brow { display: flex; flex-direction: column; align-items: center; gap: 4px; }
.brow .sign { font: 700 14pt/1 var(--body); padding: 5px 10px 6px; }
.brow .clockcap { --dh: 40px; padding: 4px 5px; }
.brow .wh { font: 600 14pt/1.1 var(--body); color: var(--ink2); text-align: center; }
.few .blist { justify-content: center; gap: 40px; }
.few .brow { flex-direction: row; gap: 16px; }
.few .brow .clockcap { --dh: 52px; }

/* the career curve */
.curve { flex: 0 0 262px; min-height: 0; padding: 9px 12px 9px; display: flex; flex-direction: column; gap: 4px; }
.curve .fig { flex: 1 1 0; min-height: 0; }
.curve .fig svg { display: block; width: 100%; height: 100%; }
.curve .rd { font: 600 14pt/1.15 var(--body); color: var(--ink2); }
.curve .rd i { display: inline-block; width: 13px; height: 13px; border-radius: 50%; vertical-align: -1px; margin: 0 5px 0 0; box-shadow: 0 0 0 2px #0a0f10; }
.curve .rd i.dia { border-radius: 2px; transform: rotate(45deg); background: var(--sand); margin-left: 10px; }

/* key numbers */
.nums { flex: none; display: flex; gap: 4px; padding: 6px 6px; }
.num { flex: 1 1 auto; min-width: 0; padding: 2px 4px 4px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3px; }
.num + .num { border-left: 1px solid rgba(233,221,200,.12); }
.num b { font: 800 30pt/1 var(--num); font-stretch: condensed; font-variant-numeric: tabular-nums; color: var(--ink); }
.num span { font: 700 14pt/1.1 var(--body); color: var(--ink2); text-align: center; white-space: nowrap; }
.num .clockcap { --dh: 40px; padding: 3px 7px; }
.foot { flex: none; font: 600 14pt/1.25 var(--body); color: var(--ink2); padding: 0 4px; }
.hide { display: none !important; }
* { animation: none !important; }
</style></head>
<body>
<div class="card" id="card">
  <header class="head panel acc" id="head"></header>
  <div class="body">
    <aside class="left" id="left"></aside>
    <div class="rest">
      <section class="emblem panel acc" id="emblem"></section>
      <div class="mid">
        <section class="story panel" id="story"></section>
        <section class="curve panel" id="curve"><span class="rail-t">Age grade by age</span><div class="fig" id="fig"></div><div class="rd" id="rd"></div></section>
      </div>
      <section class="bests panel acc" id="bests"><div class="finish" aria-hidden="true"></div><div class="bin"><span class="rail-t">Lifetime bests</span><div class="blist" id="blist"></div></div></section>
      <section class="nums well" id="nums"></section>
    </div>
  </div>
  <footer class="foot" id="foot"></footer>
</div>
<script>
const D = @@DATA@@;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
@@SEG@@
@@CREST@@
HUE.blue = HUE.blue || "#8FB8EE"; HUE.coral = HUE.coral || "#F0907A";
const TYPE_LOOK = { "Olympian":["gem","rings"], "Trials Qualifier":["gem","watch"], "Record Setter":["gem","arrow"],
  "Champion":["shield","trophy"], "Trailblazer":["shield","star"], "Speed":["hex","watch"], "Mentor":["hex","people"],
  "Community Builder":["hex","people"], "Ironwill":["shield","flame"], "Endurance":["gem","flame"], "Hometown Hero":["shield","building"],
  "Masters Standout":["hex","trophy"], "Keeper of the Story":["hex","hall"], "Marathon Mainstay":["gem","watch"],
  "All-Weather":["hex","star"], "Hill Climber":["shield","arrow"] };
const crest = (look, hue, label, id, hero) => {
  const [shape, glyph] = look; const [lab, two] = ribbonLabel(label);
  return `<div class="crest${hero ? " hero" : ""}"><div class="cw">${crestSVG(shape, glyph, hue, id)}</div>
    <div class="ribbon${two ? " two" : ""}" style="--rh:${hue}">${lab}</div></div>`; };

/* the banner (the owner, 2026-11-29: "banner should be simpler, these should be details", "more polish and presence,
   pop, depth and character"): the Hall's name and the class year; the achievement lines go to the highlights below */
(function () {
  /* the Hall medallion: a Maine white pine in a laurel wreath (the owner, 2026-11-30, of the stick-figure runner: "terrible choice") */
  const runner = '<svg viewBox="0 0 48 48" aria-hidden="true"><g fill="#14201B"><ellipse cx="19.4" cy="42.9" rx="1.9" ry="4.9" transform="rotate(132 19.4 42.9)"/><ellipse cx="13.7" cy="40.4" rx="1.9" ry="4.9" transform="rotate(151 13.7 40.4)"/><ellipse cx="9.0" cy="36.2" rx="1.9" ry="4.9" transform="rotate(170 9.0 36.2)"/><ellipse cx="6.0" cy="30.7" rx="1.9" ry="4.9" transform="rotate(189 6.0 30.7)"/><ellipse cx="5.0" cy="24.5" rx="1.9" ry="4.9" transform="rotate(208 5.0 24.5)"/><ellipse cx="6.0" cy="18.3" rx="1.9" ry="4.9" transform="rotate(227 6.0 18.3)"/><ellipse cx="9.0" cy="12.8" rx="1.9" ry="4.9" transform="rotate(246 9.0 12.8)"/><ellipse cx="28.6" cy="42.9" rx="1.9" ry="4.9" transform="rotate(-132 28.6 42.9)"/><ellipse cx="34.3" cy="40.4" rx="1.9" ry="4.9" transform="rotate(-151 34.3 40.4)"/><ellipse cx="39.0" cy="36.2" rx="1.9" ry="4.9" transform="rotate(-170 39.0 36.2)"/><ellipse cx="42.0" cy="30.7" rx="1.9" ry="4.9" transform="rotate(-189 42.0 30.7)"/><ellipse cx="43.0" cy="24.5" rx="1.9" ry="4.9" transform="rotate(-208 43.0 24.5)"/><ellipse cx="42.0" cy="18.3" rx="1.9" ry="4.9" transform="rotate(-227 42.0 18.3)"/><ellipse cx="39.0" cy="12.8" rx="1.9" ry="4.9" transform="rotate(-246 39.0 12.8)"/><path d="M21.5 44.2q2.5 1.6 5 0" fill="none" stroke="#14201B" stroke-width="1.8" stroke-linecap="round"/><path d="M24 8.5l-5.2 7h3l-5.6 7h3.6l-6 7.4h20.4l-6-7.4h3.6l-5.6-7h3z"/><rect x="22.6" y="29.9" width="2.8" height="5.2" rx=".6"/><path d="M24 1.6l.9 1.9 2.1.3-1.5 1.5.4 2.1-1.9-1-1.9 1 .4-2.1-1.5-1.5 2.1-.3z"/></g></svg>';
  $("head").innerHTML = `<span class="medal">${runner}</span><span class="hof"><b>Maine Running Hall of Fame</b><span class="split"></span><span class="tape"></span></span>` +
    (D.class_year ? `<span class="hbib"><i></i><i></i><i></i><i></i><small>Class of</small><strong>${esc(D.class_year)}</strong></span>` : "");
  D.headline = null;
  // the Hall's name steps down (letter spacing first, then size) until it sits clear of the bib
  const t = document.querySelector(".hof b");
  let ls = 0.14, fs = parseFloat(getComputedStyle(t).fontSize);
  while (t.scrollWidth > t.clientWidth + 1 && ls > 0.04) { ls -= 0.02; t.style.letterSpacing = ls + "em"; }
  while (t.scrollWidth > t.clientWidth + 1 && fs > 19) { fs -= 1; t.style.fontSize = fs + "px"; }
})();

/* left: the photo and the bib name plate with the map, or the bib alone */
const M = D.map, TN = M.town;
const map = TN ? `<div class="mapb"><svg viewBox="-3 -3 ${M.w + 6} ${M.h + 6}" role="img" aria-label="Map of Maine with ${esc(TN.name)} marked">
    <path d="${M.d}" fill="#2F5A43" stroke="#1F3D2E" stroke-width="1" stroke-linejoin="round"/>
    <circle cx="${TN.x}" cy="${TN.y}" r="9" fill="none" stroke="#0A1222" stroke-width="2.6"/>
    <circle cx="${TN.x}" cy="${TN.y}" r="5" fill="${D.acc[0]}" stroke="#F5F1EA" stroke-width="1.6"/></svg></div>` : "";
const cls = D.class_year ? `<span class="cls"><small>Class of</small>${esc(D.class_year)}</span>` : "";
const home = D.home ? `<span class="home">${esc(D.home)}</span>` : "";
const plate = (big) => `<div class="plateb${big ? " bigplate" : ""}"><span class="stripe"></span><div class="org">Maine Running<br>Hall of Fame</div>
  <h1 id="name">${esc(D.name)}</h1><div class="row"><div class="who2">${cls}${home}</div>${map}</div></div>`;
$("left").innerHTML = D.photo
  ? `<div class="photo panel"><img src="${D.photo}" alt="${esc(D.photo_alt)}"><span class="brk"></span></div>${plate(false)}`
  : plate(true);

/* the name never breaks inside a word, and the bib never spills: smaller type until both hold */
(function () { const pl = document.querySelector(".plateb"), h = $("name"), big = pl.classList.contains("bigplate");
  const cl = pl.querySelector(".cls"), mp = pl.querySelector(".mapb svg");
  const bad = () => h.scrollWidth > h.clientWidth + 1 || (big && pl.scrollHeight > pl.clientHeight + 1);
  for (let pt = big ? 44 : 32; pt >= 24 && bad(); pt -= 2) h.style.fontSize = pt + "pt";
  for (let pt = 60; big && cl && pt >= 36 && bad(); pt -= 6) cl.style.fontSize = pt + "pt";
  for (let px = 130; big && mp && px >= 70 && bad(); px -= 20) mp.style.height = px + "px";
})();

/* the emblem: runner type crest, badge crests, the signature race */
const FLAG = `<svg class="flag" viewBox="0 0 48 48" aria-hidden="true"><path d="M10 44V5M10 7h28l-6 8 6 8H10" fill="none" stroke="${D.acc[0]}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
let em = "";
const groups = [];
if (D.type) groups.push(`<div class="grp"><span class="rail-t">Runner type</span><div class="set">${crest(TYPE_LOOK[D.type.name] || ["hex","star"], HUE[D.type.hue] || HUE.gold, D.type.name, "t", true)}</div></div>`);
const B = D.badges.filter(b => !D.type || b.name !== D.type.name).slice(0, 3);
if (B.length) groups.push(`<div class="grp"><span class="rail-t">${B.length > 1 ? "Badges" : "Badge"}</span><div class="set">${B.map((b, i) =>
  crest(BADGE_LOOK[b.name] || ["hex","star"], HUE[b.hue] || HUE.gold, b.name, "b" + i, false)).join("")}</div></div>`);
if (groups.length) em += `<div class="crestrow" id="crestrow">${groups.join("")}</div>`;
let et = "";
if (D.type && D.type.words && D.type.words.toLowerCase() !== D.type.name.toLowerCase()) et += `<div class="tw">${esc(D.type.words)}</div>`;
if (D.sig) et += `<div class="sigl well"><span class="rail-t">Signature race</span><div class="sgr">${FLAG}<b>${D.sig.years}</b><span>${D.sig.years === 1 ? "year" : "years"} at the ${esc(D.sig.name)}</span></div></div>`;
if (et) em += `<div class="emtext">${et}</div>`;
em += '<span class="brk"></span>';
$("emblem").innerHTML = em;
if (!groups.length && !D.sig) $("emblem").classList.add("hide");
/* as many badges as fit beside the runner type and the signature race */
(function () { const box = $("emblem"), etx = box.querySelector(".emtext");
  const tooWide = () => box.scrollWidth > box.clientWidth + 1 || (etx && etx.getBoundingClientRect().width < 200);
  const sets = box.querySelectorAll(".grp .set");
  const bset = (D.type && sets.length > 1) || (!D.type && sets.length) ? sets[sets.length - 1] : null;
  while (bset && bset.children.length > 1 && tooWide()) bset.lastElementChild.remove();
  if (bset && bset.children.length === 1) { const t = bset.parentElement.querySelector(".rail-t"); if (t) t.textContent = "Badge"; }
})();

/* bests as race clocks */
const few = D.bests.length <= 2;
$("bests").classList.toggle("few", few);
if (D.bests.length) {
  $("blist").innerHTML = D.bests.map(b => `<div class="brow"><span class="sign">${esc(b.dist)}</span>
    <span class="clockcap">${seg7(b.time, `${b.dist}, ${spoken(b.time)}`)}</span>${b.where && few ? `<span class="wh">${esc(b.where)}</span>` : ""}</div>`).join("");
} else $("bests").classList.add("hide");

/* key numbers */
let nums = D.nums.map(n => `<div class="num"><b>${esc(n.v)}</b><span>${esc(n.l)}</span></div>`).join("");
if (D.boston_best) nums += `<div class="num"><span class="clockcap">${seg7(D.boston_best, "Best Boston, " + spoken(D.boston_best))}</span><span>best Boston</span></div>`;
$("nums").innerHTML = nums;
if (!nums) $("nums").classList.add("hide");

/* the career curve */
function drawCurve() {
  const C = D.curve;
  $("rd").innerHTML = `<i style="background:${C.green}"></i>strongest races<i class="dia"></i>typical`;
  const fig = $("fig"), W = fig.clientWidth, H = fig.clientHeight, L = 50, R = 8, Tp = 8, Bt = 26, FS = 18.7;
  const ages = C.pts.map(p => p.age), a0 = Math.min(...ages) - 1, a1 = Math.max(...ages) + 1;
  // the scale holds every dot (no floor), and its labels are spaced so they never crowd (the owner's picture, 2026-11-29)
  const gs = C.pts.map(p => p.g), g0 = Math.max(0, Math.floor((Math.min(...gs) - 0.02) * 10) / 10), g1 = Math.min(1.05, Math.ceil((Math.max(...gs) + 0.02) * 10) / 10);
  const X = a => L + (a - a0) / (a1 - a0) * (W - L - R), Y = g => Tp + (1 - (g - g0) / (g1 - g0)) * (H - Tp - Bt);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Age grade by age, ${C.n} races">`;
  s += `<defs><clipPath id="plot"><rect x="${L}" y="${Tp}" width="${W - L - R}" height="${H - Tp - Bt}" rx="8"/></clipPath></defs>`;
  s += `<rect x="${L}" y="${Tp}" width="${W - L - R}" height="${H - Tp - Bt}" rx="8" fill="#0b1012" stroke="rgba(233,221,200,.10)"/>`;
  const px = (H - Tp - Bt) / (g1 - g0);
  const gstep = [0.1, 0.2, 0.25, 0.5].find(st => st * px >= FS * 1.6) || 0.5;
  for (let g = Math.ceil(g0 / gstep - 1e-9) * gstep; g <= g1 + 1e-9; g += gstep) { const y = Y(g);
    s += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="rgba(233,221,200,.13)"/><text x="${L - 6}" y="${y + 6}" text-anchor="end" fill="#DDC4A5" font-size="${FS}" font-family="Bahnschrift,Segoe UI" font-weight="700">${Math.round(g * 100)}%</text>`; }
  const step = (a1 - a0) > 24 ? 10 : 5;
  for (let a = Math.ceil(a0 / step) * step; a <= a1; a += step) s += `<text x="${X(a)}" y="${H - 4}" text-anchor="middle" fill="#DDC4A5" font-size="${FS}" font-family="Bahnschrift,Segoe UI" font-weight="700">${a}</text>`;
  const r = Math.max(3.5, Math.min(6, (W - L - R) / (a1 - a0) * 0.22));
  s += `<g clip-path="url(#plot)">`;
  C.pts.forEach((p, i) => { const jit = ((i * 37) % 9 - 4) * r * 0.2;
    s += `<circle cx="${(X(p.age) + jit).toFixed(1)}" cy="${Y(p.g).toFixed(1)}" r="${r}" fill="${p.h}" stroke="#0a0f10" stroke-width="1.4" opacity=".92"/>`; });
  let path = "", prev = null;
  for (const t of C.typ) { path += (prev !== null && t.age - prev === 1 ? "L" : "M") + `${X(t.age).toFixed(1)},${Y(t.g).toFixed(1)}`; prev = t.age; }
  if (path) s += `<path d="${path}" fill="none" stroke="#0a0f10" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><path d="${path}" fill="none" stroke="#DDC4A5" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`;
  s += "</g></svg>"; fig.innerHTML = s;
  $("curve").setAttribute("aria-label", `Age grade by age: ${C.n} graded races, age ${a0 + 1} to ${a1 - 1}`);
}
if (!D.curve) $("curve").classList.add("hide");

$("foot").innerHTML = esc(D.sources);
/* story, or highlights: as much as fits (a highlight about illness or death is left to the full story) */
const box = $("story");
if (D.story) {
  box.innerHTML = `${D.story.title ? "" : '<span class="rail-t">Story</span>'}<div class="tt">${esc(D.story.title)}</div><p id="sp">${esc(D.story.text)}</p>${D.story.quote ? `<q id="q">${esc(D.story.quote)}</q>` : ""}`;
  const over = () => box.scrollHeight > box.clientHeight + 1;
  for (const pt of [18, 17, 16, 15]) { box.style.setProperty("--sf", pt + "pt"); if (!over()) break; }
  if (over()) box.style.removeProperty("--sf");
  if (over() && $("q")) $("q").remove();
  /* still too long: end the story at its last clause that fits */
  let words = D.story.text.split(" ");
  while (over() && words.length > 8) { words.pop(); $("sp").textContent = words.join(" ").replace(/[,;:]?$/, "") + " …"; }
} else {
  const rest = D.notable.filter(n => n !== D.headline && !/\b(died|death|tuberculosis|wreck|illness|sick|injur\w*|could no longer|hospital)\b/i.test(n));
  box.innerHTML = `<span class="rail-t">Highlights</span><ul id="hlist"></ul>`;
  const ul = $("hlist");
  for (const n of rest) { const li = document.createElement("li"); li.textContent = n; ul.appendChild(li);
    if (box.scrollHeight > box.clientHeight + 1) li.remove(); }
  if (!ul.children.length) box.classList.add("hide");
  /* room to spare: larger type, down to the 14 pt floor */
  for (const pt of [19, 18, 17, 16, 15]) { ul.style.fontSize = pt + "pt"; ul.querySelectorAll("li").forEach(li => li.style.fontSize = pt + "pt");
    if (box.scrollHeight <= box.clientHeight + 1) break; }
  if (box.scrollHeight > box.clientHeight + 1) ul.querySelectorAll("li").forEach(li => li.style.fontSize = "");
}
if (D.curve) drawCurve();  /* last, so it measures its final box */
document.body.dataset.ready = "1";
</script>
</body></html>
"""


def build(pid: int) -> list[Path]:
    p = payload(pid)
    d = p["data"]
    html = (PAGE.replace("@@CSS@@", p["css"]).replace("@@SEG@@", p["seg"]).replace("@@CREST@@", crest_js())
            .replace("@@A1@@", d["acc"][0]).replace("@@A2@@", d["acc"][1]).replace("@@TITLE@@", d["name"])
            .replace("@@DATA@@", json.dumps(d, ensure_ascii=False).replace("<", "\\u003c")))
    OUT.mkdir(parents=True, exist_ok=True)
    h, pdf, png = OUT / f"{pid}.html", OUT / f"{pid}.pdf", OUT / f"{pid}.png"
    h.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1056, "height": 816}, device_scale_factor=2)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(h.as_uri())
        try:
            pg.wait_for_selector("body[data-ready='1']", state="attached", timeout=15000)
        except Exception:  # noqa: BLE001 (a timeout: report the page errors instead)
            raise SystemExit(f"{pid}: the card did not finish drawing: {errs}") from None
        pg.screenshot(path=str(png))
        pg.pdf(path=str(pdf), width="11in", height="8.5in", print_background=True, prefer_css_page_size=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        b.close()
    print(f"{d['name']} ({pid}): accents {d['acc']}, signature {d['sig']}, type {d['type'] and d['type']['name']}, "
          f"{len(d['bests'])} bests, curve {'yes' if d['curve'] else 'no'}, map {'yes' if d['map']['town'] else 'no'}")
    return [h, pdf, png]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pid", type=int, action="append", help="inductee page_id (repeat for more); default 157")
    a = ap.parse_args()
    for pid in a.pid or [157]:
        for f in build(pid):
            print(" ", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
