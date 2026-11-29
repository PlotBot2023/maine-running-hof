"""Guards for the parts of the Hall of Fame dashboard that turn data into claims: race types, age grades, start times,
race conditions, the start-delay estimator and Boston's waves. No database, no network."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from mrhof import agegrade, conditions, metrics  # noqa: E402


def test_race_type_snaps_to_standard_distances():
    assert metrics.race_type(5.0) == "5K"
    assert metrics.race_type(10.05) == "10K"
    assert metrics.race_type(42.195) == "Marathon"
    assert metrics.race_type(6.437) == "4 mile"
    assert metrics.race_type(7.3) == "Other"
    assert metrics.race_type(None) == "Unknown distance"


def test_ten_k_equivalent_is_riegel():
    assert round(metrics.ten_k_equiv(1200, 5.0)) == round(1200 * 2 ** 1.06)


def test_age_grade_matches_the_2025_tables():
    # a man of 64 running 10K in 41:35 grades near 81 percent (checked by hand against the AgeStanSec sheet)
    g = agegrade.age_grade("M", 64, 10.0, 2495)
    assert 0.80 < g < 0.82
    assert agegrade.age_grade(None, 64, 10.0, 2495) is None


def test_printed_start_reads_title_times_and_skips_stamps():
    assert conditions.printed_start(["Pond Cove 5K Challenge", "Saturday 8:30 a.m."], "") == 8.5
    assert conditions.printed_start(["Hannah Jackson Harvestfest Run", "1:00 PM"], "") == 13.0
    assert conditions.printed_start(["Results posted same night as race at 9:45 PM"], "") is None
    assert conditions.printed_start(["No time here"], "") is None


def _hourly(temp=60.0, rain=0.0):
    hrs = [f"2002-08-03T{h:02d}:00" for h in range(24)]
    return {"hourly": {"time": hrs, "temperature_2m": [temp + h for h in range(24)], "apparent_temperature": [temp + h for h in range(24)],
                       "relative_humidity_2m": [80.0] * 24, "wind_speed_10m": [5.0] * 24, "wind_gusts_10m": [10.0] * 24,
                       "rain": [rain] * 24, "snowfall": [0.0] * 24, "precipitation": [rain] * 24, "weather_code": [61 if rain else 0] * 24}}


def test_conditions_run_from_start_to_finish():
    c = conditions.during(_hourly(), 9.0, 3600)              # 9 a.m. to 10 a.m.: one degree warmer an hour
    assert c["temp_start"] == 69.0 and c["temp_finish"] == 70.0 and c["temp_change"] == 1.0
    wet = conditions.during(_hourly(rain=0.1), 9.0, 1800)    # half an hour in 0.1 in an hour of rain
    assert abs(wet["rain_during"] - 0.05) < 1e-6 and "Rain" in conditions.hard_kinds(wet)


def test_start_delay_grows_with_place_and_field():
    small = conditions.delay_estimate(200, 190)[0]
    big_front = conditions.delay_estimate(6000, 100)[0]
    big_back = conditions.delay_estimate(6000, 5900)[0]
    assert small < big_back and big_front < big_back


def test_boston_waves_follow_the_baa_schedule():
    assert conditions.boston_runner_start(1990, None, None, None, None, None)[0] == 12.0
    s, how = conditions.boston_runner_start(2018, "17000", None, None, None, None)
    assert 10 + 50 / 60 <= s < 11.25 and "wave 3 by bib" in how
    s, how = conditions.boston_runner_start(2001, "13105", 12435, 13408, 17957, 17885)
    assert abs(s - (12 + 72 / 3600)) < 1e-9 and "corral time printed" in how


def test_race_names_keep_their_inner_words():
    import bob_review
    assert bob_review.race_name("24TH ANNUAL BRIDGTON 4 ON THE FOURTH ROAD RACE") == "Bridgton 4 on the Fourth Road Race"
    assert bob_review.race_name("PORTLAND SEA DOGS MOTHER'S DAY 5K") == "Portland Sea Dogs Mother's Day 5K"
    assert bob_review.race_key("5th PEOPLES BEACH TO BEACON 10K") == bob_review.race_key("TD Banknorth Beach To Beacon 10K")
