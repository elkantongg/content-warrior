# F4-D.2 Restoration and dependency management: acceptance

Baseline `7236b01` (D.1 and D.1R accepted for continued offline development). Design: `docs/F4D_ARCHITECTURE.md` §5–§7 as amended by §12 (where
they differ, §12 wins). Criteria below are **fixed before any application code of D.2** and are not changed after results are seen. Synthetic and
fictional data only. No founder data, real migration, Resolve, render, inference, download, installation, full regression or sealed Q2 access.

## Scope
- Non-destructive **whole and selective restore** of production plans and creative directions, always as a new draft revision; read-only
  **preview** with dependency impact; execution-layer authority (locks, provenance, permissions); fingerprint-bound atomic commit; schema **v25**
  (`restored` history action only); minimal restore controls in the existing Versions view.
- **D.1 follow-up** (narrow): bounded event pagination in the Versions view; brand reconstruction with a broken older step; exact brand event
  resolution.
- **Not in D.2:** brand restore (F1), moodboard restore changes (the C.2 implementation stays as it is), conversation inline editors,
  `record_refs`, `made_in` (all D.3), UI redesign, any AI path that restores.

## Audit summary (code at `7236b01`, schema v24)
- Plans and directions: numbered records per project (`plans`, `directions`), one draft and one approved at most (partial unique indexes), approved
  and closed rows locked by triggers, full snapshots in `plan_revisions` / `direction_revisions` (immutable, no delete). Action CHECK lists:
  plans `created, saved, repinned, approved, superseded, discarded, proposal_accepted` (rebuilt once, v5); directions `created, saved, approved,
  superseded, discarded, promoted`. Neither table is referenced by a foreign key or a trigger of another table.
- `Planning.create_draft` restores whole approved or superseded plans only; `Consultation.create_draft` only from the approved direction or
  brand records. No restore from draft revisions or discarded drafts; no selective restore.
- Plan locks (`locked: true` on items and treatment fields) bind AI ops only (`check_authority`); a founder save may change them. Provenance:
  `provenance_rules(prev, ct, granted)` (AI provenance only from the previous revision or the acceptance path). Permissions: `Planning._check`
  (new storyboard pictures and treatment references must not be withdrawn or deleted; a picture already on the same card may stay) and
  `Consultation._check_links` / `_check_permission`.
- Dependents stored today: plan `sources` pins; `moodboard_links` (direction, treatment field, card, shot targets with digests); `footage_links`
  (`shot_digest`); `production_assemblies` (`plan_id`, `plan_revision`); pending `proposals` (request pins `plan_revision` and section hashes);
  open `bridge_turns` (revision = hash of the conversation context). Conversation references to plans and directions are **not stored** before
  D.3 (`record_refs`).
- Directions carry no locks and no AI provenance.

## Interface (decided before code)
- `POST /api/brands/{b}/projects/{p}/restore/{plan|direction}/preview` — read only; returns the proposed result, changes, blockers, impact and
  a `fingerprint`. `POST …/restore/{plan|direction}` — commit; body = preview body + `fingerprint`. Not under `/versions` (D.1 V5 stays: every
  `/versions` route is GET only). Both need the founder session, same-origin `Origin` and CSRF token like every mutation.
- Body: `source` (a content revision or event address of the same kind and project), `destination` (`{"draft": "<id>", "revision": n}` or
  `{"draft": null}`), `selection`, `remove_absent`, `confirm_locked`, `restore_locks`, and for commit `fingerprint`.
- Plan `selection`: `{"whole": true}` or any of `sections` (`scenes`, `cards`, `shots`, `tasks`), `items` (`{section: [ids]}`),
  `treatment_fields` ([names]), `treatment_references` (bool), `deliverables` (bool). Direction `selection`: `{"whole": true}` or `groups`
  (`typography`, `colour`, `composition`, `rhythm`, `transitions`, `atmosphere`, `note`, `evidence_links`).

## Semantics (decided before code)
1. **Result is always a draft.** Existing draft: the result is its next revision (action `restored`). No draft: a new draft record (number = next)
   at revision 1 with action `restored`; its base is the approved record's content when one exists (and it `supersedes` that record), else empty
   plan content / brand-record default choices. Pins: the existing draft keeps its pins; a new draft gets current pins. Historical pins are never
   restored; they are shown beside the kept pins. Source and destination records keep their status; approval, supersession and discard are never
   resurrected.
