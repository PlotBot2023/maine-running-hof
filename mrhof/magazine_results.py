"""Race results printed in the Maine running magazines (March 1978 to July 1997), read into races and finisher rows
(issue #4).

The scans carry a text layer, but its stored order interleaves the page's columns, so place, name and time come apart.
This reader takes every word with its position (PyMuPDF), finds the result columns by their place numbers ("149." or
"149" at the left of a line that ends in a time), reads each column top to bottom, groups its words into lines by
height, and splits each line into cells at the wide gaps (a name cell, a town cell, an age, a time).

A heading starts a race: a capitalised title, or a line with a date ("May 4th", "Dec. 16") or a distance ("5 Miler",
"10K"), above the rows of a column; a heading that runs across several columns at the top of a page belongs to the
leftmost of them. Rows with no heading above them continue the race before them (the next column, the next page). The
year comes from the issue: a race dated later in the calendar than the issue's month (plus one) was run the year before.

Every row keeps its printed line (raw_line), its issue and page, and its column; nothing read is dropped. Lines under a
team or relay row that carry a name but no place are kept as section "team member" with no time of their own.

    python -m mrhof.magazine_results                     parse every downloaded issue (a parsed issue is skipped on a rerun)
    python -m mrhof.magazine_results --issue 1084        one issue (by its article number), printed
    python -m mrhof.magazine_results --force             parse again even when the cache holds the issue
    python -m mrhof.magazine_results --load              load the cache into mrhof.race and mrhof.race_result (upsert)
    python -m mrhof.magazine_results --match             match the inductees (bio_fact rows, reader "magazines")

The cache is one JSON per issue under %LOCALAPPDATA%\\SportsAnalytics\\mrhof\\magazine_results\\ (the whole parse, and a
small sample at its top for reading by eye).
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

from mrhof.paths import HOME, ROOT
from mrhof.results_parse import STATES, display_name, parse_distance

PARSER_VERSION = "magazine-1"
CACHE = HOME / "magazine_results"
PROGRESS = ROOT / "build" / "magazine_parse_progress.log"

# a time as the magazines print it: 31:53, 32:32.2, 2:55:11, with a star for a woman in some issues
TIME_TOK = re.compile(r"^(\d{1,2}):([0-5]\d)(?::([0-5]\d))?(?:\.(\d{1,2}))?(\*{0,2})$")
TIME_TAIL = re.compile(r"^(.*?[A-Za-z.,)])(\d{1,2}:[0-5]\d(?::[0-5]\d)?(?:\.\d{1,2})?\*{0,2})$")   # "Jr.4:23:45"
PLACE_TOK = re.compile(r"^(\d{1,4})[.,)]{0,2}$")
AGE_TOK = re.compile(r"^\(?(\d{1,2})\)?[,.]?$")
SEX_AGE = re.compile(r"^([MFmf])-?(\d{1,2})$|^(\d{1,2})-?([MFmf])$")
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
DATE_RX = re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|"
                     r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b\.?\s*(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*((?:19)\d{2}))?", re.IGNORECASE)
RACEISH = re.compile(r"(?i)\b(race|run|runs|5k|10k|sk|\d+(?:\.\d)?\s*(?:km?|m|mi)|mile|miler|marathon|half|classic|trot|relay|relays|festival|"
                     r"invitational|championships?|challenge|dash|jog|shuffle|scramble|rover|road|trail|cross[- ]country|x-?c|"
                     r"triathlon|biathlon|duathlon|ski|snowshoe|meet|games)\b")
CREDIT = re.compile(r"(?i)\b(director|directors|courtesy|results by|timing by|timed by|timer|sponsored|compiled|submitted|thanks|"
                    r"photos? by|continued (?:on|from)|see page|page \d)\b")
CERT = re.compile(r"\*?\b[A-Z]{2}-\d{5}-[A-Z]{2,3}\b\*?")
MULTISPORT = re.compile(r"(?i)triathlon|biathlon|duathlon|\bski\b|x-?c ski|relay|canoe|paddle|bike|cycl|swim|snowshoe|pedal")
TEAMISH = re.compile(r"(?i)relay|team|triathlon|biathlon|duathlon|pedal|paddle")
CLOCK = re.compile(r"(?i)^(a\.?m\.?|p\.?m\.?|noon)$")
BARE_DISTANCE = re.compile(r"(?i)^\s*(\d{1,2}(?:\.\d{1,2})?)\s*(k|km|mile|miles|mi|m)\s*(run|race)?\s*$")
SECTION_WORDS = re.compile(r"(?i)^(men|women|male|female|boys|girls|masters?|seniors?|veterans?|open|juniors?|overall|team|teams|"
                           r"wheelchair|walkers?|age|division|div|class|grade|under|over|and|&|-|\d{1,2}(?:-\d{1,2})?\+?|"
                           r"\d{1,2}\s*-\s*\d{1,2}|\d{1,2}&(?:under|over)|results?|finishers|top)$")


# ---------------------------------------------------------------- words and lines

def norm_word(t: str) -> str:
    """Scanning slips inside a time: O for 0, l or I for 1 ("1:2O:16" reads 1:20:16), a dash for the stop
    ("1:13:03-5") or around the time ("-1:13:15-")."""
    m = re.fullmatch(r"-?(\d{1,2}:\d\d(?::\d\d)?)(?:[-,](\d))?-?(\*{0,2})", t)
    if m:
        t = m.group(1) + (f".{m.group(2)}" if m.group(2) else "") + m.group(3)
    if re.fullmatch(r"[\dOolI]{1,2}[:;][\dOolI]{2}(?:[:;][\dOolI]{2})?(?:\.[\dOolI]{1,2})?\*{0,2}", t) and re.search(r"\d", t):
        t = t.translate(str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", ";": ":"}))
    return t


def to_seconds(tok: str) -> int | None:
    m = TIME_TOK.match(tok)
    if not m:
        return None
    a, b, c = int(m.group(1)), int(m.group(2)), m.group(3)
    if c is None:
        return a * 60 + b
    return a * 3600 + b * 60 + int(c)


def is_time(tok: str) -> bool:
    return bool(TIME_TOK.match(tok))


def page_words(page) -> list[tuple]:
    """The page's words in its upright frame: a page stored on its side (rotation 90 or 270) has its words turned."""
    words = page.get_text("words")
    if not page.rotation:
        return words
    import fitz
    mat = page.rotation_matrix
    out = []
    for w in words:
        r = fitz.Rect(w[:4]) * mat
        out.append((r.x0, r.y0, r.x1, r.y1, *w[4:]))
    return out


