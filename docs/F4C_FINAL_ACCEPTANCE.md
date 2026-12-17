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

## Performance (kept from C.3)
60 demanding pictures: 98,776,977 bytes sent; 98,304,000 bytes decoded (estimate); about +147 MB resident browser memory (measured once). The earlier 1.7 MiB was a measurement of simple pictures, not a bound. No memory use or
temperature is guaranteed. Further work on previews is deferred to later usability work.
