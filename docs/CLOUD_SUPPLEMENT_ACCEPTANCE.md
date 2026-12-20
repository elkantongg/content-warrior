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

## 8. CW-STATIC-CLOSEOUT-01 (2026-12-20 16:13 UTC run): static remediation design and coverage matrix

Static source inspection only. No tests, discovery, fixtures, browser, installs or host probes were run, and no executable code was changed. Nothing here
is executable, tested or accepted. Baseline: main `1d5cccd` (contains receipt `9734614`). Branch `claude/epic-carson-ujuyt0` = `8a2c256` + main.
Drift: `git diff a9b7f0e 1d5cccd -- cw tests autoeval` empty; `git diff 69bd2b3 HEAD -- cloudreg tests cw autoeval` empty. Line anchors are at `69bd2b3`
(cloudreg) and `1d5cccd` (cw, tests, autoeval). CW-CLOUD-SUPPLEMENT-02 stays BLOCKED at admission; every test below needs that admission first.

### 8A. Corrective design for the CW-CLOUD-SUPPLEMENT-01 review findings

**A1. Invalid metrics** (`cloudreg/linux_resources.py:128` `_unreadable`, only `is None`).
- Replace with `_invalid(r)`: for every key in `KEYS`, require `type(v) in (int, float)` (bool refused) and `math.isfinite(v)`. Ranges: PSI keys
  `0 <= v <= 100`; `mem_total > 0`; `0 <= mem_avail <= mem_total`; `swap_used >= 0`; `0 < cg_limit`; `0 <= cg_used <= cg_limit`; `free >= 0`;
  `write_bytes >= 0`. Return the first `"reading invalid: key=value"`; `start_problem` (`:138`) and `stop_problem` (`:161`) call it first. `stop_problem`
  also runs `_invalid(base)` (today `:176` only checks `base["swap_used"] is None`).
- `_psi` (`:47`): require all four of some/full × avg10/avg60 parsed; a missing line or token is `ValueError` (caught at `:98`/`:103`, key stays None,
  then refused). `_meminfo` (`:59`): refuse `SwapFree > SwapTotal` and `MemAvailable > MemTotal`.
- Fail-closed: any invalid value stops or refuses; no clamping or default.
- Oracle (fabricated dicts, no process): NaN, ±inf, -1, 101 for each PSI key; `True`; `"1"`; `mem_avail > mem_total`; `cg_used > cg_limit`;
  `cg_limit = 0`; base with NaN swap. Each must give a non-None `start_problem` and `stop_problem`; the S-suite valid reading must still give None.

**A2. Unreadable traversal and all-write-root accounting** (`folder_bytes` `:73`, `readings` `:122`, out only).
- `folder_bytes(paths)`: `os.walk(p, onerror=raise_, followlinks=False)`; any walk error returns None (refused). Count every entry with `os.lstat`
  using `st_blocks * 512` (allocated, catches sparse) plus directory entries; tolerate `FileNotFoundError` on a file's `lstat` only (deletion cannot add
  bytes). Cap stays (None after `cap` entries).
