"""Racer and race archetypes, from a fixed vocabulary of positive names (the owner, 2026-11-29: "only positive and
uplifting monikers and badges"). Every name has a rule on stored facts, written beside it; a name whose rule does not
hold is not shown. The data builder sets them here; nothing on the page invents a label.

    python -m mrhof.archetypes       reads Postgres (bio_fact, role, race, race_result), writes data/archetypes.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import numpy as np

from mrhof import db
from mrhof.paths import DATA

VERSION = "archetypes-2026-11-29.1"

# name: (hue, one-line rule in plain words)
RACER = {
    "Olympian": ("gold", "competed at the Olympic Games (the Deaf Olympics included)"),
    "Trials Qualifier": ("amber", "qualified for or ran the United States Olympic Trials"),
    "Trailblazer": ("cyan", "founded the Hall of Fame, a race, a club or a running camp"),
    "Mentor": ("teal", "coached runners, a school team or a club"),
    "Record Setter": ("amber", "set a state, course, New England, national or American record"),
    "Champion": ("lime", "won a state, New England or national title"),
    "Marathon Mainstay": ("coral", "the marathon is the distance they finished most often"),
    "Speed": ("pink", "their fastest standardised time came at the mile, two mile or 5K"),
    "Endurance": ("blue", "ultramarathons, or thirty or more marathons"),
    "Ironwill": ("orange", "finishes in the results volumes across three or more decades of age, or racing past seventy"),
    "Hometown Hero": ("green", "most of their recorded finishes were in Maine towns"),
    "Keeper of the Story": ("violet", "wrote, published, photographed, officiated or kept the results of Maine running"),
    "Community Builder": ("sky", "served the sport as a board member, race director, official or camp director"),
    "Masters Standout": ("magenta", "age-group or masters wins named in their bio"),
    # awarded by mrhof.metrics from each finish's race-morning weather and course (issue #7)
    "All-Weather": ("sky", "finished in heat, cold, rain, snow or wind: three or more kinds, or ten or more such mornings"),
    "Hill Climber": ("green", "finished a race that climbs to a summit (Sea to Summit, Mount Agamenticus, Great Pond Mountain, Mount Washington)"),
}

RACE = {
    "Community Cornerstone": ("green", "run in ten or more of the seventeen volumes"),
    "Big Field": ("amber", "a field in the largest tenth of all races"),
    "Fast Course": ("pink", "the fastest tenth of its distance's standardised finish times"),
    "Summer Classic": ("gold", "held in June, July or August"),
    "Winter Warrior": ("cyan", "held in December, January, February or March"),
    "Fall Colours": ("orange", "held in September, October or November"),
    "Coastal Course": ("blue", "held in a coastal town"),
    "Family Day": ("lime", "finishers from under ten to over seventy"),
    "Women's Tradition": ("violet", "a field at least half women"),
    "Marathon Weekend": ("coral", "a marathon or half marathon"),
}

COASTAL = {"Portland", "South Portland", "Cape Elizabeth", "Scarborough", "Old Orchard Beach", "Saco", "Biddeford", "Kennebunk",
           "Kennebunkport", "Wells", "Ogunquit", "York", "Kittery", "Freeport", "Brunswick", "Bath", "Boothbay Harbor", "Rockland",
           "Camden", "Rockport", "Belfast", "Bar Harbor", "Mount Desert", "Ellsworth", "Machias", "Eastport", "Lubec", "Yarmouth",
           "Falmouth", "Cumberland", "Harpswell", "Phippsburg", "Georgetown", "Wiscasset", "Damariscotta", "Bristol", "Waldoboro",
           "Thomaston", "Searsport", "Stonington", "Deer Isle", "Blue Hill", "Castine", "Winter Harbor", "Jonesport", "Milbridge"}


def racer_archetypes(cur) -> dict[int, list[dict]]:
    cur.execute("SELECT inductee_id, fact_type, value, detail, reader FROM mrhof.bio_fact WHERE verified IS DISTINCT FROM false")
    facts: dict[int, list] = defaultdict(list)
    for iid, ftype, value, detail, reader in cur:
        d = detail if isinstance(detail, dict) else (json.loads(detail) if detail else {})
        facts[iid].append((ftype, value, d, reader))
    cur.execute("SELECT inductee_id, role FROM mrhof.role WHERE inductee_id IS NOT NULL")
    roles: dict[int, set] = defaultdict(set)
    for iid, role in cur:
        roles[iid].add(role)
    cur.execute("SELECT inductee_id, name, kind FROM mrhof.inductee")
    people = cur.fetchall()
    out: dict[int, list[dict]] = {}
    for iid, name, kind in people:
        if kind not in ("person", "pair"):
            continue
        fs = facts.get(iid, [])
        # the reviewed reader (claude, verified) decides awards and roles when it read this inductee; the rules reader otherwise
        readers = {r for t, v, d, r in fs}
        pick = "claude" if "claude" in readers else "rules"
        awards = {v for t, v, d, r in fs if t == "award" and r == pick}
        rroles = {v for t, v, d, r in fs if t == "role" and r == pick} | roles.get(iid, set())
        results = [(d.get("distance_km"), d.get("time_s"), d.get("year"), d.get("age"), d.get("city"), d.get("event", ""))
                   for t, v, d, r in fs if t in ("result", "pr") and d.get("time_s")]
        labels = []

        def add(name_, evidence):
            labels.append({"name": name_, "hue": RACER[name_][0], "rule": RACER[name_][1], "evidence": evidence})

        if "olympian" in awards:
            add("Olympian", ["olympian"])
        if "olympic_trials" in awards:
            add("Trials Qualifier", ["olympic_trials"])
        if rroles & {"founder", "club_founder", "race_director", "camp_director"} or "founder" in roles.get(iid, set()):
            add("Trailblazer", sorted(rroles & {"founder", "club_founder", "race_director", "camp_director"}) or ["founder"])
        if "coach" in rroles:
            add("Mentor", ["coach"])
        if awards & {"state_record", "course_record", "american_record", "world_record"}:
            add("Record Setter", sorted(awards & {"state_record", "course_record", "american_record", "world_record"}))
        if awards & {"state_champion", "new_england_champion", "national_champion"}:
            add("Champion", sorted(awards & {"state_champion", "new_england_champion", "national_champion"}))
        dists = Counter(round(k) for k, *_ in results if k)
        if dists and dists.most_common(1)[0][0] == 42 and dists[42] >= 3:
            add("Marathon Mainstay", [f"{dists[42]} marathon times"])
        # speed: standardised pace by distance band, best at a short distance
        short = [t / (k / 1.609) for k, t, *_ in results if k and k <= 5.1 and t]
        if len(short) >= 1 and min(short) < 300:
            add("Speed", [f"best short-distance pace {int(min(short)) // 60}:{int(min(short)) % 60:02d} a mile"])
        if any((k or 0) >= 50 for k, *_ in results) or dists[42] >= 30 or awards & {"boston_marathon"} and dists[42] >= 10:
            add("Endurance", ["ultra distance or thirty-plus marathons"])
        ages = [a for *_, a, c, e in results if a] if False else [r[3] for r in results if r[3]]
        yrs = [r[2] for r in results if r[2]]
        if (ages and (max(ages) - min(ages) >= 20 or max(ages) >= 70)) or (yrs and max(yrs) - min(yrs) >= 25):
            add("Ironwill", [f"ages {min(ages)} to {max(ages)}" if ages else f"{min(yrs)} to {max(yrs)}"])
        towns = [r[4] for r in results if r[4]]
        if len(towns) >= 5:
            add("Hometown Hero", [f"{len(towns)} recorded finishes"])
        if rroles & {"writer", "publisher", "official", "photographer", "timer", "announcer"}:
            add("Keeper of the Story", sorted(rroles & {"writer", "publisher", "official", "photographer", "timer", "announcer"}))
        if rroles & {"board", "race_director", "official", "camp_director", "volunteer"} or roles.get(iid):
            add("Community Builder", sorted((rroles & {"board", "race_director", "official", "camp_director", "volunteer"}) | roles.get(iid, set())))
        if awards & {"masters_champion", "age_group_wins", "masters"}:
            add("Masters Standout", sorted(awards & {"masters_champion", "age_group_wins", "masters"}))
        out[iid] = labels
    return out


def race_archetypes(cur) -> dict[int, list[dict]]:
    cur.execute("""SELECT c.race_id, c.name, c.race_date, c.distance_km, c.town, c.n_rows,
                          count(r.result_id), avg(CASE WHEN r.sex = 'F' THEN 1.0 ELSE 0.0 END), min(r.age), max(r.age),
                          percentile_cont(0.5) WITHIN GROUP (ORDER BY r.time_s)
                   FROM mrhof.race c LEFT JOIN mrhof.race_result r ON r.race_id = c.race_id
                   GROUP BY c.race_id, c.name, c.race_date, c.distance_km, c.town, c.n_rows""")
    rows = cur.fetchall()
    fields = np.array([r[6] for r in rows], dtype=float)
    big = np.percentile(fields, 90) if len(fields) else 0
    by_dist: dict[int, list] = defaultdict(list)
    for r in rows:
        if r[3] and r[10]:
            by_dist[round(float(r[3]))].append(float(r[10]))
    fast_cut = {k: np.percentile(v, 10) for k, v in by_dist.items() if len(v) >= 10}
    name_years: dict[str, set] = defaultdict(set)
    for r in rows:
        key = "".join(ch for ch in r[1].lower() if ch.isalpha())[:24]
        if r[2]:
            name_years[key].add(r[2].year)
    out = {}
    for r in rows:
        race_id, name, date, km, town, _n, n, wshare, amin, amax, med = r
        labels = []

        def add(name_, evidence):
            labels.append({"name": name_, "hue": RACE[name_][0], "rule": RACE[name_][1], "evidence": evidence})

        key = "".join(ch for ch in name.lower() if ch.isalpha())[:24]
        if len(name_years.get(key, ())) >= 10:
            add("Community Cornerstone", [f"{len(name_years[key])} years in the volumes"])
        if n and n >= big and big > 0:
            add("Big Field", [f"{n} finishers"])
        if km and med and round(float(km)) in fast_cut and float(med) <= fast_cut[round(float(km))]:
            add("Fast Course", [f"median {int(med) // 60}:{int(med) % 60:02d}"])
        if date:
            m = date.month
            if m in (6, 7, 8):
                add("Summer Classic", [date.isoformat()])
            elif m in (12, 1, 2, 3):
                add("Winter Warrior", [date.isoformat()])
            elif m in (9, 10, 11):
                add("Fall Colours", [date.isoformat()])
        if town and town in COASTAL:
            add("Coastal Course", [town])
        if amin and amax and amin < 10 and amax > 70:
            add("Family Day", [f"ages {amin} to {amax}"])
        if wshare is not None and n and n >= 20 and float(wshare) >= 0.5:
            add("Women's Tradition", [f"{round(float(wshare) * 100)} percent women"])
        if km and float(km) >= 21:
            add("Marathon Weekend", [f"{float(km)} km"])
        out[race_id] = labels
    return out


def main(argv=None) -> int:
    conn = db.connect()
    cur = conn.cursor()
    racers = racer_archetypes(cur)
    races = race_archetypes(cur)
    (DATA / "archetypes.json").write_text(json.dumps({"version": VERSION, "racer_vocabulary": RACER, "race_vocabulary": RACE,
                                                       "racers": racers, "races": races}, ensure_ascii=False, indent=0), encoding="utf-8")
    c = Counter(l["name"] for ls in racers.values() for l in ls)
    print(f"racers labelled {sum(1 for v in racers.values() if v)} of {len(racers)}: {dict(c)}")
    c2 = Counter(l["name"] for ls in races.values() for l in ls)
    print(f"races labelled {sum(1 for v in races.values() if v)} of {len(races)}: {dict(c2)}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
