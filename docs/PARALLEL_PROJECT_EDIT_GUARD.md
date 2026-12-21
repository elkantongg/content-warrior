# CW-PARALLEL-PROJECT-EDIT-GUARD-01 — project edit leave guard and single-flight save (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction main `59af65b` (task based on `d1b16e9`), dispatch issue #50.
Branch `claude/epic-carson-m8xwwq` from main `7876560` (docs-only descendant of the instruction). Source only, **UNTESTED**. Not a
release, acceptance, merge or benchmark. Q12, F4-B.1 and historical regression `c751c2b` remain FAILED; Mac regression and
SUPPLEMENT-02 BLOCKED; F4-E not authorised. Independent of every other unmerged parallel branch (PR #49 and earlier).
Requirement served: W1a A4/A7 (create/edit projects, versioned writes), W1.5 W4/W12 (workspace scope, no cross-workspace effect),
W1f R1 (unsaved edits are never discarded silently), D-rules "silence is never approval" — user outcome: a project edit is not lost
by an accidental Cancel/Back and is not saved twice.

## Audit (main `7876560`, before code)
- `projectEditPage` (cw/web/app.js) builds name/summary/status/direction inputs; submit sends one `PUT …/projects/{pid}` with the
  loaded `version`, or `POST …/projects`, then sets `location.hash` to the returned id unconditionally. No single-flight: a double
  click or Enter while pending sends a second POST (duplicate project) or PUT. No same-workspace leave guard (`state.leave` unset);
  only the broad `state.formDirty` flag (any `input` in `#main` form) drives the cross-workspace prompt in `route()`/`switchWorkspace`.
- `api()` discards any response after a workspace switch (epoch) but discards only GETs after a same-workspace route change, so a slow
  mutation reply could redirect the user away from a newer page. Network failure (fetch TypeError) is shown as a raw error with no
  statement about whether anything was recorded. 409 text advises "reload" (which discards the form).
- Shared `confirmDiscard` text says "Leaving discards them; nothing has been saved." That is false while a request is in flight or
  after an ambiguous reply; it is shared and out of scope, so this page must not trigger it in those phases.

## Criteria (fixed before code)
- **PG1** Local only: changes are confined to `projectEditPage` and helpers local to it. Router, `api`, `confirmDiscard`, guards,
  server, schema, store and other pages unchanged. No new request, timer, poll, storage or background save; fields, ids, scoped URLs,
  CSRF, validation and the create/edit routes kept.
- **PG2** Dirty snapshot: dirty = any of name, summary, direction, status differs from the values loaded (status-only change counts;
  reverting all fields is clean).
- **PG3** Same-workspace leave (Cancel, Back, other route/deep link): when dirty and idle, the existing `state.leave` prompt asks;
  Stay keeps route and values; Discard leaves and sends no write. Clean navigation does not prompt.
- **PG4** Cross-workspace: the existing guard keeps working (dirty idle form prompts); a guard function reports the snapshot. No
  global state beyond the existing `state.leave`/`state.guards`/`state.formDirty` of this page.
- **PG5** Single flight: at most one POST/PUT per explicit submit while pending, including double click and keyboard Enter. The payload
  is frozen at submit; inputs and the submit button are disabled; form `aria-busy`; a `role=status` saving message that says the
  request was sent and leaving does not cancel it.
- **PG6** Definitive rejection (HTTP 4xx): inputs restored and unlocked, values kept, original `version` kept (no rebase). 409 says the
  project changed elsewhere, nothing was overwritten, edits are still in the form; no reload/retry/rebase advice, no automatic reload.
- **PG7** Ambiguous outcome (network failure, HTTP 5xx, 2xx without a valid returned id): never says nothing was saved; no automatic
  retry; tells the user to check the recorded project (link) before saving again, and for create that saving again may make a duplicate.
- **PG8** Pending/ambiguous navigation: no "nothing has been saved" prompt is raised by this page while pending or ambiguous (leave
  guard and cross-workspace dirty suppressed; the status text says leaving does not ask). Bounded local behaviour, documented.
- **PG9** Stale completion: if route, nav, workspace epoch or the form changed before the reply, the reply (success or error) does not
  redraw, redirect, change workspace or alter the newer page's dirty state.
- **PG10** Success: navigates only when still current and the returned id is `pr_`+16 hex (and equals `pid` on edit) to the scoped
  project route. No claim beyond the server response.

## Verification authored (not executed)
`tests/test_parallel_project_edit_guard_browser.py`: real server subprocess, headless Chrome, fictional workspaces A/B (F4-C.1
harness). REAL cases use actual scoped HTTP. CONTROLLED cases replace `window.fetch` in the page for project POST/PUT only with a
deferred/failing/malformed stub (SYNTHETIC responses; recorded call counts and payloads; no server write).

## Results (source only, UNTESTED)
- Branch `claude/epic-carson-m8xwwq` from exact main `7876560` (contains instruction `59af65b`). Criteria `b056c90ed667893635a0eeac66cae223b270e999` before source
  `00e945afc18f438776bae84190e630ce1c3af0b2` (`cw/web/app.js`, `projectEditPage` only: page-local snapshot, phase, `current()`, lock, uncertain outcome; sets the existing
  `state.leave` and pushes one `state.guards` entry), tests `0aa69363baabd03cda70315240c9c26cbb4d0cde`; report = branch head.
- 12 test methods authored (`Real` R1–R6 on actual scoped HTTP; `Controlled` C1–C6 with SYNTHETIC stubbed POST/PUT), **0 executed**:
  no syntax check, discovery, browser or test run (default 0 runtime; no admission evidence in this cloud routine). Existing tests
  unchanged; pin 1,012 unchanged in `tests/run_regression.py`, but discovery would count 12 more if this file were merged. Not accepted.
- Limits: (1) The shared `confirmDiscard` still says "nothing has been saved"; this page avoids triggering it while pending or after an
  uncertain reply, so leaving in those phases does **not** ask (stated on screen) — edits typed after an uncertain reply can be lost
  silently and, because the shared `#main` input listener re-sets `state.formDirty`, a later cross-workspace switch may show the shared
  text. (2) The cross-workspace prompt still also uses the broad `state.formDirty` flag, so a fully reverted form may still prompt there
  (existing conservative behaviour); the same-workspace prompt uses the exact snapshot. (3) HTTP 4xx is treated as a definitive
  rejection and 5xx as uncertain; this rests on server behaviour not re-verified here. (4) Cancel stays clickable while pending (the request
  is not cancelled; documented on screen). (5) C1's Enter key and click-on-disabled steps depend on Chrome focus behaviour; unverified.
  (6) Visual appearance and screen-reader output unverified. (7) R6 relies on the edit form loading the version before the external PUT.

## CW-PARALLEL-PROJECT-EDIT-GUARD-02 — single bounded correction (criteria fixed before code)
Dispatch issue #52; instruction main `f63cad7` (task based on `7876560`). Branch `claude/epic-carson-g0te31`, isolated descendant of
PR #51 head `8b2802251f3496638c57d93fc7aa0a6bc5983e40`; no other branch merged or rebased. Same scope (projectEditPage and local helpers,
this doc, the same test file, PROGRESS, Claude handover). Source only, **UNTESTED** unless stated otherwise below.

