# W3-C Targeted editing assistance — acceptance

**Founder decision (session 34): accepted for its verified engineering scope** after independent review: C1–C16
fixture-tested; LC1–LC9 passed live; full regression 309/309; R1–R6 corrective closeout accepted. Both preservation
disclosures stand (the open W3-B project was re-saved unchanged; Resolve's project list was not independently checked).
Q1 remains unpassed; still export remains disabled. All earlier evidence and limitations stand.

**Baseline** `5e33859` (W3-B accepted for its verified engineering scope, founder session 31). These criteria were committed
**before** any W3-C code. They are not to be changed after results are seen.

## Scope (NOW)
Supervised, targeted editing proposals against the latest authoritative Resolve timeline, through the existing W3-B Editing
Studio, bridge v2.3.1 (unchanged), the manual AI bridge pattern (W1e) and the Creative Partner conversation records.
- One proposal = at most **one** executable operation from W3-B's verified set: `remove_items` (with or without ripple),
  `trim_item`, `move_item`, `split_item` (the last three by disclosed item replacement). Anything else is **advisory**.
- Natural-language interpretation happens outside CW (the founder's AI chat, or the founder). CW only validates, records,
  asks for approval and executes deterministically.
- Out of scope: autonomous or integrated AI execution (no runtime call for editing), new runtime evaluation, prompt
  optimisation, still preview, new bridge version, W2-C, W4, any spend, any real client footage.

## Design (decided here; no architecture-level change)
- `cw/edit_assist.py` + schema **v11** (additive): `edit_locks`, `edit_assist_requests`, `edit_proposals`,
  `edit_rejected_ops`. Execution goes through `cw.editing.Editing.execute` (W3-B's gates) with a request id derived from the
  approval, so the W3-B idempotency, stale-revision, confirmation-digest and reconciliation protections apply unchanged.
- Flow: founder selects clips + instruction + boundaries → CW reads Resolve **now** and stores an immutable request with its
  context package → founder carries the package to an AI chat (or writes the proposal) → founder pastes the JSON reply →
  deterministic validation, stored valid or invalid → founder **approves** (fresh Resolve read; ripple/replacement digests) →
  founder **executes** (fresh Resolve read again) → CW verifies the result diff against what was authorised.
- Proposal states: `invalid`, `advisory`, `proposed`, `approved`, `rejected`, `stale`, `superseded`, `executing`, `executed`,
  `verification_failed`, `failed`, `uncertain`. A proposal leaves `executing` once.

## Fixture criteria (FAKE Resolve; prove CW logic only)
| ID | Criterion (pass condition) |
|----|----------------------------|
| C1 | **Context package.** Created from `(brand, project)` only, after a fresh Resolve read (request revision = the revision the bridge returned at creation). Contains: Resolve project and timeline identity, revision, frame rate, tracks with enabled/locked state, every item's unique id, track, start, end, source start, asset id, link partners and readable item state; the confirmed scope (selected + linked, listed separately); the founder instruction fenced as untrusted data; allowed operations and the ripple boundary; CW locks; rejected operations; capabilities and limitations; and an explicit list of **unobservable** properties stated as unknown. It contains no file path, media file name or Resolve clip name. ≤ 64 KiB; a timeline with > 200 items is refused (nothing stored). The package is reproducible from the stored record (sha256 equal). |
| C2 | **Scope.** Empty scope, unknown unique id, or a selection that omits a link partner → 4xx naming the group; nothing stored, no bridge mutation. Allowed operations must be a non-empty subset of the executable set. |
| C3 | **Validation.** Every import is stored (valid or invalid) with raw sha256 and declared source (`manual_ai_bridge` with declared tool, or `founder`). Invalid when: request id mismatch; expected revision ≠ request revision; unknown/missing fields; invalid args (W3-B validator); a target's identity (unique id, track, start, end) differs from the request snapshot; link partners not declared in `linked_items`; any touched unique id outside the scope; operation not allowed; ripple when not allowed; a touched item locked (CW lock or Resolve-locked track, including every item a ripple would shift); the operation's fingerprint was rejected before; declared confirmations ≠ the required set (ripple / replacement). An unsupported operation name or `operation: null` → status `advisory`: approve and execute return 409. |
| C4 | **No automatic execution.** Import performs no bridge mutation (bridge mutation journal and Resolve revision unchanged). Execution requires an explicit approve call and then a separate execute call. |
| C5 | **Approval.** Refreshes from Resolve. Refuses with a diff (status `stale`) when the revision differs; refuses when any target identity differs. Ripple needs the digest of the current ripple impact; replacement needs the digest of the current disclosure; an ineligible replacement is refused even with its digest; wrong digests refused. No refusal sends a mutation. Approval is recorded with time, revision, proposal digest and confirmations. |
| C6 | **Stale execution.** A Resolve edit after proposal creation (or after approval) → approve/execute refused, status `stale`, the diff by unique id and field returned, no mutation. *Refresh* creates a new request with the same instruction, scope and boundaries at the current revision and marks the old proposal `superseded`; a stale or superseded proposal can never be approved or executed. |
| C7 | **Changed identities.** When Resolve issues new unique ids for the same layout (revision hash returns to the same value), approve/execute of a proposal naming the old id is refused; no item is removed or replaced. |
| C8 | **Narrow execution and preservation.** The executed W3-B op's op and args equal the approved proposal's. Post-execution verification (diff of the expected-revision snapshot and the result snapshot) passes only if: removed = the authorised link group(s); added = only the replacement pieces on the group's tracks at the disclosed positions; changed = only ripple-predicted items, at the predicted start, and only in start/end/link-position fields; tracks, settings and markers unchanged. A manual edit made before the request (GUI clip colour on another item) is unchanged after execution. An injected collateral change (fake fault) → `verification_failed` with the unexpected diff, never `executed`. |
| C9 | **Failure and uncertainty.** A bridge failure → `failed` with the error kept. A lost answer → `uncertain`; W3-B's reconciliation gate then blocks every further edit (direct or proposal) until acknowledged. A `failed` or `uncertain` proposal cannot be executed again. |
| C10 | **Idempotency.** Execute repeated sequentially and concurrently (2 threads) → exactly one bridge mutation and one `edit_ops` row; repeats return the same op. |
| C11 | **Rejection.** A rejected proposal cannot be approved or executed; the same operation re-imported later is invalid. |
| C12 | **Locks.** Founder lock/unlock of a timeline item is recorded (history kept). A locked item cannot be targeted by a proposal, and cannot be removed, replaced or ripple-shifted by a direct W3-B op either. |
| C13 | **Workspace isolation.** Every W3-C endpoint called with another workspace's brand → 404, no record and no bridge contact; a conversation in workspace B cannot create an editing request for a project in workspace A. |
| C14 | **Creative Partner.** A project conversation can prepare an editing request (the same `edit_assist_requests` record, `conversation_id` set); the conversation view lists its editing requests and their proposals' live status from the same records. A conversation without a project, or a project without a Resolve binding → 409. No AI runtime is called (works with no runtime configured; no message is sent anywhere). |
| C15 | **Studio and conversation UI** (headless Chrome, FAKE Resolve, real clicks): select clips → prepare request → package shown → paste reply → review card (intent, operation, targets, linked items, expected effects, risks, required confirmations, advisory) → approve with the ripple confirmation → execute → verification shown; a stale proposal shows the changes and a refresh control; reject works; the conversation page lists the editing request and links to the studio. |
| C16 | **Regression.** Full suite passes in one run; failed runs kept with their output. |

## Live verification plan (run session 33 with founder approval; results below)
No Resolve script install or change, footage copy, live mutation or render happens without that approval. Pass/fail is fixed
here, before any run.
- **Setup:** Resolve 21.0.3.x with the already installed `cw_bridge_w3b.py` **v2.3.1 unchanged** (sha checked, no install).
  A fresh CW data dir and one fictional workspace; one new `CW-W3B-` project created through the bridge. The three synthetic
  exp 004 fixtures (F1/F3/F6) are copied into that workspace's bridge media folder (**copy needs approval**). Existing W3-A and
  W3-B projects, scripts, state and evidence are not touched (hash check before and after, as W3-B L1b). No render.
- **LC1** Request: the package revision equals the bridge's live snapshot revision; no file name, path or clip name in it.
- **LC2** Founder-written non-ripple removal → approve → execute: `executed`, verification passed; every other item unchanged.
- **LC3** Ripple removal with a V2 item after the range: approval refused without the digest; executed result verified (observed shift = confirmed prediction on every track).
- **LC4** Trim by replacement on an eligible item: disclosure digest required; added items equal the disclosed pieces.
- **LC5** One founder GUI edit in Resolve after a proposal: approve **and** execute refused as stale with the edit in the diff; refresh creates a new request; nothing changed in Resolve (revision unchanged by CW).
- **LC6** place → revert → place (same revision, new unique ids): the old proposal is refused; the re-placed item survives.
- **LC7** A CW-locked item: proposal invalid; direct removal refused.
- **LC8** Identical execute twice: one bridge journal entry; Resolve revision unchanged by the second call.
- **LC9** A request prepared from a project conversation appears in the studio with the same id.
- **Stop rules:** any unexpected mutation, any mutation of a non-`CW-W3B-` project, or any reconciliation flag not caused by
  a planned step stops the run; failed attempts are kept.
- **Founder action needed:** approve (a) copying the 3 synthetic fixtures, (b) live mutations in one new `CW-W3B-` project,
  (c) one GUI edit for LC5.

## Creative quality
Not assessed. No AI proposal quality is claimed by these criteria. Q1 remains unpassed.

## Results (session 31; FAKE Resolve; fixture-tested logic only)
**Status: Partial — fixture criteria C1–C16 pass; live LC1–LC9 not run (founder approval needed); creative quality not assessed.**

| ID | Result | Evidence |
|----|--------|----------|
| C1 | Pass | `test_c01_context_package` (fresh-read revision, all unique ids, founder colour edit visible, no file name/path/clip name/workspace name, sha reproducible), `test_c01_item_bound_in_process` (201 items refused, stub editing object) |
| C2 | Pass | `test_c02_scope` (empty, unknown id, bad ops, unconfirmed link partner → refused; nothing stored; no journal entry) |
| C3 | Pass | `test_c03_validation_and_advisory` (12 invalid replies each stored with its reason; CW lock, locked track incl. ripple-moved items; founder-written source; unsupported op and `operation: null` → advisory, approve/execute 409) |
| C4 | Pass | C3 and `test_c04_c08_c10_narrow_execution`: import and approval leave the bridge journal and revision unchanged; execute before approve → 409 |
| C5 | Pass | `test_c05_ripple_and_replacement_confirmations` (missing/wrong/extra digest refused; ineligible replacement refused with its digest; nothing sent) |
| C6 | Pass | `test_c06_stale_refusal_and_refresh` (GUI edit after proposal → stale with the field diff; after approval → execute stale; refresh → new request, old superseded and unusable) |
| C7 | Pass | `test_c07_changed_identities_cannot_mistarget` (same revision, new ids → refused; re-placed item survives) |
| C8 | Pass | `test_c04_c08_c10_narrow_execution` (op/args equal; founder colour edit preserved; only the group removed), `test_c08_unexpected_change_is_not_executed` (injected partial ripple → `verification_failed`) |
| C9 | Pass | `test_c09_failed_and_uncertain` (500 before mutation → failed; mutation fault → uncertain + W3-B gate blocks; lost answer → uncertain; no re-execution) |
| C10 | Pass | sequential replay (no bridge call) and `test_c10_concurrent_execute` (2 threads → 1 journal entry, 1 `edit_ops` row) |
| C11 | Pass | `test_c11_rejection` (rejected op listed in the next package; identical op re-imported → invalid) |
| C12 | Pass | `test_c12_locks_bind_direct_ops_too` (direct removal, ripple that would move it and replacement refused; history kept; delete refused by trigger) |
| C13 | Pass | `test_c13_workspace_isolation` (11 endpoints with workspace B → 404, no bridge mutation; proposal id from another project → 404) |
| C14 | Pass | `test_c14_conversation_uses_the_same_records` (same record, live status; no message sent; no-project and unbound → 409) |
| C15 | Pass | `tests/test_w3c_browser.py` (request → package → import → ripple approval refused until acknowledged → execute → verified; stale shown with the changed uid, refresh; reject; conversation request listed and linked). Screenshots `evidence/w3c/screenshots/` |
| C16 | Pass | Run 2: **285/285** (`evidence/w3c/test_run_2.txt`). Run 1 failed 284/285 and is kept (`test_run_1.txt`): `test_w1c` R5/R6 read a 507 reply with one `recv()` and got headers only; 5/5 isolated passes; harness fixed to read until the server closes. Not a W3-C code path. |

### Disclosed changes to earlier tests and behaviour
- Schema v11 (additive): migration tests in `test_w1_5`, `test_w1e`, `test_w2a` now expect version 11 and the four new tables.
- `test_w1_5` W7 route sweep: `assist/requests|proposals` segments use `xr_`/`xp_` ids (well formed, nonexistent; real records: C13). `import` now checks the record (404) before the body (400).
- `test_w1c` R5/R6: the recv loop above.
- W3-B behaviour change: a CW lock now also refuses direct removal, ripple moves and replacement of the locked item (C12). The W3-B tests pass unchanged.

### Limitations (recorded, not hidden)
- No AI was called; replies were written by tests. Whether any AI produces useful editing proposals is **not assessed** (Q1 unpassed).
- The package carries no picture or sound, clip names or file names: an AI cannot judge footage content from it.
- One operation per proposal; `place_clip`, `add_track`, overwrite, insert and transitions are advisory only.
- A CW lock follows a Resolve unique id; if Resolve issues new ids (revisit of a layout), the lock no longer matches the item and the studio shows the lock against a missing id.
- `place_clip` does not check CW locks (it never overwrites in the verified bridge).
- Verification sees only what the snapshot covers (no grades, effects, retime, audio levels, transitions).
- Review, approval and execution controls are in the Editing studio; the conversation prepares requests and shows status with a link.

## Corrective closeout (session 32; independent review of `4235090`; criteria C1–C16 unchanged)
Every finding was reproduced by a test before the fix (`tests/test_w3c_closeout.py`, 19 tests, run with `cw/` as committed in
`4235090`: 17 fail or error, `evidence/w3c_closeout/reproduction_before_fix.txt`; after the fixes 19/19, `after_fix.txt`).
Two tests first passed on the baseline for the wrong reason and were tightened before the fix, then re-run on the baseline:
`test_r3b` blocked on the pre-execution Resolve read instead of the submission (now a lock spy blocks the 2nd acquire), and
`test_r5b`'s synthetic item also changed `source_end` (now only `end` differs). `test_r5a`/`test_r5e` (correct results pass)
pass before and after.
Full regression: run 1 OK 303/303 (`test_run_1.txt`, before `test_r3d` and the r3b/r5b tightening, kept); run 2 **304/304**
(`test_run_2.txt`). Other milestones' evidence overwritten by the runs was restored.

| ID | Finding | Reproduced | Fix |
|----|---------|------------|-----|
| R1a | `revert_placement` removed items without the lock check (C12) | `test_r1a` 200 instead of 409 | `_unlocked()` on the placed items |
| R1b | Audit: `resend` of an unknown outcome RUNS the removal/replacement if it never arrived, without a lock check | `test_r1b` | lock check (incl. ripple-moved items, link groups) under the bridge lock before resending |
| R2 | Execution did not re-check rejections after approval (an identical proposal rejected later) | `test_r2` executed | `_authorise()` (locks, rejections, gates) before the state change and again under the bridge lock |
| R3 | Lock/authority checks ran before waiting for the bridge lock; a lock or rejection committed while queued was missed | `test_r3a` (direct op), `test_r3b` (proposal, lock), `test_r3d` (proposal, rejection) mutated; `test_r3c` a lock was taken during an in-flight mutation | checks re-run inside `_run` while holding the lock, right before recording/sending; `lock`, `reject`, `acknowledge` take the same lock (`mutation_guard`), so they are ordered before or after a mutation, never between check and send |
| R4 | A second execute call arriving between `approved→executing` and the `edit_ops` row reset the proposal to `approved`; the first caller then could not record its outcome | `test_r4a` (deterministic interleaving: the second call is made from inside the first one's submission) | per-process active-execution registry, entered BEFORE the state change; a non-owner never changes state (409 "in progress") |
| R4b | Audit: a stop between `executing` and sending left the proposal `executing` | `test_r4b` (no recovery) | `EditAssist.recover()` at startup, after W3-B's `recover_interrupted`: no op row → `approved` (nothing was sent); uncertain op → `uncertain` |
| R5 | Ripple verification checked only the start of shifted items; replacement verification only (track, start, end) | `test_r5b/c/d/f/g/h/i` passed bad results | expected-state verification: every surviving item equals its earlier reading in every observed field, except start/end shifted by the confirmed amount and link positions recomputed reciprocally; new pieces must match source range, source end offset, asset, carried attributes (bridge `COPIED_PROPS`, colour, enabled), empty markers and reciprocal links. A verifier exception is a failed verification |
| R6 | Audit: after `verification_failed`, further assisted edits could be approved and executed | `test_r6` | schema **v12** `acknowledged_at`; unacknowledged failure blocks approve/execute of assisted edits on that binding; *acknowledge* records the founder's review once; the failed record is never rewritten |

Audit with no defect found: `place_clip` cannot touch a locked item (bridge refuses overlap, `check_free`); `add_track`,
`import_assets`, `build_timeline`, `render` and reconciliation do not change existing items; same-revision identity changes
are refused at approve and execute (C7) and resend/preflight read the latest uid map (W3-B v10).
Not changed: direct W3-B ops are not blocked by an unacknowledged assisted-edit verification failure (founder actions on the
timeline shown); locking now waits for the bridge (`Busy` during a render).

Disclosed earlier-test changes: migration version 11 → 12 (`test_w1_5`, `test_w1e`, `test_w2a`); `test_w3c` C8 asserts the
new problem wording ("moved differently", was "did not happen"); the verdict `verification_failed` is unchanged.

### Live plan review (LC1–LC9 unchanged; evidence and preservation made explicit)
- **Evidence per step:** full before/after snapshots, the proposal record, the `edit_ops` row and the bridge journal entry;
  LC2–LC4 also the per-item expected-vs-observed table from `verify()`; LC3 the predicted and observed shifts; LC4 the
  reciprocal link identities of the new pieces.
- **Expected new records** (allowed): one new `CW-W3B-` project in the bridge registry, its assets, new journal entries whose
  request ids appear in the new CW data dir, new `state/pre/<request>.json` files.
- **Must be unchanged** (byte/hash check before and after): every existing registry project and asset entry, every existing
  journal entry, existing `state/pre` files, the W3-A/W3-B run folders and CW data dirs, the installed scripts (sha), and the
  Resolve project list apart from the one new project. Existing projects are not opened (opening is itself a change).
- Approvals needed are unchanged (fixture copy, live mutations in one new project, one GUI edit).

## Live verification (session 33; founder-approved; Resolve 21.0.3.7, installed bridge v2.3.1 unchanged)
**Status: LC1–LC9 pass in one attempt each; preservation check passes.** Run `experiments/010-edit-assist-live/out/run-20261209-001405/`
(`results.json` holds the before/after bridge snapshots, the proposal records with their `op` rows and `verification`, and the
new journal entries per step; `calls.jsonl` every CW call; `state.json` the preservation hashes and resource observations).
Driver `run_live.py`, judges `checks.py` (wrong-outcome tests `tests/test_w3c_live_checks.py`), FAKE dry run `dry_run.py`
(not evidence). The driver checked the installed `cw_bridge_w3b.py` against the committed v2.3.1 by sha before acting.
Proposals were founder-written test text or a manual-bridge reply declared as test fixture text: **no AI was used**.

| ID | Result | Observed |
|----|--------|----------|
| LC1 | Pass | package revision = the bridge's live snapshot revision; no fixture file name, `.mp4`, media path or clip name in the package |
| LC2 | Pass | founder-written non-ripple removal of the third link group: executed, verification passed, exactly one journal entry (the proposal's request id); every other item equal in every field |
| LC3 | Pass | ripple removal: approval refused (409) without the digest, proposal stayed `proposed`; with it executed and verified; observed = prediction on V1, A1 and V2 (V2 160→110) |
| LC4 | Pass | trim by replacement 0–50 → 5–45: disclosure required (409 first); new V1/A1 pieces equal the disclosed piece (span, source start), reciprocal links `V1@5`↔`A1@5`; rest unchanged |
| LC5 | Pass | founder GUI edit (V2 clip colour → Orange) after two proposals: approve and execute both refused as stale, diff `clip_color: "" → "Orange"` on that item; no journal entry; live revision unchanged by CW; refresh → new request at the new revision; statuses superseded / stale |
| LC6 | Pass | place → approve → revert → place: same revision, new unique ids; execute refused ("no longer the item"), nothing sent; re-placed item present |
| LC7 | Pass | proposal imported after a CW lock → `invalid` (locked); direct removal → 409 `locked`; no journal entry |
| LC8 | Pass | second execute of LC2's proposal → `replayed`, journal and live revision unchanged |
| LC9 | Pass | conversation request has the conversation id and is listed by the studio page (headless Chrome DOM `data-request`, `screenshots/LC9_studio.png`) |
| Preservation | Pass | every existing registry project/asset and journal entry, `state/pre`, media, staging and cancel file, Scripts-folder file, exp 008/009 `out/` file and `~/Movies/CW-W3A` file hash-equal before/after; new entries only the new project `CW-W3B-w3c`, its 3 assets, 11 journal entries (all request ids in the new CW data dir: bind + 10 ops), their `state/pre` files and the 3 fixture copies; fixture sources and copies hash-equal |

Full regression after the run: **309/309** in one run (`evidence/w3c_live/test_run_1.txt`); no CW test server left running.

**Disclosures.**
- The bridge's `create_project` saves the open project before switching away. Resolve had `CW-W3B-live`, the W3-B project, open, so it was saved without changes. No step modified it, and its registry entry is hash-equal.
- The Resolve project list itself was not read. Bridge v2.3.1 has no read-only list op, and adding one would be a bridge change. New-project evidence comes from the registry only.
- The live run needed no correction. The driver's preservation rule (allowing the bind request id in the journal) was fixed during the FAKE dry run, before the live run.

**Resource observations** (one `top` interval sample per point, no monitoring; `state.json` `resources`):
- Resolve used 6.8–8.3 % CPU and about 1.6–1.8 GB, both idle and between steps.
- The bridge `fuscript` used 0.0 % CPU and about 23 MB.
- The CW server used 0.2–0.3 % CPU and about 40 MB.
- Load average was 1.2–2.0.
- No thermal claim is made.
- **Found:** six orphaned CW test servers (`python -m cw --data-dir …/cw-w1c-*`, `…/cw-w1f-*`, PIDs 25058, 34281, 34284, 34287, 34290, 49058; parent pid 1), started 6–7 December by earlier interrupted test runs, not this session. Each uses about 10 MB and 0–1 % CPU.
  - They were not stopped, under the rule on processes not started here.
  - A fresh run of `test_w1c` and `test_w1f` left no new process behind.

**Orphan maintenance (session 34, founder-approved, graceful only; `evidence/w4a/orphan_cleanup.txt`).** Each PID was
re-checked against the recorded identity (`python -m cw --data-dir …/cw-w1c-*|cw-w1f-*`, parent pid 1, started 6–7 Dec,
the data directory's `server.json` naming the same pid, 127.0.0.1 listener). 34281, 34284, 34287, 34290 and 49058 matched
and exited on SIGTERM. **25058 was skipped:** its parent is 25056 (a live `demo.py` from another session's scratchpad),
not pid 1 as recorded, so its identity is uncertain. Nothing else was signalled.
