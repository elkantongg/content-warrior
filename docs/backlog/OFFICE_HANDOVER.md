# Office handover, morning of 29 December 2026

Kept by ACE for the founder. Written 02:55 Singapore time (18:55 UTC, 28 December). Authoritative: issue #199, `docs/office/ACCEPTANCE.md`.

## Where it stands
| Item | State | Proof |
|---|---|---|
| #218 assignment validation, completion record (pull request #220) | **Blocked, not merged.** Newest commit `b4f90938b1390b2b417b3b0d51633be20b28c0e8`: GHOST passed as the hand-off records it, ECHO failed it, office tests 223 of 223, `cw-tests` success | comments on #218 and #220 |
| Happening Now (assignment 4) | **Not built.** Design, measurements, 50 test cases and the task text are ready; ECHO and GHOST agreed to the text (ECHO's last wording is in as given) | `docs/backlog/OFFICE_A4_DESIGN.md`, `docs/backlog/OFFICE_ASSIGNMENTS_4_7.md` |
| Preventive QA (5), published page (6), recovery drill (7) | Not started, texts ready | same |
| Final acceptance #199, pull request #217 | Draft, waits for 4 to 7 | #217 |
| #163 to #166 | On hold | their labels |

## #218: what happened in the night
| Commit | GHOST | ECHO |
|---|---|---|
| `57d2344` (evening) | pass | fail: one guard untested |
| `1aa2872` | no verdict comment found | fail: six conditions untested, 226 of 242 deliberate faults caught |
| `b4f9093` | pass | fail: two conditions untested, 386 of 395 caught, 8 of the other 9 harmless; one more found by hand |
Earlier fails, kept: `7d5eeed`, `d919b8f`, `081b0a2`, `6c9f0ab`. Since `57d2344` `office/control.py` has not changed by one byte, and none of these three checks found wrong behaviour in it. Only tests were added.

The two open gaps: a task with two merged pull requests (the latest must count), and a Done when that holds only a blank ticked box.

**Why it does not end:** ACE's instruction for these runs asked that *every* condition of six functions be held by a test. Each check searches more deeply and finds another. ACE wrote that; it was too open.

## Decision for the founder
**Recommended: one last run with a closed list.** Item 2 of the run instructions is replaced by: "Add tests for the two gaps ECHO named on `b4f9093`, and for `*`, `+` and indented items. ECHO checks these tests, all criteria of #218 and that `office/control.py` is unchanged. A further untested condition without wrong behaviour is written down for assignment 5, not a reason to fail." This lowers a criterion after a result was seen, so only the founder can allow it. The criteria of #218 itself, all fails and the new verdicts of ECHO and GHOST stay.
Alternative: queue it with the old instruction. Stricter, with a real chance of another fail.
Merging `b4f9093` as it is does not work: the gate refuses a commit that ECHO failed.

## Founder's steps, in order
1. Closed list approved by the founder on 29 December and posted on #218. On github.com: take `cw:blocked` off #218 and add `cw:queued`.
2. After both passes: approve and merge #220 in the words that `cw-gate` shows.
3. ACE queues 4 to 7 and gives **one** entry for `office/grants.json` that opens the files of 4 and 5 together. Merge it; 4 then starts by itself.
4. With the text of assignment 4, agree to two exceptions: the office switch is read every 30 minutes, not every 7; only NEO, then ECHO, write the claim during parallel work.
5. Merge 4, then 5, when each has passed. Later, only the founder: own look at the page (A2), arrival of the decision notice (A8), usage credits off (A11), one real round with each employee, a meeting and an assignment approved there (G4 to G6), the look against the pictures (G18).

## Dashboard: what is known
Expected delay of an employee's record after assignment 4: typically 90 seconds, at most 3 minutes, plus request and drawing (not measured). Today up to 6 minutes. Measured on the published page on 27 December: 4 of 11 changes shown, after 25 to 285 seconds; 7 never, because newer ones followed. True real time is not possible on a free static page.

## Parallel work
Shown by GitHub's own times: on 28 December from 16:18:57 UTC ECHO, GHOST, LUNA and ORION worked at once on #199 with four different results, while NEO held #218. In the run of #218 ECHO and GHOST checked the same commit at once (16:49 to 16:59, 18:10 to 18:13 UTC). PULSE's run beside them left no record on GitHub.
Limits: one task at a time; NEO and ECHO cannot share a folder. Smallest further change: `docs/backlog/OFFICE_A4_DESIGN.md`.

## Idle time (Singapore time)
| From | To | Length | Cause |
|---|---|---|---|
| 28 Dec 02:48 | 12:19 | 9 h 31 min | founder's decision on #218 |
| 13:45 | 22:03 | 8 h 18 min | #218 blocked, label by hand |
| 22:53 | 29 Dec 00:11 | 1 h 18 min | #218 blocked, label by hand |
| 29 Dec 02:47 | open | | #218 blocked, decision above |
No independent work is left: 4 to 7 wait for the merge of #220 and use closed files. The standstill was noticed and reported by the office within a minute. Recovery from an interruption was not tested.

## Date
**Target 31 December 2026: possible, at risk.** It needs #220 merged on 29 December, 4 on 30 December, and 5 to 7 on 31 December, without a further fail. Each fail or merge that waits costs half a day to a day; 1 or 2 January is then more likely. An estimate, not a measurement.

## After the merge of #220
Agent and skill files do not describe its rules yet; #220 lists the changes. A run can be refused at `finish` because it posted no delivery first; ACE writes the needed steps into each task.

## Limits
No paid service, key, runner or credits. Runs at 02:48: 2 of 6 in 5 hours, 3 of 16 in 24 hours, 30 of 66 in 7 days. The plan's real allowance cannot be read.
