# CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01 — acceptance (source only)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01 (instruction `37eaf89`, authority `042fd97`,
founder priority `4284f76`). Baseline main `37eaf89` (parent `0257e2a`); `cw/web/partner.js` blob `4aa7a3c`.
Branch `claude/epic-carson-dbwkau`. Requirements: F3-C P3/P4/P5/P9, C4/C5 (`docs/F3C_ACCEPTANCE.md`).

**Status: criteria fixed before code.** Results are appended below; criteria are not edited after source is written.

## Scope
Only `holdBox` and new `pr*`-prefixed helpers in `cw/web/partner.js`; this file; new
`tests/test_premise_resolution_continuity_browser.py` (fictional fixtures, TEST FIXTURE runtime, not AI); `docs/PROGRESS.md`;
Claude's handover section. Not touched: messageItem/caller, unreadableBox, bridgeBox, offersBlock, conversationPanel,
`app.js` router/api, facts UI, `cw/holds.py`, `cw/server.py`, schema, AI contracts, original tests/evidence, gates.
No new resolution type, discard or deletion feature. The server alone decides permissible transitions.

## Server facts relied on (read from source at baseline)
- `POST …/premise-holds/{id}/resolve` scopes by workspace, resolves the canonical root, returns the root `premise_holds` row
  (`id, brand_id, conversation_id, message_id, root_id=null, phrase, resolution, fact_id, placeholder_at, confirmed_at, …`)
  plus `state` (effective; may be `clear` from an existing fact match). Confirm inserts a `founder_stated` fact and sets
  `resolution='confirmed', fact_id, confirmed_at` in one transaction. 4xx (404/409/422) = nothing committed.
  A 5xx or lost response can follow a commit.
- `POST …/conversations/{cid}/messages/{mid}/discard` sets `discarded_at` on that message's hold rows only (no root resolution,
  no deletion) and returns the scoped conversation.
- The conversation view shows each root as `hold_id` with `from_message` and `inherited`; one root can appear on several messages.

## Criteria (PR1–PR18)
- **PR1 owner.** At construction each box fixes nav, workspace epoch, hash, workspace, conversation, project, message and the
  root ids it shows. Every action first checks: same nav/epoch/hash/workspace, box connected, the actual control attached and
  visible (no `hidden` ancestor), and the box generation unchanged. Otherwise no POST and no redraw.
- **PR2 own vs inherited.** Each premise shows read-only whether it belongs to this reply or comes from an earlier one, with
  its `from_message` id.
- **PR3 one control per root.** Within one rendered conversation, resolution controls for a root appear once (first eligible,
  non-discarded box in render order, deterministic across redraws of the same conversation object); other displays say where
  the controls are. Existing test ids and labels unchanged on the controlling box.
- **PR4 consequences preview.** Before each POST the box shows, from rendered data only, the exact root phrase and the rendered
  messages that display that root (confirm/placeholder) or the single message (discard), labelled "observed in this view, not
  complete downstream impact". No new confirmation step is added to placeholder or discard (C5 compatibility).
- **PR5 frozen submission.** Confirm sends category/subject/statement exactly as read at submit, frozen in an immutable
  object; nothing is inferred, suggested or auto-submitted.
- **PR6 single flight.** One in-flight hold transition per mounted conversation across all hold boxes (view-local `WeakMap`
  keyed by the rendered conversation object; no persisted or global cross-view key). While in flight, every hold control of that
  conversation refuses with a visible notice; duplicate clicks send no second POST.
- **PR7 resolve validation.** Success is accepted only if the response is an object with `id` = requested root, `root_id` null,
  `brand_id` = workspace, `conversation_id` = conversation, `message_id` = the root's rendered `from_message`, `phrase` = rendered
  phrase, and: confirm → `resolution` `confirmed`, `fact_id` `wf_…`, `confirmed_at` string, `state` `clear`;
  placeholder → `resolution` `placeholder`, `placeholder_at` string, `state` `placeholder` or `clear`. A placeholder with effective
  `clear` is labelled as cleared by an existing fact, not as a confirmation. Resolution is never labelled approval.
- **PR8 discard validation.** Success requires response `id` = conversation, `brand_id` = workspace, `project_id` strictly equal
  (both string or both null), exactly one message with the target id whose hold is `discarded` with `discarded_at`; every other
  rendered message keeps its hold presence and non-discarded status; every root keeps its rendered state.
