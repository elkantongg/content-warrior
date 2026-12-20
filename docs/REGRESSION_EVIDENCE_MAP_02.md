# CW-REGRESSION-EVIDENCE-MAP-02 — historical coverage correction (static, no execution)

Static reading of committed files only (cloud, 2026-12-20 UTC). Nothing was run, discovered, generated, restored, probed or
uploaded. Baseline main `de0f5d5`; builds on the unmerged MAP-01 report `7d27c0e` (`docs/REGRESSION_EVIDENCE_MAP.md` on
`claude/epic-carson-qnikrg`, PR #3), which is preserved unchanged. Product source unchanged since `a9b7f0e`. This is a checklist
against existing criteria (F4-D.4 §9, E1/E2, Q11, Q12), not a new gate. Q12, F4-B.1 and the historical full regression stay FAILED.

Sources read: `evidence/f4d4/integrity/modified_evidence.json` (E1, 135 entries, inspected at `5679079`);
`evidence/f4d4/full_regression/results.json`, `worktree/status.txt`, `worktree/worktree_file_hashes.txt`, `worktree/diffstat.txt`,
`worktree/q11_recovery.txt` (prior isolated run at `c751c2b`). Counts below are computed from those files by set comparison of path strings.

## 1. Reconciliation: E1 (135) vs prior worktree run (147 tracked + 1 untracked)

| Set | Count | Paths |
|---|---|---|
| E1 manifest (main checkout dirty files at `5679079`, outside `f4d4`) | 135 | — |
| Worktree run, tracked modified (`status.txt` ` M`) | 147 | — |
| Worktree run, untracked (`??`) | 1 | `evidence/f2c/child` |
| E1 ∩ worktree tracked | **133** | 82 PNG + 51 JSON/text |
| E1 only | 2 | `evidence/f2c/discover`, `evidence/f2c/tests.test_f2c` (both argv-named, §3 H1) |
| Worktree only (tracked) | 14 | 9 × `f4d4/` (see below), `f4c1/m7_direct_sql.json`, `f4c1r/r3_hostile.json`, `f4d1r/r1_query_plans.json`, `f4d1r/r2_r3_query_plans.json`, `f4d3r/repro_f3c.json` |
| Distinct paths across both (tracked + untracked) | **150** | 135 + 14 + 1; never add 135 + 148 |

- `results.json` records `overlap_with_main_modified: 140`. 140 = 133 + the 7 `f4d4` files that E1's own
  `recheck_after_s85_runs.d4_tracked_rewritten_by_s85_runs` lists as dirty in main (`i1_plan_preview`, `i2_board_preview`,
  `i2_direction_preview`, `i4_approval_dialog`, `u1_u5_applied_once`, `u3_other_operation`, `x_flow`). Consistent, but the main-side
  list at run time is not committed as a file; 140 is reconciled by arithmetic, not by a committed path list (**unknown residue**).
- The other 2 worktree-only `f4d4` files (`s85_i3a_permissions.json`, `s85_i4a_direction_dialog.json`) and the 5 non-`f4d4` files were
  not dirty in main at E1 time. Why the 5 non-`f4d4` files were absent from E1 is not recorded (likely those tests were not re-run in
  main before `5679079`); **unknown**, not inferred further.
- E1 classes for the 133 overlap: 82 screenshot, 51 JSON/text. The 2 E1-only are class "text output re-written". The 15 worktree-only
  have no E1 class (the run did not classify).
- Q11 (`q11_recovery.txt`): 148/148 hashes recovered from the binary patch `b00b7b09…ce59b` (72,569,221 B) without the worktree. That
  proves recoverability of the *worktree* changes, not of main-checkout bytes; Q12 lost bytes remain unrecoverable.

## 2. Path-group → writer map (all 150 paths; line anchors at `de0f5d5`)

All writers resolve their root from their own file (`REPO = Path(__file__).resolve().parent.parent` or equivalent; MAP-01 S1).
"E1/W" = count in E1 / in worktree run. "Gate" = environment condition on the write.

### 2a. Screenshots (82 PNG; identical set in E1 and worktree run)

| Folder `screenshots/` | E1/W | Writer (constant → capture call) | Gate |
|---|---|---|---|
| f2c | 2/2 | `test_f2c_browser.py:18` SHOTS | none |
| f3c | 4/4 | `test_f3c_browser.py:19` | none |
| f3c1 | 2/2 | `test_f3c1_browser.py:19` | none |
| f3d | 3/3 | `test_f3d_browser.py:19` | none |
| f3e | 3/3 | `test_f3e_browser.py:18` | none |
| f3i | 3/3 | `test_f3i_browser.py:19` | none |
| f4a | 3/3 | `test_f4a_browser.py:18` | none |
| w1_5 | 11/11 | `test_w1_5_browser.py:25` OUT → `:66` helper | none |
| w1f | 5/5 | `test_w1f_browser.py:24` → `:72` helper | none |
| w1f_c | 4/4 | `test_w1f_c_browser.py:22` | none |
| w1f_d | 4/4 | `test_w1f_d_browser.py:22` | none |
| w2a | 6/6 | `test_w2a_browser.py:23` | none |
| w2b | 8/8 | `test_w2b_browser.py:25` → `shot()` `:69–71` | none |
| w3b | 9/9 | `test_w3b_browser.py:21` → `shot()` `:44–46` | none |
| w3c | 6/6 | `test_w3c_browser.py:21` → `shot()` `:42–43` | none |
| w4a | 2/2 | `test_w4a_browser.py:18` | none |
| w4b | 3/3 | `test_w4b_browser.py:23` | none |
| w4c | 4/4 | `test_w4c_browser.py:17` | none |
| **Total** | **82/82** | 18 unconditional browser writers | — |

Gated (wrote nothing in either run, as expected): `test_f4c2_browser.py:155–156`, `test_f4c3_browser.py` (via B2 `shot`),
`test_w1d_browser.py:32`, `test_w1e_browser.py:27` (`CW_CAPTURE == "1"`). This closes MAP-01 D3 for the committed tree: per-file
`screenshot(` calls were checked in all 37 `tests/*browser*.py`: 21 have one (18 unconditional above + 3 gated), 16 have none (`test_f4c3_browser` captures through B2).

### 2b. JSON / text (51 overlap + 2 E1-only + 14 worktree-only tracked + 1 untracked = 68)

| Group | E1/W | Writer anchors (write call) | E1 classes (count) |
|---|---|---|---|
| f2c argv files | 2/0 + 1 untracked | `eval_f2c.py:22` OUT, `:76` `sys.argv[1]`; called from `test_f2c.py:333` | text re-written (2); see H1 |
| f2d | 2/2 | `test_f2d.py:308` z10, `:337` z14 | content 1, volatile 1 |
| f2d1 | 1/1 | `test_f2d1.py:268` | volatile 1 |
| f3c1 | 1/1 | `test_f3c1.py:210` (OUT via `ROOT`, `:24`) | content 1 |
| f3d | 1/1 | `test_f3d.py:390` | content 1 |
| f3f | 2/2 | `test_f3f.py:211`, `:699` | volatile 2 |
| f3h | 1/1 | `autoeval/test_f3h.py:698` (also EVID in `test_f3h11.py:31`, `test_f3h2a.py:27` = `HERE.parent`) | volatile 1 |
| f4c1 | 0/1 | `test_f4c1.py:1007` → `note()` `:56–58` | — |
| f4c1r | 0/1 | `test_f4c1r.py:275` `T.note("../f4c1r/r3_hostile.json")` — **relative traversal** through test_f4c1's OUT; skipped only if `CW_SMALL_ONLY` (`:233`) | — |
| f4c2 | 1/1 | `test_f4c2_browser.py:828` | volatile 1 (Q12 lost) |
| f4c3 | 1/1 | `test_f4c3_browser.py:162` via mutated `B2.OUT` `:26` | volatile 1 (Q12 lost) |
| f4d1 | 6/6 | `test_f4d1.py:174, 208, 338, 399, 417`; `test_f4d1_browser.py:105` | content 4, volatile 2 |
| f4d1r | 0/2 | `test_f4d1r.py:146` computed name `f"{name}_query_plans.json"` → `note()` `:25–27` | — (dynamic name, H2) |
| f4d2 | 5/5 | `test_f4d2.py:95, 387, 430, 759`; `test_f4d2_browser.py:149` | content 4, volatile 1 |
| f4d2r | 7/7 | `test_f4d2r.py:206, 266, 316`; `test_f4d2r_browser.py:263, 297, 309, 329` | content 5, volatile 2 |
| f4d3 | 10/10 | `test_f4d3.py:298, 375, 430, 509, 542, 580, 643, 805`; `test_f4d3_browser.py:290, 312` | content 9, volatile 1 |
| f4d3r | 4/5 | `test_f4d3r.py:437, 545`; `test_f4d3r_browser.py:56, 75`; worktree-only `test_f4d3r_repro.py:115` | content 3, volatile 1 |
| f4d4 | 0/9 | `test_f4d4.py:97, 141, 287, 325, 344`; `test_f4d4_browser.py:137, 173`; `test_f4d4_flow_browser.py:239`; `test_f4d4s_repro.py:93` | — (7 dirty in main per s85 recheck) |
| w1_5 | 4/4 | `test_w1_5.py:242, 369, 460`; `test_w1_5_browser.py:311` | content 1, volatile 3 |
| w1f | 1/1 | `test_w1f.py:192` | volatile 1 |
| w2a | 2/2 | `test_w2a.py:683, 784` | content 2 |
| w3b | 1/1 | `test_w3b.py:33` (path built inline) | content 1 |
| w3c | 1/1 | `test_w3c_browser.py:162` (inline path) | volatile 1 |

Check: overlap JSON = 51 (sum of overlapping rows), E1 classes 32 content + 19 volatile + 2 text = 53 non-PNG E1 entries
(51 overlap + 2 argv). Every one of the 150 paths has a source anchor except the argv name values, which are launcher-dependent (H1).

## 3. Hazards beyond MAP-01 (static)

| # | Hazard | Anchor | Class |
|---|---|---|---|
| H1 | argv-named `evidence/f2c/<argv1>`: observed `discover` (unittest discover), `tests.test_f2c` (`-m unittest tests.test_f2c`), `child` (supervisor child). Three distinct historical files; a post-run check must expect exactly one new or changed name matching the launcher. | `eval_f2c.py:76` | persistent, launcher-dependent |
| H2 | Computed names: `f4d1r` `f"{name}_query_plans.json"`; MAP-01 D6 helpers still not traced. | `test_f4d1r.py:146` | persistent, dynamic |
| H3 | Relative `..` in a note name escapes the writer's folder (`f4c1` → `f4c1r`). Stays inside `evidence/` here, but proves note names are not confined to their folder. | `test_f4c1r.py:275` | persistent, cross-folder |
| H4 | **Unrecorded environment inputs.** Runners set no environment: `CW_CAPTURE` (4 gated screenshot writers) and `CW_SMALL_ONLY` (skips `r3_hostile` and possibly others) are inherited from the launching shell. Neither run's committed evidence records them. Different values change both the write set and the skip set. | `run_regression.py`, `run_targeted.py`, `supervise.py` (no `environ` match) | input identity gap |
| H5 | Cross-module `B2.OUT` mutation (MAP-01 D2) — static inference only. | `test_f4c3_browser.py:26` | launcher-dependent |
| H6 | Transient writes (temp app data, Chrome profiles, server data dirs, subprocess children `test_f4d3.py:651–659`, `test_f4d3r.py:349–354`) and any write outside the repo tree. | MAP-01 D6 | **unknown**; not detectable by a tree diff |

Witness classes (correcting MAP-01 S1/S5 overstatement):
- **Persistent-write detective witness** (exists): before/after per-file hash lists and porcelain status detect retained changes
  inside the hashed tree. They do not detect transient, outside-tree, or overwritten-then-restored writes.
- **Preventive isolation** (partial, by construction only): running the worktree's own runner keeps `REPO`-relative writes in the
  worktree (MAP-01 S3/S4). Not enforced: no confinement against absolute paths, `..` names (H3), symlinks/hardlinks or subprocesses.
- **Unknown** (H6): no committed evidence bounds transient or external writes.

## 4. Corrected hypothetical checklist (Mac only; under existing founder gate; nothing authorised by this report)

Supersedes MAP-01 §4 steps 3, 4, 8, 9, 11, 12; other steps unchanged.

Before:
1. Frozen SHA, clean new detached worktree, unique output folder (MAP-01 steps 1–2); add: no path in the worktree is a symlink
   (`find -type l` empty) and no tracked file shares an inode with the main checkout (hardlink check).
2. **Main checkout witness:** sha256 of every file under `<main>/evidence` and every dirty or untracked path; `git status --porcelain=v1 -z`;
   `git diff --binary` sha256. Record the list file's own hash.
3. **Old worktree witness:** `../cw-regression-c751c2b` porcelain status (expect 148 entries) and per-file sha256 equal to committed
   `worktree/worktree_file_hashes.txt` (148 lines).
4. **Binary patch witness:** `changes.binary.patch` sha256 `b00b7b09…ce59b`, size 72,569,221 B (Q11 record).
5. **Non-destructive preservation copy** (only if the founder approves it, as the existing scope requires): copy the patch and the old
   worktree's 148 changed files to a new folder outside both checkouts; verify the copy by re-hashing against steps 3–4. A hash list is a
   witness, not a backup. Prior immutable evidence (`evidence/f4d4/full_regression/`, `s85_rewrites/`, `s86_rewrites/`) stays untouched.
6. **Fixture identity:** five `.mp4` hashes equal `copied_inputs_sha256.txt`; `ground_truth.json` identical to the frozen SHA.
7. **Environment record:** write the values (or absence) of `CW_CAPTURE`, `CW_SMALL_ONLY` and every other `CW_*` variable into the manifest
   (H4). The run must use the values the existing criteria assume; if no criterion fixes them, stop and ask (do not choose).

After:
8. Main checkout: step 2 repeated; any difference = FAIL; no restore without founder decision.
9. Old worktree and patch: steps 3–4 repeated; any difference = FAIL. Preservation copy re-hashed if made.
10. New worktree change set: expected envelope = the 82 PNGs of §2a, the JSON groups of §2b, plus exactly one `evidence/f2c/<argv>`
    (H1). Report every path outside the envelope; anything outside `evidence/` or the worktree is a fail-closed finding. The envelope is
    a comparison aid from the `c751c2b` run, not an acceptance criterion (source has changed since).
11. Outcome: MAP-01 step 10, with: **no skip is accepted** unless an existing acceptance document already names that exact skip; else the
    run is incomplete. `expectedFailures` recounted at the frozen SHA.
12. Bounded cleanup: supervisor guard shows only its own process tree ended; temp dirs, Chrome profiles and servers of the run removed
    by the harness; nothing else deleted; the old worktree and patch are never removed (founder decision).
13. Manifest: MAP-01 step 12 plus hashes from steps 3, 4, 5, 7 and 9.

## 5. Missing proofs that need the Mac or further authority

| Proof | Needs | Why not from cloud |
|---|---|---|
| Old worktree still has 148 entries with recorded hashes | Mac read access | local files |
| Binary patch exists with `b00b7b09…` | Mac read access | 72.6 MB, local only |
| Preservation copy | founder approval + Mac | creates local copy |
| Main checkout current dirty set (Q12 baseline) | Mac read access | uncommitted |
| Main-side 140 overlap as a path list | Mac or a committed list | only the count is committed |
| Why 5 non-`f4d4` worktree-only files were absent from E1 | historical main state | not recorded |
| `CW_CAPTURE` / `CW_SMALL_ONLY` values of past runs | not recoverable | never recorded |
| Transient / outside-tree writes (H6) | instrumented run, new authority | not detectable statically or by tree diff |
| Q12 lost bytes | — | never existed in any commit or copy; unrecoverable |
| Any execution result | separate founder gate | no execution authorised |

Zero tests run by Claude. No product, test or supervisor change. Cost $0 incremental.
