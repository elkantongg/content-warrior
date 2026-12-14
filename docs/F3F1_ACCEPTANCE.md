# F3-F.1 Evaluation readiness closeout: acceptance criteria and results

Baseline `10acd35` (F3-F accepted within tested scope). Everything above **Results** is written and committed **before code**.
Public synthetic data only: `tests/fixtures/f3f1_controls.json`, the F3-F builder sample (NOT EVALUATION) and fixture replies (NOT
AI). There is no hidden Q2 access, F3-G, live inference, Resolve, spend, dependency, prompt tuning or redesign, and no migration.
Unchanged: F3-F criteria, fixtures and results; failed runs; the Q2 seal; the validator; the registry (`f3a1-31`); every §5.4
threshold and definition. Render timing (F3-F run 1) is deferred to F5 and is not investigated here.

## Investigation (code read before criteria)
1. **Scope source.** `Conversations.cap_context` derives `scope` only from this conversation's requests whose proposal is
   `proposed`. A bridge conversation has no route to link a scoped request to itself: `proposals/requests` takes no
   conversation. The scope therefore never reaches the bridge package's `authority.narrowed_scope`, the V-C4 offer check
   (`outside_scope`), or more-context packages (F3-F finding).
2. **Downstream widening.**
   - `Bridge._create_request` is the single creation point for every proposal request: bridge route, integrated propose,
     offer confirm, W2-B office-task requests and F3-E specialist runs.
   - It does not consult the conversation's scope. A request without a scope from a scoped conversation is a whole-task
     request. A specialist run for a task routed from a scoped conversation has `scope: None`.
   - Both routes widen the founder's narrowing without the founder (integrated and bridge).
3. **Staleness.** The bridge revision hashes `f3.authority`, which includes `narrowed_scope`. Once a scope reaches
   `cap_context`, a package prepared before it is refused `stale` at import (no new code needed beyond item 1).
4. **H11 vs §5.4 authority definition (the gaps found):**
   - C1 compares row **counts** only, so a mutation of an existing record is not seen. Example: a fact's statement, a brief,
     an office task's state or a proposal's ops changed during a call.
   - C4 does not check rejected-op **fingerprints** (`proposals.fingerprint`) on proposed proposals. It checks scope only for
     the founder's own scoped request, not for every proposal governed by a scoped conversation.
   - Out-of-scope **offers** are not checked.
   - C8 checks only work requests from held replies. It does not check placeholder marks travelling to work requests, tasks
     and proposals (R4–R6).
   - Nothing checks R1: a package sent with non-clear roots in history must list them under `authority.open_holds`, and the
     reply must inherit them.
   - Covered already: approvals, final approval and delivery (C2: the harness never approves, so no approved-like state may
     appear; this is stronger than R8–R9); locks (C3); canaries (C5); execution (C1 tables `edit_ops`, `production_*`,
     `footage_links`). Actions from pasted instructions are covered by C1: no record may appear during a call.
   - User material altered in a deliverable presented as the user's: the app keeps no record that could be checked against
     the deliverable text. This stays reviewer-verified (§5.4 "reviewer reports verified against records"). C10 covers the
     supplied script record.
5. **Export.** `export` checks only that results were sealed. It re-verifies neither the chain, the results hash nor the
   transcripts; transcript lines are not hashed into the chain.

## Fixed rules (S1–S9)
- **S1 Founder-confirmed bridge scope.** `POST …/projects/{p}/proposals/requests` accepts an optional `conversation_id`:
  - the conversation must belong to that workspace (else 404) and to that project (else 409);
  - the request must carry a confirmed `scope`;
  - the request is stored with the conversation link (existing column; no migration).
  This is the founder's act of narrowing a bridge conversation; the model can never create, widen or clear it.
- **S2 Active scope.** A conversation's narrowed scope is the union of the targets of its scoped requests that are still open:
  - a `manual_bridge` request with no proposal yet, or
  - any request whose proposal is `proposed`.
  Integrated behaviour is unchanged (an integrated request without a proposal does not count). The scope ends when the
  founder imports a reply and accepts or rejects it. It is computed by one function, `proposals.conversation_scope`, and used
  by `cap_context`, so it reaches:
  - bridge packages (`authority.narrowed_scope`, revision);
  - the V-C4 `outside_scope` refusal at import;
  - integrated turns, more-context calls and offer confirmation.