- New `job_roots(job)` = `{job/out, job/tmp, job/home, job/cache, job/pycache, job/checkout}` under one job root that must not exist before the run.
  New `job_env(job)` sets `TMPDIR/TMP/TEMP`, `HOME`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME`, `PYTHONPYCACHEPREFIX` into those roots; `readings` reports
  `write_bytes = folder_bytes(job_roots(job))` (rename of `out_bytes`; L4/L5 limits unchanged in value, or re-preregistered if the 64 MiB package cap applies).
- Detective outside-root check (not preventive): before and after each suite, (a) `git -C <main checkout> status --porcelain --untracked-files=all`
  and a hash list of tracked evidence must be identical; (b) new entries in the system temp dir owned by this uid must be none. Any difference fails the
  run (records the paths, deletes nothing).
- Optional defence in depth: `resource.setrlimit(RLIMIT_FSIZE, 64 MiB)` in the child `preexec_fn` (stdlib, no host change). Per file only.
- Oracle: tree with sparse file (blocks counted, not size); injected walk error via a patched `os.scandir` raising `PermissionError` (chmod is not
  a valid oracle: the container runs as root); symlink loop not followed; bytes written to `job/tmp` and `job/checkout` both counted; a file written
  to the main checkout during a stand-in suite fails (a).
- **Remaining constraint:** sampled stops are not hard ceilings. A hard job-wide memory/storage/CPU bound needs the unadmitted child cgroup and
  size-bounded tmpfs (§7 (2)) or an external sandbox. Without it a burst between samples can exceed the cap; this must stay a stated limit.

**A3. Process identity: full start tick, race-safe signals** (`cloudreg/linux_supervise.py:48–52` truncates `ticks // hz`; original `Own.signal`
`tests/supervise.py:169–182` compares `seconds(row.start)` from `ps lstart` then `os.kill`).
- Adapter replaces `S.listing` with `proc_listing()` reading `/proc/<pid>/stat` directly: `Row(ppid=f[3], pgid=f[4], state=f[2], start="tick:%d" % f[21],
  name=comm)` (fields after the last `)`); raises like the original (`tests/supervise.py:38–47`) when `/proc` cannot be read or its own pid is absent.
  `facts()` returns `start="tick:%d"` from the same field; `S.seconds` becomes identity for that key. Every original comparison
  (`Own.look :133`, `Own.signal :172`) then compares exact ticks, and `ps` is no longer used.
- `S.Own.signal` replaced in the adapter: `fd = os.pidfd_open(pid)` (ProcessLookupError → False), then re-read `facts(pid)`; send only if
  `f.start == row.start` and the existing kind check passes, via `signal.pidfd_send_signal(fd, sig)`; always close fd. The pidfd pins the process,
  so identity checked after opening it cannot be a reused pid. `_end`'s `os.kill(p.pid, …)` (`:478`) stays: the unreaped child's pid cannot be reused.
- Fail-closed: `load()` raises if `os.pidfd_open` or `signal.pidfd_send_signal` is missing or returns ENOSYS; the runner then refuses to start.
- Oracle (only stand-in processes started by the test): Row with the right pid and seconds but a tick off by one → `signal` returns False and the
  stand-in still runs; stand-in exits between open and send → False, no exception; `"Thu Jan  1 00:00:00 1970"` seen entry (`tests/test_f4c_final.py:233`)
  still treated as another process; an unrelated stand-in in its own session is spared and listed.

**A4. Watchdog final acknowledgement** (`tests/supervise.py:249–268` `Guard.close` suppresses the `done` write error and never hears back; the run loop
`:390` can end with zero `tell` for a fast child, so watchdog death before success is invisible).
- Adapter `AckGuard(S.Guard)`, installed as `S.Guard` (looked up by `S.run` at call time). `close(done=True)`: `tell(done=True)` without suppressing
  OSError; then `confirm("done-ack", 5.0)`; record `ACKS[str(report)] = True` only on that line; else False. `close(done=False)` unchanged.
- Adapter `__main__` guard branch (`cloudreg/linux_supervise.py:128–131`): after `S.guard(...)` returns normally and no report file exists, write
  `done-ack` to stdout. A watchdog that died, was killed or took over never writes it.
- Runner gate: `complete_linux(d) = S.complete(d) and ACKS.get(report) is True and d["exit"] == 0`.
- Oracle: watchdog SIGKILLed while a 0.1 s stand-in child runs → no ack → not complete; watchdog SIGSTOPped through the end → confirm times out →
  not complete; monitor killed (existing S9) still taken over; normal stand-in → ack True. Caps: ≤ 10 s per case.

