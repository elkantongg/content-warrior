# F4-B.1R.1 Independent review closeout: supplementary rules, criteria and results

Baseline `473eb39`, reviewed: substantial offline progress accepted provisionally, **final acceptance withheld**. Everything above **Results** is committed **before code**.
The rules and criteria of `docs/F4B1R_ACCEPTANCE.md` stay; this file adds to them. Offline only, same limits. F4-B.1 stays **FAILED**, S5 not passed.

## 1. Reproduced first (`evidence/f4b1r1/reproduction_before.txt`)
| # | Finding | On the old code |
|---|---|---|
| 1 | Slow reading | **Defect.** A reading slower than the limit counts as in time, also the one before publication. One that never returns leaves the render running with no stop request, and a founder cancel waits for ever |
| 2 | Journal replay | **Defect.** After a lost answer and a newer manual edit, the replayed old state was stored as the latest, as Content Warrior's own change |
| 3 | Binding identity | Project id, project uid, name and revision are checked; the revision contains the timeline id, so an edit cannot hit a timeline that was never read. **Two defects:** a timeline exchanged for another with the same name is accepted without a word as the target of edits; an edit that waited still runs on the old timeline after the founder chose another |
| 4 | Session ledger | **Defects.** Two processes both open one folder, start one step, start two steps at once, and resume one session twice. A failed step runs again after a resume |
| 5 | Watch and deadline | **Defects.** An exception ends the watch without closing the session and without a reason; a 600 s gap does not end it; time spent on the reading before a step is not counted |
| 6 | Driver | Experiment 013 asks for bridge 2.3.1 and knows no ledger |
| 7 | Labels | **Defect.** The median is called the most common distance; they can differ. ffprobe's average is described by a calculation that was not checked |
| 8 | `test_a7` | **Cause found, in the test.** Each run writes a new program file. macOS needs 0.38–0.66 s to start a new file on an idle Mac, 0.01 s for a known one. The test allows 1 s and then reads a note that the program writes when it starts. Under load the program is ended before it can write. The product did what it should |
| 9 | Publication | **Two defects.** A cancel that arrives just as the render is published is confirmed although it has no effect; a publication step slower than the reading limit still publishes |

## 2. Supplementary rules
- **RG1** A reading counts from the end of the last good one to its own end. Over 10 s: lost reading, stop. It runs in its own thread; the guard waits only for the rest of the 10 s, then asks for the stop. **The blocked
  system call is not interrupted;** it is left behind and its late answer is ignored. The same limit holds for the readings before a start and during file inspections.
- **RG2** Publication: after the last reading and before the commit the age of that reading is checked again. Over 10 s: rolled back, no file. The commit itself cannot be interrupted.
- **RG3** If the commit reports an error, the database is asked whether the row exists. Row: published. No row: file removed. No answer: the file is left for the cleanup at the next start, and nothing is offered.
- **RG4** A cancel is confirmed only while the operation is still running.
- **OB1** A replayed answer is evidence of what an operation did then. It is never stored as a reading. Checking an unknown outcome always ends with a new reading, and the answer gives both revisions apart. If that
  reading fails, the outcome is still settled and the current state is said to be unread.
- **OB2** The new reading is logged as Content Warrior's only if it equals the operation's own result; otherwise as a change found in Resolve.
- **BD1** The target of edits is one Resolve timeline id: the one read when the founder chose the timeline, or when Content Warrior made it for this project. For older records: the id in the latest stored reading.
- **BD2** Another id under the same name is a *replaced timeline*. It may be read, shown and compared, and is recorded as replaced. Every edit and render is refused until the founder chooses the timeline again.
- **BD3** An operation that waited runs only if the chosen timeline is still the one it was asked for. Choosing a timeline waits for a running operation.
- **BD4** A timeline report is given only if binding, Resolve project, timeline, timeline id and revision all equal the reading just made. A binding without a Resolve project id cannot be read.
- **SL1** Check and entry are one step under a file lock that the system frees when a process dies: opening, resuming, starting and ending a step, settling, closing.
- **SL2** Order when starting a step: reading, then time left, then entry. The time is taken after the reading, unrounded.
- **SL3** A resumed session inherits every attempt, failed ones too. No name runs twice in a chain of sessions; a new attempt needs a new name. The resume is noted in the old ledger first; a crash in between blocks a second one.
- **SL4** Any end of a watch other than by the person closes the session with a reason: a problem, an exception, an unreadable value, a gap over 10 s, the deadline. A step during which the session was closed does not count as done.
- **SL5** Where the system has a steady clock, it is compared with the wall clock: a wall clock set back by more than 2 s closes the session.
- **SL6** Coverage lists each interval without readings. Parallel watches are counted once.
- **LD1** The next live driver is a new file. It opens no step without the ledger, needs the committed bridge 2.4 file, uses synthetic clips, marks every result as new, never writes to F4-B.1's folders, and runs the cancelled
  render only with its own approval. It is run here on the FAKE Resolve only.
- **MT1** Labels say *median*, and for ffprobe's values *as reported by ffprobe; how it is calculated was not checked*.