def prepare(words: list[tuple]) -> list[dict]:
    """PyMuPDF word tuples (x0, y0, x1, y1, text, ...) to dicts; a time glued to the word before it is split off."""
    out = []
    for w in words:
        x0, y0, x1, y1, t = float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4])
        t = norm_word(t)
        m = TIME_TAIL.match(t)
        if m and len(m.group(1)) >= 2:
            share = len(m.group(1)) / len(t)
            xs = x0 + (x1 - x0) * share
            k = len(m.group(1))
            out.append({"x0": x0, "y0": y0, "x1": xs, "y1": y1, "t": m.group(1), "o": str(w[4])[:k]})
            out.append({"x0": xs + 0.5, "y0": y0, "x1": x1, "y1": y1, "t": norm_word(m.group(2)), "o": str(w[4])[k:]})
            continue
        out.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "t": t, "o": str(w[4])})
    return out


def group_lines(words: list[dict]) -> list[list[dict]]:
    """Words to lines by their height on the page: a word joins the line whose middle is within 45 percent of a word's
    height of its own; each line is sorted left to right."""
    if not words:
        return []
    h = st.median([w["y1"] - w["y0"] for w in words]) or 8.0
    lines: list[dict] = []
    for w in sorted(words, key=lambda w: (w["y0"] + w["y1"]) / 2):
        yc = (w["y0"] + w["y1"]) / 2
        if lines and abs(yc - lines[-1]["yc"]) <= 0.45 * h:
            ln = lines[-1]
            ln["w"].append(w)
            ln["yc"] = (ln["yc"] * (len(ln["w"]) - 1) + yc) / len(ln["w"])
        else:
            lines.append({"yc": yc, "w": [w]})
    out = []
    for ln in lines:
        ws = sorted(ln["w"], key=lambda w: w["x0"])
        merged: list[dict] = []
        for w in ws:
            prev = merged[-1] if merged else None
            gap = w["x0"] - prev["x1"] if prev else 99.0
            glue = prev is not None and (
                # "SOLI" "MINE" a point apart is one word as printed
                (0 <= gap < 2.2 and re.fullmatch(r"[A-Z'\-]+", prev["t"]) and re.fullmatch(r"[A-Z'\-]+", w["t"]))
                # "141" ")" is the place "141)"; "1" ":09:34" is the time "1:09:34"
                or (gap < 8 and re.fullmatch(r"\d{1,4}", prev["t"]) and w["t"] in (")", ".", ","))
                or (gap < 8 and re.fullmatch(r"\d{1,2}", prev["t"]) and re.fullmatch(r":\d\d(?::\d\d)?(?:\.\d)?\*{0,2}", w["t"])))
            if glue:
                o = prev.get("o", prev["t"]) + (" " if gap > 2 else "") + w.get("o", w["t"])
                merged[-1] = {**prev, "x1": w["x1"], "t": norm_word(prev["t"] + w["t"]), "o": o}
            else:
                merged.append(dict(w))
        out.append(merged)
    return out


def line_text(ln: list[dict]) -> str:
    return " ".join(w["t"] for w in ln)


def printed_text(ln: list[dict]) -> str:
    """The line as the page's text layer holds it, before any scanning slip is mended."""
    return " ".join(w.get("o", w["t"]) for w in ln)


def cells(ln: list[dict], gap: float | None = None) -> list[list[dict]]:
    """A line split at its wide gaps (a printed column break): the gap is wider than 0.8 of the line's height."""
    if not ln:
        return []
    h = st.median([w["y1"] - w["y0"] for w in ln]) or 8.0
    g = gap if gap is not None else max(6.0, 0.8 * h)
    out = [[ln[0]]]
    for a, b in itertools.pairwise(ln):
        if b["x0"] - a["x1"] > g:
            out.append([b])
        else:
            out[-1].append(b)
    return out


# ---------------------------------------------------------------- one finisher line

