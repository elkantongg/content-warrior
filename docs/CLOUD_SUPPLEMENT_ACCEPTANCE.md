# CW-CLOUD-SUPPLEMENT-01: supplementary Linux regression harness

Task: `docs/AGENT_HANDOVER.md`, ChatGPT → Claude, CW-CLOUD-SUPPLEMENT-01 (founder delegation recorded there). Owner: cloud Claude. Branch
`claude/epic-carson-swobef`. Start baseline: main `b1f942c27520bbbde2b801b363865bd882183e58`. Product and test code are unchanged from `a9b7f0e`
(`git diff --stat a9b7f0e b1f942c -- cw tests autoeval` is empty).

**What this is.** It is a separate Linux-only supervisor adapter, plus admission rules and a strict runner for a possible *future* supplementary regression.
It does not replace or qualify the Mac regression (CW-F4D-REGRESSION-02), and it does not reverse Q12, the failed full regression at `c751c2b` or the
failed F4-B.1. In this task it is tested only with stand-in processes. No full regression, browser suite, fixture generation, install or download.

This section (§1 to §5) is written and committed **before** any harness code or test.

## 1. Observed cloud quota (read-only probes, 2026-12-20 03:14 UTC)
| Item | Reading | Trust |
|---|---|---|
| CPU | 4 (`nproc`); `cpu.cfs_quota_us` -1 | the host view, so no CPU quota is visible |
| Memory | VM `MemTotal` 16,087 MiB; own cgroup v1 `memory.limit_in_bytes` 14,338,203,648 B (13.35 GiB) | the cgroup limit is what applies to this process tree |
| Swap | `SwapTotal` 0 | readable |
| PSI | `/proc/pressure/memory` and `/proc/pressure/cpu` readable | host-wide in this VM |
| Thermal | no thermal zones exposed | **unavailable** |
| Disk | `statvfs` shows 60 GiB free, but the session disk allowance is per session and not exposed | `statvfs` is **not** a trustworthy quota |
| Start times | `/proc/<pid>/stat` starttime/`CLK_TCK` + `btime` equals `ps -o lstart` for 81 of 81 processes | verified |

## 2. Rules (L1 to L12)
- **L1 Separation.** New code lives only in `cloudreg/` (not a package, outside `tests/` and `autoeval/` discovery). `cw/resources.py`, `tests/supervise.py`,
  `tests/run_regression.py`, `tests/harness.py`, every test and every acceptance doc keep their blobs. The adapter replaces Mac functions inside its own
  process only (and in the watchdog and hold processes it starts) and never writes to the original files.
- **L2 Reuse.** The adapter reuses the reviewed ownership, watchdog and ending logic of `tests/supervise.py` unchanged. It replaces only the
  macOS-specific parts: `facts()` (from `/proc`), the tool list, the browser path, the system places, `kind()` and the subprocess entry point.
- **L3 Readings.** Each reading has: memory PSI `some`/`full avg10`, CPU PSI `some avg10`/`some avg60`, own cgroup memory usage and limit, `MemAvailable`,
  swap used, `statvfs` free bytes, output-folder bytes and `thermal: "unavailable"`. Any missing, unparsable or late value is a problem. Thermal is never a
  number and is never shown as passing. The record says it is not equivalent to macOS thermal pressure.
- **L4 Admission limits (start).** Memory PSI `some avg10` ≤ 1.0 and `full avg10` ≤ 0.5. CPU PSI `some avg10` ≤ 25. Cgroup usage ≤ 25 % of the cgroup
  limit, and the limit is ≤ `MemTotal` (an unlimited cgroup is refused). `MemAvailable` ≥ 8 GiB. Swap used ≤ 0.25 GiB. `statvfs` free ≥ 10 GiB. Output
  folder empty. Reason: these values are far below the observed quota (§1), so a run starts only on a quiet container.
- **L5 Stop limits (while running).** Memory PSI `some avg10` > 10 or `full avg10` > 5. CPU PSI `some avg60` > 90. Cgroup usage > 60 % of the limit
  (about 8 GiB here). `MemAvailable` < 4 GiB. Swap growth > 0.25 GiB. `statvfs` free < 5 GiB. Output folder > 256 MiB. Any problem stops the run.
