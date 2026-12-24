# CW-PARALLEL-PACKAGE-FRESHNESS-01 — work-package view freshness (parallel branch, PROPOSED/UNTESTED)

Parallel product package under the founder's 2026-12-21 decision (docs/AGENT_HANDOVER.md). Not part of F4-D.4; does not change
any existing acceptance, gate or failed result (Q12, F4-B.1, historical `c751c2b` 1,071/1,072 stay FAILED). Base: main `042fd97`.

## Problem (recorded limitation, `docs/W3A_ACCEPTANCE.md` W2-B residual limits)
`cw/web/office.js` `workPackageView` reads `GET …/office/tasks/{id}/package` once and sets `box.dataset.loaded`; later opens show
that first read even if upstream approvals, input revisions or plan/direction moved. No loading or failed state is shown.

## Scope
Presentation only, in `cw/web/office.js` (plus one CSS-free reuse of existing classes). No server, schema, API contract, package
bytes, model-facing contract, mutation, timer, polling or background work. One GET per explicit open or explicit Refresh click.

## Criteria (fixed before code)
- **PF1 fresh on reopen.** Every explicit open (closed → open) and every Refresh click issues exactly one package GET; no cached
  `dataset.loaded` short-circuit remains.
- **PF2 states.** The view shows exactly one read state: `loading` (first read), `refreshing` (earlier read shown, visibly marked
  as earlier and possibly out of date), `fresh` (the shown package is the response of the latest request, with its read time),
  `failed` (error shown; any earlier package stays visibly marked as an earlier read, never as current).
- **PF3 unchanged vs changed.** After a successful re-read, identities of the previously displayed package and the new one are
  compared: brief version, direction number/revision, plan number/revision, brand version, each input (kind, label, availability,
  server-returned `identity`), each upstream task (status, handed-off deliverable kind/id/revision, `moved_since_approval`).
  Result lists changed / added / removed items; "No change in sources or inputs since the previous read" when none.
- **PF4 unknown.** Where either side lacks the identity (null/absent `identity`, no previous read in this view), the item is
  reported as unknown, not as unchanged.
- **PF5 approved snapshot vs current source.** Approved upstream work shows the handed-off revisions (approved snapshot); any
  `moved_since_approval` entry is shown as "current source changed since approval", stating that nothing was adopted or
  approved automatically.
- **PF6 overlap.** Each request carries a per-view sequence number; a response (success or failure) whose number is not the
  latest is discarded, so a late response never replaces newer data or state.
- **PF7 route/workspace switch and detached view.** `StaleNavigation` (existing `api()` guard on nav/workspace change) renders
  nothing; a response arriving after the view left the document renders nothing.
- **PF8 closed view.** Closing the view does not start a request; the next open does.
- **PF9 escaping.** All server-provided text is inserted via `h(..., {text})`/text nodes (no innerHTML).
- **PF10 honest download/bridge.** The download note states that the file is generated again from current records at download
  time and may differ from the copy shown; the bridge is unchanged (it prepares its own package server-side).
- **PF11 no side effects.** No new `setTimeout`/`setInterval`/polling (W1c K16), no POST/PUT/DELETE added, no change to
  `cw/office.py`, schema, package bytes, approval or delegation logic; existing tests unchanged.

## Verification plan
New focused test `tests/test_package_freshness.py` (static source checks for PF1, PF6–PF11 and a Node `vm` run of the pure
helpers for PF3/PF4/PF9 when Node is available; skips otherwise). Browser behaviour (PF2, PF6, PF7 timing) needs the existing
browser harness (`tests/test_w2b_browser.py` pattern) under admitted resources: listed as remaining runtime checks.

## Results (session: scheduled cloud run 2026-12-21; criteria commit `aaa2cbe`)
- **State: UNTESTED — source review only.** Zero test executions, zero syntax checks: runtime admission (independently verified $0
  entitlement and job-wide resource bounds) was not established in this cloud session, so nothing was run (handover rule).
