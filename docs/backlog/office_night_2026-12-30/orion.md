# ORION: recovery, handoff, continuity, concurrency (read-only, #199)
Base: `main` 0f5d55a, claim history to f9dba98 (410 records, 18 claims, 27 Dec 19:20 to 30 Dec 01:13). Times SGT. `control.py` = `office/control.py`.
Links: claim history https://github.com/elkantongg/content-warrior/commits/claude/cw-lock ; drill https://github.com/elkantongg/content-warrior/issues/223

## Verdicts
| Criterion | Verdict | In one line |
|---|---|---|
| A5 | pass | #209, #210, #211 went queue to `main` with ACE, NEO, ECHO in the claim history and no founder step on them |
| A7 | pass, narrow | Restart after 61 min 43 s, one holder at a time; block after the second stop is from #183 (24 Dec). Unverified: a cut in half-pushed code, and a silent run that is still alive |
| A13 | pass on old proof | #193 (computer off), #154 to #155 (asleep). Nothing since 27 Dec records whether the computer was off: not re-verified |
| F5 | pass | Second row, #209 to #211. First row (#203 to #205) failed and counts |
| F6 | **fail** | The notice of 29 Dec 18:26 names a wrong cause (point 4). Earlier part (12 h 10 min explained, empty queue told) holds |

ECHO's own fail of assignment 7 (page did not show renewed work, https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221) stands; it concerns the page, not the A7 row.

## 1. Recovery and duplicates
Drill #223: claimed 00:01:34, part 1 posted 00:01:57, silent, freed 01:03:17, claimed again 01:03:39, delivered 01:12:49, free 01:13:00. Part 1 and part 2 once each. The stop was scripted, and nothing was in a branch.
- **Two holders of the claim: impossible** while nobody force-pushes the claim branch. Each change is a commit on the tip it read; GitHub refuses the later one (`control.py:676-684`; test `test_race_has_one_winner_and_a_lost_claim_cannot_write`). `office/ruleset.json` protects only `main`, not the claim branch.
- **Two runs executing: only unlikely.** After 60 silent minutes the claim is given away without knowing that the old run is dead (`plan_watch`, 219-229). The old run cannot `beat` or `finish` (`mine`, 956), but nothing stops it from pushing to `claude/cw-task-N` (a push onto a moved branch is refused by git, not by the claim) or commenting. Longest silence of a live run so far: 20 min, a margin of 40.
- **Two deliveries: only unlikely.** `cmd_finish` (1169) posts `CW-RESULT`, then moves the label, then frees the claim. A cut after the comment leaves `cw:active` and a held claim; recovery starts the task again although its result is posted. Shown with `plan_watch` on made-up data: `restart`.
- **Notices were doubled in fact:** `CW-RESUME` twice in the same second on #203, 27 Dec 19:21:17 (comments 8119086524, 8119086606). `cw-notice` and `cw-watch` both look first and then write. Harmless.
- **A task can be lost without a word.** `move` (687) deletes the old state label and adds the new one in a second call. If that call fails, the task has no state label: with a free claim `plan_watch` answers "the queue is empty" and `standstill` would tell the founder "no task is queued" (both shown on made-up data). Never seen in the records.
- Time to detect: 60 min plus the wait for the next check, about 30 by `cw-timer`, so 60 to 91 min. If the timer chain broke, only GitHub's schedule remains: set to 30 min, it ran 11 times in three days, longest gap 7 h 50 min (29 Dec 02:53 UTC to 10:43 UTC).

