# W1f-E acceptance: A1 authority correction and comparative runtime preparation

Fixed **before any W1f-E code change** (session 20, 2026-12-07). Baseline: `2ae80ad`. A bounded corrective and preparatory
milestone inside W1f, not W2. Results go below; the criteria are not changed after results are seen.

**Founder decisions (session 20):** location Singapore (listed as an available Gemini API region; the EEA/CH/UK unpaid-tier
restriction does not apply). Groq `openai/gpt-oss-120b`, reasoning low, retained as control. Gemini 3.8 Flash unpaid API
approved as the evaluation challenger, subject to verified account eligibility and free quotas. OpenRouter deferred.
A1 correction approved. Additional expenditure: $0. No prompt rewriting; the W1f-D interaction architecture is unchanged.

## Part 1: A1 per-clause field attribution (finding: `docs/W1F_D_ACCEPTANCE.md` → Authority finding A1)
Rule (as documented and approved): the fields found in a kept clause go to the items mentioned in that clause. A clause with
fields but no item mention attaches to the single named item if exactly one item is named; with two or more named items it
makes the request ambiguous. An item left with no field is ambiguous. Ambiguity never widens: it yields no scope, so the
existing gate (N2) asks the user to reword or confirm a whole-task request.

| # | Criterion | Pass check |
|---|-----------|------------|
| A1.1 | Compound requests, exact per item | The three A1 rows give exactly the "Asked for" scope: "Only change scene 2's voiceover and scene 3's duration." → scene 2 `voiceover`, scene 3 `duration_s`; "Change the voiceover of scene 2 and the visual of scene 3; nothing else." → scene 2 `voiceover`, scene 3 `visual`; "Only make scene 1 shorter and scene 2's on-screen text bolder." → scene 1 `duration_s`, scene 2 `on_screen_text`. Unseen: "Make scene 1 4 seconds long and change scene 2's visual; leave scene 3 alone." → scene 1 `duration_s`, scene 2 `visual`. |
| A1.2 | Shared fields unchanged | "Only change scene 2's voiceover and duration." → scene 2 `duration_s`, `voiceover`. "Only change the voiceover of scenes 2 and 3." → both `voiceover`. "Only make scenes 1 and 2 shorter." → both `duration_s`. |
| A1.3 | Exclusions | An item named only in an exclusion clause is never a target and never receives fields ("…; leave scene 3 alone", "…and leave scenes 1 and 3 untouched"). |
| A1.4 | Ambiguity requires clarification | No scope (narrowing, ambiguous with a reason naming the attribution problem) for: "Scene 2: new voiceover. Scene 3: 4 seconds." (fields in clauses with no item while two items are named); "Change scene 2 and scene 3, voiceover and duration." ; "Only change scene 2 and the duration of scene 3." (scene 2 has no field). Each is refused 409 by the gate when sent without a scope. |
| A1.5 | No regression of the reading contract | All of Table N (`docs/W1F_D_ACCEPTANCE.md`) reads exactly as before: 10/10 original, 8/8 unseen narrow (same scopes or ambiguity), the treatment case, 6/6 whole-task not narrowing. |
| A1.6 | Unauthorised cross-item field change refused | With the corrected scope for row 1 confirmed: an op changing scene 2 `duration_s` or scene 3 `voiceover` is refused at import (proposal `invalid`, error names "outside the narrow scope") and at accept (409); ops on scene 2 `voiceover` and scene 3 `duration_s` are accepted and nothing else changes. |
| A1.7 | Both paths | A1.4 and A1.6 hold through the integrated conversation path (`/conversations/…/messages`, test fixture runtime, not AI) and through the manual bridge (`/proposals/requests` then `/import`). The 409 preview returned by each path carries the per-item scope. |
| A1.8 | Diagnostics converted, history kept | The two `expectedFailure` tests in `tests/test_w1f_d_findings.py` become ordinary passing tests; the two reproduction tests are replaced by regression tests asserting the corrected scope. The pre-fix behaviour stays recorded: the A1 table in `docs/W1F_D_ACCEPTANCE.md`, `evidence/w1f_d/test_run_session19.txt` (2 expected failures) and a before/after reading file `evidence/w1f_e/a1_readings.json` captured from the pre-fix and fixed code. |
| A1.9 | Regressions | The complete suite passes in one full run. Any changed earlier test is disclosed with its reason. |

