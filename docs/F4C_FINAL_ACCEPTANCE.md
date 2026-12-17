# F4-C consolidated acceptance: two corrections and one regression

**Cases fixed before code (session 72, 2026-12-17).** C.3 is accepted for offline functional development at `09fd482` (targeted 468/468, 57 files). Synthetic data only. No founder data, Resolve, render, model, network, download or Q2 access.
A case fails if any part of it fails. Failed runs are kept. Nothing is rerun to get a pass.

## Found by reading, to be reproduced first
1. **Pinned revision (N2) against Production (Y6).** A link names one revision, but `cw/moodlinks.py` answers `production.revision` with the board's latest approved revision whenever there is one. Approving another revision therefore changes
   what Production and the overview name for a shot, without any act on the link. The dialog for taking content offers that same substituted revision as "linked here".
2. **Runners.** `run_targeted.py` sends at most two interrupts and then waits without end; it has no time limit, never looks for Resolve or Ollama while a file runs (its text says it does), keeps only the number of readings, and signals
   what is left once without checking. `run_regression.py` repeats interrupts without end and ends nothing below its child. In both, an error in the monitor itself, or its death, leaves the test process running.

## Rules
| # | Rule |
|---|---|
| **R1** | The revision a link names is the only one shown as what informs the target. The board's latest approved revision is separate information, always labelled as not linked. Replaces "Production reads the approved one" (`docs/F4C_ARCHITECTURE.md` §12.5) and the wording of Y6 |
| **R2** | It changes only by an explicit act: renewing the link to a named revision, or taking content from a named revision into a draft. Approving, withdrawing an approval or saving a board never does it |
| **R3** | Old link rows stay as they were, withdrawn, with the reason. Approved plans, directions and messages are not touched |
| **R4** | A runner ends only processes it started: its child by its handle, and processes below it, each by exact process id with the start time checked immediately before. Never by name. Resolve, its script host and Ollama are never signalled |
| **R5** | Every ending has a fixed longest time. What could not be ended or checked is named, and then nothing further starts |
| **R6** | If the monitor fails, hangs or dies, the test process still ends. A lost monitor is a stop, never a pass |

## Cases: revision authority
| # | Pass when |
|---|---|
| **A1** | Link at revision 1, revision 2 approved: link answer, Production and overview name revision 1 as linked and say it is not approved; revision 2 is named apart as latest approved and not linked. The link row is byte-identical before and after the approval |
| **A2** | The linked revision is described correctly when it is: the approved one; approved earlier and replaced; approved and then withdrawn; never approved; approved while the board was edited since |
| **A3** | Taking content: the linked revision is offered as linked; the latest approved one is a separate choice that says it is not linked; the server stores content of exactly the revision named |
| **A4** | One click renews to the latest approved revision, also when the board's current revision is another one. The old row stays, withdrawn, with the reason; Production then names the new one. A read-only place offers no such control |
| **A5** | Renewal, approval and withdrawal change no plan, direction, message or earlier link content; a conversation still opens the revision it named |
| **A6** | Reading Production and overview writes nothing |

## Cases: runners
Made-up test programs only. "Ended" is checked in a fresh process list.
| # | Pass when |
|---|---|
| **T1** | A child that ignores interrupts ends within the fixed time, in both runners |
| **T2** | The same for one that also ignores a termination request, and for a suspended one |
| **T3** | Processes below the child are ended and checked: ignoring requests, left behind by their parent, in their own group. What is left after a normal end is also ended, and named in the record |
| **T4** | Not signalled: an unrelated process with the same program and arguments; a recorded process id that now belongs to a process with another start time; anything named like Resolve, its script host or Ollama |
| **T5** | Each of these stops the run, ends the child and is recorded: a reading that raises, a reading that never returns, a process list that fails, a record that cannot be written |
| **T6** | The monitor is killed, suspended, or asked to end: child and processes below it end within the fixed time |
| **T7** | A file over its time limit is stopped and recorded as such |
| **T8** | A founder application appearing during a run stops it and is not signalled (stand-in program) |
| **T9** | Each reading is stored with its values and time, in both runners, also while ending |
| **T10** | After a stop, a lost monitor or an incomplete ending: no further file or suite starts, the record says incomplete, output so far is kept, the exit code is not 0. A child that dies without a summary is an error, not a pass |

