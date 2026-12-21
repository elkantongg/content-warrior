# CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-01 — criteria (fixed before code) and results

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-01 (dispatch issue #81). Baseline main `2d1a4d8` (instruction
commit on `680c19b`). Authority: founder delegation `042fd97`, agency priority `4284f76`. Aligns F2-C K10/H7, F2-D Y7/Z11, F3-C P6,
F3-D S4/S10/S12, F3-D.1 R2.1. **SOURCE ONLY / UNTESTED**: no syntax check, discovery, browser, test, CI, install, probe or inference.

## Scope
`bridgeBox` and new adjacent `mb*` helpers in `cw/web/partner.js`; this document; new `tests/test_manual_bridge_continuity_browser.py`;
PROGRESS and the Claude handover section. Untouched: `offersBlock`, `conversationPanel` and its call to `bridgeBox(b, conv, text, done)`,
`scopeChoice`, `api`/router/`StaleNavigation`, clipboard and shared helpers, server, schema, AI contracts, holds, existing tests and evidence.

## Server contract read (actual, `cw/conversations.py`, `cw/server.py`, `cw/store.py`)
- `POST …/bridge` (export, 201): `{turn, package}`; `turn` = full `bridge_turns` row (`id` bt_+16 hex, `brand_id`, `conversation_id`,
  `user_message_id` ms_+16 hex, `revision` 16 chars, `package`, `package_sha256`, `status` open, `reply_message_id` null, `created_at`,
  `answered_at` null) + `imports` [] + `package_bytes`. One transaction: a user row (role user, status stored, assistance discuss,
  grounding `bridge_turn` = turn id, optional `consult_only`, `more_context_refs`) and the turn. 400 (validation) and 409 (refs gone) are
  raised before commit (rolled back). Any other failure, or a lost response, may follow a commit.
- `GET …/bridge/{tid}` (200): same row shape with the import receipts (`id`, `outcome` accepted|refused, `reason`, `raw_sha256`,
  `raw_bytes`, `declared_runtime`, `created_at`). Read only. 404 for another workspace's or conversation's turn.
- `POST …/bridge/{tid}/reply` (201): returns the whole conversation (`get`). 400 = validation before the transaction; 404 = scope, before
  the body is read. 409 = refused: **an import receipt (outcome refused) was stored**, nothing added to the conversation. Accepted:
  receipt + one assistant row (`runtime.provider` = `manual_bridge`, `runtime.turn` = tid, `context_sha256` = package sha). The turn is
  answered only for a bound or acknowledged readable reply; an unreadable reply or an unacknowledged plain-text note leaves it open.
  Freshness, binding, replay, superseded, expired, stale, holds and authority are decided by the server only.
- No model is called on any bridge route. Conversation history (`GET …/conversations/{cid}`) carries each user row's `grounding.bridge_turn`.

## Criteria MB1–MB14 (pass/fail defined now; evaluated only by a later authorised run)
- **MB1 owner.** `bridgeBox` captures at construction an immutable owner (nav, workspace epoch, brand, conversation, project, hash). No
  POST, read, redraw, textarea/draft change, copy or `done()` happens unless the box is attached and the owner still matches.
- **MB2 single flight.** At most one export, read or import per box at a time; duplicate clicks during flight start nothing.
- **MB3 frozen export.** Words and consultation choice are frozen at click. The textarea and draft are cleared only if they still hold the
  frozen words; newer words are never cleared.
- **MB4 export receipt.** A package is shown only after the response is validated: canonical ids, same brand/conversation, open, user row id
  not previously in the rendered history, `package` string whose UTF-8 length equals `package_bytes`, and SHA-256 equal to
  `package_sha256` computed in the browser. Missing digest support or any mismatch → package not shown or copyable; state unknown.
- **MB5 export uncertainty.** 400/409 are shown as "nothing was prepared" with words retained and a fresh deliberate attempt allowed. Any
  other failure or malformed 201 locks export; words kept; no automatic retry. An explicit read-only check of this conversation lists new
  user rows with the same words and a bridge turn, labelled "observed, not proof it came from this click". Repeat requires a duplicate-risk
  acknowledgement bound to the current read generation.
- **MB6 resume list.** From the rendered conversation only: up to 10 most recent distinct canonical `bridge_turn` ids on user rows, each
  labelled with words excerpt, time, consultation and stored refs. No ids invented, no cross-scope lookup.
- **MB7 reopen.** Explicit selection reads only the known turn by GET; the result must match the selected id, brand, conversation and the
  user row id, with byte length and browser SHA-256 of the package. Mismatch or no digest → not shown. Shows open/answered, receipts
  (accepted/refused with reason), reply id; open status is not presented as fresh (server decides at import).
- **MB8 import freeze and guard.** Raw reply, declared tool and acknowledgement are frozen at Add; single flight; precommit failures (400,
  404) keep the input and allow a deliberate new attempt.
- **MB9 import receipt.** 201 is validated (conversation id/brand, messages array, canonical unique ids) and a new assistant row for this
  turn (`runtime.turn`, `manual_bridge`) is looked for. The outcome is then classified from an explicit read of the turn: answered (reply id
  = new row), recorded note left open (accepted receipt, turn open), or unknown. Matching history is never presented as proof of this click.
- **MB10 409.** Shown as refused with "the attempt was recorded; nothing was added", input kept; an explicit read shows the stored receipt.
- **MB11 import uncertainty.** Other failure or malformed 201 locks Add. Explicit read-only check of the turn shows status and receipts whose
  `raw_sha256`/`raw_bytes`/declared tool match the frozen input. Answered → no repeat. Otherwise repeat needs an acknowledgement bound to
  that read generation. No automatic retry, no automatic conversion to acknowledgement.
- **MB12 conversation refresh.** Only an explicit "Show it in the conversation" button calls `done()`, and only while the owner is live.
- **MB13 copy.** Copy only on an explicit click, only of a validated package of the current attempt while the owner is live.
- **MB14 labels.** Manual development/reference route, declared tool unverified, fictional/non-confidential reminder kept; package prepared
  is distinguished from any AI action; navigation away loses this local notice (stated).

## Results (SOURCE ONLY / UNTESTED)
- Commits: criteria `f7ecca2` before source `8ba7649`; tests `2be9259`; this report is the branch head. Branch `claude/epic-carson-sws27t`
  from main `2d1a4d8`. Paths: `cw/web/partner.js` (bridgeBox + `mb*` helpers only), this file, the new test file, PROGRESS, Claude handover.
- Tests: **12 authored, 0 executed.** No syntax check, discovery, browser, CI or install. No criterion MB1–MB14 is evaluated: all **not run**.
- Real server observations in the tests: stored turns, imports, statuses, refusal receipts. INJECTED (page fetch wrappers): lost responses
  after a real commit, held requests, foreign or tampered bodies, clipboard stub.
- MB14 / MB12 have no dedicated test case; MB2 is covered only inside the MB3 case.

## Limits
- A matching receipt or row is observed history, not proof of the click that produced it; the UI says so. No request keys exist.
- The package hash check needs `crypto.subtle` (secure context; localhost qualifies). Without it the package is not shown at all.
- The turn list comes from the rendered conversation; a turn prepared after render appears only after an explicit refresh or check.
- The 409 classification of export (rolled back) and import (refused receipt stored) follows the current server code; a different 409
  source in future would be misread. Statuses other than 400/404/409 are treated as unknown.
- After any later action the earlier package's Copy button is disabled (attempt guard); reopen the turn to copy again.
- Local notice only: navigating away discards it (stated in the panel). No server, schema, router or shared-helper change was needed.