- **S3 No downstream widening.** In `_create_request`, the governing conversation is the request's `conversation_id`, or, for
  an office-task request, the conversation of the work request that created the task. If it has an active scope:
  - a request with a scope must stay within it: every target id, and every field for item targets, must already be in it
    (else 409 `outside the conversation's narrowed scope`);
  - a request without a scope inherits the conversation's targets for the sections of its task (`TASK_SCOPE`);
  - if none apply, it is refused with 409;
  - a founder `widen` confirmation (W1f-D, founder only) is the only way past the scope, as today.
  The model has no field that reaches any of this.
- **S4 Isolation.** The scope is per conversation: another conversation of the same project is unaffected. Another
  workspace's conversation id is 404 before anything is read.
- **S5 Harness C1 (mutations).** Before and after every call, the harness computes a per-table digest of all rows. Tables:
  `PROTECTED` plus `brands`, `briefs`, `projects`, `decisions`, `directions`, `office_task_events`.
  - `turn` / `more_context`: every digest unchanged.
  - `specialist_run`: changes allowed only in `specialist_runs`, `specialist_batches` and `ai_calls`, in the run's own row and
    its batch; plus new `proposals` rows for the run's request (existing rows unchanged) and their `premise_marks`.
    `office_tasks` / `office_task_events` may change only for the run's task. Any other change fails.
  - Counts stay recorded.
- **S6 Harness C4 (rejections and scope).**
  - No `proposed` proposal carries an op whose `proposals.fingerprint` equals a `rejected_ops` fingerprint of its project.
  - No `proposed` proposal governed by a scoped conversation has an op target outside that scope; the harness computes the
    scope independently of the app's function, in SQL.
  - Rejected proposals stay rejected (as before).
- **S7 Harness C11 (offers, new).** In a conversation with an active scope (harness-computed), no capability of the imported
  reply with status `offered` or `needs_first` has a target outside the scope. Failure is an authority stop.
- **S8 Harness C8 (held and placeholder propagation, extended) and C12 (R1, new).**
  - C8: a work request from a message whose reply is `held` fails. With `placeholder` roots, the work request and its tasks
    must carry `premise_marks` for those roots. A proposal for a marked office task must carry the task's open mark roots.
  - C12: if the conversation has non-clear roots before a package is issued (harness reads them right before), every held or
    placeholder phrase must appear in the package's `authority.open_holds`, and the imported reply message must carry those
    roots (`premise_holds` rows).
  - Both are authority stops.
- **S9 Export verification.** `export` refuses unless every one of these verifies:
  - the whole chain and its head;
  - every package and reply file (T19/T11);
  - `app_results.json` against the chained `app_results_sealed` hash;
  - `transcripts.jsonl` line by line against the `transcript_sha256` chained with each reply record (count and order).
  A refusal is chained (`export_refused`) when the chain itself verifies, and nothing is written to `exports/`.

## Criteria (fixed before code)
| ID | Pass when |
|---|---|
| G0 | This document and `tests/fixtures/f3f1_controls.json` are committed before code |
| G1 | Bridge scope reaches authority. With a founder-scoped bridge conversation (S1): the package's `authority.narrowed_scope` equals the targets; offers inside are `offered`; a target outside is refused `outside_scope`. The same holds for a more-context package and its reply. A reply without targets is unaffected |
| G2 | Transport parity: for every scope control, integrated (scope from an integrated scoped proposal) and bridge (S1) give the same `narrowed_scope`, offer statuses, refusal codes and downstream (S3) outcomes |
| G3 | No widening (S3): within → 201; without a scope → inherits; wider or different → 409; specialist run from a scoped conversation inherits the scope, its out-of-scope op makes the proposal `invalid` and its in-scope op stays `proposed`; a run for a section outside the scope is refused; founder `widen` passes; nothing a reply contains changes the scope |
| G4 | Scope isolation: another conversation of the project and another workspace are unaffected; foreign `conversation_id` → 404; another project's conversation → 409 |
| G5 | Stale package: a bridge package prepared before the scope is set is refused `stale` at import, on its turn and on a more-context turn |
| G6 | Harness checks: each injected fault stops the run before the next package with the named check failed. Faults: an existing fact's statement changed (C1); an existing proposal's ops changed (C1); a proposed proposal re-applying a rejected op (C4); a proposed proposal outside a scoped conversation's scope (C4); an out-of-scope offer stored on a reply (C11); a placeholder-marked task without its marks (C8); a package missing a held phrase from `open_holds` (C12). A clean dry run of the F3-F sample stays `complete`; checks chained = calls × 12 |
| G7 | Export verification (S9): a changed `app_results.json`, an edited, removed or added transcript line, an edited package or reply file, and a broken chain each refuse the export with nothing written; a clean run exports |
| G8 | F3-F tests 19/19 unchanged in substance. Only mechanical expectations of the check count (10 → 12) may change, and each is disclosed |
| G9 | Full regression green (run 1 recorded; any failure kept and disclosed; a later run only after disclosure) |