**A5. Strict summary, counts, exit and ending** (`cloudreg/run_linux.py:76–84`, `:142–146`).
- `strict(summary, suite, inventory, run_id)` never raises: JSON or key errors return `(False, "malformed summary: …")`. Require exact types; `expected
  == inventory[suite]` where `inventory` comes from the tested commit (`git show <sha>:tests/run_regression.py`, `ast.literal_eval` of `SUITES`), not
  from the summary or the runtime module; `discovered == run == expected`; empty `load_errors`, `failures`, `errors`, `skipped`, `expected_failures`,
  `unexpected`; `stopped_early is False`; `summary["run_id"] == run_id` (a nonce passed to the child by env, written into the summary at `:109`).
- Loop (`:142–145`): `complete = complete_linux(d) and ok`; break on anything else. Final (`:146`): `d.get("exit") == 0` (a not-started entry has no
  `exit` key and raises `KeyError` today). Wrap each suite in `try/finally` so `run.json` always records an outcome, including runner errors.
- Oracle (fabricated summaries/stand-ins): discovered 1011 of 1012; expected field 5 with inventory 1012; missing `skipped`; `"run": "5"`; invalid
  JSON; stale run_id; first suite exit 1 with an otherwise perfect summary → second suite never starts and result 2; not-started last suite → 2, no raise.

**A6. Prerequisite provenance and isolated roots** (`prerequisites` `:51–66`; `main` uses `REPO = HERE.parent` `:21`).
- Check every `git` return code; `status --porcelain --untracked-files=all` must be empty (untracked code can enter discovery). Require the checkout to
  be `job/checkout`, a fresh clone at the tested SHA (`rev-parse --show-toplevel` equals it; it is not the founder/main checkout path). Hash
  `ground_truth.json` and require it equals the committed blob (`git hash-object` vs `git rev-parse <sha>:experiments/005-reference-intelligence/media/ground_truth.json`);
  record new fixture hashes as non-Mac provenance. Require a committed harness self-test result whose recorded code SHA equals the current `cloudreg/`
  tree hash; missing or mismatched → refuse before any real suite.
- Oracle: temp git repo in scratch with an untracked `.py` → refused; failing `git` (bad dir) → refused; ground truth edited by one byte → refused;
  runner pointed at the main checkout → refused; job root pre-existing → refused.

**A7. New finding N1 (fidelity): runner rebinds `RR.problem`** (`cloudreg/run_linux.py:90`). `tests/test_f4c_final.py:284–287` patches `rr.read` and
calls `rr.problem`; under the runner it would get the Linux lambda, which ignores `rr.read`, so the test would exercise different logic. Fix: a
`LinuxResult(RR.Result)` with its own `startTest` reading (same log and stop semantics, `tests/run_regression.py:55–65`); leave `RR.problem` untouched.
Oracle: after `child()` setup, `RR.problem is` the original function; a stop reading still marks the next test skipped and stops.

### 8B. Source-level coverage matrix (§4 items)

