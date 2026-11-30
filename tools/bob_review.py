"""Bob Payne's check list: every race, Boston finish, best time, fact, badge, torch claim and photo version on his card,
each with where it came from and Approve / Not approve buttons (the owner, 2026-11-29: "Make a list for him
specifically for me to go over and have a approve or not approve button"; issue #5).

Answers are kept in the artifact's database (collection "answers", one document per item id); mrhof/review_load.py
reads them back into Postgres. Writes build/review/bob_review.html.

    python tools/bob_review.py
"""

from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PID = 157
OUT = ROOT / "build" / "review" / "bob_review.html"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def clock(s):
    if s is None:
        return ""
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def day(d):
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{MONTHS[int(m) - 1]} {int(dd)}, {y}"


def thumb(path: Path, w=520) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((w, w))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


import re

ORD = re.compile(r"\b(\d{1,2}(st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|annual|ann\.?)\b", re.I)


def race_colours(title: str) -> list[str]:
    """The race's own logo colours (data/race_logos.json, tools/race_logos.py), lightened where a colour would not read
    on the dark ground; [] when no logo was found, and the page keeps the town's colour."""
    sys.path.insert(0, str(ROOT / "tools"))
    import race_logos
    c = race_logos.colours_for(title) or {}
    return [(v.get("lightened") or v["hex"]) for k, v in c.items() if k in ("primary", "secondary", "accent") and v.get("hex")]


def race_key(name: str) -> str:
    """One key per race across the years: no year, no edition number, no 'annual', no punctuation."""
    n = ORD.sub(" ", re.sub(r"\b(19|20)\d\d\b", " ", name))
    k = re.sub(r"[^a-z0-9]+", " ", n.lower()).strip()
    for c in CORES:                                # a race that changed sponsor keeps one key
        if c in k:
            return c
    return k


CORES = ["beach to beacon", "midwinter classic", "back bay", "maine marathon", "sea to summit", "turkey trot", "patriots day"]


LEAD = re.compile(r"^(?:(?:19|20)\d\d\s+)?(?:\d{1,2}(?:st|nd|rd|th)\.?\s+)?(?:annual\s+)?", re.I)
SMALL = {"a", "an", "and", "at", "by", "for", "in", "of", "on", "or", "the", "to"}


def race_name(name: str) -> str:
    """The race's name without a leading year, edition or "annual"; words inside the name stay ("on the Fourth")."""
    n = LEAD.sub("", " ".join(name.split())).strip(" -,.'")
    return tidy(n) if n else tidy(name)


def tidy(name: str) -> str:
    """All-capital names in title case, small words lower, an apostrophe never starting a capital ("Mother's")."""
    n = " ".join(name.split())
    if not n.isupper():
        return n
    words = []
    for i, w in enumerate(n.lower().split()):
        words.append(w if i and w in SMALL else (w[:1].upper() + w[1:]))
    return " ".join(words).replace("5k", "5K").replace("10k", "10K").replace("8k", "8K")


VOL_LINKS: dict = {}


def volume_links(rids: list[int]) -> dict:
    """result_id -> the Results Project volume's PDF on Digital Maine, opened at the row's page."""
    sys.path.insert(0, str(ROOT))
    from mrhof import db
    conn = db.connect()
    cur = conn.cursor()
    cur.execute("""SELECT x.result_id, a.pdf_url, x.page FROM mrhof.race_result x
                   JOIN mrhof.archive_item a ON a.year = x.volume_year AND a.title ILIKE 'Maine Running Hall of Fame Results Project%%'
                   WHERE x.result_id = ANY(%s)""", (rids,))
    out = {rid: f"{url}#page={page}" if page else url for rid, url, page in cur.fetchall() if url}
    conn.close()
    return out