Server audit (main `f63cad7`, `cw/server.py` `_dispatch`, `h_project_create/update`, `cw/store.py`): the project POST/PUT paths reject
before any commit with JSON `{"error": str}` and status 400 (validation, malformed JSON), 401 (no session), 403 (Origin/CSRF), 404
(brand/project scope), 409 (stale `version`, PUT only; `Conflict` inside `BEGIN IMMEDIATE`, rolled back), 411, 413, 415, 421. Create
commits the INSERT before `get_project`, so a 5xx after create is genuinely ambiguous. Success returns the full row incl. `brand_id`.

- **PG11** Exact dirty: this form's own `input`/`change` events do not reach the shared `#main` listener (stopped at the form), and the
  page never writes `state.formDirty`; both the same-workspace `state.leave` and the cross-workspace guard read only the snapshot. Reverting
  every field (incl. status) is clean for both prompts; Stay retains values and route; confirmed discard sends no write. Other guard
  registrations and unrelated state are not cleared by this page.
- **PG12** Uncertain outcome (network failure, 5xx, unexpected status, error body without a string `error`, malformed/foreign success):
  the form is frozen (text fields `readOnly` so values stay copyable, status select and submit disabled, plus a read-only copy of the
  submitted values); no further POST/PUT from this form by click, Enter, `requestSubmit()` or `dispatchEvent(submit)`; the text says the
  save may or may not be recorded, nothing is retried, leaving neither cancels the request nor establishes the result, and to open the
  scoped check link (and come back for a fresh form) before saving again; no "nothing saved" prompt is raised (leave guard reports clean).
  No automatic GET, retry, overwrite or idempotency mechanism.
