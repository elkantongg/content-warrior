# CW-PARALLEL-BRIEF-REVISION-CONTINUITY-01 — brief revision continuity (acceptance)

Source-only package. Baseline main `7dd15c3a293fc063a51ae1601fef831053137799` (instruction commit; product code identical to
`db2f461`). Owner: Claude. Authority: standing founder delegation 042fd97 / 4284f76 as recorded by ChatGPT in
`docs/AGENT_HANDOVER.md`. Criteria below are fixed **before** any code change. Zero executions of any kind (no tests, syntax
check, parse, browser, runtime). Nothing here is measured; every result is a static prediction until a separately authorised run.

## Audit (actual producers, read before criteria)
- `cw/store.py` `add_brief`: one `BEGIN IMMEDIATE` transaction; `NotFound("project")` if the project is not in the brand; `Conflict`
  (409) when `max(version) != base_version`; append-only `INSERT` at `base+1`, project `updated_at`, `COMMIT`. It then returns
  `list_briefs(brand, project)[0]` from a **separate** read, which can be a newer row written after the commit. A lost or failed
  response may therefore follow a committed write.
- `cw/validation.py` `brief_create`: keys limited to `BRIEF_FIELDS` + required `base_version` (int ≥ 0); each field `.strip()`ed
  (Python whitespace), control characters (except tab/LF/CR) and lone surrogates rejected (400), per-field length caps, at least
  one non-empty field. Validation precedes the transaction: a 400 means this attempt wrote nothing.
- `cw/server.py`: `POST …/briefs` → 201 with the store row; `GET …/briefs` → `{briefs: [...]}` newest first, scoped by brand and
  project. Row fields: `id, project_id, brand_id, version, <7 fields>, created_at`.
- `cw/web/app.js` `api()`: a mutation response under an older workspace epoch throws `StaleNavigation`; a mutation response
  after a same-workspace route change is still returned (only GETs check `nav`).
- Baseline `briefForm` (finding list): single `pending` flag disables Save only; fields stay editable in flight; the success
  branch navigates unconditionally even if the founder left the page; every 409 says "nothing was added"; a network failure is
  shown as a generic error with no uncertainty; the `saved` hash parameter alone shows "Brief version N saved." for whatever the
  latest version is.
- Guards: `state.formDirty` (any input in a form) and `state.guards` drive the cross-workspace prompt (`isDirty`); `state.leave`
  (one function) drives the same-workspace prompt. F4-D.3 `mlHold()` (moodlink.js) **replaces** `state.leave` whenever a
  conversation editor opens or the route redraws with editors. `state.editors` is the F4-D.3 inline-editor registry with its own
  semantics and is not touched.

## Rules (decided before code)
- BR1 Capture once per click: brand id, project id, `state.nav`, `state.wsEpoch`, `location.hash`, frozen base version, and the
  seven field values. Exactly one POST per click; a second click while pending does nothing.
