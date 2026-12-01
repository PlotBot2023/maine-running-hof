"""A newspaper story that carries over to the next page is one find, with the second page kept as a source."""

from mrhof.gnews import add_find, dedupe


def rec(page, line):
    return {"inductee_id": 7, "inductee": "Bruce Bickford", "paper": "Bangor Daily News", "date": "1987-04-21",
            "race_year": 1987, "page": page, "url": f"u{page}", "time": "2:18:57", "line": line}


def test_carried_over_story_is_one_find():
    found = []
    assert add_find(found, rec("35", "Bruce Bickford, one of"))
    assert not add_find(found, rec("36", "Bruce Bickford. one of"))
    assert not add_find(found, rec("36", "Bruce Bickford. one of"))
    assert len(found) == 1
    assert found[0]["page"] == "35"
    assert found[0]["also_pages"] == [{"page": "36", "url": "u36", "line": "Bruce Bickford. one of"}]


def test_dedupe_cleans_an_old_file_and_keeps_other_times():
    other = {**rec("35", "x"), "time": "2:20:01"}
    out = dedupe([rec("35", "a"), rec("36", "b"), other])
    assert [(r["page"], r["time"]) for r in out] == [("35", "2:18:57"), ("35", "2:20:01")]
    assert out[0]["also_pages"][0]["page"] == "36"
    assert dedupe(out) == out
