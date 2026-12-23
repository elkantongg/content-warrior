# Manual bridge continuity: criteria and results (issue #154)

Historical task: source dispatch issue #81. Baseline main `2d1a4d8` (instruction
commit on `680c19b`). Authority: founder delegation `042fd97`, agency priority `4284f76`. Aligns F2-C K10/H7, F2-D Y7/Z11, F3-C P6,
F3-D S4/S10/S12, F3-D.1 R2.1. The port's results are at the end.

## Scope
In `cw/web/partner.js`: `bridgeBox`, `mbBox`, the `mb*` helpers and, after QA, the Send function `post()` inside `conversationPanel`.
This document; `tests/test_manual_bridge_continuity_browser.py`.
Untouched: `offersBlock`, the rest of `conversationPanel`, `scopeChoice`, `app.js` (`api`, router, `StaleNavigation`), shared helpers, server, schema,
AI contracts, holds, existing tests and evidence.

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

## Criteria MB1–MB14 (fixed by the source draft before its code)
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

## Amendment 1 — CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-02 (criteria fixed before code)
Task: handover § CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-02 (dispatch issue #83), one bounded correction of review findings MB1/5/7/8/9/10/11/12/13
on source head `991611e`. Branch `claude/epic-carson-wmii2x`. Same scope as above. MB1–MB14 stand, tightened:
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

## Port to main (issue #154), criteria fixed before any run
Source: pull request 84, commit `8cae535`, merge base `2d1a4d8`; ported onto main `396369e`. The sections above are the source draft's
criteria; it was never executed, its own results and limits sections are removed here, and none of its claims is evidence. MB1–MB14 (with amendment 1) stand. Added criteria, pass/fail fixed now:
- **E1 nothing typed is lost.** For one conversation in one loaded app page: the typed request, the pasted reply, the declared tool and the
  plain-text confirmation are still there after every redraw and every return (same route drawn again, the thread's own refresh, another
  conversation and back, another page and back, another workspace and back, reopening another turn and back), and after a slow, lost or
  failed call. They are cleared only when the server's answer confirms they are recorded and the field still holds exactly those words.
  A full browser reload or closing the page is outside this claim and is stated as a limit.
- **E2 no crossing.** Nothing held for one conversation, turn or workspace is shown under, or sent to, another.
- **E3 uncertainty is named.** An outcome that is not confirmed is called unknown, never saved and never failed, including after the panel
  is drawn again while or after the call was in flight; the page does not then offer a plain unguarded repeat.

### Where E1–E3 replace the source draft's wording
- MB14 "navigation away loses this local notice" and MB1 "no redraw unless attached": the box is now kept in page memory per workspace and
  conversation. A settled call is recorded in that box even while it is off screen. It is only ever shown on its own conversation, and no
  request or copy starts unless the box is attached and its owner matches.
- MB12 "only an explicit button calls `done()`" is withdrawn for one case. After Add, when the reply is confirmed for this turn
  as this turn's answer, the thread is redrawn at once, as on main. A reply kept as a note leaves the form in use, so the thread is
  redrawn only from the button. The source draft removed the redraw, which made the existing `test_f2c_browser` K11 journey fail.
  That test is unchanged. An unconfirmed outcome redraws nothing.
- No server, schema, stored-data, approval or `app.js` change was needed.

## Results of the port (run on Linux, Google Chrome for Testing 159, Python 3.13; fictional data; no model called)
Chrome was started through a local wrapper at the macOS path the tests expect, adding `--no-sandbox` (root container).
- Source tests as written, at `8cae535`: 21 run, 17 passed, 4 failed (MB9 bound, MB10a, MB11, MB11a). Cause: the test's `bound()` sent
  `understanding.deliverable: null`, which the f2c-1 contract rejects, so the server kept the turn open. That fixture line now sends
  `"reply"`. No assertion changed. After the port to main: 21 run, 21 passed.
- 12 port cases added. On the ported source before correction: 11 failed, 1 passed (the guard that a removed request stays removed).
- After correction: 33 run, 33 passed, 0 skipped. MB1–MB13 (with the MB1 replacement above) and E1–E3 hold in these cases, within the
  limits; MB14 (labels) has no dedicated case and is not claimed as verified.

- Related existing modules with the new one (76 modules: F2, F3, F4 browser, F4C, W1.5, W1e, W1f, W2, W3, W4), full-history clone with
  synthetic media, source at `3855863`: 675 run, 0 skipped, 2 failing. `test_w1_5_browser…test_b_switching_updates_whole_context` is listed
  in `office/ci/known_linux.json`. `test_f4c2_browser…test_m18_previews_only` failed once (93 picture requests against 60); its page has
  no bridge control; it passed in the earlier run of the set and 2 of 2 times alone. Cause not established.
- An earlier run of the set at `c20277e`: one failure, `test_mb9_unbound_note_then_acknowledged` (an automatic redraw after a note moved
  the page under the next click); corrected in `3855863`, then 33 of 33 three times.

### Defects corrected
| Defect in the source draft | Case that fails without the correction |
|---|---|
| Pasted reply, tool and confirmation lost on redraw or return | `test_e1_pasted_reply_survives_redraw_and_return`, `test_e1_slow_import_finishes_after_navigation` |
| Lost on reopening another turn or preparing a new package | `test_e1_pasted_reply_survives_other_turn_and_new_package` |
| A failed reopen wiped the reply on screen | `test_e1_failed_reopen_keeps_pasted_reply` |
| Turn answered elsewhere: the unadded text was not shown | `test_e1_answered_elsewhere_keeps_unrecorded_reply` |
| Uncertain import forgotten: Add unlocked without acknowledgement | `test_e3_lost_import_stays_locked_after_redraw_and_reopen` |
| Uncertain export forgotten: plain repeat allowed | `test_e3_lost_export_stays_locked_after_redraw_and_return` |
| Export in flight during a redraw: second POST allowed, result never shown | `test_e1_slow_export_finishes_after_navigation` |
| Workspace switch during export: nothing said the outcome was unknown | `test_e3_export_across_workspace_switch_is_unknown` |
| Typed request emptied by a workspace switch | `test_e1_typed_request_survives_workspace_switch` |

`test_e1_read_abandoned_by_navigation_can_be_repeated` and `test_mb9_unbound_note_then_acknowledged` cover two faults the kept box would
otherwise introduce (a read left "Reading…"; an earlier note counted as a new reply).

## QA result for `59d5a5e`: FAIL (one correction round)
The results above are those of `59d5a5e`'s code, which QA failed. E1 did not hold.
- **F1 (blocking).** Send held, redraw or return, newer words typed, call released: the box ended up empty. `post()` wrote the replaced
  textarea's value back over the newer draft. Main behaves the same; the cases above did not cover the normal Send.
- **F2.** While a project conversation was redrawn slowly, the kept box moved into the page not yet shown.
- **F3.** "Because you left this conversation" was said after a redraw of the same conversation.
- **F4.** `test_mb1_late_export_after_navigation` waited on a condition that was already true.

### Correction (`950861b`)
- F1: a finished Send clears the request only where it is still exactly the words sent. E1 is unchanged.
- F2: a box that is on screen stays there until the new page is drawn, then moves into it.
- F3: the two messages now say the page was drawn again or you moved away.
- F4: the case now waits until the late response has been taken in off screen (a new test of this branch, so it was edited).
- 5 cases added (38 in the file). Before the correction all five failed for F1 (2), F2 (1) and F3 (1) except the guard that unchanged
  sent words are still cleared (1 passed, 4 failed). After: 38 run, 38 passed, 0 skipped, three times.
- Related set (the same 76 modules), full-history clone with synthetic media, at `950861b`: 680 run, 678 passed, 2 failed, 0 skipped.
  Both failures are listed in `office/ci/known_linux.json`: `test_w1_5_browser…test_b_switching_updates_whole_context` and
  `test_f4c3_browser…test_x2_newer_revision_in_between_unlock_and_words_during_a_save`.

## Limits
- A normal Send's waiting or failed state is not carried over a redraw: its error is not shown again and Send is enabled, so check the
  thread before sending again (as on main).
- While a redraw of the same conversation is still loading, the box on the old page ignores Add, Prepare, Reopen and Copy.
- Kept in page memory only: reloading or closing the page loses anything not recorded, with no browser warning.
- The workspace-switch dialog (`app.js`, unchanged) still says switching discards unsaved edits, although the unsent request now returns.
- A normal Send still in flight at a workspace switch can bring its words back although the server stored them; check the thread.
- The "Consultation only" box is not kept across a redraw.
- A kept reply for a turn that has dropped out of the 10 most recent cannot be reached from the list unless that turn is the one shown.
- A kept turn view is as it was last read; it is not re-read by itself, and the server decides when a reply is added.
- "Bridge package prepared … reload to copy it" (records offer, unchanged): a reload loses kept text; any in-app redraw is enough.
- A matching receipt or row is observed history, not proof of the click that produced it. No request keys exist.
- Without `crypto.subtle` no package is shown. Statuses other than 400/404/409 are treated as unknown.
- No dedicated case for MB14 labels. Lost, slow, failed, tampered responses and the clipboard are injected in the page.
- Not run: macOS, real Chrome on the founder's machine, the full suite (`cw-tests` on the pull request), any live model.