- **PG13** Definitive rejection only for the audited pre-commit statuses with a string `error` body: 400/401/403/404/411/413/415/421, and
  409 on PUT. The form stays editable, keeps the original `version` (409: no reload, rebase or retry advice), and dirty is the snapshot.
  Any other 4xx (incl. 409 on POST) is uncertain (PG12).
- **PG14** Validated success: a non-array object whose `id` is `pr_`+16 hex, whose `brand_id` equals the route's brand, and (edit) whose
  `id` equals `pid`. Anything else is uncertain and never redirects.
- **PG15** Ownership: nav/epoch/hash captured at function entry before any request. A stale page is never rendered and never registers a
  guard; submit on a stale form returns before any request or state change; a settlement (success or error) after nav/epoch changed or the
  form was detached changes nothing. If only the hash differs (a prompt is open), a success is shown in place with a link, without redirect.

### GUARD-02 results (source only, UNTESTED)
- Criteria PG11–PG15 `cabd294862ff350ec0234cd1c45e09ccaa3a5dc7` before source `dbb66e9156d6cec090b5cb32c1680774c8eebd3e` (`cw/web/app.js`,
  `projectEditPage` only) and tests `b066327e8bd854b7b1cd6e3de52738a13d04a6d2`; report = branch head. Dedup: no branch, PR, commit or claim for
  GUARD-02 existed at 02:20 UTC 21 Dec.
- Source: owner captured at entry and checked before render, submit and settlement; form `input`/`change` stopped at the form, page no longer
  writes `state.formDirty`; uncertain outcome freezes the form (read-only text, disabled select/submit, read-only copy of what was sent),
  guard reports clean, no resubmit from that form; definitive rejection only for audited statuses with a string `error` (409 PUT only);
  success requires object + id shape + matching `brand_id` (+ `id === pid` on edit); hash-only mismatch shows success in place.
- Tests: 17 methods authored (Real R1–R7 incl. R3b Back, R5 cross-workspace Stay/revert/discard, R5b clean revert, R7 real 400;
  Controlled C1–C7 incl. C5 eight unexpected/malformed/foreign subcases, C5b 409 on POST, C7 stale form), **0 executed**: no syntax check,
  discovery, browser or test run (default 0 runtime; no admission in this cloud routine). Teardown now navigates and confirms only the prompt
  raised by that transition. Pin 1,012 unchanged (discovery would add 17 if merged). Not accepted.
- Limits: (1) shared `confirmDiscard` text unchanged; in pending/uncertain phases this page raises no prompt (stated on screen). (2) Stopping
  this form's events at the form also hides them from any future `#main` listener (only `formDirty` today). (3) Status classification rests on
  the audited server code at `f63cad7`; a proxy or future handler could differ. (4) Cancel stays clickable while pending (request not cancelled,
  stated). (5) Barrier `__pg.settled` assumes the app reads the body via `res.json()`; network-mode barrier is two macrotasks. (6) C1/C4 key
  and click on disabled/read-only fields depend on Chrome focus behaviour. (7) Visuals and screen-reader output unverified. No third
  correction without founder decision.
