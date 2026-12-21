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

## Amendment OC-02 — CW-PARALLEL-OFFER-CONTINUITY-02 (criteria fixed before code)
Task CW-PARALLEL-OFFER-CONTINUITY-02 (issue #79), instruction main `680c19b`, baseline PR #78 head `ebfae50`, branch
`claude/epic-carson-ttyqab`. Corrects the ChatGPT review findings only; same scope (offersBlock + `oc*` helpers, this doc, the
same test file, PROGRESS, Claude handover). SOURCE ONLY / UNTESTED. OC1–OC13 stay; where they conflict, R1–R12 below govern.

Additional server facts read (no change): `scope_body` (1–20 targets; treatment `{section,field}` with field in
`planning.TREATMENT_FIELDS`; item `{section,id,fields}`, id `^[a-z]{2}_[0-9a-z_]{1,40}$`, fields unique, non-empty, within
`ITEM_FIELDS[section]`; no repeated target; section within `TASK_SCOPE[task]`). `interpret_scope` always returns exactly the five
keys; not narrowing ⇒ scope null, description "", ambiguous [], mentions []; narrowing without scope ⇒ ≥1 reason, description "";
with scope ⇒ ambiguous [], description `scope_text` ("Only …"), all targets of one item section (mentions one per target) or all
treatment (mentions []). Messages: id `ms_`+16 hex, role user|assistant, assistance discuss|propose, status
stored|not_sent|ok|failed, rows carry conversation_id/brand_id. Offer user row: propose, task, `grounding.offer` exactly
{reply_message_id,key}, status stored or not_sent (not_sent ⇒ no model call, no assistant row). More-context: no user row; the
assistant row (if a call ran) is discuss, task null, `usage.more_context_of`/`more_context_refs`; the answered user row keeps
`consult_only`. Bridge: user row discuss/stored with `grounding.bridge_turn`, `more_context_refs`, `consult_only` iff the answered
message had it; turn id `bt_`+16 hex, status open, reply_message_id null, imports [], `package_sha256` = SHA-256 hex of package.

- **R1 construction-time owner.** Owner (nav, workspace epoch, active workspace, brand, conversation, project, location hash) is
  captured when offersBlock is built. Every start, read, POST, settlement and state change requires that owner to be current, the
  block attached and the acting control attached inside the block. A detached or old-route control never starts or adopts anything.
- **R2 readiness before freezing.** A fresh click first checks readiness (idle, owner live), then reads the current ticked refs; a
  refused begin freezes nothing. A repeat uses exactly the choice frozen by the attempt it repeats, only after inspection and consent.
- **R3 full preview validation.** Exact five keys and the shapes above, internally consistent narrow/broad/ambiguous, non-empty
  reasons and description, 1–20 distinct valid targets inside the task, fields per `ITEM_FIELDS`. Anything else offers no action.
  `OC_*` constants mirror server tables (drift limit disclosed); the server re-checks and keeps the widen acknowledgement.
- **R4 conversation receipt.** Response (and inspection read) accepted as evidence only if: exact conversation/brand/project,
  messages an array of rows with canonical unique ids, valid role/assistance/status, matching conversation_id/brand_id, and every
  row of the rendered view still present. Otherwise malformed: uncertain, never success.
- **R5 offer outcome.** Exactly one new user row, matching words/task/propose/offer binding, status stored or not_sent (shown
  distinctly); new assistant rows: zero, or one propose row of this task with status ok|failed (only if user row stored). Any other
  new row ⇒ uncertain. No AI completion is inferred from status.
- **R6 context outcome.** No new user row; zero or exactly one new assistant row matching discuss/task null/more_context_of/refs;
  the answered message keeps its consult fact. Zero is reported as "no reply recorded" without claiming a call ran or did not.
  Two or more, or any mismatch ⇒ uncertain.
- **R7 bridge outcome.** Response keys exactly {turn, package}; turn canonical id, this conversation/brand, open, no reply, imports
  [], new canonical user_message_id not in the view, package equal and byte count equal, sha256 64 hex and, where the browser can
  compute it, equal to the computed digest (stated as checked or not checked; never claimed otherwise). The stored user row is
  checked only by an explicit read-only "check" (GET conversation): exactly that id, words, refs, consult, discuss/stored,
  bridge_turn = this turn. A 429 on this route is treated as unknown.
- **R8 inspection by known id.** A bridge turn read during inspection must return exactly the requested id and match the matching
  row. No package is shown unless the turn validates.
- **R9 read-generation guard.** Each inspection increments a read generation, clears earlier results/acknowledgement first and
  disables repeat while reading; acknowledgement, repeat and "show" act only for the current attempt, read generation and phase.
  A failed read leaves no actionable stale acknowledgement.
- **R10 no implicit retry; truthful limits.** No automatic retransmit; repeat needs explicit consent; navigation limitation
  stated; no shared guard, router or global state change.
- **R11 tests.** Authored deterministic fixture cases for: old attached and detached start, settled late response, fresh refs after
  a refused begin, narrow and acknowledged widen, held/eligibility, malformed/contradictory preview, foreign/duplicate/out-of-scope or
  missing prior row, context zero/multiple/malformed, manual wrong turn/user/refs/package and readback, stale ack while a fresh read
  is pending/after failure, no unintended POST. Real fixture server facts vs injected outcomes labelled.
- **R12 stop rule.** If a shared API, contract, storage or router change is needed, stop rather than expand.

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

## Results OC-02 (source only; nothing executed)
Criteria R1–R12 `56fb7ca` before source `6e83abf`; tests `7738a0e`. Base PR #78 head `ebfae50`; no other branch merged or picked.
Files changed vs `ebfae50`: `cw/web/partner.js` (offersBlock + `oc*` helpers only), this doc, `tests/test_offer_continuity_browser.py`,
PROGRESS, Claude handover section. Untouched: scopeChoice, bridgeBox, messageItem, composer, routing/office, retry/holds, app.js, server.
- Tests: 21 authored in the file (11 from OC-01, 10 new `test_oc02_*`), **0 executed** (no syntax check, discovery, browser, CI).
  New cases use the real fixture server for narrow/widen, late settlement and bridge readback; previews, receipts, read failures and
  holds are INJECTED in the page (`fake`, `holdfake`, `hold`) and labelled. No criterion is claimed as passed.
- R1–R12 implemented in source as described; UNTESTED.

## Limitations OC-02
- JavaScript never parsed or run; selectors, waits and the `settle()` continuation check are unverified against the real page.
- `OC_*` tables mirror `proposals.TASK_SCOPE/ITEM_FIELDS/MAX_SCOPE_TARGETS` and `planning.TREATMENT_FIELDS`; they can drift (server re-checks).
  The preview "Only " description prefix mirrors `scope_text`; a wording change there would make every narrow preview refused (fails safe).
- SHA-256 is checked only where `crypto.subtle` exists (secure context); otherwise the package says "not checked". Stored-row binding of a
  bridge package is confirmed only by the explicit read-only check, never automatically.
- A bridge turn that already has an import attempt (imports non-empty) is not shown during inspection (conservative).
- "New" rows are relative to the rendered view: another tab's matching record can be reported; never attributed to the click.
- An accepted offer with zero assistant rows (stored) still redraws; the redraw, not this block, is authoritative.
- Non-429 refusals stay conservative "uncertain"; a 429 on the bridge route is treated as unknown (not verified as pre-store).
- Repeat after a failed `begin` leaves the uncertain notice visible but inert; a fresh deliberate click remains available.

