# Context for AI assistants

This repository is the Maine Running Hall of Fame dashboard and its data loaders. It belongs to the same owner as
`PlotBot2023/SportsAnalytics` and the rules of that repository bind here: read its `CLAUDE.md`,
`docs/RULES.md` and `docs/RULES_OF_CLAUDE.md` at the start of every session (on the owner's PC they are at
`C:\dev\SportsAnalytics`). Where this file and those differ, the dated newer rule wins.

## What is different here (the owner's decisions, 2026-11-29)

- **Own public repository.** The owner: "add to my GitHub as public", "new repo". Nothing here goes into
  SportsAnalytics except a Hub card that opens this dashboard.
- **Typed columns.** The owner: "ignore text only columns rule". Every Postgres column carries its real type
  (integer, numeric, date, boolean; text only for real text). The append-only rule still holds: upsert, never
  `DROP TABLE`, `TRUNCATE` or a delete of data rows.
- **Database** `running`, schema `mrhof`, on the PC's server, same `.env` settings as SportsAnalytics (`PS_DB_*`).
  The nightly backup discovers it from `pg_database`.
- **Founder badge.** Bob Payne (Robert A. Payne, class of 1998) founded the Hall in 1987 to 1988 and chaired it
  1989 to 1991 and 1993 to 1995 (the site's About page). His card wears a Founder badge; chairs and board members
  wear theirs from the same page.
- **Every row keeps its source text.** A parsed result row stores the line it came from, a parsed bio fact stores
  the sentence; nothing is dropped to save space (the owner, 2026-11-29: "all data should be stored").

## Layout

- `mrhof/` the package: `site.py` (the WordPress site), `archive.py` (Digital Maine), `results_parse.py` (the
  Results Project PDFs), `facts.py` (bio facts), `eras.py`, `db.py`, `load.py`, `build_page.py`.
- `data/` committed structured data the page reads. `tests/` pytest. `changelog.d/` one fragment per pull request.
- Raw cache: `%LOCALAPPDATA%\SportsAnalytics\mrhof\`.

## The owner

Does not code and does not use a command line: every owner-facing step is a button on The Hub or a page. Never ask
the owner to run a command. Scale the record to the work.