- **PR9 route only after verified success.** The existing automatic `route()` runs only after PR7/PR8 pass and PR1 still holds
  after the await. No optimistic display.
- **PR10 refusal (4xx).** Input retained, error shown, no route, lock released (server committed nothing).
- **PR11 uncertainty.** Network loss, 5xx, non-object or failed validation → input retained, affected root (or message) locked,
  conversation flight released only for other roots, no route, no automatic retry; a notice says the outcome is unknown.
- **PR12 read-only check.** An explicit "Check what was recorded" button performs one scoped conversation GET (validated id and
  workspace) and, for a confirm with a reported fact id, at most one facts GET used only to compare that fact's
  category/subject/statement/provenance with the frozen submission. It shows the observed root state and resolution, or the
  discarded message, labelled "observed now; cannot prove it came from this click". A matching ledger entry is not claimed as
  this click's commit; a still-held root is "not observed as resolved", never "not committed". Locks stay; only an explicit
  "Refresh conversation" button routes.
- **PR13 dirty drafts.** If, after verified success, another hold form in the same conversation holds unsaved text, no automatic
  route: the box says the change is verified and offers an explicit refresh that names the loss. Dirty hold forms register an
  existing `state.guards` function (no router change) so leaving asks first.
- **PR14 stale/detached.** A detached, hidden or superseded control never POSTs, displays or routes (checked before and after
  each await).
- **PR15 no new semantics.** Endpoints, bodies, actions and the server's decisions unchanged; no fact retirement, no automatic
  confirmation, mark/final-approval semantics unchanged.
- **PR16 C5 compatibility.** The C5 flow (placeholder click → all boxes `placeholder`; confirm → all `clear`) still succeeds
  by its existing route; C4 unaffected.
- **PR17 tests authored.** Fictional fixture browser tests for: confirm with exact fact id/provenance; inherited roots resolve
  together with one POST; placeholder not approval; discard affects only its message and does not resolve the root; foreign and
  malformed responses; lost response after real commit + explicit check; frozen draft and another dirty draft; detached/hidden
  controls and navigation; duplicate and overlapping operations; normal route and no route on failure.
- **PR18 honesty.** Tests authored count recorded; executed 0; runtime, Mac and spend 0. No claim of passing.

## Results (21 Dec 2026, scheduled cloud run; SOURCE ONLY / UNTESTED)
Commits: criteria `bebfee9` → source `61d8fe2` → tests `5b13252` → this results/docs commit (branch head = report SHA).
- PR1–PR15: implemented in `holdBox` and `pr*` helpers (`prViews`, `prView`, `prVisible`, `prShownOn`, `prDirty`, `prStr`,
  `prCheckResolve`, `prRootStates`, `prCheckDiscard`). Not executed: no syntax check, browser, test, CI or install.
- PR16: C5 is **predicted** compatible (controls stay on the first box in DOM order, labels and test ids unchanged, verified success
  still routes); not executed. C4 (server) untouched.
- PR17: 9 tests authored in `tests/test_premise_resolution_continuity_browser.py`; **0 executed**. PR18: runtime 0, Mac 0, spend $0.

## Limits (known, not hidden)
- Single flight, ownership and locks are per rendered conversation object: another tab, another view or any later route starts clean.
  A lock is released by any route (including sending a message), not only by the Refresh button.
- `state.guards` protects only workspace switches; in-workspace navigation is governed by `state.leave`, which is not touched.
- Discard validation fails closed: a concurrent change elsewhere (e.g. a new fact clearing a root) makes a real discard "unknown".
  A discard uncertainty locks every root shown on that reply, including roots shared with other replies.
- The placeholder "cleared by an existing fact" wording is visible only when the automatic refresh is withheld (PR13); after a normal
  refresh the existing resolution line ("workspace fact") carries that distinction.
- The facts comparison uses trimmed text; server text cleaning may make an honest match read as "differs".
- Previews are informational during flight only; no new confirmation step (C5 compatibility). The rendered baseline is trusted.
- Gates unchanged: Q12, F4-B.1 and historical regression 1,071/1,072 FAILED; second Mac regression, cloud supplement and admission
  BLOCKED; F4-E not authorised; no merge or release.

