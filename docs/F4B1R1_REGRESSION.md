# F4-B.1R.1: the one approved offline regression

**Status: run once, passed 700/700 and 66/66** (2026-12-16). Independently reviewed at `e4c0c3d` and accepted for offline engineering (session 67). The founder approved **one** full run; it is used. The plan was fixed before the run (`73c634c`).

## Plan
- **Code under test:** `a6e19a5`. Since then only documents and `tests/run_regression.py`, the monitor, were added.
- **Inventory:** 700 tests in `tests/` (73 files, F4-B.1R.1 included), then 66 in `autoeval/`. No load errors. A different count ends the run.
- **Command:** `python3 tests/run_regression.py run evidence/f4b1r1/regression`. It uses the discovery and order of `python3 -m unittest discover -s tests -v`, then `-s autoeval`, one after the other.
- **To start:** Resolve, its script host and Ollama not running; memory pressure normal; thermal 0; swap at most 2 GiB; at least 20 GiB free.
- **During:** a reading before every test, and one every 2 s from a separate process. Programs are listed about every 30 s.
- **It ends at once on:** pressure not normal, thermal above 0, swap above 3 GiB, less than 20 GiB free, a failed reading, 10 s without one, Resolve or Ollama appearing, 30 minutes for `tests` or 15 for `autoeval`.
  No further test starts. The running test gets 20 s, then the process started here is interrupted. No other program is touched.
- **Pass:** 700/700 and 66/66, with every skip listed. A failure stays a failure and is not rerun. A run that ended early is *incomplete*, not passed.
- **Kept:** full output, time per test, failures, skips, all readings (`evidence/f4b1r1/regression/`). Evidence files that old tests overwrite are put back.
- The monitor itself was tried on four made-up tests: pass, failure, stop between tests, stop during a hanging test.

A reading before each test is not a reading before each heavy call inside a test. The 2 s readings cover those.

## Start attempt, 2026-12-16: not started
Pressure normal, thermal 0, swap 1.15 GiB, 206 GiB free. **Resolve (with its script host) and Ollama were running.** They belong to the founder and were not closed. No regression test was run; the approved run is unused.

Two more start checks the same night were refused because Ollama was still running. The founder then quit it.

## Result, 2026-12-16
One run at `73c634c` (product code and tests as in `a6e19a5`), about 01:28 to 01:43. Nothing was rerun.

| Suite | Run | Failed | Errors | Skipped | Time |
|---|---|---|---|---|---|
| `tests` | 700/700 | 0 | 0 | 0 | 619 s |
| `autoeval` | 66/66 | 0 | 0 | 0 | 320 s |

- **Readings:** one before each of the 766 tests, and 471 by the monitor with at most 2.06 s between them. All: pressure normal, thermal 0, swap 1.14 GiB, at least 206 GiB free. No stop condition was met.
- Resolve and Ollama were not seen at the start of either suite or in the checks about every 30 s; a short start in between would be missed.
- The longest test took 52.412 s (`autoeval`, `test_f3h11` `test_k3`); the longest in `tests` took 37.477 s. *Corrected in session 67: this line gave only the 37 s of `tests`.* Output, times and readings: `evidence/f4b1r1/regression/`. Evidence files that old tests overwrote were put back.
- **What it shows:** the offline behaviour on the FAKE Resolve, synthetic clips and simulated model replies. **Nothing about live Resolve.** `test_a7` passed here once; its cause and correction are in `docs/F4B1R1_ACCEPTANCE.md`.
- One side effect of the monitor: `tests/eval_f2c.py` names its output after the first command word, so it wrote `evidence/f2c/child` instead of `discover`. The stray file was removed; no test result depends on it.

## Residual concern from the independent review
Heavy native operations must have a fresh resource reading immediately before dispatch, also after waiting for a lock.
**Read in the code, not corrected here:** for heavy bridge operations `_run` takes its reading *before* `_run_sent` waits up to 5 s for the bridge lock and then makes further checks. Nothing reads again between the lock and
the call. So the concern applies. It is open, and nothing about it is verified live.
**Mandatory before any live run** (review, session 67): a fresh reading after the lock is acquired and before dispatch.

## Still live only
Render cancellation is unverified. Blocked system calls are left behind, not interrupted. A database commit in progress is not interrupted. Monitoring has gaps between readings and does not see inside Resolve.
**F4-B.1 stays FAILED; S1 and S5 are unresolved.** A passing regression does not requalify the live experiment.
