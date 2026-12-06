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
