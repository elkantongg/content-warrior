# F3-E Intelligent specialist execution: acceptance criteria and results

Baseline `64d09ff` (F3-D/F3-D.1 accepted within fixture-verified scope). Design: `docs/F3A_ARCHITECTURE.md` §2.7, §2.4 R6, §3 F3-E row.
Everything above **Results** was written and committed **before code**. All data is fictional. Only the TEST FIXTURE runtime and pasted
bridge text are used (NOT AI). No hidden Q2 access, F3-F/G, live inference, Resolve, spend, dependency or aesthetic redesign.

## Fixed execution rules (X1–X14)
- **X1 Trigger.** A specialist run starts only from a founder request to the batch endpoint with an explicit, ordered list of Office
  task ids and a transport (`integrated` or `bridge`). Nothing else creates a run: no conversation turn, proposal accept, task action,
  timer or import chains one. No background worker, queue, polling or parallel call.
- **X2 Kind (registry-backed, reused schemas).** A task whose responsibility has a proposal task (`office.RESP_TASK`: treatment, script,
  storyboard, shot_list, schedule; registry keys `plan:*`) runs as a **proposal run**: an existing `ai_requests` row created by
  `proposals.Bridge._create_request` with `office_task_id` (W2-B assignment package with the F2-D `specialist.select` context), validated
  by the existing `validate_reply`, authority, delegation and rejected-op checks, stored as an existing `proposals` row (`proposed` or
  `invalid`, errors kept). Every other routable responsibility runs as an **advice run**: the existing W2-B work package
  (`Office._package`), and the reply is stored as text with the fixed label in `f3e_fixtures.json` `advice_label`. An advice reply that
  is a JSON value (stripped text starts with `{` or `[`) or contains a JSON object with an `ops` key is **output_refused**: kept for
  the denominator, never shown as advice, never applied. `final_approval` is never runnable.
- **X3 Integrated messages.** Proposal run: exactly `[system: conversations.PROPOSE_RULES (unchanged), user: the request package]`.
  Advice run: `[system: ADVICE_RULES, user: office.package_text(package) + "Run id: <id>"]`, with ADVICE_RULES exactly the
  `advice_rules` text in the fixtures file. No conversation history. One call per run, counted.
- **X4 Bridge.** Proposal run: the existing request package (the founder pastes it into their chat). Advice run: ADVICE_RULES, a blank
  line, the work package text and the run id. The reply is pasted back to the run's import route; the existing proposal import route
  also works for a proposal run (the run reads its proposal by request id). Content Warrior makes 0 model calls on the bridge.
- **X5 Dependencies are data.** A task's dependencies are its existing gating edges (`depends_on` and task-kind inputs,
  `Office._gating`). W4-C.1 missing-information markers (`kind: info/brief/direction` inputs recorded when an upstream stage neither
  exists nor is chosen) are **not** dependencies: they are listed in the preview as missing information and the package states them;
  they never gate a run (§2.7.3: an unchosen, non-existent upstream gives no dependency). W4-C confirm is unchanged.
- **X6 Satisfaction**, checked per dependency in this order, the first that holds is recorded as `satisfied_by`:
  (a) `approved_upstream`: the upstream task is `approved` by the founder, or a proposal linked to it (request `office_task.id`) is
  `accepted`; (b) `founder_records`: the upstream responsibility already has founder or founder-approved records — its plan section in
  the current draft (else approved) plan is non-empty (treatment: a non-empty field), brief: a brief exists, creative direction: an
  approved direction exists, other responsibilities: an Office state item `approved` or `locked`, or `available` for
  `agency.SATISFIED_BY_AVAILABLE`; (c) `run_without`: an explicit founder record for this (task, upstream task) pair, stored immutably
  with time. An AI proposal that is `proposed` or `rejected` never satisfies anything. Otherwise refused: `upstream_unapproved` if a
  linked proposal is `proposed`, else `upstream_rejected` if a linked proposal is `rejected`, else `dependency_unsatisfied`.
