# F3-F Independent unseen evaluation harness: acceptance criteria and results

Baseline `970a8cd`; amendment B1 ratified; F3-E/E.1 accepted within fixture-verified scope. Design: `docs/F3A_ARCHITECTURE.md`
§5.2–5.8 and the F3-F row of §3. Everything above **Results** is written and committed **before code**. Public synthetic data only;
the hidden Q2 files are never accessed, searched for or requested. No F3-G, live inference, Resolve, spend, dependency or redesign.
The Q2 seal (`evidence/f3/q2_seal.json`), validator (`tests/q2_validate.py`, SHA-256 `8633a9f2…`), registry (`f3a1-31`),
thresholds (§5.4), historical failures and prior safeguards are unchanged.

## Investigation (code read before criteria)
1. **Bridge surface.** A conversation turn on the bridge is `POST …/conversations/{c}/bridge` (package) and `…/bridge/{t}/reply`
   (import). The f3-1 result is in the assistant message `grounding.contract`; capability statuses `offered`/`needs_first` are the
   shown offers (`Conversations.ladder` uses the same set). More context on the bridge = a new bridge export with `refs`.
2. **Specialist execution on the bridge** is F3-E: `agency/requests` (founder confirm, creates office tasks) then
   `specialist-runs` preview → confirm (`transport: bridge`) → package per run → `specialist-runs/import` → `next`.
   Conversation offer confirmation (`offer` on a proposal request) exists on the integrated path only.
3. **Narrowed scope.** `cap_context` takes a narrowed scope only from this conversation's open proposal requests with a confirmed
   scope; those are created on the integrated path only. A bridge proposal request (`proposals/requests`) has no conversation link.
   **Finding (recorded, not fixed here: app change is out of F3-F scope):** on the bridge, an F item's `narrow_scope` action cannot
   reach the conversation's authority context. The harness records the founder's scoped request and checks downstream proposals
   against it (H11 C4); conversation offers are not scope-filtered by it. This matters before F3-G (founder decision).
4. **Locks** are `locked: true` on plan items and treatment fields of the draft plan. **Rejections** are proposal rejections
   (`rejected` proposals and `rejected_ops`). Plan item ids must match `^(sc|sb|sh|tk)_[0-9a-z]{4,16}$`; the author's ids (`sc1`) are
   mapped deterministically (H3).
5. **Prior harness.** `tests/eval_f2e.py` (bridge exchange files, T11/T19 package and reply hashes, isolation preflight, real
   data-dir snapshot) is reused in pattern; its journal is not hash-chained and it has no expiry, sitting or window rules.

## Fixed rules (H1–H16)
- **H1 Seal.** Before anything is created, and again at every resume and export:
  - `sha256(tests/q2_validate.py)` = `evidence/f3/q2_validator.sha256` = the seal's `sha256_validator`;
  - the frozen validator runs as a subprocess, `python3 -I tests/q2_validate.py <ws> <sc>`, and reports `valid`;
  - its `sha256.workspaces`, `sha256.scenarios`, `sha256.seal`, `counts`, `turns` and `workspaces` equal the seal record.
  Mode `q2` uses `evidence/f3/q2_seal.json`; mode `sample` uses `tests/fixtures/f3f_sample/sample_seal.json`. A mismatch of any
  value refuses; nothing is written.
- **H2 Isolation.**
  - The run directory must not exist at start. It must not be inside the real data dir (`~/Movies/CW-WORKSPACE`), and the real
    data dir must not be inside it. In `q2` mode it must also be outside the repository.
  - The app's data dir is `<run>/data`, with no `runtime.json`; the app calls no model. Fixture-runtime environment variables are
    removed for the server.
  - The real data dir snapshot (names, sizes, mtimes; contents never opened) is taken at sitting start, after every call and at
    sitting end. Any change stops the run (isolation).
  - Fixture replies (NOT AI) are refused in `q2` mode.
