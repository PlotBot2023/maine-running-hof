# Changelog fragments

One file per pull request, named for its issue: `changelog.d/<issue>-<short-name>.md`. Write the entry as one
top-level `- ` bullet with a bold title that names the issue, continuation lines indented two spaces. Headings are
not allowed. The fragments are folded into `CHANGELOG.md` in a pull request of their own at release time, so two
pull requests never conflict on one list (SportsAnalytics issue #307).