def discrepancies(t: dict, card: dict) -> list[dict]:
    """What does not agree, for the family to settle first (the owner, 2026-11-29: "Include links to any discrepancies in
    the approval section"): each with the links to the sources involved."""
    out = []
    for f in t["volume_finishes"]:
        if f["plausible"]:
            continue
        link = f.get("url") if f.get("source") == "magazine" else VOL_LINKS.get(f["result_id"])
        where = f"{f['issue']}, page {f['page']}" if f.get("source") == "magazine" else f"Results Project volume, {f['year']}"
        out.append({"id": f"check-race-{f['result_id']}", "tab": "Please check", "title": f"Set aside: {tidy(f['race'])}",
                    "when": ", ".join(x for x in (day(f.get("date")) or str(f.get("year") or ""), tidy(f.get("town") or "")) if x),
                    "claim": clock(f["time_s"]), "detail": "Why: " + (f.get("set_aside_why") or "the pace is faster than any runner has run at that distance"),
                    "source": where + ", as printed:", "printed": (f.get("raw_line") or "").strip(), "link": link,
                    "flag": "Approve to keep it set aside, Not approve if it is right and should count."})
    m = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))
    me = next((p for p in m["people"] if p["page_id"] == PID), {})
    for x in me.get("sources") or []:
        typ, year, ev, ts, g, ok, why, where, url, line = x
        if ok and g and g > 0.92:
            out.append({"id": f"check-grade-{year}-{ts}", "tab": "Please check", "title": f"Unconfirmed age grade {round(g * 100)}%: {tidy(ev)}",
                        "when": str(year or ""), "claim": clock(ts), "detail": "Near the world best for that age, and no second source prints this race yet.",
                        "source": where + ":", "printed": line, "link": url or None,
                        "flag": "Approve if this time is right, Not approve if the course or the time was wrong."})
    bos = [a for a in card.get("award_items") or [] if a.get("award_type") == "boston_marathon"]
    if bos:
        out.append({"id": "check-boston-count", "tab": "Please check", "title": "Bostons: the biography and the records",
                    "when": "", "claim": f"The biography: {bos[0]['text']}. Found: {len(t['boston'])} finishes.",
                    "detail": "The B.A.A. lists every finisher from 1897 to 2000; a missing year may be a race not finished or a name printed differently.",
                    "source": "B.A.A. historical results, 1897 to 2000:", "printed": bos[0].get("sentence") or "",
                    "link": "https://www.baa.org/wp-content/uploads/docs/2025-06/BostonMarathonHistoricalResults.pdf",
                    "flag": "Add a note with any year the family remembers."})
    fam = json.loads((DATA / "family_runners.json").read_text(encoding="utf-8")).get(str(PID), [])
    for person in fam:
        for b in person.get("boston", []):
            out.append({"id": f"check-family-{b['year']}", "tab": "Please check", "title": f"{person['name']}, Boston {b['year']}",
                        "when": person["relation"], "claim": b["time"], "detail": "Kept off Bob's record as his son's finish. " + (b.get("note") or ""),
                        "source": b["source"] + ", as printed:", "printed": b["printed"],
                        "link": "https://www.baa.org/wp-content/uploads/docs/2025-06/BostonMarathonHistoricalResults.pdf",
                        "flag": "Approve if this is Robert Payne Jr., Not approve if it is Bob."})
    return out