def repair_line(ln: list[dict]) -> list[dict]:
    """Scanning slips on a result line: a place read as a letter ("I" for 1, "l0." for 10.), a time printed with its
    colon lost ("38 04") or apart from its seconds ("39: 56*"). The printed line itself is kept as it was."""
    ln = [dict(w) for w in ln]
    while len(ln) > 3 and re.fullmatch(r"[\dIl]{1,2}", ln[0]["t"]) and re.fullmatch(r"\d{1,4}[.)]", ln[1]["t"]):
        ln = ln[1:]                        # a stray mark before the place ("1 71. Don Sanborn")
    t0 = ln[0]["t"]
    if re.fullmatch(r"[\dIlO]{1,4}[.,)]?", t0) and re.search(r"[IlO]", t0) and len(ln) > 2:
        ln[0]["t"] = t0.translate(str.maketrans({"I": "1", "l": "1", "O": "0"}))
    out: list[dict] = []
    i = 0
    while i < len(ln):
        w = ln[i]
        if i + 1 < len(ln) and re.fullmatch(r"\d{1,2}:", w["t"]) and re.fullmatch(r"[0-5]\d(?:\.\d)?\*{0,2}", ln[i + 1]["t"]):
            out.append({**w, "x1": ln[i + 1]["x1"], "t": w["t"] + ln[i + 1]["t"]})
            i += 2
            continue
        out.append(w)
        i += 1
    if not any(is_time(w["t"]) for w in out) and len(out) >= 4 and PLACE_TOK.match(out[0]["t"]):
        a, b = out[-2], out[-1]
        if re.fullmatch(r"\d{1,2}", a["t"]) and re.fullmatch(r"[0-5]\d\*{0,2}", b["t"]) and b["x0"] - a["x1"] < 8 and \
                re.search(r"[A-Za-z]", " ".join(w["t"] for w in out[1:-2])):
            out = out[:-2] + [{**a, "x1": b["x1"], "t": f"{a['t']}:{b['t']}"}]
    return out


def parse_row(ln: list[dict]) -> dict | None:
    """One printed result line to its fields, or None when it is not one (no place, or no time).

    place: the first word, a number with or without a stop. time: the longest time on the line (a total before its
    legs, a time before its pace). age: a one- or two-digit number between the name and the time (or "(35)"), sex an M
    or F beside it or a star after the time or the name. name: the words of the first text cell; town: the text cells
    after it (a town is printed in its own column)."""
    if not ln:
        return None
    printed = printed_text(ln)
    ln = repair_line(ln)
    m = PLACE_TOK.match(ln[0]["t"])
    if not m:
        return None
    times = [i for i, w in enumerate(ln) if is_time(w["t"])]
    if not times:
        return None
    if any(i + 1 < len(ln) and CLOCK.match(ln[i + 1]["t"]) for i in times):
        return None                       # "9:00 AM": a race calendar, not a result
    first_t = times[0]
    if first_t < 2:
        return None
    secs = [to_seconds(ln[i]["t"]) for i in times]
    finish_i = times[max(range(len(times)), key=lambda k: secs[k] or 0)]
    finish = to_seconds(ln[finish_i]["t"])
    star = any(ln[i]["t"].endswith("*") for i in times)
    body = ln[1:first_t]
    age = None
    sex = ""
    text_words: list[dict] = []
    for w in body:
        t = w["t"]
        sa = SEX_AGE.match(t)
        if sa:
            sex = (sa.group(1) or sa.group(4)).upper()
            age = int(sa.group(2) or sa.group(3))
            continue
        am = AGE_TOK.match(t)
        if am and text_words:
            v = int(am.group(1))
            if 5 <= v <= 99 and age is None:
                age = v
            continue
        if t in ("M", "F", "W") and text_words:
            sex = "F" if t in ("F", "W") else "M"
            continue
        if t.endswith("*") and re.search(r"[A-Za-z]", t):
            star = True
            t = t.rstrip("*")
        text_words.append({**w, "t": t})
    if not text_words or not re.search(r"[A-Za-z]{2}", " ".join(w["t"] for w in text_words)):
        return None
    cs = cells(text_words)
    div = ""
    name_cells = []
    for c in cs:
        txt = " ".join(w["t"] for w in c).strip()
        if re.fullmatch(r"\([A-Za-z.]{1,8}\)", txt):
            div = txt
            continue
        name_cells.append(txt)
    for c in name_cells:                  # "(M)", "(walker)" beside a name: a division mark, kept apart from the name
        for pm in re.finditer(r"\(([A-Za-z.]{1,8})\)", c):
            div = (div + " " + pm.group(0)).strip()
    name_cells = [re.sub(r"\s*\([A-Za-z.]{1,8}\)\s*", " ", c).strip() for c in name_cells]
    name_cells = [c for c in name_cells if c]
    if not name_cells:
        return None
    name = name_cells[0]
    town = " ".join(name_cells[1:]).strip()
    state = ""
    sm = re.search(r",?\s*\b([A-Z]{2})\.?$", town)
    if sm and sm.group(1) in STATES:
        state, town = sm.group(1), town[: sm.start()].strip().rstrip(",")
    name_cells[0] = name = name.strip(" ,-·•")
    return {"place": int(m.group(1)), "name": re.sub(r"\s+", " ", name).strip(" ,"), "name_cells": name_cells, "town": town,
            "state": state, "age": age, "sex": "F" if star else sex, "time_s": finish, "time_text": ln[finish_i]["t"],
            "times": [ln[i]["t"] for i in times], "div": div, "raw_line": printed}


