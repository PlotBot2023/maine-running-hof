"""Facts read out of the bios by rules: hometown, high school, college, birth year, times with their distance and year,
awards and accolades, and the roles a bio describes (coach, race director, official, founder).

This is the reader that runs on the owner's PC without Claude. A second reader (a Claude workflow, stored under
reader "claude") reads the same bios with the same fact types; both are kept in mrhof.bio_fact and the cards show
where they disagree.

    python -m mrhof.facts            data/inductees.json -> data/facts_rules.json
"""

from __future__ import annotations

import json
import re
import sys

from mrhof.paths import DATA

READER_VERSION = "rules-2026-11-29.1"

TIME_IN = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d{1,2})?(?![\d:])")
YEAR_IN = re.compile(r"\b(19[0-9]{2}|20[0-2][0-9])\b")

DIST_WORDS: list[tuple[re.Pattern, str, float]] = [
    (re.compile(r"\bhalf[\s-]*marathon\b|\b13\.1\s*M?\b", re.I), "Half marathon", 21.0975),
    (re.compile(r"\bmarathon(?:s|er|ing)?\b|\b26\.2\s*M?\b", re.I), "Marathon", 42.195),
    (re.compile(r"\b10,?000\s*(?:m|meters?)\b|\b10K\b|\b10\s*km\b|\b10-k\b", re.I), "10K", 10.0),
    (re.compile(r"\b5,?000\s*(?:m|meters?)\b|\b5K\b|\b5\s*km\b", re.I), "5K", 5.0),
    (re.compile(r"\b3,?000\s*(?:m|meters?)\b|\b3K\b", re.I), "3000m", 3.0),
    (re.compile(r"\b3200\s*(?:m|meters?)?\b|\btwo[- ]mile\b|\b2[- ]mile\b|\b2 miles\b", re.I), "2 mile", 3.2187),
    (re.compile(r"\b1600\s*(?:m|meters?)?\b|\bmile\b", re.I), "Mile", 1.6093),
    (re.compile(r"\b1500\s*(?:m|meters?)?\b", re.I), "1500m", 1.5),
    (re.compile(r"\b880\b|\b800\s*(?:m|meters?)?\b", re.I), "800m", 0.8),
    (re.compile(r"\b15K\b", re.I), "15K", 15.0),
    (re.compile(r"\b8K\b", re.I), "8K", 8.0),
    (re.compile(r"\b(\d{1,2})[- ]?mile(?:r|s)?\b|\b(\d{1,2})\s*M\b", re.I), "miles", 0.0),
    (re.compile(r"\b50K\b|\b50\s*km\b", re.I), "50K", 50.0),
    (re.compile(r"\b100K\b", re.I), "100K", 100.0),
    (re.compile(r"\b50[- ]mile", re.I), "50 mile", 80.467),
    (re.compile(r"\b100[- ]mile", re.I), "100 mile", 160.934),
]

