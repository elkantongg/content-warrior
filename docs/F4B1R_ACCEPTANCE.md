# F4-B.1R Engineering remediation: rules, criteria and results

Baseline `c8f912c`. Everything above **Results** is written and committed **before code**. Offline only: no Resolve contact, no live bridge, no render, no
inference, download, install or spend, no founder footage. F4-B.1 stays **FAILED** (S1; S5 not passed). Nothing here requalifies it.

## 1. Audit (read in the code, not assumed)
| # | Finding | Cause in the code |
|---|---|---|
| 1 | Stop races with publication | `Editing._deliver` asks for a stop once, after verification. Hashing, rename and the database commit follow with no further check. A founder cancel that arrives after the bridge has answered writes a file that nothing reads, so the render is still published |
| 2 | Thermal level 1 allowed | `resources.STOP_THERMAL = 2`. File inspection does not read the thermal level at all |
| 3 | Resolve-native work not monitored | Readings exist only around renders. Imports and assemblies sent by the studio have none; work started in Resolve cannot be seen by the app |
| 4a | Snapshot selection | A reading is recorded after the bridge lock is released, so of two reads at the same time the older can be stored last and become *latest* |
| 4b | Attribution | After an import the studio reads the timeline and logs any manual edit found there as its own operation |
| 4c | Identity | The bridge takes the first timeline with the right name. A reading names no Resolve project. The hash of a reading is checked when shown, not when received |
| 4d | Marks | A mark is tied to a timeline *name* and to facts. It carries over to another timeline with that name. `revision` is optional. Check and write are separate steps. Two facts are only counts (disabled clips, clips of an unplanned shot). A mark is accepted on an uncertain match |
| 5 | Live cancel unverified | Also: after `StopRendering` the bridge waits 30 s and then reports *stopped* without saying whether the render really ended; a cancel left before the start is seen only after the start |
| 6 | Metadata | `parse` labels ffprobe's stream values *container header*; the container's own sizes are never read |
| 7 | Needless invalidation | Any change of the change time makes an inspection *stale*; the gap report then ignores it, and a second inspection measures everything again |
| 8 | Current timeline | `snapshot` switches for a correct reading of track states (exp 004) and back, without saying so and without checking the way back. The read itself never saves; Resolve's own saving follows |
| 9 | Session limit | 21:55:26 to 23:57:31 is **122 min 5 s** against 90 min. The driver stored the start and never compared it. Founder time counted nowhere |

## 2. Rules
**Render (findings 1, 2, 5)**
- **RS1** One stop record per render, made before the request is sent. Resource stop, founder cancel and loss of readings go into it; the first reason stays.
- **RS2** Publication is one step that cannot overlap a reading or a cancel: a last reading is taken, the stop record is checked, then rename and commit. A stop that was
  recorded, or a reading that had begun, before that step prevents publication. A cancel after it is refused as *already published*.
- **RS3** Copying and hashing also end on a stop.
- **RS4** Thermal level 1 or more stops running work and prevents a start, for renders and for file inspections. An unreadable value counts as a stop.
- **RS5** Readings more than 10 s apart while a render or its verification runs count as lost readings: stop.
- **RS6** A stopped or cancelled render keeps its staging file, readings and reason. It is never offered. No stopped state is called *verified live*.
- **RS7** Bridge: a cancel that exists before the start refuses the render. If Resolve still reports rendering 30 s after the stop, the outcome is *uncertain*, not *cancelled*.

**Timeline (findings 4, 8)**
- **TI1** Every reading names bridge project id, Resolve project id, timeline id and revision. A reading for another project, another timeline or with a wrong hash is refused and not stored.
- **TI2** Two timelines with the requested name: refused, nothing changed.
- **TI3** Readings are ordered by when the bridge took them. An older one never becomes the latest; a report asked for with it is refused.
- **TI4** A change found after an import is logged as made in Resolve.
- **TI5** A mark needs the revision on screen, counts only for the timeline (Resolve id) it was made on, and is written in one step with its check. It is refused on an uncertain match
  and on a reading that does not match its hash. Counted facts include which clips were counted. Marks from before this change keep counting only where their stored reading shows the same timeline id.
- **TI6** The switch of the current timeline cannot be avoided when another timeline is open: Resolve returns wrong track states otherwise. It is therefore always **reported**: every bridge answer says
  which timeline was current before and after and how often it was switched; the studio shows it, also that Resolve may save by itself. A failed way back is reported as such. No switch happens when the
  right timeline is already open.
- **TI7** The studio refuses to send anything but a status question to a bridge older than 2.4. The installed 2.3.1 is not changed in this phase.

