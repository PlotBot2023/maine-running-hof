# Race results across the country: which sources we may read

Research for the owner's request of 2026-11-29: "Look for racer registration data across the country for all races they
participated in." Read-only research, done on 2026-11-29. Nothing was downloaded or scraped. Every check below was one
page read by hand (a single fetch of a robots.txt file, a terms page or one search page) or a web search.

The owner's rules applied here: free and primary sources only, nothing paid, no logins, and only sources whose terms
and robots.txt allow automated reading at a polite rate. Never evade a block. Personal data stays on the owner's PC.

## The short answer

**Registration data is not public anywhere.** Every registration platform (RunSignUp, UltraSignup, Athlinks, Race
Roster, the B.A.A.) keeps entrant lists behind the race director's login. What is public is *results*, and some
"entrant list" pages for upcoming races. So the realistic goal is every inductee's *finishes* outside Maine and outside
our years.

**Most of what helps is older, regional and in files, not big national search sites.** The large national sites with a
person search (Athlinks, NYRR, RunSignUp's runner finder) are exactly the ones that block or forbid automated reading.

## Ranking (value for this project = coverage of our inductees times what we are allowed to do)

| Rank | Source | What it adds | Allowed to read automatically? |
|---|---|---|---|
| 1 | B.A.A. Boston Marathon historical results file, 1897 to 2000 | Boston before 2001: Bob Payne's 15 Bostons, Joan Benoit's 1979 and 1983 wins, Andy Palmer, every Maine finisher of the running boom | Yes. One public PDF; baa.org robots.txt allows it. Republishing the full list is a question (see notes) |
| 2 | Mount Washington Road Race results, 1936 to 2025 | New England's best-known mountain race; many Maine inductees ran it | Yes. Year PDFs on mt-washington.com; robots.txt allows them |
| 3 | CoolRunning results archive, through the Internet Archive's Wayback Machine | New England road races (Massachusetts, New Hampshire, Vermont, Maine), about 1996 to 2015, the gap after Maine Running magazine | Yes for a plain script through the Wayback Machine; the original site is gone |
| 4 | Granite State Race Services archive (gsrs.com/archive) | New Hampshire and Massachusetts races, plain text results files, about 2009 on | Yes. Open folder listing; robots.txt blocks only admin and search pages |
| 5 | Sub5 Track Club road results, 1997 to 2009 | Maine races, chiefly eastern and central Maine; adds 1997 and 1998 and races missing from the Hall's volumes | Robots.txt sets no rule against it; ask the club as a courtesy |
| 6 | World Athletics athlete profiles | Elite marks only (Joan Benoit Samuelson, Andy Palmer) | Yes. robots.txt allows everything |
| 7 | DUV ultramarathon statistics (statistik.d-u-v.org) | Every ultra worldwide, with a runner search | Yes, but only the .php pages and only one request every 20 seconds |
| 8 | MarathonGuide.com results | Marathons in the English-speaking world, 2000 on | Robots.txt allows result pages; no terms page found; slow and polite only |
| 9 | Masters history PDFs (mastershistory.org), 1988 to 2001 | U.S. masters track rankings, a few road lists | Yes. robots.txt allows |
| 10 | Library of Congress, Chronicling America | Newspapers 1756 to 1963 only; useful for the oldest inductees | Yes through the public API at 20 requests a minute; my page read got a 403, so the API, not the web page, is the route |
| 11 | HalfRuns.com | Half marathons gathered from timing sites 1996 on, by person | Robots.txt allows, but it is a secondary gatherer, not a primary source, and it merges different people of one name |
| none | ARRS (arrs.run) | Elite road race history; Joan Benoit and Andy Palmer would be there, Bob Payne would not | Blocks Claude and every AI agent by name; a plain script is allowed by the file but should ask first |
| none | Athlinks | The biggest person search in the country | **No.** 403 to automated readers |
| none | NYRR and NYC Marathon results | NYC Marathon and NYRR races | **No.** Cloudflare waiting room in front of every page |
| none | RunSignUp person search | Cross-race search by name | **No.** The runner finder is disallowed in robots.txt; the API needs registration and bars bulk extraction |
| none | UltraSignup | Ultras and trail races with a person history | Not cleared. Robots.txt allows, but the history loads from a hidden service, and the terms page could not be read |
| none | Marine Corps Marathon before 1993, Chicago Marathon results host | Two big marathons | Not online (MCM before 1993 is by email only); Chicago's results host did not answer |

## Each source

### 1. B.A.A. Boston Marathon historical results, 1897 to 2000

- **Covers:** every Boston Marathon from 1897 to 2000 in one PDF. The searchable archive we already use covers 2001 to
  2019 (mrhof/boston.py reads registration.baa.org/cfm_Archive).
- **Access:** <https://www.baa.org/wp-content/uploads/docs/2025-06/BostonMarathonHistoricalResults.pdf>, linked from
  <https://www.baa.org/races/boston-marathon/results> under "1897-2000 Results". Its headers say 28.1 MB, PDF, last
  changed 21 October 2025. Not opened: downloading it needs the owner's go-ahead.
- **Terms and robots.txt:** baa.org robots.txt blocks only its WordPress admin. The results page carries only
  "All rights reserved"; the B.A.A. says the historical file may hold errors and it takes no edits.
- **Live test:** not possible without opening the file. Bob Payne's 15 Bostons, Joan Benoit's 1979 and 1983 wins and
  Andy Palmer's runs all fall in 1897 to 2000, so this is the one file most likely to add rows for the most inductees.
- **Note:** whether it lists every finisher or only top places is not measured until it is opened. Because the dashboard
  repository is public, keep the file and the full list on the PC and publish only each inductee's own rows, with the
  B.A.A. named as the source.

### 2. Mount Washington Road Race, 1936 to 2025

- **Covers:** results for every year from 1936 except 1939, 1940 to 1960, 1963 to 1965 and 2020. One PDF a year on the
  official site: <https://mt-washington.com/mount-washington-road-race/race-results/>.
- **Also:** a race statistician's blog, <https://mtwashingtonrecords.blogspot.com>, links a public Google Sheet "1936 to
  2024 mt Washington" said to list 40,796 results. It is a compilation, not the primary source: use it to find rows,
  and confirm each against the year's PDF.
- **Robots.txt:** mt-washington.com blocks only its admin and a list of named crawlers. The old host
  mtwashingtonroadrace.com refused the connection.
- **Live test:** not run, because the results are PDFs and the sheet is a download.

### 3. CoolRunning results archive, through the Wayback Machine

- **Covers:** New England race results posted by timers from about 1996 to about 2015, in pages such as
  `coolrunning.com/results/15/ma/Sep20_Nineth_set1.shtml` (year, state, race). It was the main place New England
  results lived after Maine Running magazine ended.
- **Access:** coolrunning.com no longer answers (its name does not resolve). The Internet Archive holds copies: the
  Wayback availability check returned a saved copy of the results index from 21 December 2015.
- **Terms:** the Internet Archive allows reading its copies at a polite rate and offers a public index service for
  listing them. I could not open web.archive.org pages myself (my reader is barred there), so a plain script on the
  PC, with an honest name and a pause between requests, is the route.
- **Live test:** not run.

### 4. Granite State Race Services, gsrs.com/archive

- **Covers:** about 400 race folders, mostly New Hampshire, Massachusetts, Maine and Vermont, as plain text files
  (Overall, Age Groups, Top Ten). Example: the L.L.Bean 10K folder holds 2009 to 2019 and 2022 to 2026.
- **Access:** an open folder listing, <https://gsrs.com/archive/>. No person search.
- **Robots.txt:** blocks only admin, user and search pages. No crawl delay stated; use one anyway.
- **Live test:** not run by name (no search). Plain text makes it cheap to parse.

### 5. Sub5 Track Club road results, 1997 to 2009

- **Covers:** year pages of Maine road race results, chiefly Bangor and eastern Maine, 1997 to 2009, linking HTML, PDF
  and text files: <https://sub5.com/wp-content/roadresults/results09/results09.htm>.
- **Robots.txt:** the file sets content signals only and grants or restricts nothing. Ask the club before a full read.
- **Value:** inside Maine, but it adds 1997 and 1998 and many small races, a check against the Hall's own volumes.

### 6. World Athletics athlete profiles

- **Covers:** elite marks only. Robots.txt: `Allow: /`, no rule against any agent.
- **Live test:** Andy Palmer, <https://worldathletics.org/athletes/-/14445602>: born 26 November 1953; marathon
  2:16:25 on 30 October 1983, listed at Boston; 10 miles road 47:52 on 5 April 1981, Washington; 20 km road 1:01:53 on
  3 September 1984, New Haven. Joan Benoit Samuelson's profile is code 14355800:
  <https://worldathletics.org/athletes/athlete=14355800>.
- **Note:** the 30 October 1983 date does not fit a Boston race (held in April); check it before showing it.

### 7. DUV ultramarathon statistics

- **Covers:** ultras worldwide, with a runner search: <https://statistik.d-u-v.org/searchrunner.php?sname=Pierce>.
- **Robots.txt:** asks for 20 seconds between requests and allows only the .php pages.
- **Live test:** the search for Pierce returned 295 runners; no Philip Pierce on page 1. Not a likely source for most
  inductees, but cheap to check by name.

### 8. MarathonGuide.com

- **Covers:** marathon results since about 2000; the results section now offers a runner search.
- **Robots.txt:** blocks print, review, login and account pages only, and one named crawler. No terms of use page
  found. The old browse address `results/browse.cfm` now returns 404.
- **Live test:** not run (the runner search is a form; I did not submit it).

### 9. U.S. masters rankings (mastershistory.org)

- **Covers:** "U.S. Masters Track & Field Rankings" PDFs for 1988 to 2001 from National Masters News, a few road lists,
  and the 1998 USATF Masters Championships held in Orono, Maine. Robots.txt blocks only admin. Index:
  <https://mastershistory.org/history/rankings.html>.
- **Value:** masters inductees on the track; road rankings are thin.

### 10. Library of Congress, Chronicling America

- **Covers:** digitised U.S. newspapers 1756 to 1963 only, so it misses almost all of our inductees' racing years. Useful
  only for the oldest inductees.
- **Access:** the loc.gov JSON API, public, no key, 20 requests a minute, a one-hour block if exceeded; pause on any
  429 or CAPTCHA page. loc.gov robots.txt blocks `/search` but not `/collections`, with a 5 second delay.
- **Live test:** my one search page read for "Joan Benoit" returned 403. That is a block, so I did not retry; a PC
  script should use the API within its stated limits.

### 11. HalfRuns.com

- **Covers:** half marathons (and some other races) gathered "from public timing and registration sites" (its privacy
  page), 1996 on, one page per name. Robots.txt allows all but its API and account pages; no terms page.
- **Live test:**
  - Polly Kenniston, <https://halfruns.com/runners/polly%7Ckenniston%7CF>: 41 halves, 1997 to 2019, in Maine, New
    Hampshire, Vermont and Rhode Island. Outside Maine: Covered Bridges Half, Woodstock, Vermont, 1997 (2:00:34) and
    1998 (1:55:53, her best); Half at the Hamptons, New Hampshire, 2009 to 2012, 2016, 2017; Great Bay Half, Newmarket,
    New Hampshire, 2015; Newport, Rhode Island, 2010 and 2012.
  - "Robert Payne", <https://halfruns.com/runners/robert%7Cpayne%7CM>: a Michigan runner, 1996 to 2023. **Not our
    Bob Payne.** This shows the risk: the site joins people by name alone.
- **Use:** a finder, not a source. Every row must be confirmed on the timer's own page, and those timer pages are the
  source we cite.

### Blocked or not cleared

- **ARRS (arrs.run).** Its robots.txt allows a plain crawler (`Allow: /`) but says no AI training and names Claude-User,
  ClaudeBot, ChatGPT-User and many other AI agents with `Disallow: /`. So I may not read it, and I did not. A plain
  script the owner runs is allowed by the file, but given the site's stated wish, ask the webmaster first. It covers
  elite races and top places, so Joan Benoit Samuelson and Andy Palmer, not Bob Payne at 2:55.
- **Athlinks.** Both its robots.txt and its terms page answered 403 to an automated reader. That is a block. Hand
  searches in a browser by the owner are fine; no script.
- **NYRR and the NYC Marathon (results.nyrr.org).** Every request is sent to a Cloudflare waiting room
  (virtualcorral.nyrr.org). Treat it as a gate; no script.
- **RunSignUp.** Robots.txt allows race result pages (one-second delay) but disallows `/Race/FindARunner/`, the only
  person search across races. The API requires caller registration and its developer contract forbids extracting data
  "in bulk beyond what is necessary". We may read one race's results page at a time when we already know the race;
  we may not search people across races.
- **UltraSignup.** Robots.txt allows all but `/members/`. A runner's history page
  (<https://ultrasignup.com/results_participant.aspx?fname=Robert&lname=Payne>) came back empty because the rows load
  from a hidden service, which I did not call. Its full terms sit on a Notion page that would not render. Not cleared
  until the terms are read.
- **Marine Corps Marathon.** Results online from 1993 only; before that, by email to the race office.
- **Chicago Marathon.** The results host results.chicagomarathon.org did not resolve; not tested.
- **Other Maine timers.** RaceEntry lists Maine timers by town; most now post through RunSignUp or Webscorer, which
  brings the RunSignUp limits above.

## Live tests by inductee (hand searches, 2026-11-29)

| Inductee | What turned up outside our sources | Where |
|---|---|---|
| Bob Payne (Robert A. Payne, Raymond) | Nothing found by web search. His Boston years before 2001 sit in the B.A.A. historical file (not yet opened). HalfRuns' "Robert Payne" is a Michigan runner, not him | halfruns.com/runners/robert%7Cpayne%7CM |
| Joan Benoit Samuelson | World Athletics profile (code 14355800); Olympedia 77757; Athlinks and ARRS not readable | worldathletics.org/athletes/athlete=14355800, olympedia.org/athletes/77757 |
| Phil Pierce | Two "Philip Pierce" ultra entries on ultrarunning.com (Pennsylvania 2016, Ontario 2009), identity not confirmed; a "Philip Pierce" 3:31:25 at the Maine Marathon on HalfRuns, year not shown; DUV page 1 had none | ultrarunning.com/calendar/runner/view/Philip-Pierce-de103294-105d-11ea-9130-624db84c3c72 |
| Polly Kenniston | 41 halves 1997 to 2019, eight races outside Maine (Vermont, New Hampshire, Rhode Island), on HalfRuns | halfruns.com/runners/polly%7Ckenniston%7CF |
| Andy Palmer | World Athletics: marathon 2:16:25 (1983), 10 miles 47:52 (1981, Washington), 20 km 1:01:53 (1984, New Haven) | worldathletics.org/athletes/-/14445602 |

## What to build next (for a decision, not done)

1. Ask the owner to approve downloading the B.A.A. 1897 to 2000 file; read it on the PC and match inductees the way
   mrhof/boston.py already does (last name, first-name forms, state, age against birth year).
2. A polite reader for the Mount Washington year PDFs and the GSRS text archive (one request every few seconds, honest
   name, cache on disk, resume from the last file).
3. A Wayback reader for CoolRunning New England pages, through the Internet Archive's index service.
4. A "check by hand" list on the dashboard for the blocked sites (Athlinks, NYRR, ARRS), so the owner can look a person
   up in a browser and paste a link, never a script.
