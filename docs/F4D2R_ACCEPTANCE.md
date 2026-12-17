# F4-D.2R Restoration review closeout: acceptance

Baseline `7c7fe86` (D.2 built). D.2 criteria `2a0446d` stay as fixed, and their recorded outcomes in `docs/F4D2_ACCEPTANCE.md` are not changed.
This document adds **supplementary criteria, fixed before any correction**, for the five review findings. Design: `docs/F4D_ARCHITECTURE.md` §5, as
amended by §12. Synthetic and fictional data only. No founder data, real migration, Resolve, render, inference, download, installation, full
regression, sealed Q2 access, or v23 rehearsal run. No schema change: v25 stays as built. F4-D.3 is not started.

## Findings to reproduce (against `7c7fe86`, before corrections)
| # | Finding | Reproduction (fixed now; kept whatever the outcome) |
|---|---|---|
| R1 | Whole restore with `remove_absent` keeps the destination order. This contradicts D.2 semantics rule 2: "with `remove_absent` naming every section the result content equals the source content". | Same ids in a different order in source and destination. (a) Contents differ: the result order is the destination's. (b) Order-only difference: 409 "nothing would change". |
| R2 | `restorePanel()` has no guard on the source-parts request. Preview answers are guarded only by `pseq`, which selection, lock and destination changes do not advance. | Requests are held in headless Chrome and released in a chosen order, one case per bullet of the brief. Stale content is drawn, or a confirm stays enabled for inputs no longer shown. |
| R3 | The commit handler shares one `catch` between the mutation and the refresh. Any error reads "Nothing was changed". | (a) The commit succeeds and the history refresh fails: the page says "Not restored … Nothing was changed". (b) The commit response is lost: the page says the same. |
| R4 | Impact lists are built in full and the full lists enter the fingerprint input. Only the shown slice is bounded. | The fingerprint input size and the peak allocation of a preview grow linearly with the number of open bridge turns (200 against 5,000). |
| R5a | A permission outcome that changes without changing content or omissions is not in the fingerprint. | A grandfathered card picture (already on the destination card) is withdrawn after the preview, and the commit still succeeds. |
| R5b | New-draft impact reports footage links of other plans. Coverage is measured against the approved plan (`Production._ref_plan`), not the new draft. | No draft exists, the approved plan has shot S with a footage link, and a restore changes S into a new draft. The link is reported as stale, but its coverage does not change. |
| R5c | Impact lists moodboard links and footage links whose target digest changes even when their stored state stays the same. | Example: a link already `target_changed` that is changed again. |

A finding that cannot be reproduced is recorded with its evidence, and nothing is changed for it.

## Corrected semantics (decided before code)
1. **Order (rule 2, restated, not weakened).** Merging stays as D.2 rules 1–3: an item in both is replaced **in place**, a new item goes after
   its nearest preceding source sibling, and destination-only items are untouched. Two explicit, whole-section-only ways recover historical order:
   - `remove_absent` (existing). The section becomes **exactly** the source section: the same items **in source order**. This is how rule 2's
     equivalence holds. `{"whole": true}` with `remove_absent` naming every section is the **exact historical version**: content equal to the
     source apart from locks, permissions and provenance.
   - `restore_order` (new, optional list of sections, each selected whole). Source items take their source order. Destination-only items are
     kept: each goes directly after its nearest preceding destination neighbour in the result, else first, and consecutive ones keep their order.
     Nothing is removed.
   - Selected **items** never reorder existing destination items. `restore_order` for a section not selected whole is a 400 error. Reordering
     never adds or removes an item.
2. **Moves are shown and bound.** Changes list `moved` ids per section (the D.1 comparison). The effective order sections (`restore_order` ∪
   `remove_absent`) appear in the preview as `order_from_source` and are part of the fingerprint.
3. **Locks and arrangement.** A destination-locked item counts as moved when the set of items before it changes, counting only items kept from
   the destination. A moved locked item needs its exact key in `confirm_locked`, like a changed one. The preview names it under
   `locks.moved`. Locks are kept, never removed.
4. **No-op.** The comparison includes order. An order-only result is a change (listed as moves), not "nothing would change". A result identical
   in content and order is still 409.