**Inspection (findings 6, 7)**
- **FI1** Four sizes are kept apart, each with its source: container track header, container sample description, coded size, stream size after cropping; and the shown size, which is calculated.
- **FI2** Sizes that contradict each other, or a container frame count other than the number of packets, are listed as contradictions, in the file's facts and as *format needs review*. No value is
  declared right. Comparison is exact; only a size computed through non-square pixels may differ by rounding (less than 1).
- **FI3** Each frame rate names its method, with the range over all methods. One rate is called *the* rate only if all agree within 0.1 %. QuickTime's method stays unknown.
- **FI4** If only change time or device moved: the facts stay usable, marked *content not confirmed again*. A new inspection then only re-reads and hashes the content: same hash, facts confirmed;
  other hash, everything is measured again. Changed size, date or file number stays *changed*. A shot never reads *compatible* on unconfirmed content.
- **FI5** Container reading is bounded (index at most 64 MiB, bounded nesting and box count) and cannot fail an inspection: an unreadable box is *not available*. No tolerance of F4-A or F4-B changes. S1 stays failed.

**Session (findings 3, 9)**
- **SC1** The studio takes readings around imports and assemblies: no start on a problem; a problem during one is recorded with the result. These calls cannot be interrupted, and the result says so.
- **SC2** A live session has a ledger with a fixed deadline, at most 90 minutes of clock time from opening, founder time included. No step starts after it or when its budget does not fit.
  A step that ends after the deadline or its budget is recorded as overrun and closes the session. A clock that went backwards closes it.
- **SC3** Each step is either ended or open. A closed session goes on only as a new session with the founder's words, the earlier session's id and no open step; an open step needs a written
  statement of the checked state first. Finished steps are never run again.
- **SC4** A watch takes a reading every 5 s while the founder works in Resolve, and ends at the deadline or at a problem with a clear message. It watches the computer, not Resolve; it cannot stop
  Resolve or the founder. Coverage is reported as seconds watched of seconds passed, with every gap over 10 s as *not watched*. The word *complete* is never used.

## 3. Failure scenarios that must be tested
Stop during copy, verification, hashing, just before and just after the publication step; reading in progress at that moment; two stops at once; cancel after the bridge's answer; cancel before the
start; guard that cannot read; gap in readings; render that does not end. Reads finishing in the wrong order; project or timeline exchanged; duplicate names; manual edit before an import; mark sent
late, without revision, on an uncertain match, on a replaced timeline. Switch back fails. File with 1905/1904; cropped 1080 rows; non-square pixels; missing or broken boxes; touched file; content exchanged
with the old date put back. Deadline during a step, while waiting, over a restart, with the clock set back.

## 4. Acceptance criteria
| ID | Criterion |
|----|-----------|
| C0 | This file is committed before code. Older modified evidence files are not staged |
| C1 | RS1–RS3, RS5, RS6: each race is forced by order (events, not sleeps) and gives no deliverable row and no file; staging is kept |
| C2 | RS4: thermal level 1 stops and prevents; `None` too |
| C3 | RS7 on the FAKE Resolve. Live cancellation is listed as **unverified** |
| C4 | TI1–TI4 by tests, including the wrong-order reads, which fail on the old code |
| C5 | TI5 by tests |
| C6 | TI6, TI7 by tests; manual edits on other timelines and items stay identical |
| C7 | FI1–FI3, FI5 on synthetic headers, including a 1072×1905 / 1072×1904 file |
| C8 | FI4: a touched file keeps its gap status; a changed content with old date is found |
| C9 | SC1–SC4 with a simulated clock |
| C10 | No existing assertion is removed or made easier. Every changed existing test is listed with its reason |
| C11 | Only targeted test files run, one at a time, each after a reading. No full regression |
| C12 | The S5 protocol is written and not run. Historical evidence and classifications are unchanged; corrections are dated additions |
| C13 | No contact with Resolve or a live bridge, no render, no founder footage, no inference, download or install |

