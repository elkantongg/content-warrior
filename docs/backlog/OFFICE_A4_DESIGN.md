# Design and evidence for office assignment 4

Prepared on 2026-12-28 for issue #199 by ORION, LUNA, PULSE, ECHO and GHOST, each in an own run at the same time; joined by ACE. Preparation only: nothing is built, no verdict on a commit. Times in UTC. The task text in `docs/backlog/OFFICE_ASSIGNMENTS_4_7.md` decides where the two differ.

## Why the page was wrong
| Founder's observation, 28 December | Cause | Certainty |
|---|---|---|
| NEO working, all shown resting | The page reads every 6 minutes; NEO's first record was written at 14:04:20, a reading just before shows rest until the next one. "Resting" is also printed for "no record" | probable |
| ECHO testing, panel resting with an old time | `team` in `office/board/model.js` accepts only the newest holder of the claim. Reproduced from real records: at 14:36:30 ECHO, testing for 3 minutes, shows as "completed" because GHOST wrote later | reproduced |
| Reviewers who wait shown resting | No rule for a planned part; own silences of NEO 22.8 and 13.6 minutes, GHOST 23.9 and 11.7 | shown |
| Earlier work mixed with present work | Records are matched by name and task, not by assignment; #218 had four runs | shown in the code |
A further cause, not proven for that day: comments are read by creation, newest 100. A renewed work record keeps its old place and can fall out of the list.

ECHO ran 44 constructed cases against the present `office/board/model.js`: 23 fail.

## How fast it can be
| Way | Finding |
|---|---|
| Push to a static page | Not possible without a receiver, a key or a service |
| Unchanged answers free of charge | Shown with a login only; without one not measurable here, so every call counts |
| GitHub's event feed | Rejected: at 16:26 the newest claim change listed was of 14:07 |
| Raw files | Kept for 5 minutes by GitHub; the claim has no file |
| Publishing by workflow | 20 to 50 seconds for each run; changes of the claim cannot start it; needs protected files |
| **Uneven reading** | **Chosen:** claim every 3 minutes, tasks, pull requests and comments every 6 or at once after a change, switch every 30. Simulated worst hour 55 of 60 calls |

Expected delay of an employee's record: typical 90 seconds, at most 3 minutes, plus request and drawing (not measured). GitHub showed a new record within 2 seconds in one sample. Today: up to 6 minutes. This is not real time and must not be called so. The limit belongs to the internet address: two devices at one address share it.

Measured on the published page, 27 December 18:32 to 18:49: 11 changes of the claim; 4 shown as they were, after 25, 51, 64 and 285 seconds; 7 never shown, because newer ones had followed.
Of 154 recorded stages since 24 December 129 lasted under 6 minutes, the median 1.6. No reading within 60 calls can show each of them live; they are listed as past work.