- **L6 Timing.** Same as the Mac runner: a reading every 2 s, a gap > 10 s is a lost reading, each reading is cut off after 10 s, watchdog silence is 45 s,
  and the suite caps are 45 min (`tests`) and 15 min (`autoeval`). One attempt only, with no retry after a refusal or a stop.
- **L7 Ownership.** A process is the run's only if it is reached through owned processes and still has the same pid and start time (the reused logic).
  Its program file comes from `/proc/<pid>/exe` and must be this Python, ffmpeg, ffprobe or the Linux Chrome binary. Chrome counts only with a profile
  under the temporary folder, or as a helper (`--type=`) of an owned Chrome. There are no "shared" system places on Linux, so anything else is unknown.
  It is spared and reported, and the ending is then not verified.
- **L8 Strict completion.** A future suite passes only if discovery has no load errors, discovered = executed = expected (1,012 `tests`, 66 `autoeval`),
  with 0 failures, 0 errors, 0 skips, 0 expected failures and 0 unexpected successes, the supervisor exit is 0 and the ending is verified. A run with even
  one skip fails. Test files are never modified to get a pass.
- **L9 Prerequisites (future run).** Before anything starts: a clean checkout at an exact SHA, Chrome found and its version recorded, ffmpeg and ffprobe
  versions recorded, Python version recorded, and the five synthetic fixtures present and hashed. Missing items refuse the start. New fixtures are new
  synthetic data and are never claimed byte-identical to the Mac originals.
- **L10 Evidence.** Output goes to a fresh, empty, unique folder outside every existing evidence or run folder. Readings, per-test readings, guard
  reports, outputs and summaries are kept, including failed and refused runs.
- **L11 This task's test budget.** One lightweight job at a time. Each invocation is capped at 60 s (`timeout 60`) and the total at 5 min. No browser and
  no media. Fault tests use stand-in Python and `/bin/sleep` processes that the tests start themselves.
- **L12 Mac-only coverage.** Static inspection identifies cases that cannot run on Linux without weakening rules. If any of them cannot run, a future
  supplementary regression is **BLOCKED** (L8), not reduced.

## 3. Criteria (fixed before code)
| ID | Pass when |
|---|---|
| S0 | §1–§5 committed before any `cloudreg/` file exists (git order). |
| S1 | Original blobs of `cw/resources.py`, `tests/supervise.py`, `tests/run_regression.py`, `tests/harness.py` and all `tests/test_*.py`, `autoeval/*` are byte-identical to `a9b7f0e` after the work. |
| S2 | Linux `facts(pid)` returns the exe, argv and start seconds. The start equals the `ps lstart` seconds for the test's own process and a child. It returns None for a gone pid. |
| S3 | Missing metrics: with each reading source made unreadable in turn (memory PSI, CPU PSI, cgroup, meminfo, statvfs), admission refuses with a named reason. |
| S4 | Threshold crossing: each L4 start limit and each L5 stop limit is refused or stopped by a reading one step past it, and a reading just inside it passes. |
| S5 | Thermal is always the string "unavailable", never a number, and the readings record states non-equivalence. |
| S6 | Late reading: a reading that does not return within its limit refuses the start, and while running it stops the run (lost reading). |
| S7 | Timeout: a supervised child that runs past its time limit is stopped, and the ending is verified (child ended, nothing owned left). |
| S8 | Threshold stop while running: a reading that crosses a stop limit during a supervised run stops it, and the ending is verified. |
| S9 | Watchdog loss: if the monitor process is killed mid-run, the watchdog ends the child and its owned descendants and writes its report. |
| S10 | Unowned process: a process that the child starts from a program not on the L7 list (`/bin/sleep`) is spared, not signalled, and reported. The ending is then not verified. The test then ends its own stand-in. |
| S11 | PID reuse: a recorded pid whose start time no longer matches gets no signal (`Own.signal` returns False). |
| S12 | Bounded cleanup: an owned descendant that ignores SIGTERM is ended within `SOFT + HARD` (8 s) plus 2 s of slack, and the cleanup is `checked`. |
| S13 | Strict completion: the summary check rejects a fake summary with 1 skip, 1 expected failure, run ≠ expected or `stopped_early`, and accepts only a clean one. |
| S14 | Budget: every invocation ≤ 60 s and the total ≤ 300 s, measured and recorded. No browser, ffmpeg or Chrome process is started. No stand-in is left running afterwards (checked by listing). |