2. **Merge per plan section** (§5.2): (1) an item in source and destination is replaced in place by the source item's content; (2) a source item
   missing in the destination is inserted after its nearest preceding source sibling present in the result, else first; consecutive new items
   keep source order; (3) destination items not in the source are untouched unless the section is in `remove_absent`, which is allowed only for a
   section selected whole (`sections` or `whole`). `whole` merges every section, all treatment fields, the reference list and deliverables; with
   `remove_absent` naming every section the result content equals the source content apart from locks, permissions and provenance rules.
3. **Treatment:** a selected field takes the source field (text, source label, origin and provenance subject to rules 7–8); `treatment_references`
   replaces the reference list (permission-filtered); `deliverables` replaces the deliverable list.
4. **Selection errors (400):** empty selection; unknown section, field or group; an item id not in the source section; an id listed twice; a
   section both in `sections` and in `items`; `remove_absent` for a section not selected whole; `whole` with any other selection key. A
   selection is never widened or narrowed silently.
5. **No-op:** a result equal to the destination (content, deliverables and locks) is refused (409, "nothing would change"). For a new draft, the
   comparison is with its base.
6. **References inside the plan:** after the merge, every card and shot `scene_id`, task `depends_on` and task `footage` must exist in the
   result. A broken reference is a blocker listing the item, the field and the missing id, plus the exact source ids that would satisfy it
   (`required`); nothing is added implicitly. Removals that would break a remaining item's reference are blockers too. A dependency cycle is a
   blocker naming the tasks in it.
7. **Locks:** the result keeps every destination lock. A content change or removal of a destination-locked item or treatment field needs its exact
   key in `confirm_locked` (`<section>:<id>` or `treatment:<field>`); missing, wrong or extra keys refuse. A source lock is applied to the result
   only when its key is in `restore_locks`; `restore_locks` may name only selected source-locked keys whose destination is not locked. Restore never
   unlocks.
8. **Provenance (amendment 4):** an AI origin in a selected source item or field returns only when (a) the source snapshot holds that provenance for
   that exact content, (b) the proposal exists in this workspace and project with status `accepted`, its `accepted` list names the op, its request
   plan is a plan of this project and `plan_revisions` holds a `proposal_accepted` row of that plan at `accepted_plan_revision`, and the item (or
   field) in that row's snapshot carries the same provenance, and its content there equals the source content when the source origin is
   `ai_proposal`, and (c) `provenance_rules` accept the result with exactly the verified keys granted. Otherwise it is a blocker naming the item
   and the failed condition. Provenance is never dropped, changed or invented to pass; destination AI provenance on an item replaced by founder
   content stays as `ai_proposal_edited` by the existing rule.
9. **Permissions now:** a source storyboard picture or reference image that is withdrawn, deleted or missing now is replaced by `{"kind": "none"}`
   unless the destination card already holds that same image (existing rule); the caption and all founder text stay. A treatment reference or a
   direction evidence link that is blocked or missing now is omitted unless the destination already holds it. A direction colour role whose source
   reference is blocked or missing is a blocker for the colour group (no relabelling). Every omission is listed in the preview. Historical
   snapshots are never rewritten.
10. **Copied text labels:** a selected treatment field labelled as copied from a founder record must still equal that record now (existing
    `_check`), else it is a blocker; labels are never removed to pass.
11. **Direction groups:** a selected group replaces that group of `choices` (or `note`); evidence links are recomputed as `links_in(result choices,
    extras)` where extras are the source's stored links when `evidence_links` is selected, else the destination's. Existing link, measured-colour
    and permission checks run unchanged.
12. **Fingerprint (amendment 5):** sha-256 of canonical JSON over: source address, record, revision, first history row id, status now; destination
    draft id and revision, or "no draft" with the approved record id; normalised selection, `remove_absent`, `confirm_locked`, `restore_locks`; the
    resulting content and deliverables; changes; lock changes; permission outcomes; provenance verifications; blockers; impact. The commit
    recomputes the whole preview inside one `BEGIN IMMEDIATE` transaction, refuses (409 "preview is stale") when any part differs or a blocker
    exists, and writes nothing on any failure.

