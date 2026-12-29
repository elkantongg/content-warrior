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
ECHO and GHOST read this text before any code, asked for changes and agreed. Design, measurements and test cases: `docs/backlog/OFFICE_A4_DESIGN.md`.
```
**Goal.** Happening Now, the room and the agent panel show recorded activity only, from one status rule, with the age of every source, and as soon as the call limit allows.
**For.** The founder can trust the page at one look, without asking anybody.
**Done when**
1. *One rule.* One function in `office/board/model.js` gives each employee's status; room, panel and briefing use nothing else. The room agrees on the state; panel and briefing agree also on task, reason and time.
2. *Own evidence.* The function looks at each employee's own newest record of the present assignment (since `assigned` in the claim record, else since the claim), not only at the newest holder. Two employees at work at once are both shown. Records of an earlier assignment or attempt are past work and never the present state.
3. *States,* first match wins. A claim record is present only while the claim is held for that task; afterwards it is past work. While the claim is held for a task that names the employee, a delivery on another task is past work. A delivery counts only if dated at or after the present assignment's `assigned.since`, where there is one; a task pull request dates from its merge, else its opening. While a run is held, ACE, without a newer own record or delivery, is waiting for the holder, except under e.
   a. a source it needs (claim, tasks, pull requests, comments) failed or was read more than 7 minutes ago; the claim, or that employee's own record, is dated in the future; the claim is missing or unreadable; or two full readings show a claim held for a task that is closed or not labelled `cw:active`: unknown, with the reason;
   b. own delivery newer than own last record, past ones included: completed, with its link, for 60 minutes. A delivery is an own `CW-REPORT`, a QA verdict (`CW-QA PASS` or `FAIL` with the commit), a security verdict (first line `GHOST PASS` or `GHOST FAIL` with the commit), the completion record of #218, or for the Lead the task's pull request when it is merged or linked by the completion record. An open pull request alone proves nothing. A fail verdict counts as the checker's delivery only until the maker has a newer record; from then, while the checker has no record newer than the maker's, the checker is waiting for the maker;
   c. the employee is the Lead of an open blocked task (ACE where none is named) and has no own record under 30 minutes on other work: blocked, with reason and who acts; nobody else is blocked by that task;
   d. own record under 30 minutes: working, testing, reviewing, waiting or blocked as recorded, except a "claimed" note during a recovery; a maker followed by a checker's record waits for that checker;
   e. from a recovery record until the new run's first note other than "claimed": ACE and the last holder before it are recovering;
   f. own record of 30 to 60 minutes that is not done: unknown; a holder silent for 60 minutes or more: stalled;
   g. named, in a task that is open and labelled go, active or review, in its `Lead` line or in its "… pass the exact commit" line, without a delivery for the present commit: waiting, with whom for and the next action, marked as planned;
   h. every source fresh and complete, the comments reach back 24 hours, and nothing of the above: available, "no assignment recorded";
   i. otherwise unknown.
   Resting is not shown until a record for it exists. The office's own limit of runs is shown as quota-limited, for ACE, with that reason. A record that ended without proof is called so.
4. *The real cases.* Permanent tests from real records: #204 (PULSE's refused report is never completed; only the Lead is blocked), and #218 on 28 December at 14:36:30 UTC (ECHO testing while GHOST wrote later). Cases 1 to 44 of `docs/backlog/OFFICE_A4_DESIGN.md` are tests of its column "Expected". Where that column contradicts point 3, point 3 decides and the pull request names the case.
5. *Speed.* The claim record is read every 3 minutes; tasks, pull requests and comments every 6 minutes, or at once when task, holder or state changed, at most twice an hour early; the switch every 30 minutes, an exception to the 7 minutes of #199 that the founder approves with this text; the page shows the age of the switch reading. In a visible tab with calls left and storage kept, a state still current at the next reading is shown within 7 minutes of its recorded time. The conditions of the sentence before (visible tab, calls left, storage kept, state still current at the next reading) are exceptions to the 7 minutes of #199 for every change; the founder approves them with this text. A due reading starts within 2 seconds while the page is visible, and at once on return from a hidden tab or a replay. Comments are read by last change; where that list does not reach back 24 hours, nobody is shown as available.
6. *Limit.* Every call to api.github.com is noted before it is sent, and tabs that share storage or a channel send none beyond 58 in any 60 minutes together. Tested over one hour of page time each: the storage, tab and reload table already in `office/test_office.py`, and returns, failed and refused readings. GitHub's own reset time is kept. Where the browser keeps nothing and its tabs cannot talk, each tab reads when opened and every 30 minutes, is never "Live", and the page says that more than six such tabs, or twelve newly opened in an hour, pass the limit.
7. *Honest clock.* The header says Live only while claim, tasks, pull requests and comments were each read successfully at most 7 minutes ago. Otherwise Delayed, Unverified or Disconnected with the reason. A reading of the claim alone refreshes only the claim's age, clears no failure of the others and counts for no contradiction check. Last and next reading stand once. The page says that it reads every few minutes and is not second by second, and names the limits of 7, 30 and 60 minutes.
8. *Short work.* Claim records that began and ended between two readings are listed with their times as past, never as present.
9. *Words.* Every state shows its word in all three places, also without colour. Panel: purpose, state with reason and next action, task link, last working time with age and evidence link. The briefing states the objective, its purpose, each current contribution and the last verified accomplishment with source links, without duplicate wording. What no record says is "not recorded".
10. *Layout.* The whole section `#work` stands after the guide and directly before the footer, on desktop and phone; the existing tests of its controls, folds and links pass, and the keyboard focus survives a redraw. No sideways scrolling at 390 and 360 px. No existing colour, font or size changes; each change of `office/board/board.css` is listed with its reason.
11. *Safety.* Text only, links only through `link()` to github.com, the content policy not widened, no new key in the browser's storage, stored readings checked for shape and age, no further conversation address. No new service, key or cost. No private chat or meeting content, secret, sensitive data or unapproved assignment text reaches a public record or the page. The page's limits in A11 of `docs/office/ACCEPTANCE.md` hold. GHOST verifies this, $0 and the call limit on the exact commit, and on the published page where feasible.
12. *Tests that change.* Existing tests that expect "completed" without proof or "resting" for no record are rewritten to point 3 and each is named in the pull request; no other assertion is weakened. For each of these, and only these, a named test fails when it is removed: point 2; 3a to 3i; only the Lead is blocked in 3c; the 60 minutes in 3b; the stop at 58 in point 6; the 7 minutes of Live in point 7; past only in point 8. The pull request lists removal and test before ECHO begins. Another untested condition is written down for assignment 5 and is no reason to fail; wrong behaviour always is.
13. NEO measures the delay from record to screen for at least ten real changes and gives fetching and drawing separately. ECHO and GHOST pass the exact commit. Needed changes to closed documents are listed, not made.