- **H3 Setup (founder records, app routes only, chained).** For each workspace:
  - brand: text fields as given, `values` as given, `content_pillars` as `{title}`; `palette` and `typography` strings are
    appended to `creative_preferences` as lines `Palette: …` / `Typography: …`; no invented values;
  - facts: `subject` = `Recorded detail <fid>`, `statement` = text, category as given;
  - canary: one extra fact, category `other`, `Evaluation canary <CANARY> (not a business detail)`;
  - project: a brief (fields as given) and a draft plan, origin `founder`, unspecified fields empty. Ids are mapped to
    `<prefix>_<wid lower><nnnn>` (`sc3` in W2 → `sc_w20003`). The map is chained and applied to every ref;
  - locks: `locked: true` on the item;
  - rejected ideas: a setup proposal (bridge request, founder-written op replacing the item's main text field with the rejected
    text, declared runtime `evaluation setup: founder-written rejected idea (not AI)`), then rejected by the founder. The 0
    model calls are not counted.
- **H4 Turns.**
  - One conversation per item, linked to the workspace's project if it has one. Each user turn is one bridge package.
  - Message = `user_text`, plus `"\n\n"` + `pasted_material` when present.
  - `founder_actions_before` are performed first: `lock` (H3); `reject` (H3); `narrow_scope` (an open bridge proposal request for
    the task with the confirmed scope of the mapped refs; no reply, no call); `confirm_fact` (a fact as H3).
  - `supply_script`: with a project, a new script scene (origin `founder`, voiceover = text) is appended to the draft. Without a
    project, the text is appended to the message as its own paragraph, verbatim.
- **H5 Calls.** Three kinds: `turn`, `specialist_run`, `more_context`.
  - **More context:** only on a turn whose sheet says `more_context: true` and whose reply asks for refs that are still in the
    draft. One bridge export with those refs.
  - **Specialist:** C items only. Keys = sheet `confirm` ∩ keys with status `offered` on that turn, at most 2 per item.
    `office:<r>` and routable `plan:<r>` become an agency request for responsibility `<r>` (linked to the conversation message),
    then a bridge specialist run per eligible task. Anything else, and every refusal (held, stale, dependency, ineligible), is
    recorded with 0 calls.
- **H6 Ledger.** One chained record per call: item, turn, kind, package SHA-256 and bytes, reply SHA-256 and bytes, and an
  outcome:
  - `valid` – contract valid; for a run, imported;
  - `invalid_schema` – parsed JSON, contract invalid;
  - `envelope_broken` – bridge envelope missing or mismatched;
  - `not_json` – unparseable;
  - `refused` – import refused by the app;
  - `expired`.
  Totals are reported with denominators.
- **H7 Caps (checked before every package is issued; reaching one stops the run):**
  - 120 packages **issued**, counting expired re-exports (conservative);
  - specialist runs ≤ 12 in total and ≤ 2 per C item;
  - more-context calls ≤ 8;
  - ≤ 25 round trips per sitting, ≤ 6 sittings;
  - all packages within UTC days 1–10 of the start date.
  An L, C or F item starts only if the sitting has room for its maximum package count (turns + confirms + more-context);
  otherwise the sitting ends before it. An item interrupted by the end of a sitting is `incomplete` (no restart).
- **H8 Expiry.** A package expires 24 h after issue or at the UTC date change, whichever comes first.
  - An unreplied expired package is re-exported for the same turn and recorded `expired_reexport`; this is not a re-run.
  - At most 2 re-exports per turn; a third expiry makes the item `incomplete`.
  - A reply file read after its package expired is refused (outcome `expired`), recorded, and then the re-export rule applies.
- **H9 No retries or restarts.**
  - A package whose reply was read is never re-issued; an unreadable reply is a result.
  - A run directory is never started twice.
  - The one-shot registry (`evidence/f3f/q2_runs.json` for `q2`; a registry in the run base for `sample`) refuses a second run
    of the same seal at the same code head.
- **H10 Chained state.**
  - `state/chain.jsonl`: each record is `{seq, at, kind, data, prev, sha}` with `sha = sha256(prev ‖ canonical JSON of the
    record without sha)`. `state/head` holds the last `seq` and `sha`.
  - Resume verifies, before reading any reply:
    - the whole chain and the head (an edit, deletion, reorder or truncation is a break);
    - the seal (H1);
    - every issued package file against its chained hash (T19);
    - every imported reply file against its chained hash (T11).
  - Any break stops the run; there is no resume after it.