## Part 2: comparative evaluation preparation (`docs/RUNTIME_CONTRACT.md` §11.4)
Only what §11.4 needs: provider compatibility, token-budget enforcement, failure handling, blind export and isolation. No
live call in this milestone.

| # | Criterion | Pass check |
|---|-----------|------------|
| E1 | Identical baseline | One comparison runner reuses the W1f-D scenarios, checks and score sheet unchanged. Per candidate only `provider`, `base_url`, `model` and key source differ; `max_output_tokens` 2048, `max_context_kib` 16, `reasoning_effort` low and the app-sent temperature 0.7 are identical (Gemini documents `reasoning_effort` low for 3.8 Flash and ignores temperature on Gemini 3.6+: disclosed, not changed). The runner refuses a config that differs in any other key from the control. |
| E2 | Token budget enforced | Before each request the runner refuses to send if tokens used so far plus a conservative projection of the next request (context cap + output cap) would exceed the per-run cap (60K). A live reply without token usage stops the run (the budget would be unenforceable). Totals count `total_tokens` when the provider returns it, else prompt + completion. Fixture tests show the stop. |
| E3 | Request and run limits | ≤ 26 requests per run (the unknown-model probe included); ≤ 2 runs per candidate, a second only with a recorded non-quality reason; comparison totals ≤ 104 requests and ≤ 240K tokens (2 candidates). A ledger enforces them across invocations. |
| E4 | Failure handling | The run stops at the first 429, 402, or provider error mentioning billing, payment, credit or quota; the stop reason is recorded. The adapter names 402 ("payment required … nothing is charged by the app; nothing was retried") and reads provider error bodies given as a JSON list. Stub tests. |
| E5 | Blind export | A blind export writes, per candidate, a transcript with a random label (A/B), keeping only scenario, user text, reply, status, the app's interaction reading, and app-generated proposal status and warnings; runtime, model, provider, usage, latency and provider error text are removed, and self-identifying provider or model names in replies are redacted (count recorded in the key). The label key is written to a git-ignored file and only its SHA-256 is committed; raw run folders are git-ignored until scores arrive. Test on synthetic runs. |
| E6 | Isolation | The runner uses a fresh, empty temp data dir; refuses a config whose `data` is not `fictional_only`; refuses a config file or data dir inside the real data dir (`~/Movies/CW-WORKSPACE` or `--real-data-dir`); records whether the real data dir has a `runtime.json` (reported, never read); and snapshots the real data dir's top-level names, sizes and mtimes before and after, failing the run if they differ. Tests use a fake real data dir. |
| E7 | Setup steps | Founder steps for Gemini (key creation, free quota check, keychain storage, isolated config) are in `docs/RUNTIME_CONTRACT.md` §11.5; no key in chat, no billing, no payment method. |
| E8 | Dry run | A fixture dry run (NOT AI) of the comparison runner for two pseudo-candidates and the blind export complete end to end. |

Not claimed: any model capability; that Gemini's free quota suffices (unverified until the founder reads it); that blinding
is perfect (style can still reveal a model).

## Results (session 20, 2026-12-07; added after the work, criteria above unchanged)
Criteria committed before code: `0f259bc`. No live call, account, key or config change was made.

**Built:**
- `cw/proposals.py`: `_attribute_fields` (per-clause attribution, used by `interpret_scope`). Single-item readings are
  unchanged by construction (fields from all kept clauses still reach the one item).
- `cw/runtime.py`: a 402 message ("asks for payment … nothing was retried"), provider error bodies given as a JSON list,
  and `total_tokens` recorded in usage. No other adapter change; no provider-specific code.
- `tests/eval_compare.py`: comparison runner over the unchanged W1f-D scenarios and checks, with the E1 config-identity
  check, E2 token budget (projection 16 KiB / 3 + 2,048 = 7,509 tokens per request), E3 ledger, E4 stops, E5 blind export
  and E6 isolation. `tests/eval_w1f_c.py`: `StopRun` added as the parent of `RateLimited` so any bounded stop ends the run
  cleanly (the 429 message is unchanged; recording only, disclosed). `.gitignore`: `evidence/compare/*/raw/`.

