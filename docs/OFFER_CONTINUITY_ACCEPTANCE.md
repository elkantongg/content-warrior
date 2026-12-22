# CW-PARALLEL-OFFER-CONTINUITY-01 — offers and founder-selected context (source only)

Task: CW-PARALLEL-OFFER-CONTINUITY-01 (issue #77), founder parallel delegation `042fd97`, agency priority `4284f76`.
Baseline main `c9ee641` (instruction commit; partner.js blob `4aa7a3c4852d0cf0527397360f21ebb737765166`, identical to `87fb2d7`).
Branch `claude/epic-carson-hrp9t9`. Excludes composer PRs #74/#76 and every other candidate branch.
State: **SOURCE ONLY / UNTESTED.** Zero executions (no syntax check, discovery, browser, CI, install or inference).

## Scope
Only `offersBlock` in `cw/web/partner.js` and new local helpers directly beside it (prefix `oc`). New criteria doc, new test source
`tests/test_offer_continuity_browser.py`, PROGRESS line and Claude handover section. Not touched: conversationPanel/composer,
`scopeChoice`, `bridgeBox`, routing/office, retry/holds, `messageItem` contract, app.js/router, server, schema, AI contracts.

## Server facts read (before criteria; no change)
- `POST …/scope-preview` returns `interpret_scope`: `{scope, description, ambiguous[], narrowing, mentions[]}`; scope is
  `{targets:[{section,id,fields[]}|{section:"treatment",field}]}`; section must be within `TASK_SCOPE[task]`.
- `POST …/messages` with `offer` → `send`: `_check_offer` (reply offers exactly key, status offered, answers exact words, not
  held/discarded), hold refusal, scope gate, cap check, all before the user row is inserted; 429 (`CapReached`) is raised before any
  insert. The response is the whole conversation (`get`): `{id, brand_id, messages[], runtime, …}`. A new user row carries
  `assistance:"propose"`, `task`, `text`, `grounding.offer`; an assistant row may follow (any status). Other failures (incl. a
  lost response) may follow a committed user row and a model call.
- `POST …/messages/{mid}/more-context` reuses the answered user row (no new user row), keeps its consult control (F3-D.1 R2.1)
  and may add one assistant row with `usage.more_context_of = mid`, `usage.more_context_refs = refs`. 429 is pre-store.
- `POST …/bridge` with `refs` creates a user row (`grounding.bridge_turn`, `more_context_refs`) and a bridge turn; no model call.
  Returns `{turn: {id, brand_id, conversation_id, user_message_id, status, package, package_sha256, package_bytes, imports}, package}`.
- Read-only routes usable for inspection: `GET …/conversations/{cid}` and `GET …/bridge/{tid}` (known turn only).

## Criteria (fixed before code)
- **OC1 owner guard.** Every settlement (preview, confirmation, send, inspection) checks the owner snapshot taken at click
  (route generation, workspace epoch, active workspace, conversation id, node still connected) plus a per-block generation.
  A stale settlement renders nothing and never calls `route()`.
- **OC2 one mutation per block.** One in-flight or unresolved mutation per offersBlock across all its plan offers and its context
  control; every control of the block is disabled while busy, and old retained controls cannot start a second request.
- **OC3 preview validation.** The preview must match the `interpret_scope` shape and its targets must be within the chosen task's
  sections. Malformed output never sends and never falls back to a whole-task request; it shows a local refusal and frees the block.
- **OC4 deliberate scope/widen.** Narrow scope sends the exact previewed scope; widen keeps `scopeChoice`'s acknowledgement. Each
  confirmation fires at most once; cancel and reword send nothing and leave future deliberate choice possible. Reword states that an
  offer is bound to the original words (server rule) and points to writing a new message instead.
- **OC5 frozen choice.** Capability key, reply id, answered words, task, refs and consult fact are frozen at click. Ref checkboxes are
  disabled while a context request is in flight or unresolved; refs must be a subset of the rendered request list.
- **OC6 server authority preserved.** No change to the request bodies' meaning, no request key, no model/keyword/prompt change; the
  existing held/eligibility conditions for showing buttons are unchanged; the server still revalidates everything.
- **OC7 offer outcome.** A success is accepted only if the response is the same conversation and workspace and contains exactly one
  new user row (relative to the rendered view) with the frozen words, `propose`, task and `grounding.offer` for this reply/key. Then
  `route()` redraws from the server. Anything else: shown as unverified with what was observed, block stays locked.
- **OC8 more-context outcome.** Accepted only if same conversation/workspace, no new user row, and any new assistant row carries
  `more_context_of` = this reply and refs equal to the frozen refs. Zero new assistant rows is reported as observed (not as
  success of an AI call). The consult-only control of the answered message, when shown in the view, is stated as kept.
- **OC9 manual bridge outcome.** Accepted only if the turn's conversation and workspace match, status is open, `package` equals
  `turn.package`, `package_bytes` equals its UTF-8 length, and `user_message_id` is present. The package is shown read-only in this
  panel with a copy button. No claim that reloading recovers it; replying to this turn is not available from this panel (stated).
- **OC10 uncertainty.** 429 is a definitive refusal before storing: the block is freed. Any other failure, lost or malformed
  response is shown as uncertain (may already be stored and, for integrated routes, may already have called the AI), the selection
  stays visible, and no implicit retry occurs.
- **OC11 read-only inspection.** In the uncertain state an explicit "Check what was recorded" reads `GET` conversation (and, for a
  bridge, `GET` of a matching turn id found there). It lists records observed since the view was drawn that match the frozen choice,
  labelled "may not be from this click". Never attributed or treated as AI completion.
- **OC12 fresh consent before repeat.** After inspection a repeat requires a separate unticked acknowledgement that it may duplicate
  records and AI calls; the repeat re-runs the full guarded path (new generation).
- **OC13 text safety and scope.** All text via `h()` text nodes; no new polling, timers, storage or global state; no edits outside
  offersBlock and its `oc*` helpers.

## Tests (authored, not executed)
`tests/test_offer_continuity_browser.py`: deterministic fixture browser cases, fictional data, TEST FIXTURE runtime (NOT AI).
Counts and outcomes in Results.

## Results (source only; nothing executed)
Criteria `cbeff61` before source `a5874f4`; tests `6d01031`. Compare vs `c9ee641`: `cw/web/partner.js` (offersBlock + `oc*`
helpers), this doc, `tests/test_offer_continuity_browser.py`, PROGRESS, Claude handover section.
- Tests: 11 authored, **0 executed** (no syntax check, discovery, browser, CI). No criterion is claimed as passed.
- OC1–OC13: implemented in source as described; UNTESTED.

## Limitations
- Source review only; JavaScript was never parsed or run. The test file's waits/selectors are unverified against the real page.
- Success is judged against the rows in the rendered view: a record created by another tab in the same window can be reported as
  "new". Matches during inspection are never attributed to the click.
- An assistant row after a validated offer is not confirmed as the reply to this request; the redraw is authoritative only if it reads.
- Non-429 4xx answers (e.g. 409 "that reply does not offer this") are treated as uncertain although most are raised before storing;
  verifying each status is pre-store was out of scope. This is conservative, not a measured failure.
- After a validated success the page redraws; if that redraw fails, the block stays locked (`done`) until the page is reopened.
- A bridge package prepared here cannot receive its reply from this panel (bridgeBox redesign is out of scope); stated in the UI.
- `OC_TASK_SCOPE` mirrors `proposals.TASK_SCOPE` and could drift; the server re-checks.
- The more-context control now also requires a preceding user message in the view (needed for the bridge body); no eligibility change.
- Navigation between independent blocks or the composer is not coordinated (by scope).
