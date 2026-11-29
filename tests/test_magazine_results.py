"""Guards for the magazines' results reader (issue #4): result lines, headings, columns and the race carried across
columns. Synthetic word lists in PyMuPDF's shape (x0, y0, x1, y1, text); no database, no PDF."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mrhof import magazine_results as M  # noqa: E402

CHAR = 6.0      # a typewriter character's width in points
LINE = 9.0      # one line's height


def words_of(text: str, x: float, y: float) -> list[tuple]:
    """A printed line as PyMuPDF words: each run of non-spaces one word, at its character position."""
    out = []
    i = 0
    while i < len(text):
        if text[i] == " ":
            i += 1
            continue
        j = i
        while j < len(text) and text[j] != " ":
            j += 1
        out.append((x + i * CHAR, y, x + j * CHAR, y + LINE, text[i:j]))
        i = j
    return out


def line(text: str, x: float = 50, y: float = 100) -> list[dict]:
    return M.group_lines(M.prepare(words_of(text, x, y)))[0]


def page(*cols: list[str], top: float = 60, x0: float = 40, width: float = 190) -> list[tuple]:
    """Columns of printed lines, side by side, one line every 10 points."""
    out = []
    for k, lines in enumerate(cols):
        for n, t in enumerate(lines):
            out += words_of(t, x0 + k * width, top + n * 10)
    return out


# ---------------------------------------------------------------- one line

def test_typewriter_row_place_name_time():
    f = M.parse_row(line("149. Robert Payne          31:53"))
    assert (f["place"], f["name"], f["time_s"], f["sex"]) == (149, "Robert Payne", 31 * 60 + 53, "")


def test_star_after_the_time_marks_a_woman():
    f = M.parse_row(line("25. Susan Martin            22:19*"))
    assert f["sex"] == "F" and f["time_s"] == 22 * 60 + 19


def test_hours_and_tenths():
    assert M.parse_row(line("3. Mike Gaige      2:55:11"))["time_s"] == 2 * 3600 + 55 * 60 + 11
    assert M.parse_row(line("12 Kim Way       32:32.2"))["time_s"] == 32 * 60 + 32


def test_age_and_town_cells():
    f = M.parse_row(line("23 Bob Payne        Raymond, ME    53  29:39"))
    assert f["name"] == "Bob Payne" and f["age"] == 53 and f["town"] == "Raymond" and f["state"] == "ME"


def test_the_longest_time_is_the_finish():
    f = M.parse_row(line("58. Jack Foster     3:41:24  39:40  1:21:53  1:39:51"))
    assert f["time_s"] == 3 * 3600 + 41 * 60 + 24


def test_division_mark_kept_apart_from_the_name():
    f = M.parse_row(line("17. Herb Parsons (M)        35:26"))
    assert f["name"] == "Herb Parsons" and f["div"] == "(M)"


def test_not_a_row_without_a_place_or_a_time():
    assert M.parse_row(line("Results from the Aroostook Joggernauts Newsletter")) is None
    assert M.parse_row(line("Caribou                May 4th")) is None
    assert M.parse_row(line("3 Portland 10K        9:00 AM")) is None       # a race calendar's start time


def test_scanning_slips_mended_but_the_printed_line_kept():
    f = M.parse_row(line("I. Harold Hatch       1:2O:16"))
    assert f["place"] == 1 and f["time_s"] == 3600 + 20 * 60 + 16
    assert f["raw_line"] == "I. Harold Hatch 1:2O:16"
    f = M.parse_row(line("151 ARTHERTON PETER 45 38 04"))
    assert f["time_s"] == 38 * 60 + 4 and f["age"] == 45
    assert M.norm_word("1:13:03-5") == "1:13:03.5" and M.norm_word("-1:13:15-") == "1:13:15"


def test_a_place_and_its_stop_printed_apart():
    ln = M.group_lines(M.prepare([(26, 100, 44, 109, "141"), (46, 100, 49, 109, ")"), (60, 100, 90, 109, "Bruce"),
                                  (95, 100, 130, 109, "Kingdon"), (170, 100, 200, 109, "1:13:22")]))[0]
    f = M.parse_row(ln)
    assert f["place"] == 141 and f["name"] == "Bruce Kingdon"


def test_timeless_row_only_for_the_next_place():
    assert M.timeless_row(line("5. Jim Ewing"), 4)["name"] == "Jim Ewing"
    assert M.timeless_row(line("9. Jim Ewing"), 4) is None
    assert M.timeless_row(line("5. Mile Run 1983"), 4) is None


# ---------------------------------------------------------------- headings

def test_headings():
    assert M.is_heading("TERRY FOX/JEFF FERGUSON 5K ROAD RACE")
    assert M.is_heading("Caribou                May 4th")
    assert M.is_heading("CARIBOU TRIATHLON (Pedal, Paddle & Run)")
    assert M.is_heading("Live Your Dreams - 5 Mile - Kennebunkport - May 31")
    assert not M.is_heading("Skip Howard - Race Director")
    assert not M.is_heading("Results courtesy of Jim Floyd Event Director")
    assert not M.is_heading("155 CHRUSZ MARK 40 38 12")          # a row whose time the scan broke, and MARK is not March
    assert not M.is_heading("A Super Job by Kathy Mazzuchelli and her staff despite the miserable weather conditions.")


def test_sections_are_short_labels():
    assert M.is_section("Men 17-20") and M.is_section("WOMEN") and M.is_section("Senior and Master Men")
    assert not M.is_section("29")                                    # a page number


def test_race_from_a_heading_block():
    r = M.race_from_block(["THE INN RACE 5 MILER", "Caribou                May 26th", "--------------"],
                          {"year": 1986, "month": 8})
    assert r["name"] == "THE INN RACE 5 MILER" and r["date"] == "1986-05-26" and r["town"] == "Caribou"
    assert r["distance_text"] == "5 mile" and abs(r["distance_km"] - 8.047) < 0.01


def test_a_december_race_in_a_february_issue_was_the_year_before():
    assert M.race_date("Sugarloaf Dec. 16", 1996, 3)[0] == "1995-12-16"
    assert M.race_date("Portland March 16, 1997", 1997, 4)[0] == "1997-03-16"
    assert M.race_date("Big Brothers 5K - 8/22/93", 1993, 10)[0] == "1993-08-22"


def test_distances_as_the_scans_print_them():
    assert M.distance_of("POTTLE HILL 1OK and FUN RUN")[0] == "10K"
    assert M.distance_of("NORTH YARMOUTH FUN DAY FOUR MILE")[0] == "4 mile"
    assert M.distance_of("BLUE HILL DAYS 10 Km")[0] == "10K"
    assert M.distance_of("BREAKWATER RACE 6.75 miles")[0] == "6.75 mile"
    assert M.distance_of("7TH SUNRISE SK RUN")[0] == "5K"


def test_a_triathlon_keeps_no_running_distance():
    r = M.race_from_block(["3RD ANNUAL APPLETON BIATHLON RESULTS", "Appleton    Jun 8th", "15 mile bike/5 mile run"],
                          {"year": 1986, "month": 8})
    assert r["distance_km"] is None and r["date"] == "1986-06-08"


# ---------------------------------------------------------------- columns and races

def test_two_columns_read_top_to_bottom_and_the_race_carries_across():
    left = ["MAINE SEAFOODS FESTIVAL 10K ROAD RACE", "Rockland              Aug 7th", "-------"] + \
           [f"{n}. Runner Number{chr(64 + n)}      {30 + n}:00" for n in range(1, 8)]
    right = [f"{n}. Runner Number{chr(64 + n)}      {30 + n}:00" for n in range(8, 14)]
    p = M.IssueParser({"year": 1983, "month": 9, "title": "test"})
    assert p.page(page(left, right, width=260), 30) == 2
    assert len(p.races) == 1
    assert [r["place"] for r in p.rows] == list(range(1, 14))
    assert p.races[0]["name"] == "MAINE SEAFOODS FESTIVAL 10K ROAD RACE" and p.races[0]["date"] == "1983-08-07"
    assert {r["column"] for r in p.rows if r["place"] >= 8} == {1}


def test_a_heading_in_the_middle_of_a_column_starts_a_new_race():
    col = ["THE INN RACE 5 MILER", "Caribou          May 26th"] + [f"{n}. Runner Name{chr(64 + n)}   2{n}:00" for n in range(1, 5)] + \
          ["", "HELEN P. KNIGHT 5K ROAD RACE", "Caribou          May 18th"] + \
          [f"{n}. Other Name{chr(64 + n)}   1{n}:00" for n in range(1, 5)]
    p = M.IssueParser({"year": 1986, "month": 8, "title": "test"})
    p.page(page(col), 14)
    assert [r["name"] for r in p.races] == ["THE INN RACE 5 MILER", "HELEN P. KNIGHT 5K ROAD RACE"]
    assert [r["n_rows"] for r in p.races] == [4, 4]


def test_team_members_under_a_relay_row():
    col = ["CARIBOU TRIATHLON (Pedal, Paddle & Run)", "Caribou        Jun 8th",
           "1. Chris Smith      1:40:57", "   John Cronin", "2. Heidi Flewelling 1:41:02", "   James Park",
           "3. Frank McElwain   1:41:24"]
    p = M.IssueParser({"year": 1986, "month": 8, "title": "test"})
    p.page(page(col), 14)
    members = [r for r in p.rows if r["section"] == "team member"]
    assert [m["name"] for m in members] == ["John Cronin", "James Park"]
    assert [m["place"] for m in members] == [1, 2] and all(m["time_s"] is None for m in members)


def test_surname_first_layout_turned_around():
    col = [f"{n} {last} {first} {age} {t}" for n, (last, first, age, t) in enumerate(
        [("WINN", "BOB", 32, "24:26"), ("MURPHY", "WALTER", 38, "25:06"), ("PAYNE", "BOB", 53, "29:39"),
         ("DANN", "TOM", 35, "25:08")], 1)]
    ws = []
    for k, t in enumerate(col):                   # surname and first name in their own printed columns
        n, last, first, age, tm = t.split()
        y = 60 + 10 * k
        ws += [(24, y, 30, y + 9, n), (33, y, 33 + 6 * len(last), y + 9, last), (98, y, 98 + 6 * len(first), y + 9, first),
               (150, y, 162, y + 9, age), (164, y, 194, y + 9, tm)]
    p = M.IssueParser({"year": 1992, "month": 7, "title": "test"})
    p.page(ws, 46)
    M.finish(p.races, p.rows)
    assert [r["name"] for r in p.rows] == ["Bob Winn", "Walter Murphy", "Bob Payne", "Tom Dann"]
    assert p.races[0]["surname_first"]


def test_a_band_across_the_page_parts_two_stacked_races():
    words = M.prepare(page(["1. A B 10:00", "2. C D 11:00", "3. E F 12:00"]) +
                      page(["1. G H 20:00", "2. I J 21:00", "3. K L 22:00"], top=200))
    assert len(M.bands(words)) == 2