def items() -> list[dict]:
    t = json.loads((DATA / "variants" / "times" / f"{PID}.json").read_text(encoding="utf-8"))
    card = next(c for c in json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"] if c["page_id"] == PID)
    VOL_LINKS.update(volume_links([f["result_id"] for f in t["volume_finishes"] if f.get("source") != "magazine"]))
    out = discrepancies(t, card)
    for f in t["volume_finishes"]:
        bits = [f"{clock(f['time_s'])}"]
        if f.get("age"):
            bits.append(f"at age {f['age']}")
        line2 = []
        if f.get("field") and f.get("beat") is not None:
            line2.append(f"beat {f['beat']:,} of {f['field']:,}")
        if f.get("age_group_place") and f.get("age_group_field"):
            line2.append(f"{f['age_group_place']} of {f['age_group_field']} in the {f['age_group'].split(' to ')[0]}s")
        if f.get("age_grade"):
            line2.append(f"age grade {f['age_grade']:.0%}")
        out.append({"id": f"race-{f['result_id']}", "tab": "Races", "title": f"{tidy(f['race'])}",
                    "when": ", ".join(x for x in (day(f.get("date")), f.get("town") or "") if x),
                    "claim": " ".join(bits), "detail": ", ".join(line2),
                    "source": (f"{f['issue']}, page {f['page']}, as printed:" if f.get("source") == "magazine"
                               else f"Maine Running Hall of Fame Results Project, {f['year']} volume, as printed:"),
                    "link": f.get("url") if f.get("source") == "magazine" else VOL_LINKS.get(f["result_id"]),
                    "printed": f.get("raw_line", "").strip(),
                    "flag": ("We set this one aside: " + (f.get("set_aside_why") or "the pace is faster than any runner has run at this distance, so the time was likely misread") + ".") if not f["plausible"] else "",
                    "race_key": race_key(f["race"]), "race_name": race_name(f["race"]), "town": tidy(f.get("town") or ""),
                    "dist": f.get("distance") or "", "km": f.get("km"), "year": f.get("year"), "date": f.get("date"),
                    "time": clock(f["time_s"]), "age": f.get("age"), "beat": f.get("beat"), "field": f.get("field"),
                    "agp": f.get("age_group_place"), "agf": f.get("age_group_field"),
                    "band": (f.get("age_group") or "").split(" to ")[0], "grade": f.get("age_grade"),
                    "rid": f["result_id"], "ok": f["plausible"], "rc": race_colours(f["race"])})
    for b in t["boston"]:
        out.append({"id": f"boston-{b['race_year']}", "tab": "Boston", "title": f"Boston Marathon {b['race_year']}",
                    "when": f"Patriots' Day {b['race_year']}", "claim": clock(b.get("official_s") or b.get("net_s")),
                    "detail": f"place {b['overall_place']:,}" if b.get("overall_place") else "",
                    "source": b["source"] + ":", "printed": (b.get("line") or "").strip(), "link": b.get("source_url"), "flag": ""})
    out.append({"id": "boston-count", "tab": "Boston", "title": "31 marathons, 15 of them at Boston",
                "when": "", "claim": "From his Hall of Fame biography", "detail": "We have found 3 of the 15 Boston finishes so far.",
                "source": "Biography sentence:", "printed": "As of this writing, he has completed 31 marathons, 15 of them at Boston!", "flag": ""})
    for r in t["bio_times"]:
        out.append({"id": f"best-{r['distance_text']}-{r['time_s']}", "tab": "Best times",
                    "title": f"{r['distance_text']} {('mile' if r['distance_text'] == '880' else '')}".replace("880 mile", "Half mile (880 yards)"),
                    "when": r.get("event") or "", "claim": clock(r["time_s"]), "detail": f"on the {r.get('surface', 'road')}" if r.get("surface") else "",
                    "source": "Biography sentence:", "printed": r.get("sentence") or "",
                    "flag": "" if r.get("plausible", True) else "We set this one aside: the pace looks impossible."})
    facts = []
    h = card.get("hometown") or {}
    if h:
        facts.append(("hometown", "Hometown", f"{h['town']}, Maine", h.get("sentence")))
    for p in card.get("places") or []:
        if p.get("kind") != "residence":
            facts.append((f"place-{p['town']}", "Place", f"{p['town']}, {p.get('kind', '').replace('_', ' ')}{', ' + p['years'] if p.get('years') else ''}", p.get("sentence")))
    for s in card.get("high_schools") or []:
        facts.append((f"school-{s['name']}", "High school", s["name"], s.get("sentence")))
    if card.get("occupation"):
        facts.append(("occupation", "Work", card["occupation"], "Read from his biography"))
    for c in card.get("clubs") or []:
        facts.append((f"club-{c['name']}", "Club", c["name"], c.get("sentence")))
    for r in card.get("roles") or []:
        facts.append((f"role-{r['role']}-{r['where'][:30]}", r["role"].replace("_", " ").capitalize(),
                       f"{r['where']}{', ' + r['years'] if r.get('years') else ''}", r.get("sentence")))
    for r in card.get("site_roles") or []:
        facts.append((f"site-{r['role']}-{r['years']}", f"Hall of Fame {r['role']}", r["years"] or "Board member",
                      "The Hall of Fame website's history page"))
    for a in card.get("award_items") or []:
        facts.append((f"award-{a['text'][:40]}", "Honour", a["text"], a.get("sentence")))
    for i, n in enumerate(card.get("notable") or []):
        facts.append((f"note-{i}", "Summary line", n, "Written by Claude from his biography, for the card"))
    for k, label, claim, sent in facts:
        out.append({"id": f"fact-{k}", "tab": "Facts", "title": label, "when": "", "claim": claim, "detail": "",
                    "source": "Where it came from:", "printed": sent or "", "flag": ""})
    for b in card.get("badges") or []:
        out.append({"id": f"badge-{b['name']}", "tab": "Badges", "title": f"{b['name']} badge", "when": "", "claim": b["why"],
                    "detail": "", "source": "Why he wears it:", "printed": b["why"], "flag": ""})
    for a in card.get("archetypes") or []:
        out.append({"id": f"type-{a['name']}", "tab": "Badges", "title": f"{a['name']} (runner type)", "when": "",
                    "claim": a["rule"], "detail": "", "source": "What earned it:", "printed": ", ".join(a.get("evidence") or []), "flag": ""})
    st = (card.get("stories") or [{}])[0]
    if st:
        src = st["sources"][0]
        out += [
            {"id": "torch-ran", "tab": "Torch", "title": "Carried the Olympic torch, 1984", "when": "1984 Los Angeles Olympic Torch Relay",
             "claim": "He ran one kilometre with the flame, in the relay AT&T sponsored", "detail": "", "source": src["text"] + ":",
             "printed": st["summary"], "link": src["url"], "flag": ""},
            {"id": "torch-where", "tab": "Torch", "title": "Where he ran his kilometre", "when": "",
             "claim": "The magazine says Boston. The family remembers Seattle.",
             "detail": "Approve means Boston is right. Not approve means Seattle; add a note with what you know.",
             "source": "Bob's own words in the magazine:", "printed": st["quote"], "link": src["url"], "flag": ""},
            {"id": "torch-colby", "tab": "Torch", "title": "Special Olympics at Colby College", "when": "June 1984",
             "claim": "He helped light the opening with the torch he had carried", "detail": "", "source": src["text"] + ":",
             "printed": st["summary"], "link": src["url"], "flag": ""},
            {"id": "torch-dinner", "tab": "Torch", "title": "Maine Track Club dinner talk", "when": "October 13, 1984",
             "claim": "He spoke about the torch relay at the club's dinner", "detail": "", "source": st["sources"][1]["text"] + ":",
             "printed": "", "link": st["sources"][1]["url"], "flag": ""},
        ]
        for ph in st.get("photos") or []:
            p = DATA / ph["src"]
            out.append({"id": f"photo-{ph['label']}", "tab": "Photos", "title": ph["label"], "when": "", "claim": ph["note"],
                        "detail": "Approve to use this version on his card.", "source": "", "printed": "", "flag": "",
                        "img": thumb(p) if p.exists() else ""})
    add_weather(out, t)
    return out


def add_weather(out: list[dict], t: dict) -> None:
    """Race conditions from data/race_conditions.json (mrhof.metrics): the weather from Bob's own start to his finish."""
    cond = json.loads((DATA / "race_conditions.json").read_text(encoding="utf-8"))
    for i in out:
        if i.get("rid") and str(i["rid"]) in cond:
            i["wx"] = cond[str(i["rid"])]
        elif i["tab"] == "Boston" and i["id"][7:].isdigit():
            y = int(i["id"][7:])
            c = cond.get(f"boston-{PID}-{y}")
            if c:
                i["wx"] = c
                i["when"] = f"{day(patriots_day(y))}, Patriots' Day"


def patriots_day(y: int) -> str:
    import datetime as dt
    d = dt.date(y, 4, 15)
    while d.weekday() != 0:
        d += dt.timedelta(days=1)
    return d.isoformat()


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bob Payne check list</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Source+Sans+3:wght@400;600;700&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>
/* VOICE: warm and plain, a grandchild going over a grandfather's record, one item at a time.
   IDEA: the race-day check-in table: each item a race bib card, approved with a stamp.
   PICTURE: the item cards themselves, large, with the printed source line beneath each claim.
   COLOUR and TYPE: Hall blue #2384BD and parchment #DDC4A5 on slate; evergreen approve, brick not approve; Oswald, Source Sans.
   LAYOUT: banner with progress, tabs, a page of cards, Earlier and Later. No page scroll. */
:root{color-scheme:light dark;--bg:light-dark(#efe6d6,#1c232b);--panel:light-dark(#fffaf1,#263039);--ink:light-dark(#1d2a33,#f3ece0);
--sub:light-dark(#4a5a66,#c9c0b2);--blue:#2384BD;--sand:#DDC4A5;--ok:#2e7d4f;--no:#b3432f;--line:light-dark(#d8ccb8,#3a4651)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:22px/1.4 "Source Sans 3",system-ui,sans-serif;overflow:hidden;display:flex;flex-direction:column}
header{background:linear-gradient(100deg,#1b5f8a,var(--blue) 60%,#2a92c9);color:#fff;padding:10px 24px;display:flex;gap:24px;align-items:center;flex-wrap:wrap;
 box-shadow:0 4px 14px rgba(0,0,0,.25)}
h1{font:700 44px/1.05 Oswald,sans-serif;margin:0;letter-spacing:.01em}
.sub{font-size:22px;opacity:.95}
.prog{margin-left:auto;display:flex;align-items:center;gap:14px}
.bar{width:260px;height:22px;border-radius:11px;background:rgba(0,0,0,.28);overflow:hidden;box-shadow:inset 0 2px 4px rgba(0,0,0,.35)}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--sand),#fff3df);width:0}
.num{font:600 34px Oswald,sans-serif}
nav{display:flex;gap:8px;padding:10px 24px;flex-wrap:wrap;align-items:center;background:light-dark(#e3d6c1,#222b33);border-bottom:1px solid var(--line)}
button{font:600 22px "Source Sans 3",sans-serif;min-height:56px;padding:0 20px;border-radius:28px;border:2px solid var(--line);background:var(--panel);color:var(--ink);cursor:pointer}
button:focus-visible,textarea:focus-visible{outline:4px solid var(--blue);outline-offset:2px}
nav button{padding:0 14px}nav .cnt{display:inline-block;min-width:38px;padding:0 8px;border-radius:14px;background:light-dark(#e9dcc6,#1b2229);font-weight:700}
nav button[aria-pressed=true] .cnt{background:rgba(255,255,255,.22)}
footer #show{position:absolute;left:24px}footer{position:relative}
nav button[aria-pressed=true]{background:var(--blue);border-color:var(--blue);color:#fff;box-shadow:0 0 0 3px rgba(35,132,189,.3)}
nav .sp{flex:1}
select{font:600 22px "Source Sans 3";min-height:56px;border-radius:28px;padding:0 16px;border:2px solid var(--line);background:var(--panel);color:var(--ink)}
main{flex:1;display:grid;gap:14px;padding:14px 24px;grid-auto-rows:1fr;overflow:hidden}
.card{background:var(--panel);border:1px solid var(--line);border-left:10px solid var(--sand);border-radius:16px;padding:8px 18px;display:grid;
 grid-template-columns:minmax(0,1fr) minmax(300px,400px);gap:6px 22px;align-items:center;box-shadow:0 6px 16px rgba(0,0,0,.12);overflow:hidden}
.card.ok{border-left-color:var(--ok)}.card.no{border-left-color:var(--no)}
.card .t{font:600 28px/1.15 Oswald,sans-serif}
.card .w{color:var(--sub)}.card .w2{font:400 22px "Source Sans 3",sans-serif;color:var(--sub);margin-left:12px}
.card .c{font-size:24px;font-weight:700}
.card .c .clock{font:500 30px "JetBrains Mono",monospace;letter-spacing:.02em}
.card .src{color:var(--sub);font-size:22px}
.card .pr{font:500 22px/1.3 "JetBrains Mono",monospace;background:light-dark(#f2eadb,#1d252c);border-radius:8px;padding:4px 10px;white-space:pre-wrap;
 overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;box-shadow:inset 0 2px 4px rgba(0,0,0,.12)}
.card .flag{color:var(--no);font-weight:700}
.card img{height:100%;max-height:220px;border-radius:10px;object-fit:contain}
.acts{display:flex;flex-direction:column;gap:8px;align-items:stretch;grid-row:1/span 6;grid-column:2}
.acts .row{display:flex;gap:10px}.acts .row button{flex:1 1 0;padding:0 10px;white-space:nowrap}
.acts button.yes{background:var(--ok);border-color:var(--ok);color:#fff}
.acts button.nay{background:var(--no);border-color:var(--no);color:#fff}
.acts button.dim{opacity:.45}
.acts .state{font-weight:700;text-align:center}
.acts textarea{font:22px "Source Sans 3";min-height:56px;border-radius:12px;border:2px solid var(--line);padding:8px;background:var(--bg);color:var(--ink);resize:none}
.body{display:grid;gap:2px;align-content:center}
.withimg{grid-template-columns:auto minmax(0,1fr) minmax(300px,400px)}.withimg .acts{grid-column:3}
footer{display:flex;gap:14px;align-items:center;justify-content:center;padding:10px 24px 14px}
footer .pg{font:600 26px Oswald,sans-serif;min-width:180px;text-align:center}
.note{background:#fff3cd;color:#5a4300;padding:10px 24px;font-weight:600}
a{color:var(--blue)}
@media(max-width:1100px){footer #show{position:static}}
@media(max-width:700px){body{overflow:auto}main{overflow:visible;grid-auto-rows:auto}.card,.withimg{grid-template-columns:1fr}.acts{grid-column:1;grid-row:auto}h1{font-size:34px}.prog{margin:0}}
</style></head><body>
<header><div><h1>Bob Payne, check list</h1><div class="sub">Go over each item. Approve what is right, Not approve what is wrong.</div></div>
<div class="prog"><div class="bar"><i id="bar"></i></div><div class="num" id="done">0 of 0</div></div></header>
<div class="note" id="note" hidden>Your answers cannot be saved on this screen. Open the page from claude.ai while signed in.</div>
<nav id="tabs"></nav>
<main id="list" aria-live="polite"></main>
<footer><span id="show"></span><button id="prev">Earlier</button><div class="pg" id="pg"></div><button id="next">Later</button></footer>
<script>
{
const ITEMS = @@ITEMS@@;
const TABS = ["Races","Boston","Best times","Facts","Badges","Torch","Photos"];
const ans = {};
let tab = "Races", show = "all", db = null;
const $ = s => document.querySelector(s);
const el = (t, cls, txt) => { const e = document.createElement(t); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
function perPageUnused(){ const h = $("#list").clientHeight; const ph = ITEMS.some(i=>i.tab===tab&&i.img) ? 250 : (h < 500 ? 172 : 200); return Math.max(1, Math.floor(h / ph)); }
function rows(){ return ITEMS.filter(i => i.tab === tab && (show === "all" || (show === "open" ? !ans[i.id] : (ans[i.id]||{}).verdict === show))); }
function drawTabs(){
  const n = $("#tabs"); n.textContent = "";
  for (const t of TABS){ const k = ITEMS.filter(i=>i.tab===t); if (!k.length) continue;
    const left = k.filter(i=>!ans[i.id]).length;
    const b = el("button", null, t + " "); const k2 = el("b","cnt", left ? String(left) : "done"); b.append(k2); b.setAttribute("aria-pressed", t===tab);
    b.onclick = () => { tab = t; start = 0; draw(); }; n.append(b); }
  const f = $("#show"); if (f.dataset.ready) return; f.dataset.ready = 1;
  const s = el("select"); s.setAttribute("aria-label","Show");
  for (const [v,l] of [["all","Show all"],["open","Not gone over yet"],["approve","Approved"],["reject","Not approved"]]){ const o = el("option",null,l); o.value=v; if(v===show)o.selected=true; s.append(o); }
  s.onchange = () => { show = s.value; start = 0; draw(); }; f.append(s);
}
function save(i, verdict, note){
  const a = { verdict, note: note || "", item: i.title, tab: i.tab, at: new Date().toISOString() };
  ans[i.id] = a; draw();
  if (db) db.collection("answers").doc(i.id).set(a).catch(() => { $("#note").hidden = false; });
}
function card(i){
  const a = ans[i.id] || {};
  const c = el("article", "card" + (i.img ? " withimg" : "") + (a.verdict === "approve" ? " ok" : a.verdict === "reject" ? " no" : ""));
  if (i.img){ const im = el("img"); im.src = i.img; im.alt = i.title; c.append(im); }
  const b = el("div","body");
  const tt = el("div","t", i.title); if (i.when) tt.append(el("span","w2", "  " + i.when)); b.append(tt);
  const cl = el("div","c"); const m = /^(\d+:\d\d(:\d\d)?)(.*)$/.exec(i.claim || "");
  if (m){ cl.append(el("span","clock",m[1])); cl.append(document.createTextNode(m[3])); } else cl.textContent = i.claim;
  b.append(cl);
  if (i.detail) b.append(el("div","w", i.detail));
  if (i.flag) b.append(el("div","flag", i.flag));
  if (i.source || i.printed){ const s = el("div","src", i.source || "");
    if (i.link && i.link.startsWith("https://")){ const l = el("a",null," open the page"); l.href = i.link; l.target="_blank"; l.rel="noopener"; s.append(l); }
    b.append(s); if (i.printed) b.append(el("div","pr", i.printed)); }
  c.append(b);
  const acts = el("div","acts"); const r = el("div","row");
  const y = el("button","yes","Approve"), n = el("button","nay","Not approve");
  if (a.verdict === "reject") y.classList.add("dim"); if (a.verdict === "approve") n.classList.add("dim");
  const ta = el("textarea"); ta.placeholder = "Note (optional)"; ta.value = a.note || ""; ta.setAttribute("aria-label","Note for " + i.title);
  y.onclick = () => save(i, "approve", ta.value); n.onclick = () => save(i, "reject", ta.value);
  ta.onchange = () => { if (a.verdict) save(i, a.verdict, ta.value); };
  r.append(y, n); acts.append(r, ta);
  acts.append(el("div","state", a.verdict === "approve" ? "Approved" : a.verdict === "reject" ? "Not approved" : ""));
  c.append(acts); return c;
}
let start = 0, lastPP = 3;
function fill(all, pp){
  const L = $("#list"); L.textContent = ""; L.style.gridTemplateRows = `repeat(${pp}, minmax(0,1fr))`;
  for (const i of all.slice(start, start + pp)) L.append(card(i));
  return [...L.children].every(c => c.scrollHeight <= c.clientHeight + 2 && c.scrollWidth <= c.clientWidth + 2);
}
function draw(){
  drawTabs();
  const all = rows();
  start = Math.min(start, Math.max(0, all.length - 1));
  let pp = Math.min(6, Math.max(1, Math.floor($("#list").clientHeight / 150)));
  while (pp > 1 && !fill(all, pp)) pp--;          // as many whole cards as fit: nothing is ever cut off
  if (pp === 1) fill(all, 1);
  lastPP = pp;
  const L = $("#list");
  const pages = Math.max(1, Math.ceil(all.length / pp)), page = Math.floor(start / pp);
  if (!all.length) L.append(el("div","card", "Nothing here with this choice."));
  $("#pg").textContent = `Page ${page + 1} of ${pages}`;
  $("#prev").disabled = start === 0; $("#next").disabled = start + pp >= all.length;
  const d = ITEMS.filter(i => ans[i.id]).length;
  $("#done").textContent = `${d} of ${ITEMS.length}`; $("#bar").style.width = (100 * d / ITEMS.length) + "%";
}
const go = d => { start = Math.max(0, start + d * lastPP); draw(); };
$("#prev").onclick = () => go(-1); $("#next").onclick = () => go(1);
addEventListener("keydown", e => { if (e.target.tagName === "TEXTAREA") return; if (e.key === "ArrowRight" && !$("#next").disabled) go(1); if (e.key === "ArrowLeft" && !$("#prev").disabled) go(-1); });
let rt; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(draw, 150); });
draw();
const timer = setTimeout(() => { $("#note").hidden = false; }, 10000);
(async () => {
  try {
    db = window.claude && await window.claude.use("db");
    if (!db){ clearTimeout(timer); $("#note").hidden = false; return; }
    db.collection("answers").onSnapshot(snap => {
      clearTimeout(timer);
      for (const d of snap.docs){ const v = d.data(); if (v && (v.verdict === "approve" || v.verdict === "reject")) ans[d.id] = { verdict: v.verdict, note: String(v.note || "") }; }
      draw();
    }, () => { clearTimeout(timer); $("#note").hidden = false; });
  } catch (e) { clearTimeout(timer); $("#note").hidden = false; }
})();
}
</script></body></html>
"""


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default=str(ROOT / "tools" / "bob_review_page.html"), help="the page design to fill")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--items-json", default="", help="also write the items as JSON here (for design work)")
    a = ap.parse_args(argv)
    it = items()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.items_json:
        Path(a.items_json).write_text(json.dumps(it, ensure_ascii=False, indent=1), encoding="utf-8")
    page = Path(a.template).read_text(encoding="utf-8")
    out.write_text(page.replace("@@ITEMS@@", json.dumps(it, ensure_ascii=False).replace("<", "\\u003c")), encoding="utf-8")
    from collections import Counter
    print(out, len(it), dict(Counter(i["tab"] for i in it)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
