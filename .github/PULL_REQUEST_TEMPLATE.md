## Summary

<!-- 1-3 bullets describing the change and the motivation. -->

## Decision (Rule 0: this pull request is the record)

**Chosen:** <!-- the approach this PR takes -->

**Rejected alternatives** <!-- one line each: option: why not. Write them before coding. -->
-

**Evidence:** <!-- what the choice rests on: tests, measurements, files, earlier PRs or issues -->

## Measures

<!-- Every number with n, SE and a baseline; a number missing these reads "not measured", never a guess. -->
| Metric | Value | n | SE | Baseline | Protocol | Data as of | Commit |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |

## Test plan

- [ ] `python -m pytest tests -q` passes
- [ ] Manually verified: <!-- page, data, output -->

## Handoff

- Done:
- Next:
- Waiting on the owner:

## Checklist

- [ ] No raw downloads, photos or PDFs committed (`.gitignore`)
- [ ] No `DROP TABLE`, `TRUNCATE` or data-row delete; loads are upserts
- [ ] Every parsed row keeps its source text
- [ ] One changelog fragment added in `changelog.d/`
- [ ] The Decision section names at least one rejected alternative with its reason
- [ ] Visual and accessibility rules (SportsAnalytics `docs/RULES.md`) applied to any page
