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
               "State Champion", "Course Record", "Hall of Famer"]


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
        b.append({"name": "Hall of Famer", "hue": "violet", "why": "inducted into another hall of fame too"})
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
    for m in finishes:
        results.append({"event": m["race"], "distance_text": m["distance_text"], "distance_km": m["distance_km"], "time_s": m["time_s"],
                        "year": int(m["race_date"][:4]) if m.get("race_date") else m["volume_year"], "place": m.get("place"), "pr": False,
                        "surface": "road", "source": "results volume", "sentence": f"{m['name_as_printed']}, age {m['age']}, {m['city']} {m['state']}",
                        "grounds": m.get("grounds")})
    # best by distance, from everything dated or not
    best: dict[str, dict] = {}
    for r in results:
        d = r["distance_text"] or "other"
        if d != "other" and (d not in best or r["time_s"] < best[d]["time_s"]):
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
        "n_volume_finishes": len(finishes),
        "years_active": sorted({r["year"] for r in results if r.get("year")}),
        "badges": badges_for(p, p.get("roles", []), awards),
        "archetypes": arche,
        "photos": p.get("photos", []),
        "bio": p.get("bio", ""),
        "readers": {"rules": bool(facts), "claude": bool(cl), "volumes": bool(finishes)},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claude-dir", default="")
    a = ap.parse_args(argv)
    ind = load_json(DATA / "inductees.json", {})
    rules = load_json(DATA / "facts_rules.json", {"facts": {}})["facts"]
    cl = claude_facts(Path(a.claude_dir) if a.claude_dir else None)
    matches = load_json(DATA / "inductee_results.json", {"matches": {}})["matches"]
    arche = load_json(DATA / "archetypes.json", {"racers": {}, "races": {}})
    eras = load_json(DATA / "eras.json", {"eras": [], "series": {}})
    towns = {t["name"]: t for t in load_json(DATA / "maine_towns.json", {"towns": []})["towns"]}
    people = ind["people"] + [dict(x, page_id=900000 + k) for k, x in enumerate(ind.get("announced_2026", []), 1)]
    cards = []
    for p in people:
        pid = p["page_id"]
        cards.append(merge_person(p, rules.get(str(pid)), cl.get(pid), matches.get(str(pid), []), arche["racers"].get(str(pid), [])))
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
    out = {"version": VERSION, "built_from": {"site_fetched": ind.get("fetched"), "claude_batches": len(cl), "volumes": sorted(
        int(re.search(r"(\d{4})", f.name).group(1)) for f in (DATA / "results").glob("races_*.json"))},
        "cards": cards, "eras": eras.get("eras", []), "series": eras.get("series", {}), "pins": pin_list,
        "race_archetypes": arche.get("races", {}), "racer_vocabulary": arche.get("racer_vocabulary", {}),
        "race_vocabulary": arche.get("race_vocabulary", {})}
    (DATA / "cards.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"cards {len(cards)}; with Claude facts {sum(1 for c in cards if c['readers']['claude'])}; with volume finishes "
          f"{sum(1 for c in cards if c['readers']['volumes'])}; with a hometown {sum(1 for c in cards if c['hometown'])}; "
          f"with a photo {sum(1 for c in cards if c['photos'])}; badges {sum(len(c['badges']) for c in cards)}; pins {len(pin_list)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
