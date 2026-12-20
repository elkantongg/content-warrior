# CW-PARALLEL-VERSIONS-COMPARE-01 — honest read-only version comparison (parallel branch, PROPOSED/UNTESTED)

Parallel product package under the founder's 2026-12-21 decision (`docs/AGENT_HANDOVER.md`, delegation `042fd97`). Not part of
F4-D.4; changes no existing acceptance, gate or failed result (Q12, F4-B.1, historical `c751c2b` 1,071/1,072 stay FAILED). Base:
main `0a4b564` (= `2d7ad0e` + the dispatching coordination commit). Independent of the freshness branches (`526e4e4`, PR #7).

## Problem (main, `cw/web/versions.js` `versionsDialog`)
- Changing "Compare from/to" leaves the earlier result on screen, and an in-flight comparison for the earlier pair still draws.
- A failed comparison shows the error but leaves the earlier result looking current.
- `compare()` (`cw/versions.py`) returns `permissions_now` (today's picture/reference availability) but the comparison never
  shows it, unlike View; nothing tells the reader what is content difference and what is current source availability.
- The dialog has no owner check: a comparison started or settled after navigation/workspace switch is governed only by `api()`'s
  per-request nav capture, which takes the nav at click time, not at dialog creation.

## Scope
Read-only comparison portion of `versionsDialog` only. Existing APIs and payloads; no server, schema, contract, AI, restore,
paging, View or mutation change; no timers, polling or new dependencies. Existing selectors (`#ver-a`, `#ver-b`, `#ver-compare`,
`[data-testid=ver-diff]` with `h4` + `pre`, `[data-testid=ver-permissions]` for View, `role=alert` error box) are kept.

## Criteria (fixed before code)
- **VC1 pair and status.** A status element `[data-testid=ver-cmp-status]` carries exactly one `data-state`: `idle` (nothing
  requested for the current pair), `loading`, `ready`, `failed` or `stale-owner`; it is not `role=alert`. A ready result names the
  exact pair returned (`Differences from A to B (read only)`). Changing either select, or a repaint that changes a selected value
  (option replaced/removed), immediately invalidates any pending request and removes the prior result (no automatic request).
  Compare is disabled when either endpoint is empty or the owner is stale; options for unavailable/inconsistent entries stay
  excluded (existing rule). One click = one GET. Same-version comparison keeps existing server behaviour.
- **VC2 ownership and races.** The dialog captures `state.nav` and `state.wsEpoch` at creation. Dispatch and both settlement
  paths require: dialog alive, open, connected, owner nav/epoch unchanged, latest sequence and the request's pair still selected.
  Close, navigation, workspace switch, selection change and overlapping success/error (either order) cannot draw obsolete state.
  A stale owner disables Compare and says to reopen Versions. Response validated before drawing: object; `a`/`b` equal the
  requested pair; `differences` a non-null object; `permissions_now.pictures` / `.references` objects whose entries have string
  `id`/`key` and boolean `available`. Invalid response or a rendering exception → `failed` with a visible message; never a fake
  "No recorded differences". Nodes are built before replacing the shown result. No unhandled rejection.
- **VC3 current availability.** A ready result shows `[data-testid=ver-cmp-permissions]` listing each returned picture
  (`data-cmp-picture`, `data-available`) and reference (`data-cmp-reference`, `data-available`) using View's text idiom
  (available with label / not shown with reason), headed as today's availability — not historical permission or approval. No
  image bytes, `<img>`, filenames, links or new permission interpretation. Content differences stay in the `pre`; when none are
  recorded the text is `No recorded differences.` All text via `h()`/`textContent`.
- **VC4 compatibility.** Existing D.1/D.1R tests (`test_f4d1_browser`, `test_f4d1r_browser` R13–R15) keep passing unchanged
  (their selectors and assertions are preserved by design). View, paging, events, restore panel untouched. Inventory pin 1,012
  untouched; no existing test edited.
- **VC5 evidence honesty.** New tests authored in `tests/test_versions_compare_browser.py` on the existing Chrome harness
  (`test_f4c3_browser.Base`), synthetic data only. Executions: 0 unless separately admitted. Discovery impact: one new module.

## Known consequence (recorded before code)
Restore calls `route()` after a commit, which changes `state.nav` while the dialog stays open. Under VC2 the comparison then
reports `stale-owner` and asks to reopen Versions; View and paging keep their existing behaviour. Flagged for review.

## Results (source only, UNTESTED)
Criteria `611cfb6` committed before code `ec74dec`. Changed: `cw/web/versions.js` (comparison portion of `versionsDialog`, one
`cmpSync()` call in `paint()`, close handler bumps the comparison sequence), new `tests/test_versions_compare_browser.py`.
No server, schema, restore, View, paging or existing test change.

| Criterion | Source status | Authored test(s) |
|---|---|---|
| VC1 | implemented | `test_vc1_*` (5) |
| VC2 | implemented | `test_vc2_*` (6) |
| VC3 | implemented | `test_vc3_*` (3) |
| VC4 | preserved by design (selectors, `h4`/`pre`, `role=alert` box, `to <b>` heading text) | `test_vc4_*` (1); existing D.1/D.1R unchanged |
| VC5 | 15 test methods authored, **0 executed** (no syntax check either; runtime admission not established) | — |

Remaining admitted checks (not run): the new module; `test_f4d1_browser`, `test_f4d1r_browser`, `test_f4d2_browser`,
`test_f4d2r_browser`, `test_f4d3_browser` (open the Versions dialog). Discovery impact: +1 module, +15 methods; inventory pin
1,012 not edited, so a full-inventory run would report the difference until the founder decides on integration.

## Limits
- Untested source; all behaviour claims are design intent until an admitted run.
- Stale owner is detected on the next repaint, selection change or Compare click, not proactively: after a restore (`route()`)
  a result drawn earlier stays visible until then. Its differences remain correct (immutable revisions); its availability list
  may be older. Comparison after restore needs reopening the dialog (recorded consequence above).
- Running `test_f4d1_browser` D8 would rewrite `evidence/f4d1/d8_browser.json` with different first lines (status line,
  "(read only)"); its assertions are unaffected.
- `test_vc2_workspace_switch_refuses_dispatch` simulates the switch by changing `state.wsEpoch` only.
- `test_vc3_no_recorded_differences` accepts either the server's same-version answer or its refusal (existing behaviour not
  re-specified here).

---

# CW-PARALLEL-VERSIONS-COMPARE-02 — one cohesive correction (parallel branch, PROPOSED/UNTESTED)

Dispatched by ChatGPT review of `318daa8` (main `2012858`, issue #10); founder delegation `042fd97`. Branch
`claude/epic-carson-cadmtq`, created from `318daa8` (permitted descendant; history preserved, no rebase/merge into main). Freshness
`526e4e4` and older PRs excluded. Fixes review findings 1–4 together; VC1–VC5 stay in force except where tightened below.

## Criteria (fixed before code)
- **VC6 failed attempt belongs to its pair.** A failed comparison (request error or invalid answer) keeps the pair it was for.
  A selection change, or a repaint that changes a selected value, turns `failed` (status and error box) into `idle` with no
  request. A repaint that keeps both values keeps the failure shown.
- **VC7 ownership change invalidates immediately.** `cw/web/app.js` gets one read-only notification, `ownerChanged()`, called
  directly after the existing `++state.nav` in `route()` and after the existing `state.wsEpoch++` line in `setWorkspace()`; nothing
  else in those functions changes (order, guards, cancellation, restore). Listeners are a `Set` (`ownerWatchers`); a throwing
  listener is ignored. The dialog registers one listener after creation and removes it on close (and if found detached). On a
  real change of the creation nav/epoch the listener at once clears a ready or pending comparison, sets `stale-owner`, disables
  Compare and asks to reopen Versions. Cancelled navigation (no increment) does nothing. No polling, timers or extra GET.
  Dispatch and settlement guards from VC2 stay.
- **VC8 availability label.** The permission list is headed as availability read with this comparison: not live, not
  historical permission or approval.
- **VC9 answer shape.** A top-level pure `verCmpProblem(kind, d)` returns `null` or a reason. Required: object `d`, `d.kind ===
  kind`, `a`/`b` equal to the requested pair, `differences` of the shape the server builds for that kind (`cw/versions.py`
  `plan_diff`, `direction_diff`, `brand_diff`, `cw/moodboards.py` `compare` minus `kind`): plan → `sections.{scenes,cards,shots,
  tasks}` each `{added, removed, moved: string[], changed: [{id, fields: string[]}], marks: [{id, …from/to}]}`, `treatment` object of
  per-field change objects, `references {added, removed}`, `deliverables` null or `{from, to}`, `sources` string[]; direction →
  `choices` string[], `note` null or word change, `evidence_links {added, removed}`; board → `parts` string[], `colours
  {everywhere: string[], only: string[][]}`, `items {added, removed, moved, changed}`; brand → `fields` object of word change or
  `{from, to}`. Word change = `{words: [{op:"=", n} | {op:"+"|"-", words: string[]}]}` or `{words: null, note}`. Arrays where an
  object is required, missing or malformed known parts, wrong kind → failed, never "No recorded differences". Extra keys
  tolerated (no invented requirements). `permissions_now` as VC2. No server change.
- **VC10 tests.** Fix the VC3 fixture (press Older before choosing 2/3). New/strengthened cases: failed then selection change and
  then repaint; ready and pending invalidated by real `location.hash` navigation and by real `setWorkspace()`; restore path
  (`reloadList` then `route()`) via a same-route `route()` call without changing restore code; close removes the listener and later
  ownership changes draw nothing; malformed wrong-kind / array / incomplete envelopes; legitimate empty differences for all four
  kinds through `verCmpProblem`; escaped text in a valid shape; availability label; View/paging unchanged. Synthetic data only.
  Executions: 0 unless separately admitted. Existing tests and inventory pin 1,012 untouched.

## Results -02 (source only, UNTESTED)
Criteria `59e8084` committed before code `7465a66`. Changed: `cw/web/app.js` (+6: `ownerWatchers`, `ownerChanged()`, one call after
`++state.nav` in `route()`, one after the `wsEpoch++` line in `setWorkspace()`), `cw/web/versions.js` (top-level `verCmpProblem`;
failure keeps its pair; ownership listener registered after creation, removed on close/detach; availability wording),
`tests/test_versions_compare_browser.py` (VC3 fixture fixed; escaped-text and invalid-answer cases use or break real shapes; +8
methods). No server, schema, restore, View, paging, mutation or existing-test change.

| Criterion | Source status | Authored test(s) |
|---|---|---|
| VC6 | implemented | `test_vc6_*` (2), `test_vc1_failure_never_leaves_old_result` |
| VC7 | implemented | `test_vc7_*` (4), `test_vc2_navigation_makes_owner_stale` |
| VC8 | implemented | `test_vc3_current_availability_withdrawn_picture` |
| VC9 | implemented | `test_vc9_*` (2), `test_vc2_invalid_answers_fail_visibly` (+6 cases), `test_vc3_escaped_text_and_references` |
| VC10 | 24 methods in the module (16 → 24; the -01 report counted 15, actual 16), **0 executed**, no syntax check | — |

Discovery delta vs main: +1 module, +24 methods; pin 1,012 not edited. Evidence-write isolation for later admitted runs: run in a
clean worktree, not an evidence-bearing checkout (`test_f4d1_browser` D8 rewrites `evidence/f4d1/d8_browser.json`; Q12 lesson).

## Limits -02
- Untested source; behaviour claims are design intent until an admitted run.
- Cancelled navigation (no increment) is covered by construction only; no test authored.
- After a successful restore the comparison is cleared and asks to reopen Versions (restore's `route()` is an ownership change).
- `verCmpProblem` assumes board item ids and colour hexes are strings and plan item ids are strings (as the server builds them).
- A repaint that changes a selected value is exercised only through selection changes; paging keeps values by design.
