"""The scanned Maine running magazines on Digital Maine (March 1978 to July 1997) carry a text layer, so they are
searched, not OCR'd. Every issue's text goes to the cache (TEXT/mag_<article>.txt, one page per form feed) and every
mention of an inductee, of the Olympic torch and of the Hall itself is kept with its page and its words around it.

    python -m mrhof.magazines            extract text from every downloaded issue, index the mentions, write data/mentions.json
    python -m mrhof.magazines --load     also upsert mrhof.mention

Run python -m mrhof.archive --magazines first (the downloads).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict

import fitz

from mrhof.paths import DATA, RAW_ARCHIVE, TEXT, ensure_dirs

TOPICS = {
    "olympic torch": re.compile(r"(?i)olympic\s+torch|torch\s*(?:bearer|relay|run)|carr(?:y|ied|ying)\s+the\s+torch"),
    "hall of fame": re.compile(r"(?i)running\s+hall\s+of\s+fame"),
}


def issues() -> list[dict]:
    lst = json.loads((RAW_ARCHIVE / "listing.json").read_text(encoding="utf-8"))
    out = []
    for col, items in lst["collections"].items():
        if col == "maine_running_hall_of_fame":
            continue
        for it in items:
            m = re.search(r"article=(\d+)", it.get("pdf_url") or "")
            if not m:
                continue
            art = m.group(1)
            hits = list((RAW_ARCHIVE / col).glob(f"{art}_*.pdf"))
            if hits:
                out.append({**it, "article": art, "file": str(hits[0])})
    return out


def extract(it: dict) -> list[str]:
    """The pages' text, cached."""
    ensure_dirs()
    f = TEXT / f"mag_{it['article']}.txt"
    if f.exists():
        return f.read_text(encoding="utf-8").split("\f")
    doc = fitz.open(it["file"])
    pages = [doc[i].get_text("text") for i in range(len(doc))]
    f.write_text("\f".join(pages), encoding="utf-8")
    return pages


def name_patterns(people: list[dict]) -> dict[int, re.Pattern]:
    """One pattern per inductee: 'Bob Payne' or 'Robert Payne' or 'B. Payne' or 'Payne, Bob'; pairs and teams split."""
    from mrhof.match import NICKNAMES
    formal_to_nick = defaultdict(set)
    for nick, formal in NICKNAMES.items():
        formal_to_nick[formal].add(nick)
    out = {}
    for p in people:
        names = re.split(r"\s+(?:and|&)\s+", p["name"]) if p["kind"] == "pair" else [p["name"]]
        alts = []
        for n in names:
            n = re.sub(r"\(.*?\)|\"[^\"]*\"", "", n).strip()
            parts = n.split()
            if len(parts) < 2:
                continue
            first, last = parts[0], parts[-1]
            firsts = {first, first.lower()}
            fl = first.lower()
            firsts |= formal_to_nick.get(NICKNAMES.get(fl, fl), set()) | ({NICKNAMES[fl]} if fl in NICKNAMES else set())
            firsts = {f[:1].upper() + f[1:] for f in firsts}
            last_re = re.escape(last).replace(r"\-", "[- ]?")
            alts.append(rf"(?:{'|'.join(re.escape(f) for f in sorted(firsts))})\s+(?:[A-Z]\.\s+)?{last_re}\b")
            alts.append(rf"\b{last_re},\s+(?:{'|'.join(re.escape(f) for f in sorted(firsts))})\b")
            alts.append(rf"\b{re.escape(first[0])}\.\s*{last_re}\b")
        if p["kind"] == "team":
            alts.append(re.escape(p["name"].split(" ", 1)[1] if p["name"][0].isdigit() else p["name"]))
        if p["kind"] == "race":
            core = re.sub(r"(?i)\b(the|race|road|run|5k|10k|classic|half|marathon|and)\b", " ", p["name"]).strip()
            core = " ".join(w for w in core.split() if len(w) > 2)
            if core:
                alts.append(r"\b" + r"\s+".join(re.escape(w) for w in core.split()[:3]) + r"\b")
        if alts:
            out[p["page_id"]] = re.compile("|".join(alts))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", action="store_true")
    a = ap.parse_args(argv)
    ind = json.loads((DATA / "inductees.json").read_text(encoding="utf-8"))
    people = ind["people"] + [dict(x, page_id=900000 + k) for k, x in enumerate(ind.get("announced_2026", []), 1)]
    pats = name_patterns(people)
    mentions: list[dict] = []
    its = issues()
    for it in its:
        pages = extract(it)
        for pno, text in enumerate(pages, 1):
            flat = re.sub(r"\s+", " ", text)
            for pid, rx in pats.items():
                for m in rx.finditer(flat):
                    mentions.append({"inductee_id": pid, "topic": "", "collection": it["collection"], "item_url": it["item_url"],
                                     "issue": it["title"], "year": it.get("year"), "page": pno, "match": m.group(0),
                                     "snippet": flat[max(0, m.start() - 220): m.end() + 220]})
            for topic, rx in TOPICS.items():
                for m in rx.finditer(flat):
                    mentions.append({"inductee_id": None, "topic": topic, "collection": it["collection"], "item_url": it["item_url"],
                                     "issue": it["title"], "year": it.get("year"), "page": pno, "match": m.group(0),
                                     "snippet": flat[max(0, m.start() - 220): m.end() + 220]})
    per = defaultdict(int)
    for m in mentions:
        per[m["inductee_id"] if m["inductee_id"] else m["topic"]] += 1
    (DATA / "mentions.json").write_text(json.dumps({"issues_read": len(its), "mentions": mentions}, ensure_ascii=False, indent=0), encoding="utf-8")
    names = {p["page_id"]: p["name"] for p in people}
    top = sorted(per.items(), key=lambda kv: -kv[1])[:15]
    print(f"issues read {len(its)}; mentions {len(mentions)}; inductees mentioned {sum(1 for k in per if isinstance(k, int))}")
    print("  top:", [(names.get(k, k), v) for k, v in top])
    if a.load:
        import psycopg2.extras as pgx
        from mrhof import db
        conn = db.connect()
        cur = conn.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS mrhof.mention (
            mention_id BIGSERIAL PRIMARY KEY, inductee_id INTEGER REFERENCES mrhof.inductee(inductee_id), topic TEXT,
            collection TEXT NOT NULL, item_url TEXT NOT NULL, issue TEXT, year INTEGER, page INTEGER, match TEXT, snippet TEXT NOT NULL,
            UNIQUE (inductee_id, topic, item_url, page, match, snippet))""")
        pgx.execute_values(cur, """INSERT INTO mrhof.mention (inductee_id, topic, collection, item_url, issue, year, page, match, snippet)
                                   VALUES %s ON CONFLICT DO NOTHING""",
                           [(m["inductee_id"], m["topic"], m["collection"], m["item_url"], m["issue"], m["year"], m["page"], m["match"], m["snippet"])
                            for m in mentions], page_size=1000)
        conn.commit()
        cur.execute("SELECT count(*) FROM mrhof.mention")
        print("mention rows", cur.fetchone()[0])
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