| Item | Source evidence | Static verdict | Needs |
|---|---|---|---|
| `tests/test_f4c_final.py` import | `:19` `import supervise as S` | Loads in the runner child: the adapter is registered first (`run_linux.py:26`) | Linux |
| its macOS paths | `:238`, `:366` names only; `kind()` matches `short(name)` in `NEVER` | Portable | Linux |
| its `rr.problem` case | `:284–287` | Wrong under current runner (N1); portable after A7 | Linux + A7 |
| its MONITOR subprocess | `:309–314` fresh `python` with `tests/` first on `sys.path`, `import supervise` → original → `LIB.proc_pidpath` AttributeError at import (`tests/supervise.py:62`, `:82`) | **Fails on Linux** unless every child Python preloads the adapter (e.g. `sitecustomize` via `PYTHONPATH`); that is an environment injection needing its own preregistered fidelity criterion | decision |
| Browser cases | 25 files use `Path(CHROME).exists()` (24 browser files plus `test_w1a.py` once); `CHROME` is macOS Google Chrome (`tests/harness.py:14`); import names `harness` and `tests.harness` both used (e.g. `test_f2c_browser.py`, `test_f4c2_browser.py`) | Skip on Linux → L8 fail. Runner patches both copies (`run_linux.py:91–98`). The only no-install binary is Playwright Chromium (`/opt/pw-browsers/chromium`), not Google Chrome: equivalence of flags, profile and helper processes is unestablished | Linux browser decision |
| `cw.resources` real reading | `tests/test_f4b0.py:59–60` asserts real `rs.readings("/")` all non-None; on Linux `memory_pressure`, `thermal_level`, `swap_used` return None (`cw/resources.py:58–89`) | **Mac-only; fails on Linux**, cannot pass without changing the test or substituting `cw.resources` (both weaken) | Mac |
| other `cw.resources` cases | `test_f4b0.py:37–48, 407–408`, `test_f4b1r.py:37–86`, `test_f4b1r1.py:35–90` use fabricated readings or patched `rs.readings`; `test_f4b1r.py:139` uses `self.E.readings` (default `cw/editing.py:579` is replaced "in tests only") | Likely portable; `:139` needs discovery/execution to confirm | Linux, after discovery |
| Fixtures | `experiments/*/media/*.mp4` gitignored (`.gitignore:11`); `ground_truth.json` committed; `test_w1b_analysis.py:41` skips without the five `.mp4`; `test_w1b.py:27` uses three | Without regeneration: skips → L8 fail. Regeneration needs ffmpeg and a run of `make_fixtures.py`; bytes never match the Mac originals | Linux + regeneration authority |
| `autoeval/host.py` | `/usr/sbin/sysctl` (`:16–19`), `mac_ver` (`:38`); only test user `autoeval/test_f3h2a1.py:119` passes the file to `sanitize_log` | Portable as far as static reading shows | Linux |
| Mac-only by nature | thermal admission, Resolve, Ollama, Q11/Q12, binary patch, `../cw-regression-c751c2b` | Not reproducible in cloud | Mac |

**Conclusion.** A Linux supplement cannot honestly be complete: `test_f4b0.py:59` must fail on Linux, and under L8 one failure fails the suite. The
MONITOR case and the browser cases are each blocked on an unmade fidelity decision. Honest options: (1) keep L8 and report the supplement as
"not complete by design", naming the Mac-only residue, or (2) preregister a separate labelled partial criterion that lists the excluded cases ahead
of time and never counts as the regression. Either way CW-F4D-REGRESSION-02 on the Mac stays the only path to a complete run. Option (2) is a gate
change and needs founder approval; not proposed as accepted.

### 8C. Ordered patch/test queue (each independent; all blocked on execution admission)

| # | Task | Smallest safe proof | Platform |
|---|---|---|---|
| Q1 | A1 metric validation | fabricated-dict unit tests, no process, < 5 s | any Python |
| Q2 | A2 accounting, job env, outside-root check | ≤ 1 MiB scratch tree, patched `os.scandir`, one stand-in writer | any POSIX |
| Q3 | A5 strict/loop + A6 provenance | fabricated summaries, scratch `git init` repo | any POSIX |
| Q4 | A7 `LinuxResult` | in-process unit test | any Python |
| Q5 | A3 `/proc` listing, tick identity, pidfd | owned stand-in sleepers only, ≤ 10 s | Linux |
| Q6 | A4 final ack | owned stand-in watchdog/child, ≤ 10 s per case | Linux |
| Q7 | MONITOR preload and Linux browser decisions | criteria only, then founder decision | — |
| Q8 | discovery-only classification of both suites | requires separate authority (real discovery) | Linux |

**Alternative if cloud admission stays unavailable:** Q1–Q4 are plain Python and could run on the Mac as a targeted run of seconds under the
existing targeted-test rules, if the founder authorises it. Q5–Q6 need Linux. A per-job fresh VM (for example GitHub Actions on this private repo)
would give natural write-root isolation, but $0 depends on the account's included minutes and spending limit, which is not observable here: it
needs founder confirmation before any use. No option here is approved.