AWARDS: list[tuple[str, re.Pattern]] = [
    ("olympian", re.compile(r"\bOlympi(?:an|c|cs)\b")),
    ("olympic_trials", re.compile(r"\bOlympic Trials\b", re.I)),
    ("all_american", re.compile(r"\bAll[- ]Americ", re.I)),
    ("national_champion", re.compile(r"\b(?:national|NCAA|USATF|AAU|NAIA|TAC)\b[^.]{0,40}\b(?:champion|championship|title)|\bnational title", re.I)),
    ("new_england_champion", re.compile(r"\bNew England\b[^.]{0,30}\b(?:champion|championship|title)", re.I)),
    ("state_champion", re.compile(r"\b(?:state|Class [A-D]|Maine)\b[^.]{0,30}\b(?:champion|championship|title)", re.I)),
    ("state_record", re.compile(r"\bstate record", re.I)),
    ("course_record", re.compile(r"\bcourse record", re.I)),
    ("american_record", re.compile(r"\b(?:American|U\.?S\.?|world) record", re.I)),
    ("boston_marathon", re.compile(r"\bBoston Marathon", re.I)),
    ("beach_to_beacon", re.compile(r"\bBeach to Beacon|\bB2B\b|\bTDB2B\b", re.I)),
    ("masters", re.compile(r"\bmasters?\b", re.I)),
    ("age_group_wins", re.compile(r"\bage[- ]group\b[^.]{0,40}\b(?:win|won|first|title|champion|victor)", re.I)),
    ("runner_of_the_year", re.compile(r"\b(?:runner|athlete|coach|official|director)\s+of\s+the\s+year\b", re.I)),
    ("other_hall_of_fame", re.compile(r"\b(?!Maine Running Hall)(?:[A-Z][\w.]+\s+){1,4}Hall of Fame\b")),
    ("captain", re.compile(r"\bcaptain(?:ed)?\b", re.I)),
    ("coach", re.compile(r"\bcoach(?:ed|ing|es)?\b", re.I)),
    ("race_director", re.compile(r"\brace director\b|\bdirected (?:the|a)\b[^.]{0,40}\b(?:race|run|marathon|5K|10K)|\b(?:co-)?found(?:ed|er)\b[^.]{0,60}\b(?:race|run|marathon|relay|5K|10K|miler|classic)", re.I)),
    ("club_founder", re.compile(r"\b(?:co-)?found(?:ed|er|ing)\b[^.]{0,60}\b(?:club|striders|harriers|pacers|track club|running camp|series)", re.I)),
    ("official", re.compile(r"\bofficia(?:l|ted|ting)\b|\bclerk of (?:the )?course\b|\bstarter\b|\btimer\b", re.I)),
    ("writer", re.compile(r"\b(?:publish|editor|column|magazine|journalist|author|wrote)\w*\b", re.I)),
    ("board", re.compile(r"\bboard (?:member|of directors)\b|\bpresident\b|\btreasurer\b|\bsecretary\b", re.I)),
    ("military", re.compile(r"\b(?:Army|Navy|Marine|Air Force|World War|Vietnam|Korea)\b")),
]

HOMETOWN_RES = [
    re.compile(r"\b(?:native of|hails from|grew up in|raised in|from|resident of|lives in|lived in|moved to|of)\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2}),\s*(?:Maine|ME)\b"),
    re.compile(r"\b([A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2})\s+native\b"),
    re.compile(r"\b(?:native of|hails from|grew up in|raised in|born in|born and raised in)\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2})\b"),
    re.compile(r"\bof\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+){0,2}),\s*(?:Maine|ME)\b"),
]
HS_RE = re.compile(r"\b((?:[A-Z][\w.'\-]+\s){1,4}(?:High School|Regional High School|Academy|High|HS|Institute|Classical Institute|Memorial High School))\b")
COLLEGE_RE = re.compile(r"\b(University of (?:[A-Z][\w.'\-]+\s?){1,4}|(?:[A-Z][\w.'\-]+\s){1,3}(?:College|University|State University)|UMaine|USM|Bowdoin|Colby|Bates|Husson|UMO)\b")
BORN_RE = re.compile(r"\bborn\b[^.]{0,40}?\b((?:19|18)\d{2})\b|\((?:(?:19|18)\d{2})\s*[-–]\s*(?:19|20)\d{2}\)|\b((?:19|18)\d{2})\s*[-–]\s*(?:19|20)\d{2}\b")


def sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", text) if s.strip()]


def to_seconds(m: re.Match) -> int:
    h_or_m, mm, ss = int(m.group(1)), int(m.group(2)), m.group(3)
    return h_or_m * 3600 + mm * 60 + int(ss) if ss else h_or_m * 60 + mm


