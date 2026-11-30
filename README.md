# Maine Running Hall of Fame

Every inductee of the Maine Running Hall of Fame on one dashboard: a bio card (who they are, where they came from,
what they were honoured for) and a stats card (the races, the times, the years), with the races and years rolled up
into eras of Maine running.

## Sources

| Source | What it gives | Span | Loader |
|---|---|---|---|
| [mainerunninghof.wordpress.com](https://mainerunninghof.wordpress.com/), read through the WordPress.com REST API | the inductee pages by class, their bios and photos, the board and the founder, the announcement posts | classes 1989 to 2024 on pages, the class of 2026 in a post | `python -m mrhof.site` |
| [Digital Maine, Maine Running Hall of Fame collection](https://digitalmaine.com/maine_running_hall_of_fame/) | the Results Project: one PDF of Maine road race results a year; the Biographies through 2006 PDF; the induction programmes | 1999 to 2015 results | `python -m mrhof.archive` |
| Digital Maine, the five Maine running magazines (scans) | race results printed in Maine Runner, Maine Running, Mainely Running, Maine Running and Fitness and the Pine Tree Running Journal | March 1978 to July 1997 | `python -m mrhof.magazine_results` |
| [B.A.A. Boston Marathon results](https://www.baa.org/races/boston-marathon/results) | every finisher 1897 to 2000 (one file), and the searchable archive from 2001 | 1897 to 2019 | `python -m mrhof.baa_historical`, `python -m mrhof.boston` |
| [Open-Meteo historical weather](https://open-meteo.com/) | the weather from each runner's own start to their finish | 1940 on | `python -m mrhof.weather` |

Raw downloads are cached under `%LOCALAPPDATA%\SportsAnalytics\mrhof\` and never committed. The structured data
the pages read is committed under `data/`, and every row also lands in the owner's Postgres (database `running`,
schema `mrhof`, typed columns).