def timeless_row(ln: list[dict], last_place: int) -> dict | None:
    """A line with the next place and a name but no time, inside a race's rows: kept as a finisher with no time."""
    m = PLACE_TOK.match(ln[0]["t"]) if ln else None
    if not m or int(m.group(1)) != last_place + 1 or len(ln) < 3 or len(ln) > 7:
        return None
    words = [w["t"] for w in ln[1:]]
    if any(re.search(r"\d", w) for w in words) or not all(re.fullmatch(r"[A-Z][A-Za-z.'\-,]*\*?|\([A-Za-z]{1,8}\)|Jr\.?|Sr\.?|[A-Z]\.", w)
                                                           for w in words):
        return None
    name = " ".join(w for w in words if not w.startswith("(")).rstrip("*").strip(" ,")
    return {"place": int(m.group(1)), "name": name, "name_cells": [name], "town": "", "state": "", "age": None,
            "sex": "F" if any(w.endswith("*") for w in words) else "", "time_s": None, "time_text": "", "times": [], "div": "",
            "raw_line": printed_text(ln)}


# ---------------------------------------------------------------- headings

SMALL_WORDS = {"and", "&", "of", "the", "at", "in", "on", "for", "to", "a", "-", "by"}
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
                "nine": "9", "ten": "10", "twelve": "12", "fifteen": "15", "twenty": "20"}


def distance_of(text: str) -> tuple[str, float | None]:
    """The distance in a heading, with the number written as a word read too ("FOUR MILE", "Ten Mile")."""
    t = re.sub(r"(?i)\b(" + "|".join(NUMBER_WORDS) + r")(?=[\s-]+(?:mile|k\b|kilometer))",
               lambda m: NUMBER_WORDS[m.group(1).lower()], text)
    t = re.sub(r"(?i)\bhalf[\s-]+mile\b", "0.5 mile", t)
    t = re.sub(r"\bSK\b", "5K", t)                                       # "SK" is how the scans read 5K
    t = re.sub(r"(?i)\b(\d{1,2}(?:\.\d)?)\s*(?:km|kilometers?|kilometres?)\b", r"\1K", t)
    t = re.sub(r"(?i)\b(\d{1,2})\s*O\s*K\b|\b(\d)OK\b", lambda m: (m.group(1) or m.group(2)) + "0K", t)    # "1OK" is 10K
    m = re.search(r"(?i)\b(\d{1,2}\.\d{2})\s*[- ]?\s*mile", t)          # "6.75 miles": two decimals
    if m:
        return f"{m.group(1)} mile", round(float(m.group(1)) * 1.609344, 3)
    return parse_distance(t)


def caps_ratio(s: str) -> float:
    letters = [c for c in s if c.isalpha()]
    return sum(1 for c in letters if c.isupper()) / len(letters) if letters else 0.0


def is_heading(s: str) -> bool:
    """A line that names a race: a date, or a capitalised title, or a short title with a race word."""
    s = s.strip()
    words = s.split()
    if not words or len(words) > 16 or len(s) > 110 or any(is_time(w) for w in words):
        return False
    letters = sum(1 for c in s if c.isalpha())
    if letters < 3:
        return False
    if PLACE_TOK.match(words[0]) and len(words) >= 3 and re.fullmatch(r"[\d:.]+\*?", words[-1]):
        return False                       # a result line whose time the scan broke, not a heading
    if re.match(r"(?i)^(results?|photo|continued|cont'?d)\b", s) and not RACEISH.search(s[8:]):
        return False
    if CREDIT.search(s):
        return False                       # "Skip Howard - Race Director", "Results courtesy of ..."
    if DATE_RX.search(s) and (len(words) <= 12):
        return True
    if caps_ratio(s) >= 0.75 and len(words) >= 2 and letters >= 8 and RACEISH.search(s):
        return True
    core = [w.strip("()[]\"',:") for w in words]
    core = [w for w in core if w and w.lower() not in SMALL_WORDS]
    return bool(RACEISH.search(s) and len(words) <= 9 and core and sum(1 for w in core if w[:1].isupper() or w[:1].isdigit()) >= 0.7 * len(core) and not s.endswith("."))


def is_section(s: str) -> bool:
    """A short label inside a race: "Men 17-20", "WOMEN", "Senior and Master Men", "Masters"."""
    words = s.replace("-", " - ").split()
    return 1 <= len(words) <= 6 and all(SECTION_WORDS.match(w) for w in words) and bool(re.search(r"[A-Za-z]{2}", s))


def race_date(text: str, issue_year: int, issue_month: int | None) -> tuple[str, str, int]:
    """The heading's date as ISO, the words it was read from, and the race's year (from the issue when not printed)."""
    m = DATE_RX.search(text)
    if not m:
        n = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,2})/((?:19)?\d{2})(?![\d/])", text)     # "8/22/93"
        if n:
            mo, d, y = int(n.group(1)), int(n.group(2)), int(n.group(3)) % 100 + 1900
            if 1 <= mo <= 12 and 1 <= d <= 31 and issue_year - 2 <= y <= issue_year:
                return f"{y:04d}-{mo:02d}-{d:02d}", n.group(0), y
        return "", "", issue_year
    mo = MONTHS[m.group(1)[:3].lower()]
    d = int(m.group(2))
    if not 1 <= d <= 31:
        return "", "", issue_year
    if m.group(3):
        y = int(m.group(3))
    else:
        y = issue_year
        if issue_month and mo > issue_month + 1:
            y -= 1                         # a December race in a February issue was run the December before
    return f"{y:04d}-{mo:02d}-{d:02d}", m.group(0), y


