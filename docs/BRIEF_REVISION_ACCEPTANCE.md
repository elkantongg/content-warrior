# CW-PARALLEL-BRIEF-REVISION-CONTINUITY-01 — brief revision continuity (acceptance)

**Status (#161, 2026-12-24).** Taken from commit `784c970` (PR 112), then run and corrected: see "Correction under #161" at the end. The
text between here and that section is the record of the source as authored, when nothing had been run; its "PREDICTED" and "zero
executions" statements describe that time, not now.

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

## Amendment 1 — CW-PARALLEL-BRIEF-REVISION-CONTINUITY-02 (fixed before any code change)
Owner Claude; authority standing delegation 042fd97 / 4284f76 via ChatGPT review of #110 (`docs/AGENT_HANDOVER.md`). Base: #110 head
`4294b938c173fc3acf2ec89b0722b373154de91c` + main `6e763e5` (coordination only). One correction; then park. 0 executions (no test,
syntax check, parse, browser, CI, runtime). BR1–BR12, BV1–BV13 and R1–R8 are kept as written; the rules below tighten them.

Producer facts re-read (unchanged): `brief_create` → `_str` = Python `str.strip()` then `_clean_text` (lone surrogates, C0 controls except
tab/LF/CR, and DEL → 400); `add_brief` validates before `BEGIN IMMEDIATE`, 404/409 raised inside the transaction before `INSERT` (rolled
back), versions are `max+1` with `UNIQUE (project_id, version)` and immutable/no-delete triggers, so a valid history is exactly versions
N…1, each once. `api()` returns only the parsed body: the client cannot see the 201 status itself (only "a 2xx with this body").

Rules (amending):
- BA1 Mount owner: at construction the form records a generation (module counter), `state.nav`, `state.wsEpoch`, `state.shownHash`, brand
  and project. `owner()` = same generation is the newest brief form, same nav/epoch/ws, `state.shownHash` and `location.hash` both equal the
  recorded hash, the form is connected and `main().dataset.nav` equals the recorded nav. Checked immediately before every POST and GET and
  again before every settlement draw or navigation. A redraw of the same hash makes the old form non-owner.
- BA2 Attempt state: each submit creates a frozen attempt `{gen, snap, state}` with state `pending` → `saved` | `unknown` | `conflict` |
  `invalid` | `missing`. No POST when pending, done (saved), not owner, or history unreadable (BA5). No automatic retry, rebase or advance.
- BA3 A reply that arrives while the form is not owner is recorded in the attempt but not drawn. If the form becomes owner again (refused
  navigation restored the hash), the recorded outcome is drawn on the founder's next pointer or focus inside the form (no timer, no poll).
  A detached or superseded form never draws or navigates.
- BA4 Dirty = pending, or the last attempt is `unknown` (outcome not known), or any field differs from the loaded latest version — so an
  unchanged or restored draft with an unresolved attempt is not clean. `saved` makes the form clean. Names: pending / unknown wording.
- BA5 History validity (form, check and history display): a list is readable only if it is an array of objects in this exact scope, each
  with positive integer `id`, integer `version`, string fields and string `created_at`, versions strictly descending and contiguous N…1
  with no duplicates. Empty array = genuinely no brief (base 0). Anything else is "partial/unreadable": Save disabled with an explicit
  notice (no invented base), the check never says "nothing has been saved" or "matches" for unreadable rows, missing fields are
  "unreadable", not "different".
- BA6 Definite success requires the complete expected row: valid row (BA5 row rules) in captured scope, `version === base+1`, each field
  equal to the snapshot normalised with Python `str.strip()` whitespace (explicit character set). A normalisation mismatch can only yield
  "uncertain", never success. Status code wording claims only "the reply" (api exposes the body only).
- BA7 Success flow: the original `saved=N` navigation is kept only when no other editor holds unsaved state (`inlineDirtyNames()` empty
  and no open board). The destination keeps the recorded hash's existing parameters (e.g. `conv`) and sets brand/project/saved. The
  receipt binds generation, brand, project, version, destination hash and the nav it must be drawn at (`nav+1`); it is consumed once and
  shown only when that exact hash is drawn at that nav and the latest version equals it. Otherwise success is shown in place ("Brief
  version N saved.") with the form frozen; the shared guards, `state.formDirty` and other editors are not touched.
- BA8 Check: one GET per click, only when owner; latest click wins; a result is discarded if a field changed, a new attempt started or the
  form stopped being owner while it was in flight. Any field edit clears a displayed check. The result names what it compared: "the words
  of your last save attempt" (only when the fields still equal that snapshot) or "your current unsent edits"; never who saved.
- BA9 400/404/409 wording: "rejected before anything was written" only for those statuses (producer raises them before INSERT / rolls
  back); 409 also says it does not prove the words were never saved. Everything else (transport, 5xx, other) → uncertain.

Criteria (pass/fail, predicted only):
| ID | Pass | Fail |
|----|------|------|
| BC1 | A still-attached old form after a same-hash redraw or route change neither POSTs nor draws | POST or draw from the old form |
| BC2 | `requestSubmit()` after a definite save sends nothing | a second POST |
| BC3 | Unresolved (`unknown`) attempt with fields equal to loaded version → navigation prompts | silent navigation |
| BC4 | Reply during a refused navigation is drawn only after the founder returns to the form; nothing drawn on the new page if accepted | early draw / lost outcome on Stay |
| BC5 | Malformed/duplicate/gapped/foreign/out-of-order loaded history → Save disabled, notice, no POST | POST with invented base |
| BC6 | Check: missing fields → unreadable; partial list never says "nothing has been saved"; edit after check clears it; label names the compared snapshot | wrong label, stale check shown, "different" for missing |
| BC7 | Success with a dirty inline editor (or `conv` in hash) does not drop the conversation: in place, or navigation keeps `conv` | conv/editor state lost |
| BC8 | Receipt not consumed by an unrelated hash, an older generation or a canceled navigation | notice on unrelated page |
| BC9 | Real validation 400 (true request, not response substitution) → "wrote nothing" and row count unchanged; response-stage substitution used only for after-commit uncertainty | conflation |
| BC10 | Test harness: `wait_route` + exact mounted project/form, fixture state reset per method, Fetch interception kept alive until the paused request is resolved, all waits bounded | hash+old element waits, Fetch disabled with a paused request |

Predicted residuals (before code): R1, R2 (same-hash redraw still rebuilds the form; the old attempt can no longer draw), R4, R5, R6, R7
kept. New: RA1 the shared `state.formDirty` set by brief typing stays true after an in-place success (shared flag, not cleared by
design). RA2 BA3 deferred draw needs a founder pointer/focus in the form. RA3 Python whitespace set is hand-listed; any error yields only
"uncertain". RA4 the client cannot distinguish 201 from other 2xx.

### Amendment 1 results (static only; 0 executions)
Commits: amendment `9b39dd9` (before code) → source `56ec029` (`cw/web/app.js` brief region only: `briefForm`, `briefHistory`, `brfVerdict`,
`brfFailure`, `brfCompare`, `brfGuard` kept, new `brfGen`, `brfScope`, `brfPyStrip`, `brfRowOk`, `brfHistory`, `brfSavedHash`; the
`partnerPage` call site is unchanged) → tests `f704ecd`, `ac98441` (`tests/test_brief_revision_browser.py`: 2 producer methods,
28 page methods; per-method fresh projects and validated teardown; interception kept alive with tracked held requests; `wait_route` /
bounded served waits; isolated helper and stand-in methods labelled). Nothing run, parsed or syntax-checked. Every BC row is **PREDICTED**.

| ID | Static prediction | Where |
|----|-------------------|-------|
| BC1 | pass: `owner()` needs newest generation; old form returns before POST | `test_bc1_…` (stand-in re-attachment) |
| BC2 | pass: `done()` early return | `test_bc2_…` (open-board stand-in) |
| BC3 | pass: `unknown` keeps `dirty()` | `test_bc3_…` |
| BC4 | pass: `deferred` drawn by `flush()` on pointer/focus | `test_bc4_…` |
| BC5 | pass: `brfHistory` → Save disabled | `test_bc5_*` (5 methods) |
| BC6 | pass: `brfRowOk` per row, partial headline, input clears check, `data-compared` label | `test_bc6_…`, `test_bv6_…` |
| BC7 | pass: in place when `state.inline`/dirty editors; `brfSavedHash` keeps `conv` | `test_bc7_*` (stand-in, isolated helper) |
| BC8 | pass: receipt bound to gen/nav/hash, dropped once passed | `test_bc8_…` (stand-in) |
| BC9 | pass: real 400 from `_clean_text`; 502 only as after-commit | `test_bc9_…`, `test_bv7_bc9_…` |
| BC10 | pass by construction of the test source | helpers `open_brief`, `hold`, `wait_served`, `tearDown` |

Residuals after this correction: R1, R2, R4–R7, RA1–RA4 as predicted. Further: RA5 a mutation `StaleNavigation` (workspace switched while
in flight) records the attempt as unknown but nothing is drawn (the form is gone). RA6 an unreadable loaded history shows empty fields
(no partial words are presented as the current brief). RA7 a success navigation still closes non-dirty inline editors through the shared
router (existing behaviour on any route change). RA8 the BC1/BC2/BC7/BC8 page methods use labelled stand-ins, not a real F4-D.3 editor.

## Correction under #161 (2026-12-24)
Goal: a new version of a brief never loses typed words silently, and "saved" is said only for the version this save created.

### Source as written, applied to `main` at `8ac034c`
- Source test file unchanged: 30 run, 6 passed, 0 failed, 24 errors. The errors came mostly from the test harness: it continued a
  request it had already released (`Invalid InterceptionId`), and the failures that followed cascaded. Run one at a time, 7 of the 24
  still errored: five `test_bc5_*`, `test_bc6_…` and `test_bv9_…`. `test_bv1_…` passed alone and failed in the file (it relied on
  running before the other producer test).
- Harness corrected, source code unchanged: the 31 test results of source origin all pass (30 source methods; `BriefProducer` and
  `BriefPage` as before). The source's own claims about its brief form held in these cases.

### Defects found in the source, and the correction
Criteria CB1–CB3 and CB6, CB8 restate the task's criteria; the others were written from reading the source before the correction was
run against them.

| ID | Pass | Source | Corrected |
|----|------|--------|-----------|
| CB1 | Sending a conversation message (which redraws the page) keeps the typed brief | FAIL: field emptied, no question | pass |
| CB2 | Leaving asks; Stay keeps the text; only a confirmed leave drops it; return shows the record | pass | pass |
| CB3 | Reload or close is asked while text is typed, also after a redraw, and not on a clean page | FAIL | pass |
| CB4 | The workspace-switch dialog never says "nothing has been saved" for a sent, unanswered save | FAIL | pass |
| CB5 | A moodboard guard installed after typing does not remove the brief from the question (was R1) | FAIL: silent loss | pass |
| CB6 | Someone else saved a newer version: typed text stays, the page says so, Save is refused, nothing overwritten | FAIL: replaced by theirs | pass |
| CB7 | A reply that arrives after a redraw reaches the form on screen | FAIL | pass |
| CB8 | A lost answer is still called uncertain after a redraw, and nothing is sent again | FAIL | pass |

Changes to the source's rules:
- BR10 replaced. No second guard: the brief uses #156's `state.page` (`atRisk`, `note`, reload listener) and `route()` names it beside
  `state.leave`, so a later board guard cannot replace it. `brfGuard` is removed.
- #156's `hold()` does not fit here and is off for the brief: it skips the whole redraw, so the conversation on the same page would
  not show a sent message. Instead the form itself is kept and placed into the redrawn page (`state.brief`), with its starting version,
  attempt state and outcome. It is rebuilt when nothing is typed and a newer version exists, after a definite save, and after leaving.
- BR12 widened: `state`, `setWorkspace`, `isDirty`, `confirmDiscard` (passes what is being left to `note`), `route` and `partnerPage`
  changed in `cw/web/app.js`. No server, stored-data, API or approval change.
- R1, R2, R4 and R7 are closed by the above.

Test file changes against the source: the harness corrections above; `test_bc1_…` records a newer version before redrawing (a redraw
with nothing new now keeps the same form); `_loaded_history` redraws when the address is unchanged; per-test reset also clears
`state.brief`; class `BriefKept` added (CB1–CB8).

### Results
- `tests.test_brief_revision_browser`, corrected, Linux, headless Chromium: 38 run, 38 passed, 0 failed, 0 skipped.
- The same file against the source `app.js`: 38 run, 31 passed, 6 failed, 1 error (exactly CB1 and CB3–CB8).
- Existing tests (all 113 modules `office/control.py select --base origin/main` chose, through `office/ci/run.py`): first pass 1,197
  run, 0 skipped, 20 failed. Of these:
  - 7 are listed in `office/ci/known_linux.json`.
  - 7 failed because the local checkout was shallow and lacked the old commits those tests read. With full history the seven modules
    concerned ran 105/105.
  - 6 are `tests.test_w1_5_browser` `test_a` and the five methods that depend on it. `test_a` reads the page as soon as the menu
    appears, sometimes before the page is drawn ("Loading…"). The same six fail on `main` at `8ac034c` (5 of 7 local runs); with this
    change the module failed in that way in 6 of 11 local runs and otherwise failed only the listed `test_b`. A probe of 16 first
    loads each showed the same split between drawn and not yet drawn on both. The test is not changed here.

### Not run, and limits
- Nothing ran on a Mac, in Google Chrome proper, or on the founder's data; the official full regression was not run. All data synthetic.
- After "someone else saved", the founder can compare, but there is no button to continue from the newer version: copy the text, leave,
  reopen, paste. #156's project form has such a button; the brief does not.
- Choosing another project or conversation with typed brief text now asks first. On Stay the project selector keeps the other choice
  (R6). "New conversation" creates the conversation before the question appears, so Stay leaves an empty one in the list.
- The typed text lives only in the open page. A confirmed discard, a confirmed reload or a crash loses it.
- CB5 calls the board's guard function (`mlHold`) directly; no real board was opened by the test.
- Other typed fields on this page (for example the manual bridge's paste box) are outside this task and were not changed.
- R5, R8 and RA1–RA4 stand as written; RA2 now also applies after a redraw, where the page draws the outcome itself.

## QA of `b2fed04` (issue #161): FAILED
QA failed the correction above. Its results stand as recorded; they did not cover these cases.
1. A save answered while a redraw was reading could leave empty fields and "No brief saved yet." although the version was stored.
2. "New workspace" with a typed brief asked twice, and Stay created the workspace without switching to it. A regression against `main`.
3. A redraw kept the typed text but moved keyboard focus to the page.

Criteria for the fix (from the QA report, fixed before the fix):

| ID | Pass |
|----|------|
| CB9 | Save sent, redraw reads before the commit, reply arrives, read delivered: the words stay, "Brief version N saved.", no older version shown as current |
| CB10 | Same, with the read after the commit: the save is still announced |
| CB11 | As CB9 while another editor keeps the page from navigating: words, footer and history do not show the older version |
| CB12 | "New workspace" with a typed brief asks once, and the new workspace is shown |
| CB13 | After a redraw the cursor is back in the brief field it was in |


### The fix and what was run
- A saved form is replaced only after its reply has been shown and the new read includes that version. Saving updates the footer and
  removes the history beside the form until the page is read again. The "New workspace" discard drops the brief with the other unsaved
  work. The focused brief field gets focus back after a redraw.
- `tests.test_brief_revision_browser`: 43 run, 43 passed, 0 failed, 0 skipped. The same file against `b2fed04`'s `app.js`: 43 run,
  38 passed, 2 failed, 3 errors (exactly CB9–CB13).
- Modules whose name contains "browser", or that drive a browser or name `app.js` (43 modules, full history): 270 run, 0 skipped, 10
  failed: 4 listed in `known_linux.json`, and 6 are the `tests.test_w1_5_browser` race below. That module, run once more alone, failed
  only the listed `test_b`. The other modules selected for this change were last run on `b2fed04`, not on this commit.
- `tests.test_w1_5_browser` `test_a`, `c`, `d`, `e`, `f` and `z` fail intermittently on unchanged `main` too (QA: 9 of 15 `main` runs,
  10 of 16 branch runs). The test is not changed.

### Limits added
- If a redraw's read fails, the error page replaces the form. The typed text is held and returns at the next successful redraw.
- Browser Back and Forward while the leave question is open can stack a second question (observed with QA's probe; the router's
  handling of this is not changed here).
- Focus is restored only to a field of the brief. Keys pressed while the page is being redrawn are lost.
