"""The Results Project volumes: one PDF a year (1999 to 2015) of Maine road race results, read into races and finisher rows.

Each volume is a compilation of the timers' own result files, fixed width, mostly RunScore and Granite State formats: a
race title block (name, place, date, sometimes the timer), a column header, a ruler of equals signs, then one line per
finisher. The ruler gives the exact column spans, so a row is sliced by them, which keeps multi-word names and towns
whole. A block with a header but no ruler, or no header at all, falls back to a token parser.

    python -m mrhof.results_parse                     parse every volume in the archive cache, write data/results_summary.json
    python -m mrhof.results_parse --year 1999         one volume
    python -m mrhof.results_parse --year 1999 --show  print the first races

Every finisher row keeps the line it came from (raw_line), its page and its section (overall, an age group, a team
list), so nothing read is lost and any parse can be checked against the page.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

from mrhof.paths import DATA, RAW_ARCHIVE, TEXT, ensure_dirs

TIME_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?(?:\.\d{1,2})?$")
TIME_IN = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\.\d{1,2})?\b")
RULER_RE = re.compile(r"^\s*(=+\s+){2,}=+\s*$|^\s*(-+\s+){2,}-+\s*$")
PAGE_RE = re.compile(r"^\s*Page\s+\d+\s*$", re.I)
DATE_RES = [
    re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\.?\s+(\d{1,2}),?\s+((?:19|20)\d{2})\b", re.I),
    re.compile(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(\d{1,2}),?\s+((?:19|20)\d{2})\b", re.I),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/((?:19|20)?\d{2})\b"),
    re.compile(r"\b(\d{1,2})-(\d{1,2})-((?:19|20)?\d{2})\b"),
    re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})\b", re.I),
]
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTHS["sept"] = 9

# distances as they are written in race titles, to kilometres
DISTANCES: list[tuple[re.Pattern, str, float]] = [
    (re.compile(r"\bhalf[\s-]*marathon\b|\b13\.1\b|\bhalf\b", re.I), "Half marathon", 21.0975),
    (re.compile(r"\bmarathon\b|\b26\.2\b", re.I), "Marathon", 42.195),
    (re.compile(r"\bultra\b|\b50\s*k\b|\b50k\b", re.I), "50K", 50.0),
    (re.compile(r"\b100\s*mile", re.I), "100 mile", 160.934),
    (re.compile(r"\b50\s*mile", re.I), "50 mile", 80.467),
    (re.compile(r"\b30\s*k\b", re.I), "30K", 30.0),
    (re.compile(r"\b25\s*k\b", re.I), "25K", 25.0),
    (re.compile(r"\b20\s*k\b", re.I), "20K", 20.0),
    (re.compile(r"\b15\s*k\b", re.I), "15K", 15.0),
    (re.compile(r"\b12\s*k\b", re.I), "12K", 12.0),
    (re.compile(r"\b10\s*k\b|\b10,?000\s*m", re.I), "10K", 10.0),
    (re.compile(r"\b8\s*k\b", re.I), "8K", 8.0),
    (re.compile(r"\b5\s*k\b|\b5,?000\s*m", re.I), "5K", 5.0),
    (re.compile(r"\b4\s*k\b", re.I), "4K", 4.0),
    (re.compile(r"\b3\s*k\b", re.I), "3K", 3.0),
    (re.compile(r"\b(\d{1,2}(?:\.\d)?)\s*[- ]?\s*mile(?:r|s)?\b|\b(\d{1,2}(?:\.\d)?)\s*M\b", re.I), "miles", 0.0),
    (re.compile(r"\b(\d{1,2})\s+on\s+the\s+(\d{1,2})", re.I), "miles-on-the", 0.0),
]

# column header words, as the timers write them, to one key each
COLS = {
    "place": "place", "pl": "place", "plac": "place", "pos": "place", "rank": "place", "overall": "place", "ovr": "place",
    "div/tot": "divtot", "di/to": "divtot", "divpl": "divpl", "tot": "tot", "div": "div", "divpl tot": "divtot",
    "gen/tot": "sextot", "sex/tot": "sextot", "g/tot": "sextot", "/tot": "sextot",
    "guntime": "gun", "gun": "gun", "gun time": "gun", "nettime": "net", "net": "net", "net time": "net", "chip": "net",
    "chiptime": "net", "time": "time", "finish": "time", "mtime": "time", "ftime": "time", "clock": "gun",
    "pace": "pace", "name": "name", "athlete name": "name", "first name last": "name", "first name last name": "name",
    "first last name": "name", "athlete": "name", "runner": "name", "first name": "first", "first": "first",
    "last name": "last", "last": "last",
    "ag": "age", "age": "age", "s": "sex", "sex": "sex", "g": "sex", "gen": "sex", "sx": "sex", "m/f": "sex",
    "city": "city", "town": "city", "city/state": "city", "city/state/country": "city", "city / state/ nat": "city",
    "city st": "city", "hometown": "city", "st": "state", "state": "state",
    "race#": "bib", "no.": "bib", "no": "bib", "bib": "bib", "bib#": "bib", "comp#": "bib", "id#": "bib", "num": "bib",
    "club": "team", "team": "team", "school": "team", "corp": "team", "affiliation": "team",
    "tmpl": "teamplace", "class": "grade", "yr": "grade", "gr": "grade", "score": "score", "half": "split", "early": "flag",
    "cou": "country", "country": "country", "nat": "country", "surv": "flag", "fire f.": "flag",
}
STATES = {"ME", "NH", "VT", "MA", "CT", "RI", "NY", "NJ", "PA", "FL", "CA", "TX", "OH", "MD", "VA", "NC", "SC", "GA", "DC",
          "ON", "QC", "NB", "NS", "PE", "IL", "MI", "WI", "MN", "CO", "WA", "OR", "AZ", "DE", "KY", "TN", "AL", "MO", "IA",
          "IN", "KS", "NE", "NV", "NM", "OK", "UT", "WV", "AR", "LA", "MS", "ID", "MT", "ND", "SD", "WY", "AK", "HI"}


@dataclass
class Race:
    volume_year: int
    page_from: int
    page_to: int
    title_lines: list[str]
    name: str = ""
    date: str = ""           # ISO date when it could be read
    date_text: str = ""
    distance_text: str = ""
    distance_km: float | None = None
    location: str = ""
    timer: str = ""
    header: str = ""
    columns: list[str] = field(default_factory=list)
    method: str = ""          # ruler | header | tokens
    n_rows: int = 0


@dataclass
class Row:
    race_index: int
    volume_year: int
    page: int
    section: str
    place: int | None
    name: str
    age: int | None
    sex: str
    city: str
    state: str
    gun_s: int | None
    net_s: int | None
    time_s: int | None
    pace_s: int | None
    divtot: str
    div: str
    bib: str
    team: str
    raw_line: str
    method: str


def to_seconds(t: str) -> int | None:
    if not t or not TIME_RE.match(t.strip()):
        return None
    t = t.strip().split(".")[0]
    parts = [int(x) for x in t.split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def parse_date(text: str, volume_year: int) -> tuple[str, str]:
    for k, rx in enumerate(DATE_RES):
        m = rx.search(text)
        if not m:
            continue
        g = m.groups()
        try:
            if k in (0, 1):
                mo, d, y = MONTHS[g[0][:3].lower()] if g[0].lower() != "sept" else 9, int(g[1]), int(g[2])
            elif k in (2, 3):
                mo, d, y = int(g[0]), int(g[1]), int(g[2])
                if y < 100:
                    y += 2000 if y < 50 else 1900
            else:
                mo, d, y = MONTHS[g[0][:3].lower()], int(g[1]), volume_year
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)
        except (KeyError, ValueError):
            continue
    return "", ""


def parse_distance(text: str) -> tuple[str, float | None]:
    for rx, label, km in DISTANCES:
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
        if label == "miles-on-the":
            miles = float(m.group(1))
            return f"{m.group(1)} mile", round(miles * 1.609344, 3)
        return label, km
    return "", None


def spans_of(ruler: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"[=\-]+", ruler)]


def header_keys(header: str, spans: list[tuple[int, int]]) -> list[str]:
    keys = []
    for a, b in spans:
        lo, hi = max(0, a - 1), b + 1
        word = header[lo:hi].strip().lower()
        word = re.sub(r"\s+", " ", word).strip(" .,:")
        word = {"bibno": "bib", "bib no": "bib", "bibno.": "bib", "div pl": "divpl", "age group": "div", "agegroup": "div",
                "net time": "net", "gun time": "gun", "chip time": "net", "clock time": "gun", "o/a": "place", "oa": "place"}.get(word, word)
        keys.append(COLS.get(word, COLS.get(word.replace(" ", ""), word or "?")))
    return keys


def slice_row(line: str, spans: list[tuple[int, int]]) -> list[str]:
    out = []
    for i, (a, b) in enumerate(spans):
        hi = b + 1 if i == len(spans) - 1 else b + 1
        if i == len(spans) - 1:
            hi = max(hi, len(line))
        out.append(line[a:hi].strip())
    return out


def row_from_fields(keys: list[str], fields: list[str], base: dict) -> Row | None:
    d = dict.fromkeys(("place", "name", "first", "last", "age", "sex", "city", "state", "gun", "net", "time", "pace",
                       "divtot", "div", "bib", "team"), "")
    for k, v in zip(keys, fields):
        if k in d and v and not d[k]:
            d[k] = v
        elif k in d and v:
            d[k] = d[k] + " " + v
    name = d["name"] or (d["first"] + " " + d["last"]).strip()
    place = int(d["place"]) if re.fullmatch(r"\d{1,5}", d["place"]) else None
    times = {k: to_seconds(d[k]) for k in ("gun", "net", "time", "pace")}
    if place is None and not any(times.values()):
        return None
    if not name or not re.search(r"[A-Za-z]{2}", name):
        return None
    age = int(d["age"]) if re.fullmatch(r"\d{1,3}", d["age"]) else None
    sex = d["sex"].upper()[:1] if d["sex"] else ""
    city, state = d["city"], d["state"].upper()[:2]
    if not state:
        m = re.search(r"\b([A-Z]{2})\b\s*$", city)
        if m and m.group(1) in STATES:
            state, city = m.group(1), city[: m.start()].strip()
    t = times["net"] or times["time"] or times["gun"]
    return Row(race_index=base["race_index"], volume_year=base["volume_year"], page=base["page"], section=base["section"],
               place=place, name=re.sub(r"\s+", " ", name), age=age, sex=sex, city=city, state=state,
               gun_s=times["gun"], net_s=times["net"], time_s=t, pace_s=times["pace"], divtot=d["divtot"], div=d["div"],
               bib=d["bib"], team=d["team"], raw_line=base["raw_line"], method=base["method"])


def display_name(name: str) -> str:
    """'Robinson, Craig' reads 'Craig Robinson'; anything else stays as written, single spaced."""
    name = re.sub(r"\s+", " ", name.strip().strip("*"))
    m = re.fullmatch(r"([A-Za-z'\-. ]+),\s*([A-Za-z'\-. ]+)", name)
    if m and len(m.group(1).split()) <= 2:
        return f"{m.group(2).strip()} {m.group(1).strip()}"
    return name


def _is_time(t: str) -> bool:
    return bool(TIME_RE.match(t.rstrip("*")))


def _fits(key: str, tok: str) -> bool:
    """Does one token fit a fixed-shape column?"""
    if key == "place":
        return bool(re.fullmatch(r"\d{1,5}\.?", tok))
    if key in ("divtot", "sextot"):
        return bool(re.fullmatch(r"\d{1,5}/\d{1,5}", tok))
    if key == "div":
        return bool(re.fullmatch(r"[MFmf]?\d{1,2}[-&]?\d{0,2}|[MF]-?\d{1,2}\+?|[MF]?\d{2}&?(Under|Over|under|over|\+)?|OPEN|MAST|Open|Masters?|Under|Over|M|F", tok))
    if key in ("gun", "net", "time", "split"):
        return _is_time(tok)
    if key == "pace":
        return _is_time(tok) and (to_seconds(tok.rstrip("*")) or 0) < 40 * 60
    if key == "age":
        return bool(re.fullmatch(r"\d{1,2}", tok)) or bool(re.fullmatch(r"[MF]\d{1,2}", tok))
    if key == "sex":
        return tok.upper() in ("M", "F", "W", "X") or bool(re.fullmatch(r"[MF]\d{1,2}", tok))
    if key == "bib":
        return bool(re.fullmatch(r"\d{1,5}", tok))
    if key == "state":
        return bool(re.fullmatch(r"[A-Z]{2}", tok))
    if key in ("flag", "grade", "score", "teamplace", "divpl", "tot", "country"):
        return len(tok) <= 6
    return False


VARIABLE = ("name", "first", "last", "city", "team")


def row_by_keys(line: str, keys: list[str], base: dict) -> Row | None:
    """Tokens assigned to the header's columns in order; a name, a town or a club takes as many tokens as it needs,
    stopping where the next fixed-shape column fits the token that follows."""
    toks = line.split()
    if not toks or not keys or not re.fullmatch(r"\d{1,5}\.?", toks[0]):
        return None
    vals: dict[str, str] = {}
    i = 0
    for k_i, key in enumerate(keys):
        if i >= len(toks):
            break
        if key in VARIABLE:
            nxt = [k for k in keys[k_i + 1:] if k not in VARIABLE and k != "?"]
            words = []
            while i < len(toks):
                t = toks[i]
                if nxt and _fits(nxt[0], t) and (len(nxt) == 1 or i + 1 >= len(toks) or _fits(nxt[1], toks[i + 1]) or
                                                 nxt[1] in VARIABLE):
                    if words or key not in ("name", "first", "last"):
                        break
                words.append(t)
                i += 1
                if key in ("name", "first", "last") and len(words) >= 5:
                    break
            vals[key] = " ".join(words)
        else:
            t = toks[i]
            if _fits(key, t) or key == "?":
                vals[key] = vals.get(key, "")
                vals[key] = t if not vals[key] else vals[key]
                i += 1
            elif key in ("divtot", "sextot", "div", "bib", "flag", "team", "state", "country", "pace", "gun", "net"):
                continue        # an empty optional column
            else:
                return None
    d = {k: vals.get(k, "") for k in ("place", "name", "first", "last", "age", "sex", "city", "state", "gun", "net", "time",
                                      "pace", "divtot", "div", "bib", "team")}
    if re.fullmatch(r"[MF]\d{1,2}", d["age"]):
        d["sex"], d["age"] = d["age"][0], d["age"][1:]
    if re.fullmatch(r"[MF]\d{1,2}", d["sex"]):
        d["sex"], d["age"] = d["sex"][0], d["age"] or d["sex"][1:]
    name = d["name"] or (d["first"] + " " + d["last"]).strip()
    if not name or not re.search(r"[A-Za-z]{2}", name) or re.search(r"\d", name):
        return None
    times = {k: to_seconds(d[k].rstrip("*")) for k in ("gun", "net", "time", "pace")}
    t = times["net"] or times["time"] or times["gun"]
    if t is None:
        return None
    place = int(d["place"].rstrip(".")) if d["place"] else None
    age = int(d["age"]) if re.fullmatch(r"\d{1,2}", d["age"]) else None
    return Row(race_index=base["race_index"], volume_year=base["volume_year"], page=base["page"], section=base["section"],
               place=place, name=display_name(name), age=age, sex=d["sex"].upper()[:1], city=d["city"], state=d["state"].upper()[:2],
               gun_s=times["gun"], net_s=times["net"], time_s=t, pace_s=times["pace"], divtot=d["divtot"], div=d["div"],
               bib=d["bib"], team=d["team"], raw_line=base["raw_line"], method="keys")


def valid_row(r: Row | None, keys: list[str]) -> bool:
    if r is None:
        return False
    if re.search(r"\d", r.name) or len(r.name) < 3:
        return False
    if r.time_s is None and (any(k in keys for k in ("time", "net", "gun")) or TIME_IN.search(r.raw_line)):
        return False
    if r.age is not None and not 3 <= r.age <= 99:
        return False
    if r.state and not re.fullmatch(r"[A-Z]{2}", r.state):
        return False
    return True


def tokens_row(line: str, base: dict) -> Row | None:
    """No ruler and no usable header: place, times, age, sex by their shapes; the name is the first run of words."""
    toks = line.split()
    if len(toks) < 3 or not re.fullmatch(r"\d{1,5}\.?", toks[0]):
        return None
    times = [t for t in toks if TIME_RE.match(t)]
    if not times:
        return None
    place = int(toks[0].rstrip("."))
    secs = [to_seconds(t) for t in times]
    finish = max(s for s in secs if s is not None)
    pace = None
    if len(secs) >= 2:
        small = [s for s in secs if s is not None and s < 25 * 60 and s != finish]
        pace = small[-1] if small else None
    age = sex = None
    for i, t in enumerate(toks[1:], 1):
        if re.fullmatch(r"\d{1,2}", t) and 5 <= int(t) <= 99 and i + 1 < len(toks) and toks[i + 1].upper() in ("M", "F", "W"):
            age, sex = int(t), toks[i + 1].upper()[0]
            break
        if t.upper() in ("M", "F", "W") and i + 1 < len(toks) and re.fullmatch(r"\d{1,2}", toks[i + 1]) and 5 <= int(toks[i + 1]) <= 99:
            age, sex = int(toks[i + 1]), t.upper()[0]
            break
        if re.fullmatch(r"[MF]\d{1,2}", t):
            age, sex = int(t[1:]), t[0]
            break
    words = []
    for t in toks[1:]:
        if TIME_RE.match(t) or re.fullmatch(r"\d+/\d+", t) or re.fullmatch(r"\d{1,5}", t) or re.fullmatch(r"[MF]\d{2,4}|[MF]-\d+", t):
            if words:
                break
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*,?", t) and t.upper() not in ("M", "F", "W"):
            words.append(t)
        elif words:
            break
    name = display_name(" ".join(words[:4]))
    if not name or len(name) < 3:
        return None
    return Row(race_index=base["race_index"], volume_year=base["volume_year"], page=base["page"], section=base["section"],
               place=place, name=name, age=age, sex=sex or "", city="", state="", gun_s=None, net_s=None, time_s=finish,
               pace_s=pace, divtot="", div="", bib="", team="", raw_line=base["raw_line"], method="tokens")


NOT_PLACE = {"classic", "race", "run", "road", "miler", "marathon", "annual", "results", "overall", "half", "relay",
             "festival", "trot", "k", "m", "mile", "miles", "the", "of", "and", "at", "in", "for", "to", "by", "women",
             "men", "female", "male", "series", "walk", "event", "finish", "start", "course", "sunday", "saturday"}


def clean_title_block(lines: list[str]) -> list[str]:
    """The lines that can name a race: no page numbers, footnotes, stray result rows or long prose."""
    out = []
    for ln in lines:
        s = ln.strip()
        if not s or PAGE_RE.match(s) or s.startswith("*") or s.startswith("="):
            continue
        if re.match(r"^\d{1,5}\.?\s+[A-Z]", s) or (TIME_IN.search(s) and re.search(r"\b\d{1,2}\s+[MF]\b", s)):
            continue                      # a result row, whole or split across two lines
        if len(s) > 75 or (s.count(" ") > 9 and s.endswith(".")):
            continue
        if s.endswith(".") and not re.search(r"\d", s) and len(s.split()) <= 3:
            continue                      # the tail of a sentence of the volume's introduction
        out.append(s)
    return out[-8:]


def find_location(text: str) -> str:
    """'Cape Elizabeth, ME' out of a title block: up to three capitalised words before a state code."""
    best = ""
    for m in re.finditer(r",\s*(ME|Maine|NH|MA|VT|NB)\b", text):
        before = text[: m.start()].split()
        words: list[str] = []
        for w in reversed(before):
            if re.fullmatch(r"[A-Z][A-Za-z.'\-]*", w) and w.lower().strip(".") not in NOT_PLACE and not re.search(r"\d", w):
                words.insert(0, w)
                if len(words) == 3:
                    break
            else:
                break
        if words:
            st = m.group(1)
            cand = " ".join(words) + ", " + ("ME" if st == "Maine" else st)
            if not best or len(words) < len(best.split(",")[0].split()):
                best = cand
    return best


RACEISH = re.compile(r"(?i)\b(race|run|5k|10k|\d+k|mile|miler|marathon|half|classic|trot|relay|festival|annual|invitational|"
                     r"championship|series|challenge|dash|jog|sprint|shuffle|scramble|rover|road|trail|xc|cross)\b|\d")


def _same_race(a: "Race", b: "Race") -> bool:
    """Two title blocks name one race: the same words, or no new name, or a near match on the same date."""
    na = re.sub(r"[^a-z0-9]+", " ", a.name.lower()).strip()
    nb = re.sub(r"[^a-z0-9]+", " ", b.name.lower()).strip()
    if not nb or na == nb:
        return True
    if a.date and b.date and a.date != b.date:
        return False
    from rapidfuzz import fuzz
    return fuzz.token_set_ratio(na, nb) >= 85


def _adopt(cur: "Race", cand: "Race") -> bool:
    """A block that opened under a stray line (the volume's introduction, 'Last Completed Event') on the same date as the
    real title that follows takes that title: one race, not two."""
    if not cur.date or cur.date != cand.date or RACEISH.search(cur.name) or not RACEISH.search(cand.name):
        return False
    cur.name, cur.title_lines = cand.name, cand.title_lines
    cur.distance_text, cur.distance_km = cand.distance_text or cur.distance_text, cand.distance_km or cur.distance_km
    cur.location, cur.timer = cand.location or cur.location, cand.timer or cur.timer
    return True


def race_from_title(lines: list[str], volume_year: int, page: int) -> Race:
    lines = clean_title_block(lines) or [ln.strip() for ln in lines if ln.strip()][-3:]
    text = " ".join(lines)
    name = ""
    for ln in lines:
        s = ln.strip()
        if re.match(r"(?i)^(timing|results? by|sponsored|to benefit|weather|place\b|overall results|contact|www\.|http)", s):
            continue
        if len(s) > 4 and re.search(r"[A-Za-z]{3}", s) and not re.fullmatch(r"[A-Za-z.' ]+,\s*(ME|NH|MA|VT)\b.*", s):
            name = s
            break
    if not name and lines:
        name = lines[0]
    date, date_text = parse_date(name, volume_year)
    if not date:
        date, date_text = parse_date(text, volume_year)
    dist, km = parse_distance(name)
    if not km:
        dist, km = parse_distance(text)
    loc = find_location(text)
    timer = ""
    m = re.search(r"(?i)(?:timing|results?)\s+(?:by|provided by)[:\s]+([A-Za-z&.' ]{4,60}?)(?=\s{2,}|\(|\d|$)", text)
    if m:
        timer = m.group(1).strip()
    return Race(volume_year=volume_year, page_from=page, page_to=page, title_lines=[ln.rstrip() for ln in lines if ln.strip()],
                name=re.sub(r"\s+", " ", name), date=date, date_text=date_text, distance_text=dist, distance_km=km,
                location=loc, timer=timer)


SECTION_RE = re.compile(r"(?i)^\s*\*{0,3}\s*((?:male|female|men|women|boys|girls|m|f|overall|team|age[- ]group|masters|seniors|open|walk|wheel)[^=]{0,60})\*{0,3}\s*$")


def parse_volume(pdf_path: Path, volume_year: int, text_dir: Path | None = None) -> tuple[list[Race], list[Row]]:
    doc = fitz.open(pdf_path)
    races: list[Race] = []
    rows: list[Row] = []
    pending: list[str] = []            # lines since the last results block: the next race's title block
    spans: list[tuple[int, int]] = []
    keys: list[str] = []
    header_line = ""
    section = "overall"
    cur: Race | None = None
    method = ""
    blank_run = 0
    text_out = []
    for pno in range(len(doc)):
        page = pno + 1
        text = doc[pno].get_text("text")
        text_out.append(f"\f--- page {page} ---\n{text}")
        lines = text.split("\n")
        for i, line in enumerate(lines):
            s = line.rstrip()
            if not s.strip():
                blank_run += 1
                continue
            if PAGE_RE.match(s):
                continue
            if RULER_RE.match(s) and len(s.strip()) > 20:
                spans = spans_of(s)
                hdr = header_line if header_line else ""
                keys = header_keys(hdr, spans) if hdr else ["?"] * len(spans)
                title = clean_title_block([ln for ln in pending if ln.strip() != hdr.strip()])
                cand = race_from_title(title, volume_year, page) if title else None
                if cur is not None and (cand is None or _same_race(cur, cand) or _adopt(cur, cand)):
                    cur.header, cur.columns = hdr.strip(), keys
                    if cand is not None and not cur.date and cand.date:
                        cur.date, cur.date_text = cand.date, cand.date_text
                else:
                    cur = cand or race_from_title([hdr], volume_year, page)
                    cur.header, cur.columns, cur.method = hdr.strip(), keys, "ruler"
                    races.append(cur)
                    section = "overall"
                method = "ruler"
                pending = []
                blank_run = 0
                continue
            toks = s.split()
            looks_header = (not TIME_IN.search(s) and len(toks) >= 3 and
                            sum(1 for t in toks if COLS.get(t.lower()) in ("place", "name", "time", "pace", "age", "sex", "gun", "net")) >= 2)
            if looks_header:
                header_line = s
                pending.append(s)
                continue
            is_row = bool(re.match(r"^\s*\d{1,5}\.?\s", s + " ")) and bool(TIME_IN.search(s))
            if is_row and cur is not None and spans and method == "ruler" and len(s) >= spans[1][0]:
                fields = slice_row(s, spans)
                base = {"race_index": len(races) - 1, "volume_year": volume_year, "page": page, "section": section,
                        "raw_line": s, "method": "ruler"}
                r = row_from_fields(keys, fields, base)
                if r is not None:
                    r.name = display_name(r.name)
                if not valid_row(r, keys):
                    r = row_by_keys(s, keys, base)
                if not valid_row(r, keys):
                    r = tokens_row(s, base)
                if r is not None:
                    rows.append(r)
                    cur.n_rows += 1
                    cur.page_to = page
                    blank_run = 0
                    continue
            if is_row:
                if cur is None or (pending and len([p for p in pending if p.strip()]) >= 1 and blank_run >= 1 and method != "ruler") \
                        or (pending and not spans):
                    title = clean_title_block([ln for ln in pending if ln.strip() != header_line.strip()])
                    cand = race_from_title(title, volume_year, page) if title else None
                    if cur is None or (cand is not None and not _same_race(cur, cand) and not _adopt(cur, cand)):
                        cur = cand or race_from_title([header_line] if header_line else ["(untitled results)"], volume_year, page)
                        cur.header = header_line.strip()
                        cur.method = "header" if header_line else "tokens"
                        races.append(cur)
                        section = "overall"
                    pending = []
                    spans, method = [], cur.method
                base = {"race_index": len(races) - 1, "volume_year": volume_year, "page": page, "section": section,
                        "raw_line": s, "method": "tokens"}
                hk = header_keys(header_line, [(m.start(), m.end()) for m in re.finditer(r"\S+", header_line)]) if header_line else []
                r = row_by_keys(s, hk, base) if hk else None
                if not valid_row(r, hk):
                    r = tokens_row(s, base)
                if r is not None:
                    rows.append(r)
                    cur.n_rows += 1
                    cur.page_to = page
                    blank_run = 0
                continue
            # a plain line between blocks: a section title inside the race, or part of the next race's title block
            m = SECTION_RE.match(s)
            if m and cur is not None and cur.n_rows and len(s.strip()) < 60 and not pending:
                section = re.sub(r"\s+", " ", m.group(1).strip())
                continue
            pending.append(s)
            if len(pending) > 14:
                pending = pending[-14:]
            blank_run = 0
    if text_dir is not None:
        text_dir.mkdir(parents=True, exist_ok=True)
        (text_dir / f"results_{volume_year}.txt").write_text("".join(text_out), encoding="utf-8")
    return races, rows


def volumes() -> dict[int, Path]:
    out = {}
    for p in (RAW_ARCHIVE / "maine_running_hall_of_fame").glob("*Results_Project_*.pdf"):
        m = re.search(r"Results_Project_((?:19|20)\d{2})", p.name)
        if m:
            out[int(m.group(1))] = p
    return dict(sorted(out.items()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year", type=int)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--out", default=str(DATA / "results"))
    a = ap.parse_args(argv)
    ensure_dirs()
    vols = volumes()
    if a.year:
        vols = {a.year: vols[a.year]}
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for year, path in vols.items():
        races, rows = parse_volume(path, year, TEXT)
        with_time = sum(1 for r in rows if r.time_s)
        with_age = sum(1 for r in rows if r.age)
        with_name = sum(1 for r in rows if len(r.name.split()) >= 2)
        dated = sum(1 for r in races if r.date)
        dist = sum(1 for r in races if r.distance_km)
        summary[year] = {"pages": fitz.open(path).page_count, "races": len(races), "rows": len(rows), "rows_with_time": with_time,
                         "rows_with_age": with_age, "rows_with_two_word_name": with_name, "races_dated": dated,
                         "races_with_distance": dist, "methods": {m: sum(1 for r in races if r.method == m) for m in ("ruler", "header", "tokens")}}
        print(year, summary[year])
        (out_dir / f"races_{year}.json").write_text(json.dumps([asdict(r) for r in races], ensure_ascii=False), encoding="utf-8")
        with open(out_dir / f"rows_{year}.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
        if a.show:
            for r in races[:12]:
                print(f"  p{r.page_from}-{r.page_to} [{r.method}] {r.name!r} {r.date} {r.distance_text} {r.location} rows {r.n_rows}")
            for r in rows[:5]:
                print("   ", asdict(r))
    (DATA / "results_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
