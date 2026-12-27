# Office assignments 4 to 7, ready to queue

Prepared by ACE on 2026-12-27 (UTC) for issue #199, whose text is authoritative for every criterion. Not queued: each needs #218 merged. Nothing here is built.
Queue with `python3 office/control.py add --stream office --title T --body-file F` once pull request #220 is on `main`; `A4` to `A6` stand for the numbers of the earlier ones.

## What the page does today (read and probed on `main` `2ea5ce1`)
`office/board/model.js` was run with node on GitHub's real records, at 18:27 UTC. The published page, opened at 18:30 UTC, showed row 1 live.
| # | Observed | Where | Criterion of #199 |
|---|---|---|---|
| 1 | Anybody whose last record is under 60 minutes old shows as "completed", without proof. Seen now for NEO, ORION and GHOST on #218, which is still running | `team` | 4.3 |
| 2 | #204, last record while it ran: PULSE "completed" with "collecting queue, held tasks, PRs, cw-tests runs", although its report was refused and never posted | `team` | 4.3, replay of #204 |
| 3 | #204, after its block: all seven others show "blocked", also those who delivered | `team` | 4.3 |
| 4 | No record in the last hour gives `idle`, worded "resting"; nobody recorded rest | `team`, `brief` | 4.3 |
| 5 | A reading 14 minutes old still counts as current. The green "Live" goes out only at 15 minutes or on a failure, although a reading is due every 6 | `OLD_PAGE` in the model, `show` in `office/board/page.js` | 4.2 |
| 6 | Where the browser refuses storage and tabs cannot talk, a tab reads every 30 minutes: the 7 minutes of F2 cannot hold there | `EVERY` in `office/board/page.js` | 4.1, 4.2 |
| 7 | Coming back from a replay draws the last reading but does not ask for a new one; the next tick (15 to 20 seconds) does, if one is due | `live` in `office/board/page.js` | 4.1 |
| 8 | "Recovering" is no state of its own; the briefing says "Recovery is under way" from `stalled` and `Interrupted` | `STATES`, `CAUSE` | 4.3 |
| 9 | Work shorter than the 6 minutes between two readings is never shown as it happens: NEO's repair of #218, 18:37 to 18:42 UTC, appeared only when finished | live log of the page, 18:31 to 19:14 UTC | 4.1, 4.3 |

Call budget: 5 calls to GitHub's interface every 6 minutes are 50 an hour. At most 10 are left for a return from a hidden tab or a replay. The completion field of #218 lies in the claim record, which is already read, so it costs no call.

## Assignment 4: Happening Now shows only what the records prove
```
**Goal.** Happening Now, the room and the agent panel show recorded activity only, with the age of every source, and never old, missing or unverified activity as live.
**For.** The founder can trust the page without asking anybody.
**Done when**
1. All of "Assignment 4", points 1 to 4, in #199 hold; each has a test that fails without it.
2. "Live" is shown only while the last successful reading is at most 7 minutes old and nothing failed. The page names last successful reading, next due reading and, for each employee, time, age, task and evidence link of the latest record.
3. "Completed" needs the completion record of #218 or a delivery on GitHub that belongs to this employee and task: its own `CW-REPORT`, a `CW-QA` or `CW-SECURITY` verdict, or the task's pull request. Without it the page says that the record ended without proof.
4. A blocked task marks as blocked only whoever the record holds responsible. No record is shown as unknown, not as resting. Recovering is a state of its own.
5. The real records of #204 are a permanent test: PULSE is never shown as completed.
6. Room, panel and briefing agree on employee, task, state and last working time in every reading that a test makes.
7. A return from a hidden tab or a replay asks for a reading when one is due. At most 60 GitHub calls in any hour: one and three tabs, reload every minute, storage kept and refused.
8. Work that began and ended between two readings is named with its times as past work, never as live. Freshness and heartbeat limits stand on the page; where the browser keeps nothing, the page says that the 7 minutes do not hold.
9. ECHO and GHOST pass the exact commit. Needed changes to closed documents are listed, not made.

**Lead:** NEO, on ORION's design; LUNA checks that the approved layout is kept.
Depends on: #218
Files: office/board/model.js, office/board/page.js, office/board/scene.js, office/board/index.html, office/board/board.css, office/page_stub.js, office/test_office.py
```