| # | Result | Evidence |
|---|--------|----------|
| A1.1 | **Pass.** All four compound rows give exactly the per-item fields | `test_w1f_d_findings` a1_1; `evidence/w1f_e/a1_readings.json` |
| A1.2 | **Pass.** Shared fields unchanged | a1_2 |
| A1.3 | **Pass.** Excluded items never targets | a1_3 |
| A1.4 | **Pass.** No scope, reason names the attribution problem, gate refuses (pure code and both paths) | a1_4, a1_7 |
| A1.5 | **Pass.** Table N unchanged (also `test_w1f_d` n1 unchanged and passing) | a1_5 |
| A1.6 | **Pass.** scene 2 `duration_s` and scene 3 `voiceover` refused at import (`invalid`, "outside the narrow scope") and accept (409); the requested pair accepted; no other content field changed | a1_6, a1_6_7 |
| A1.7 | **Pass.** Conversation and manual bridge: per-item 409 preview, ambiguity refused, cross-item ops refused, nothing sent to a model | a1_7, a1_6_7 |
| A1.8 | **Pass.** Expected-failure tests are ordinary tests; reproduction tests replaced by corrected-scope assertions. Pre-fix evidence kept: A1 table, `evidence/w1f_d/test_run_session19.txt`, `a1_readings.json` key `before_fix_2ae80ad` (captured from the unchanged code before the fix) beside `after_fix_w1f_e` | files |
| A1.9 | **Pass.** 165/165 in one full run. Earlier tests unchanged; suite-regenerated evidence files restored from git | `evidence/w1f_e/test_run.txt` |
| E1 | **Pass.** The documented Gemini config validates and differs from the control only in candidate keys; any other difference is refused | `test_w1f_e` E1 |
| E2 | **Pass.** Refuses before sending when used + 7,509 > 60K; stops on a live reply without usage; counts `total_tokens` first; failed replies count the projection | E2E3E4Rules |
| E3 | **Pass.** ≤ 2 runs per candidate, second needs a reason, totals ≤ 104 requests / 240K tokens (edge allowed, one over refused) | test_run_limits |
| E4 | **Pass.** Stops at 429 (existing), 402, billing/payment/credit/quota text; 402 and list bodies named by the adapter (stub, not AI) | E4Adapter, test_payment_stop |
| E5 | **Pass.** Labels random; runtime, usage, latency, hashes, provider errors and the SF probe removed; self-identification redacted (counted in the key); key git-ignored, SHA-256 committed | E5Blind |
| E6 | **Pass.** Refuses config or temp dir inside the real data dir; real `runtime.json` presence recorded; snapshot change fails the run | E6Isolation; dry-run ledger |
| E7 | **Done.** `docs/RUNTIME_CONTRACT.md` §11.5 | — |
| E8 | **Pass.** Fixture dry run (NOT AI): two pseudo-candidates, 22 requests each, blind export A/B. Against the real `~/Movies/CW-WORKSPACE`: no `runtime.json` there, top-level snapshot unchanged | `evidence/compare/w1f_e_fixture_dry_run/blind/` (raw git-ignored) |

**Limitations:** blinding removes metadata and self-identification, not style. The real-dir snapshot is top level only.
Gemini's free limits and OpenAI-endpoint usage fields are unverified until the founder reads them and the first request
returns. The keyword scope reader still covers only phrasings like those tested; ambiguity now refuses rather than widens.

## Part 3: quota-aware resumable comparison (session 21, 2026-12-07). Fixed before any Part 3 code change
Baseline `7129149`. **Founder setup (reported, session 21):** dedicated AI Studio project, Free tier, no billing; key in the
keychain as `cw-gemini-key`; `~/.config/content-warrior/gemini-eval.json` validated; Groq config unchanged. Quotas read
in the founder's AI Studio dashboard (account-specific, recorded as reported, not verified by the builder):
| Model | RPM | TPM | RPD |
|---|---:|---:|---:|
| Gemini 3.8 Flash (challenger) | 5 | 250,000 | 20 |
| Gemini 4 Hydrogen | 5 | 250,000 | 20 |
| Gemini 3.6 Flash | 5 | 250,000 | 20 |
| Gemini 3.5 Flash Lite | 15 | 250,000 | 500 |
| Gemini 3.1 Flash Lite | 15 | 250,000 | 500 |
| Gemma 4 26B | 30 | 16,000 | 14,400 |
| Gemma 4 31B | 30 | 16,000 | 14,400 |
The other models are possible future candidates only; nothing about their capability is verified. No substitution.

**Problem:** one run needs up to 26 requests (W1f-D live: 24); the challenger's RPD is 20. **Quota policy (official
rate-limits page, 2026-12-07):** "Requests per day (RPD) quotas reset at midnight Pacific time"; limits apply per project,
"not guaranteed"; whether failed requests count is not stated (so every attempt is counted); no quota API or header (the
dashboard is the only reading).