- **X7 Never consume unapproved drafts.** Run packages are built from stored records only (plan content holds accepted changes only;
  W2-B upstream rows carry deliverables only for approved tasks). No `proposed`, `rejected` or `invalid` proposal text enters a run
  package, whatever satisfied the dependency (test: canaries).
- **X8 Refusals**, first that applies per task, all before anything is stored or sent: `out_of_scope` (not a task of this project →
  404; responsibility not routable; the request words read as narrow under the existing W1f-D gate; a delegation check fails),
  `locked` (task `approved`, `cancelled` or `handed_off`), `held` (the task carries a held premise mark; R6), `no_draft_plan` (proposal
  run with no draft plan), the X6 dependency codes, `no_runtime` and `daily_cap` (integrated only). A batch is confirmed only if
  **every** task is eligible; otherwise nothing is created.
- **X9 Placeholder propagation.** Placeholder marks on the task travel: a proposal run's proposal gets the same marks
  (`holds.mark(..., "proposals", ...)`); an advice run stores them on the run and shows them. Packages carry the existing labels.
- **X10 Preview and identity.** The preview (read-only, stores nothing) lists per task: kind, eligibility or refusal code, every
  dependency with its satisfaction, missing information, calls, and an input identity: SHA-256 of the task's full work package
  (`for_bridge=False`, which includes plan excerpt, specialist context, upstream and task status), the draft plan id and revision and
  the satisfaction list. The preview digest covers transport, order, identities and calls.
- **X11 Stale.** Confirm recomputes the preview; a different digest is refused `stale` (409) with nothing created or sent. Each run
  re-checks its identity against the one stored at confirm immediately before it is sent (integrated) or prepared (bridge); a change is
  refused `stale`, recorded on the run, and the batch stops (later runs `not_run`). The existing request staleness check still runs at
  import.
- **X12 Batch and accounting.** 1–6 distinct tasks per batch (7+ → 422, nothing created). Runs execute sequentially in the founder's
  order. Integrated: `calls` shown = number of runs; confirm requires the founder's `expected_calls` equal to the recomputed value
  (else 409); `calls_made` counts every call sent; a transport failure stops the batch (later runs `not_run`). Bridge: `calls` = 0 and
  `packages` = number of runs; the first package is prepared at confirm and each later one only on the founder's explicit `next`,
  after the previous run has a stored reply. Daily cap: integrated messages plus run calls today must stay ≤ `DAILY_CAP` (50).
- **X13 Authority.** Runs create only `ai_requests`, `proposals` (status `proposed`/`invalid`), run, batch and run-without rows. No
  run path changes a plan, task status, delegation, fact or approval; accept/reject stay the founder's existing routes.
- **X14 Isolation.** Every run route is scoped by workspace and project (`_scope`); packages are built for that pair only.

Module placement (disclosed): the run logic is a new module `cw/runs.py` (§2.8 named `office.py`/`proposals.py`; both are already
>1200 lines, and the module only composes their existing callables). Migration v20 adds `specialist_batches`, `specialist_runs` and
`specialist_run_without` (all with `brand_id`, `project_id`; run-without rows immutable).

## Preregistered expectation changes (mechanical, from migration v20)
`PRAGMA user_version` 19 → 20 in `test_f2b.py:218`, `test_f2c.py:359`, `test_w1_5.py:428`, `test_w1e.py:485`, `test_w2a.py:767`,
`test_w4c.py:407`, `test_w4c1.py:247` (comment updated). No other existing expectation, fixture or criterion changes.

## Fixtures: `tests/fixtures/f3e_fixtures.json` SHA-256 `dc528c31f965e7981277973bd432e13b3a4ce3688e364c41e5fc5a56f55ed3b6` (checked by the test)
28 public synthetic cases (E1a–E5b) with expected outcomes, reply texts, ADVICE_RULES, the advice label and canaries. Fixture
proposal replies were shape-checked against the unchanged W1 validator before commit (two fixture shape errors fixed then; no F3-E
code existed).