## Regression: conditions
One run, only when A1–A6, T1–T10 and the affected existing files pass. Inventory, commands and budget are written here before it starts.

**Plan, fixed before the run:**
- **Inventory:** 818 tests in `tests/` (81 files; 805 before this session, 13 new), then 66 in `autoeval/` (5 files). Every test by name: `evidence/f4c_final/inventory.txt`. Another count ends the run. C.1 to C.3, all browser files and the
  `autoeval` infrastructure are included. Live checks against Resolve are not part of discovery and are not run.
- **Commands:** `python3 tests/run_regression.py check`, then once `python3 tests/run_regression.py run evidence/f4c_final/regression`. Sequential: one process, one suite after the other.
- **To start:** Resolve, its script host and Ollama not running; pressure normal; thermal 0; swap at most 2 GiB; at least 20 GiB free; every reading available.
- **Budget:** at most 30 minutes for `tests` and 15 for `autoeval`; swap at most 3 GiB; at least 20 GiB free. Expected from the last runs: about 15 and 6 minutes.
- **Readings:** one before every test and one every 2 s, each stored with its values; programs listed about every 10 s.
- **It ends on:** pressure not normal, any thermal level, swap or disk over the limit, a failed, missing or late reading (10 s), a founder application, the time limit, a failing monitor. The running test gets 20 s; then at most about 45 s of
  signals to the child and what it started.
- **Pass:** 818/818 and 66/66 with every skip listed. A failure stays a failure. A run that ended early is incomplete. No rerun.
- **Kept:** all output, readings, times, failures, skips. Evidence of earlier milestones that old tests overwrite is put back as it was before the run.

## After the regression: cases fixed before the corrections
The run failed (results below). These cases were written after reading the failures and before changing code. They do not change the result of the run.
| # | Pass when |
|---|---|
| **P1** | A page whose answers arrive late never draws over a page opened after it: the Creative partner page with its proposals answer held back, then the Production office opened, then the answer released: the office stays. Fails on the code of the run |
| **P2** | Every reading made while a page is being drawn passes "a newer page is open" on instead of showing it as an error or going on |
| **P3** | The new browser file loads by discovery and alone; no test of the inventory is a file that could not be loaded |
| **P4** | `test_w1_5_browser` `test_d` reads the page of the route it asked for, not the one before it; what it asserts is unchanged |
| **T11** | Written after the runner ended two processes of Google's updater, which the test's Chrome had started but which also serves the founder's Chrome: programs of the updater are never signalled, are named in the record as spared, and do not count as an incomplete ending. Other processes below the child are still ended |

## Performance (kept from C.3)
60 demanding pictures: 98,776,977 bytes sent; 98,304,000 bytes decoded (estimate); about +147 MB resident browser memory (measured once). The earlier 1.7 MiB was a measurement of simple pictures, not a bound. No memory use or
temperature is guaranteed. Further work on previews is deferred to later usability work.

## Results (session 72, 2026-12-17)
**The corrections pass their cases. The one authorised regression FAILED: 814 of 818 in `tests/`, 66 of 66 in `autoeval/`.** It was not repeated; a second run needs its own approval.

### Corrections (code `20fd2aa`, before the run)
- **Finding 1 reproduced** (`evidence/f4c_final/reproduction_before.txt`): a link at revision 1 was shown in Production as "approved revision 2". Now A1–A6 pass. `production` in a link answer gives the linked revision, its own standing and, apart,
  `latest_approved`. Plan pages offer "Point to approved revision N". Two assertions of `test_f4c3` changed with R1.
- **Finding 2 reproduced:** 30 s after a stop the old runner still waited and its test process ran; after the runner was killed, the test process still ran. Now T1–T10 pass (`tests/supervise.py`, used by both runners).
- A real browser file stopped in the middle, also by an immediate kill, left nothing running (`interrupt_real_browser.txt`). In the first of these runs one Chrome or Python process that was there before was gone afterwards. The runner had signalled only its
  own child; which process it was is not known.
- Found while testing: macOS reports a suspended child as if it had ended; processes in their own group were lost when the child died first. Both corrected (`dev_run1.txt`, `dev_run2.txt` keep the failures).

