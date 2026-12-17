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

## Results (session 78)
Synthetic data only. All runs except one used `tests/run_targeted.py`. Readings across those runs (89 samples): thermal 0, memory pressure normal
(1), swap ≤ 0.39 GiB, free disk ≥ 203 GiB, no supervisor problem. One quick development check (`python3 -m unittest tests.test_f4d2r`, about
4 s, light) ran directly, without the runner. It is recorded here, and nothing is claimed from it. Failed runs are kept.

**Runs**
| Run | Code | Files | Result |
|---|---|---|---|
| `evidence/f4d2r/runs/repro` | `7c7fe86` (before corrections) | `test_f4d2r`, `test_f4d2r_browser` | server 2/15 passed (5 failures, 8 errors); browser 3/10 passed (7 failures) |
| `…/repro` run 2 | `7c7fe86` | `test_f4d2r` (B2 test defect fixed) | 3/15 passed (5 failures, 7 errors) |
| `evidence/f4d2r/runs/dev1` | corrected | `test_f4d2r`, `test_f4d2` | 15/15, 27/27 |
| `evidence/f4d2r/runs/dev2` | corrected | `test_f4d2r_browser`, `test_f4d2_browser` | 10/10, 2/2 |
| `evidence/f4d2r/runs/final` | corrected | the A1 list (7 files) | **82/82**: 15, 10, 27, 2, 1, 5, 22 |

The baseline outcomes are in `evidence/f4d2r/baseline_7c7fe86/`. Some baseline errors were missing features, such as `restore_order` unknown,
`permissions` absent or the `before` key absent: the reproductions call them directly. Test defects found and fixed during the runs:
- B2 updated a bridge turn without `reply_message_id`, which the immutability trigger refuses.
- O5 created a second draft in the same project.
- O6 expected a move list that contradicted committed semantics 1.
- M2's fixture was a no-op once its picture was left out.

No criterion was changed after results. Amendment 1 was committed before any run.

**Reproductions**
| # | Outcome at `7c7fe86` |
|---|---|
| R1 | **Reproduced.** (a) A whole restore with `remove_absent` on every section kept the destination order (scenes `[3,2,1]`; the source is `[1,2,3]`). (b) An order-only difference was refused: "nothing would change". A locked item moved by such a restore also hit that 409. |
| R2 | **Reproduced.** U1: the parts of source A, answered last, replaced B's. U2, U3: an older preview drew an enabled confirm after the source or a part changed. U5: a changed selection still sent one preview POST. U4/U8: after a lock confirmation was unticked, the old confirm stayed **enabled** while the new preview was pending. U6 and U7 passed at the baseline. |
| R3 | **Reproduced, in part.** A lost answer (`connection lost`) and an unreadable 200 both read "Not restored … Nothing was changed" while the revision **was** written (4 → 5). A network failure before sending read the same, with no way to check the outcome. Cancel after dispatch said "Cancelled. Nothing was changed." The success-then-refresh-failure case did **not** show the false message: the history reload catches its own error. Only the refresh-failure note was missing. |
| R4 | **Reproduced.** Fingerprint input: 46,497 bytes for 200 turns, 1,116,897 for 5,000. Peak traced allocation of one preview: 194,882 bytes against 4,164,638. No scan limit. A change past entry 200 **was** detected at the baseline, because the full list was hashed (B2 passed). |
| R5a | **Reproduced.** A grandfathered card picture was withdrawn after the preview, and the commit with the old fingerprint succeeded. |
| R5b | **Reproduced.** A new draft over approved plan 2 reported the approved plan's footage link as "stale", although coverage is measured against the approved plan. |
| R5c | **Reproduced** as a missing distinction. Entries carried no before or after state, so an already-changed link could not be told from a newly affected one. |

**Corrections** (`cw/restore.py`, `cw/web/versions.js`; no schema change; no other module changed)
- **Order:**
  - `remove_absent` makes a whole section exactly the source section, in items and order.
  - The new `restore_order` takes the source order for a whole section without removing anything.
  - Selected items never reorder.
  - `order_from_source` is shown and bound by the fingerprint, and the restore's history detail names it.
- **Locks:** a destination-locked item whose kept predecessors change counts as moved. It needs its exact `confirm_locked` key and is named
  under `locks.moved`.
- **Bounded impact:** every list is read through a cursor into `_Acc`, which keeps the first 200 entries, an exact total and a running sha-256.
  The fingerprint binds the totals and hashes. `IMPACT_SCAN_MAX` is 20,000 rows per list, beyond which the result is 409.