## 5. Order, dependencies, budgets
Resources and render → bridge 2.4 → readings and marks (need 2.4's answers) → inspection → session control → audio protocol. Each part is its own commit with its tests.
- **Tests:** synthetic bytes and the FAKE Resolve in a temporary folder. The new tests render nothing. Existing files make small test patterns with ffmpeg, and the fake copies them as "renders".
- **Budget:** one test file at a time, at most 10 minutes each, 45 minutes of tests in all. Start limits: pressure normal, thermal 0, swap ≤ 4 GiB, ≥ 20 GiB free. Stop the phase on any elevated value.
- **Baseline readings:** pressure normal, thermal 0, swap 1.3 GiB, 205 GiB free.
- **Found at the start:** DaVinci Resolve was already open (since 15 December, 23:07), and the bridge's file from that session is still there. The builder neither closes nor contacts it.

## 6. Not in this phase
Live proof of anything above; installing bridge 2.4; a heartbeat that would stop a render when Content Warrior dies (the bridge's time limit still applies); readings around reference analysis and uploads;
any audio test or change.

## Results (2026-12-16)
Code: `d07a73e` render, `ae034d7` timeline, `9f0e62c` inspection, `4f8dbb1` session. **Everything below is verified on the FAKE Resolve, synthetic clips and simulated readings only.**

| ID | Result |
|----|--------|
| C0 | Met: `1f730eb` precedes the code; only named files were staged |
| C1 | Met: stops after copy, verification and hashing, at the last moment, two at once, a late cancel and a failed commit. No deliverable, staging kept |
| C2 | Met |
| C3 | Met on the fake. **Live cancellation: unverified** |
| C4 | Met. The old code published after a stop and a cancel, kept the older reading as latest, and logged a manual edit as its own (`evidence/f4b1r/old_code_reproduction.txt`) |
| C5 | Met |
| C6 | Met. The switch is reported, not prevented, when another timeline is open |
| C7 | Met: the 1905/1904 case is listed as a contradiction. QuickTime's 59.56 stays unexplained |
| C8 | Met |
| C9 | Met with a simulated clock: F4-B.1's times would have been stopped |
| C10 | Met: list below |
| C11 | Met: 23 files, one at a time. **Full regression not run** |
| C12 | Met: `docs/F4B_AUDIO_PROTOCOL.md`, not run. Additions to `docs/F4B1_RESULTS.md` are dated |
| C13 | Met by the builder. Resolve was already open throughout; it was not contacted or closed |

**Tests:** last run of each file 262/262, 42 of them new. Every run, with the failed ones: `evidence/f4b1r/test_runs.txt`. Failures on the way:
- `test_f4b1r`: module path, then test setup.
- `test_f4a`: one real defect of the new code (clean-up of the stop record), fixed in code. Later one gap status without a test case, and `test_a7_bounds_fail_closed`, which failed once
  and passed on the next run, as already seen in F4-B.0; its cause is not removed.
- `test_f4a_browser`: the number of facts on the page had grown.

**Changed existing tests**
| File | Change | Reason |
|---|---|---|
| `test_f4b0` | Thermal level 1 is now a stop | RS4, stricter |
| `test_w3b` | Bridge version 2.4.0 in two places | TI7 |
| `test_f4a` | Marks send the revision; without it they are refused. A touched clip is added to the gap test | TI5, FI4 |
| `test_f4a_browser` | 41 facts instead of 33 | FI1–FI3 |

Test runs overwrite old evidence images and figures. These were put back to their state before this phase.

### Unresolved
- **Live, all unverified:** bridge 2.4.0 (not installed), render cancellation, thermal stop, identity answers, switch reports, marks.
- Until 2.4 is installed, the Editing Studio only shows the connection with the installed 2.3.1. This is intended (TI7).
- Imports and assemblies are measured but cannot be interrupted. Playback and manual work in Resolve are covered only while `session.py watch` runs, and it reads the computer, not Resolve.
- If Content Warrior itself dies during a render, only the bridge's own time limit ends it. Reference analysis and uploads have no thermal readings.
- The session tool refuses the next step; it cannot end a running step, Resolve or the founder's work. The F4-B.1 driver (experiment 013) does not use it yet and expects bridge 2.3.1.
- Existing inspections must be repeated once, because more is now measured.
- S5 has no cause. F4-B.1 stays failed.

### Minimum founder actions
1. Independent review of this phase.
2. Approve one full offline regression run (resources are normal; not started without approval).
3. Say whether each S3 status is technically right (still open).
4. Then decide on two separate live approvals: the sound protocol (45 minutes, no bridge) and, later, installing bridge 2.4.0 with its live checks, including a cancelled render.

## Addendum, 2026-12-16: independent review
Accepted provisionally, final acceptance withheld. The review found gaps in C1, C2, C4, C5, C7 and C9 that these tests had not covered; they were reproduced and corrected in F4-B.1R.1 (`docs/F4B1R1_ACCEPTANCE.md`). The results above stay as written.
The cause of the `test_a7` failure is now known. The sound protocol is replaced by a staged one; the first version is in `473eb39`.