## 3. Criteria
| ID | Criterion |
|----|-----------|
| V0 | This file and the reproduction are committed before code |
| V1 | RG1: slow, failing and never-returning readings stop the work and prevent publication; stop request sent and cancel answered within the limit |
| V2 | RG2–RG4: slow step, failing commit, commit that succeeded but reported an error, late cancel, app ended before and after the commit |
| V3 | OB1, OB2: the reproduced case; unchanged timeline; failed new reading; a request that had never arrived |
| V4 | BD1–BD4: replaced timeline is readable and not editable until chosen again; changed choice while waiting; report against another reading |
| V5 | SL1 with real parallel processes; SL3 over two resumes |
| V6 | SL2, SL4–SL6 with simulated clocks and readings |
| V7 | LD1: the driver passes on the FAKE, and refuses without ledger, with 2.3.1, with F4-B.1's folder, and a render without approval |
| V8 | MT1 by a case where median and most common differ |
| V9 | `test_a7`: the failure is shown on purpose with a slow start; the changed test passes with the same slow start, with the same limits and the same assertions about the product |
| V10 | `docs/F4B_AUDIO_PROTOCOL.md` has a minimal Stage A and a separately approved Stage B. Not run |
| V11 | No assertion removed or eased; changed tests listed. All runs, failed ones included, in `evidence/f4b1r1/` |
| V12 | Targeted tests only, one file at a time, a reading before each. No Resolve contact, live bridge, render, footage, inference, download, install or Q2 material. Earlier evidence unchanged |

**Decision recorded:** the independent reviewer agrees with the technical S3 classifications after reinspection. The first finding, *not inspected*, stays. The founder's agreement is separate and still open.

## Results (2026-12-16)
Everything is verified on the FAKE Resolve, synthetic clips, simulated readings and clocks, and real parallel processes for the ledger. **Nothing is verified in live Resolve.**

| ID | Result |
|----|--------|
| V0 | Met: `cedb755` precedes the code |
| V1, V2 | Met, with a shortened limit. App end before and after the commit is tested with a process that really ends |
| V3, V4 | Met, also by clicks in the browser |
| V5, V6 | Met |
| V7 | Met: `experiments/015-live-validation/`, six steps on the FAKE. **Not run live, not approved** |
| V8 | Met |
| V9 | Met: the old test fails with a program that starts 1.3 s late; the changed one passes at 3 s late, with the same 1 s and 6 s limits |
| V10 | Met: `docs/F4B_AUDIO_PROTOCOL.md`, Stage A (20 minutes, 3 or 4 playbacks) and conditional Stage B. Not run |
| V11, V12 | Met. Full regression not run at this point; run later, 700/700 and 66/66 (`docs/F4B1R1_REGRESSION.md`) |

Before and after: `evidence/f4b1r1/reproduction_before.txt`, `reproduction_after.txt`.

**Tests:** last run of each of 25 files, 309/309. 47 are new to the count; some of them repeat the earlier publication tests on the new code. Eight of 45 runs failed on the way (`evidence/f4b1r1/test_runs.txt`):
- Two by an incomplete record read in the new report check; fixed in code.
- Two by a mistake in the new code that a new test found: the check of the chosen timeline could never run. Fixed in code. The first of them also showed that the driver's refusal without a ledger was untidy.
- One by the same fact listed twice in a report; fixed in code, the existing test is unchanged.
- Three by mistakes in the new or changed tests themselves.

**Changed existing test:** `test_f4a`, `test_a7_bounds_fail_closed` only. The process id is taken when the program is started, not from a file the program writes; a second, slow program is added. Limits and product assertions are the
same. The earlier failures stay recorded (F4-B.0, F4-B.1R, here).

**Refinement of BD1 while building:** for choices recorded before this rule, the id comes from the *first* reading after the choice, not the latest. With the latest, an exchange would have been accepted as soon as it was read. This is stricter.

### What is fixed, what is simulated, what only a live run can show
| | Fixed in code | Shown only in simulation | Live only, unverified |
|---|---|---|---|
| Stop, cancel | Order against publication; late cancel refused | Stop on slow, failed, stalled readings | That Resolve ends a render when asked, and how fast |
| Publication | Old reading, busy database, unclear commit, app end | Disk error reported by the commit | - |
| Replay, readings | Replayed answers never count as now | Lost answers | Behaviour of the installed bridge |
| Timeline target | Replaced timeline, changed choice | Exchange of a timeline | That Resolve keeps a timeline's id over time; seen once, in preliminary S10 |
| Session | Admission, inheritance, deadline, watch | Clock changes, gaps | A real session with the founder |

### Unresolved
- A blocked system reading is left behind, not interrupted. The work is asked to stop after at most 10 s; a commit in progress is not interrupted either.
- If Content Warrior ends during a render, nothing watches it until the next start; only the bridge's time limit holds. Power loss is not tested.
- When a manual change was made after a lost answer and nobody read the timeline in between, the difference shown as *made in Resolve* also holds Content Warrior's own change. The outcome check says that both happened.
- A timeline replaced while Content Warrior never reads it is noticed at the next reading, not before.
- The watch reads the computer, not Resolve. The ledger binds only programs that use it.
- S5 has no cause. F4-B.1 stays failed. The founder's agreement on S3 was open when this was written; it was given later the same day (`docs/F4B1_RESULTS.md`).
- Review's residual concern, and the full regression: `docs/F4B1R1_REGRESSION.md`.