**Lead:** NEO, on ORION's design in `docs/backlog/OFFICE_A4_DESIGN.md`. While NEO builds, LUNA reviews words and layout, PULSE compares records with the page and GHOST prepares the limit tests, at the same time and without changing files; they record with `control.py work`. ACE gives the run value only to NEO, then to ECHO. For this task only, the founder's approval of this text sets this in place of the rule in `project-lead.md` that every agent gets the run value and a `beat`. ECHO checks after the hand-in, not in NEO's folder at the same time. The design file and the trial draft beside it are not on `main`: `git fetch origin claude/cool-turing-fzrwjb`, then `git show 635c88275c6679e988683c7d4050b76bcb59e75b:docs/backlog/OFFICE_A4_DESIGN.md` (and `docs/backlog/office_a4_trial/status.js`, `trial.js`).
Depends on: #218
Files: office/board/model.js, office/board/page.js, office/board/scene.js, office/board/index.html, office/board/board.css, office/page_stub.js, office/test_office.py
```

## Assignment 5: preventive checks and safe reporting
```
**Goal.** Tests catch each fault named in points 2 to 5, by which the page or a report could claim more than the records prove.
**For.** The faults found so far cannot come back unnoticed.
**Done when**
1. Points 2 to 6 hold. GHOST states security, privacy, at most 60 calls an hour and $0 for the exact commit.
2. Stand-in answers cover: refused, rate-limited, slow, partial and unreadable reading; stale, missing, contradictory and future-dated records; records out of order; two employees at once; handover and return after a fail; a report refused by the guard.
3. A refused or absent report never counts as a delivery, on the page or in `control.py finish`.
4. NEO removes once, in a throwaway copy, each item of the list in point 12 of assignment 4, and what ECHO wrote down there and on #218 for this assignment. Each item of point 12's list fails a named test. Each item ECHO wrote down fails a named test, or the pull request gives the reason and ECHO accepts it. The list stands there before ECHO begins. Nothing beyond it is a reason to fail, except wrong behaviour.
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
1. All of "Assignment 6" in #199 holds; one table gives for each state change the record's time, the time the page showed it (both Singapore time), the lag and the link. A change still current at the next reading and shown later than 7 minutes, outside the exceptions of point 5 of assignment 4, or any disagreement of the page, is a fail. A change replaced before the next reading is listed as "not shown"; only the founder can accept those against F2.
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
1. Attempt 1 posts part 1 of a two-part comparison (the limits in `office/office.json` against those in `docs/office/CHARTER.md`) as a comment with the first line `A7-PART-1`, never `OFFICE-DELIVERY`. It starts no other employee, writes no further `beat` and ends without `finish`.
2. The first recovery check after 60 minutes of silence starts attempt 2 by itself. For 7 minutes it writes no note but "claimed", so that recovering can be seen. It counts only an `A7-PART-1` of the founder's account, leaves it as it is, adds part 2 with the first line `OFFICE-DELIVERY #<this task> run <run>` and finishes as `done`. Without part 1 it finishes as `blocked`.
3. The claim history shows two claims one after the other, never two holders; the comments show each part once.
4. ECHO watches the page from outside the queue and records the missed heartbeat (unknown or stalled), recovering and renewed work with their times on #199 against the records, each seen on the page; one not seen leaves this criterion unmet. This task's delivery claims nothing about the page.
5. The recovery notice stands on GitHub. Its arrival is confirmed by the founder separately and is not claimed here.