def race_from_block(lines: list[str], issue: dict) -> dict:
    """A race from the heading lines above its rows."""
    lines = [s.strip() for s in lines if s.strip() and not re.fullmatch(r"[-=*_.\s]+", s.strip())]
    printed = lines
    # a course certification code ("*ME-84009-AS*") is not part of the race's name
    lines = [t for t in (re.sub(r"\s+", " ", CERT.sub(" ", s)).strip() for s in lines) if t]
    heads = [s for s in lines if is_heading(s)]
    date, date_text, year = "", "", issue["year"]
    for s in heads + lines:
        date, date_text, year = race_date(s, issue["year"], issue.get("month"))
        if date:
            break
    titled = [s for s in heads if RACEISH.search(DATE_RX.sub("", s)) and len(s.split()) <= 14]
    name = ""
    if titled:
        name = max(titled, key=lambda s: (caps_ratio(s) >= 0.75, len(s) <= 70, -abs(len(s) - 30)))
    elif heads:
        name = heads[0]
    elif lines:
        name = lines[-1]
    name = re.sub(r"\s+", " ", name).strip(" -*")
    text = " ".join(lines)
    dist, km = distance_of(name)
    if not km:
        dist, km = distance_of(" ".join(heads))
    if MULTISPORT.search(text):
        km = None                          # a triathlon, a ski race or a relay: the printed distance is not a running time
    town = ""
    for s in lines:
        dm = DATE_RX.search(s)
        if not dm:
            continue
        parts = [p.strip(" ,-") for p in re.split(r"\s+-\s+|\s{2,}|,", s[: dm.start()]) if p.strip(" ,-")]
        for p in reversed(parts):
            if p and not RACEISH.search(p) and len(p.split()) <= 3 and p[:1].isupper() and p != name:
                town = p
                break
        if town:
            break
    if not town:
        for s in lines:
            if s != name and len(s.split()) <= 3 and s[:1].isupper() and not RACEISH.search(s) and not DATE_RX.search(s) \
                    and not is_section(s) and caps_ratio(s) < 0.75:
                town = s
                break
    if name and DATE_RX.search(name) and " - " in name:
        name = " - ".join(p for p in name.split(" - ") if not DATE_RX.search(p) and p.strip() != town).strip()
    elif name and DATE_RX.search(name) and RACEISH.search(DATE_RX.sub("", name)):
        name = re.sub(r"\s+", " ", DATE_RX.sub("", name)).strip(" -,")      # "York LIGHT RUNAWAY 10K Jun 21st"
    return {"name": name or "(untitled results)", "heading_found": bool(heads), "date": date, "date_text": date_text, "year": year, "distance_text": dist,
            "distance_km": km, "town": town, "title_lines": printed[-8:]}


# ---------------------------------------------------------------- columns

def place_candidates(lines_page: list[list[dict]]) -> list[dict]:
    """Words that start a result line: a place number with a time to its right on the same line, and no word just
    before it (an age after a name is not a place)."""
    out = []
    for ln in lines_page:
        for i, w in enumerate(ln):
            m = PLACE_TOK.match(w["t"])
            if not m:
                continue
            if i > 0 and w["x0"] - ln[i - 1]["x1"] < 7:
                continue
            for j in range(i + 1, min(len(ln), i + 14)):
                if PLACE_TOK.match(ln[j]["t"]) and ln[j]["x0"] - ln[j - 1]["x1"] >= 7 and j > i + 1 and \
                        any(is_time(x["t"]) for x in ln[i + 1:j]):
                    break
                if is_time(ln[j]["t"]) and ln[j]["x0"] - w["x1"] < 330:
                    if j + 1 < len(ln) and CLOCK.match(ln[j + 1]["t"]):
                        break
                    if j >= i + 2:
                        out.append({**w, "n": int(m.group(1))})
                    break
    return out


def find_columns(words: list[dict]) -> list[dict]:
    """The result columns of a page: place numbers clustered by their left edge (a gap of 40 points parts two columns),
    kept when three or more of them mostly count up one by one."""
    lines_page = group_lines(words)
    cand = sorted(place_candidates(lines_page), key=lambda w: w["x0"])
    clusters: list[list[dict]] = []
    for w in cand:
        if clusters and w["x0"] - clusters[-1][-1]["x0"] <= 40:
            clusters[-1].append(w)
        else:
            clusters.append([w])
    cols = []
    for c in clusters:
        if len(c) < 3:
            continue
        by_y = sorted(c, key=lambda w: w["y0"])
        steps = sum(1 for a, b in itertools.pairwise(by_y) if b["n"] == a["n"] + 1)
        if steps < 0.5 * (len(by_y) - 1):
            continue
        cols.append({"left": min(w["x0"] for w in c) - 6, "place_x1": st.median([w["x1"] for w in c]),
                     "top": by_y[0]["y0"], "bottom": by_y[-1]["y1"], "n": len(c)})
    cols.sort(key=lambda c: c["left"])
    return cols


def bands(words: list[dict]) -> list[list[dict]]:
    """The page cut across at every strip, most of a line high, that holds no word anywhere along its width."""
    if not words:
        return []
    h = st.median([w["y1"] - w["y0"] for w in words]) or 8.0
    ws = sorted(words, key=lambda w: w["y0"])
    out = [[ws[0]]]
    bottom = ws[0]["y1"]
    for w in ws[1:]:
        if w["y0"] - bottom >= 0.8 * h:
            out.append([w])
        else:
            out[-1].append(w)
        bottom = max(bottom, w["y1"])
    return out