## Original F4-D criteria applicable to D.2 (§8, unchanged wording, made concrete)
| # | Criterion | Pass when |
|---|---|---|
| V6 | Approved untouched | Every restore case: approved rows (status, content, deliverables, sources, approved_at, revision) byte-identical before and after; source record rows and all earlier history rows byte-identical |
| V7 | Merge exact | Whole and selective restore produce exactly rules 1–3 on fixtures (in place, insertion positions, untouched items, `remove_absent`); unselected items and fields byte-identical |
| V8 | Internal references | Missing scene for a card and a shot, missing task for a dependency, missing shot for task footage: blocker with exact ids and `required`; adding exactly the `required` ids clears it; a merge-made task cycle is a blocker naming its tasks |
| V9 | Locks | Change or removal of a locked item or field refused without the exact `confirm_locked`; missing, wrong and extra keys refused; source locks applied only via `restore_locks`; restore never unlocks; no AI path can confirm (E17) |
| V10 | Provenance | Valid AI provenance restored; each forgery refused: unknown proposal, other project's proposal, `proposed` or `rejected` proposal, op not accepted, op rejected, accepted revision not a `proposal_accepted` row of this project's plans, accepted snapshot without that provenance, `ai_proposal` content differing from the accepted snapshot; destination AI item replaced by founder content stays `ai_proposal_edited` |
| V11 | Pictures now | Withdrawn and deleted storyboard pictures, a withdrawn reference image and a withdrawn treatment reference are not restored and are named in the preview; captions stay; a picture already on that destination card stays; history rows unchanged |
| V12 | Impact and fingerprint | Preview of a fixture lists: pin drift (kept vs historical), moodboard links whose target digest would change (treatment field, card, shot, direction), footage links whose shot digest would change or whose shot is removed, assemblies of the destination plan, pending proposals of the destination, open bridge turns of this project's conversations, and conversation references as "not stored before D.3"; commit refused when any part changed after the preview |
| V13 | Isolation | Source address of another project or workspace, destination of another project, a proposal named by provenance in another project: 404 or blocker; database unchanged |
| V17 | Migration v24 → v25 | On synthetic v24 data: every table's rows identical, row ids included; `plan_revisions` and `direction_revisions` accept `restored`; indexes, triggers and foreign keys present and working; `foreign_key_check` empty, `integrity_check` ok; a failing migration leaves v24 byte-identical; `made_in` is **not** added (deferred to D.3) |
| V18 | No regression | Targeted files pass in their last runs: `test_f4d1`, `test_f4d1r`, `test_f4d1_browser`, `test_f4d1r_browser`, `test_w1c`, `test_w1d`, `test_w1e`, `test_w1f`, `test_w1_5`, `test_f4c1`, `test_f4c2`, `test_f4c3`, `test_f4c_final`, plus the files whose version assertions change with v25 |

## Edge cases from §6 applicable to D.2
| # | Pass when |
|---|---|
| E1 | Page with unsaved edits: the restore control refuses to commit and says why; a stale page save after a restore elsewhere is refused by the revision check |
| E2 | = V9 |
| E3 | = V8 (card whose scene is missing) |
| E4 | = V11 |
| E5 | A pending proposal on the destination draft is listed; after the restore its acceptance is refused |
| E6 | Restore identical to the destination refused (409), database unchanged |
| E7 | Restore from a discarded draft succeeds, labelled "from discarded draft" in the preview and the history detail; the discarded record stays discarded |
| E8 | No draft and an approved plan: new draft whose `supersedes` is the approved plan; approving it later supersedes that plan by the existing rule |
| E12 | = V13 |
| E13 | A historical snapshot that today's `planning.content` / `consultation.choices` rejects is refused as inconsistent history, not coerced |
| E15 | = V12 (impact changed between preview and commit) |
| E17 | Restore is reachable only through the founder HTTP routes (session, Origin, CSRF); proposal ops cannot name a restore; no module of the AI paths calls it |
| E18 | A failure injected after the history row insert rolls back everything (plan row, history, no new draft) |

## Supplementary D.2 criteria
| # | Criterion | Pass when |
|---|---|---|
| S1 | Restore when no draft | Plan and direction: new draft from a superseded and a discarded source; selection applied over the base (approved content, or empty / brand-record defaults); one history row `restored` at revision 1 |
| S2 | Every section | Scenes, cards, shots, tasks (including `date`, `depends_on`, `footage`, `done`), every treatment field, references and deliverables restored selectively on fixtures |
| S3 | Founder edits kept | Unrelated founder edits made after the source revision (other items, other fields, order of untouched items) byte-identical after a selective restore |
| S4 | Directions | Each group restored selectively; evidence links follow rule 11; a colour whose reference was withdrawn is a blocker; whole direction restore |
| S5 | Stale previews | Commit refused (409) after: destination saved, a draft created or discarded, source record status changed, a picture withdrawn, a lock set, a proposal created on the destination, a moodboard link added, a wrong fingerprint; each needs a fresh preview |
| S6 | Concurrency | Two commits of the same preview, run concurrently against the server: exactly one succeeds; for "no draft" exactly one draft exists afterwards; no history row duplicated |
| S7 | Preview read only | Preview (success, blockers and errors) leaves the database dump unchanged |
| S8 | History and versions | The restored revision appears in the Versions history with action `restored` and is a content revision (`CONTENT_ACTIONS`); its detail names the source address and selection |
| S9 | Inconsistent history | A source revision marked inconsistent (D.1 D2) is refused for restore |
| S10 | Browser | In headless Chrome with synthetic data: Versions → Restore on the plan page: choose a source and items, preview shows changes, omissions and impact, lock confirmation list, cancel changes nothing, confirm creates the revision named in the message, the plan page shows it; with unsaved edits commit is refused; a stale preview shows the conflict |
| S11 | Brand and boards | No restore route for brands; moodboard restore tests (`test_f4c2`) unchanged and passing |
| P3 | Bounds | Whole-restore preview and commit of plans with 200 items in each section and long treatment texts: each of 5 preview calls ≤ 500 ms and each commit ≤ 800 ms on this M4 (all times recorded); preview response ≤ 1 MiB; impact lists carry at most 200 entries each plus exact totals |