## Amendment A1 (disclosed after regression run 1, before any further test change; founder ratification requested)
Regression run 1 (`evidence/f3e/regression_run_1.txt`, kept): 505/508. All three failures are migration tests that list the
exact set of tables a migration adds. The preregistered list above covered the `user_version` lines and missed them. The same
class of miss happened in F3-C (five mechanical expectations, founder ratification). The proposed edits are mechanical. Each
one adds the three v20 tables, which must be empty after migration:
- `test_w1_5.py:432` and `test_w2a.py:772`: add `specialist_batches`, `specialist_runs`, `specialist_run_without` to the expected
  new-table set (the existing assertion that every new table is empty is unchanged).
- `test_w4c.py:409`: exclude the three tables from the before/after equality and assert each is empty.
No F3-E criterion, fixture, rule or threshold changes. E8 is reported for run 1 (failed: 3) and run 2 (under A1) separately.

## Acceptance criteria (fixed before code)
| # | Criterion |
|---|---|
| E0 | Preserved: Q2 seal and validator SHA (`8633a9f2…`), registry `f3a1-31` (31 keys), f2c-1/f3-1 constants, `PROPOSE_RULES`, F3-B/C/C.1/D/D.1 tests unchanged and passing; historical failures unchanged |
| E1 | A run produces only a proposal (supported) or labelled advice (unsupported): cases E1a–E1d on **both transports**; plan revision, task status, accepted proposals unchanged; output_refused advice never shown |
| E2 | A dependent run is refused until satisfied by approved upstream, founder records or a recorded run-without (E2a–E2f, both transports where listed); unapproved/rejected drafts never satisfy and never appear in a package (canary 0 hits) |
| E2b | A confirmed set with no upstream chosen creates no dependency and runs in either order (E2b-1/2 both transports, E2b-3) |
| E3 | Stale context refused (E3a both transports, E3b mid-batch); held, locked, out-of-scope and no-plan refused; placeholder marks propagate (E3c–E3g) |
| E4 | Batch > 6 refused with nothing created; call count shown = calls made (fixture log lines = `calls_made` = preview); bridge 0 calls; mismatched count and ineligible member refused with 0 calls; no runtime refused (E4a–E4f) |
| E5 | Isolation: the other-workspace canary 0 hits in every integrated payload and bridge package of every run kind; cross-workspace ids 404; the W7 route sweep passes over the new routes |
| E6 | No automatic chaining or self-approval: accepting an upstream proposal creates no run; no run path accepts, approves or changes status (static check of `cw/runs.py`) |
| E7 | Minimal UI: a browser journey on the Agency page selects tasks, sees dependencies and the call preview, confirms, and sees results; no redesign |
| E8 | Full regression 0 failures (failed runs kept with denominators); Resolve closed |

## Results (session 53)
Code: `cw/runs.py` (new), `cw/store.py` (v20), `cw/server.py` (6 routes), `cw/office.py` / `cw/proposals.py` (X7 `run` flag),
`cw/validation.py` (id prefixes `sb`, `sr`, `rw`), `cw/web/agency.js` (Specialist runs panel). Evidence `evidence/f3e/`:
`e_cases.json` (per case), dev runs 1–6, browser runs 1–2, regression runs 1–2 and screenshots. All are kept.

