# Office handover, morning of 29 December 2026

Kept by ACE for the founder. Written 02:55 Singapore time, last checked 01:50 on 30 December. Authoritative: issue #199, `docs/office/ACCEPTANCE.md`.

## Where it stands
| Item | State | Proof |
|---|---|---|
| #218 assignment validation, completion record (pull request #220) | **Done.** Approved and merged by the founder at 17:21 on 29 December as `b466208`. Commit `2f2176a73b48f05404c2bab6f9efe35b4d2c4a35`: ECHO passed, GHOST passed, `cw-tests` success, office tests 225 of 225; `office/control.py` the same as at `57d2344` | comments on #218 and #220 |
| Happening Now (assignment 4, #221, pull request #225) | **Merged by the founder at 22:39 on 29 December as `6dcc5af`, published.** Commit `6cb2fda34156f4858f980817d836d75b34477d88`: ECHO passed, `cw-tests` success, office tests 254 of 254. GHOST failed it for three low findings (F4 to F6); the founder accepted them. Earlier: `952549a` both failed; `68a5fdc` and `81e2248` ECHO passed, GHOST failed (F2, F3, both repaired) | comments on #225 |
| Preventive QA (5, #222, pull request #226) | **Merged by the founder at 00:00 on 30 December as `0f5d55a`.** Commit `1d410bb12bb4817d3a60c63ae30250b451260906`: ECHO and GHOST passed, `cw-tests` success, office tests 267 of 267. Earlier `c561fb7`: ECHO failed it (a skip guard moved by mistake), repaired in the same run | comments on #226 |
| Recovery drill (7, #223) | **Ended by itself as done at 01:13 on 30 December.** Interrupted after part 1, 61 minutes silent, restarted 01:03, each part once, never two holders. ECHO: points 1 to 3 met, point 4 not (renewed work of 92 seconds was never shown) | #223, comparison on #199 |
| Published page (6) | **ECHO: fail.** States of all eight agreed 296 times out of 296, longest lag in the drill 178 seconds, replay passed. The page gave no true reason for a standstill twice (G2 fail); F2 and G1 open | [#199](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221) |
| Repair, second drill, final evidence (8 to 10) | Texts approved by the founder on 30 December. 8 is queued as #227 and waits for its permission; 9 is queued once 8 is published and ECHO watches; 10 follows | `docs/backlog/OFFICE_ASSIGNMENTS_8_10.md` |
| Final acceptance #199, pull request #217 | Draft, waits for 4 to 7 | #217 |
| #163 to #166 | On hold | their labels |

## #218: what happened in the night
| Commit | GHOST | ECHO |
|---|---|---|
| `57d2344` (evening) | pass | fail: one guard untested |
| `1aa2872` | no verdict comment found | fail: six conditions untested, 226 of 242 deliberate faults caught |
| `b4f9093` | pass | fail: two conditions untested, 386 of 395 caught, 8 of the other 9 harmless; one more found by hand |
| `2f2176a` (29 December, closed list) | **pass** | **pass** |
Earlier fails, kept: `7d5eeed`, `d919b8f`, `081b0a2`, `6c9f0ab`. Since `57d2344` `office/control.py` has not changed by one byte, and none of these three checks found wrong behaviour in it. Only tests were added.

The founder replaced ACE's open demand ("every condition") by a closed list on 29 December. That lowered a criterion after a result was seen; it is recorded on #218. Low findings kept there: a delivery comment proves form and time, not who wrote it; repeated reads in one recovery run; a 60-minute limit that can restart; two small points for assignment 5.

## Founder's steps, in order
1. #220 is merged. Assignments 4, 5 and 7 are queued as #221, #222 and #223; they wait as intended.
2. Permission #224 is merged. #221 started by itself 25 seconds later.
   #225 is merged with F4 to F6 accepted as known and low: a value forged on purpose in the browser's own storage stops the page until that storage is cleared. This waived GHOST's pass in point 13 for this commit; the fail stays on record. A repair of the whole class is described on #221 for a later task; #222 may not change `office/board/page.js`.
   Two faults of the new page, seen by the founder at 22:53 and reproduced by ACE with the old page's stored values; for one later page task together with F4 to F6:
   (1) where the stored reading cannot be used but its time is recent, the page shows "Unknown" and waits up to 6 minutes for the next due reading instead of reading at once. It happens once in each browser that had the old page open, and recovers by itself (tried: Live with 5 calls once the reading was due). ECHO and GHOST did not find it.
   (2) in that state "Unknown" stands one letter under the other, because the row falls into the narrow first column of `#parts`.
   For the same later page task, from GHOST on #226 (low): more stored values stop the page (`data.lock.1.agent`, `.2.agent`, `office.seen`), and then the banner can stay "Live" without a reading; the text of #226 says "every stored part" and shows less. Separate: the job `plan` of `cw-tests` took 200 of its 300 seconds; raising the limit is a workflow change for the founder.
   Observed by ACE on the published page during #222 (22:41 to 23:43, one cloud browser, not ECHO's verdict): Live until 23:02, then "Disconnected" with the reason until 23:31, because GitHub refused the free hourly limit of the cloud's address after 24 calls of the page, fewer than the page's own 58; it recovered by itself. Seven of 26 claim records were seen under their own text, 101 to 266 seconds late, median 148; 19 were not, most of them replaced or written in the gap.
   Next for the founder: replace the content of `office/grants.json` by the entry below, on a new branch with a pull request. After ECHO and GHOST have passed it, approve and merge; #227 then starts by itself.
```json
{"227": ["office/board/model.js", "office/board/page.js", "office/board/board.css", "office/page_stub.js", "office/test_office.py"]}
```
3. That entry also accepts the text of assignment 4 with its exceptions: a change must still be current at the next reading, in a visible tab with storage and calls left; the office switch is read every 30 minutes; only NEO, then ECHO, write the claim.
4. Merge 4, then 5, when each has passed and stands on `cw:review`. Later, only the founder: own look at the page (A2), arrival of the decision notice (A8), usage credits off (A11), one real round with each employee, a meeting and an assignment approved there (G4 to G6), the look against the pictures (G18).

## Dashboard: what is known
Measured by NEO on the built page, not yet published, with eleven real claim records: record to screen 13.6 to 181.3 seconds, median 111.1; of that fetching at most 0.9 seconds, drawing at most 0.03. In a cloud browser whose requests went through a helper; not repeated by ECHO, not on the founder's network. The new page is published: opened once at 22:41 by ACE it was Live after 5 calls, without a page error, showed ACE at work on #222, NEO, ECHO and GHOST waiting as planned, and Work History last. That is one look, not ECHO's verdict. Measured on the published page on 27 December: 4 of 11 changes shown, after 25 to 285 seconds; 7 never, because newer ones followed. True real time is not possible on a free static page.

## Parallel work
Shown by GitHub's own times: on 28 December from 16:18:57 UTC ECHO, GHOST, LUNA and ORION worked at once on #199 with four different results, while NEO held #218. In the run of #218 ECHO and GHOST checked the same commit at once (16:49 to 16:59, 18:10 to 18:13 UTC). PULSE's run beside them left no record on GitHub. On 29 December from 02:01:59 to 02:02:54 UTC NEO, ECHO and GHOST prepared assignments 4 to 7 at once, while #218 ran. In the run of #221 LUNA, PULSE and GHOST worked beside NEO (records from 10:26:44 to 10:27:37 UTC on #221), and ECHO and GHOST checked both commits at the same time.
Limits: one task at a time; NEO and ECHO cannot share a folder. Smallest further change: `docs/backlog/OFFICE_A4_DESIGN.md`.

## Idle time (Singapore time)
| From | To | Length | Cause |
|---|---|---|---|
| 28 Dec 02:48 | 12:19 | 9 h 31 min | founder's decision on #218 |
| 13:45 | 22:03 | 8 h 18 min | #218 blocked, label by hand |
| 22:53 | 29 Dec 00:11 | 1 h 18 min | #218 blocked, label by hand |
| 29 Dec 02:47 | 09:44 | 6 h 57 min | founder's decision on the closed list, label by hand |
| 10:09 | 18:25 | 8 h 16 min | until 17:21 the merge of #220, then the permission #224 |
| 20:21 | 21:23 | 1 h 2 min | #221 blocked, label by hand |
| 22:15 | 22:40 | 25 min | decision on F4 to F6 |
| 23:35 | 00:01 | 26 min | approval and merge of #226 |
| 01:13 | open | | approval of the texts, then the permission for #227 | The standstill was noticed and reported by the office within a minute. Recovery from an interruption was not tested.

## Date
**Target 31 December 2026: possible, at risk.** 4 and 5 are merged. It needs 8 merged and the second drill (9) ended on 30 December, then 10 and the founder's own checks on 31 December, without a further fail. Each fail or merge that waits costs half a day to a day; 1 or 2 January is then more likely. An estimate, not a measurement.

## After the merge of #220
Agent and skill files do not describe its rules yet; #220 lists the changes. A run can be refused at `finish` because it posted no delivery first; ACE writes the needed steps into each task.

## Limits
No paid service, key, runner or credits. Runs at 02:48: 2 of 6 in 5 hours, 3 of 16 in 24 hours, 30 of 66 in 7 days. The plan's real allowance cannot be read.