def assign_columns(words: list[dict], cols: list[dict]) -> list[list[dict]]:
    """Every word to one column: the rightmost column that starts at or left of it. A heading line at the top of the
    page that runs across two or more columns goes whole to the leftmost of them."""
    out: list[list[dict]] = [[] for _ in cols]
    if not cols:
        return out
    lefts = [c["left"] for c in cols]

    def col_of(x: float) -> int:
        k = 0
        for i, lf in enumerate(lefts):
            if x >= lf:
                k = i
        return k

    top = min(c["top"] for c in cols)
    zone = [w for w in words if w["y1"] < top - 1]
    rest = [w for w in words if w["y1"] >= top - 1]
    zone_lines = group_lines(zone)
    head_lines = [ln for ln in zone_lines if not any(is_time(w["t"]) for w in ln) and not PLACE_TOK.match(ln[0]["t"])]
    touched = {col_of(w["x0"]) for ln in head_lines for w in ln}
    for ln in zone_lines:
        if ln in head_lines and len(touched) >= 2:
            k = min(touched)
            out[k].extend(ln)
        else:
            for w in ln:
                out[col_of(w["x0"])].append(w)
    for w in rest:
        out[col_of(w["x0"])].append(w)
    return out


# ---------------------------------------------------------------- one issue

def issue_date(it: dict) -> tuple[int, int | None]:
    cd = it.get("creation_date") or ""
    m = re.search(r"(\d{1,2})-(?:\d{1,2}-)?((?:19)\d{2})", cd)
    if m:
        return int(m.group(2)), int(m.group(1))
    y = it.get("year") or int(re.search(r"(19\d{2})", it.get("title", "1980")).group(1))
    return int(y), None