## 2. Handoff between employees
- 105 changes of the named worker inside runs; the record before the change was 16 s old at the median, longest 20 min (GHOST to NEO, #221). That is the age of the last record, not a waiting time.
- QA can send work back and the run carries on: #209 failed `be25cdb`, passed `af1bf54`, merged, without the founder.
- Attempt 1 to attempt 2: works by the branch, the comments and the assignment kept in the claim (`cmd_claim`, 915). Shown for a comment, not for code.
- Limit: every employee writes through one account, and none of the 410 records names a different recorder. The history proves the order, not who really worked.

## 3. Start of the next task since 27 December (18 claims)
| Kind | Claims | Time to the claim |
|---|---|---|
| Next task was queued and eligible | #204, #205, #210, #211, #216 | 21, 22, 24, 21, 22 s after the finish |
| Waited for a merge by the founder | #221, #222, #223 | 44, 64, 55 s after the merge |
| Queue was empty until the founder's account queued a task | #203, #209, #215, #218 (5 times), #221 (second) | 36 to 50 s after the label |
| Recovery | #223 (second) | 22 s after the claim was freed |
- Gaps between a finish and the next claim, long ones: 0 h 41, 3 h 43, 0 h 31, 9 h 31, 8 h 18, 1 h 18, 6 h 58, 8 h 16, 1 h 02, 0 h 25, 0 h 26. Each ended by a label or merge of the founder's account.
- A run held the claim 12.6 of 53.9 hours (23 %), 1 h 02 of it the silent part of the drill.
- F5: #210 was claimed 2 s and #211 4 s **before** the merge of the task before it: the hand-off starts the next one, not the merge. Well inside 10 min. The founder merged #206 (first row) at 20:35:39 while #209 ran; it started nothing of this row.
- The start is made by plain GitHub jobs or the finishing run (`start_next`, 809); the claim answers after 17 to 32 s.

## 4. A start that is refused, late or unanswered
| Case | What is told | After | Seen live |
|---|---|---|---|
| Refused (permission, dependency, form) | `CW-REFUSED` on the task, mentions the founder, once per reason, never repeated | 15 to 27 s | #221, #222, #223, #227 |
| GitHub unreadable | `CW-UNREAD` on the task | 60 min | no |
| No run answers | Called again; from the third call a comment names allowance or scheduled task as possible | code says "an hour"; with checks 30 min apart the calls fall at about 31 and 92 min, so **told after about 92 min** (calculated) | no: unverified |
| Empty queue, runs used, too many reviews | `CW-IDLE`, once per pause and cause | 27 to 59 s in seven cases; 6 and 26 min in two (#218) | empty only |
| Every queued task is refused | Only the first `CW-REFUSED`; no later standstill notice (`tell_standstill`, 1239) | - | now: #227 since 01:50 |
**F6 fail:** #221 was queued 17:21:55 and refused 17:22:15 for a missing permission; the permission was merged 18:25:32 and the run began 18:26:16. The notice says "1 h 4 min queued but not started: **a late check**" (https://github.com/elkantongg/content-warrior/issues/221#issuecomment-8182406990). `causes` (339-354) knows no refusal and falls back to those words. No check was late.
Smallest repair: `causes` reads the `CW-REFUSED` comment of the task and names it; one test. Files: `office/control.py`, `office/test_office.py`. No stored data changes; needs the founder's file permission.

## 5. "One task at a time"
- It limits the **queue**: one claim, so one task with one run (`plan_claim`, 205). It does not limit agents inside a run, reviews outside the queue, GitHub jobs or the founder's own sessions.
- At the same time in fact: on 29 Dec, while #218 ran, 00:18 to 00:30 (ORION, LUNA, ECHO, GHOST recorded on #199) and 10:01 to 10:04 (NEO, ECHO, GHOST on #199); 29 Dec 18:26 LUNA, PULSE and GHOST on #221 within one minute; inside #218 ECHO and GHOST side by side (28 Dec 22:31 to 22:53, 29 Dec 10:03 to 10:09); tonight from 02:20 seven of the eight, with no queue task running. These are the workers' own statements with GitHub's time.
- Never at the same time: two queue tasks. Nothing here proves that two would be safe.
- **Proposal only (founder decision: changes architecture, the stored claim record and `limits`).** A second claim branch `claude/cw-lock-2` with the same code, chosen by lane; a task goes to lane 2 only if its `Files:` share nothing with the running one; runs are counted over both lanes; the merge gate stays single. Touches `control.py`, `office.json`, `cw-watch.yml`, `board/model.js`, `page.js`, tests. Risk: `start_next`, `recover` and the page each assume one holder, and the allowance goes about twice as fast.
- Recommendation: not now. The time lost was an empty queue and waiting for merges, which a second lane does not shorten (same finding as `docs/backlog/PRODUCT.md:54`).

## 6. Claims of continuous operation the records do not support
1. "Works around the clock": 23 % of the time; 11 long gaps, each ended by the founder's account.
2. "Refills its queue": every queue label that ended an empty queue came from the founder's account. GitHub cannot tell the founder from a session using it.
3. "Checked every 30 minutes": only while work is under way; otherwise hours apart.
4. "Resumes when the allowance returns": coded, never seen. The daily run is not in the repository; no claim since 27 Dec came from it.
5. "Dependable": one row of three small tasks met F5, one failed. The larger tasks (#218, #221) needed 5 and 2 claims, each requeued through the founder's account.
6. "Recovered without duplicates" as a guarantee: true for the drill, not for every cut (point 1).

## Repairs, in order (all office code, each needs the founder's file permission)
1. Watch reports or requeues an open `cw:task` without a state label. 2. `causes` names a refusal. 3. Before a restart, look for a `CW-RESULT` of this assignment (`handed_off`, 909, already reads it) and free the claim instead of starting again.
Not verified: the cloud routine's settings, the real allowance, arrival of messages on the founder's phone, live branch rules.