- **Changed:** `cw/web/office.js` (`workPackageView` rewritten; new pure helpers `packageIdentity`, `packageChanges`,
  `packageChangeNote`); new `tests/test_package_freshness.py` (5 static + 4 Node-helper tests, source only, never executed).
  No change to `cw/office.py`, schema, API, package bytes, bridge, approval/delegation logic or existing tests.
- **Criteria status:** PF1–PF11 implemented as designed, all UNVERIFIED. Existing `tests/test_w2b_browser.py` package assertions
  (`ot-package`, `package-capability`, `package-download`, listed text) read the same elements and should stay compatible; not run.
- **Limits:** identity comparison uses only what the package response already carries; reordered inputs/upstream rows show as
  removed + added (index-keyed). Upstream `version` is not compared. Item-level change of instructions/brand fields is not
  reported (only brand version). Read time is client time. The new test file adds 9 tests: `tests/run_regression.py` pins
  inventory 1,012 and was deliberately not changed, so a regression run on this branch would stop at inventory until a reviewed
  pin update. A response arriving after the view is closed but still attached is rendered (hidden) and marked fresh.
- **Remaining runtime checks (need admission):** run `tests/test_package_freshness.py`; `tests/test_w2b_browser.py`;
  `tests/test_w1a.py` (forbidden-pattern scan); a browser check of PF2 states, PF6 rapid double-Refresh, PF7 route/workspace
  switch mid-read, failed read after an earlier success.

# CW-PARALLEL-PACKAGE-FRESHNESS-02 — correction of the ChatGPT source review (PROPOSED/UNTESTED)

Base: branch `claude/epic-carson-qx463n` = PR #7 report `79c3e38` merged with main `2d7ad0e` (no rebase). Corrects review findings
(1)–(3) and test gaps of `docs/AGENT_HANDOVER.md` "ChatGPT independent source review — CW-PARALLEL-PACKAGE-FRESHNESS-01". Same
scope and bounds as -01 (presentation only; no server, schema, API, package bytes, mutation, timer, polling). PF1–PF11 stay, except
where PF12–PF20 below supersede PF3/PF4 wording and PF5 labelling.