class IssueParser:
    """Reads one issue's pages in order, column by column, carrying the race across columns and pages."""

    def __init__(self, issue: dict):
        self.issue = issue
        self.races: list[dict] = []
        self.rows: list[dict] = []
        self.cur: dict | None = None
        self.section = "overall"

    def new_race(self, block: list[str], page: int, col: int) -> dict:
        r = race_from_block(block, self.issue)
        r["date_from"] = "heading" if r["date"] else ""
        prev = self.races[-1] if self.races else None
        if not r["date"] and prev is not None and prev.get("date") and page - prev["page_to"] <= 1:
            # "1 Mile Fun Run" under the 10K it was run with: the date and town of the race printed just above it
            r.update({"date": prev["date"], "date_text": prev["date_text"], "year": prev["year"],
                      "town": r["town"] or prev["town"], "date_from": "race above"})
        r.update({"race_order": len(self.races), "page_from": page, "page_to": page, "column_from": col, "n_rows": 0,
                  "last_place": 0})
        self.races.append(r)
        self.cur = r
        self.section = "overall"
        return r

    def add_row(self, f: dict, page: int, col: int, y: float, section: str | None = None) -> None:
        r = self.cur
        if f.get("place") and 1900 <= f["place"] <= 1999 and r["last_place"] < 1500:
            # a winners-by-year table ("1985 John Smith 24:10"): the number is a year, not a place
            f = {**f, "div": (f.get("div", "") + f" year {f['place']}").strip(), "place": None}
        self.rows.append({"race_order": r["race_order"], "page": page, "column": col, "y": round(y, 1),
                          "section": section or self.section, **{k: f.get(k) for k in (
                              "place", "name", "town", "state", "age", "sex", "time_s", "time_text", "div", "raw_line", "name_cells",
                              "team")}})
        r["n_rows"] += 1
        r["page_to"] = page
        if f.get("place"):
            r["last_place"] = f["place"]

    def column(self, words: list[dict], page: int, col: int) -> None:
        lines = group_lines(words)
        pending: list[str] = []
        last_row_y = None
        last_row_x = None
        h = st.median([w["y1"] - w["y0"] for w in words]) if words else 8.0
        i = 0
        while i < len(lines):
            ln = lines[i]
            y = (ln[0]["y0"] + ln[0]["y1"]) / 2
            f = parse_row(ln)
            if f is None and PLACE_TOK.match(ln[0]["t"]) and i + 1 < len(lines):
                nxt = lines[i + 1]
                if not PLACE_TOK.match(nxt[0]["t"]) and any(is_time(w["t"]) for w in nxt) and \
                        (nxt[0]["y0"] - ln[0]["y1"]) < 0.9 * h:
                    f = parse_row(ln + nxt)          # a name on one line and its town and time wrapped to the next
                    if f is not None:
                        i += 1
            if f is None and self.cur is not None and last_row_y is not None:
                f = timeless_row(ln, self.cur["last_place"])   # "5. Jim Ewing": a finisher printed with no time
            if f is not None:
                self.start_if_needed(pending, f, page, col)
                pending = []
                self.add_row(f, page, col, y)
                last_row_y, last_row_x = y, ln[1]["x0"] if len(ln) > 1 else ln[0]["x1"]
                i += 1
                continue
            s = line_text(ln).strip()
            # a name with no place under a team or relay row: one of its members
            if self.cur is not None and last_row_y is not None and (y - last_row_y) < 2.2 * h and pending == [] and \
                    last_row_x is not None and ln[0]["x0"] >= last_row_x - 4 and self.member(ln):
                self.add_member(ln, page, col, y)
                last_row_y = y
                i += 1
                continue
            if s:
                pending.append(s)
                last_row_y = None
            i += 1
        if pending and self.cur is not None and any(is_heading(p) for p in pending):
            self.cur["trailing"] = pending[-6:]       # a heading at the foot of a column, for the rows of the next one

    def member(self, ln: list[dict]) -> bool:
        txt = line_text(ln)
        words = [w["t"] for w in ln if not is_time(w["t"])]
        if not words or len(words) > 6 or PLACE_TOK.match(ln[0]["t"]):
            return False
        if not re.fullmatch(r"[A-Z][A-Za-z.'\-]*(?:[ ,][A-Za-z.'\-&/]+){0,5}\*?", " ".join(words)):
            return False
        team = TEAMISH.search(self.cur["name"] + " " + " ".join(self.cur.get("title_lines", []))) or \
            any(is_time(w["t"]) for w in ln) or self.rows and self.rows[-1].get("section") == "team member"
        return bool(team) and not is_heading(txt) and not is_section(txt)

    def add_member(self, ln: list[dict], page: int, col: int, y: float) -> None:
        last_team = next((r for r in reversed(self.rows) if r["section"] != "team member"), None)
        words = [w["t"] for w in ln if not is_time(w["t"])]
        name = " ".join(words).rstrip("*").strip()
        f = {"place": last_team["place"] if last_team else None, "name": name, "town": "", "state": "", "age": None,
             "sex": "F" if any(w["t"].endswith("*") for w in ln) else "", "time_s": None,
             "time_text": next((w["t"] for w in ln if is_time(w["t"])), ""), "div": "", "raw_line": printed_text(ln),
             "name_cells": [name], "team": last_team["name"] if last_team else ""}
        self.rows.append({"race_order": self.cur["race_order"], "page": page, "column": col, "y": round(y, 1),
                          "section": "team member", **{k: f[k] for k in ("place", "name", "town", "state", "age", "sex", "time_s",
                                                                         "time_text", "div", "raw_line", "name_cells", "team")}})

    def start_if_needed(self, pending: list[str], f: dict, page: int, col: int) -> None:
        heads = [p for p in pending if is_heading(p)]
        cur = self.cur
        if cur is not None and not heads and cur.get("trailing"):
            heads, pending = [p for p in cur["trailing"] if is_heading(p)], cur["trailing"] + pending
        if cur is not None:
            cur.pop("trailing", None)
        continues = cur is not None and f["place"] and cur["last_place"] and f["place"] == cur["last_place"] + 1
        if heads and not (continues and f["place"] > 1 and not any(DATE_RX.search(h) for h in heads)):
            self.new_race(pending, page, col)
            secs = [p for p in pending[pending.index(heads[-1]) + 1:] if is_section(p)]
            if secs:
                self.section = secs[-1]
            return
        if cur is None:
            self.new_race(pending or ["(untitled results)"], page, col)
            return
        bare = [p for p in pending if BARE_DISTANCE.match(p)]
        if bare and cur["n_rows"]:
            parent = dict(cur)
            r = self.new_race([cur["name"]], page, col)
            dist, km = distance_of(bare[-1])
            r.update({"name": parent["name"], "date": parent["date"], "date_text": parent["date_text"], "year": parent["year"],
                      "town": parent["town"], "distance_text": dist, "distance_km": km,
                      "title_lines": parent["title_lines"] + [bare[-1]]})
        elif bare and not cur["n_rows"]:
            cur["distance_text"], cur["distance_km"] = distance_of(bare[-1])
        secs = [p for p in pending if is_section(p)]
        if secs:
            self.section = secs[-1]
        elif f["place"] and f["place"] <= 2 and cur["last_place"] >= 5 and self.cur is cur:
            # the places start again with no label printed: another list of the same race (a division, the women)
            cur["parts"] = cur.get("parts", 1) + 1
            self.section = f"list {cur['parts']}"

    def page(self, words_raw: list[tuple], page: int) -> int:
        """A page in bands (a strip with no word across the whole width parts two bands: two races stacked, each
        with its own columns), each band's columns read left to right. A band with no result columns is the heading of
        the band below it."""
        words = prepare(words_raw)
        n = 0
        carry: list[dict] = []
        for band in bands(words):
            ws = carry + band
            cols = find_columns(ws)
            if not cols:
                carry = ws
                continue
            carry = []
            for k, cw in enumerate(assign_columns(ws, cols)):
                self.column(cw, page, n + k)
            n += len(cols)
        return n