A criterion fails if its test fails or cannot run. Failed runs are kept. No criterion changes after the results.

## 4. Static inventory of Mac-dependent cases (inspection only, nothing executed)
- `tests/test_f4c_final.py` imports `tests/supervise.py`, whose import calls macOS `proc_pidpath`, so on Linux the file fails to load (a load error = fail under L8).
  Several of its cases also name macOS application paths. It needs the adapter injected into the child, and that is a future design item.
- 24 classes and conditions use `Path(CHROME).exists()` with the macOS Chrome path from `tests/harness.py` (and `tests.harness`). On Linux they skip
  unless the child process points both module copies at the Linux Chrome. That is an adapter item, with no test edit.
- `tests/test_f4b0.py`, `test_f4b1r.py`, `test_f4b1r1.py` import `cw.resources`. Whether any case takes a real macOS reading is not yet established, and a
  future discovery-only step must classify them.
- `autoeval/host.py` records `platform.mac_ver()` (blank on Linux; not a failure by itself).
- Thermal admission, Resolve, Ollama, Q11/Q12 evidence, the 72.6 MB binary patch and `../cw-regression-c751c2b` stay Mac-only.

## 5. Not in scope
Full regression, discovery of the 1,078 tests, browser suites, fixture regeneration, installs, downloads, spend, Mac work, transfer of local evidence,
changes to gates, merges to main.

## 6. Results (2026-12-20, cloud Linux, Python 3.13.18)
Code: `cloudreg/linux_resources.py` (L3–L5 readings and limits), `cloudreg/linux_supervise.py` (adapter for the original supervisor),
`cloudreg/run_linux.py` (prerequisites, admission and strict runner; **not executed against the real suites**), `cloudreg/check_cloudreg.py` (S1–S14).
Invocations, wall time and exit (`evidence/cloud_supplement/timings.txt`, with the logs beside it). Total 39.9 s, and no invocation took more than 19.5 s.

| Run | Classes | Result |
|---|---|---|
| run0 | none: the `/usr/bin/time` binary is missing (exit 127, no test ran) | harness fault, kept |
| run1 | S1, S2, S3, S4, S5, S11, S13 | 9/9 (ResourceWarnings for unclosed files, fixed before run2) |
| run2 | S6, S7, S8 | 4/4 |
| run3 | S9, S10, S12 | 3/3 (deaf owned process ended in 3.50 s) |
| run4 | runner smoke + unit + S14 | **11/13, FAILED**: both smoke cases ran into "output folder not empty" because the runner checked emptiness after writing its own `prerequisites.json`. This was a runner defect. It was fixed by reading L4 before any write, and later suites keep the 256 MiB cap. No criterion changed. |
| run5 | runner smoke + unit + S14 | 13/13 |
| run6 | all classes, final code | **20/20** |

| Criterion | Result |
|---|---|
| S0 | PASS: criteria commit `7830c68` precedes every `cloudreg/` file. |
| S1 | PASS: `git diff a9b7f0e -- cw/resources.py tests autoeval` is empty, with no working-tree changes. |
| S2 | PASS: the start time matches `ps lstart` for self and a child, the exe is this Python, and a gone pid gives None. |
| S3 | PASS: each source made unreadable in turn gives a named "unavailable" refusal. Malformed PSI gives None, and too many files give None. |
| S4 | PASS: every L4 and L5 limit passes at the limit and refuses one step past it. An unlimited cgroup is refused. |
| S5 | PASS: thermal is "unavailable" with a non-equivalence note, and 0, 0.0, None and "0" are all refused. |
| S6 | PASS: a 2 s reading is cut off at 0.5 s ("late"). A 2.5 s reading during a run stops it ("no reading"), and the ending is verified. |
| S7 | PASS: the 1 s limit stops the run, and the ending is verified (child ended, checked, nothing left). `complete` is false. |
| S8 | PASS: memory PSI 12.0 stops the run. One owned grandchild is ended, and the ending is verified. |
| S9 | PASS: the monitor was killed with SIGKILL. The watchdog report says "gone", it is checked, and the child and grandchild are ended. |
| S10 | PASS: `/bin/sleep` below the child is spared, not signalled, and reported. The ending is not verified, and the test then ended its own stand-in. |
| S11 | PASS: a stale start time gets no signal and the process stays alive. The same process with the correct start time is signalled. |
| S12 | PASS: a SIGTERM/SIGINT-deaf owned Python is ended by SIGKILL in 3.50 s (limit 10 s), and the cleanup is checked. |
| S13 | PASS: 1 skip, 1 expected failure, run ≠ expected, stopped early, failures, errors, unexpected successes, load errors, a Mac-format summary without expected failures and a missing summary are all rejected. Only a clean summary passes. |
| S14 | PASS: 39.9 s total, with each invocation ≤ 19.5 s. No chrome, chromium or ffmpeg process was listed. After the runs, no stand-in process was found (`ps` count 0). The scratch folders were removed. |

