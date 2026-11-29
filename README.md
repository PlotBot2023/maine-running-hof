# Maine Running Hall of Fame

Every inductee of the Maine Running Hall of Fame on one dashboard: a bio card (who they are, where they came from,
what they were honoured for) and a stats card (the races, the times, the years), with the races and years rolled up
into eras of Maine running.

The record of every decision is the GitHub issue and pull request that made it (Rule 0, below). The owner's visual
and working rules live in the sister repository `PlotBot2023/SportsAnalytics` (`docs/RULES.md`,
`docs/RULES_OF_CLAUDE.md`) and bind here too.

## Sources

| Source | What it gives | Span | Loader |
|---|---|---|---|
| [mainerunninghof.wordpress.com](https://mainerunninghof.wordpress.com/), read through the WordPress.com REST API | the inductee pages by class, their bios and photos, the board and the founder, the announcement posts | classes 1989 to 2024 on pages, the class of 2026 in a post | `python -m mrhof.site` |
| [Digital Maine, Maine Running Hall of Fame collection](https://digitalmaine.com/maine_running_hall_of_fame/) | the Results Project: one PDF of Maine road race results a year; the Biographies through 2006 PDF; the induction programmes | 1999 to 2015 results | `python -m mrhof.archive` |
| Digital Maine, the five Maine running magazines (scans) | race results and reports from the years before the Results Project | March 1978 to July 1997 | phase 2, OCR |

Raw downloads are cached under `%LOCALAPPDATA%\SportsAnalytics\mrhof\` and never committed. The structured data
the pages read is committed under `data/`, and every row also lands in the owner's Postgres (database `running`,
schema `mrhof`, typed columns).

## Rule 0

Decide before coding, and GitHub is the record. Every change ships as a pull request whose description follows
`.github/PULL_REQUEST_TEMPLATE.md`: the decision, the rejected alternatives with reasons, the evidence, and measures
where every number carries n, SE, baseline, protocol, data as-of and commit or reads "not measured". The owner's
Approve and Merge is acceptance. New projects, open work and handoffs are GitHub issues ("Project or next step").
Branches are `<issue>-<plain-name>`, commit and pull request titles start `#<issue> <Plain name>:`.
