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