- BR2 While pending every brief field is `readOnly` and Save disabled; the snapshot cannot change.
- BR3 A response is applied only if the attempt is still current: same nav, epoch, hash, brand, project and the form still in the
  document. Otherwise nothing is drawn and nothing navigates (the founder's newer page/draft is untouched).
- BR4 Definite success only when the response is an object with `brand_id`/`project_id` equal to the captured scope, integer
  `version === base+1`, and every field a string equal to the snapshot after JS `trim()`. Only then the page navigates with
  `&saved=N` and records an in-memory receipt `{brand, project, version}`.
- BR5 Any other 2xx (newer version, wrong scope, malformed, empty, text mismatch) is **uncertain**: the draft, its fields and the
  frozen base are kept; the founder is told the save may have been recorded and is offered the explicit check. No navigation.
- BR6 409: this attempt was rejected because the brief was no longer at the frozen base. Wording must not claim nothing was ever
  saved. Draft and base kept. 400: rejected by validation; nothing was written by this attempt. 404: not found. Transport errors,
  5xx and other statuses: uncertain whether saved.
- BR7 The frozen base is never advanced automatically after an uncertain or rejected attempt; a later explicit Save resends the
  same base (so a committed earlier attempt cannot be duplicated: the server 409s). No automatic retry, rebase or mutation.
- BR8 "Check saved versions" is an explicit, read-only scoped `GET`; one per click, the latest click wins (older replies ignored);
  no automatic request. It lists versions above the frozen base and states, per version, whether its stored words equal the
  submitted snapshot, with the explicit caveat that matching words do not identify who saved it. Malformed list/rows are shown
  as unreadable, never as matches. The draft stays editable and unchanged.
- BR9 The "saved" notice appears only when an in-memory receipt from this page session matches brand, project and version and
  that version is the current latest. A `saved` hash parameter alone never produces it; a mismatch shows a neutral note.
- BR10 Navigation guard (local): the brief is dirty when any field differs from the loaded latest version (or a save is pending
  / uncertain with unsaved words). It adds one `state.guards` entry (cross-workspace prompt) and composes with any existing
  `state.leave` (same-workspace prompt and project switch) by wrapping the prior function, never replacing its names. The
  wrapper is re-installed on each brief input if another component replaced `state.leave`. Pending wording says leaving does not
  cancel the save in flight.
- BR11 History stays read-only. Earlier versions are labelled with their version; the heading names the current version; text via
  `textContent` only. No record becomes current, no edit of history.
- BR12 No change outside `briefForm`, `briefHistory` and new `brf`-prefixed helpers in `cw/web/app.js`; no new route, storage,
  timer, background job, synthetic id, API, validation, schema or model-facing change. Existing ids/selectors (`#brief-form`,
  `#brief-save`, `#brief-<field>`) kept.

## Criteria (pass/fail fixed before code; predicted only, none executed)
| ID | Pass | Fail |
|----|------|------|
| BV1 | Producer C3: same base twice → one 201 (version base+1), one 409; one row stored | two rows, or no 409 |
| BV2 | During a pending save all fields `readOnly`, Save disabled, second submit sends nothing | an edit lands or a second POST |
| BV3 | Late success after the founder changed project/route: no navigation, no draw, newer page intact | hash changes or draft cleared |
| BV4 | Definite 201 matching BR4 → navigates with `saved=N`, notice "Brief version N saved." | no navigation or notice |
| BV5 | 201 with newer version / other scope / malformed / text mismatch → uncertain notice, draft and base kept, no navigation | success claimed |
| BV6 | 409 wording says rejected at base, does not say nothing was added; draft kept | "nothing was added" or draft lost |
| BV7 | 400 says validation, nothing written by this attempt; transport/5xx says uncertain | conflated wording |
| BV8 | After an uncertain result, Save resends the original base (no automatic advance) | base changed |
| BV9 | Check: one GET per click, read-only, latest wins; shows matching/different/unreadable per version with the caveat | write, auto request, attribution claim |
| BV10 | `saved` in the hash without a matching receipt shows no success notice | "saved" shown from URL alone |
| BV11 | Dirty brief: same-workspace nav and project switch prompt; cross-workspace prompt; Stay keeps the draft; clean brief navigates freely | silent discard or prompt on clean |
| BV12 | With an inline conversation editor guard present, both names appear in the prompt (where the brief edit happened after `mlHold`) | inline name lost |
| BV13 | History: current version named, earlier versions read-only, hostile text inert | markup executes or record changes |

## Predicted residuals (before code)
- R1 If an F4-D.3 editor opens (and `mlHold` replaces `state.leave`) **after** the last brief edit, the same-workspace prompt no
  longer names the brief until the next brief input. Cross-workspace switches are still guarded via `state.guards`. Fixing this
  needs a shared change to `mlHold` (out of scope).
- R2 Same-hash redraws (`route()` with an unchanged hash) and other actors' writes do not consult the guard; a redraw rebuilds
  the form from the latest version. Out of scope (shared router).
- R3 Python `strip()` and JS `trim()` differ for a few code points (e.g. U+0085); such a receipt is classified uncertain, never
  as success.
- R4 Browser close/reload is not guarded (no `beforeunload` added; would need shared lifecycle coordination).
- R5 The receipt is in memory only; a reload loses it, so the notice is not shown after reload (safe direction).

## Results (static only; 0 executions)
Commits: criteria `f691b6f` (before code) → source `54eef0a` (`cw/web/app.js` only: `briefForm`, `briefHistory`, new `brfReceipt`,
`brfFieldsOf`, `brfVerdict`, `brfFailure`, `brfGuard`, `brfCompare`) → tests `f4b7127` (`tests/test_brief_revision_browser.py`, 14 authored
methods: 1 producer test against the real server, 13 full partner-page browser tests; none run). No test, syntax check, parse, browser or
runtime was run. Every BV row is **PREDICTED, not measured**; nothing is accepted.

| ID | Static prediction | Where |
|----|-------------------|-------|
| BV1 | pass (producer unchanged) | `test_bv1_same_base_once` |
| BV2 | pass: `freeze(true)` sets `readOnly`, `pending` early return | `test_bv2_bv4_…` |
| BV3 | pass: `mounted()` blocks draws after redraw/workspace change; success navigates only if `sameRoute()` | `test_bv3_…` |
| BV4 | pass: `brfVerdict` + receipt | `test_bv2_bv4_…` |
| BV5 | pass: four uncertain shapes | `test_bv5_*` |
| BV6–BV8 | pass: `brfFailure`; `base` const per form | `test_bv6_…`, `test_bv7_…` |
| BV9 | pass: `checkSeq`, GET only, caveat text | `test_bv6_…`, `test_bv9_…` |
| BV10 | pass: receipt required | `test_bv10_…` |
| BV11–BV12 | pass with residual R1 (stand-in test only, no real inline editor) | `test_bv11_…`, `test_bv12_…` |
| BV13 | pass: `textContent`, `data-version`, current version named | `test_bv13_…` |

Additional residuals found while writing code (not in the predicted list):
- R6 On a project switch that the founder cancels (Stay), the hash is restored but the project `<select>` keeps the new choice (shared
  `partnerPage` selector, out of scope).
- R7 The shared cross-workspace dialog (`confirmDiscard`) still says "nothing has been saved" even while a brief save is in flight; the
  same-workspace wording comes from the brief guard and is accurate. Shared text, out of scope.
- R8 If a definite success arrives while the form is still mounted but the hash changed without a redraw, the form shows the saved
  notice and stays frozen instead of navigating.
- Browser tests share one server and run in method-name order; earlier methods add brief versions that later ones read relative to
  `len(rows)`. Existing tests that use the brief form (`test_w1_5_browser` pending-switch, `test_w1c_browser` save notice) are
  predicted compatible: the success notice still appears via the receipt and the cross-workspace prompt is unchanged.
