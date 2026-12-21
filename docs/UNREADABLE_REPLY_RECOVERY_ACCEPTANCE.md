# CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-01 — criteria (fixed before code) and results

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-01 (dispatch issue #85). Baseline main `77f870b` plus instruction
commit `2c38e04`. Authority: founder delegation `042fd97`, agency priority `4284f76`. Aligns F3-C P6/P7/P9 and F3-D.1 R2.1 only.
**SOURCE ONLY / UNTESTED**: no syntax check, discovery, browser, test, CI, install, probe or inference.

## Scope
`unreadableBox` and new adjacent `ur*` helpers in `cw/web/partner.js`; this document; new `tests/test_unreadable_reply_recovery_browser.py`;
PROGRESS and the Claude handover section. Untouched: `messageItem` and its call `unreadableBox(b, conv, m)`, `holdBox`, `bridgeBox`,
`offersBlock`, `conversationPanel`, `api`/router/`StaleNavigation`, shared helpers, server, schema, AI contracts, existing tests and evidence.

## Server contract read (actual, `cw/conversations.py`, `cw/server.py`, `cw/grounding.py`, `cw/reasoning.py`)
- `GET …/conversations/{cid}/messages/{mid}/raw` (200): `{message_id, reply_state, reason, raw, raw_sha256, stored_bytes, transport, note}`.
  Scope first (404 for another workspace/conversation/message). 404 if the message keeps no raw. Read only.
- Truncation: `raw` is the original sliced to `MAX_REPLY_CHECK` = 65,536 **characters** (not bytes); `raw_sha256` = SHA-256 of the UTF-8 of the
  **full original**; `stored_bytes` = UTF-8 length of the stored (possibly truncated) text. A hash match therefore proves the stored text is the
  full original; a mismatch cannot distinguish truncation from alteration. `reply_state` ∈ `invalid_schema`, `envelope_broken` for this box.
- `POST …/messages/{mid}/retry` (201, conversation `get`): every refusal is raised **before** `rt.complete`: 404 (scope/not an assistant reply),
  409 (runtime not allowed for `retry`, bridge reply, not unreadable, not latest), 400 (body keys), 429 (`CapReached`, daily cap, "nothing
  was sent"). After the checks `send(retry_of=…)` inserts **no** user row; it re-reads the latest user message before the unreadable row and
  its stored consult choice (R2.1). Outcomes in the returned conversation: (a) gate refused at send time → 201 with **no new row**
  (nothing sent); (b) context over budget or reservation cap lost → one new assistant row `failed`, nothing sent, not charged; (c) call made →
  one new assistant row, `usage.retry_of` = old id, status `ok` (reply_state valid / not_json / unreadable again, possibly held) or `failed`
  (runtime error, possibly counted). The response can be lost after the call or the commit; then only a read of the conversation can show it.
- The server is the sole authority for eligibility, cap, holds and counting. No client check replaces it.

## Criteria UR1–UR16 (pass/fail defined now; evaluated only by a later authorised run)
- **UR1 owner.** `unreadableBox` captures an immutable owner at construction (nav, workspace epoch, hash, brand, conversation, project,
  message id). No read, draw, POST, refresh or check acts unless the box is attached (`isConnected`) and the owner still matches, before the
  request and again after every await.
- **UR2 raw on request only.** The raw GET starts only when the founder opens the disclosure; never on render, never automatically retried.
  Single flight: a duplicate toggle while in flight starts nothing. Closing the disclosure or navigating invalidates the pending read
  (generation); a stale result draws nothing.
- **UR3 raw binding.** The response is drawn only if: object; `message_id` = this message; `reply_state` = this message's state;
  `transport` = `integrated` or `bridge` matching the rendered runtime; `raw` a string; `stored_bytes` an integer equal to the browser's
  UTF-8 length of `raw`; `raw_sha256` 64 lowercase hex. Otherwise nothing of the body is drawn and the box says the evidence is unconfirmed.
- **UR4 hash honesty.** The browser computes SHA-256 (`crypto.subtle`) of the UTF-8 of `raw`. Match → "stored text matches the recorded hash
  of the full original". Mismatch → shown, labelled "does not match the recorded hash: possibly truncated at 65,536 characters (stored limit)
  or altered; not verified as the full original". Digest unavailable → shown, labelled "not verified". Never claims full-original verification
  otherwise.
- **UR5 display safety.** Raw text is set with `textContent` only, inside the collapsed disclosure; never markdown, never added to history, no
  clipboard, no sharing. The existing notice text and the existing `msg-unreadable` / `raw-details` / `raw-text` test ids stay; raw is never
  reinterpreted as a reply. Errors replace one status line (no accumulation).
- **UR6 explicit recheck.** A failed or unconfirmed read shows "Read again" (read only), bound to the current read generation and owner.
- **UR7 retry eligibility.** The Retry button exists only as before (integrated, latest row in the rendered conversation); never for a bridge
  reply; never automatic. One click = at most one POST; duplicate clicks start nothing.
- **UR8 frozen identity.** At click the box freezes: rendered message ids, the old unreadable row (id, status, reply_state), the original user
  message (latest user row before it: id, text) and its stored consult choice where observable (`grounding.consult_only`).
- **UR9 receipt validation.** A 201 is "observed" only if: object; `id` = conversation; `brand_id` = brand; `messages` array of unique
  canonical ids; every frozen id still present; the old unreadable row unchanged (status, reply_state); the original user row unchanged
  (text, consult choice); no new user row; **exactly one** new row, role assistant, `usage.retry_of` = old id, runtime provider not
  `manual_bridge`. Anything else is "unconfirmed".
- **UR10 outcome classes.** For an observed row the box states only what the record says: readable reply stored / unreadable again /
  unchecked format (not_json) / held for founder action / failed (error text) / saved, not sent. It never says approved, verified AI or
  successful from HTTP alone. A 201 with no new row → "no new reply recorded; the call may or may not have been made" (locked; see UR11).
- **UR11 uncertainty lock.** Lost response, network error, 5xx, malformed or unconfirmed 201, or any status not in UR12: Retry stays locked in
  this view (never re-enabled by the absence of a row), no automatic retransmission, disclosure that one counted call may have been used.
- **UR12 pre-call refusals.** 400, 404, 409, 429 with a JSON body: shown as "refused before any call (per the server's contract): <error>".
  Retry stays disabled in this view (the reasons do not change by clicking again); a deliberate refresh shows the server's current view.
- **UR13 read-only check.** After UR10 "no new row" or UR11, "Check this conversation (read only)" does one GET of the same conversation,
  validated as UR9 (scope, frozen rows, no new user row). Shows only observed linked rows (`usage.retry_of` = old id): one → its class
  (UR10), several → count and "more than one linked reply observed", none → "no linked reply observed; this does not prove no call was
  made". Never attributes unlinked rows from history. Never unlocks Retry. No request to another scope.
- **UR14 explicit show.** After an observed result or check, "Show in conversation" calls `route()` once, on click only, if the owner still
  matches. There is no automatic route after the POST. The server decides eligibility for any fresh attempt in the new view.
- **UR15 detached controls.** Retained detached or stale buttons (read, read again, retry, check, show) start no request and draw nothing.
- **UR16 no widening.** No new route, permission, approval, hold confirmation, inference or retry; bridge replies keep the existing text.

## Tests authored (not executed)
`tests/test_unreadable_reply_recovery_browser.py`, real server with the TEST FIXTURE runtime (not AI), fictional data. Each test is marked
REAL (real fixture route and record) or INJECTED (the page's `fetch`/`crypto.subtle` replaced in the browser). Mapping in Results.

## Results (SOURCE ONLY / UNTESTED)
Commits: criteria `8797e24` → source `4cb8b42` → test source `04870f9`. Nothing was executed: no syntax check, discovery, test, browser or CI.
Every criterion is **unverified**; pass/fail awaits a separately authorised run.

| Test (authored) | Kind | Criteria |
|---|---|---|
| ur1 raw on request, bound, hash matched | REAL | UR2, UR3, UR4 match, UR5 |
| ur2 bridge unreadable: no retry, raw transport bridge | REAL | UR3, UR7, UR16 |
| ur3 foreign/tampered raw not drawn; altered text labelled mismatch; read again | INJECTED | UR3, UR4, UR6 |
| ur4 digest unavailable | INJECTED | UR4 |
| ur5 delayed read: close and navigate discard; duplicates | INJECTED | UR1, UR2 |
| ur6 retry linked, no extra user row, no auto route, explicit show | REAL | UR7–UR10, UR14 |
| ur7 lost response after real commit: locked, read-only check | REAL + INJECTED | UR11, UR13 |
| ur8 malformed and unchanged 201 locked | INJECTED | UR9–UR11, UR13 |
| ur9 known 409 refusal before any call | REAL | UR12 |
| ur10 retained detached controls send nothing | INJECTED | UR15 |

**Known conflict (not resolved, out of scope):** existing `tests/test_f3c_browser.py` C5 (lines 64–69) clicks Retry and waits for one more
`li.msg`; UR14 removes the automatic route, so that wait is expected to time out until a test-only change adds a click on
`[data-testid=retry-show]`. Existing tests may not be modified in this package; this needs a separate authorised correction.

**Limits / gaps.** Consult-choice retention (R2.1) is enforced by the server; the page only checks that the frozen user row and its
`grounding.consult_only` are unchanged, and no test asserts the payload's consult flag. ur2 assumes the bridge reply route stores an
unbound unreadable paste as an assistant row (not re-read). Truncated-original (> 65,536 characters) mismatch is covered only by injection,
not a real oversized fixture. 401 and other statuses are treated as unknown (locked), which may over-lock a pre-call session failure.
The original-user row is the latest user row before the reply in rendered order (server uses rowid); equal for normal histories, not
proven. A "refused" message relies on the server body; a proxy-generated 4xx JSON would be misread as a refusal. Toggle-event coalescing
(close then reopen before the event fires) lets an in-flight read draw for the reopened panel; same owner, judged acceptable, untested.
