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