### The regression (`evidence/f4c_final/regression/`)
| Suite | Run | Passed | Failed | Errors | Skipped | Time |
|---|---|---|---|---|---|---|
| `tests` | 818 | 814 | 1 | 3 | 0 | 1193 s |
| `autoeval` | 66 | 66 | 0 | 0 | 0 | 683 s |

- **Readings:** 932 by the monitor (at most 2.08 s apart) and one before every `tests` and `autoeval` test. In all of them pressure normal, thermal 0, swap 0.39 GiB, at least 204.5 GiB free. No stop condition was met and nothing was left running.
- It ran slower than planned (31 minutes against about 21), within the budget.

| Not passed | Cause | State |
|---|---|---|
| `test_f4c_final_browser` (could not be loaded) | **My mistake.** The new file loads another test file under a second name, which fails in discovery. It had been run only alone, and the count of 818 silently contained it | Corrected; the runner now refuses to start when a file does not load |
| `test_w2a_browser` `test_a`, `test_w2b_browser` `test_a` | Office opened, but the Creative partner page stayed for 30 s. **A defect of the app, older than C.3:** the proposals panel (and three other places) treated "a newer page is open" as an ordinary error and went on, so the old page was drawn over the new one. Reproduced on purpose (P1) | Corrected. That these two failures had this cause fits what they show; it was not observed directly |
| `test_w1_5_browser` `test_d` | The test read the page still shown from before. Reproduced with requests slowed by 300 ms (`p4_slow_before.txt`, `p4_slow_after.txt`) | Test corrected, assertion unchanged |

### After the corrections: targeted runs only
P1–P4 and T11 pass. 34 files, **185/185 in their last runs** (`runs.jsonl`), all 26 browser files included; 41 runs in all. One of them failed and is kept: `test_w2a_browser` 2/3, a click on a page about to be redrawn. The helper now waits for the
route, as `test_w2b_browser` has done since C.3; the file then passed once. This failure was **not** reproduced with slowed requests, so its cause is likely, not proven.

**Boundary incident.** After `test_w1_5_browser` the new runner sent an end request to two processes of Google's updater (`GoogleUpdater`, ids 82138 and 82141, in `runs.jsonl`). The test's Chrome had started them, so they met rule R4, but the updater
also serves the founder's Chrome. They ended. The updater is still installed and the founder's Chrome was running afterwards; whether an update was interrupted is not known. Corrected with T11 (`t11_before.txt` fails, then passes). In the
regression itself the runner ended no leftover process. The trial `interrupt_real_browser.txt` ended one process below its child and did not record its name.

### Limits
- **There is no passing full regression for the current code.** Inventory is now 821 and 66.
- The runner does not recognise a process that leaves the group and loses its parent between two listings (about 10 s). A process blocked inside the system cannot be ended by anyone; it is named and nothing further starts.
- Withdrawn links of plan parts stay stored but are not listed on the plan page.
- Evidence of earlier milestones that the tests overwrote was put back as it was before the run.

### Demonstration
Prepared, not started: `experiments/016-moodboard-demo/README.md`. Only its data script was tried, in a temporary folder.

## Closeout (session 73): process ownership and verified endings
**Cases fixed before code, 2026-12-17.** `1caa2b0` was reviewed. The regression above stays FAILED (814/818 and 66/66). R4 is replaced by O-R1: being below the child is not ownership.

| # | Rule |
|---|---|
| **O-R1** | The child itself belongs to the runner (its handle). Anything else is ended only when **all** hold: below the child through owned processes only, or left behind in its group, or seen so before; same id and start time, read again right before the signal; and its program file, as the system reports it, is one the tests start: this Python, ffmpeg, ffprobe, or Chrome and its helpers with a profile in the temporary folder. A name or an argument alone proves nothing |
| **O-R2** | Everything else is spared, with what is below it, and reported: *shared* (runs from a system or library location), *founder* (Resolve, its script host, Ollama) or *unknown* |
| **O-R3** | An ending is *verified* only when the child ended, the process list could be read twice in a row with nothing owned left, and nothing unknown or of the founder's is below it. Shared programs are reported and do not prevent this. Anything else is not verified: nothing further starts, never a pass |
| **O-R4** | The watchdog is dismissed only when nothing owned can be left. The child does nothing before the watchdog has confirmed that it knows it |

