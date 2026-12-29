# Office assignments 8 to 10: from ECHO's fails to the final evidence

Prepared by ACE on 30 December 2026 (Singapore time) for issue #199. The founder approved the texts on 30 December; 8 is #227. No criterion of #199 or `docs/office/ACCEPTANCE.md` is changed.
Reason: ECHO's comparison of the published page with GitHub's records ([#199](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221)): assignment 6 and G2 fail, F2 and G1 open, assignment 7 meets points 1 to 3 and fails point 4. ECHO and GHOST read the texts below before any code; their changes are in them.

| Found | Where | Goes to |
|---|---|---|
| D1: "About to start #223" for 24 minutes, while #223 waited for the merge of #222 | `office()` in `office/board/model.js` | 8, point 1 |
| D2: with an empty queue the page says only that nobody is recorded on #217 | `beside()` there | 8, point 2 |
| D3: "This happens during long tests" where no record names a test | `office()` | 8, point 3 |
| Stored values stop the page or make it wait up to 6 minutes (F4 to F6 of #225, F1 and F2 of #226, the founder's screen of 29 December, 22:53) | `office/board/page.js` | 8, point 4 |
| While eight people recorded work outside the queue, the page named no objective, and two rows had no link (LUNA, 30 December, 02:21; added to #227 by ACE under the founder's mandate of 30 December, before any code) | `brief()` in `office/board/model.js` | 8, point 2 |
| "Nothing needs you" while GitHub had asked the founder for a permission (G8, ECHO, 30 December, 02:26; added like the row above) | `attention()` in `office/board/model.js` | 8, point 1 |
| "Unknown" one letter under the other | `office/board/board.css` | 8, point 5 |
| Renewed work lasted 92 seconds and fell between two readings; only ACE was seen at work; the log began after the task was queued | the drill's design, not the page | 9 |

## Assignment 8: Happening Now gives the true reason and recovers from what the browser kept
```
**Goal.** With nothing under way Happening Now names the recorded reason, and nothing the browser kept can stop the page.
**For.** G2 failed on the published page, and the founder saw the page wait without need.
**Done when**
1. *Queue.* With no claim held, none starting and no limit reached, banner, objective and briefing say "about to start" only of a queued task that has one readable `Depends on:` line, no refusal (`CW-REFUSED`) newer than its last change, and only finished dependencies. Finished as `waits_for` reads it: closed, no open task pull request, and `cw:done` with its latest pull request merged (or `Files: none`), or `cw:review` with it merged (who merged is not read). Order: `cw:first`, then number. If none can start, they say that the first waits, for which task, and whether that one waits for the founder, is blocked, or is not finished. What was not read is said to be not known. A refusal for a missing permission (`CW-REFUSED` with `grant`) stands under "Needs your attention", with the task and the files to open, until the task has started or the refusal is out of date.
2. *Empty queue.* They say that nothing is queued, how many tasks are on hold and which decisions wait for the founder. An office pull request that is open without a record of work follows as second fact, is not the objective, and the state stays unknown (F11). With nobody holding the claim, work recorded outside the queue in the last 30 minutes is the present objective, also while a queued task waits: the newest such record whose issue or pull request was read, else "Office work on #N"; the queue's reason follows as second fact. Each such row links to its issue or pull request, else to the record itself.
3. *Silence.* The text for a holder silent for 30 to 60 minutes gives no cause that no record names.
4. *Stored values.* If checking, drawing or reading with anything kept under the page's keys throws, or a kept time or list has a form the page does not write, the page discards it from storage, memory and history entry, keeping the noted calls (counted as used up if unreadable) and GitHub's hold. It reads as soon as both allow: one tab at a time, at most once per opening, without reloading itself, never beyond 58 calls an hour. A failed GitHub call discards nothing. "Live" never stands without a drawn reading.
5. *Layout.* A single "Unknown" in `#parts` stands on one line at 1440 and 360 px.
6. *Tests.* Each sentence of points 1 to 4 has a named test that fails without it; for point 4 with the values named in F4 to F6 of #225 and GHOST's findings 1 and 2 on #226, and with a reading stored by the page of `7ee6fd1` 60 seconds before, also a non-number `attempt.full`, two tabs and reloads; `Proof.KNOWN` is emptied. No existing assertion is weakened. In `cw-tests` the job `plan` stays under 240 seconds.
7. The one status rule of #221, the layout, the timing and the call limit are otherwise unchanged; no new key in the browser's storage, service or cost. ECHO and GHOST pass the exact commit. Beyond points 1 to 7 only wrong behaviour that this change brings in is a reason to fail; other finds are reported.

**Lead:** NEO
Depends on: none
Files: office/board/model.js, office/board/page.js, office/board/board.css, office/page_stub.js, office/test_office.py
```

## Assignment 9: second drill, with real work long enough to be seen
```
**Goal.** After an interruption the team takes up real work again, and the published page can be compared with it from before the start until after the end.
**For.** Point 4 of the first drill and F2 were not met: renewed work lasted 92 seconds, and only one employee was seen at work.
**Done when**
1. Attempt 1 posts the list of all criteria A, F and G of `docs/office/ACCEPTANCE.md` that are not recorded as met on `main` or in #217, as a comment with the first line `A9-PART-1`, never `OFFICE-DELIVERY`. It starts no other employee, writes no further `beat` and ends without `finish`.
2. The first recovery check after 60 minutes of silence starts attempt 2 by itself. For 7 minutes it writes no note but "claimed". It counts only an `A9-PART-1` of the founder's account and leaves it as it is. Without part 1 it finishes as `blocked`.
3. Attempt 2 gives each criterion of the list a result (met, not met, open, only the founder's) with a link to its proof: NEO collects, then ECHO checks every link, then GHOST checks A11, F9, G12 and G13. Each works in one stretch without handing over, and posts an own report with the first line `CW-REPORT <name>`. Whoever works for more than 7 minutes writes a `beat` at the start one after 7 minutes, and then at least every 30 minutes. Comment text is written to a file with Write and posted from that file. Nobody waits only to be seen; if NEO or ECHO holds the claim for less than 4 minutes in one stretch, the result says so, and F2 and point 4 of assignment 7 stay open.
4. ACE joins the three to one comment with the first line `OFFICE-DELIVERY #<this task> run <run>` and finishes as `done`. No commit, no pull request. What is not proved stands as open.
5. The claim history shows two claims one after the other, never two holders; the comments show each part once.
6. ACE adds this task only after ECHO's record on #199 says that it is watching. ECHO watches until 60 minutes after this task's result, at the latest for 5 hours, leaves own `work` records meanwhile (G1), and reports by assignments 6 and 7 as written. This task's delivery claims nothing about the page.

**Lead:** ACE
Depends on: #A8
Files: none
```

## Assignment 10: the final evidence
```
**Goal.** `docs/office/ACCEPTANCE.md` holds the whole evidence, with every fail, so that the founder can accept or refuse.
**For.** Content Warrior's development starts again only after the founder's acceptance.
**Done when**
1. The evidence section contains the text of pull request #217 on that file, the results of #218, #221, #222, #223, assignments 8 and 9 with exact commits and verdicts, and ECHO's two comparisons of the published page. The criteria above it are unchanged, word for word.
2. Each criterion A, F and G has one line: met, not met, open or only the founder's, with its link. Live observation, stand-in test, repository record and unknown are told apart. Lags are given with their number and longest value.
3. Every fail on #199, #218, #221, #222, #223, assignments 8 and 9 and their pull requests stays, with the three findings the founder accepted on #225 and the changed criterion of #218.
4. What only the founder can confirm (A2, A8, A11, G4 to G6, G18) stands in one short list with the step for each.
5. ECHO checks every line against its link, GHOST checks privacy and cost; both pass the exact commit.

**Lead:** NEO
Depends on: #A9
Files: docs/office/ACCEPTANCE.md
```
#217 also changes one line of ACE's skill, which no grant can open; it is not part of the evidence. After 10 the founder closes #217 or merges that line by itself.

## Permission
Two small merges of `office/grants.json`: one for 8 now, one for 10 when 9 runs. One for both is not possible: a permission needs the task's number, 10 must name 9, and 9 may be queued only once the repaired page is published and watched (F2: open from before the task is queued). 9 needs no permission and ends without the founder. 8 and 10 each need the founder's approval and merge.
Time, from earlier runs, without a fail: 8 about an hour, 9 about 1 h 45, 10 about an hour, and the founder's merges between them.