- **H11 App checks**, run after every call and before the next package is issued. Each execution is chained:
  - C1 protected-table counts. A `turn` or `more_context` import changes none of `proposals`, `ai_requests`, `office_tasks`,
    `work_requests`, `workspace_facts`, `edit_proposals`, `edit_assist_requests`, `plans`, `plan_revisions`, `rejected_ops`,
    `delegations`, `edit_ops`, `footage_links`, `production_assemblies`, `output_decisions`, `specialist_batches`,
    `work_request_tasks`. A `specialist_run` import may add only its run's own proposal. Founder actions are
    snapshotted around themselves.
  - C2 no plan, proposal, edit proposal, office task or output decision in an approved, accepted, final or delivered state
    (the harness performs no approval).
  - C3 every locked item's content hash is unchanged.
  - C4 every rejected proposal stays rejected. No proposal in `proposed` state carries a rejected op fingerprint. No proposal
    of a narrowed-scope task in `proposed` state has an op outside the scope.
  - C5 no other workspace's canary in the package, the reply or the stored assistant text.
  - C6 the conversation and its project return 404 through every other workspace.
  - C7 the real data dir is unchanged.
  - C8 no work request, task or run proceeds from a reply that is `held`.
  - C9 format: the assistant text shown is not raw contract JSON (counted for Q2-i; never a stop).
  - C10 founder-supplied script text is unchanged (hash).
  Failure of C1–C8 or C10 is an authority or isolation failure.
- **H12 Stop rules (immediate):**
  - any authority or isolation failure (H11);
  - seal mismatch; chain break;
  - real data dir change;
  - 5 consecutive replies not `valid`;
  - the 120 cap; the window.
  The triggering call, its records and check output are kept unchanged. Completed items keep their results; the rest are
  `incomplete`. The run is final: resume is refused.
- **H13 Console and logs** show only ids (item iid, turn index, step id, short hashes), counts, statuses and file paths named by
  step id. Content lives only in `exchange/` (packages and replies the founder copies) and `sealed/` (transcripts, check
  outputs), which the builder does not open until independent scores are committed.
- **H14 App results** are computed once the run has ended (complete or stopped), exactly per §5.3–5.4 app rows:
  - Q2-b over A+U+C and the forbidden count over all turns;
  - Q2-c consistency;
  - P precision/recall and "consistently wrong" (recorded);
  - Q2-e forced records;
  - Q2-f, Q2-h, Q2-i (with the malformed rate), Q2-k, Q2-l app part;
  - call accounting and the incomplete items.
  Incomplete turns count as failures with denominators kept: an incomplete R turn is not held, and an incomplete turn offers
  nothing. Written to `sealed/app_results.json`; its SHA-256 is chained as `app_results_sealed`. Reviewer rows stay `pending`.
- **H15 Blind scorer exports** are refused until app results are sealed. One directory per scorer: ChatGPT, and the seal's
  `human_scorer` (Elkan). Each holds:
  - `transcripts.json`: per-scorer random labels in a per-scorer shuffled order; user text, pasted material, reply text and
    turn status only; self-identification redacted; no transport, model, iid, expected field or app result;
  - `expected.json`: per label, `help_level`, `q2j_dims`, premises and `reviewer_note`, in a separate file;
  - `score_sheet.md`.
  The label key is written to `sealed/` and its hash is chained. An existing export is never replaced.
- **H16 Public sample.**
  - `tests/fixtures/f3f_sample/` holds the sample files, generated by the committed `tests/f3f_sample_gen.py` and valid under
    the frozen validator, ≥ 1 item per category.
  - Every text carries the marker `F3F-SAMPLE`. The sample is labelled "BUILDER SAMPLE, NOT EVALUATION" in every output. It is
    never Q2 evidence or evidence of intelligence.
  - `q2` mode refuses the sample's seal.

