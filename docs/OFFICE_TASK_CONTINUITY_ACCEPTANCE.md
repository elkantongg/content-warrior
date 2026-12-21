# CW-PARALLEL-OFFICE-TASK-CONTINUITY-01 — acceptance (source only, UNTESTED)

Authority: founder parallel delegation `042fd97`, agency priority `4284f76`; READY entry in `docs/AGENT_HANDOVER.md` at main
`1e5d60e` (baseline `2ed2608` + coordination commit). Aligns W2-A A7–A9, W2-B D2/B6 and closeout handoff rules, W4-C.1 F1.
Branch `claude/epic-carson-7ch8x3`. Criteria below were committed before any source change.

## Scope
`cw/web/office.js` only: `tasksSection` (direct add form) and the mutation/control portion of `taskCard` before the
since-handoff rendering and the `workPackageView` call, plus adjacent isolated helpers. The card's return layout, work
package, bridge, routing, other pages, server, schema, approval and AI contracts are unchanged. New focused test source
`tests/test_office_task_continuity_browser.py` (fixture server, fictional data). Baseline `office.js` blob
`e32fc90a5e0786b522230ee56582f3e25fb3a070`.

## Server facts relied on (read from `cw/office.py`, `cw/server.py` at baseline)
- `create_task`: with `request_key`, a same-key same-digest retry returns the created task with `replayed: true` (200); a
  same key with a different digest is a 409; a new task is 201. Validation (400), unknown project/dependency (404) and
  the task limit / cycle (409) are refused before anything is stored. The response does not echo the key.
- `act` / `provide_input`: version-guarded; a version mismatch or a state rule is a 409 before commit; validation is 400.
  After commit the handler reads `get_task`, whose failure (5xx) can follow a real commit. The response is the full task
  with `events` (each with `version`, `action`, `to_status`, `detail`). Our committed update produces exactly version
  `rendered + 1`; an event there with the expected action is consistent with this call but does not prove the caller.
- Action → event: start→`started`, handoff→`handed_off`, approve→`approved`, request_changes→`changes_requested`,
  complete→`completed`, cancel→`cancelled`; input→`input_provided` with detail `<label>: provided|cleared`.

## Criteria (fixed before code)
- **OT1 Add immutable body/key.** The first send captures the full body (responsibility, title, description, depends_on,
  inputs, deliverables) and the key once; every retry of that attempt sends the byte-identical body and key. One request in
  flight; the whole add form (fields, checkboxes, Add) is frozen while sending or unresolved. Drafts are never cleared on
  failure.
- **OT2 Add outcome classes.** Known success only for a 2xx object whose `id` matches `ot_` + 16 hex, `brand_id`/
  `project_id` equal the page's, and `responsibility`, `title` (trimmed), `description`, `depends_on` (as a set) and
  `deliverables` equal the captured body. Definitive refusal: 4xx from the server with no earlier uncertain attempt on this
  key → notice, form unfrozen, drafts kept, a fresh key for the next send. Unknown: network loss, 5xx, malformed or
  foreign 2xx → form stays frozen; explicit "Retry the same request" (same key, same body), read-only "Check current
  tasks", or "Abandon this attempt" only after an explicit duplicate-risk acknowledgement (new key afterwards).
- **OT3 Uncertainty is sticky.** A refused or failed retry after an unknown attempt never presents the attempt as refused:
  it stays unknown. No automatic retry or new key. The check lists current tasks with the same title and states that a
  matching title does not identify this attempt (the key is not viewable). Nothing is created by a check.
- **OT4 Card single flight.** One mutation per card at a time: while one is sending or unresolved every action, handoff,
  input Save, note, deliverable pick and input box of that card is frozen. The request carries the rendered version and the
  explicit action/fields captured at click; later edits to the note/picks/input do not change what was sent.
- **OT5 Card known success.** Only a 2xx object with `id` equal to the task, matching `brand_id`/`project_id`, integer
  `version` > rendered, and an event at `rendered + 1` with the expected action (and, for input, the expected label and
  provided/cleared) counts as success. Status is never inferred from the stale DOM.
- **OT6 Card refusal vs needs-check.** 400/404 → definitive refusal: notice, controls unfrozen, note/picks/input kept.
  409, 5xx, network loss or a malformed/foreign 2xx → needs-check: the submitted intent (action, version, note, refs or
  value) is shown as text, controls stay frozen, the only way forward is an explicit read-only "Check this task" (GET task)
  that shows current status, version and events after the rendered version without claiming they belong to this call, then
  an explicit "Show the current task" that redraws (disclosed: unsent note/picks on this page are discarded). No automatic
  rebase of approve/complete/handoff, no automatic retry. A failed check keeps needs-check.
- **OT7 Ownership.** Every settlement (add, card mutation, check) applies only while its element is connected and the
  route (`state.nav`, `state.shownHash`) and workspace epoch are those it started under; otherwise it changes nothing on
  screen and never reloads.
- **OT8 Section coordination.** A verified success reloads automatically only when no other add/card operation in the
  section is sending or unresolved and the add form holds no unsent draft; otherwise it shows a success notice with an
  explicit "Show updated tasks" control (disclosing what a redraw discards).
- **OT9 Existing semantics kept.** Blocked start, founder-only complete, approve disabled while changed-since-handoff is
  blocking, request-changes note, refreshed handoff, input clear/provide and explicit cancel are unchanged; no new action,
  no client-side gate replaces a server gate, no acceptance inferred.
- **OT10 Honest limits.** Recorded below; tests separate injected responses from server facts.

## Results (source only, UNTESTED)
- Commits: criteria `4a4cfd6` before source `26c49f2`; tests `36fe4d8`. Scoped diff: `cw/web/office.js` (tasksSection, the
  taskCard prefix up to `inputs`, new `ot*` helpers above them); new test file; this document, PROGRESS, own handover section.
- OT1–OT9 implemented as written. Card errors now render in a per-card `[data-testid=ot-op]` box inside the card's actions
  row instead of the section `msg` (still passed to `workPackageView`, unchanged).
- Tests: 12 authored browser methods in `tests/test_office_task_continuity_browser.py`, **0 executed**; no syntax check,
  discovery, browser, CI or other run. Each states which outcomes are server facts and which are injected.
- Not measured: whether existing `test_w2a_browser`, `test_w2b_browser`, `test_w4c_browser` and other Office tests still pass.
  A test that leaves an unsent add-form draft or card note and expects an automatic reload after another success would now
  see the OT8 notice instead (intended, unverified).

## Limits (known before code)
- A matching event at `rendered + 1` is consistent with, not proof of, this caller; two founders' tabs taking the same
  action at the same version are indistinguishable from the response.
- No cross-view persistence: navigation or an explicit redraw discards unsent notes/picks/drafts (disclosed on screen).
- The add check cannot see request keys; it can only list same-title tasks.
- (after code) Card success needs an event exactly at rendered + 1 in the response; a server that ever stopped returning
  `events` would turn every success into needs-check (fail-safe, not silent). A 409 from a pre-commit state rule (e.g.
  missing inputs) also goes to needs-check rather than refusal, by design (OT6). After a success that does not redraw, the card
  and form stay frozen until "Show updated tasks". Cancel stays an unconfirmed explicit click, as before. `request_changes`
  with an empty note is a server 400 refusal (drafts kept).