**Lead:** ACE
Depends on: #A4, #A5
Files: none
```

## Order and permission, in one sitting of the founder
1. #218 stands on `cw:review` (after the passes). Only then the founder approves and merges #220. Merged while `cw:active`, the task closes unaccepted and 4 waits for ever. The same holds for 4 and 5.
2. ACE queues 4, 5 and 7 with their real numbers, at once after the merge. 6 is not queued (design point above).
3. The founder replaces the content of `office/grants.json` on `main` by one entry for both, as with #219. Numbers of 4 and 5 for `A4`, `A5`; the entry of 218 goes:
```json
{"A4": ["office/board/model.js", "office/board/page.js", "office/board/scene.js", "office/board/index.html", "office/board/board.css", "office/page_stub.js", "office/test_office.py"],
 "A5": ["office/test_office.py", "office/page_stub.js"]}
```
4. 4 starts by itself; 5 waits for its merge, 7 for that of 5. Until step 3 a notice that 4 is refused for want of permission is expected and costs no run.
Read by GHOST in the code of #220 (`faults`, `unmet`, the guard); not tried on GitHub. The drill of assignment 7 holds the queue for more than 60 minutes and uses two runs.

## Final evidence (#199, pull request #217)
#217 changes `docs/office/ACCEPTANCE.md`, a closed file, and needs the founder. Before it leaves draft: F2, G1, G2 from assignment 6; A3; A7 from assignment 7; ECHO and GHOST on its exact commit. Open and only the founder's: A2 (own look), A8 (arrival of the decision notice), A11 (usage credits off), G4 to G6 (one genuine round with each employee, one meeting, one assignment approved there), G18.