## D.1 follow-up criteria
| # | Criterion | Pass when |
|---|---|---|
| F1 | Explicit event pagination | "Show all N events" no longer fetches every page: one click fetches one page (`limit` 100) and shows "More events" while `next_after` remains; a second click while a request is pending makes no request; across clicks every event appears exactly once and in order (301-event board revision) |
| F2 | Expansion survives paging | Events expanded for an entry stay expanded (same events, same "More events" state) after "Older versions" loads another history page |
| F3 | Brand broken older step | A brand with a recorded step whose `previous_values` lacks a changed recorded field: versions newer than that step are reconstructed and comparable — also when one compare side is older than the broken step (that side alone is "history incomplete", the compare refused for it, and `at()` of the newer side succeeds); versions at and below it are unavailable |
| F4 | Exact brand event | `at()` and `events()` of a brand event address whose step is beyond the first 20 events of its version resolve that exact event; an event address of another brand, or one whose version is outside the reconstructable range, is 404/409 — never a success with a missing event |
| F5 | Limits kept | `docs/F4D1R_ACCEPTANCE.md` limits (directions measured at 201 revisions, brand at 301 versions) stay recorded as not measured otherwise; nothing retroactive is claimed |

Failed runs and their denominators are kept. Each test file runs under `tests/run_targeted.py` with its resource readings (thermal 0, normal memory
pressure, swap admission 2 GiB, ≥ 20 GiB free disk).

## Results (session 77)
_Review findings and their corrections are recorded in `docs/F4D2R_ACCEPTANCE.md`; the outcomes below are unchanged._

Synthetic data only. No founder data, Resolve, render, inference, download or install. Every run used `tests/run_targeted.py`. Readings across the final runs were thermal 0,
memory pressure normal (1), swap ≤ 0.40 GiB and free disk ≥ 203 GiB, with no supervisor problem. Failed runs are kept.

**Runs**
| Run | Files | Result |
|---|---|---|
| `evidence/f4d2/runs/dev1` | `test_f4d2` | run 1 FAILED (3 failures, 15 errors) · run 2 FAILED (1 failure, 1 error) · run 3 FAILED (1 failure) · run 4 27/27 |
| `evidence/f4d2/runs/dev2` | `test_f4d2_browser` | run 1 FAILED (1 error: a click on a stale confirm button) · run 2 2/2 |
| `evidence/f4d2/runs/final` | 20 files (V18 list + `test_f4d2`, `test_f4d2_browser`, `test_f2b`, `test_f2c`, `test_w2a`, `test_w4c1`, `test_w4c`) | **246/247**: `test_f4c3` Y12 failed because I changed its expectation wrongly (see below) |
| `evidence/f4d2/runs/final2` | `test_f4c3` | 22/22 |

Last runs: **247/247**. The full regression was not run.

Dev failures came from test and implementation defects found while building: a detail text built from absent keys, a route filter that was too wide, a duplicate moodboard link in
a fixture, `PRAGMA foreign_keys` issued inside an open transaction, a wrong label string, a fixture saved to the wrong project, and a browser race on a replaced button.
Each was fixed in code or in the fixture. No criterion was changed.

Final-run failure: I changed Y12 (`test_f4c3`) to expect the v25 rebuild to alter the SQL of `plan_revisions` and `direction_revisions`. Its fixture starts from a fresh v25
database that is downgraded only by `user_version`, so the rebuild recreates identical SQL. The expectation went back to "no schema difference", with a comment. The real v24 → v25
schema change is covered by V17 in `test_f4d2`, which builds a true v24 database.