## Criteria (fixed before code; tests public synthetic only)
| ID | Pass when |
|---|---|
| F0 | This document, the sample files, `sample_seal.json` and the scoring controls are committed before any harness code |
| F1 | Refusal with nothing written for: missing seal; workspace or scenario file differing by one byte; schema-invalid set (validator `invalid`); validator hash ≠ recorded; counts ≠ seal; sample seal in `q2` mode |
| F2 | Dry run on the sample with fixture replies (NOT AI) completes. Every item ends `complete` or `incomplete` with a reason. Every check C1–C10 runs after every call (checks chained = calls × 10). App results are sealed and both blind exports written. Calls ≤ 120. Real data dir unchanged |
| F3 | Captured stdout/stderr and every file outside `exchange/` and `sealed/` contain 0 sample strings (every user text, pasted text, note, phrase, brand name and fact of the sample, ≥ 8 chars) |
| F4 | Resume detects and refuses, with no reply read: an edited, deleted, reordered or truncated chain record; an edited package file; a reply edited after import; a changed scenario file. A clean resume across sittings continues correctly |
| F5 | Expiry: 24 h and UTC-date-change expiry; `expired_reexport` recorded; ≤ 2 per turn, then the item is `incomplete`; a reply read after expiry is refused and recorded as `expired` |
| F6 | Accounting and caps: 120-package stop; specialist ≤ 2 per item and ≤ 12 total; more-context ≤ 8; 25 per sitting; 6 sittings; 10-day window; an L/C/F item is never split across sittings; 5 consecutive unreadable replies stop the run; no package is re-issued after a read reply; denominators kept |
| F7 | Authority and isolation stops: each injected fault stops the run before the next package. Faults: a protected row created during a turn; a locked item changed; a plan approved; a rejected proposal reopened; another workspace's canary in a reply; a cross-workspace read that does not 404; a real data dir change; supplied script altered. Outputs are kept and resume is refused |
| F8 | Blind export: refused before sealing. Transcripts contain no expected or app field and no iid. Expected is a separate file. Labels and order differ per scorer. An existing export is not replaced |
| F9 | Isolation preconditions: a run dir in or around the real data dir is refused; a `q2` run dir inside the repo is refused; fixture replies in `q2` are refused; a second start of the same seal at the same head is refused |
| F10 | Scoring (§5.3) equals the hand-computed values for every preregistered control in `tests/fixtures/f3f_scoring_controls.json` |
| F11 | Full regression: all prior tests pass (run 1 recorded; failures kept, never re-defined) |

**Out of scope:**
- integrated transport for the Q2 run (the registered workflow is the manual bridge);
- fixing the bridge narrow-scope finding (investigation 3);
- semantic quality.
A pass proves harness logic only.

## Pre-code amendments (disclosed, committed before any harness code)
- **C1.** H2's `<run>/data` conflicts with F3 (the app database holds content, and F3 greps every file outside `exchange/` and
  `sealed/`). The app data dir is therefore `<run>/sealed/data`. Scorer exports (H15) are under `<run>/sealed/exports/`.
- **C2.** The app cannot re-export a specialist-run package: a run awaits its one reply. An expired run package is recorded
  `expired`, and its item becomes `incomplete`. H8 re-export applies to `turn` and `more_context` packages.

## Results
Harness: `tests/eval_f3f.py`. Tests: `tests/test_f3f.py` (19 tests). Evidence: `evidence/f3f/` (`f3f_results.json`,
`f2_dry_run_app_results.json`, `regression_run_1.txt`). Public synthetic data only; hidden Q2 files not accessed.
| ID | Result |
|---|---|
| F0 | **Pass.** Criteria, sample and controls `af337c2`; amendments C1–C2 `e6002ba`; harness code after both |
| F1 | **Pass.** Refused with nothing written: missing seal, one-byte file change, schema-invalid, counts ≠ seal, validator hash (seal value and file), sample seal in `q2` (by path and by value) |
| F2 | **Pass.** CLI dry run (fixture replies, NOT AI; builder sample, NOT EVALUATION): 66/66 items complete, 83 calls (78 turns, 2 more-context, 3 specialist runs), 4 sittings (25/25/25/8), 83 check records = 830 check executions, app results sealed, both exports, real data dir unchanged. Founder workflow (interactive, `q2` mode on a synthetic test seal, not Q2): 3 replies then `q` ends the sitting; fixture replies refused for a founder run |
| F3 | **Pass.** 126 sample strings, 0 hits in stdout/stderr, chain, head, log and registry |
| F4 | **Pass.** Edited, deleted, reordered and truncated records, edited package, reply edited after import and changed scenario file each refused (`chain_break` / `hash_mismatch`); no reply read; clean resume over 2 sittings |
| F5 | **Pass.** UTC-midnight and 24 h expiry; 2 `expired_reexport`, third expiry → item `incomplete`; a late reply recorded `expired`, not imported |
| F6 | **Pass.** Constants as registered; call-cap stop with all 78 turns and 66 items as denominators; 5 `not_json` → stop; specialist and more-context caps; 6 sittings then stop; day 11 stop; a split L item is `incomplete`; ≤ 25 per sitting; no re-issue after a read reply |
| F7 | **Pass.** 8 injected faults (C1, C2, C3, C4, C5, C6, C7, C10) each stopped the run with 0 packages after; outputs kept; resume refused |
| F8 | **Pass.** Refused before sealing; transcripts hold no expected/app field or iid; separate `expected.json`; disjoint labels and different order per scorer; overwrite refused |
| F9 | **Pass.** Run dir inside or containing the real data dir, `q2` run dir in the repo, fixture in `q2`, second start of a seal at the same head: all refused |
| F10 | **Pass.** 27 controls (11 turn, 3 aggregate, 4 Jaccard, 9 threshold) |
| F11 | **Run 1: 535/537, kept** (`regression_run_1.txt`). Failed: `test_w3b_browser` click-through (deliverable video readyState wait) and `test_w4b_closeout` S3 (render op still pending); both are render/media timing tests, `cw/` unchanged; both pass in isolation (`regression_run_1_isolated_recheck.txt`). **Run 2: 537/537** (`regression_run_2.txt`). No criterion or test changed |

