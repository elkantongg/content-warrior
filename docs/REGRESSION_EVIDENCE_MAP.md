# CW-REGRESSION-EVIDENCE-MAP-01 — static evidence-write map (no execution)

Static source reading only (cloud, 2026-12-20 UTC). Nothing was run, discovered, generated, restored or probed. Starting main `da58a31`;
product source (`cw/`, `tests/`, `autoeval/`) unchanged since `a9b7f0e` and identical to the unmerged report `0dbfb8f`. Inventory recorded in
source: `tests/run_regression.py:25` `SUITES = (("tests", 1012), ("autoeval", 66))`. This is a checklist against existing criteria
(F4-D.4 §9, E1/E2, Q11, Q12), not a new acceptance gate. Synthetic/fictional data only.

## 1. Root cause in source (why Q12 happened)

| # | Fact | Anchor |
|---|---|---|
| S1 | Every test file resolves its output root from its own file location: `REPO = Path(__file__).resolve().parent.parent`; output folders are `REPO / "evidence/<milestone>"` (OUT/EVID/SHOTS constants, ~80 files). | e.g. `tests/harness.py:13`, `tests/test_f4d4_browser.py:16`, `tests/test_f4c2_browser.py:24` |
| S2 | No test writes to a temporary evidence root; temp dirs (`tempfile.mkdtemp`, harness `--data-dir`) hold app data only. Evidence writes are unconditional on module import location, not on cwd or an output argument. | `tests/test_f4c2_browser.py:49` (data), `:29–31` (`note()` → `OUT`) |
| S3 | `run_regression.py` discovers `REPO / suite` and runs children with cwd `REPO`, where `REPO` is the runner's own checkout. Only the supervisor output folder is an argument. | `tests/run_regression.py:17`, `:70`, `:105` |
| S4 | `run_targeted.py` runs `python -m unittest -c -v tests.<module>` with cwd `rr.REPO` (its own checkout). Started from the main checkout it writes into the main checkout's `evidence/`; this is the Q12 mechanism. Isolation depends solely on *which checkout's runner file* is invoked. | `tests/run_targeted.py:21–31` |
| S5 | Consequence: a worktree run writes only inside that worktree, provided the runner and tests are the worktree's own files and no path inside the worktree is a symlink to the main checkout. The output-folder argument is the one intentional cross-root write. | S1–S4 |

## 2. Matrix — the five s86 files (line-anchored)

| Evidence path | Class (E1 / Q12) | Writer | Path source | Isolation boundary | Witness before / after | Fail-closed condition |
|---|---|---|---|---|---|---|
| `evidence/f4c2/m18_sixty.json` | uncommitted volatile-only version **lost** (Q12) | `test_f4c2_browser` M18, `note("m18_sixty.json", …)` | `:828` → `note()` `:29–31` → `OUT = REPO/"evidence/f4c2"` `:24` | checkout containing `test_f4c2_browser.py` | sha256 of main-checkout file before and after; worktree copy hashed after | main-checkout hash changed, or worktree file absent after a run that passed M18 |
| `evidence/f4c3/x6_sixty_demanding.json` | uncommitted volatile-only version **lost** (Q12) | `test_f4c3_browser` X6 | `:162` via `note = B2.note` `:27`; `B2.OUT = OUT = REPO/"evidence/f4c3"` `:26` | as above (see D2) | as above | as above |
| `evidence/f4d4/i4_approval_dialog.json` | locally modified, restored from `s85_rewrites/` | `test_f4d4_browser` I4 | `:137` → `note()` `:21–23` → `OUT` `:16` | checkout of the test file | as above | as above |
| `evidence/f4d4/s85_i4a_direction_dialog.json` | committed, restored from HEAD | `test_f4d4_browser` I4a | `:173` → same `note()` | as above | as above | as above |
| `evidence/f4d4/x_flow.json` | locally modified, restored from `s85_rewrites/` | `test_f4d4_flow_browser` X | `:239` direct `write_text` to `OUT` `:19` | as above | as above | as above |

## 3. Dynamic or order-dependent write paths (flagged, not complete)

| # | Hazard | Anchor | Effect |
|---|---|---|---|
| D1 | **argv-derived file name.** `eval_f2c.main()` writes `OUT / sys.argv[1]` (default `eval.json`). Called from `test_f2c.py:333` inside the test process, so the name is the *runner's* first argument: `discover` (unittest discover) → `evidence/f2c/discover` (tracked, rewritten in E1); `child` (`run_regression.py` child) → `evidence/f2c/child` (the untracked file of the s86 worktree run); `-c` under `run_targeted.py` → `evidence/f2c/-c` (inferred from `run_targeted.py:31`; not observed). | `tests/eval_f2c.py:22`, `:75–77` | File name depends on the launcher; a post-run "unexpected files" check must allow exactly one of these and report it, not ignore `evidence/f2c/` |
| D2 | **Cross-module mutation.** `test_f4c3_browser` sets `B2.OUT` on module `tests.test_f4c2_browser`. Under `discover -s tests` (no `tests/__init__.py`), discovery imports `test_f4c2_browser` as a different module object, so M18 still writes to `f4c2/`. If both are ever run in one process under the `tests.` names (e.g. `-m unittest tests.test_f4c2_browser tests.test_f4c3_browser`), f4c2 notes written after the f4c3 import land in `evidence/f4c3/`. `run_targeted.py` runs one module per process, so it is not affected. | `tests/test_f4c3_browser.py:20`, `:26` | Order/launcher-dependent destination; run modules separately or check both folders |
| D3 | **Screenshots are not gated uniformly.** Some files capture only with `CW_CAPTURE=1` (e.g. `test_f4c2_browser.py:157–159`); 82 tracked PNGs were nevertheless rewritten in E1 and in the s86 worktree, so other files capture unconditionally. Which files capture unconditionally was not enumerated here. | E1 summary; `test_f4c2_browser.py:3` | Expect binary rewrites; compare by hash list, not by content |
| D4 | **Home-directory reads.** `test_f4b0.py:428` reads `~/CW-F4B/preflight/names.json` (founder-only, read); `test_f4c_final.py:249` references a `~/Library/...` binary (read/identify); `test_w1e.py:114`, `autoeval/test_f3h2a.py:264`, `autoeval/test_f3h2a1.py:105–111` use `Path.home()` as a scrubbing term. No home *write* found by this grep; not proved absent. | anchors at left | Read-only exposure; out of evidence scope |
| D5 | **Fixture regeneration.** `experiments/005-reference-intelligence/make_fixtures.py:176`, `:192` rewrites tracked `media/ground_truth.json`. No test was found calling it; the regression copies the five gitignored `.mp4` fixtures unchanged (`evidence/f4d4/full_regression/copied_inputs_sha256.txt`). | anchors at left | Do not regenerate; if regenerated, ground truth must be rehashed with the media |
| D6 | **Not covered by grep.** Writes via helpers with computed paths, subprocess children (`tests/test_f4d3.py:651–659`, `tests/test_f4d3r.py:349–354` take a path argument), Chrome profiles/downloads and `cw` server data dirs were not traced to completion. The s86 worktree observation (147 tracked + 1 untracked changed) is the only empirical bound, at `c751c2b`. | — | Completeness is claimed only through the post-run whole-tree comparison, not this list |

