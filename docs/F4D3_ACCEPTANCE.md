# F4-D.3 Inline conversational editing and pinned creative references: acceptance

Session 79 (2026-12-17). Baseline `751329f` (D.1, D.1R, D.2, D.2R accepted for continued offline development). Architecture: `docs/F4D_ARCHITECTURE.md`
§4, §5.3, §6–§8 and binding §12 (§12 wins where they differ). Synthetic data only. No inference, runtime, Resolve, render, download, founder data,
sealed Q2 or spend. **Criteria below were fixed and pushed before any implementation code.** Results are added under "Results" only after runs.

## 1. Audit (code at `751329f`, schema v25)
| Area | What exists | Reuse in D.3 |
|---|---|---|
| Plan editor | `PlanEditor` (`cw/web/plan.js`): whole plan, tabs per section, item controls, locks, moodboard boxes; saves the whole draft through `PUT …/planning/plans/{id}` with `revision` | Mounted in the conversation with a `scope` option; same class, same save route |
| Direction editor | `Consult` (`cw/web/consult.js`): tabs per group, live stage; `PUT …/consultation/directions/{id}` with `revision` | Mounted with a `scope` option (one group); same save route |
| Board editor | `MoodEditor` mounted by `mlConversation` (`cw/web/moodlink.js`); one editor in `state.inline`; guard through `state.leave`, `state.guards`, `beforeunload` | Kept; becomes one entry of a keyed editor list |
| Revision checks | `_locked_draft` (plans, directions), `_current` (boards): a write names its revision, 409 when it moved | Unchanged; scoped saves add a server-side scope comparison |
| History | `plan_revisions`, `direction_revisions`, `moodboard_revisions`, immutable, no delete | Gain nullable `made_in` (v26) |
| Version read model | `cw/versions.py` `_chain_resolve`, `_decorate` (today's permissions, no bytes) | Pinned reference reading and context use it |
| Conversation links | `moodboard_links` (boards only) | Untouched; `record_refs` added beside it (R1) |
| Context | `Conversations.context()` feeds frozen payloads (f2c-1, f3-1, package formats) | Not changed; a separate deterministic method reads pinned records (boundary, §6) |
| Restore impact | `restore._plan_impact`/`_direction` list `conversation_references` as "not stored before D.3" | Real `record_refs` list in a bounded `_Acc`, bound by the fingerprint |
| Uncertain restore | `versions.js` `reconcile` decides by latest history action + detail prefix + pointer | Replaced by an operation receipt (§8) |

Simplest implementation: no new editor classes and no new save routes. The two page editors take an optional scope; the existing PUT routes take optional
`scope` and `made_in`; the server compares the stored result with its base outside the scope. One new module `cw/recordrefs.py` for references and pinned context.

## 2. Rules (fixed before code)
**Editing scope (server, `PUT` plans and directions, optional `scope`; absent = whole).**
| Scope | Body | May change | Structure allowed |
|---|---|---|---|
| Whole plan | none | everything (today's page save) | everything |
| Section | `{"section": "scenes"\|"cards"\|"shots"\|"tasks"}` | that list | insert, delete, reorder, edit, locks of its items |
| Treatment | `{"section": "treatment"}` | treatment fields and treatment references | add/remove references |
| Item | `{"section": s, "item": id}` | the fields of that one item, its lock; for a task also its `depends_on` and `footage` | none: ids and order of the list equal the base |
| Treatment field | `{"field": f}` | `treatment.fields[f]` only (text, source, lock) | none |
| Whole direction | none | everything | — |
| Direction group | `{"group": g}`, g ∈ typography, colour, composition, rhythm, transitions, atmosphere, note, evidence_links | `choices[g]`, or `note`, or the founder-listed evidence links; the stored evidence links may otherwise change only by links that live inside `choices[g]` | — |
- SC1 The comparison is made on the **stored result** (after validation and `provenance_rules`) against the draft row at the named `revision`, which must be the
  current one. Anything outside the scope that differs → 409 naming the first differing path; nothing written. Deliverables change only in whole scope.
- SC2 The scope must exist in the base: unknown section, item, field or group → 400; an item id not in the base → 409. A scope on a non-draft → 409 (existing).
- SC3 Dependencies: a scoped result that breaks a reference (card or shot to a removed scene, task to a removed task or shot, task cycle) is refused by the
  existing validation; nothing outside the scope is changed to make it valid (no cascade).
- SC4 Stale revision → 409, never a merge. No automatic merge of any kind.
- SC5 Locks, provenance, approved rows, picture and reference permission rules, holds and `check_authority` are unchanged and still apply inside the scope.

**`made_in` (R3).** Nullable column on `plan_revisions`, `direction_revisions`, `moodboard_revisions`: `'page'` or a conversation id.
- MI-a Saves (plan, direction, board) accept optional `made_in`: `"page"` or `"cv_…"`. A conversation id is accepted only when that conversation exists in the
  same workspace and, for plans and directions, the same project; for a board of a project, the same project; for a workspace board, any conversation of the
  workspace. Otherwise 404 (no existence leak), nothing written. Absent → NULL.
- MI-b Every other history row (created, approved, superseded, discarded, repinned, promoted, proposal_accepted, restored, duplicated, board created) writes NULL:
  "not recorded". Rows from before v26 read NULL: "unknown". Nothing is back-filled.
- MI-c A conversation shows "saved here" entries read from revision rows whose `made_in` is that conversation (address and time). No message is written.

**Pinned references (R1, `record_refs`).** One row per reference: conversation, workspace, project, kind (`plan`/`direction`), record, pinned revision,
optional scope (`''`, `section:<s>`, `item:<id>`, `field:<f>`, `group:<g>`), sha-256 digest of the pinned part, label, creator `founder`, `renews`, created,
withdrawn and reason. A reference is created only by an explicit founder action; withdrawn once; never deleted; never updated otherwise (trigger).
- RR-a The pinned revision is a content revision (§12.1). Its content is read from history; the digest is recomputed at reading and a mismatch is reported
  `inconsistent`, never repaired.
- RR-b States, derived at reading: `current` (pinned part equals the record's latest content and the record is the current draft or approved one),
  `changed_since`, `superseded` (record superseded), `gone` (record discarded, or the pinned item no longer exists), `withdrawn`, `inconsistent`. The current
  working pointer and the current approved pointer are named apart; neither replaces the pinned content.
- RR-c Renewal is explicit: one transaction withdraws the old row with reason `renewed` and inserts a new row with `renews` = old, in the same conversation,
  same kind and project (it may name a later record of the same project, e.g. the next plan). Historical rows stay.
- RR-d Historical content is judged by today's permissions (`versions._decorate`): withdrawn or deleted pictures and references are placeholders; no route
  serves picture bytes.
- RR-e Isolation: every route checks workspace and project first (404); the database trigger refuses an insert whose conversation, record, revision or
  renewed row is in another workspace, project or conversation. Workspace conversations (no project) cannot hold plan or direction references or editors.
- RR-f At most 20 active references per conversation (409 beyond); one active reference per (conversation, kind, record, scope).

**Context (deterministic, no inference).** `Conversations.pinned_records(c, b, conv)` returns, per active reference, the exact pinned part, its verified
digest, its states and the current pointers, and says when newer content exists. `Conversations.context()`, every package format, f2c-1, f3-1 and the
31-key registry are **not** changed: adding the pinned records to a model payload would change frozen contracts, so they are not sent anywhere. Boundary
recorded in this file and `docs/CAPABILITIES.md`.

**Restore (D.2R preserved).** Impact lists active `record_refs` pointing at the restored record (plan or direction chain of the destination), with
state before and after, in a bounded `_Acc` bound by the fingerprint. A restore never changes a reference.

**Uncertain restore: operation receipt.** The commit body may carry `operation` (`ro_` + 16 hex, made by the client per dispatch). Inside the commit
transaction a row `restore_receipts(operation, workspace, project, kind, outcome='applied', address)` is written. `POST …/restore/{kind}/operations/{op}/check`
(`BEGIN IMMEDIATE`): an `applied` row → applied, with its address; a `fenced` row → not applied; no row → writes `fenced` and answers "not applied, and this
operation can no longer be applied". A commit whose operation already has a row is refused (409) without writing. Because check and commit both take the
write lock, a check can never fence an operation that has committed, and a commit can never apply after a fence. A busy lock → "still unknown, check again".
No job framework, no automatic resend.

**Schema v26 (exact scope).** Additive only, one transaction, from v25:
1. `ALTER TABLE plan_revisions ADD COLUMN made_in …`, same for `direction_revisions`, `moodboard_revisions` (CHECK: NULL, `'page'` or a `cv_` id).
2. `CREATE TABLE record_refs` + unique partial index (active per conversation/kind/record/scope) + scope index + triggers: scope on insert, withdraw once, no delete.
3. `CREATE TABLE restore_receipts` + triggers: immutable, no delete.
Nothing else: no existing table, row, index, trigger or id changes; `moodboard_links` untouched. v25 → v26 only (older versions chain through as before).

**Interface (functional, no redesign).** In project conversations: buttons "Edit plan…" and "Edit direction…" open a chooser of scope (whole, section,
item, treatment field, group) and mount the page editor; "Pin…" creates a reference at the current revision (or a revision chosen from the version list);
each editor head shows record, scope, base revision, dirty, stale, last saved revision, Save, Refresh, Close. Editors are keyed `kind:id`: a second open of
the same record focuses the first and says so. Several records may be open at once (plan, direction, board). Historical references are drawn in the thread
by time, labelled "pinned: revision n (historical)" and read-only, apart from live editors. Workspace conversations keep the board only.
Navigation, workspace switch, conversation switch and closing name every dirty editor; tab close uses the browser's own prompt, whose text the page
cannot set (stated in the guard note). Messages never carry an edit; an edit never sends a message.

## 3. Criteria (pass/fail fixed before code)
Original F4-D criteria that apply (from §8, read with §12):
| # | Pass when |
|---|---|
| V13 | Every new and changed endpoint (scoped save, made_in, references create/list/read/renew/withdraw, pinned context, receipt check) with another workspace's or project's address returns 404 with no write (database bytes unchanged); a crafted raw insert crossing scope is refused by the trigger |
| V14 | The same plan edited in a conversation, then on the page, then in the conversation yields one record with consecutive revisions n, n+1, n+2 and `made_in` = conversation, page, conversation; the same for a direction |
| V15 | A reference pinned at revision n keeps its row byte-identical after later saves, approval, supersession and discard; its states change as RR-b; the pinned context reads revision n and states that a newer one exists |
| V16 | Several inline editors: the guard names each dirty editor on navigation, workspace switch and conversation switch; tab close triggers the native prompt (checked as `beforeunload` default prevented); the same record twice is refused and the first is focused |
| V17 (D.3) | Migration v25 → v26 on a genuine synthetic v25 database: every pre-existing table's rows (all old columns) and every revision content hash equal before and after; old revision rows read `made_in` NULL; `moodboard_links` byte-equal |
| V18 | Targeted regression files listed in §4 pass in their last runs; no full regression in D.3 |
Edge cases: E1 (stale editor save refused, local work kept), E9 (superseded reference reads its pinned version), E10, E11, E12, E15 (a reference created
between preview and commit changes the fingerprint → 409), E18 (migration failure rolls back).

Supplementary D.3 criteria:
| # | Pass when |
|---|---|
| S1 | Whole-scope save from a conversation equals a page save of the same body (same stored content), apart from `made_in` |
| S2 | Each scope in §2 (4 sections, treatment, item in each of the 4 sections, treatment field, every direction group) saves an in-scope change; unrelated content, order, locks, provenance and approved rows byte-identical |
| S3 | For each scope, a body that also changes something outside it (another item, another field, order, insertion, deletion, deliverables, a lock outside) is 409 naming the path; database unchanged |
| S4 | Item scope refuses insertion, deletion and reordering; section scope allows them; a task item may change its own `depends_on`/`footage`; a cycle or a dangling reference is refused without touching other sections |
| S5 | A scoped save naming an older revision is 409; nothing written; a newer founder edit survives |
| S6 | Direction group scope: changing another group, the note or founder-listed links outside the scope is 409; links inside `choices[g]` follow the group |
| S7 | `made_in`: page and same-project conversation recorded; another workspace's, another project's, a workspace conversation (plan/direction), unknown or malformed id → 404/400, nothing written; board rules as MI-a; other actions NULL |
| S8 | Saves create no message; sending a message creates no revision |
| S9 | References: create at current or a named historical revision; duplicate active → 409; 21st active → 409; renew writes withdraw + new row with `renews`; withdraw once (second 409); trigger refuses update and delete |
| S10 | A pinned plan part that holds a picture withdrawn or deleted later is shown as a placeholder with today's state; no bytes route; the pinned context carries the placeholder, not the picture |
| S11 | Pinned context: exact pinned part (digest verified), current/approved pointers apart, `newer_exists`; `context()` output byte-identical with and without references; frozen-contract tests in §4 pass |
| S12 | Restore impact lists conversation references to the destination chain with states; commit after a new reference is refused; restore leaves `record_refs` byte-identical |
| S13 | Receipt: commit with operation writes an `applied` receipt; resending the same operation → 409, one restore only |
| S14 | Lost response: the first commit is applied, the answer lost; a second restore from the same source with another operation is applied; checking the first operation reports the first address, not the second |
| S15 | Not applied: check of an operation that never arrived fences it; the late commit is then 409 and writes nothing; an unchanged pointer is never used as proof |
| S16 | Delayed commit: a check during a commit that holds the write lock does not report "not applied" (waits or "still unknown"); after the commit it reports applied |
| S17 | Opening any editor or chooser writes nothing (database bytes and `total_changes` unchanged) |
| S18 | Browser: editors of plan (item scope), direction (group scope) and a board open at once; independent dirty state; saving one keeps the others' unsaved input |
| S19 | Browser: a page save after an editor opened makes the editor's save fail as stale, marks it stale, keeps its typed text; Refresh names the discard and loads the newer revision |
| S20 | Browser: a save from the conversation appears on the dedicated page; a page edit appears in the conversation editor after Refresh or reopening |
| S21 | Browser races: closing an editor while its open or save request is in flight draws nothing stale; double Save sends one request |
| S22 | Browser: pinned references drawn in the thread apart from editors, with states; renew and withdraw by explicit buttons; "saved here" entries name the revision |
| S23 | Browser: restore panel uses the receipt; an uncertain commit then Check reports applied or not applied from the receipt |
| S24 | Migration: only the objects of §2 "Schema v26" are added (sqlite_master diff); injected failure leaves v25 byte-identical with `user_version` 25; new constraints work after migration |
| S25 | Existing board inline editing in a conversation works (targeted F4-C.3 browser file passes) |
| P4 | Pinned context of 20 whole references to 200-item-per-section plans: server time ≤ 1 s, size reported; scoped save of a 200-item plan ≤ 300 ms (measured, run count reported) |

## 4. Tests and runs (fixed before code)
- New: `tests/test_f4d3.py` (server, migration, receipts), `tests/test_f4d3_browser.py` (browser).
- Targeted regression files, because they cover code D.3 changes: `test_f4d2`, `test_f4d2r` (restore impact, commit), `test_f4d2_browser`,
  `test_f4d2r_browser` (restore panel), `test_f4d1`, `test_f4d1r` (versions), `test_f4c3`, `test_f4c3_browser`, `test_f4c_final` (boards, links, board
  inline), `test_w1c` (directions), `test_w1d` (plans), `test_w1e` (proposal acceptance into plans), `test_w1f` (conversations), `test_f3b` (frozen contract
  snapshot), `test_w1_5_browser` (workspace switch guard), `test_v23`-style rehearsal is **not** run (D.4).
- Every run through `tests/run_targeted.py` (supervisor, readings every 2 s, thresholds: thermal 0, normal memory pressure, swap ≤ 2 GiB admission,
  ≥ 20 GiB free). Output in `evidence/f4d3/runs/`, never overwritten. Failed runs and denominators kept. No full regression.

## Results
Synthetic data and fictional workspaces only. No inference, Resolve, founder data, migration of real data or sealed Q2 access. Criteria above unchanged.

**Built.** Schema v26 (`MIGRATION_V26`: nullable `made_in` on the three revision tables, `record_refs` with scope trigger and no-update/no-delete
triggers, `restore_receipts`). `cw/recordrefs.py` (scopes, outside-scope checks, `made_in` checks, references, states, pinned context).
Scoped saves and `made_in` in `planning`, `consultation` and `moodboards`. Reference, pinned-context and receipt-check routes in `cw/server.py`.
Receipts and reference impact in `cw/restore.py`. `cw/web/inline.js` (editors and pinned references in project conversations) and scoped host mode in
`plan.js` / `consult.js`. The guard names every dirty editor (`moodlink.js`, `app.js`). The restore panel checks its receipt (`versions.js`).

**Runs** (all through `tests/run_targeted.py`; 617 readings: thermal 0, pressure normal, swap ≤ 0.39 GiB, free ≥ 202 GiB, no problem recorded).
Failed runs are kept in `evidence/f4d3/runs/`.
| Run | Result |
|---|---|
| dev `test_f4d3` 1–3 | failed: 1 failure + 10 errors (the `rr` id prefix was missing from `validation.ID_RE`; three test-case defects; v25 fixture written through v26 code), then 1 error, then 1 error (test defects in S9) |
| dev `test_f4d3` 4 | 24/24 |
| dev `test_f4d3_browser` 1–3 (+2 single-test runs) | failed: inherited F4-C.3 tests ran under a new setUp (helpers are now borrowed, not inherited); an import error (incomplete run); the plan page hid the treatment tab because the fixture had no treatment deliverable |
| dev `test_f4d3_browser` 4 | 6/6 |
| final batch 1 (17 files) | 15 passed; `test_f4d2` failed (1 failure + 9 errors), `test_f4c3_browser` failed (1 failure). Causes below |
| final batches 2–4 | every file listed in §4 and the six files with only a version-number change pass in their last runs (table below) |

Last runs (V18): `test_f4d3` 24/24, `test_f4d3_browser` 6/6, `test_f4d2` 27/27, `test_f4d2r` 15/15, `test_f4d2_browser` 2/2, `test_f4d2r_browser` 10/10,
`test_f4d1` 16/16, `test_f4d1r` 9/9, `test_f4c3` 22/22, `test_f4c3_browser` 13/13, `test_f4c_final` 13/13, `test_w1c` 11/11, `test_w1d` 7/7, `test_w1e` 12/12,
`test_w1f` 9/9, `test_f3b` 8/8, `test_w1_5_browser` 7/7. **211/211 across the 17 files of §4.** Also run, because their version literal changed:
`test_f2b` 14/14, `test_f2c` 14/14, `test_w1_5` 7/7, `test_w2a` 15/15, `test_w4c` 12/12, `test_w4c1` 11/11 (73/73). Total 284/284 in last runs. No full regression.

**Regression findings and corrections (batch 1 and later):**
- `test_f4d2` V17 built its v24 fixture through current code, and `_history` always wrote `made_in`. The test's adaptation also restored `MIGRATION_V26`
  only after the fixture, so the failure leaked an empty v26 migration into later tests (9 errors). Corrected: the three revision inserts name `made_in`
  only when it is known (NULL otherwise, as MI-c already says), and the test restores every patched global in `finally`.
- `test_f4d2` V12 asserted `conversation_references.available == False` (the D.2 limit that D.3 removes): now asserts the bounded list (none in its fixture).
  E17 asserted exactly one `/restore/` route: now two (commit and receipt check), both plan or direction only.
- `test_f4c3_browser` M19 counted every non-message thread entry as a board; the new "saved here" entry (moodboard saves included, §7) is left out of that count.
- `test_w1_5`, `test_w2a`, `test_w4c`: older migration tests list the tables a migration may add; `record_refs` and `restore_receipts` were added to those
  lists. `test_w1_5` W7 route sweep: new id kinds (`rr`, `ro`) and a valid `rr_create` body (an empty body was refused as 400 before the scope check;
  with a valid body every mismatched route is 404).
- Version literal 25 → 26 in seven files (summary of earlier adaptations: `test_f4d2` and `test_f4c3` Y12 build their old fixtures without v26).

**Criteria.**
| # | Result | Evidence |
|---|---|---|
| V13, E12 | pass: every new route with another workspace's or project's address is 404, database unchanged; the trigger refuses a crossing insert | `v13_routes.json`, `test_f4d3` Routes, References |
| V14 | pass: consecutive revisions with `made_in` conversation, page, conversation for a plan and a direction | `v14_made_in.json` |
| V15, E9 | pass: pinned rows byte-identical through save, approval, supersession and discard; states change; context reads the pinned revision | `v15_states.json` |
| V16, E10, E11 | pass: navigation, workspace switch and conversation switch name the board, the plan editor and the direction editor; `beforeunload` default prevented; the same record twice focuses the first | `v16_e11_guard.json` |
| V17, S24, E18 | pass: the v25 fixture is written by the baseline code itself (`git archive 751329f`, separate interpreter); rows and hashes equal, `made_in` NULL, `moodboard_links` equal; only the listed objects added; injected failure leaves v25 | `v17_migration.json` |
| V18 | pass (above) | `evidence/f4d3/runs/final/` |
| E1, S19 | pass: the stale save is refused, typed text kept, Refresh names the discard and loads the newer revision | `s19_stale.json` |
| E15, S12 | pass | `s12_impact.json` |
| S1–S6 | pass | `s2_scopes.json`, `s3_outside.json`, `s6_groups.json` |
| S7, S8 | pass (server and browser) | `test_f4d3` MadeIn, `test_f4d3_browser` S22 |
| S9–S11 | pass | `s10_permissions.json`, `test_f4d3` References |
| S13–S16 | pass: the check waited 1.58 s during a held commit and reported applied | `s14_lost.json`, `s16_delayed.json` |
| S17, S18, S20 | pass | `test_f4d3_browser` |
| S21 | pass: leaving while opening draws nothing; double Save sends one request; close during a save draws nothing and the save is kept | `s21_races.json` |
| S22 | pass | `s22_thread.json` |
| S23 | pass: lost answer → "Restored (found by its receipt)", receipt `applied`; never arrived → "Not restored", receipt `fenced`; one check, one commit each | `s23_receipts.json` |
| S25 | pass: `test_f4c3_browser` 13/13 in its last run | final runs |
| P4 | pass: pinned context of 20 whole references to 200-item plans 115–128 ms (3 runs), 2.91 MB; scoped save of a 200-item plan 50–52 ms (5 runs) | `p4.json` |

**Limits.**
- Pinned context is computed and returned (`/pinned-context`, `Conversations.pinned_records(b, conv)`; the signature takes no connection, unlike the
  rule's wording), with `sent_to_ai: false`. It is not sent anywhere: frozen contracts are unchanged, so no model reads pinned records yet.
- The pinned context is not size-bounded: 2.91 MB for 20 whole 200-item references. That is in time, but too big for any future model payload; bound it before use.
- The native tab-close prompt is checked only as a cancelled `beforeunload` event. Headless Chrome cannot show the browser's own dialog.
- One editor per kind per conversation (the project's single draft plan or direction). No merge engine. A stale editor can only discard its work and reload.
- An operation id fenced by a check cannot be used again; a restore then needs a fresh preview. There is no automatic repeat.
- The v23 rehearsal was not run (D.4). Founder data stays on v22. Chrome only.
