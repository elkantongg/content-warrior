# Office handover, night of 27 to 28 December 2026

Kept by ACE for the founder. Times in Singapore time. Authoritative: issue #199, `docs/office/ACCEPTANCE.md`. Written 02:30; the state of #218 is checked again and this page updated before the morning.

## Where it stands
| Item | State | Proof |
|---|---|---|
| #218 assignment validation, completion record | Built, commit `7d5eeed`, pull request #220. `cw-tests` success. GHOST passed (no critical, high or medium finding). ECHO still testing; no verdict yet | comments and checks on #220 |
| Happening Now (assignment 4) | Not built. Faults located on real records; task text ready | `docs/backlog/OFFICE_ASSIGNMENTS_4_7.md` |
| Preventive QA (5), published page (6), recovery drill (7) | Not started. Task texts ready | same |
| Final acceptance #199, pull request #217 | Draft; waits for 4 to 7 | #217 |
| #163 to #166 | On hold | their labels |

## Done in the night
- The four next assignments are written, with files, dependencies and checkable results. Their form was read by the new rules of #218 (`brief` and `faults` of `7d5eeed`, with stand-in numbers): no fault. The permissions and the dependencies cannot be checked before the tasks exist.
- The page's own model was run on GitHub's records: eight gaps against #199, among them PULSE shown as "completed" on #204 without a report.
- The host `elkantongg.github.io` was allowed in the cloud environment on its approval card at 02:29. At 02:30 the published page opened there: all eight shown, 5 calls to GitHub, no page error. It confirms gap 1 live: NEO, ORION and GHOST "completed" while #218 still runs. A log of the page runs from 02:31 for at most 100 minutes. It is ACE's own observation, not ECHO's verdict, and began after the claim, so it cannot meet F2.

## Why nothing more is built
Assignment 4 needs #218 merged (#199). That merge is consequential, so it needs the founder. Its files are closed until `office/grants.json` on `main` opens them, which only the founder can do. 5 to 7 depend on 4. No independent office work is left that would not touch the same files.

## Founder, in this order
1. After ECHO's pass on #220: write the approval comment on github.com, in the words that `cw-gate` shows there, for the commit that ECHO passed, and merge. Not before the pass.
2. Tell ACE. ACE queues assignment 4 and gives the exact entry for `office/grants.json`; the task waits by itself until that entry is on `main`.
3. Merge that entry. Assignment 4 then starts by itself.
4. Only the founder can give: own look at the page (A2), arrival of the decision notice (A8), usage credits off (A11), one real round with each employee, one meeting and one assignment approved there (G4 to G6), the look against the pictures (G18).

Steps 1 and 3 cannot be one: the entry names the task's number, and the task may only be queued under the new rules.

## Known risk after the merge of #220
Agent and skill files do not yet describe the new rules; #220 lists the changes. Until the founder merges them, a run can be refused at `finish` because it posted no delivery first. ACE puts the needed steps into the text of each task. GHOST's low findings on #220 (unreadable permissions file, an old delivery counting again after rework, a name in a path) are open.

## Next
#220 → 4 → 5 → 7, with ECHO watching the published page meanwhile (6) → #217 → acceptance → #163.

**Estimated acceptance: 30 December 2026.** Earliest 29 December. An estimate, not a measurement: it assumes the founder's merges on the same day, and at most one repair for each task. Each further refusal by ECHO or a day without a merge moves it by about a day.

## Limits
No paid service, key, runner or credits used. Runs of the office at 02:28: 3 of 6 in 5 hours, 9 of 16 in 24 hours, 27 of 66 in 7 days. The plan's real allowance cannot be read. The cloud guard refused the first draft of this page because it quoted the founder's approval words; they were left out.
