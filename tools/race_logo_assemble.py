import collections, json, os, sys
from pathlib import Path
REPO = Path(r"C:\dev\maine-running-hof")
sys.path.insert(0, str(REPO / "tools")); sys.path.insert(0, str(Path(__file__).parent))
from bob_review import race_key, race_name
import grab
DIR = grab.DIR
log = {}
for l in (DIR / "progress.log").read_text(encoding="utf-8").splitlines():
    r = json.loads(l); log[r["key"]] = r
cnt = collections.Counter(); names = collections.defaultdict(collections.Counter)
for p in (REPO / "data/variants/times").glob("*.json"):
    for f in json.loads(p.read_text(encoding="utf-8")).get("volume_finishes", []):
        k = race_key(f["race"]); cnt[k] += 1; names[k][race_name(f["race"])] += 1
boston = json.loads((REPO / "data/boston.json").read_text(encoding="utf-8"))
# key -> (logo record key, match words, logo is the race's or its organiser's, note)
SPEC = {
 "beach to beacon": ("beach to beacon", ["beach", "beacon"], "race", None),
 "turkey trot": ("turkey trot", ["turkey", "trot"], "race", "Logo of the Maine Track Club Turkey Trot 5K in Cape Elizabeth, where 94 of these finishes were run; 14 finishes in York share the name but are a different race."),
 "portland sea dogs mother s day 5k": ("portland sea dogs mother s day 5k", ["sea", "dogs", "mother"], "race", None),
 "bridgton 4 on the road race": ("bridgton 4 on the road race", ["bridgton", "4"], "race", None),
 "patriots day": ("patriots day", ["patriots", "day"], "organiser", "The race has no logo of its own; this is the Boys and Girls Clubs of Southern Maine logo, the club that puts on the race."),
 "l a 5k bridge run": ("l a 5k bridge run", ["l", "a", "bridge", "run"], "race", None),
 "pat s pizza clam festival classic": ("clam festival classic", ["pizza", "clam", "festival"], "organiser", "Same race as the Clam Festival Classic: the Yarmouth Clam Festival logo; the race pages have no race logo of their own."),
 "thanksgiving day 4 miler": ("thanksgiving day 4 miler", ["thanksgiving", "day", "4", "miler"], "race", None),
 "eliot festival day": ("eliot festival day", ["eliot", "festival"], "race", None),
 "maine marathon": ("maine marathon", ["maine", "marathon"], "race", None),
 "mid winter 10 mile classic": ("midwinter classic", ["mid", "winter", "classic"], "race", "The race's picture on its RunSignup page is a close crop of a race shirt (red with black print); the race's own site shows only a calendar icon."),
 "breakaway 5k": ("breakaway 5k", ["breakaway"], "race", None),
 "physical therapy 8k": ("physical therapy 8k", ["physical", "therapy", "8k"], None, None),
 "clam festival classic": ("clam festival classic", ["clam", "festival", "classic"], "organiser", "The Yarmouth Clam Festival logo; the race is the festival's road race and has no logo of its own on its pages."),
 "irish road rover 5k": ("irish road rover 5k", ["irish", "road", "rover"], "race", None),
 "great pumpkin 10k": ("great pumpkin 10k", ["great", "pumpkin"], None, None),
 "l l bean 10k road race": ("l l bean 10k road race", ["bean", "10k"], "race", None),
 "kennebunk rotary s": ("kennebunk rotary s", ["kennebunk", "rotary"], None, None),
 "dan cardillo memorial 5k": ("dan cardillo memorial 5k", ["cardillo"], None, None),
 "kerrymen pub 5k road race": ("kerrymen pub 5k road race", ["kerrymen"], None, None),
 "pond cove 5k challenge": ("pond cove 5k challenge", ["pond", "cove"], None, None),
 "portland thanksgiving day race": ("thanksgiving day 4 miler", ["portland", "thanksgiving", "day", "race"], "race", "Same race as the Thanksgiving Day 4-Miler."),
 "sportshoe center maine half marathon": ("maine marathon", ["sportshoe", "maine", "half"], "race", "The half marathon of the Maine Marathon."),
 "sea dogs mother s day 5k": ("portland sea dogs mother s day 5k", ["sea", "dogs", "mother"], "race", "Same race as the Portland Sea Dogs Mother's Day 5K."),
 "the library race": ("the library race", ["library", "race"], "race", "The Kennebunk Free Library road race."),
 "portland sea dogs father s day 5k": ("portland sea dogs father s day 5k", ["sea", "dogs", "father"], "race", "From the Sea Dogs' joint Mother's Day and Father's Day 5K page on RunSignup."),
 "record 27 27 7 by gilbert okari of kenya in": ("beach to beacon", ["gilbert", "okari"], "race", "A results heading misread as the race name; these are Beach to Beacon finishes (Cape Elizabeth, 10K, August)."),
 "snowy egret 5k": ("snowy egret 5k", ["snowy", "egret"], None, None),
 "kittery fire department association 5k walk": ("kittery fire department association 5k walk", ["kittery", "fire"], None, None),
 "captain christopher scott cash 5k": ("captain christopher scott cash 5k", ["christopher", "cash"], "race", "The Run for Cash Memorial 5K."),
 "ocean park 5k race": ("ocean park 5k race", ["ocean", "park"], "organiser", "The race has no logo of its own; this is the Ocean Park Association logo, the association that puts on the race."),
 "doc s tiger 3 miler": ("doc s tiger 3 miler", ["tiger"], None, None),
 "back bay": ("back bay", ["back", "bay"], None, None),
 "results sorted on nettime": ("midwinter classic", ["sorted", "nettime"], "race", "A results heading misread as the race name; these are Mid-Winter Classic finishes (Cape Elizabeth, 10 miles, February)."),
 "portland thanksgiving day 4miler": ("thanksgiving day 4 miler", ["thanksgiving", "4miler"], "race", "Same race as the Thanksgiving Day 4-Miler."),
 "great osprey ocean run": ("great osprey ocean run", ["osprey"], None, None),
 "cape elizabeth me february 6": ("midwinter classic", ["cape", "elizabeth", "february"], "race", "A results heading misread as the race name; these are Mid-Winter Classic finishes (Cape Elizabeth, 10 miles, February)."),
 "sea dogs father s day 5k": ("portland sea dogs father s day 5k", ["sea", "dogs", "father"], "race", "Same race as the Portland Sea Dogs Father's Day 5K."),
 "peaks island road race": ("peaks island road race", ["peaks", "island"], None, None),
 "kennebunkport s": ("kennebunk rotary s", ["kennebunkport"], None, "Same race as Kennebunk Rotary's (an April 5-miler in Kennebunkport)."),
}
NICE = {"beach to beacon": "Beach to Beacon 10K", "turkey trot": "Turkey Trot 5K", "patriots day": "Patriots Day 5-Miler", "maine marathon": "Maine Marathon",
        "mid winter 10 mile classic": "Mid-Winter 10 Mile Classic", "back bay": "Back Bay 5K",
        "record 27 27 7 by gilbert okari of kenya in": "Beach to Beacon 10K (misread heading)",
        "results sorted on nettime": "Mid-Winter 10 Mile Classic (misread heading)",
        "cape elizabeth me february 6": "Mid-Winter 10 Mile Classic (misread heading)",
        "kennebunk rotary s": "Kennebunk Rotary 5-Miler", "kennebunkport s": "Kennebunkport 5-Miler",
        "portland sea dogs mother s day 5k": "Portland Sea Dogs Mother's Day 5K",
        "portland sea dogs father s day 5k": "Portland Sea Dogs Father's Day 5K",
        "pat s pizza clam festival classic": "Pat's Pizza Clam Festival Classic", "l l bean 10k road race": "L.L.Bean 10K Road Race",
        "boston marathon": "Boston Marathon", "bridgton 4 on the road race": "Bridgton 4 on the Fourth Road Race"}