def finish(races: list[dict], rows: list[dict]) -> None:
    """Per race: a name printed surname first ("PAYNE BOB" in two cells) turned around, when most rows print it so."""
    by: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["race_order"]].append(r)
    for race in races:
        rs = [r for r in by.get(race["race_order"], []) if r["section"] != "team member"]
        two = [r for r in rs if len(r["name_cells"]) >= 2 and len(r["name_cells"][0].split()) == 1 and len(r["name_cells"][1].split()) <= 2
               and re.fullmatch(r"[A-Za-z.'\-]+", r["name_cells"][0])]
        race["surname_first"] = bool(rs) and len(two) >= 0.6 * len(rs)
        for r in rs:
            if race["surname_first"] and len(r["name_cells"]) >= 2:
                r["name"] = f"{r['name_cells'][1]} {r['name_cells'][0]}"
                r["town"] = " ".join(r["name_cells"][2:])
            r["name"] = display_name(r["name"]) if "," in r["name"] and not re.search(r",\s*(Jr|Sr|II|III)\.?$", r["name"]) else r["name"]
            if r["name"].isupper() and len(r["name"]) > 3:
                r["name"] = " ".join(p.capitalize() if not re.fullmatch(r"(II|III|IV|JR\.?|SR\.?)", p) else p.title() if p.startswith(("J", "S")) else p
                                     for p in r["name"].split())
        stars = sum(1 for r in rs if r["sex"] == "F")
        race["women_starred"] = stars


def parse_issue(it: dict) -> dict:
    import fitz
    year, month = issue_date(it)
    issue = {**{k: it.get(k) for k in ("collection", "article", "title", "item_url", "pdf_url", "creation_date")}, "year": year, "month": month}
    p = IssueParser(issue)
    doc = fitz.open(it["file"])
    pages_with_columns = 0
    for pno in range(len(doc)):
        if p.page(page_words(doc[pno]), pno + 1):
            pages_with_columns += 1
    races = [r for r in p.races if r["n_rows"] or any(x["race_order"] == r["race_order"] for x in p.rows)]
    finish(races, p.rows)
    for r in races:
        r.pop("trailing", None)
        r.pop("last_place", None)
    return {"parser_version": PARSER_VERSION, "issue": issue, "pages": len(doc), "pages_with_columns": pages_with_columns,
            "races": races, "rows": p.rows}


# ---------------------------------------------------------------- all issues, the cache

def all_issues() -> list[dict]:
    """Every downloaded magazine issue, in date order (the order fixes race_index, so it never changes for an issue)."""
    from mrhof.magazines import issues
    its = issues()
    for it in its:
        it["_y"], it["_m"] = issue_date(it)
    its.sort(key=lambda it: (it["_y"], it["_m"] or 0, it["collection"], int(it["article"])))
    for k, it in enumerate(its, 1):
        it["issue_order"] = k
    return its


def cache_file(it: dict) -> Path:
    return CACHE / f"{it['collection']}_{it['article']}.json"


def sample(d: dict, n: int = 6) -> dict:
    by = defaultdict(list)
    for r in d["rows"]:
        by[r["race_order"]].append(r)
    return {"issue": d["issue"]["title"], "races": len(d["races"]), "rows": len(d["rows"]),
            "first_races": [{"name": r["name"], "date": r["date"], "page": r["page_from"], "distance": r["distance_text"], "rows": r["n_rows"],
                             "first_rows": [x["raw_line"] + "  =>  " + f"{x['place']} | {x['name']} | {x['age']} | {x['town']} | {x['time_text']}"
                                            for x in by[r["race_order"]][:3]]} for r in d["races"][:n]]}


def run(issue_filter: str | None = None, force: bool = False, show: bool = False) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    out = []
    for it in all_issues():
        if issue_filter and issue_filter not in (it["article"], f"{it['collection']}_{it['article']}"):
            continue
        f = cache_file(it)
        if f.exists() and not force:
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("parser_version") == PARSER_VERSION:
                d["issue"]["issue_order"] = it["issue_order"]
                out.append(d)
                continue
        d = parse_issue(it)
        d["issue"]["issue_order"] = it["issue_order"]
        d = {"sample": sample(d), **d}
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        out.append(d)
        print(f"{it['collection']} {it['article']} {it['title'][:60]}: races {len(d['races'])}, rows {len(d['rows'])}", flush=True)
        if show:
            print(json.dumps(d["sample"], indent=1, ensure_ascii=False))
    return out


def summary(ds: list[dict]) -> dict:
    years = Counter()
    rows_y = Counter()
    for d in ds:
        for r in d["races"]:
            years[r["year"]] += 1
        ry = {r["race_order"]: r["year"] for r in d["races"]}
        for x in d["rows"]:
            if x["section"] != "team member":
                rows_y[ry.get(x["race_order"])] += 1
    return {"issues": len(ds), "races": sum(len(d["races"]) for d in ds),
            "rows": sum(1 for d in ds for x in d["rows"] if x["section"] != "team member"),
            "team_member_rows": sum(1 for d in ds for x in d["rows"] if x["section"] == "team member"),
            "races_by_year": dict(sorted(years.items())), "rows_by_year": dict(sorted(rows_y.items())),
            "by_collection": {c: sum(1 for d in ds if d["issue"]["collection"] == c) for c in sorted({d["issue"]["collection"] for d in ds})}}


def progress(line: str) -> None:
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    with open(PROGRESS, "a", encoding="utf-8") as fh:
        fh.write(line.rstrip() + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--issue")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--match", action="store_true")
    a = ap.parse_args(argv)
    if a.load:
        from mrhof.magazine_load import load
        load(run())
        return 0
    if a.match:
        from mrhof.magazine_load import match
        match()
        return 0
    ds = run(a.issue, a.force, a.show or bool(a.issue))
    s = summary(ds)
    print(json.dumps(s, indent=1))
    if not a.issue:
        from mrhof.paths import DATA
        (DATA / "magazine_results_summary.json").write_text(json.dumps({"parser_version": PARSER_VERSION, **s}, indent=1),
                                                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