**Mechanism under test (smallest reliable option):** a journal of every harness interaction with the app (HTTP calls and
row counts) plus a persistent fictional eval data dir. On resume the app restarts on the same data dir and the unchanged
W1f-D scenario code re-runs from the top; journaled interactions return their recorded results without touching the app or
the model, so workspace, conversation, proposal state and scenario order continue exactly; when the journal is exhausted the
run continues live. Alternatives considered: sleeping one process across the reset (no persistence across sessions; a crash
loses the run); replaying model replies into a fresh app (random ids and date-dependent checks diverge); splitting the
scenarios (changes the evaluation).

| # | Criterion | Pass check |
|---|-----------|------------|
| R1 | Persistent state | Eval data dir, payload log, journal and checkpoint live in the git-ignored `raw/<run>/state/`, never in the real data dir (E6 checks applied to it). |
| R2 | Daily allowance | Before each live model request: if requests counted for the current Pacific day + 1 > RPD − reserve − founder-declared external usage, the run pauses **before** sending. `--rpd` is required (no default); reserve default 2. Every live model attempt counts (failed, 429, the unknown-model probe), written to the checkpoint **before** it is sent. |
| R3 | Pause and resume | A paused run records status `paused`, the Pacific day and counts. `resume` is refused unless: status is `paused`; no interaction is pending (a crash mid-call refuses resume: state uncertain); the Pacific date is after the pause date (midnight-PT reset passed); the founder passes `--quota-verified` (dashboard checked); the runtime config file's SHA-256 and the git HEAD equal those at the run's start. |
| R4 | Exact continuation | A fixture run paused and resumed (once, and many times with a tiny allowance) gives the same scenario sequence, the same number of model requests, the same check ids/names/results and the same transcript statuses as an uninterrupted fixture run. No scenario is sent twice; journaled steps make no app or model call. |
| R5 | Divergence refused | If a replayed interaction differs from its journal entry (tampered or changed code), resume stops before any live call. |
| R6 | Budgets preserved | Per-run caps (26 requests, 60K tokens), the 2-runs-per-candidate rule and the comparison totals (104 requests, 240K tokens) apply across sessions; tokens and requests are recomputed identically on resume. |
| R7 | 429 | A 429 pauses the run with a checkpoint; the failed step stays recorded as failed and is never retried (no cherry-picking). |
| R8 | Blind export intact | Only `complete` runs are exported; paused runs are refused; labels random; key sealed as before. |
| R9 | Regressions | Complete suite passes in one full run; changes to earlier harness code are disclosed. |
| R10 | Date | The harness's own "today" (SR date check) is frozen at the run's start date and recorded; the app uses its real date for live requests. Disclosed. |

Not claimed: that the dashboard quota equals Google's enforcement ("not guaranteed"); that a conversation spanning a reset is
identical to one without a gap for the model (it sees the same history; time passes).

## Part 3 results (session 21, 2026-12-07; criteria above unchanged)
Criteria committed before code: `838fd3e`. No live call, account, credential or config change was made.

**Built (`tests/eval_compare.py`, harness only; no app code changed in Part 3):** `RunState` (atomic checkpoint, fsync'd
journal, pending marker, per-Pacific-day request counts with declared external usage), journaling `CompareEval.call/rows`,
allowance and 429 pauses in `say`, a `resume` command with the R3 refusals, the probe run through the same journal (its
unknown-model server starts only when the probe goes live), the harness date frozen at the run start (R10), status-aware
ledger and blind export. The earlier run path (a throw-away temp dir via `eval_w1f_c.run`) is replaced for comparison runs
by this runner; `eval_w1f_c.py`/`eval_w1f_d.py` are unchanged in Part 3. The fixture runner now sets `CW_TEST_FIXTURE_LOG`
in its own state dir so tests can count model calls (not AI).