## Amendment 1 — CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-02 (fixed before corrective code)
Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-02 (instruction `49d16bb`, review of `059d2b5`).
Source baseline `059d2b5` (PR #90); branch `claude/epic-carson-fsvp7t`. Same scope as above (holdBox, `pr*` helpers, this file,
the existing focused test file, PROGRESS, Claude handover). PR2–PR5, PR9, PR15–PR18 stand. The criteria below **replace**
PR1, PR6, PR7, PR8, PR10, PR11, PR12, PR13 and PR14. The results above are kept as the record of -01; they are not edited.

Server facts added (read at baseline): every server refusal is JSON `{"error": text}` with 400/404/409/422 and is raised before
or inside a rolled-back transaction; a fact id is `wf_` + 16 hex (`store.new_id`); timestamps are ISO-8601 UTC
(`store.now`); fact subject/statement are stored `strip()`ped (`validation._str`); a 200 confirm means this request confirmed
the root (an already-confirmed root is a 409), so a valid receipt attributes the confirmation to this click; the conversation
read is `SELECT *` (always carries `project_id`, string or null).

- **PR1′ owner and coordinator.** One view coordinator per rendered conversation object *and* identity
  (nav, workspace epoch, hash, workspace); a different identity on the same object starts a new coordinator. Every operation
  (mutation, read-only check, refresh) checks before it starts and after every await: same nav/epoch/hash/workspace, the
  coordinator is still current for that object, the box is connected, the actual control is attached (and visible before
  start), it still sits inside this box and, for root controls, inside the `li` of its root, and the coordinator generation is
  the one captured at start. Otherwise nothing is sent, drawn or routed.
- **PR6′ one operation at a time.** Mutations, read-only checks and refreshes share one in-flight slot per coordinator. A click
  while busy sends nothing and writes only to the clicked box's separate notice line (`hold-note`, data-testid `hold-busy`); the
  durable status area (`hold-result`: preview, unknown, refusal, verified, check, refresh) is never erased by a busy or locked click.
- **PR7′ resolve receipt.** Validated by a total function (never throws): object; `id` = requested root and canonical
  `ph_`+16 hex; `root_id` null; `brand_id`, `conversation_id` equal the owner; `message_id` = rendered `from_message`; `phrase` =
  rendered phrase. Confirm: `resolution` confirmed, `fact_id` `wf_`+16 hex, `confirmed_at` ISO timestamp, `state` clear; the
  rendered prior state was held or placeholder. Placeholder: `resolution` placeholder, `placeholder_at` ISO timestamp, `fact_id`
  and `confirmed_at` null, `state` placeholder or clear; prior state held. A placeholder whose effective state is clear is labelled
  "cleared by an existing workspace fact, not a new confirmation". Confirmation is never labelled approval.
- **PR8′ discard receipt.** Total function: object with `id`, `brand_id`, `project_id` strictly equal to the rendered conversation
  (`project_id` own property, string or null); `messages` an array of objects with canonical unique `ms_`+16 hex ids; the same
  message ids, in the same order, with the same roles, as rendered; the target is discarded with an ISO `discarded_at` and was not
  discarded before; every other message keeps hold presence and discarded status; every message keeps its premises with identical
  `hold_id`, `from_message`, `phrase`, `inherited` and `state`. Anything else (null, foreign, duplicate, extra or missing rows,
  malformed records) is "unknown".
- **PR10′ refusal.** A 4xx carrying a JSON `error` string with status 400/404/409/422 is shown verbatim as the server's
  refusal, with the caveat that a proxy or late error cannot be fully ruled out. Input is kept and re-enabled, and every hold
  mutation in the conversation is locked (no blind unlock, no retransmit). The explicit read-only check may unlock only if it
  observes the target exactly as rendered (root: same state and resolution; discard: same hold state). Any other 4xx (no
  documented body) is treated as PR11′.
- **PR11′ unknown.** Network loss, 5xx, an undocumented 4xx, a malformed or failing receipt, or any exception during
  validation: input kept and re-enabled; *every* hold mutation of the mounted conversation is locked until a deliberate refresh;
  no route, no automatic retry. The status shows "Check what was recorded" and "Refresh conversation" (naming unsaved text that
  would be lost); both stay usable after a blocked click.