**Criteria** (evidence in `evidence/f4d2/*.json`, tests in `tests/test_f4d2.py` and `tests/test_f4d2_browser.py`)
| # | State |
|---|---|
| V6 | Passed: approved, source and history rows byte-identical in every restore case |
| V7, S2, S3 | Passed: in place, insertion positions, `remove_absent`, every section including task `date`/`depends_on`/`footage`/`done`, treatment fields, references and deliverables; unrelated founder edits unchanged (`v7_selective.json`) |
| V8, E3 | Passed: missing scene, task and shot, `required` ids, removal that breaks a reference, merge-made cycle (`v8_blockers.json`) |
| V9, E2 | Passed: exact `confirm_locked` (missing, wrong and extra refused); `restore_locks` only; never unlocks |
| V10 | Passed: a real Bridge proposal verifies; 8 forgeries refused; founder replacement stays `ai_proposal_edited` (`v10_forgeries.json`) |
| V11, E4 | Passed: withdrawn and deleted pictures omitted and named; captions kept (`v11_omissions.json`) |
| V12, E15 | Passed: pins, moodboard links, footage links, assemblies, pending proposals, open bridge turns, conversation references "unavailable before D.3" (`v12_impact.json`) |
| V13, E12 | Passed: another project's or workspace's source or destination is 404; another project's proposal is a blocker; database unchanged |
| V17 | Passed: v24 → v25 on synthetic v24 data, rows and ids equal, only the two tables' SQL changed, triggers and foreign keys work, injected failure leaves v24 byte-identical, no `made_in` (`v17_migration.json`) |
| V18 | Passed in last runs (above) |
| E1, S10 | Passed: unsaved edits refuse commit; stale preview shows the conflict; cancel changes nothing; the plan page shows the new revision (`s10_browser.json`) |
| E5 | Passed: listed in the preview; acceptance refused after the restore |
| E6 | Passed: 409, database unchanged |
| E7, S1, E8 | Passed: discarded source labelled and stays discarded; new draft supersedes the approved plan; one `restored` row at revision 1 |
| E13, S9 | Passed: inconsistent or rule-failing snapshots refused, not coerced |
| E17 | Passed: one `/restore/` route pair; AI modules and task lists name no restore; a reply op `restore` is invalid |
| E18, S7 | Passed: failure after the history insert rolls back everything; preview leaves the dump unchanged |
| S4 | Passed: directions per group and whole; colour with a withdrawn reference is a blocker |
| S5 | Passed: all 8 stale cases refused with 409 (`s5_stale.json`) |
| S6 | Passed: concurrent commits through the server, exactly one succeeds, one draft, no duplicate history |
| S8 | Passed: `restored` is a content action; detail names the source address and selection |
| S11 | Passed: no brand restore route; `test_f4c2` unchanged and passing |
| P3 | Passed: 200 items in each section; preview 126.9–128.0 ms (limit 500), commit 136.2–139.1 ms (limit 800), preview 752,297 bytes at most (limit 1 MiB), lists ≤ 200 plus totals (`p3_bounds.json`) |
| F1, F2 | Passed: one page per click, no second request while one is pending, 301 events once and in order, expansion survives "Older versions" (`f1_f2_events.json`) |
| F3, F4 | Passed: a broken older step no longer hides newer brand versions; exact event resolved past the first 20; out-of-range event is 409, another brand's is 404 |
| F5 | Kept: the D.1R size limits stay as recorded; nothing is claimed retroactively |

**Schema.** v25 rebuilds `plan_revisions` and `direction_revisions` so their action CHECK accepts `restored`. Nothing else changes. Seven test files changed their
version assertion from 24 to 25 (`test_f2b`, `test_f2c`, `test_w1_5`, `test_w1e`, `test_w2a`, `test_w4c1`, `test_w4c`), and Y12 in `test_f4c3` now expects v25.
Founder data stays on v22, and no real migration was run.

**Limits**
- `tests/rehearse_v23.py` was not re-run for v25. It still checks 24, and running it would overwrite `evidence/f4c3/rehearsal.json`.
- Conversation references are reported as unavailable until D.3.
- Impact lists only stored links. Open bridge turns are listed, not evaluated.
- A stale copied-text label blocks a restore rather than being relabelled.
- A colour group whose reference was withdrawn blocks rather than being partly restored.
- Directions have no locks or provenance to restore.
- Browser checks ran in headless Chrome only, on synthetic data only.
- There is no brand restore (F1), and moodboard restore is unchanged.
- F4-B.1 stays FAILED.

**Next.** Independent review of D.2. F4-D.3 has not been started.