**Limits.** The S14 leftovers test runs in alphabetical order, so inside run6 it ran before S2–S9. The after-run `ps` check covers them. The cgroup
limit (13.35 GiB) and PSI are VM/cgroup readings, but the per-session **disk allowance is not readable**, so `statvfs` is a sanity floor only and the
256 MiB output cap is the enforced disk bound. CPU has no visible quota. The adapter reuses the original supervisor by replacing module functions at
import, so a future change to `tests/supervise.py` internals must be checked against it. Browser ownership (L7) is implemented but was **not
exercised**, because no browser was started. `run_linux.py` has only been run on a 2- and 3-test stand-in suite. Discovery of the real 1,012 + 66 tests
was not run.

**Before any real supplementary run (a separate approval):** the §4 items (`test_f4c_final` needs the adapter in its process; classify the
`cw.resources` tests). Set `CW_LINUX_CHROME` to a real ELF browser binary, and generate the fixtures in fresh storage and hash them. If any Mac-only case
cannot run, that run is BLOCKED (L12).

## 7. CW-CLOUD-SUPPLEMENT-02 admission (2026-12-20 04:13 UTC run): BLOCKED before implementation

The brief requires admission to be established before any criteria, change or test. Read-only probes in this session:

| Requirement | Reading | Verdict |
|---|---|---|
| $0 incremental cost now and future | Nothing in the container exposes billing, plan, overage setting or quota. Session usage counts against the account's Claude plan; whether overage billing is enabled is not observable from here. | **Not established** |
| CPU ≤ 1 core, enforced | cgroup v1 `cpu` is read-only (`touch` denied), `cfs_quota_us` = -1, 4 CPUs visible. A per-process `sched_setaffinity` pin is possible but is not a job-wide cgroup ceiling. | Not enforceable job-wide by existing limits |
| Memory ≤ 1 GiB job-wide | Own memory cgroup v1 limit 14,338,207,744 B (13.35 GiB), memsw unlimited, no swap. A child cgroup can be created (one probe `mkdir` was made and immediately removed, empty `tasks`, verified absent), which could enforce 1 GiB, but that is a configuration change the brief did not authorise during admission. | Existing limit too high; stricter bound needs an unadmitted change |
| Storage ≤ 64 MiB all write roots | Per-session disk allowance is not readable; `df` shows the shared 252 GB device (60 GB avail), which the environment notes is misleading. No quota file, `RLIMIT_FSIZE` unlimited and per-file only. | **Not established** |
| PSI | `/proc/pressure/{cpu,io,memory}` present; memory `some avg10=0.00`. | Available |
| Race-safe signalling | `os.pidfd_open` available (Python), `pid_max` 32,768. | Available (relevant to (B) if admitted) |
| Product drift | `git diff a9b7f0e 69bd2b3 -- cw tests autoeval` and `b1f942c..9370434` on the same paths: empty. | No drift |

Disposition: per the brief, STOP. No criteria preregistered, no code changed, no test run, no fixture, discovery or browser. Missing proof: (1) a founder or account-level confirmation that this cloud session cannot incur overage or other charges; (2) authority to create a private memory child cgroup and a size-bounded private tmpfs (mount namespace) as the job-wide memory and storage ceilings, or another stated enforcement source; (3) acceptance that a CPU-affinity pin is a sufficient one-core bound where the cpu cgroup is read-only. Q12, `c751c2b` and F4-B.1 remain FAILED; CW-F4D-REGRESSION-02 remains BLOCKED in cloud; no F4-E.