## Cases for the tests (ECHO)
`q(X,n)`: claim record by X, n minutes old, on a task with Lead NEO that ECHO and GHOST must pass. `w(X,state,n)`: work record beside the queue.
| # | Records | Expected |
|---|---|---|
| 1 | w(NEO,working,5) | NEO working |
| 2, 3 | q(NEO,35); w(NEO,working,40) with an open pull request | NEO unknown |
| 4 | 100 newer comments hide NEO's record | NEO unknown, and nobody available |
| 5, 6 | w(ECHO,testing,3); the same with a claim record of 300 minutes | ECHO testing, time 3 |
| 7 | q(ECHO,3,testing), older "done" | ECHO testing |
| 8 | w(ECHO,testing,31) | ECHO unknown |
| 9, 10 | q(NEO,5,building); q(ACE,4) with a pull request | ECHO and GHOST waiting |
| 11 | ECHO's pass posted | ECHO completed, GHOST waiting |
| 12 | office pull request, w(ECHO,waiting "for NEO") | ECHO waiting |
| 13 | fail in attempt 1, NEO builds in attempt 2 | NEO working, ECHO waiting |
| 14 | old "done" on another task, q(NEO) | NEO working, this task only |
| 15 | completion of another task, then q(ACE) | NEO waiting |
| 16–18 | stage building, testing, checking | working, testing, reviewing; ACE waiting |
| 19, 20 | claim free, nothing, 5 minutes or 25 hours | available, never resting |
| 21, 22 | completion record by NEO; own `CW-REPORT` by PULSE | completed with proof |
| 23 | w(ECHO,done), no verdict | available, ended without proof |
| 24 | blocked task that several had held | only the Lead blocked |
| 25 | restarted by recovery, not taken up | recovering |
| 26, 27 | q(NEO,61); q(NEO,45) | stalled; unknown |
| 28, 29 | handover NEO to ECHO; ECHO's fail, back to NEO | ECHO reviewing, NEO waiting; NEO working, ECHO waiting |
| 30 | q(NEO) and w(GHOST) on another matter | both at work |
| 31, 32 | reading 8 minutes old; no claim record | all unknown |
| 33 | claim on a closed task in two readings | unknown |
| 34 | w(done) against a newer q of the same person | NEO waiting, marked planned |
| 35–37 | claim, work record or comment dated in the future | unknown; not completed |
| 38 | "done" of 2 minutes listed before "working" of 9 | available |
| 39, 40 | #204 with PULSE's refused report | PULSE and ECHO neither completed by it nor blocked; NOVA completed; NEO blocked |
| 41–43 | failed or refused reading; unreadable newest record | all unknown |
| 44 | reading works again | NEO working |
| 45–50 | hidden tab; replay; three tabs with reloads; storage refused; panel; Work History last | on the page, by browser test |

## Trial of the rules, 29 December
Before any build NEO wrote point 3 of the task as one function (81 lines, `docs/backlog/office_a4_trial/status.js`) and ran the 44 cases on it: first 43, after a correction of the text 44 of 44. A draft on constructed records, not the page and not a verified result. For the build: `slim` in `office/board/model.js` must keep the task's Lead and checkers, the change time of comments, a read time and failure for each source, and comments that begin with `GHOST PASS` or `GHOST FAIL`.

## What the present records cannot prove
Rest; who reviews (read from the task's text instead); the exact moment of a handover; the next action where nobody wrote it; the plan's real allowance; work that nobody recorded. New record fields would need `office/control.py` and are not part of assignment 4.

## Parallel work
**Shown tonight.** Work records on #199, by GitHub's own times: ECHO 16:18:57 to 16:20:49, GHOST 16:18:57 to 16:20:02, LUNA 16:18:58 to 16:19:32, ORION 16:18:58 to 16:30:04, while NEO held #218 in another cloud run from 16:12:17. Five separate runs with five different results, joined above. PULSE ran beside them but wrote no work record, so its time is not proven by GitHub.
**Allowed today, no change needed.** One task at a time; inside it, or in preparation, those who change no files work beside NEO: they get no run value and record with `control.py work`. Assignment 4 asks for this.
**Not possible today.** NEO and ECHO in one folder at once: ECHO's checkout takes NEO's branch away and the guard refuses the push. Two employees writing the claim at once: the second can take the refusal for a lost claim (read from the code, not reproduced).
**Smallest change, for the founder, later.** `.claude/agents/project-lead.md`: only one employee at a time writes the claim, the others record beside it. Risk: records beside the claim do not keep it alive. Two tasks at once would need a claim, recovery and merge check for each: not proposed.

## Idle time since 27 December 18:00
| From | To | Length | Cause |
|---|---|---|---|
| 27 Dec 18:48 | 28 Dec 04:19 | 9 h 31 min | #218 waited for the founder's decision |
| 28 Dec 05:45 | 14:03 | 8 h 18 min | #218 blocked; new criterion approved, label by hand |
| 28 Dec 14:53 | 16:11 | 1 h 18 min | #218 blocked; label by hand |