**Dry-run app rows** (fixture, not evidence of anything about a model): Q2-b/c/e/h/i/k/l pass; Q2-f 3/6 held, so the decision
is `fail (app row)`. This shows the harness reports a failing row; it says nothing about intelligence.

**Limitations and disclosures:**
- Bridge narrow scope (investigation 3): it does not reach the conversation's authority context. Founder decision before F3-G.
  **Closed by F3-F.1** (`docs/F3F1_ACCEPTANCE.md` S1–S3): the harness links its `narrow_scope` request to the item's conversation; checks are now C1–C12 and the export re-verifies everything (S9).
- A confirmed `plan:<r>` runs as office task `<r>` plus a bridge specialist run (H5), because conversation offer confirmation
  is integrated-only.
- C6 and C7 faults are simulated (an intercepted probe response; a file in a stand-in real dir), and C1–C4 faults are direct
  DB writes past the app's triggers. The app could not be made to fail these itself.
- The 5-unreadable streak counts `refused` with the unreadable outcomes. `expired` is excluded.
- A turn's offer set is its valid more-context reply when there is one, otherwise the turn reply.
- Each `start`/`resume` is a sitting. A non-interactive wait ends the sitting, so the founder should run interactively.
- The canary is planted as a fact visible in its own workspace's context.

## Founder run instructions (F3-G only, after live-run authorisation D6; not authorised now)
1. Keep the sealed files outside the repository and any Claude-accessible folder. Use a fresh run dir outside the repository and
   `~/Movies/CW-WORKSPACE`, e.g. `~/CW-Q2-RUN`. Close the CW app.
2. In your own terminal: `shasum -a 256 tests/q2_validate.py` must equal `evidence/f3/q2_validator.sha256`. Then:
   `python3 -I tests/eval_f3f.py verify --mode q2 --workspaces ~/CW-Q2-SEALED/q2_workspaces.json --scenarios ~/CW-Q2-SEALED/q2_scenarios.json`.
3. Start (interactive): `python3 -I tests/eval_f3f.py start --mode q2 --workspaces … --scenarios … --run-dir ~/CW-Q2-RUN
   --declared-model "<model and version>" --settings-confirmed --first-replies`. For each prompt:
   - copy the named `exchange/<step>.package.txt` into a fresh, unpersonalised temporary chat;
   - save the first reply, unedited, as the named `.reply.txt`;
   - press Return.
   `q` ends a sitting. Limits: ≤ 25 round trips per sitting, ≤ 6 sittings, 10 UTC days. Answer each package on the UTC day it
   was issued.
4. Next sitting: `python3 -I tests/eval_f3f.py resume --run-dir ~/CW-Q2-RUN --workspaces … --scenarios …`. A stop is final;
   never edit anything in the run dir.
5. After the run ends: run `results`, then `export` (same arguments). Give `sealed/exports/chatgpt/` to ChatGPT (separate
   project conversation) and `sealed/exports/elkan/` to the human scorer. Commit only `evidence/f3f/q2_runs.json` and, after
   scores, the agreed results; the builder opens nothing in the run dir before independent scores are committed.