def distance_near(text: str) -> tuple[str, float | None]:
    for rx, label, km in DIST_WORDS:
        m = rx.search(text)
        if not m:
            continue
        if label == "miles":
            v = m.group(1) or m.group(2)
            try:
                miles = float(v)
            except (TypeError, ValueError):
                continue
            if 1 <= miles <= 100:
                return f"{v} mile", round(miles * 1.609344, 3)
            continue
        return label, km
    return "", None


def plausible(time_s: int, km: float | None) -> bool:
    """A time fits its distance when the pace is between 3:30 and 20:00 a mile; with no distance, any time over 3:30."""
    if time_s < 210:
        return False
    if not km:
        return True
    pace = time_s / (km / 1.609344)
    return 210 <= pace <= 1200


def times_of(bio: str) -> list[dict]:
    """Every clock time in a bio with the distance and year written near it, and the sentence it sits in."""
    out = []
    for sent in sentences(bio):
        for m in TIME_IN.finditer(sent):
            secs = to_seconds(m)
            lo, hi = max(0, m.start() - 90), min(len(sent), m.end() + 60)
            window = sent[lo:hi]
            label, km = distance_near(window)
            if not km:
                # a PR list line: "5K- 14:41" or "Marathon: 2:27:54" puts the distance at the line's start
                head = sent[max(0, m.start() - 25): m.start()]
                label, km = distance_near(head)
            if not plausible(secs, km):
                continue
            years = YEAR_IN.findall(window)
            event = ""
            em = re.search(r"\b(?:at|in|won|winning|at the|of the)\s+(?:the\s+)?((?:19|20)\d{2}\s+)?((?:[A-Z][\w.'&-]+\s){1,5}(?:Marathon|10K|5K|Classic|Half|Relay|Championships?|Nationals|Festival|Mile|Miler|Run|Race|Trials|Games|Invitational|Meet))", window)
            if em:
                event = em.group(2).strip()
            is_pr = bool(re.search(r"\b(?:PR|personal (?:record|best)|best|fastest|PB)\b", window, re.I))
            out.append({"time_text": m.group(0), "time_s": secs, "distance_text": label, "distance_km": km,
                        "year": int(years[0]) if years else None, "event": event, "pr": is_pr, "sentence": sent})
    return out


def hometowns(bio: str, towns: set[str]) -> list[dict]:
    out, seen = [], set()
    for k, rx in enumerate(HOMETOWN_RES):
        for m in rx.finditer(bio):
            town = m.group(1).strip()
            if town.lower() in seen or town in ("Maine", "Hall", "Fame", "University", "College", "Running"):
                continue
            in_maine = town in towns or k in (0, 3)
            conf = 0.9 if k == 0 else 0.75 if k == 3 else 0.6
            if town in towns:
                conf = min(0.95, conf + 0.1)
            if k == 2 and town not in towns:
                conf = 0.45
            seen.add(town.lower())
            out.append({"value": town, "in_maine": in_maine, "confidence": conf,
                        "sentence": next((s for s in sentences(bio) if town in s), "")})
    return out


def schools(bio: str) -> tuple[list[dict], list[dict]]:
    hs, col, seen = [], [], set()
    for m in HS_RE.finditer(bio):
        v = re.sub(r"\s+", " ", m.group(1)).strip()
        if re.search(r"\b(?:University|College)\b", v) or v.lower() in seen or len(v) < 6:
            continue
        if re.match(r"^(?:At|In|The|His|Her|For|From|Of|And|After|While|Where)\b", v):
            v = " ".join(v.split()[1:])
        seen.add(v.lower())
        hs.append({"value": v, "sentence": next((s for s in sentences(bio) if v in s), "")})
    for m in COLLEGE_RE.finditer(bio):
        v = re.sub(r"\s+", " ", m.group(1)).strip()
        if re.match(r"^(?:At|In|The|His|Her|For|From|Of|And|After|While|Where)\b", v):
            v = " ".join(v.split()[1:])
        v = {"UMO": "University of Maine", "UMaine": "University of Maine", "USM": "University of Southern Maine"}.get(v, v)
        if v.lower() in seen or len(v) < 5:
            continue
        seen.add(v.lower())
        col.append({"value": v, "sentence": next((s for s in sentences(bio) if v in s or m.group(1) in s), "")})
    return hs, col