## Assignment 5: preventive checks and safe reporting
```
**Goal.** Tests catch every known way in which the page or a report could claim more than the records prove.
**For.** The faults found so far cannot come back unnoticed.
**Done when**
1. All of "Assignment 5" in #199 holds.
2. Stand-in answers cover: refused, rate-limited, slow, partial and unreadable reading; stale, missing and future-dated records; records out of order; a report refused by the guard.
3. A refused or absent report never counts as a delivery, on the page or in `control.py finish`.
4. For each new test ECHO names the removed rule that makes it fail.
5. The four repeated causes of #215 each have a check here or a stated reason why none is possible in these files.
6. The guard is unchanged. A defect found in other files is reported, and the task finishes as `blocked` if it breaks a criterion.
7. ECHO and GHOST pass the exact commit.

**Lead:** NEO
Depends on: #218, #A4
Files: office/test_office.py, office/page_stub.js
```

## Assignment 6: the published page against GitHub's records
```
**Goal.** ECHO compares the published page with GitHub's records from before a real assignment starts until after it ends.
**For.** F2, G1 and G2 rest on observation, not on simulation.
**Done when**
1. All of "Assignment 6" in #199 holds; one table gives for each state change the record's time, the time the page showed it (both Singapore time), the lag and the link.
2. All eight employees are compared in room, panel and briefing at claim, work, review, end and next objective or idle.
3. Live observations, controlled stand-ins and unknowns stand in separate columns.
4. If the page cannot be opened, the result is `not verified` with the refusal, and F2, G1 and G2 stay open.

**Lead:** ECHO
Depends on: #A4, #A5
Files: none
```
**Design point.** One task at a time means that a queued observer holds the claim and cannot watch another task begin. So ECHO observes from a cloud conversation outside the queue, recorded with `control.py work`, while the task of assignment 7 runs. #199 is the place of its report; this text is queued only if the founder prefers a task.
**Access.** The cloud environment refused `elkantongg.github.io` until the host was allowed on 2026-12-27 at 18:29 UTC; the published page then opened from this conversation. That ECHO's own session reaches it is to be checked first.

## Assignment 7: interruption and recovery
```
**Goal.** One run is interrupted in the middle of real work; recovery takes the work up again without a second holder and without doing anything twice.
**For.** A7 so far shows restart and block only, not half-finished work carried on.
**Done when**
1. Attempt 1 posts part 1 of a two-part comparison (the limits in `office/office.json` against those in `docs/office/CHARTER.md`) as a comment and stops on purpose without a hand-off.
2. After the unchanged limit of 60 minutes recovery starts attempt 2 by itself. It finds part 1, leaves it as it is, adds part 2 and finishes.
3. The claim history shows two claims one after the other, never two holders; the comments show each part once.
4. All of "Assignment 7" in #199 holds: missed heartbeat, stalled, recovering and renewed work are seen on the page with their times.
5. The recovery notice stands on GitHub. Its arrival is confirmed by the founder separately and is not claimed here.

**Lead:** ACE
Depends on: #A4, #A5
Files: none
```

## Permissions the founder gives on `main`
`office/grants.json` cannot be opened by any grant, so only the founder changes it, as with #219. Entries must equal the closed files of the `Files:` line exactly.
| Assignment | Entry |
|---|---|
| 4 | the seven files of its `Files:` line |
| 5 | `office/test_office.py`, `office/page_stub.js` |
| 6, 7 | none |

## Final evidence (#199, pull request #217)
#217 changes `docs/office/ACCEPTANCE.md`, a closed file, and needs the founder. Before it leaves draft: F2, G1, G2 from assignment 6; A3; A7 from assignment 7; ECHO and GHOST on its exact commit. Open and only the founder's: A2 (own look), A8 (arrival of the decision notice), A11 (usage credits off), G4 to G6 (one genuine round with each employee, one meeting, one assignment approved there), G18.