- **Permissions:** every picture and reference decision goes into `permissions`, including grandfathered ones with their state now, and is
  bound by the fingerprint.
- **Impact states:**
  - Footage is read against `Production._ref_plan`, so it appears only when there is no approved plan.
  - Moodboard links and footage links carry `state_before`, `state_after` and `state_changes`. Lists carry `state_changes_total`.
  - Assemblies are reported as pinned and unchanged.
  - V12's listing is kept.
- **Interface:**
  - Invalidation on every input.
  - Snapshot previews.
  - The parts request is guarded by its own sequence and source.
  - Confirm is bound to its preview object and sent once.
  - Four commit outcomes: refused (4xx), done, done with a refresh-failure note, and unknown. An unknown outcome blocks Preview until
    **Check history** classifies it from the first history page.
  - Cancel after dispatch says the restore cannot be cancelled.
  - The minimal controls state the difference between merge and exact historical recovery.

**Criteria** (evidence in `evidence/f4d2r/*.json`)
| # | State |
|---|---|
| O1 | Passed: every section in source order, and content equal to the source |
| O2 | Passed: order-only gives moves in every section and commits; a repeat is 409 |
| O3 | Passed: scenes `[1,4,2,3]` from source `[1,2,3]` and destination `[3,1,4,2]`; cards kept the destination order |
| O4 | Passed: in-place merge order unchanged; `restore_order` without a whole section is 400 |
| O5 | Passed: a moved locked scene needs confirmation and keeps its lock; unchanged predecessors need none |
| O6 | Passed: order shown; a fingerprint without the reorder is stale for the reordering request |
| O7 | Passed: `removal_breaks_reference` still blocks |
| U1–U8 | Passed (`u1_parts.json`, `u2_u3_u5.json`, `u4_u8.json`, `u6.json`, `u7.json`) |
| C1–C6 | Passed: refused, then preview again (C1); dirty refused (C6); done kept with a refresh note (C2); unknown, then "Restored (found in the history) … revision 5" with one commit request, for lost and unreadable answers (C3); unknown, then "Not restored", with Preview enabled again (C4); cancel after dispatch makes no false claim (C5) |
| B1, B5 | Passed: fingerprint input 2,735 against 2,736 bytes (200 against 5,000 turns); peak traced 106,715 against 106,749 bytes; 200 shown of 5,000 |
| B2, B4 | Passed: turn 4,000 closed and one opened (the total stays 5,000) makes the preview stale; repeated previews are identical |
| B3 | Passed: 409 "impact too large to verify: open_bridge_turns has more than 50 records" (limit patched); database unchanged |
| M1 | Passed: the decision went from `now: usable` to `now: withdrawn`; the commit with the old preview is stale; a fresh preview still keeps the picture |
| M2 | Passed |
| M3 | Passed: no footage entry; the note names approved plan 2 |
| M4–M6 | Passed: footage `matches → stale` (changes) and `stale → stale` (no change); moodboard links `current → target_changed`, `target_changed → target_changed` and `current → target_gone`; assembly unchanged |
| A1 | Passed: last runs 82/82 |
| A2, A3 | Passed (above) |
| P3 (D.2) | Still passes: preview 127.3–129.5 ms, commit 137.3–139.3 ms, at most 752,760 bytes |

The D.2 evidence files rewritten by the re-run of `test_f4d2` were restored to their committed D.2 versions. The final-run values are in the run
files.

**Limits**
- `IMPACT_SCAN_MAX` refuses rather than pages: past 20,000 records in one list, no restore can be previewed until dependents are fewer. Real
  projects are far below this. The limit was exercised only with a patched low value.
- Retained memory is measured with `tracemalloc` (Python allocations only). The database still reads every row of each list once.
- Check history recognises a restore by the newest revision's `restored` event and its source address. A later restore from the same source
  by someone else in between would also be read as "restored".
- The UI's "refresh failed" covers the history reload. A failed page re-render after `route()` shows in the page, not in the panel.
- Moving a locked item counts as changing its predecessors among kept destination items. Inserted source items do not count as a move.
- The v23 rehearsal was not run, and its evidence was not touched. The synthetic migration and backup rehearsal stays deferred to D.4.
- Headless Chrome only; synthetic data only. F4-B.1 stays FAILED.

**Next.** Independent review of D.2R. F4-D.3 has not been started.
