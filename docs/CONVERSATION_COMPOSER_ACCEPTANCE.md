# CW-PARALLEL-CONVERSATION-COMPOSER-01 — conversation composer continuity

Status: criteria fixed BEFORE code (this commit). Source only, UNTESTED: no syntax check, test discovery, browser run, CI,
install, probe or inference was executed (task bounds). Fictional fixture data only.

Authority: founder parallel delegation `042fd97`, agency priority `4284f76`; ChatGPT handover entry
CW-PARALLEL-CONVERSATION-COMPOSER-01 (main `dee02f8`, coordination on `1b537d0`). Aligns W1f F2–F5/F9/F11, W1f-C C4,
W1f-D N1–N3, F3-D S4.1, F4-C.3 N9 and the F4-D.3 message/editor boundary.

## Scope
`cw/web/partner.js` `conversationPanel` composer only: Send, read-only scope preview, scope confirmation and outcome,
plus local helpers inside that function. Untouched: shared `scopeChoice` (other callers), `bridgeBox`, offers, retry /
more-context / hold logic, inline editors, moodboard, app.js, server, runtime, schema, AI contracts.

## Server facts this relies on (read, not changed)
- `POST …/scope-preview` returns `interpret_scope`: `{scope, description, ambiguous[], narrowing: bool, mentions[]}`;
  read only, no model call. A narrowing request with no certain reading has `scope: null` and ≥1 `ambiguous` reason.
- `POST …/messages` validates (`message_body`), checks holds/scope gate/conversation scope/delegation and the daily cap,
  then STORES the user row, then may call the model, then `_finish` stores the reply and may import a proposal
  (which can raise after the user row and model call were committed). It returns the full conversation (`get`).
  There is no request key. `CapReached` (HTTP 429) is raised only before the user row is stored.
- `consult_only: true` with `assistance: propose` is refused by the server (422).

## Criteria (pass/fail, fixed now)
- **CC1 ownership.** The composer captures its mount owner (workspace epoch, nav counter, brand, conversation, hash).
  No preview, confirm, send, check or unlock may start, and no settlement may render, clear a draft or call `route()`,
  unless the owner is still current and the composer is attached.
- **CC2 single flight.** One preview or send at a time per composer; Send is disabled while a preview or send is in
  flight; duplicate clicks start nothing.
- **CC3 supersede.** Editing text, mode, task or consultation while a preview is in flight or a scope choice is shown
  discards that preview (generation counter); its late response renders nothing and its confirm/widen/reword controls
  post nothing. A confirm also re-checks the current inputs against the preview snapshot before posting.
- **CC4 preview validation.** A preview without a boolean `narrowing`, or narrowing with neither a usable scope
  (object + non-empty description) nor ≥1 ambiguous reason, is shown as unreadable and nothing is sent. No missing or
  malformed reading is treated as broad. Widening keeps the existing explicit acknowledgement (shared `scopeChoice`).
- **CC5 consultation.** Consultation-only ticked with Structured proposal selected is refused in the UI with an
  explanation; mode is never switched automatically; nothing is sent.
- **CC6 frozen payload.** The exact body is frozen at the explicit send; inputs are read-only until the outcome is known.
  One request per attempt; no automatic retry; no invented idempotency key.
- **CC7 outcome validation.** A success response counts as "stored" only if it is this conversation (id and brand) with
  a messages array containing a NEW user message (id not in the history captured at mount) with exactly the sent words
  and assistance. Anything else is "outcome unknown". Matching text is not claimed as proof that this click caused it.
- **CC8 refusal classification.** Only HTTP 429 (daily cap, raised before storing) is reported as "not stored"; every
  other failure, lost response or malformed success is "outcome unknown: the message may already be stored and an AI
  call may have been made". Text is kept.
- **CC9 explicit check and unlock.** In "unknown", the founder can run a read-only check of the current conversation
  showing new messages since mount (no caller attribution) and/or unlock the composer only after ticking an explicit
  acknowledgement of possible duplicate messages and AI calls. Unlocking never sends; a later Send goes through the
  normal fresh preview/confirmation. Nothing is retransmitted automatically.
- **CC10 drafts.** Success clears the textarea/draft only if it still holds the sent words; failures keep the text and
  the per-conversation in-memory draft. A detached or superseded settlement never touches drafts. No new persistence.
- **CC11 bridge interlock.** While a send is in flight or unknown, the composer's bridge export button is disabled
  (local, no bridgeBox change) so the same words cannot be exported while the direct turn is unresolved.
- **CC12 leave guard.** A sending or unknown turn counts as unsaved work for the existing navigation guard.

## Tests (authored, not executed)
`tests/test_conversation_composer_browser.py`: deterministic held / injected responses via a page-level `fetch` wrapper
around the real fictional fixture server. Injected outcomes are labelled as injected; server facts come from the API.

## Results (source only, UNTESTED)
Criteria `382dd74` before source `935d5bf`; tests `02bd0f5` (10 authored methods, 0 executed). No syntax check, discovery,
browser, CI or existing test re-run; no criterion is claimed as passed. Existing W1f-C/W1f-D/F3-D browser tests were not
re-run against the change.

## Limitations (static)
- The scope preview contract cannot bind a draft revision; the server's own `scope_gate` re-check stays the authority.
- Matching words in a new user message are not proof that this click stored it (no request key in the API); a message
  added in another tab with identical words would read as "found".
- Only 429 is classified as not stored. A 422/409 raised by `message_body` or the pre-store gates is also pre-commit, but
  the same statuses can come from the proposal import after the user row is stored, so they are shown as unknown.
- A settlement after the view was replaced touches nothing, so the per-conversation in-memory draft may still hold the
  sent words when the founder returns; the leave guard (CC12) warns before leaving while sending or unknown.
- The bridge interlock covers this composer's export button only; the bridge reply import, offers, retry, more-context,
  inline editors and other views are not coordinated. The bridge `done` callback now routes only if this view is live.
- Unknown state lives in the mounted view only; any rerender or navigation drops it (disclosed, no persistence added).
- `scopeChoice` widening ids still use `Date.now()` (shared, untouched).
