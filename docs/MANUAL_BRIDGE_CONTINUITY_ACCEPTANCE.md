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

## Amendment 1 — CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-02 (criteria fixed before code)
Task: handover § CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-02 (dispatch issue #83), one bounded correction of review findings MB1/5/7/8/9/10/11/12/13
on source head `991611e`. Branch `claude/epic-carson-wmii2x`. Same scope as above; **SOURCE ONLY / UNTESTED**. MB1–MB14 stand, tightened:
- **MB1a view guard.** Every rendered turn view carries a view generation. Its form, Add, check, recheck, unlock and copy controls act only
  while that view is current (no newer reopen/prepare replaced it), their node is attached and the owner is live. A retained control from a
  replaced view cannot POST, GET, mutate, draw or route even though the same outer box stays mounted.
- **MB1b post-await recheck.** After the browser digest and before any request, and again after every response, the attempt, view, read
  generation and owner are rechecked; on mismatch nothing is requested or drawn.
- **MB7a receipts.** A turn read is accepted only if every receipt is an object with canonical `bi_` id (unique), outcome accepted|refused,
  reason string (non-empty for refused) or null, `raw_sha256` 64 hex, positive integer `raw_bytes`, non-empty `declared_runtime` ≤ 200,
  `created_at` string. Otherwise the whole read is "could not be confirmed".
- **MB9a 201 candidate.** A 201 yields a candidate only if the conversation scope is valid, the original user row (`t.user_message_id`, role
  user, `grounding.bridge_turn` = turn id) is present, and exactly one assistant row not previously rendered has `runtime.provider`
  manual_bridge, `runtime.turn` = turn id, `context_sha256` = the turn's `package_sha256`, and comes after that user row.
- **MB9b classification.** After a candidate, a verified turn read decides: answered with `reply_message_id` = candidate → "answered by this
  reply"; open with an accepted receipt matching the frozen raw SHA-256/bytes/declared tool → "recorded as note/unreadable, still open";
  anything else (answered by another id, no matching accepted receipt, no digest) → unknown, locked. The candidate indicator stays visible
  through and after the read; the read result is drawn beside it, not over it.
- **MB10a refusal.** After a 409 the form stays locked with the raw kept. Only a verified read showing the turn open offers the unlock, and it
  needs a fresh duplicate-risk acknowledgement. Answered is always locked.
- **MB11a failed read.** A failed or unconfirmable read keeps the form locked and offers only a read-only recheck. The unlock control exists
  only for the latest successful verified read of the current view showing status open.
- **MB5a export check.** The check button and its unlock act only for the current export attempt. The observed list scans all rows of the
  validated conversation (not the 10-cap list), counts every match and shows at most 10 with the remainder count. A failed or unconfirmable
  read offers only a recheck, never the unlock. When an earlier verified package is on screen during an uncertain export it is labelled as
  an earlier separate turn, not the result of the uncertain attempt.
- **MB13a copy.** Copy works by click on the current view's verified package (positive case) and does nothing from a replaced or detached view.
- No new persistence, idempotency, freshness guarantee or server change. Server stays the authority.

### Amendment 1 results (SOURCE ONLY / UNTESTED)
- Commits on `claude/epic-carson-wmii2x` from `991611e`: criteria `4645f4f` before source `8b7a123`; tests `3904b9e`; this report is the
  branch head. Paths: `cw/web/partner.js` (bridgeBox + `mb*` helpers only), this file, the existing test file, PROGRESS, Claude handover.
- Source: view generation retires every control of a replaced view (MB1a); attempt/view/read generation and owner rechecked after the digest
  and every response (MB1b); receipts validated field by field (MB7a); 201 candidate bound to the original user row, turn and package hash
  (MB9a) and classified only through a verified read: answered-this / note-this / mismatch / unknown, the candidate kept visible (MB9b);
  409 stays locked until a verified open read plus acknowledgement (MB10a); failed or unconfirmed reads give a recheck only, unlock only on
  the latest verified open read (MB11a); export check bound to its attempt, scans all rows, lists ≤10 with remainder, no unlock on a failed
  read, earlier package labelled (MB5a); copy guarded by the view, positive case authored (MB13a). Review fix: the original MB9 test's
  `bridge-import-added` assertion is now reachable (candidate drawn beside the read). Tests open the collapsed turn list before clicking.
- Tests: **21 authored (12 original, 6 of them edited; 9 new), 0 executed.** No syntax check, discovery, browser, CI or install. All MB
  criteria remain **not run**. INJECTED: 409/500/503 and tampered 201/turn bodies, lost responses, held digest, clipboard stubs. Real: stored
  turns, receipts, statuses, a real answering import made outside the page.
- Not covered by a dedicated case: MB14 labels; MB1b during the import POST (only during a read); export check generation after navigation.
  `test_mb1b` settles with a single `wait("true")` and could pass vacuously if the GET is late.
- Limits added: "note-this" means an accepted receipt matching the frozen raw/bytes/tool was observed with the turn open; it cannot prove it
  is the receipt of this click. A 201 with no browser digest support is classified unknown. After a 409 a new attempt always needs a read
  and acknowledgement (one more click than before). An earlier package stays usable during an uncertain export; the server refuses it as
  superseded if the uncertain attempt was stored.

## Port to main (issue #154), criteria fixed before any run
Source: pull request 84, commit `8cae535`, merge base `2d1a4d8`; ported onto main `396369e`. The sections above are the source draft's own
record: it was never executed, so nothing in it is evidence. MB1–MB14 (with amendment 1) stand. Added criteria, pass/fail fixed now:
- **E1 nothing typed is lost.** For one conversation in one loaded app page: the typed request, the pasted reply, the declared tool and the
  plain-text confirmation are still there after every redraw and every return (same route drawn again, the thread's own refresh, another
  conversation and back, another page and back, another workspace and back, reopening another turn and back), and after a slow, lost or
  failed call. They are cleared only when the server's answer confirms they are recorded and the field still holds exactly those words.
  A full browser reload or closing the page is outside this claim and is stated as a limit.
- **E2 no crossing.** Nothing held for one conversation, turn or workspace is shown under, or sent to, another.
- **E3 uncertainty is named.** An outcome that is not confirmed is called unknown, never saved and never failed, including after the panel
  is drawn again while or after the call was in flight; the page does not then offer a plain unguarded repeat.