def birth_year(bio: str) -> dict | None:
    m = BORN_RE.search(bio)
    if not m:
        return None
    y = m.group(1) or m.group(2) or re.search(r"(?:19|18)\d{2}", m.group(0)).group(0)
    return {"value": y, "sentence": next((s for s in sentences(bio) if m.group(0) in s), "")}


def awards(bio: str) -> list[dict]:
    out = []
    for sent in sentences(bio):
        for kind, rx in AWARDS:
            m = rx.search(sent)
            if m:
                out.append({"award_type": kind, "match": m.group(0)[:80], "sentence": sent})
    return out


def facts_for(p: dict, towns: set[str]) -> list[dict]:
    bio = p.get("bio", "")
    facts: list[dict] = []
    for h in hometowns(bio, towns):
        facts.append({"fact_type": "hometown", "value": h["value"], "detail": {"in_maine": h["in_maine"]}, "sentence": h["sentence"],
                      "confidence": h["confidence"]})
    hs, col = schools(bio)
    facts += [{"fact_type": "high_school", "value": x["value"], "detail": {}, "sentence": x["sentence"], "confidence": 0.7} for x in hs]
    facts += [{"fact_type": "college", "value": x["value"], "detail": {}, "sentence": x["sentence"], "confidence": 0.7} for x in col]
    b = birth_year(bio)
    if b:
        facts.append({"fact_type": "birth_year", "value": b["value"], "detail": {}, "sentence": b["sentence"], "confidence": 0.6})
    for t in times_of(bio):
        facts.append({"fact_type": "pr" if t["pr"] else "result", "value": t["time_text"],
                      "detail": {k: t[k] for k in ("time_s", "distance_text", "distance_km", "year", "event")},
                      "sentence": t["sentence"], "confidence": 0.8 if t["distance_km"] else 0.5})
    for a in awards(bio):
        facts.append({"fact_type": "award" if a["award_type"] not in ("coach", "race_director", "club_founder", "official", "writer", "board", "military", "captain") else "role",
                      "value": a["award_type"], "detail": {"match": a["match"]}, "sentence": a["sentence"], "confidence": 0.6})
    # one row per (type, value): keep the first sentence, count the rest
    merged: dict[tuple, dict] = {}
    for f in facts:
        key = (f["fact_type"], f["value"].lower(), json.dumps(f["detail"].get("time_s")) if f["fact_type"] in ("pr", "result") else "")
        if key in merged:
            merged[key]["detail"]["mentions"] = merged[key]["detail"].get("mentions", 1) + 1
        else:
            f["detail"]["mentions"] = 1
            merged[key] = f
    return list(merged.values())


def main(argv=None) -> int:
    d = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    towns = {t["name"] for t in json.loads((DATA / "maine_towns.json").read_text(encoding="utf-8"))["towns"]}
    out = {"reader": "rules", "reader_version": READER_VERSION, "facts": {}}
    people = d["people"] + [dict(a, page_id=900000 + k) for k, a in enumerate(d.get("announced_2026", []), 1)]
    counts: dict[str, int] = {}
    with_time = 0
    for p in people:
        fs = facts_for(p, towns)
        out["facts"][str(p["page_id"])] = {"name": p["name"], "kind": p["kind"], "class_year": p["class_year"], "facts": fs}
        for f in fs:
            counts[f["fact_type"]] = counts.get(f["fact_type"], 0) + 1
        if any(f["fact_type"] in ("pr", "result") for f in fs):
            with_time += 1
    (DATA / "facts_rules.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"inductees {len(people)}, with a dated or distanced time {with_time}, facts {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
