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

## Amendment 1 — CW-PARALLEL-OFFICE-TASK-CONTINUITY-02 (criteria fixed before code)
Authority: READY entry in `docs/AGENT_HANDOVER.md` at main `1b537d0` (issue #71), correcting the ChatGPT review of PR #70
head `6c3f952`. Branch `claude/epic-carson-15vneh`, a descendant of `6c3f952`. Same scope (tasksSection, the taskCard
mutation prefix before `inputs`' rendering, adjacent `ot*` helpers), this document, the focused test file, PROGRESS and the
Claude handover section. No server, router, work-package, bridge or approval change.

Further server facts (read from `cw/office.py`, `cw/server.py`, `cw/validation.py` at `1b537d0`):
- Every task event row carries `version`, `action`, `from_status`, `to_status`, `detail` and a `snapshot` of the task right
  after that change (`responsibility`, `title`, `description`, `depends_on`, `inputs`, `deliverables`, `handoff`,
  `review_note`, `status`). Creation writes event version 1, action `created`, `from_status` null, status `open`.
- Text is stored stripped (`validation._str` strips and cleans); `depends_on`, `inputs` and `deliverables` keep the sent
  order; an `info` input is `{kind, label}` plus `value` only when non-empty. Action `detail` is the stripped note
  (empty for start/complete/cancel as sent here); approve/request_changes store the note as `review_note`; a handoff stores
  `{deliverables: [{kind, id, label, …}], note, at, holder, inputs}`; input events keep the status.
- Refusal paths: request validation (400) and CSRF/body checks (400/403/413) happen before or inside the rolled-back
  transaction. Every `NotFound`/`Conflict` inside `act`/`provide_input`/`create_task` also rolls back, but the handlers then
  call `get_task` AFTER the commit, which can itself answer 404 (project or task gone) or 500. A 4xx without the server's
  JSON `{error}` body may come from something other than this server.

Criteria (OT1–OT10 still hold except where corrected here):
- **OT11 View ownership.** The section captures one owner at construction (`state.nav`, `state.shownHash`, `state.wsEpoch`
  and its element). Every initiating or settling click (Add, retry, check, abandon, card action, input Save, card check,
  redraw, Show updated/current) first requires that owner to be live (element connected, same nav/hash/epoch); otherwise it
  does nothing and sends nothing.
- **OT12 Attempt identity.** Each add attempt and card operation is an object; every callback captures it and acts only
  while it is still the current one (and in the expected phase). Only the Add button starts a fresh attempt (new body, the
  current key); retry/check/abandon act on their captured attempt only and never create a new body or key. A check that
  settles after its attempt was abandoned or replaced changes nothing. Retry is refused while that attempt is checking.
- **OT13 Creation verified from the creation event.** Known add success needs: id `ot_`+16 hex, this brand/project, and an
  event at version 1 with action `created`, `from_status` null, `to_status` `open` and a snapshot whose responsibility,
  title, description (both trimmed), depends_on, inputs (canonical deep equality) and deliverables equal the captured body.
  Current mutable fields are not compared (a replay may follow later edits). It is still not proof of the caller or key.
- **OT14 Card success verified from the event at rendered + 1.** Needs this task id/brand/project, integer version >
  rendered, and the event at rendered + 1 with the expected action, `from_status` = rendered status, the expected
  `to_status` (start→in_progress, handoff→handed_off, approve/complete→approved, request_changes→changes_requested,
  cancel→cancelled, input→unchanged), snapshot status = `to_status`, detail = stripped note (actions) or `label: provided|
  cleared` (input), and in the snapshot: approve/request_changes `review_note` = stripped note; handoff `handoff.note` =
  stripped note and `handoff.deliverables` kind/id = sent references in order; input the info item's `value` = stripped value
  (absent when cleared). Anything else is unknown. The notice names the original event version and, separately, the current
  version/status if later changes exist.
- **OT15 Conservative refusal.** A definitive refusal needs an `ApiError` carrying the server's JSON `{error}` string AND a
  status whose server path is pre-commit: card 400/403/413; add 400/403/409/413 (only with no earlier uncertain attempt on
  that key). 404, other 4xx, 5xx, loss, StaleNavigation, malformed or foreign 2xx are unknown. A card 409 is worded as
  unknown (another or this change may be recorded), not "not applied".
- **OT16 Checks validate scope.** Card check accepts only this id/brand/project, integer version ≥ rendered, a known status
  and events that each have an integer version and string action; add check accepts only a `tasks` array whose entries are
  this brand/project with `ot_` ids. Otherwise the reply is not shown as current facts and the state stays unresolved.
- **OT17 Redraw coordination.** Every redraw control (Show updated tasks, Show the current task) goes through the section:
  while another operation is sending it refuses and says which; while another is unknown, or an unsent draft exists, it
  requires an explicit acknowledgement naming them before redrawing. Automatic redraw only when nothing else is sending or
  unknown and no draft exists. A known success that is not redrawn keeps its card frozen with a notice saying why.
- **OT18 Drafts.** The add-form draft includes a changed responsibility; a created-but-not-redrawn form is not a draft;
  card drafts exclude exactly the frozen submitted intent. No new persistence, timer, storage or global guard; a failed
  redraw by the router cannot be held locally (limit, disclosed).

## Amendment 1 results (source only, UNTESTED)
- Commits: criteria `f3703fc` before source `b1e9427`; tests `5ad3d19`; branch `claude/epic-carson-15vneh` from PR #70 head `6c3f952`.
  Scoped diff: `cw/web/office.js` (helpers, tasksSection add logic, taskCard prefix through the card draft rule; return layout,
  `workPackageView`, bridge and router untouched), the test file, this document, PROGRESS, own handover section.
- OT11–OT18 implemented as written. `otOwner` (click-time ownership) is replaced by the section owner `co.live()`; the unused
  `co || otCoordinator(reload)` fallback is removed (tasksSection is the only caller).
- Tests: 23 authored browser methods (12 earlier + 11 new: OT11 stale attached view, OT12 superseded check/old retry, OT13
  replay after edit and wrong creation inputs, OT14 wrong handoff note and wrong input value, OT15 404-after-commit and
  foreign 400, OT16 foreign check reply, OT17 manual redraw with unknown/sending and failed redraw, OT18 responsibility-only
  draft), **0 executed**; no syntax check, discovery, browser, CI or other run. Earlier cases are unchanged.
- Limits: matching events are still not proof of the caller or key. `validation._clean_text` may change a description or note
  beyond stripping; such a genuine success reads as unknown (fail-safe). A 404 for an unknown dependency on Add, or a
  missing-input 409 on a card, is now unknown rather than refused, by design. When the router's redraw fails, the success
  notice cannot be kept locally; old controls become inert (OT11) rather than reloading. Existing Office browser tests were
  not re-run.