| # | Pass when |
|---|---|
| **O1** | A program below the child that the tests do not own (a real `/bin/sleep`) is not signalled, is reported as unknown, and the ending is not verified; owned processes beside it are ended |
| **O2** | Stand-ins for a shared updater, also under an unfamiliar name: not signalled, reported as shared; an owned-looking process started by it is spared too |
| **O3** | Chrome with the founder's kind of profile, or without one: not owned. With a temporary profile below the child: owned. A helper left alone without proof: not owned |
| **O4** | A process whose id, start time or program file changes between the list and the signal is not signalled |
| **O5** | Not verified and never complete: list unreadable at the end, readable once and then not, something owned left, child not ended, unknown left |
| **O6** | After an ending that is not certain the watchdog is not dismissed: it tries itself and its result is recorded; the run stays incomplete |
| **O7** | Monitor killed at each point of the start (before the watchdog, before registration, between registration and release): the child's own program never starts and no process stays |
| **O8** | Watchdog that does not start, does not confirm, or dies during the run: stop, child ended, incomplete |
| **O9** | T1–T11 still pass, all endings within a fixed time; a real browser file stopped in the middle leaves nothing owned |

These cases live in `tests/check_supervisor.py`, which discovery does not collect, so that the approved inventory stays 821 and 66. Only stand-ins are used; no real updater or service is ever signalled.

### Corrections and targeted result (before the run)
All three findings reproduced on `1caa2b0` (`evidence/f4c_closeout/reproduction_before.txt`): a program that the tests do not own was ended; the watchdog was dismissed after an unchecked ending; a monitor killed between launch and registration left
the child running alone. O1–O9 pass: 9 files, 78/78 (`evidence/f4c_closeout/runs.jsonl`). T4 and T11 now expect *spared* with a kind instead of *left*. In `test_w1_5_browser` the test's Chrome started the real Google updater again; both its processes
were spared and reported. A real browser file stopped in the middle left nothing owned (`interrupt_real_browser.txt`).

### Second regression: plan, fixed before the run
One run, authorised by the founder. **Inventory, checked by discovery without load errors:** 821 in `tests/` and 66 in `autoeval/`, by name in `evidence/f4c_closeout/inventory.txt`. **Commands:** `python3 tests/run_regression.py check`, then once
`python3 tests/run_regression.py run evidence/f4c_closeout/regression`. Conditions, limits, readings and time budgets are those of the first run (30 and 15 minutes). New: a suite whose ending is not verified also ends the run.
**Pass:** 821/821 and 66/66, both endings verified, every skip listed. No rerun, and no further correction cycle if it fails.

### Second regression: result (`evidence/f4c_closeout/regression/`)
**PASSED: `tests` 821/821, `autoeval` 66/66, no skips.** One run at `5e98869`, nothing rerun. The first regression stays FAILED.

| Suite | Run | Failed | Errors | Skipped | Time | Ending |
|---|---|---|---|---|---|---|
| `tests` | 821 | 0 | 0 | 0 | 1428 s of 1800 | verified; nothing ended, left or spared |
| `autoeval` | 66 | 0 | 0 | 0 | 683 s of 900 | verified; nothing ended, left or spared |

- **Readings:** 1,046 by the monitor while the suites ran (at most 2.14 s apart), one at the start of each suite and one before each of the 887 tests. All: pressure normal, thermal 0, swap 0.39 GiB, at least 204 GiB free. No stop condition was met.
- `tests` took 20 % longer than in the first run; the cause was not examined. 372 s of the budget were left.
- It shows offline behaviour on synthetic data only: nothing about live Resolve, real footage, an AI runtime or the founder's data. F4-B.1 stays FAILED.

### Remaining limits of the supervisor
- **This is not process isolation.** Test programs run with the founder's rights.
- A process that leaves the group and loses its parent between two lists (about 10 s apart, and one at every stop) is not seen and cannot be reported.
- If the lists fail from the start of an ending, processes of the tests may stay. The ending is then not verified, and nothing is signalled by guess.
- A few microseconds remain between the last check and the signal. A process blocked inside the system cannot be ended.
- A Python or ffmpeg reached only through owned processes counts as the tests' own. Programs in system and library locations are called shared by their place; a leftover of a test started from there would be reported but would not prevent a verified ending.
- The earlier incident cannot be undone; whether an update was interrupted then is not known.