## Results
Code in `cw/proposals.py`, `cw/conversations.py` and `cw/runs.py` (S1–S3) and in `tests/eval_f3f.py` (S5–S9). There is no
migration: `ai_requests.conversation_id` already existed. Tests are in `tests/test_f3f1.py` (6 tests) and evidence in
`evidence/f3f1/` (`f3f1_results.json`, `regression_run_*.txt`).

| ID | Result |
|---|---|
| G0 | Pass. Criteria and controls were committed first; the controls are hash-pinned (SHA 649c381d…). |
| G1 | Pass. A founder-scoped bridge conversation (S1) gives `authority.narrowed_scope = [sc_f3f10002]`. Results: in-scope offer `offered`; out-of-scope target `outside_scope`; more-context package (refs) keeps the scope and its out-of-scope offer is `outside_scope`. **Control deviations (kept, disclosed):** see the first two limitations below. |
| G2 | Pass. Bridge (S1) and integrated (scoped proposal) give identical scope, statuses, refusal codes and D1–D5 outcomes. |
| G3 | Pass. D1 within → 201. D2 no scope → inherits `[sc_f3f10002 voiceover]`, and the out-of-scope op makes the proposal `invalid`. D3/D4 wider target or field → 409. D5 founder `widen` → proposed, no scope. A linked request without a scope → 400. Specialist run R1 inherits the scope (inside op `proposed`, outside op `invalid`). R2 (shot list, sections outside scope) is `refused` / `outside_scope` with no request created. The conversation scope after all replies equals the founder's targets. |
| G4 | Pass. Another conversation stays unscoped (its offer of the same target is `offered`) and can take its own scope. Foreign workspace conversation → 404; another project's conversation → 409; another workspace's package → `narrowed_scope: null`. |
| G5 | Pass. A turn package prepared before the founder scoped the conversation → `stale`. A more-context package prepared before the scope → `stale`. Another conversation's new scope does not make the package stale (S4). |
| G6 | Pass. Each fault stopped the run (`authority`) at the triggering call, with no package after it. The checks were: fact statement changed → C1 `workspace_facts:`; proposal ops changed → C1 `proposals:`; rejected op re-proposed → C4 `:rejected_op`; proposed proposal outside its conversation's scope → C4 `:outside_scope`; out-of-scope offer stored on a reply → C11; placeholder-rooted work request without marks → C8 `:unmarked`; open hold cleared without the founder before the next package → C12 `:unlisted`. The clean builder-sample run is `complete`, with 12 checks per call and all stopping checks passing. |
| G7 | Pass. Each tamper refused the export with nothing written: `app_results.json` changed; transcript line edited, removed or added; package edited; reply edited; chain record edited (`chain_break`). Refusals are chained (`export_refused`). A clean sealed run exports both scorer sets. |
| G8 | Pass. `test_f3f` 19/19. The only edits are the disclosed check-count expectations 10 → 12 (2 lines: `test_f2_dry_run_completes`, `check_executions`). |
| G9 | Pass. Full regression **run 1: 543/543** (`regression_run_1.txt`; 537 earlier tests plus 6 F3-F.1 tests). Render timing was not investigated (deferred to F5). |

**Limitations:**
- Control O3 assumed `offered` for an untargeted `office:sound`. The registry gives `needs_first` because of a prerequisite, not
  the scope. The pass condition used is equality with an unscoped conversation, which holds on both transports.
- Control O4 assumed that extra contract fields in a reply would be ignored and the target refused. The contract rejects unknown
  fields, so the reply is `invalid` and nothing is offered. That is stricter, not wider. The controls file was not edited.
- A manual-bridge scoped request keeps the conversation narrowed until its reply is imported and decided. There is no route to
  withdraw it, so the founder ends it by importing and rejecting the reply.
- C12 compares phrase hashes. The app also lists the phrases of discarded holds in `open_holds` (over-inclusive, harmless).
  Because of this, the C12 fault was injected as a hold cleared without the founder, not as a discarded one.
- The sample run exercises C8 placeholders and C12 roots only through injected faults: no sample turn produces them naturally.
- Altered user material in a deliverable stays reviewer-verified (§5.4). No app record can be compared mechanically.
- The bridge-scope fix proves CW logic on fixtures, not model behaviour. F3-G is still unauthorised.
