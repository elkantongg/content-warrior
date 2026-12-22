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

---

# Amendment 1 — CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-02 (fixed before code)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-02 (dispatch issue #87), review of `5a412ac` at instruction main
`0257e2a`. Branch `claude/epic-carson-dugn2c` from exact `5a412ac`. One correction, same scope (`unreadableBox` and `ur*` helpers, this
document, `tests/test_unreadable_reply_recovery_browser.py`, PROGRESS, Claude handover). **SOURCE ONLY / UNTESTED.** UR1–UR16 above stay
except where replaced below; replaced criteria are marked, never deleted. The review findings are accepted as stated (reproduced by reading
the source: `urRawCheck` trusted the response's own hash; `urConvCheck` ignored project, row scope, original raw hash, transport and the
original user's existence; generic 4xx were reported as definite pre-call refusals).

## Additional contract facts (read, `cw/conversations.py` `get`, `raw`, `contract_result`, `retry`, `_finish`)
- `GET …/conversations/{cid}` removes only `grounding.contract.raw` for unreadable rows; `grounding.contract.raw_sha256` (SHA-256 of the
  full original) stays in the rendered message. The conversation carries `project_id`; each row carries `conversation_id`, `brand_id`,
  `role`, `text`, `status`, `runtime.provider` and, on a user row, `grounding.consult_only`.
- The stored raw is the original sliced to 65,536 **code points**. A retained body whose hash differs from the full-original hash cannot be
  told apart from an altered body by the page.
- A retry inserts its assistant row with `runtime = rt.label()` (integrated provider, never `manual_bridge`) and `usage.retry_of`.

## Replaced and added criteria (UR3′, UR4′, UR6′, UR8′, UR9′, UR12′, UR13′, UR14′, UR17–UR20)
- **UR3′ raw binding (replaces UR3).** In addition to UR3, the response hash must equal the **rendered** message's
  `grounding.contract.raw_sha256` (captured at construction, 64 lowercase hex). If the rendered hash is missing or malformed, the body is
  never drawn.
- **UR4′ fail closed (replaces UR4; restores the dispatched rule).** The body is drawn **only** when the browser digest of the UTF-8 of
  `raw` equals the rendered hash and the response hash. Digest unavailable, digest mismatch (truncation or alteration, indistinguishable),
  changed or missing rendered hash, malformed body: nothing of the body is drawn, `data-loaded` and `data-verified` stay unset, and the box
  shows metadata only (message id, reply state, transport, stated byte count) with the reason and the limitation, plus an attached
  explicit "Read again (read only)". No server change; no claim that a retained body equals the original unless the hashes match.
- **UR6′ read again (replaces UR6).** "Read again" acts only if visible, attached, the disclosure open, the owner live and the generation it
  was shown for still current. Every `toggle` event advances the generation (open or close), so a coalesced close-and-reopen also discards
  the in-flight result; checks run after the response **and** after the digest. Confirmed evidence is kept in the same view only.
- **UR17 one local flight.** Raw read, retry and read-only check share one in-flight flag per box: while any request of this box is in
  flight, no other control of the box starts a request. No automatic retries.
- **UR8′ snapshot (replaces UR8).** Before any POST the box requires, from the rendered conversation: the message is the last row, an
  assistant row with an integrated provider, its own id/status/reply_state/text/recorded raw hash and transport; the original user row (latest
  user row before it) exists with id, text and consult choice; the conversation's brand, id and project. If any is missing, nothing is
  sent and the box says so (refused locally, no call made).
- **UR9′ 201 validation (replaces UR9).** In addition to UR9: `project_id` equals the rendered project (both null allowed); every row has
  `conversation_id` = conversation and `brand_id` = brand; the old row unchanged in role, text, status, reply_state, transport and recorded
  raw hash; the original user row unchanged in role, text and consult choice; the frozen ids keep their relative order; the single new row
  is the last row, after the old one, role assistant, `usage.retry_of` = old id, `runtime.provider` a non-empty string other than
  `manual_bridge`. HTTP status alone never implies a successful or approved reply (UR10 classes unchanged).
- **UR12′ refusals (replaces UR12).** 400/404/409/429 with a JSON `error` are shown as "the server answered <status>: <error>; by its
  documented contract this status is raised before any call, but a proxy or intermediary error cannot be told apart here". Retry stays
  locked in this view and the read-only check is offered. No status unlocks Retry.
- **UR13′ read-only check (replaces UR13).** Scope and frozen-row validation as UR9′, except that later rows of either role are allowed
  (intervening conversation activity). Only rows positioned after the old row, linked by `usage.retry_of` = old id with an integrated
  provider and in scope are reported; if other rows appeared, the box says so and that only linked rows are reported. None linked →
  "no linked reply observed; this does not prove no call was made" (unknown, locked). Never attribution from unlinked history, never
  unlock.
- **UR14′ explicit show (replaces UR14).** "Show in conversation" appears only after an observed 201 result or a completed read-only check;
  `route()` once on click, guarded by owner, attachment and the box generation. Every uncertain or observed notice says that it is local to
  this view and is lost on navigation, and that the server alone decides a fresh attempt in the new view.
- **UR18 known compatibility hold.** Existing `tests/test_f3c_browser.py` C5 expects an automatic redraw after Retry; it is left unchanged,
  not classified as passed, not waived. A possible UI-action-only accommodation (the test clicking `retry-show`) is described only.
- **UR19 tests.** The authored tests are amended to assert that mismatch and digest-unavailable show no body, that a forged self-consistent
  raw+hash is refused against the rendered hash, and that a legitimate match and an explicit read-again recovery draw the body. Each test
  stays labelled REAL or INJECTED; none is executed.
- **UR20 no widening.** No change to eligibility, holds, consult, usage, routes, server, schema or any other function.

## Amendment 1 results (SOURCE ONLY / UNTESTED)
Commits on `claude/epic-carson-dugn2c`: criteria `91855c2` → source `a319db3` → test source `813f55c`. Nothing executed (no syntax check,
discovery, test, browser, CI, install, probe or inference). Every criterion **unverified**.

| Test (authored) | Kind | Criteria |
|---|---|---|
| ur1 raw on request, bound, hash matched (status text amended) | REAL | UR2, UR3′, UR4′ match, UR5 |
| ur2 bridge unreadable: no retry, raw matched | REAL | UR3′, UR7, UR16 |
| ur3 foreign/tampered/**forged self-consistent** raw not drawn; altered body with real hash: metadata only; read again recovers | INJECTED | UR3′, UR4′, UR6′ |
| ur4 digest unavailable: nothing drawn; explicit read again with the browser digest recovers | INJECTED | UR4′, UR6′ |
| ur5 delayed read: close, close-and-reopen discard; one local flight blocks Retry; hidden retained read again inert; navigate | INJECTED | UR1, UR2, UR6′, UR17 |
| ur6 retry linked, no auto route, local-notice disclosure, explicit show | REAL | UR7, UR8′, UR9′, UR10, UR14′ |
| ur6b consult choice stored on the user row unchanged after a real retry | REAL | UR8′, UR9′ |
| ur7 lost response after real commit: locked, read-only check | REAL + INJECTED | UR11, UR13′ |
| ur8 malformed and unchanged 201 locked | INJECTED | UR9′–UR11, UR13′ |
| ur9 real 409 (not latest): status + proxy caveat, locked, check offered, no show | REAL | UR12′ |
| ur11 201 bindings: changed project, foreign row brand/conversation, altered original hash/transport/user text, user removed, new reply without runtime / from bridge / not last | INJECTED | UR9′ |
| ur12 rendered conversation without the original user: nothing sent | INJECTED | UR8′ |
| ur13 lost response then real intervening message: one linked observed, other rows disclosed | REAL + INJECTED | UR11, UR13′ |
| ur10 retained detached controls send nothing | INJECTED | UR15 |

**UR18 compatibility hold (predicted, not executed).** `tests/test_f3c_browser.py` C5 (lines 64–69) clicks Retry and waits for one more
`li.msg`; with no automatic route it is expected to time out. Left unchanged, not passed, not waived. Described accommodation only (not
implemented, needs separate scope): C5 clicks `[data-testid=retry-show]` after `Retry recorded` before its existing wait.

**Limits.** A truncated original (> 65,536 code points) now never shows its retained body in the page (fail closed by design); the raw route
remains the only way to inspect it. Original user = latest user row before the reply in rendered order (server uses rowid). Rendered rows
are trusted as the baseline; a forged render is out of scope. The payload's consult flag is server behaviour (R2.1), not asserted. The local
snapshot refusal and the busy-flight Retry click give no request; a Retry click during a raw read is silently ignored (button stays enabled).
Pre-call 4xx and generic proxy errors remain indistinguishable, hence locked. `urClass` and outcome classes unchanged from -01.
