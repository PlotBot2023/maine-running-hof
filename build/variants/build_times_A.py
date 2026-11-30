"""Direction A "Race plates": one inductee's card, built for any of the 140 inductees from the data files.

Reads data/variants/times/<page_id>.json (counted finishes, bio times, Boston finishes; written by
mrhof/variant_data.py), data/cards.json (highlights, stories, about), data/metrics.json (miles, years raced, bests by
race type) and data/photo_versions.json (the enhanced photo and the link to the original). Copies a web-sized photo
into build/app/assets/<page_id>.jpg and writes build/app/times_A/<page_id>.html from times_A.template.html. Bob Payne
(157) is also written to build/variants/times_A.html, as before.
Run: python -X utf8 build/variants/build_times_A.py --pid 157     (one inductee; repeat --pid for more)
     python -X utf8 build/variants/build_times_A.py --all         (all 140)
     python -X utf8 build/variants/build_times_A.py               (Bob Payne, as before)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
ASSETS = HERE / "assets"
APP = ROOT / "build" / "app"
TIMES = DATA / "variants" / "times"
BOB = 157

# the result heat: steps at |z| 0.25, 0.75, 1.25, 2.0; faster than the field is green
HEAT_CUTS = [-2.0, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.0]
HEAT = ["#E8574F", "#F39B44", "#E9CD6B", "#F7EC94", "#FFFFFF", "#D1F2D3", "#90E199", "#6DC97A", "#389E4C"]
HEAT_WORDS = ["In the pack", "In the pack", "In the pack", "Near the middle", "Middle of the field",
              "Ahead of the middle", "Well ahead", "Far ahead", "Front of the field"]
# a finish whose field is not printed (and every Boston finish) wears a plain ocean chip, outside the heat
NEUTRAL = "#A9C6D6"
# the rarest badge leads; the first three are drawn as crests, the rest are paged
BADGE_RANK = ["Olympic Torchbearer", "Founder", "Olympian", "Another Hall of Fame", "National Champion", "Chair",
              "All-American", "New England Champion", "State Champion", "Record Setter", "Course Record", "Board"]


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
    return f"{n:,}{suf}"


SMALL = {"to", "the", "on", "of", "and", "for", "a", "in", "at"}
KEEP_CASE = {"l.l.bean": "L.L.Bean", "l/a": "L/A", "l-a": "L-A", "td": "TD", "ymca": "YMCA", "5k": "5K",
             "10k": "10K", "8k": "8K", "10m": "10 Mile"}


_LOGOS = None


def race_hue(title: str) -> str:
    """The race's own logo colour (tools/race_logos.py; lightened where it would not read on the dark ground), for a
    soft accent on its plate (the owner, 2026-11-29: "break up the green with some accents and details", "soft")."""
    global _LOGOS
    if _LOGOS is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("race_logos", ROOT / "tools" / "race_logos.py")
        _LOGOS = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LOGOS)
    c = _LOGOS.colours_for(title) or {}
    v = c.get("primary") or {}
    if v.get("lightened") or v.get("hex"):
        return v.get("lightened") or v.get("hex")
    # no logo found: one of the dashboard's own accents, always the same one for the same race
    soft = ["#2384BD", "#4A7891", "#DDC4A5", "#C8874A", "#D8B25E", "#5FA8A0"]
    key = re.sub(r"[^a-z]+", "", re.sub(r"\b(19|20)\d\d\b|\d+(st|nd|rd|th)|annual", "", title.lower()))
    return soft[sum(map(ord, key)) % len(soft)] if key else soft[0]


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
    # one line on the plate (the owner, 2026-11-29: "unorganized, uncentered, messy"): the words the plate already shows
    # (the distance sign, and that it is a race) come off the end; the full name stays in the hover note and the table
    if re.fullmatch(r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}", s):
        return (f"Race in {town}" if town else "Race, place not listed"), edition   # a date read as the race's name
    short = re.sub(r"\s+(Road Race|Road Run|Race|Run and Walk|and Walk|Walk|Run)$", "", s, flags=re.I) if len(s) > 24 else s
    short = re.sub(r"\s+(5K|10K|8K|5 Miler|4 Miler|10 Miler|\d+(\.\d+)? Mile[r]?)$", "", short, flags=re.I) if len(short) > 22 else short
    s = short.strip(" ,-") if len(short.strip(" ,-")) >= 6 else s
    return s or (f"Race in {town}" if town else "Race, place not listed"), edition


def age_words(row) -> str:
    g, p, n = row.get("age_group"), row.get("age_group_place"), row.get("age_group_field")
    if g and p and n:
        decade = g.split(" ")[0]
        return f"{ordinal(int(p))} of {int(n):,} in the {decade}s"
    if row.get("age"):
        return f"Age {row['age']}"
    return ""


def beat_words(beat: int, field: int) -> str:
    if field == 1:
        return "Sole finisher"
    if beat:
        return f"beat {beat:,} of {field:,}"
    return f"Ran in a field of {field:,}"


def build_finishes(vol, boston):
    """Every finish the file marks plausible becomes a plate (a repeated line is merged); Boston finishes join them."""
    seen, keep, set_aside, dupes, why = set(), [], 0, 0, {}
    for r in vol:
        if not r.get("plausible", True):
            set_aside += 1
            w = r.get("set_aside_why") or "set aside for checking"
            why[w] = why.get(w, 0) + 1
            continue
        key = (r["race"], r.get("date"), r["time_s"])
        if key in seen:
            dupes += 1
            continue
        seen.add(key)
        name, edition = tidy_name(r["race"], r.get("town") or "")
        z = r.get("z_vs_field")
        row = {
            "rc": race_hue(r["race"]),
            "name": name, "edition": edition, "raw": r["race"], "year": r.get("year"),
            "date": r.get("date") or "", "town": r.get("town") or "", "dist": r.get("distance") or "",
            "time": clock(r["time_s"]), "secs": r["time_s"], "age_words": age_words(r),
            "age": r.get("age"), "ag_first": r.get("age_group_place") == 1, "boston": False,
        }
        if z is not None and r.get("field"):
            step = heat_step(float(z))
            row.update(z=round(float(z), 2), heat=HEAT[step], heat_words=HEAT_WORDS[step], step=step,
                       beat_words=beat_words(r.get("beat") or 0, int(r["field"])), field=r["field"],
                       beat=r.get("beat") or 0)
        else:
            row.update(z=None, heat=NEUTRAL, heat_words="Finish on record", step=None,
                       beat_words="Finish on record", field=None, beat=0)
        keep.append(row)
    vol_boston_years = {f["year"] for f in keep if "boston" in f["raw"].lower()}
    bseen = set()
    for b in boston or []:
        t = b.get("official_s") or b.get("net_s")
        yr = b.get("race_year")
        if not t or yr in vol_boston_years or (yr, t) in bseen:
            continue
        bseen.add((yr, t))
        place, field = b.get("overall_place"), b.get("overall_field")
        if place and field:
            bw = f"{ordinal(int(place))} of {int(field):,}"
        elif place:
            bw = f"{ordinal(int(place))} across the line"
        else:
            bw = "Boston finisher"
        g, gp = b.get("age_group"), b.get("age_group_place")
        aw = f"{ordinal(int(gp))} in {g}" if g and gp else (f"Age {b['age']}" if b.get("age") else "")
        keep.append({
            "name": "Boston Marathon", "edition": "", "raw": f"Boston Marathon {yr}, {b.get('source') or ''}",
            "year": yr, "date": "", "town": "Boston", "dist": "Marathon", "time": clock(t), "secs": t,
            "age_words": aw, "age": b.get("age"), "ag_first": gp == 1, "boston": True,
            "z": None, "heat": NEUTRAL, "heat_words": "Boston Marathon finish", "step": None, "beat_words": bw,
            "field": field, "beat": 0,
        })
    return keep, set_aside, dupes, why


DIST_NAME = {"880": "Half mile", "800m": "800 meters", "1500m": "1500 meters", "Mile": "Mile", "1 mile": "Mile",
             "3200m": "3200 meters", "5K": "5K", "4 mile": "4 miles", "5 mile": "5 miles", "10K": "10K", "15K": "15K",
             "10 mile": "10 miles", "Half marathon": "Half marathon", "Marathon": "Marathon", "2 mile": "2 miles",
             "3 mile": "3 miles", "8K": "8K", "3000m": "3000 meters", "5000m": "5000 meters",
             "10,000m": "10,000 meters", "10000m": "10,000 meters", "1600m": "1600 meters", "100m": "100 meters",
             "200m": "200 meters", "400m": "400 meters", "1000m": "1000 meters", "60m": "60 meters",
             "Steeplechase": "Steeplechase", "3000m steeplechase": "Steeplechase", "Half mile": "Half mile",
             "Quarter mile": "Quarter mile", "50 miles": "50 miles", "50 mile": "50 miles", "100 mile": "100 miles",
             "100 miles": "100 miles", "6 mile": "6 miles", "15 mile": "15 miles", "20 mile": "20 miles",
             "20 miles": "20 miles", "9 mile": "9 miles", "9 miles": "9 miles", "7 mile": "7 miles"}
MILE_KM = 1.609344


def dist_km(d: str, km=None):
    if km:
        return float(km)
    t = (d or "").lower().replace(",", "").strip()
    named = {"marathon": 42.195, "half marathon": 21.0975, "mile": MILE_KM, "half mile": MILE_KM / 2,
             "quarter mile": MILE_KM / 4, "880": MILE_KM / 2, "steeplechase": 3.0, "3000m steeplechase": 3.0}
    if t in named:
        return named[t]
    m = re.match(r"^([\d.]+)\s*(km|k|m|miles|mile|yards|yard)?\b", t)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2) or ""
    return {"k": v, "km": v, "m": v / 1000, "mile": v * MILE_KM, "miles": v * MILE_KM,
            "yards": v * 0.0009144, "yard": v * 0.0009144}.get(u)


def build_bests(bio, metric_types, finishes):
    """Best time per distance: the bio's times the file marks plausible, and the best counted finish per race type."""
    best, set_aside = {}, 0
    for b in bio:
        raw = (b.get("distance_text") or "").strip()
        if not b.get("plausible", True):
            set_aside += 1
            continue
        if not raw or "hour" in raw.lower() or "relay" in raw.lower() or not b.get("time_s"):
            continue
        d = DIST_NAME.get(raw, re.sub(r"\s*\(.*?\)", "", raw).strip())
        if d not in best or b["time_s"] < best[d]["time_s"]:
            best[d] = {"time_s": b["time_s"], "where": b.get("event") or "From the Hall of Fame story",
                       "km": dist_km(raw, b.get("distance_km"))}
    km_of = {}
    for f in finishes:
        if f["dist"] and not f["boston"]:
            km_of.setdefault(f["dist"], dist_km(f["dist"]))
    for t, v in (metric_types or {}).items():
        if not v.get("best_s") or t.lower().startswith("unknown"):
            continue
        d = DIST_NAME.get(t, t)
        if d not in best or v["best_s"] < best[d]["time_s"]:
            ev = v.get("best_event") or "a counted race"
            yr = f", {v['best_year']}" if v.get("best_year") else ""
            best[d] = {"time_s": v["best_s"], "where": f"{tidy_name(ev, '')[0]}{yr}",
                       "km": km_of.get(t) or dist_km(t)}
    out = [{"dist": d, "time": clock(b["time_s"]), "where": b["where"], "km": round(b["km"] or 0, 3)}
           for d, b in best.items()]
    out.sort(key=lambda b: -b["km"])
    return out, set_aside


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def pick_photo(ind, pv_entry):
    """(source file, link to the original, alt text): the enhanced copy when data/photo_versions.json lists one."""
    alt = ""
    for ph in ind.get("photos") or []:
        if ph.get("alt") and " " in ph["alt"].strip():
            alt = ph["alt"]
            break
    alt = alt or f"Photo of {ind['name']}"
    if pv_entry and (DATA / pv_entry["enhanced"]).exists():
        return DATA / pv_entry["enhanced"], pv_entry.get("original") or "", alt
    for ph in ind.get("photos") or []:
        if ph.get("local") and (DATA / ph["url"]).exists():
            return DATA / ph["url"], ph.get("original") or "", alt
    return None, "", alt