5. **Validation unchanged.** The ordered result passes the same reference, cycle, `plan.content` and `Planning._check` checks.
6. **Bounded impact.** Every impact list is read through a cursor into an accumulator that keeps at most 200 entries plus an exact total and a
   running sha-256 over every entry, in a deterministic order. The fingerprint binds each list's total and hash, never the full list, so a
   change past entry 200 still invalidates the preview. Each list scans at most `IMPACT_SCAN_MAX` = 20,000 rows. Beyond that, preview and
   commit refuse with 409 (recoverable: nothing is written, and the message names the list and the limit). Nothing consequential is silently
   left out.
7. **Permission decisions are bound.** Every evaluated picture and reference decision goes into `permissions`, listed in the preview and part
   of the fingerprint. This covers selected source pictures and references (usable, or omitted with a reason) and grandfathered destination
   ones (kept, with their state now). Grandfathering is unchanged, and no founder text is removed.
8. **Impact follows the authoritative stale rules.**
   - Footage coverage is read against `Production._ref_plan` (the approved plan, else the draft). Footage impact exists only when the
     destination is or becomes that plan, which means no approved plan exists.
   - Moodboard links are read against their own target plan (`Links._target`).
   - An entry is listed only when its state (`current`, `stale` or `target_changed`, `target_gone` or shot removed) differs before and after.
     Unchanged records are counted, not listed.
   - Assemblies are listed as pinned and unchanged.

## Interface safety (decided before code)
9. Every input that a preview depends on invalidates the shown preview at once: source, whole, remove, order, every part checkbox, and every
   lock or restore-lock checkbox. Invalidation advances the preview sequence, clears `shown` and disables the confirm button.
10. A preview request uses an immutable snapshot of the inputs taken when it starts. The destination read and the preview answer are both
    accepted only while their sequence is still the latest. The source-parts request has its own sequence and is accepted only for the source it
    was made for.
11. Confirm sends exactly the preview object it was drawn with, only while that object is still the shown one. The button is disabled and the
    shown preview cleared synchronously when it is clicked, so a second click sends nothing.
12. Outcomes of a commit:
    - **Refused:** an HTTP 4xx answer. The message names the refusal, says nothing was changed and asks for a new preview.
    - **Confirmed:** a 2xx answer with an `address`. The returned revision is shown and kept.
    - **Refresh failed after success:** the done message stays, and a separate note says the refresh failed.
    - **Uncertain:** a network failure, a 5xx answer, an unreadable answer or a navigation-epoch change. The message says the outcome is
      unknown, and Preview and Confirm are disabled until **Check history** reads the authoritative first history page and reports one of:
      restored (the newest revision's action is `restored` and its detail names the shown source), not restored (the destination pointer is
      unchanged), or changed by something else.
    - Cancel during a dispatched commit does not claim nothing changed.