- **PR12′ read-only check.** Uses the shared slot; one scoped conversation GET validated for `id`, `brand_id` and `project_id`;
  for a root: every rendered message that showed the root still exists and still shows it, and every appearance of the root
  agrees on `phrase`, `from_message`, `state` and `resolution`, equal to the rendered phrase/origin; for a discard: the target
  exists once with a hold and the same root ids. Otherwise "unknown" (never "not committed"). Only for an observed
  "confirmed and recorded" with a canonical fact id: one facts GET, matching exactly one fact by id, `brand_id`, `status`
  active, `provenance` founder_stated, `source_note` `confirmed from premise hold <root>`, category and stripped subject/statement
  equal to the frozen submission; only the result line is shown, no other facts. A failed read re-enables the check. An
  observation never routes and never claims it came from this click.
- **PR13′ drafts.** The submitted form's controls are disabled during flight and the exact raw values are frozen at click.
  Dirty identity uses raw values (no trim). After a verified success, the automatic route runs only if the owner is current, no
  other hold form in the conversation is dirty and the submitted form still equals the frozen values; otherwise the verified
  receipt is kept on screen, every hold mutation is locked, and an explicit refresh button names exactly which unsaved text
  would be lost.
- **PR14′ stale controls.** Hidden-form reveal (`hold-confirm`), refresh and check buttons obey PR1′; a refresh or check button
  works only while its own lock is the current one and nothing is in flight; a stale or detached control never POSTs, reads,
  draws or routes.
- **PR17′ tests.** Add or revise focused fictional fixture tests for: a lost response, then a blocked click, leaves check and
  refresh usable; another root cannot mutate or route while unknown or verified-deferred; failed read and read overlap; stale
  refresh and reveal; proxy 422 without a documented body and a documented 409 refusal; normal C5-compatible actions unchanged;
  same submitted form edited / other form dirty; null, foreign, duplicate and malformed discard receipts lock; forged fact id,
  foreign origin/project and an inconsistent inherited root read stay unknown. Request counts asserted, no model call.

## Results — amendment 1 / CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-02 (21 Dec 2026, scheduled cloud run; SOURCE ONLY / UNTESTED)
Commits on `claude/epic-carson-fsvp7t` from `059d2b5`: amendment `56f3dd2` (before code) → source `cb8e65a` → tests `6cfffa4` →
this results/docs commit (branch head = report SHA). Issue #91.
- PR1′, PR6′, PR7′, PR8′, PR10′–PR14′: implemented in `holdBox` and `pr*` helpers (coordinator `prView(conv, identity)` with
  shared `busy`/`lock`/`gen`; `hold-note` separate from `hold-result`; total `prCheckResolve`, `prCheckDiscard`, `prReadRoot`,
  `prFactMatch`; `prId`/`prTs`/`prSig`/`prScope`). Not executed: no syntax check, browser, test, CI or install.
- PR16: C5 is **predicted** compatible (placeholder and confirm still route after a verified receipt when no other form is dirty;
  labels and test ids unchanged; the C5 flow types no other form); not executed. Parked #86/#88 retry C5 conflict untouched.
- PR17′: test file now holds **15** authored tests (9 from -01, revised; 6 new). The tests commit message says 17; that count is
  wrong and is corrected here (history not rewritten). **0 executed.** Runtime 0, Mac 0, spend $0.
- The -01 sequence that clicked a removed `hold-refresh` is repaired: unknown/refused states now draw check and refresh together,
  and blocked clicks write only to `hold-note`.

### Limits (amendment 1)
- A refusal unlock relies on one read showing the target unchanged; a proxy 4xx followed by a late origin commit would be seen by
  that read only if the commit had landed. The server still refuses repeated transitions (409).
- Coordinator and lock are per rendered conversation object and identity: another tab or any route starts clean; the lock does not
  survive a refresh (intended: the refresh is the deliberate step).
- `prFactMatch` compares JS `trim()` with Python `strip()`; they differ for a few characters (e.g. U+FEFF), which would read as
  "differs" (fail closed).
- `prCheckDiscard` requires identical message count and order: a concurrent reply elsewhere makes a real discard "unknown".
- The normal confirm path does not re-read the fact text; attribution rests on the server's 409 for an already-confirmed root.
- Validation of timestamps is syntactic. The rendered baseline is trusted. No runtime evidence exists for any of this.
- Gates unchanged: Q12, F4-B.1 and historical regression 1,071/1,072 FAILED; second Mac regression, cloud supplement and admission
  BLOCKED; F4-E not authorised; no merge or release.