def save_photo(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:  # a web-sized copy keeps the page light; the full scan stays in data/media
        from PIL import Image
        im = Image.open(src)
        im.thumbnail((1000, 1200))
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.save(dst, "JPEG", quality=86)
    except ImportError:
        shutil.copyfile(src, dst)


def plain(s) -> str:
    """Plain English for the page: no ampersands, no "vs" or "via"."""
    s = str(s or "").replace("&", " and ")
    s = re.sub(r"\bvs\.?(?=\s)", "against", s)
    s = re.sub(r"\bvia\b", "by way of", s)
    s = re.sub(r"\be\.g\.,?\s*", "for example ", s)
    return re.sub(r"\s+", " ", s).strip()


def short_source(text: str) -> str:
    t = re.split(r",\s*page\b", text or "")[0]
    return re.sub(r",?\s*Vol\.?\s*\d+\s*No\.?\s*\d+", "", t).strip()


def build_payload(pid: int, cards_by_id, metrics_by_id, pv):
    tf = read_json(TIMES / f"{pid}.json")
    ind = tf["inductee"]
    card = cards_by_id.get(pid, {})
    met = metrics_by_id.get(pid, {})
    finishes, vol_aside, vol_dupes, why = build_finishes(tf.get("volume_finishes") or [], tf.get("boston") or [])
    bests, bio_aside = build_bests(tf.get("bio_times") or [], met.get("by_type") or {}, finishes)
    years = sorted({f["year"] for f in finishes if f["year"]})
    story_times = []  # every time the Hall of Fame story gives, as its own row (the file's plausible mark kept)
    for b in tf.get("bio_times") or []:
        if not b.get("plausible", True) or not b.get("time_s"):
            continue
        raw = (b.get("distance_text") or "").strip()
        story_times.append({"event": plain(tidy_name(b["event"], "")[0]) if b.get("event") else "",
                            "dist": DIST_NAME.get(raw, re.sub(r"\s*\(.*?\)", "", raw).strip()),
                            "time": clock(b["time_s"]), "year": b.get("year"),
                            "place": ordinal(int(b["place"])) if b.get("place") else "", "sentence": b.get("sentence") or ""})
    story_times.sort(key=lambda r: (r["year"] or 9999))

    story = None
    for s in ind.get("stories") or card.get("stories") or []:
        srcs = s.get("sources") if isinstance(s.get("sources"), list) else []
        story = {"title": plain(s.get("title")), "year": s.get("year"), "summary": plain(s.get("summary")),
                 "quote": plain(s.get("quote")), "source": plain(short_source((srcs or [{}])[0].get("text", "")))}
        break

    marathons = None
    m = re.search(r"completed (\d+) marathons, (\d+) of them at Boston", card.get("bio") or "")
    if m:
        marathons = [int(m.group(1)), int(m.group(2))]
    tot = met.get("total") or {}
    n_boston = sum(1 for f in finishes if f["boston"])
    stats = []

    def add(v, wide, narrow):
        if v:
            stats.append({"v": f"{v:,}", "wide": wide, "narrow": narrow})
    add(len(finishes), "race finishes", "finishes")
    add(sum(1 for f in finishes if f["ag_first"]), "age-group wins", "age wins")
    if marathons:
        add(marathons[0], f"marathons, {marathons[1]} at Boston", "marathons")
    else:
        add(n_boston, "Boston finishes", "at Boston")
    add(sum(f["beat"] for f in finishes), "runners beaten", "beaten")
    miles = tot.get("miles") or 0
    add(int(round(miles)) if miles >= 1 else 0, "race miles", "miles")
    add(tot.get("years_raced") or 0, "years racing", "years")
    add(len(bests), "best times on record", "bests")
    stats = stats[:4]

    ht = ind.get("hometown") or {}
    town = ""
    if ht.get("town"):
        town = f'{ht["town"]}, {"Maine" if (ht.get("state") or "ME") == "ME" else ht["state"]}'
    school = ((ind.get("high_schools") or [{}])[0] or {}).get("name", "")
    colleges = card.get("colleges") or []
    college = colleges[0].get("name", "") if colleges and isinstance(colleges[0], dict) else ""
    about = []
    by = ind.get("born_year") or card.get("born_year")
    if by:
        dy = card.get("died_year")
        about.append([str(by), f"Born {by}" + (f", lived to {dy}" if dy else "")])
    if town:
        about.append(["Home", town])
    if school:
        about.append(["School", plain(school)])
    if college:
        about.append(["College", plain(college)])
    if card.get("occupation"):
        about.append(["Work", plain(card["occupation"])])
    nick = [n for n in (card.get("nicknames") or []) if n]
    if nick:
        about.append(["Called", ", ".join(nick)])

    badges = sorted(ind.get("badges") or [],
                    key=lambda b: BADGE_RANK.index(b["name"]) if b["name"] in BADGE_RANK else 99)
    photo_src, photo_link, photo_alt = pick_photo(ind, pv.get(str(pid)))
    payload = {
        "pid": pid, "name": ind["name"], "class_year": ind.get("class_year") or "", "kind": card.get("kind") or "person",
        "town": town, "school": plain(school), "occupation": plain(card.get("occupation") or ""),
        "photo": None, "photo_link": photo_link, "photo_alt": photo_alt,
        "badges": [{"name": b["name"], "hue": b.get("hue") or "gold", "why": plain(b.get("why"))} for b in badges],
        "story": story, "notable": [plain(x) for x in (card.get("notable") or [])], "about": about,
        "finishes": finishes, "bests": bests, "stats": stats, "story_times": story_times,
        "years": [years[0], years[-1]] if years else None,
        "mode": "plates" if len(finishes) >= 4 else "few",
        "aside": {"volume": vol_aside, "dupes": vol_dupes, "bio": bio_aside, "why": why},
        "heat": HEAT, "heat_words": HEAT_WORDS, "neutral": NEUTRAL,
    }
    return payload, photo_src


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
    for base, hmin, hmax, col, op in [(200, 60, 120, "%232F5A43", .30), (200, 40, 90, "%231F3D2E", .55)]:
        x, d = -10, f"M-10 {base}"
        while x < 610:
            w = rnd.uniform(16, 30)
            h = rnd.uniform(hmin, hmax)
            d += f" L{x + w * .5:.0f} {base - h:.0f} L{x + w:.0f} {base - h * .18:.0f}"
            x += w * rnd.uniform(.55, .85)
        d += f" L620 {base} Z"
        paths.append(f"<path d='{d}' fill='{col}' fill-opacity='{op}'/>")
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 200' width='600' height='200' "
           "preserveAspectRatio='none'>" + "".join(paths) + "</svg>")
    return "data:image/svg+xml;utf8," + svg.replace("<", "%3C").replace(">", "%3E")