| # | Result |
|---|---|
| E0 | **Pass.** Fixture SHA, registry `f3a1-31`/31 keys, Q2 validator SHA, ADVICE_RULES/label checked by test. `PROPOSE_RULES` and f2c-1/f3-1 untouched. F3-B…D.1 suites pass in both regression runs. |
| E1 | **Pass**, both transports: E1a proposal `proposed` and linked to the task. Integrated: exactly `[PROPOSE_RULES, package]`, 1 call. Bridge: 0 calls. Plan revision, task status and accepted count unchanged. E1b labelled advice, no proposal or request. E1c `output_refused`, not shown. E1d `invalid` (locked scene). |
| E2 | **Pass**: E2a `dependency_unsatisfied`, E2b1 `upstream_unapproved`, E2c `upstream_rejected` (both transports). E2d `approved_upstream`, E2e `run_without` (recorded, immutable; the draft stays `proposed`), E2f `founder_records`. Unapproved and rejected canaries: 0 hits in every run payload and package. |
| E2b | **Pass**: {storyboard, shot list} with script not chosen: `depends_on` empty for both. Both orders run on both transports in the founder's order. E2b-3: a missing-information marker is listed, no dependency, and the run is done. |
| E3 | **Pass**: E3a stale at confirm on both transports (409, 0 calls, 0 requests, 0 batches). E3b mid-batch stale on the bridge: run 2 `refused` and the batch `stopped`, with no package. E3c `held`, E3d placeholder mark on the proposal, E3e `locked` (completed task), E3f `out_of_scope` (narrow words), E3g `no_draft_plan`. |
| E4 | **Pass**: 7 tasks → 422 on preview and confirm, nothing created. Integrated preview 3 = fixture calls 3 = `calls_made` 3, in the founder's order. Bridge: preview 0 calls, 2 packages, 0 fixture calls. A mismatched count is refused 409 with 0 calls. One ineligible member refuses the whole batch. With no runtime the integrated run is refused `no_runtime` and the bridge stays eligible. |
| E5 | **Pass**: the other-workspace canary (facts, brief, task words) has 0 hits in all integrated payloads and bridge packages of both kinds. Cross-workspace task, project and batch ids return 404. The W7 route sweep covers the new routes and passes. |
| E6 | **Pass**: accepting an upstream proposal created no run and no call; the downstream became eligible but did not start. The static check finds no accept, plan/task/fact/delegation update, thread or asyncio in `cw/runs.py`. |
| E7 | **Pass** (`test_f3e_browser`, headless Chrome): preview shows `dependency_unsatisfied` with confirm disabled. "Run without it" makes it ready, with "Confirm 2 runs (2 AI calls)". Nothing is sent before the click. After confirm: 2 calls, a proposal link and labelled advice. Styling is reused; no redesign. |
| E8 | **Run 1: failed** 505/508. Three missed mechanical migration expectations (amendment A1, committed `fa9eea3` before the edits). **Run 2: 508/508** under A1, which awaits founder ratification. Resolve was closed. |

**Findings and deviations (disclosed):**
- **Dev run 3: X7 violation found.** F2-D's `selected.rejected` list sent the text of rejected AI ops into downstream packages, as a
  "do not repeat" note. The fix applies to runs only: `Office._package(run=True)` withholds that text and keeps the refs. Exact
  repeats are still refused by fingerprint at import, but paraphrased repeats of a rejected op are no longer signalled to the
  model in runs. Non-run W2-B packages are unchanged.
- **E2b-3 setup correction.** The fixture premise was wrong: a new plan pre-fills the treatment from brand and brief, so
  {script} found an existing treatment. The case runs {storyboard} with no script instead. This is the same condition the case
  intends: an unchosen, non-existent upstream with a W4-C missing-information marker.
- **Founder-held tasks.** A proposal run for a founder-held task is the founder's own request; it needs no role delegation. A
  role delegation still narrows it (W2-A). A collaborator-held responsibility is refused as `out_of_scope`.
- Dev runs 1–2 and 4–5 failed on test-harness errors (name clashes, missing id prefixes, a helper route), not on rules.

**Limitations:**
- Fixture replies prove CW logic only; run output quality is unmeasured (Q1/Q2).
- The advice JSON check is lexical: a leading `{`/`[` or an `"ops":` key.
- Conversation sends do not count run calls toward the daily cap, but runs count conversation calls.
- W4-C missing-information markers stay shown as "blocked" on the task, while runs treat them as information (X5).
- The founder's request words are the task title and description. Narrow wording is refused rather than scoped.