## Criteria (fixed before code)
- **PF12 bridge stays mounted (A).** The bridge (`bridgeFromTask`) is built at most once per view, outside the re-rendered package
  box. A refresh, reopen, failed read or invalid response never rebuilds, resets or detaches its textarea (founder's unsent text),
  prepared result, scope choice or in-flight response target. Refresh issues no bridge request and no re-prepare. The bridge
  carries a visible note that it uses the task as loaded with the page, not the refreshed package.
- **PF13 validate before commit (B).** A 2xx body is rendered only if it has the shape the renderer reads (object; `capability`
  string; `holder`, `authority`, `decisions`, `task`, `brand` objects; `inputs`, `upstream`, `missing`, `omitted`,
  `decisions.brand_decisions`, `authority.plan_sections_changeable`, `authority.operations`, `task.expected_deliverables`
  arrays). Otherwise the read is `failed` ("unreadable package response").
- **PF14 commit only after successful render (B).** New nodes are built off-document first. Only after they are built does the
  view replace the box, advance the comparison baseline (`shownIdn`), the read time and the `fresh` state, and clear the stale
  marker. A render error leaves the previous package, baseline and read time untouched, marks the earlier package stale and
  shows `failed`.
- **PF15 view-owned guard (B).** Each read captures sequence, `state.nav` and `state.wsEpoch` at dispatch. On both settlement
  paths (resolve and reject, including a network rejection before `api()`'s own guard) the result is applied only if the
  sequence is latest, the view is still open and connected and nav/epoch are unchanged. Closing the view invalidates any read
  in flight (no hidden render, no `fresh` marking); the next open reads once. `load` never rejects (no unhandled promise).
- **PF16 known vs unknown identities (C).** An identity is known only if it is a non-null value or an object with no null or
  missing field (so `{job: null}`, `{version: null}`, a direction/plan without `revision` are unknown). Input availability is
  compared on its own and a change of it is a known change even when the identity is unknown. Upstream rows compare status,
  task `version`, handed-off deliverables (kind, id, revision when present; missing kind/id = unknown) and the moved list.
- **PF17 stable keys, ambiguity (C).** Inputs are keyed by kind + label, upstream rows by task title; no index keys, so a pure
  reorder is not a change. A key occurring more than once on either side is reported as ambiguous/unknown, never compared.
- **PF18 honest wording (C).** The no-change note says only that the compared recorded identities did not change and that
  content not covered by them was not compared; never "no change in sources".
- **PF19 upstream labels (C).** Approved with handoff records: "approved handoff snapshot (revisions handed off)". Approved
  without handoff: "completed directly, no handoff records: no snapshot". A moved entry ending "(no longer available)" is
  labelled unavailable, others "revised since approval". The view states that only upstream entries are approval snapshots and
  that brief, plan and inputs are read from current records; nothing is adopted or approved automatically.
- **PF20 tests.** Behavioural browser tests in the existing Chrome/CDP harness (`tests/cdp.py`, `tests/harness.py`; skip only
  when Chrome is absent, as every existing browser test) using an in-page controllable `fetch` for the package URL, covering:
  null/partial 2xx after a prior success, render failure, late overlapping successes and failures, close/reopen, route and
  workspace change mid-read, no baseline advance after failure, bridge draft/result/in-flight target preserved, nested missing
  identity, availability and version change, duplicate and reordered rows, no-handoff and unavailable upstream, escaped text.
  The Node helper tests of -01 are removed (no new Node dependency, no optional skip). Static checks stay supplementary.
  `tests/run_regression.py` inventory pin is not changed. Existing tests unchanged.

## Results -02 (scheduled cloud run 2026-12-21; criteria commit `99d4553`, code `852a6e5`)
- **State: UNTESTED — source review only.** 0 test executions (runtime admission not established; Chrome harness is Mac-only). Only
  syntax parses ran in the cloud container at $0: `node --check cw/web/office.js` (2×, pass) and Python `ast.parse` of the two test
  files (pass). These are not test results.
- **Changed:** `cw/web/office.js` view rewritten (`knownIdentity`, `packageShapeOk`, `upstreamItem` added; `packageIdentity`,
  `packageChanges`, `packageChangeNote`, `workPackageView` corrected); `tests/test_package_freshness.py` (Node class removed, 7
  static checks); new `tests/test_package_freshness_browser.py` (7 behavioural tests in the existing Chrome/CDP harness, fixtures
  labelled). No change to `cw/office.py`, schema, API, package bytes, `bridgeFromTask`, approval/delegation logic or existing tests.
- **Criteria status:** PF12–PF20 implemented as designed, all UNVERIFIED.
- **Limits:** discovery: the two files add 14 test methods to main (5 more than -01's 9); `tests/run_regression.py` pin 1,012 not
  changed, so a regression on this branch stops at inventory until a reviewed pin update. Identities compare only what the response
  carries (no hashing): a brief/brand field edit without a version change, or plan content without a revision change, is not
  detected. Inputs keyed by kind + label and upstream by title: a renamed item shows as removed + added. The bridge keeps the page's
  task snapshot (by design, labelled). The browser tests' in-page `fetch` hook and route/workspace steps are unexecuted and may need
  selector fixes on first run.
- **Remaining runtime checks (need admission):** both new files, `tests/test_w2b_browser.py`, `tests/test_w1a.py` forbidden-pattern scan.

# Issue #155 (CW-TASK-155): first execution and correction of -02

Branch `claude/cw-task-155` from main `396369e`; source `526e4e46acda463a0fe4d47133e0bf26cd7f76a9`, imported unchanged.
Serves `docs/VIDEO_REQUIREMENTS.md` D3 (one record, no disconnected copies). Presentation only: no server, schema, API,
stored data or approval change.

## Criteria (fixed before the correction; replace PF16-PF18 and the revision wording of PF19)
- **PF21 bridge work survives.** In the real page, a typed request, a pasted reply, the declared tool and a proposal under
  review (with an unsaved edit) are still there, in the same elements, after closing, reopening and Refresh.
- **PF22 absence is a value.** A re-read with no approved direction and no plan reports no change, never "change unknown".
  Something newly recorded or no longer recorded is reported as a change.
- **PF23 revision once.** A handed-off record shows its revision once.
- **PF24 "No change" covers the whole package.** Every part of the response except the internal `delivery_record` is
  compared. "No change" appears only when all of them are identical; any difference is named by part.
- **PF25 rows by name, not position.** Reordering, inserting or removing one input or upstream task reports only that item.
  Items sharing a name are compared as a set, and a difference says that the name is shared.
- **PF26 availability.** A change between missing and available is reported and named.

## The six defects of the first version (`docs/backlog/PR_7.md`), checked against -02
| Defect | In -02 as imported | Now | Test that fails without the correction |
|---|---|---|---|
| 1 Reopen or Refresh wipes bridge work | Corrected by -02 | Kept | `test_h` (and `test_e`) fail on -01 `99cdc8e` |
| 2 False "change unknown" for no record | **Still present** (no direction or no plan) | Corrected | `test_i` fails on -02 |
| 3 Revision printed twice | **Still present** (`… revision 4) rev 4`) | Corrected | `test_g` fails on -02 |
| 4 "No change" can be false | **Partly**: wording narrowed, brand decisions and requests still not compared | Whole package compared | `test_j` fails on -02 |
| 5 Index keys | Corrected by -02 | Kept, by name | `test_k` fails on -01 |
| 6 Availability dropped | Corrected by -02 | Kept | `test_l` fails on -01 |

## Results, issue #155 (2026-12-23, Linux cloud session)
- **The source as imported:** its first execution, 15/15 passed. Its tests did not cover the remaining defects 2-4.
- **Change:** `knownIdentity`, `packageIdentity` replaced by `canonicalJson`, `packageSnapshot`; `packageChanges` and
  `packageChangeNote` rewritten; `upstreamItem` prints the server's label only.
- **Tests changed (all from the source draft, none from main):** `test_f` rewritten for the new comparison; two wording
  strings and one function name updated; `test_g`'s fixture label now carries the revision as the server's does; added
  `test_h` to `test_l`.
- **Run:** the two freshness files, 20 run, 20 passed, 0 failed, 0 skipped (7 static, 13 in the real page).
- **Related, run:** `test_w1a` 15, `test_w1e` 12, `test_w1e_browser` 1, `test_w2a` 15, `test_w2a_browser` 3, `test_w2b` 9,
  `test_w2b_browser` 1, `test_f3f` 19, `test_f4d3r` 16, `test_f4d3r_repro` 6, `test_f4d4_repro` 3: 100 run, 100 passed.
- **Skipped, not passes:** `test_f4c_final_browser` and `test_parallel_storage_accounting_browser` (class setup: 3 skips).
- **How:** Chrome for Testing 159; `harness.CHROME` pointed at `/usr/bin/google-chrome` by a temporary runner outside the
  repository; `office/ci` substitute resource readings; FFmpeg synthetic clips for the W1e files. Fictional data only.
- **Not run:** the full regression, `cw-tests` (needs the pull request), any Mac run.
- **Inventory pin not changed.** `tests/run_regression.py` pins 1,012; main already discovers 12 more (issue #146 tests,
  by count; `test_f4c_final` cannot load on Linux, so the total is not measured). This branch adds 20. The pin needs a
  reviewed update before an official regression.

## Limits, issue #155
- Only reopening and Refresh of "What this needs" are covered. A task action (Start, Save, handoff, approve), leaving the
  page or a browser reload still redraws the card and discards unsent bridge work, as on main.
- The bridge keeps the task and plan revision loaded with the page (labelled); it appears after the first successful read.
- The comparison is with the previous read of this page view. Text cut or shortened to fit the package is compared only as
  far as the package records it. A change is named by part, not shown line by line.
- Inputs and upstream rows are matched by name: a rename shows as one removed and one new.