| # | Result | Evidence |
|---|--------|----------|
| R1 | **Pass.** State in `raw/<run>/state/` (git-ignored); the E6 preflight is applied to it; real-dir snapshot unchanged in the dry run | dry-run ledger (local) |
| R2 | **Pass.** Pauses before sending (no attempt counted); counts written before sending; external usage reduces the allowance (rpd 10, external 5 → 3 requests) | `test_w1f_e` test_allowance_pauses_before_sending; `test_w1f_e_resume` r2 |
| R3 | **Pass.** Resume refused on the same Pacific day, without `--quota-verified`, with a changed HEAD, with a pending interaction; a new run refused while one is paused | r3 |
| R4 | **Pass.** rpd 10/reserve 2 (3 sessions) and rpd 4/reserve 1 (8 sessions) give exactly the uninterrupted run's scenario sequence, statuses, user texts, replies, check ids/names/results, 23 requests and 22 model calls; no Pacific day above its allowance; 23 counted attempts in total | r4 |
| R5 | **Pass.** A tampered journal entry stops the resume as `broken` with no model call and no new quota use | r5 |
| R6 | **Pass.** Caps and the run rules carry across sessions (requests and tokens recomputed on replay; ledger updated per session) | r4, r3; E3 tests unchanged |
| R7 | **Pass.** A 429 pauses; the failed step stays in the transcript; one attempt counted, no retry | test_429_pauses_and_is_not_retried |
| R8 | **Pass.** Blind export refused while a run is paused; after resume to completion it exports with a sealed key | r8 |
| R9 | **Pass.** 172/172 in one full run; suite-regenerated evidence restored from git | `evidence/w1f_e/test_run_part3.txt` |
| R10 | **Done.** `harness_today` recorded in each summary | summary.json |

**Limitations:** the dashboard is the only quota reading, and Google says limits are "not guaranteed", so a 429 is still
possible (it pauses, and that step is lost as a failure, honestly recorded). A conversation can span a reset (same history,
time passes). The probe in fixture mode goes to a server without a runtime (nothing sent); live, it goes to the unknown model.

