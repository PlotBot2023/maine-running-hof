"""One JSON the dashboard reads: every inductee with bio facts (both readers merged), photos, badges, archetypes,
finishes from the volumes, era placement; the eras; the race pins. Written to data/cards.json.

    python -m mrhof.card_data [--claude-dir DIR]     DIR holds verified_N.json from the Claude reading workflow
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from mrhof.paths import DATA

VERSION = "cards-2026-11-29.1"
BADGE_ORDER = ["Founder", "Chair", "Board", "Olympian", "Record Setter", "National Champion", "All-American", "New England Champion",
               "State Champion", "Course Record", "Another Hall of Fame"]


def load_json(p: Path, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def claude_facts(claude_dir: Path | None) -> dict[int, dict]:
    out: dict[int, dict] = {}
    if not claude_dir or not claude_dir.exists():
        return out
    for f in sorted(claude_dir.glob("verified_*.json")) or sorted(claude_dir.glob("read_*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        for ind in d.get("inductees", []):
            pid = ind.get("page_id")
            if pid is None:
                continue
            # drop what the skeptic refuted
            for key in ("places", "high_schools", "colleges", "roles", "clubs", "awards", "results"):
                ind[key] = [x for x in ind.get(key) or [] if x.get("verified", True) is not False]
            if ind.get("hometown") and ind["hometown"].get("verified") is False:
                ind["hometown"] = None
            out[int(pid)] = ind
    return out


def badges_for(p: dict, roles: list[dict], awards: set[str]) -> list[dict]:
    b = []
    rs = {r["role"] for r in roles}
    if "founder" in rs:
        b.append({"name": "Founder", "hue": "gold", "why": "founded the Maine Running Hall of Fame (1987 to 1988)"})
    if "chair" in rs:
        yrs = "; ".join(r["years"] for r in roles if r["role"] == "chair" and r.get("years"))
        b.append({"name": "Chair", "hue": "amber", "why": f"chaired the Hall {yrs}"})
    elif "board" in rs:
        b.append({"name": "Board", "hue": "teal", "why": "served on the Hall's board"})
    if awards & {"olympian"}:
        b.append({"name": "Olympian", "hue": "gold", "why": "Olympic Games"})
    if awards & {"state_record", "american_record", "world_record"}:
        b.append({"name": "Record Setter", "hue": "pink", "why": "a state, American or world record"})
    if "national_champion" in awards:
        b.append({"name": "National Champion", "hue": "cyan", "why": "a national title"})
    if "all_american" in awards:
        b.append({"name": "All-American", "hue": "lime", "why": "All-American honours"})
    if "new_england_champion" in awards:
        b.append({"name": "New England Champion", "hue": "sky", "why": "a New England title"})
    if "state_champion" in awards:
        b.append({"name": "State Champion", "hue": "green", "why": "a Maine state title"})
    if "course_record" in awards:
        b.append({"name": "Course Record", "hue": "orange", "why": "a course record"})
    if "other_hall_of_fame" in awards:
        b.append({"name": "Another Hall of Fame", "hue": "violet", "why": "inducted into another hall of fame too"})
    b.sort(key=lambda x: BADGE_ORDER.index(x["name"]))
    return b


def merge_person(p: dict, rules: dict, cl: dict | None, finishes: list[dict], arche: list[dict]) -> dict:
    facts = rules.get("facts", []) if rules else []
    rule_awards = {f["value"] for f in facts if f["fact_type"] == "award"}
    cl_awards = {a.get("award_type") for a in (cl or {}).get("awards", []) if a.get("award_type")}
    awards = cl_awards if cl else rule_awards       # the reviewed reader decides; the rules reader when it is the only one
    hometown = None
    if cl and cl.get("hometown"):
        h = cl["hometown"]
        hometown = {"town": h.get("town"), "state": h.get("state"), "kind": h.get("kind"), "reader": "claude", "sentence": h.get("sentence")}
    else:
        hs = sorted([f for f in facts if f["fact_type"] == "hometown"], key=lambda f: -f["confidence"])
        if hs:
            hometown = {"town": hs[0]["value"], "state": "ME" if hs[0]["detail"].get("in_maine") else None, "kind": "unclear",
                        "reader": "rules", "sentence": hs[0]["sentence"]}
    def names(kind, cl_key):
        s = []
        if cl:
            s += [{"name": x.get("name"), "reader": "claude", "sentence": x.get("sentence")} for x in cl.get(cl_key, []) if x.get("name")]
        seen = {re.sub(r"[^a-z]", "", x["name"].lower()) for x in s}
        for f in facts:
            if f["fact_type"] == kind and re.sub(r"[^a-z]", "", f["value"].lower()) not in seen:
                s.append({"name": f["value"], "reader": "rules", "sentence": f["sentence"]})
        return s
    results = []
    if cl:
        for r in cl.get("results", []):
            if r.get("time_s"):
                results.append({"event": r.get("event") or "", "distance_text": r.get("distance_text") or "", "distance_km": r.get("distance_km"),
                                "time_s": r["time_s"], "year": r.get("year"), "place": r.get("place"), "pr": bool(r.get("pr")),
                                "surface": r.get("surface") or "unclear", "source": "bio (Claude)", "sentence": r.get("sentence")})
    seen_t = {(r["time_s"], r.get("distance_km")) for r in results}
    for f in facts:
        if f["fact_type"] in ("pr", "result") and (f["detail"]["time_s"], f["detail"].get("distance_km")) not in seen_t:
            results.append({"event": f["detail"].get("event") or "", "distance_text": f["detail"].get("distance_text") or "",
                            "distance_km": f["detail"].get("distance_km"), "time_s": f["detail"]["time_s"], "year": f["detail"].get("year"),
                            "place": None, "pr": f["fact_type"] == "pr", "surface": "unclear", "source": "bio (rules)", "sentence": f["sentence"]})
    fields = FIELDS
    for m in finishes:
        ff = fields.get(str(m.get("result_id")), {})
        mag = bool(m.get("issue"))          # a finish printed in a magazine (issue #4): the issue and page are its source
        results.append({**{k: ff.get(k) for k in ("field", "beat", "share_beaten", "z_vs_field", "age_group", "age_group_field", "age_group_place")},
                        "result_id": m.get("result_id"),"event": m["race"], "distance_text": m["distance_text"], "distance_km": m["distance_km"], "time_s": m["time_s"],
                        "year": int(m["race_date"][:4]) if m.get("race_date") else m["volume_year"], "place": m.get("place"), "pr": False,
                        "surface": "road", "source": "magazine" if mag else "results volume", "age": m.get("age"),
                        "sentence": (f"{m['line']} ({m['issue']}, page {m['page']})" if mag else
                                     f"{m['name_as_printed']}, age {m['age']}, {m['city']} {m['state']}"),
                        **({"issue": m["issue"], "page": m["page"], "url": m.get("url")} if mag else {}),
                        "grounds": m.get("grounds")})
    # a time is plausible when its pace sits between 3:40 and 20:00 a mile (a 60-second "5K" is a parse slip, kept in the
    # record and marked, never a best); a year is plausible between 1890 and 2026 and after the inductee's eighth birthday
    born = (cl or {}).get("born_year") or next((int(f["value"]) for f in facts if f["fact_type"] == "birth_year"), None)
    for r in results:
        ok = True
        if r.get("distance_km") and r.get("time_s"):
            pace = r["time_s"] / (r["distance_km"] / 1.609344)
            km = r["distance_km"]
            floor = 225 if km < 2 else 235 if km < 4 else 240 if km < 8 else 250 if km < 15 else 260 if km < 30 else 270   # world-record pace, with a little room
            ok = floor <= pace <= 1200
        year_floor = max(1890, (born + 8) if born else p["class_year"] - 75)
        if r.get("year") and (r["year"] < year_floor or r["year"] > 2026):
            r["year_suspect"] = r["year"]
            r["year"] = None
        r["plausible"] = ok
    # best by distance, from everything dated or not
    best: dict[str, dict] = {}
    for r in results:
        d = r["distance_text"] or "other"
        if r["plausible"] and d != "other" and (d not in best or r["time_s"] < best[d]["time_s"]):
            best[d] = r
    roles_cl = [{"role": x.get("role"), "where": x.get("where"), "years": x.get("years"), "sentence": x.get("sentence")} for x in (cl or {}).get("roles", [])]
    return {
        "page_id": p["page_id"], "name": p["name"], "kind": p["kind"], "class_year": p["class_year"], "url": p.get("url"),
        "formal_name": (cl or {}).get("formal_name"), "nicknames": (cl or {}).get("nicknames") or [],
        "born_year": (cl or {}).get("born_year") or next((int(f["value"]) for f in facts if f["fact_type"] == "birth_year"), None),
        "died_year": (cl or {}).get("died_year"),
        "hometown": hometown, "places": (cl or {}).get("places") or [],
        "high_schools": names("high_school", "high_schools"), "colleges": names("college", "colleges"),
        "occupation": (cl or {}).get("occupation"), "clubs": (cl or {}).get("clubs") or [],
        "roles": roles_cl, "site_roles": p.get("roles", []),
        "awards": sorted(awards), "award_items": (cl or {}).get("awards") or [],
        "notable": (cl or {}).get("notable") or [],
        "results": results, "best": best, "n_results": len(results),
        "n_volume_finishes": sum(1 for m in finishes if not m.get("issue")),
        "n_magazine_finishes": sum(1 for m in finishes if m.get("issue")),
        "years_active": sorted({r["year"] for r in results if r.get("year") and r.get("plausible", True)}),
        "n_suspect": sum(1 for r in results if not r.get("plausible", True)),
        "badges": badges_for(p, p.get("roles", []), awards),
        "archetypes": arche,
        "photos": p.get("photos", []),
        "bio": p.get("bio", ""),
        "readers": {"rules": bool(facts), "claude": bool(cl), "volumes": any(not m.get("issue") for m in finishes),
                    "magazines": any(m.get("issue") for m in finishes)},
    }


BOARD_DISTANCES = ["Mile", "2 mile", "5K", "8K", "10K", "10 mile", "Half marathon", "Marathon"]


def leaderboards(cards: list[dict]) -> dict:
    """The boards the Leaderboards tab draws: fastest inductee time at each distance, most finishes in the volumes,
    longest span of years on record, most wins in the volumes, most honours, the oldest finish, the widest range of
    distances. Every row carries its evidence (the time's year and source, the count) so a hover can say where it came
    from. Positive only: every board is a best."""
    people = [c for c in cards if c["kind"] in ("person", "pair")]
    out: dict[str, dict] = {}
    for d in BOARD_DISTANCES:
        rows = []
        for c in people:
            b = c.get("best", {}).get(d)
            if b and b.get("time_s"):
                rows.append({"page_id": c["page_id"], "name": c["name"], "class_year": c["class_year"], "value": b["time_s"],
                             "year": b.get("year"), "event": b.get("event") or "", "source": b.get("source") or ""})
        rows.sort(key=lambda r: r["value"])
        if rows:
            out[f"fastest_{d}"] = {"title": f"Fastest {d}", "kind": "time", "unit": "time", "rule": f"each inductee's best {d} on record, bio or volumes",
                                   "rows": rows[:25]}

    def count_board(key, title, rule, value_of, unit="count", fmt=None):
        rows = []
        for c in people:
            v, note = value_of(c)
            if v:
                rows.append({"page_id": c["page_id"], "name": c["name"], "class_year": c["class_year"], "value": v, "note": note})
        rows.sort(key=lambda r: -r["value"])
        if rows:
            out[key] = {"title": title, "kind": "count", "unit": unit, "rule": rule, "rows": rows[:25]}

    count_board("most_finishes", "Most finishes on record", "finishes matched to the inductee in the magazines' printed results "
                "(1978 to 1997) and the results volumes (1999 to 2015)",
                lambda c: (c["n_volume_finishes"] + c.get("n_magazine_finishes", 0),
                           f"{min(c['years_active'])} to {max(c['years_active'])}" if c["years_active"] else ""))
    count_board("longest_span", "Longest span on record", "years from the first dated time to the last, bio and volumes",
                lambda c: ((max(c["years_active"]) - min(c["years_active"]) + 1) if len(c["years_active"]) >= 2 else 0,
                           f"{min(c['years_active'])} to {max(c['years_active'])}" if c["years_active"] else ""), unit="years")
    count_board("most_wins", "Most race wins on record", "first place in a results volume or in a magazine's printed results",
                lambda c: (sum(1 for r in c["results"] if r.get("source") in COUNTED and r.get("place") == 1), ""), unit="wins")
    count_board("most_honours", "Most honours in the bio", "awards and accolades the reviewed reader found in the bio",
                lambda c: (len(c.get("award_items") or []), ", ".join(sorted({a.get("award_type", "") for a in c.get("award_items") or []})[:4])), unit="honours")
    count_board("most_distances", "Widest range of distances", "distinct distances with a time on record",
                lambda c: (len(c.get("best") or {}), ", ".join(sorted(c.get("best") or {}, key=lambda d: (c["best"][d].get("distance_km") or 0)))), unit="distances")
    count_board("oldest_finish", "Still racing, the oldest finish", "the oldest age printed beside the inductee's name in a volume",
                lambda c: (max([r.get("age") or 0 for r in c["results"] if r.get("source") in COUNTED] or [0]), ""), unit="years old")
    return out


FIELDS: dict = {}
COUNTED = ("results volume", "magazine")      # finishes in printed results lists: the volumes and the magazines


def main(argv=None) -> int:
    global FIELDS
    FIELDS = load_json(DATA / "finish_fields.json", {})
    ap = argparse.ArgumentParser()
    ap.add_argument("--claude-dir", default="")
    a = ap.parse_args(argv)
    ind = load_json(DATA / "inductees.json", {})
    rules = load_json(DATA / "facts_rules.json", {"facts": {}})["facts"]
    cl = claude_facts(Path(a.claude_dir) if a.claude_dir else None)
    matches = load_json(DATA / "inductee_results.json", {"matches": {}})["matches"]
    for iid, ms in load_json(DATA / "inductee_results_magazines.json", {"matches": {}})["matches"].items():
        matches.setdefault(iid, []).extend(ms)      # the magazines' finishes (issue #4), each with its issue and page
    arche = load_json(DATA / "archetypes.json", {"racers": {}, "races": {}})
    earned = load_json(DATA / "archetypes_earned.json", {})
    eras = load_json(DATA / "eras.json", {"eras": [], "series": {}})
    towns = {t["name"]: t for t in load_json(DATA / "maine_towns.json", {"towns": []})["towns"]}
    people = ind["people"] + [dict(x, page_id=900000 + k) for k, x in enumerate(ind.get("announced_2026", []), 1)]
    stories = load_json(DATA / "stories.json", {})
    photo_versions = load_json(DATA / "photo_versions.json", {})
    boston: dict = defaultdict(list)
    for b in load_json(DATA / "boston.json", []):
        boston[b["inductee_id"]].append({k: b.get(k) for k in ("race_year", "official_s", "net_s", "age", "town", "overall_place", "overall_field",
                                                                 "age_group", "age_group_place", "source", "source_url", "line", "bib", "sex")})
    cards = []
    for p in people:
        pid = p["page_id"]
        c = merge_person(p, rules.get(str(pid)), cl.get(pid), matches.get(str(pid), []), arche["racers"].get(str(pid), []))
        for e in earned.get(str(pid), []):           # All-Weather and Hill Climber, from mrhof.metrics (weather and climbs per finish)
            if not any(x["name"] == e["name"] for x in c["archetypes"]):
                c["archetypes"].append(e)
        c["stories"] = stories.get(str(pid), [])
        c["boston"] = sorted(boston.get(pid, []), key=lambda b: b["race_year"])
        pv = photo_versions.get(str(pid))
        if pv and c["photos"] and not c["photos"][0].get("local"):
            # the enhanced copy leads the tile; the original as the site serves it stays one click away
            c["photos"] = [{"url": pv["enhanced"], "local": True, "enhanced": True, "original": pv["original"], "source": pv["source"],
                            "caption": c["photos"][0].get("caption", ""), "alt": c["photos"][0].get("alt", "")}] + c["photos"]
        for st in c["stories"]:
            if st.get("kind") == "olympic_torch" and not any(b["name"] == "Olympic Torchbearer" for b in c["badges"]):
                c["badges"].insert(1 if c["badges"] and c["badges"][0]["name"] == "Founder" else 0,
                                   {"name": "Olympic Torchbearer", "hue": "gold", "why": f"carried the Olympic flame, {st.get('year')}"})
            if st.get("photo") and not c["photos"]:
                c["photos"] = [{"url": st["photo"], "local": True, "caption": st["title"], "alt": f"{c['name']} carrying the Olympic torch"}]
        cards.append(c)
    # pins: every race in the volumes by town, plus the inducted races
    pins: dict[str, dict] = defaultdict(lambda: {"town": "", "lat": None, "lon": None, "races": 0, "finishers": 0, "years": set(), "names": set()})
    for rf in sorted((DATA / "results").glob("races_*.json")):
        for r in json.loads(rf.read_text(encoding="utf-8")):
            m = re.fullmatch(r"(.+?),\s*ME", r.get("location") or "")
            if not m:
                continue
            t = m.group(1).strip().title().replace("So. ", "South ").replace("N. ", "North ")
            tw = towns.get(t)
            if not tw:
                continue
            pin = pins[t]
            pin.update({"town": t, "lat": tw["lat"], "lon": tw["lon"]})
            pin["races"] += 1
            pin["finishers"] += r.get("n_rows", 0)
            pin["years"].add(r["volume_year"])
            pin["names"].add(r["name"][:60])
    pin_list = [{**v, "years": sorted(v["years"]), "names": sorted(v["names"])[:12]} for v in pins.values()]
    boards = leaderboards(cards)
    ranks: dict[int, dict] = defaultdict(dict)
    for key, b in boards.items():
        if b.get("kind") == "time":
            for i, row in enumerate(b["rows"], 1):
                ranks[row["page_id"]][key] = {"rank": i, "of": len(b["rows"])}
    for c in cards:
        c["ranks"] = ranks.get(c["page_id"], {})
    out = {"version": VERSION, "built_from": {"site_fetched": ind.get("fetched"), "claude_batches": len(cl), "volumes": sorted(
        int(re.search(r"(\d{4})", f.name).group(1)) for f in (DATA / "results").glob("races_*.json"))},
        "cards": cards, "eras": eras.get("eras", []), "series": eras.get("series", {}), "pins": pin_list, "leaderboards": boards,
        "race_archetypes": arche.get("races", {}), "racer_vocabulary": arche.get("racer_vocabulary", {}),
        "race_vocabulary": arche.get("race_vocabulary", {})}
    (DATA / "cards.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"cards {len(cards)}; with Claude facts {sum(1 for c in cards if c['readers']['claude'])}; with volume finishes "
          f"{sum(1 for c in cards if c['readers']['volumes'])}; with a hometown {sum(1 for c in cards if c['hometown'])}; "
          f"with a photo {sum(1 for c in cards if c['photos'])}; badges {sum(len(c['badges']) for c in cards)}; pins {len(pin_list)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