top = [k for k, _ in cnt.most_common(40)]
assert set(top) == set(SPEC), set(top) ^ set(SPEC)
SPEC["boston marathon"] = ("boston marathon", ["boston", "marathon"], "organiser",
    "The B.A.A. unicorn, the Boston Athletic Association's emblem that the Boston Marathon carries; the race page shows no separate marathon logo.")
out = []
for k in top + ["boston marathon"]:
    lk, words, kind, note = SPEC[k]; r = log[lk]
    n = len(boston) if k == "boston marathon" else cnt[k]
    e = {"key": k, "race_name": NICE.get(k) or names[k].most_common(1)[0][0], "match_words": words, "inductee_finishes": n, "found": r["found"]}
    if lk == "maine marathon": e["except_words"] = ["coast"]   # the Maine Coast Half Marathon is another race
    if lk != k: e["same_race_as"] = lk
    if r["found"]:
        cols, _ = grab.colours(DIR / r["file"])
        e.update({"file": r["file"], "logo_of": kind, "source_page": r["source_page"], "image_url": r["image_url"], "fetched": r["fetched"]})
        grey = all(max(int(v["hex"][i:i + 2], 16) for i in (1, 3, 5)) - min(int(v["hex"][i:i + 2], 16) for i in (1, 3, 5)) < 12 for v in cols.values())
        if grab.KEPT < 0.2 and grey:
            e["colours"] = None; note = ((note + " ") if note else "") + "Black-and-white logo: no colour to take."
        else:
            e["colours"] = cols
        if grab.PLATE[0]: e["plate_dropped"] = grab.PLATE[0]
    else:
        e["checked"] = r["checked"]
    if note: e["note"] = note
    out.append(e)
(REPO / "data/race_logos.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(len(out), sum(e["found"] for e in out), "found;", len({e.get("same_race_as", e["key"]) for e in out}), "distinct races")
for e in out:
    print(e["inductee_finishes"], e["key"][:30].ljust(30), e["found"], "KEPT" if e.get("colours") is None and e["found"] else "", " ".join(v["hex"] + ("->" + v["lightened"] if "lightened" in v else "") for v in (e.get("colours") or {}).values()))