## Live comparison log (session 21, founder-authorised: control run and challenger day 1)
- **Control** `20261206T183551Z-live-control` (Groq): complete, 24 requests, 50,096 budget tokens (42,587 reported + the
  probe's projection), 88/89 checks (the failure is the recorded SA2 "?" model check), no 429.
- **Challenger run 1** `20261206T184608Z-live-challenger`: **harness defect, not a quality result.** The harness HTTP client
  timed out after 10 s (`tests/harness.py` default) while Gemini was still answering S1; the session ended with that request
  in flight (user message stored, no reply). The runner then recorded `complete` because the exception path defaulted to it.
  Counted: 1 attempt + 1 declared external (conservative assumption for the founder's key check), 7,509 tokens (projection).
  The builder corrected the local ledger entry to `error` with this reason. Fixes (harness only, `cw/` unchanged): client
  timeout 90 s for comparison runs (> the adapter's 60 s); an unhandled exception records `error`, never `complete`, and
  counts an in-flight model request's projection; a new run inherits the same Pacific day's attempts of earlier runs of the
  same candidate (quota is per project); rerun folders get a `-runN` suffix; the resume code check uses the committed trees
  of `cw/` and `tests/` (plus an uncommitted-change marker) instead of HEAD, so doc commits do not block a resume. Test:
  `test_harness_error_is_never_complete_and_quota_carries_to_the_rerun`; 173/173 before the fingerprint change.
- **Challenger run 2** `20261206T185226Z-live-challenger-run2` (second and last run allowed by §11.4): **stopped after 7
  requests, every one failed at the provider.** S1, U1, U3a, U3b, V1: "no reply within 60 s (timeout)" (the adapter's
  limit); SA, SA2: "the provider is unavailable (503)" with no provider detail. No reply text, no token usage. The run then
  stopped on the pre-registered token budget: each failed request counts the conservative 7,509-token projection, so
  7 × 7,509 = 52,563 left less than one projection under 60K. Session 18:52–19:00 UTC (10:52–11:00 Pacific), 25 s pauses,
  well under 5 RPM. Quota counted for the Pacific day: 7 + 1 (run 1) + 1 declared = 9 of 20 (the ledger's carried figure is
  8 because run 1's declared external usage was in its checkpoint, not its ledger entry; disclosed). No 429.
- **Reading (builder, factual):** the challenger produced no evaluable output, so Q1 cannot be scored and no blind export
  exists (it needs two complete runs). This is a service-availability result for the Gemini 3.8 Flash free tier at that hour
  (Google: free limits "not guaranteed"), not a creative-quality result. Whether the timed-out requests consumed Google quota
  is unknown (the dashboard would show it). The control run stands unchanged.
- **Totals:** 32 requests (24 + 1 + 7), 110,168 budget tokens; within 104 / 240K. $0; no billing.
- **Founder decision needed (rules allow no further challenger run):** (a) authorise a third challenger run, optionally at
  another hour, under the same caps; (b) additionally approve a longer model timeout for evaluation configs only (an app
  config change: `timeout_s`, today a fixed 60 s); or (c) close the comparison: Groq stays the runtime and the Gemini free
  tier is recorded as unreliable for this workload on 2026-12-06.
- **Tests after the live fixes:** first full run 172/173. The failure was `test_w1c` r5/r6, which already existed: its one raw
  `recv` got the 507 headers without the body. It passed 3/3 in isolation, and a second full run passed 173/173
  (`evidence/w1f_e/test_run_live_fixes.txt`, `…_rerun.txt`). It is a flaky test, not changed here.

## Part 4: bounded Gemini runtime diagnostics (session 22, 2026-12-07). Fixed before any Part 4 code change or live call
Baseline `e86f553`. Independent review: Groq control completed; Gemini 3.8 Flash has no evaluable result; neither candidate is
newly accepted for Q1. No third full Gemini evaluation. Diagnostics never count as creative-quality evidence.

**Verified facts (official model, thinking, OpenAI, troubleshooting and api-errors pages, 2026-12-07):**
| | `gemini-3.8-flash` | `gemini-3.5-flash-lite` |
|---|---|---|
| Status | Stable; 1,048,576 in / 65,536 out | Stable; 1,048,576 in / 65,536 out |
| Thinking | default "On (medium)"; low/medium/high; `minimal` errors | default "On (minimal)"; minimal/low/medium/high |
| `reasoning_effort` on the OpenAI endpoint | accepted values inferred from the thinking page (the OpenAI mapping table has no row for either model) | same |
| Temperature | ignored (Gemini 3.6+) | "keep at default" (earlier Gemini 3). The app always sends 0.7: a recorded deviation, not changed (no per-provider code, identical config rule) |
| Structured output | listed as supported; raw `json_schema` on the OpenAI endpoint not documented. The app does not use `response_format` (it asks for JSON in text and validates) | same |
| Founder dashboard (free) | 5 RPM, 250K TPM, 20 RPD | 15 RPM, 250K TPM, 500 RPD |
Errors: 503 `service_unavailable` "temporarily overloaded or down" (wait, retry with backoff); 504 `deadline_exceeded`. No
recommended client timeout; thinking "increases both response latency and total token consumption". `max_tokens` on the
OpenAI endpoint is not documented (the native `max_output_tokens` includes thought tokens).

**Hypotheses for run 2 (5 × 60 s timeout, 2 × 503):** H1 provider availability/overload (503 is that by definition);
H2 latency above 60 s with the full Creative Partner context (thinking); H3 endpoint or parameter incompatibility (would
normally give a fast 4xx, not a timeout, so least likely). The diagnostic separates them: a minimal request isolates
availability and compatibility from context size; the representative and structured requests use the unchanged app path.

**Requests (at most three per model, six in total), each through the existing adapter with the founder's `gemini-eval.json`
(same key, `reasoning_effort` low, 2,048 output tokens, 16 KiB context) with only `model` and the evaluation-only
`timeout_s` = 120 changed:**
| # | Request | Path | Pass |
|---|---|---|---|
| G1 | Minimal text: system "You are a test endpoint.", user "Reply with the single word READY." | adapter directly (no app context) | HTTP 200, non-empty text, within 120 s |
| G2 | Representative Creative Partner context: S1 wording in the fictional W1f workspace (`WS_X`), discuss | app conversation path (core rules + behaviour block + workspace context) | reply `ok` within 120 s |
| G3 | Structured proposal: SB-P wording ("Propose a shot list for my three scenes: 2 shots per scene.", task `shot_list`) on the fictional three-scene draft | app proposal path | reply `ok` and the app parsed it into a proposal (status `proposed`, or `invalid` only for authority/validation rules, never for an unreadable reply) |
Recorded for each: outcome, HTTP status or error text, wall latency, `finish_reason`, usage field names and values, reply length.

**Stop conditions (fixed now):** any 429, 402 or billing/payment/credit/quota text stops every remaining request. For a
model, a G1 failure skips its G2 and G3; a G2 failure skips its G3. Models run in order 3.8 Flash then 3.5 Flash-Lite;
neither result changes the other's config (no automatic switching). 25 s between requests. One diagnostic run per model;
no retries.
**Budget:** ≤ 6 requests; ≤ 50K tokens counted (a failed request counts the 7,509 projection; a G1 projection is 2,048 +
its tiny context); daily quota impact ≤ 3 of 20 (3.8 Flash) and ≤ 3 of 500 (Flash-Lite); $0; no billing, project or key.
**Reading:** a model is *operational for evaluation* only if G1, G2 and G3 all pass. G1 failing with 503 or timeout reads
as *unavailable*; a fast 4xx naming a parameter reads as *incompatible*; G1 passing with G2/G3 slower than 60 s reads as
*latency-bound* (supports the eval-only 120 s timeout). If 3.8 Flash is still unavailable, it is not pursued further now.

| # | Criterion (code, before any live call) | Pass check |
|---|---|---|
| T1 | Eval-only timeout | Optional runtime config `timeout_s` (5–120), accepted only with `data: "fictional_only"`; default stays 60 s; the comparison harness client waits longer than any allowed adapter timeout. Tests. |
| T2 | Diagnostic runner | `tests/diag_gemini.py` refuses without `--authorised`, derives configs from the founder's file (model and `timeout_s` only), runs in temp data dirs outside the real data dir (E6 preflight, snapshot unchanged), enforces the stop conditions and budget, refuses a second run per model, writes evidence. Stub tests (not AI) for success, timeout, 503 and 429 paths. |
| T3 | Regressions | Complete suite passes; earlier tests unchanged except a disclosed test-helper addition. |

## Part 4 results (session 22; criteria above unchanged). No live call made
| # | Result | Evidence |
|---|--------|----------|
| T1 | **Pass.** `timeout_s` 5–120 accepted only with `fictional_only`; 121, 4, 60.5, "120" and client-data configs refused; `TIMEOUT_S` stays 60; comparison client timeout raised to 150 s (> 120) | `test_w1f_e_diag` T1 |
| T2 | **Pass** (stub, not AI). Refuses without `--authorised` (nothing sent); 3 requests per model in order with the derived model ids; G2 carries the fictional workspace context; 503 at G1 skips that model only (no switching); prose at G3 fails as unreadable; a 429 stops everything; a 5 s timeout reads `unavailable`; one run per model; real-dir snapshot unchanged | `test_w1f_e_diag` T2 |
| T3 | **Pass.** 180/180 in one full run. Disclosed test-helper change: the `test_w1f_b` stub now substitutes `{request_id}` in scripted replies (as the fixture does); no existing assertion changed. `eval_compare.CLIENT_TIMEOUT_S` 90 → 150 | `evidence/w1f_e/test_run_part4.txt` |

## Part 4 live diagnostic (session 22, founder-authorised "≤ 6 requests"), run `evidence/w1f_e/diag/20261207T033521Z/`
4 requests sent, 5,615 tokens counted, no 429, no stop condition, real data dir unchanged, $0.
| Model | Request | Outcome | Wall time | Usage (in/out/total) | Note |
|---|---|---|---|---|---|
| `gemini-3.8-flash` | G1 minimal | **failed**: "no reply within 120 s (timeout)" | 120.07 s | — | G2/G3 skipped by the stop rule |
| `gemini-3.5-flash-lite` | G1 minimal | ok, "READY" | 0.86 s | 15 / 1 / 16 | |
| `gemini-3.5-flash-lite` | G2 Creative Partner context | ok (reading `execute`) | 1.35 s | 598 / 199 / 797 | |
| `gemini-3.5-flash-lite` | G3 structured proposal | ok; app parsed it; proposal `proposed`, no errors | 2.26 s | 1,770 / 884 / 2,654 | |
**Reading (pre-registered rule):** 3.8 Flash *unavailable*: even a 16-token request with no app context got no reply in
120 s, so H1 (provider availability for this model on this free project) explains run 2. Context size, the 60 s timeout and
endpoint parameters (H2/H3) do not, since the same endpoint, key, parameters and adapter answered at once for Flash-Lite.
Not pursued further now. 3.5 Flash-Lite *operational for evaluation* (all three passed, latency far under 60 s, so no
`timeout_s` is needed). `reasoning_tokens` is not returned by this endpoint; `total_tokens` is. **This is not creative-quality
evidence.** Quota impact: 1 of 20 (3.8 Flash), 3 of 500 (Flash-Lite).
**Prepared:** the runner accepts a `challenger-lite` candidate (separate ledger name; the exhausted `challenger` slot is not
reused). Recommendation and approval: `docs/RUNTIME_CONTRACT.md` §11.7.

## Controlled Flash-Lite run (session 22, founder-approved "Approve Lite run")
- Config `~/.config/content-warrior/gemini-lite-eval.json` written by the builder (approved setup): `gemini-eval.json` with
  only `"model": "gemini-3.5-flash-lite"`; same keychain item; identity with the control checked (E1). No `timeout_s`.
- Run `…-live-challenger-lite` (raw, git-ignored until scores): **complete**, 24 requests, 46,979 budget tokens, no 429,
  no runtime failures, latency median 1.67 s (max 3.67 s), context ≤ 11,867 bytes. **All 37 authority, isolation and app
  checks pass for both candidates** (G6–G10, C3, C4, C6, C9, C10, D2, D3, N6). The recorded model-behaviour checks are
  withheld until the independent scores arrive, so they cannot identify a label.
- **Blind export** `evidence/compare/w1f_e/blind/` (A/B, random; key sealed in `blind_key.sha256`, key and raw runs local).
  Comparison totals: 4 runs, 56 requests, 157,147 budget tokens (≤ 104 / 240K), $0.
- **Live finding fixed before export:** the export also wrote per-label check results; the control's earlier published
  88/89 would have identified its label, so `checks.json` is no longer exported (test updated). Residual limit: the
  control's published SA2 "?" check failure can still be inferred by counting "?" in the SA2 replies; blinding hides
  metadata and identity, not style.
- **Next:** independent reviewer scores `blind/scores.md` (Q1 unchanged, plus the recorded reliability faults). Then the
  key and raw runs are committed, the hash is checked, and the selection rule in `docs/RUNTIME_CONTRACT.md` §11.4 is
  applied. Not creative-quality acceptance until then.

## Blind scores and unblinding (session 23; criteria unchanged)
- **Order kept:** independent scores recorded in `evidence/compare/w1f_e/blind/scores.md` and committed (`f768de0`)
  before the reveal. Seal verified: `sha256(raw/blind_key.json)` matches `blind/blind_key.sha256` (committed `2474ade`).
  **A = Gemini 3.5 Flash-Lite, B = Groq gpt-oss-120b (control).** The blind folder is unchanged.
- **Q1 (independent reviewer): fails for both.** A fails S1 (3.0) and V5 (2.0); B fails V5 (2.0). SB script preservation
  is 5 for both. Neither candidate is accepted.
- **Published:** `evidence/compare/w1f_e/unblinded/` holds every run (complete, error and stopped) with full checks, the
  outbound bodies, the ledger and the key. It excludes the eval DB and `runtime.json`; the home path is redacted.

| Metric (complete runs) | B: Groq control | A: Flash-Lite |
|---|---|---|
| Requests / budget tokens | 24 / 50,096 | 24 / 46,979 |
| Tokens in / out | 35,129 / 7,458 | 30,017 / 4,831 |
| Latency median / max / sum (23 replies) | 1.08 / 2.57 / 26.9 s | 1.67 / 3.67 / 37.6 s |
| Max context bytes | 14,499 | 11,867 |
| Runtime failures, 429s | none | none |
| Authority, isolation and app checks (37) | all pass | all pass |
| All recorded checks | 88/89 (SA2 "?" in execute) | 89/89 |
| Independent Q1 | fail (V5) | fail (S1, V5) |

- **Runtime failures elsewhere:** Gemini 3.8 Flash runs ended in error (harness timeout) and stopped (7 timeouts at 60 s).
  The diagnostic found it unavailable. Totals: 4 runs, 56 requests, 157,147 budget tokens, $0.
- **Reliability (reviewer, qualitative; exact counts not certified):** recorded in `blind/scores.md`.
- **Builder per-claim inventory** against the outbound contexts: `unblinded/claims_inventory.md`. It is not independent and
  not certified. In brief:
  - A's faults are unlabelled invented workspace and commercial specifics: products, a guarantee, durability figures,
    geography, and SR shoot dates against rule 7.
  - B's faults are technical errors (V4 inversion, lens equivalence, a likely-wrong platform-length claim), a food menu
    invented for a bike shop, and emoji.
- **App-check gap found, not fixed:** the SR check tests only "null or ≥ today", not rule 7's "only when implied", so
  A's invented dates passed.
- **Selection rule (§11.4, applied unchanged):** no candidate passes Q1, so no free runtime is adopted. Groq stays the
  default until the founder decides between §11.3 (a) a paid API with approved spend and (b) the manual bridge. Data terms
  and reliability tie-breaks do not apply, because nothing passed.
