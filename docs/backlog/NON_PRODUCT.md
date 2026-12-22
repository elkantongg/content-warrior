# Pull requests 1, 3, 5, 54, 60: audits and test tools (issue #147)

By reading only; nothing from these PRs was run. All five are open drafts and the heads below matched the live PRs on 2026-12-22. Nothing was closed or merged.

| PR | Head | Recommendation |
|---|---|---|
| 1 | `0dbfb8feb834dccf02e5ef95bb88422fd42b6855` | Retire, after noting the two supervisor points |
| 3 | `7d27c0e0fc2368d72054fff1fff06b3447ed0aec` | Combine with 5 |
| 5 | `14746598eb704274b6041588252de390226c6aca` | Combine with 3 |
| 54 | `d3a62b12c76ed943b1c6422b9395a4d9afae969f` | Retire, after carrying over the points below |
| 60 | `200aafd3db86ce5813eccf9d51f8465939492a23` | Retire |

## PR 1: Linux supervised-regression harness and static design
- **Adds:** `cloudreg/` (Linux readings, supervisor adapter, strict runner, checks), run logs, and `docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md`. Its document reports
  20/20 on stand-in processes and says the real suites were never run; not rerun here.
- **Covered:** running the tests on Linux (`.github/workflows/cw-tests.yml`, `office/ci/run.py`); substitute machine readings (`office/ci/sitecustomize.py`, not real
  Mac readings); Mac-only failures (`office/ci/known_linux.json`).
- **Not covered:** process ownership, watchdog and cleanup on Linux; failing on a skip or a wrong test count (`office/ci/run.py` counts skips and still passes).
- **Still useful:** §8 A3 and A4 concern `tests/supervise.py`, which is on main: `Own.signal` identifies a process by start time to the second, and `Guard.close`
  ignores a failed final message to the watchdog and awaits no reply. Both are visible in the source; neither failure has been reproduced.
- **Retire** the code and logs: it serves a run that needs its own admission, and `cw-tests` covers the everyday need.

## PR 3 and PR 5: which tests write into `evidence/`
- **Adds:** `docs/REGRESSION_EVIDENCE_MAP.md` (cause, hazards, checklist) and `_02.md` (writer of each of 150 paths; corrects the checklist).
- **Covered:** cloud runs use a throwaway checkout (`.github/workflows/cw-tests.yml`), so their rewrites do not reach the founder's copy. No file in `office/` or
  `docs/office/` covers a local run on the Mac.
- **Still useful:** the cause of Q12 is still in `tests/run_targeted.py` (it runs in its own checkout, so tests write there); `tests/eval_f2c.py` still names a file
  from the command line. `cw`, `tests` and `autoeval` are unchanged since `a9b7f0e`, the source the maps describe.
- **Combine:** one short note for Mac runs: isolated worktree, before/after hashes of the main `evidence/`, the writer hazards (D1-D5, H1-H4), then the checklist
  as corrected by map 02 §4. Leave out the path-by-path tables; they go stale when tests change and remain readable in PR 5.

## PR 54: integration-readiness inventory of 13 candidates
- **Adds:** `docs/PARALLEL_INTEGRATION_READINESS.md`: heads, unresolved review findings, file overlaps, merge order, targeted test groups, blockers.
- **Covered:** heads, containment and merge conflicts (`docs/backlog/INVENTORY.md`); storage A or B (`docs/backlog/PR_44_45.md`); no venue for browser tests and
  choosing test groups (`.github/workflows/cw-tests.yml` with `office/control.py` runs every module when product code changes).
- **Still useful:** §3 residual review findings per candidate, for later audits (for example the Studio L1 test that can throw, and 7 or 9 analyses in reference
  provenance); §4 note that versions compare changes the shared router in `cw/web/app.js`, so merge it last.
- **Retire** the rest: it is pinned to an older main and its blockers predate the office.

## PR 60: cloud admission contract, second correction
- **Adds:** fail-closed admission rules and authored tests in `cloudharness/`, execution switched off. Its document says 0 tests, syntax checks or discovery ran.
  Its base is the PR 58 branch, not main.
- **Covered:** running tests in the cloud (`.github/workflows/cw-tests.yml`); no charge on a public repository (same file, which skips when private); founder-only
  runs (same file). It does not enforce CPU, memory or storage ceilings, and `cloudharness/` only checks supplied values for them.
- **Still useful:** little. The idea of binding a run to an expected test count could go into `office/ci/run.py` (founder approval needed for `office/`).
- **Retire,** with 56 and 58 decided together, and only after the first point below is recorded.

## Found outside these five (needs a Lead decision)
- PR 54 lists four later product heads that have no PR, so `docs/backlog/INVENTORY.md` does not list them:

| Candidate | Branch (`claude/epic-carson-…`) | Head | Also copied into PR 60's history |
|---|---|---|---|
| Versions compare | `cadmtq` | `aff4bb0d59` | `versions.js` and its test, identical |
| Pinned part navigation | `hw7dz3` | `4d7c40117a` | `inline.js` and its test, identical |
| Project edit guard, second version (after PR 51) | `g0te31` | `4eb78d1bda` | its test, identical |
| Package freshness, second version (after PR 7) | `qx463n` | `526e4e46ac` | no |

- Do not delete those branches. Add them to the inventory.
- `docs/backlog/PR_7.md` audited PR 7's head, not the second version on `qx463n`; its findings need checking against that one.