## 4. Hypothetical checklist for the separately authorised Mac regression (not run; founder gate unchanged)

Preflight (all read-only except creating the new worktree and output folder):
1. **Frozen SHA:** record the exact commit to test; `git rev-parse HEAD` in the new worktree equals it; worktree `git status --porcelain` empty before copying inputs.
2. **Unique roots:** new detached worktree path and new output folder, both absent beforehand (`run_regression.py:96` `mkdir(parents=True)` already refuses an existing folder; the worktree path must be checked separately). Neither may be, or contain, a symlink into the main checkout; resolve both with `realpath` and require they are outside `<main>/evidence`.
3. **Main checkout witness:** sha256 list of every file under `<main>/evidence` plus `git status --porcelain=v1 -z` and `git diff --binary` hash, taken before (as Q12 requires). Includes the 135/147 pre-existing modifications.
4. **Existing worktree and patch:** `../cw-regression-c751c2b` status and per-file hashes recorded; local `changes.binary.patch` sha256 equals the recorded `b00b7b09…` prefix (full value only in local evidence); neither is touched or removed.
5. **Fixtures:** the five `.mp4` hashes equal `copied_inputs_sha256.txt`; tracked `ground_truth.json` byte-identical to the tested commit; nothing else copied.
6. **Runner identity:** invoke `<new worktree>/tests/run_regression.py` by absolute path with cwd = new worktree; assert `REPO` printed/derived equals the worktree (S3). Never use `run_targeted.py` from the main checkout for this run.
7. **Inventory:** discovery in the worktree gives `tests` 1,012 and `autoeval` 66 (must equal `SUITES` at the frozen SHA; `run_regression.py:73–75` aborts on mismatch).

Post-run:
8. **Main checkout:** sha256 list and porcelain status identical to step 3 (Q12 criterion). Any difference = FAIL; no restore without founder decision.
9. **Worktree changes:** list every tracked change and every untracked file; classify against D1 (exactly one `evidence/f2c/<argv>` expected), D3 (PNG) and E1 classes; anything outside `evidence/` or outside the worktree is a fail-closed finding.
10. **Per-suite outcome:** from `<suite>_summary.json` (`run_regression.py:77–80`): `expected == run`, `failures`, `errors`, `skipped` (with reasons), `unexpected`, `stopped_early`; plus supervisor `exit`, `complete` and verified ending from `run.json` (`:113`). **Runner omissions:** the summary does not list `expectedFailures`, and `wasSuccessful()` (`:81`) treats them as success; at `a9b7f0e` no test uses `@expectedFailure` (only a docstring mention, `tests/test_w1f_d_findings.py:6`), so this is a latent gap: recount at the frozen SHA. Skips are recorded with reasons; 29 files contain skip conditions, so `skipped` must be empty or each reason accepted, otherwise the run is not complete. Any added validation beyond the summary is for the founder to approve, not an existing criterion.
11. **Cleanup:** supervisor guard report shows only the suite's own process tree ended; no Chrome profile, server or temp dir left (F4-C closeout O1–O9).
12. **Manifest:** one JSON beside the run: frozen SHA, worktree path, runner path, `SUITES`, input hashes, step-3 and step-8 hash-list hashes, worktree change list hash, per-suite summary hashes, start/end UTC, and the admission readings file. Provenance = paths plus sha256; no client data.

## 5. What cannot be proved from committed data
- **Q12 lost bytes:** the prior uncommitted `m18_sixty.json` and `x6_sixty_demanding.json` existed in no commit or copy; they cannot be recovered or verified. Their class ("only volatile values") rests on the earlier read-only classification. Q12 stays FAILED.
- **Local availability:** existence and hashes of the Mac worktree, the 72.6 MB binary patch, the five fixtures and the 135/147 dirty files cannot be checked from the cloud.
- **Completeness of write sites:** §3 D6. Only a post-run whole-tree comparison on the Mac can bound writes; source reading cannot.
- **Unconditional screenshot writers** (D3) and **home writes** (D4) are not enumerated or excluded.

No essential proof for *this static map* needed the original machine; the checklist itself can only be executed there, under the existing founder gate.