GRAIN = ("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='240' height='240'%3E%3Cfilter id='n'%3E"
         "%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix "
         "values='0 0 0 0 .91 0 0 0 0 .87 0 0 0 0 .78 0 0 0 .10 0'/%3E%3C/filter%3E%3Crect width='240' height='240' "
         "filter='url(%23n)'/%3E%3C/svg%3E")


def render(payload) -> str:
    template = (HERE / "times_A.template.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    title = payload["name"].replace("&", "&amp;").replace("<", "&lt;")
    return (template.replace("__TITLE__", title).replace("__DATA__", data)
            .replace("__TOPO__", contours_svg()).replace("__PINES__", pines_svg()).replace("__GRAIN__", GRAIN))


def build_one(pid: int, cards_by_id, metrics_by_id, pv) -> str:
    payload, photo_src = build_payload(pid, cards_by_id, metrics_by_id, pv)
    out = APP / "times_A" / f"{pid}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    if photo_src:
        save_photo(photo_src, APP / "assets" / f"{pid}.jpg")
        payload["photo"] = f"../assets/{pid}.jpg"
    out.write_text(render(payload), encoding="utf-8")
    if pid == BOB:  # the design page as before, beside the other variants
        if photo_src:
            save_photo(photo_src, ASSETS / photo_src.name)
            payload["photo"] = "assets/" + photo_src.name
        (HERE / "times_A.html").write_text(render(payload), encoding="utf-8")
    A = payload["aside"]
    return (f"{pid} {payload['name']}: {len(payload['finishes'])} finishes ({A['volume']} set aside, "
            f"{A['dupes']} repeats), {len(payload['bests'])} bests, {payload['mode']}, "
            f"{'photo' if photo_src else 'name plate'}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Race plates card for one inductee or for all of them.")
    ap.add_argument("--pid", type=int, action="append", help="page id of one inductee (repeatable)")
    ap.add_argument("--all", action="store_true", help="build every inductee in data/variants/times/")
    a = ap.parse_args()
    cards_by_id = {int(c["page_id"]): c for c in read_json(DATA / "cards.json")["cards"]}
    metrics_by_id = {int(p["page_id"]): p for p in read_json(DATA / "metrics.json")["people"]}
    pv = read_json(DATA / "photo_versions.json")
    pids = sorted(int(p.stem) for p in TIMES.glob("*.json")) if a.all else (a.pid or [BOB])
    failed = []
    for pid in pids:
        try:
            print(build_one(pid, cards_by_id, metrics_by_id, pv))
        except Exception as e:  # keep building the rest; the failures are listed at the end
            failed.append((pid, repr(e)))
            print(f"{pid} FAILED: {e!r}")
    print(f"built {len(pids) - len(failed)} of {len(pids)}")
    if failed:
        raise SystemExit(f"failed: {failed}")


if __name__ == "__main__":
    main()
