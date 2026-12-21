# CW-PARALLEL-INTEGRATION-REHEARSAL-01: isolated source-only composition (UNTESTED)

Instruction: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-INTEGRATION-REHEARSAL-01 at main `8553823` (dispatch issue #55), founder approval
recorded in the same commit. Manifest: PR #54 head `d3a62b12c76ed943b1c6422b9395a4d9afae969f`, `docs/PARALLEL_INTEGRATION_READINESS.md` §2.
Dedup: before this run no branch, PR or receipt for this task existed (`claude/epic-carson-2ijwlk` absent on remote).

**Nothing was executed**: no tests, discovery, syntax check, CI, inference, Resolve, Mac or browser. 0 tests executed. No acceptance claim.

## 1. Baseline
Branch `claude/epic-carson-2ijwlk` from main `8553823e1e8d55f237fdca094b2dd37481e972e4`. For every candidate base,
`git diff <base> 8553823 -- cw tests autoeval` is empty: the product/test baseline is unchanged from all ten candidate bases.

## 2. Composition (manifest order, one step per candidate)
Method: `git diff --full-index <base> <head> -- cw tests autoeval` → `git apply --check` → `git apply --index`. No merge, cherry-pick,
rebase, fuzz, `--3way`, wholesale file replacement, docs copy or new code. Docs from candidate branches were not taken.

| # | Candidate | Head | Base | Files | Result |
|---|-----------|------|------|-------|--------|
| 1 | Timeline check | `cda81e1722a3` | `1857f48` | footage.js, 1 test | applied clean |
| 2 | Production trace | `bc9f242ba8e9` | `4b3b42f` | production.js, 1 test | applied clean |
| 3 | Overview triage | `aa04b87b1f42` | `079e91c` | overview.js, 1 test | applied clean |
| 4 | Pinned nav | `4d7c40117a35` | `678678f` | inline.js, 1 test | applied clean |
| 5 | Direction link | `335743b24aea` | `291d780` | moodlink.js, consult.js (1 line), 1 test | applied clean |
| 6 | Project edit | `4eb78d1bdaaa` | `7876560` | app.js, 1 test | applied clean |
| 7 | Upload receipts | `be5ca6fdc3a6` | `bd258e5` | app.js, 1 test | applied clean |
| 8 | Reference provenance | `244e65ba413b` | `a709e0b` | app.js, 1 test | applied clean |
| 9 | Brand lineage | `bdb1013d5f97` | `701c2f6` | app.js, 1 test | applied clean |
| 10 | Versions compare (last) | `aff4bb0d5971` | `0a4b564` | versions.js, app.js, 1 test | applied clean |

Source commit: `84210688bef6126811989a7ed9b2b8453d8f7672` (18 files, +5,312/−59).

## 3. Static verification (source reading only)
- Hunk union: footage, production, overview, inline, moodlink, consult, versions.js and all ten test files are byte-identical (blob hash)
  to their candidate heads. `app.js`: the sorted multiset of +/− lines in `diff main..branch` equals the union of the five candidates'
  `app.js` +/− lines (511 lines). No file outside the candidates' product/test files changed.
- Methods: 122 `def test_` in the ten new files (8+9+8+18+12+17+12+6+8+24), matching the projection. Projected inventory
  1,012 + 122 = **1,134** tests + 66 autoeval (static, not discovered). Raw `def test_` grep over `tests/` gives 1,018 at main and 1,140 on the
  branch; the constant +6 over the pin is grep-vs-discovery, not a new difference. Pin `tests/run_regression.py:25` unchanged at 1,012.
- A10 forbidden patterns: none in added `cw/` lines.
- Shared owner hooks: `ownerChanged()` (`app.js:133`) is called in `setWorkspace` after `formDirty`/`guards` reset (`:138`) and in `route()` right
  after `++state.nav`, before the reset (`:325`). Only listener: `versions.js:240–244`, which invalidates the comparison and self-removes on close.
- Dirty navigation: project edit stops form-internal `input`/`change` at the form (`app.js:960`), so the global `main` input listener (`:1651`) does not
  set `formDirty` for this form; its own `dirty()` feeds `state.leave` and `state.guards` (`:963–964`), both reset by `setWorkspace`/`route`. Other
  forms are unaffected by source. Behaviour is unverified.
- Direction/Confirm: the only `consult.js` change is `mlDirHistory(...)` inserted in `render()` `replaceChildren` (`:253`). The F4-D.4 amendment 3
  Confirm/409 path is untouched (Q12 still FAILED).

## 4. Held and limits
Held: package freshness (repeated finding), storage A and B (founder choice), studio lineage (L1 test-source defect). Every candidate stays UNTESTED and
unaccepted; all reviewer findings in the readiness matrix §3 carry over. Clean textual composition is not semantic verification.

## 5. Verification admission checklist (from repo evidence; unknown stays unknown)
| Need | Known from repo | Unknown / blocked |
|------|-----------------|-------------------|
| Browser path | `tests/harness.py:14` hard-codes macOS Chrome; `test_f4c3/f4c2/f4d3_browser` bases and project-edit test have no Chrome skip | A Linux/cloud Chromium path needs a harness change (founder approval); skips ≠ passes |
| Fixtures | W1b-based tests need ffmpeg-generated media; reference provenance implies ~9 analyses | ffmpeg availability/cost in any venue |
| Evidence isolation | Q12 FAILED: main-checkout runs lost volatile evidence; evidence-write map `CW-REGRESSION-EVIDENCE-MAP-02` | Worktree-only run must be mandated and checked |
| History | Studio L6 needs object `3a63246` (no shallow clone) | Not relevant while Studio is held |
| Resource caps | `tests/run_regression.py` admission (pressure, thermal, swap, 20 GiB free) and proposed 45/15-min budgets are Mac-oriented | Cloud runner CPU/time/disk allowance, job-wide hard caps and a no-overage guarantee are not observable from the repo |
| Cost | $0 required | Whether any cloud runner is $0 with a hard stop is unknown; not probed |

No venue is admitted. Nothing was probed or provisioned.

## 6. Recommended next step (founder decision)
Choose one execution venue for the targeted groups in readiness §6 on this branch: (a) Mac admission in an isolated worktree with the evidence map
(Mac use currently forbidden), or (b) authorise a bounded test-harness change for cloud Chromium plus confirmed $0 hard-capped runner. Until then,
no further rehearsal work adds evidence. Storage A/B, freshness and Studio decisions remain open.

## 7. Cost
Included Claude allowance only; $0; zero Mac; zero runtime; read-only fetch of the ten candidate branches.