## Criteria
| # | Pass when |
|---|---|
| O1 | Exact whole restore: source and destination share the same ids in another order and differ in content. `whole` with `remove_absent` on every section gives scenes, cards, shots and tasks **in source order**, with content equal to the source (no locks, provenance or omissions in the fixture). |
| O2 | Order-only difference: the same restore is **not** a no-op. Changes list the moved ids, and the commit writes the source order. A second identical restore is 409 "nothing would change". |
| O3 | `restore_order` on one whole section without removal: source items in source order, destination-only items kept after their destination neighbours, nothing removed. Other sections keep the destination order. |
| O4 | Selective items: replaced in place and inserted as in D.2 rule 2. Unrelated items and the destination order of existing items are byte-identical (V7 unchanged and still passing). `restore_order` naming a section that is not whole is a 400 error. |
| O5 | Locks: reordering that changes the set of items before a destination-locked item is blocked without its exact key in `confirm_locked`. With the key, it commits and the lock is kept. Reordering that leaves a locked item's predecessors unchanged needs no confirmation. |
| O6 | Moves and `order_from_source` are in the preview and the fingerprint. A commit whose fingerprint came from a preview without `restore_order` is stale for a request with it. |
| O7 | The reordered result still passes reference and cycle checks: a reorder that, with removal, breaks a dependency is a blocker as before. |
| U1 | Choose source A, then B, with A's parts answering last: B's parts are shown and A's are discarded. |
| U2 | Change the source while a preview is pending: the old answer draws nothing and no confirm exists. |
| U3 | Change a part, whole or remove checkbox while a preview is pending: the old answer draws nothing. |
| U4 | Change a lock confirmation while an older preview is pending: the confirm is disabled at once, and the older answer never re-enables it. Only the answer for the current confirmations draws a confirm. |
| U5 | Change the selection while the destination read is pending: no preview request is sent for the old inputs. |
| U6 | Cancel or close while read-only requests are pending: nothing is drawn afterwards, and no error appears. |
| U7 | Double-click on confirm: exactly one commit request is sent. |
| U8 | After any input change, the existing confirm button is disabled or gone before any network answer. |
| C1 | Commit refused by the server (409 stale): "Not restored", the database is unchanged, and Preview works again. |
| C2 | Commit succeeds and the history refresh then fails: the done message with the returned revision stays, a refresh-failure note is shown, "Nothing was changed" never appears, and the database holds the new revision. |
| C3 | Commit answer lost (held, then answered as a network failure) while the server did write: the outcome is shown as unknown, and Preview and Confirm are disabled. Check history reports "restored" with the revision, and no second commit request was sent. |
| C4 | Commit answer lost while the server did not write: Check history reports not restored and enables Preview again. |
| C5 | Cancel while a commit is dispatched: no message claims nothing was changed. |
| C6 | Unsaved edits on the page still refuse the commit (E1 unchanged). |
| B1 | With 5,000 open bridge turns, the preview's impact list shows 200 entries and the exact total 5,000. The fingerprint input has the same size for 200 and 5,000 turns, within 1 %. |
| B2 | Changing one entry past the shown 200 (turn 4,000 closed, and a new one opened so the total is unchanged) makes the commit stale (409). |
| B3 | Above `IMPACT_SCAN_MAX` (patched low in the test), preview and commit refuse with 409, naming the list and limit, and the database is unchanged. |
| B4 | Ordering is deterministic: two previews of the same state give the same fingerprint and the same shown entries. |
| B5 | The peak traced allocation of a preview with 5,000 turns is below 1.5 × that with 200 turns. It is recorded beside the baseline measurement, and timing is recorded but not used as the criterion. P3 still passes. |
| M1 | Grandfathered picture withdrawn after the preview: the commit is stale (409). `permissions` lists the decision before and after. |
| M2 | A source picture usable at preview and withdrawn before commit: still stale (S5 unchanged). The picture already on the card is still kept (grandfathering unchanged). |
| M3 | New draft while an approved plan exists: no footage link is reported. The note says coverage is measured against the approved plan. |
| M4 | Restore into the draft when no approved plan exists: footage links whose coverage changes are listed with before and after states. A link already stale that stays stale is not listed, and is counted as unchanged. |
| M5 | Moodboard link already `target_changed` that stays changed: not listed. A link that goes from `current` to `target_changed`, or to `target_gone`: listed with states. |
| M6 | Assemblies listed as pinned and unchanged. Pending proposals of the destination draft are listed (E5 unchanged). |
| A1 | Last runs pass: `test_f4d2r`, `test_f4d2r_browser`, `test_f4d2`, `test_f4d2_browser`. Only materially affected existing files are re-run: `test_f4d1_browser` and `test_f4d1r_browser` (shared `versions.js`), and `test_f4c3` (moodboard link states read by impact). |
| A2 | The R1–R5 reproductions run against `7c7fe86` before corrections, and their outcomes are recorded. Failed runs and denominators are kept. |
| A3 | Resource readings are fresh for every run under `tests/run_targeted.py`: thermal 0, normal memory pressure, 2 GiB swap admission, at least 20 GiB free disk. |

## Amendment 1 (before any reproduction or correction; same session, after `5f4b60c`)
Semantics 8, M4 and M5 as committed would stop listing links whose target digest changes while their stored state stays the same. D.2 V12 lists
exactly those links ("footage links whose shot digest would change", "moodboard links whose target digest would change"), and V12 must not be
weakened. Corrected wording, which replaces semantics 8 bullet 3, M4 and M5:
- **Semantics 8, bullet 3:** every entry whose target digest changes stays listed, as V12 requires. Each entry now carries `before` and
  `after` states and `state_changes` (true or false). Each list also carries `state_changes_total` beside its exact total, which separates
  records genuinely affected from records whose content changes while their state does not.
- **M4:** Restore into the draft when no approved plan exists. Footage links whose shot digest changes are listed with their before and after
  coverage states. A link that is stale before and stays stale carries `state_changes: false`. A link that goes from matching to stale, or
  whose shot is removed, carries `state_changes: true`.
- **M5:** A moodboard link already `target_changed` that stays changed carries `state_changes: false`. A link going from `current` to
  `target_changed` or to `target_gone` carries `state_changes: true`.

## Results
_Not run. Filled in after the reproductions and corrections._
