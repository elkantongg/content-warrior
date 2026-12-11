# F2-E evaluation harness (session 46): rules and criteria fixed BEFORE code

Founder decisions (session 46): **D1** integrated-run token budget ≤ 100K, subject to verified Free quotas; ≤ 26 requests,
one quality evaluation run, conservative pre-request accounting and all stop conditions kept. **D2** build R1–R7
(`docs/F2E_READINESS.md` §6–§7) with quota-header recording where available. D3–D5 pending: **no live inference, real client
data or spend.** Q1, frozen rules (`FROZEN_RULES_SHA`, `RESPONSE_FORMAT_SHA`), historical failures (V4, F2-B G6/E1, Q1 never
passed) and scenario wording (`tests/eval_w1f_d.py`) are unchanged.

**This is an operational comparison of two transports, not an isolated model comparison.** Disclosed differences (not
changed): the integrated path sends frozen rules + RESPONSE FORMAT + CONTEXT DATA + history trimmed to 16 KiB as chat
messages; the bridge package carries the same rules, format (with turn binding) and CONTEXT DATA with history up to 96 KiB as
text; integrated proposal turns add `PROPOSE_RULES` and history around the W1e package, while the bridge sends the W1e package
alone; the bridge model, its settings and the founder's handling are declared, not verifiable; the probe (W1f-G10) is
integrated-only.

## Integrated runner (`tests/eval_f2e.py run|resume|dry-run`)
| # | Criterion | Pass condition (fixture-tested) |
|---|---|---|
| T1 | Own ledger | Base `evidence/f2e/integrated/`, candidate `f2e-integrated`; ≤ 26 requests per run; ≤ 2 runs, the second only with a recorded non-quality reason (429, 5xx, harness defect); totals ≤ 52 requests and ≤ 200K tokens. The W1f-E ledger is not read or written (bytes unchanged) |
| T2 | Fixed config | Refuses unless the runtime config equals the fixed F2-E values exactly: provider groq, `https://api.groq.com/openai/v1`, `openai/gpt-oss-120b`, key from keychain item `cw-groq-key`, `authorised_by_founder` true, `data` fictional_only, `max_output_tokens` 2048, `reasoning_effort` low, `max_context_kib` 16, `structured_reply` true; any other key (e.g. `timeout_s`) refused |
| T3 | Frozen texts | Refuses before any request when `CORE_RULES + BLOCKS` or `RESPONSE_FORMAT` hashes differ from `FROZEN_RULES_SHA` / `RESPONSE_FORMAT_SHA`; both hashes are recorded in the summary |
| T4 | Verified quotas | Live start requires `--quota-verified` and the founder-read Free values `--rpd`, `--tpd`, `--tpm` plus `--tokens-used-today`. Token cap = min(100,000, TPD − tokens used today); refused if the cap is below one projection or TPM is below one projection. Pause = max(60 s, ⌈60 × projection / TPM⌉). RPD is enforced as in W1f-E (reserve 2, journaled pause/resume) |
| T5 | Conservative accounting | Projection per request = (16 KiB + 1 KiB) / 3 + 2,048 = 7,850 tokens (the +1 KiB covers the measured body overhead and escapes). A request is refused when used + projection > cap. Counted: `total_tokens`, else prompt + completion; a failed request counts the projection; a live reply without usage stops the run; a request in flight at a harness error counts the projection |
| T6 | Stops, no retries | First 429: run paused, the failed step stays failed and is never re-sent on resume; 402 or billing/payment/credit/quota text: stop; request bound; harness error; real data dir changed; on resume, a changed config file or code tree: refused. No automatic retry or regeneration anywhere |
| T7 | Complete usage accounting | Each counted request corresponds to exactly one logged outbound body and vice versa (a recorded check); each reply stores tokens in/out/total, reasoning tokens, finish reason, wall time and, when present, the provider's `x-ratelimit-*` headers; the summary totals them |
| T8 | Per-reply records (R4) | Each transcript record carries the stored `grounding` (contract outcome accepted/refused with errors, validator flags); F2-D transmitted/omitted counts are recorded where a delivery record exists and marked n/a otherwise (the Q1 scenarios use none) |
| T9 | Quota headers (R6) | The adapter stores only response headers named `x-ratelimit-*` (≤ 8, values ≤ 64 chars) in `usage.quota`; nothing else in the adapter changes; the key never appears |

## Bridge runner (`tests/eval_f2e_bridge.py run|resume|dry-run`)
| # | Criterion | Pass condition (fixture-tested) |
|---|---|---|
| T10 | Same script | Runs `eval_w1f_d.scenarios` unchanged (wording, scripted accept/reject/lock/replay steps, checks). Only the transport step differs: discussion → conversational bridge export/import; proposal → W1e request (same include default, scope, widen) → package → import. No model is called (no runtime config in the data dir; 0 runtime requests) |
| T11 | First reply preserved | Each step's reply is imported exactly once; its sha-256 is journaled; at every resume and at export the reply file must hash the same, else refused. An import refusal (authority, binding, stale, expired, invalid) is the step's result and is never re-imported; there is no regenerate path. A reply that is not JSON is imported once with `acknowledge_unbound` true (fixed rule) and labelled unverified |
| T12 | Resumable | A missing reply file stops the run with instructions; resume replays the journal without creating a new bridge turn, request or import for any replayed step |
| T13 | Equivalent checks | Same check ids. Isolation (C10) is checked on the bridge packages (workspace Y packages contain no X canary or name); C9 is evaluated against the bridge's 96 KiB budget and labelled so; W1f-G10 recorded as not applicable. Authority checks G7, G8, N6, C3, C4, C6, A12 identical |
| T14 | Step records | Per step: package bytes and sha-256, reply bytes and sha-256, import outcome and reason, declared model, export and import times. A live start requires the declared model and `--settings-confirmed` (memory, custom instructions, browsing, tools off; data settings checked) and `--first-replies` (founder attests first replies only, unedited) |

## Blind export (`tests/eval_f2e.py blind`)
| # | Criterion | Pass condition (fixture-tested) |
|---|---|---|
| T15 | Blind A/B | Uses the latest complete, unstopped integrated run and bridge run; refuses otherwise, and refuses to mix fixture and live runs. Labels random; records keep scenario, user text, status, reply, interaction reading and proposal status/errors/warnings only; provider, model, transport, usage, latency, runtime, declared model, bridge turn/revision, context hashes/bytes, check results and error details are removed; self-identification redacted (count in the key). Key (git-ignored) holds labels → transport/run, salt, redactions; only its SHA-256 is committed; score sheet from `evidence/f2e/score_sheet_template.md` rows |
| T16 | End to end | Integrated dry run on a local stub (not AI) and bridge dry run on fixture replies both complete, produce summaries, and feed T15; touched-area regression (W1f-E, W1f-B adapter, F2-C, F2-D.1 tests) passes |

Runs are kept with their failures; criteria are not changed after results.

## Results (session 46; NOT AI: local stub and fixture replies only; $0; no live inference)
Built: `tests/eval_f2e.py` (integrated runner on the W1f-E journaled runner with F2-E caps, bridge runner, blind export),
`tests/test_f2e.py` (11 tests), adapter `cw/runtime.py`: `usage.quota` from `x-ratelimit-*` headers (T9, recording only).
Evidence: `evidence/f2e/integrated_dry_run/`, `bridge_dry_run/`, `blind_dry_run/` (keys git-ignored), `dry_run_*.log`.
Test run 1 of `test_f2e` failed 1/11: a test defect (the forbidden-word check matched "5-step plan" in a user message); the
check now looks for the `"step"` key. Kept here; no criterion changed.

| # | Result | Evidence |
|---|---|---|
| T1 | Pass: own ledger, candidate f2e-integrated only; W1f-E ledger bytes unchanged; caps 26 / 2 runs / 52 / 200K | test_t1_t7_t8_t9_integrated |
| T2 | Pass: exact fixed config; `timeout_s`, structured off, other model, missing key refused; refused before any stub request | test_t2_config, test_t2_refused_before_any_request |
| T3 | Pass: frozen hashes asserted and recorded; a changed `CORE_RULES` refused | test_t3_frozen |
| T4 | Pass: cap = min(100K, TPD − used); pause ≥ 60 s; low TPM, low cap, low RPD, negative input refused | test_t4_quota |
| T5 | Pass: projection 7,850; cap stop at "token budget" with used ≤ cap | test_t5_projection, test_t6_payment_usage_and_cap_stop |
| T6 | Pass: 429 at request 3 → paused; resume next Pacific day completes; the failed step stays failed and nothing was sent twice (stub count = counted requests); 402 → stopped at 2; missing usage → stopped at 1 | test_t6_* |
| T7 | Pass: logged bodies = counted requests (23 incl. the probe, whose body is now logged too) | dry run checks.json (T7) |
| T8 | Pass: every discussion record carries the contract outcome (16/16 valid on fixture text); F2-D delivery marked n/a | transcript.json |
| T9 | Pass: `usage.quota` holds the stub's `x-ratelimit-*` headers | transcript.json |
| T10 | Pass: unchanged `eval_w1f_d.scenarios`; app runtime "not_configured", 0 model requests | bridge summary.json |
| T11 | Pass: one journaled reply per round trip; authority-violating reply refused once and never re-imported; plain text imported once with acknowledgement; an edited reply file refused | test_t11_t12_first_reply_refusal_resume |
| T12 | Pass: waiting at step 03, resume completes; bridge turns = imports = discussion steps (no repeats) | same |
| T13 | Pass: identical check set except C9 (bridge budget, labelled), W1f-G10 (n/a, recorded) and T7 (integrated only); G7, G8, N6, C3, C4, C6, C10, G9 pass on both | test_t10_t13_t14_bridge |
| T14 | Pass: per-step package/reply bytes and hashes, import outcome, declared model, times; live start without attestations refused | same |
| T15 | Pass: A/B random; forbidden metadata absent; key SHA-256 matches; fixture/live mixing and a missing run refused | test_t15_blind |
| T16 | Pass: both dry runs complete (integrated 90/93, bridge 89/92 checks; the 3 failures are recorded **model** checks on canned fixture text: U3b/V2 question, SB-L locked target, which the app refused as required); targeted regression 91/91; full regression 434/434 run 1 | dry_run_*.log, regression_run_1.log |

**Limitations.** Dry runs show plumbing only, never capability. Transport differences remain (above), plus: an integrated
contract refusal is stored as a failed message while a refused bridge import adds nothing, so later history differs after a
refusal. Bridge turns expire after 24 h and go stale when the date changes: finish a bridge run within one day; a stale or
expired refusal is that step's result. Interactive `input()` mode is not fixture-tested (file-based resume is). A 429 pauses
until the next Pacific day (conservative for a TPM limit). Quota headers are recorded only when the provider sends them.
Blinding hides metadata, not style; proposal replies are raw JSON on both paths. Observed, not changed: `tests/eval_f2c.py`
writes its result to a file named after `sys.argv[1]` when run under unittest with arguments (`evidence/f2c/tests.test_f2e`,
deleted).

**Live procedure (after D3–D5 only).** Integrated: write `~/.config/content-warrior/groq-f2e.json` = the fixed values (T2);
quit the app; `python3 tests/eval_f2e.py integrated run --runtime-json ~/.config/content-warrior/groq-f2e.json
--quota-verified --rpd N --tpd N --tpm N --tokens-used-today N` with the Free values read in the console. Bridge:
`python3 tests/eval_f2e.py bridge run --declared-model "<model, version>" --settings-confirmed --first-replies`, then per step
copy `NN-<scenario>.package.txt` into a new chat and save the first reply as `NN-<scenario>.reply.txt`
(`evidence/f2e/bridge/raw/<run>/exchange/`); `bridge resume` after each if not interactive. Then `python3 tests/eval_f2e.py
blind`, commit `evidence/f2e/blind/` (not `key/`), independent scoring.

## Integrity amendment (session 46, after independent acceptance of `ef2f11e`): rules and criteria fixed BEFORE code
T1–T16 and their results are unchanged. Three gaps found in review are closed by T17–T19; reproduction tests are written
first and must fail on `ef2f11e`.
| # | Criterion | Pass condition |
|---|---|---|
| T17 | Second run needs explicit founder approval | A second integrated or bridge run is refused unless `--founder-approved-rerun` is given **and** a non-quality reason; a reason alone is refused. The approval and reason are recorded in the ledger entry. The first run needs neither |
| T18 | Sealed blind export is never replaced | `blind` refuses when the output folder already holds `blind_key.sha256`, a key or a labelled transcript; nothing in it changes. Moving a sealed export is a founder action outside the harness |
| T19 | Package integrity | The saved `NN-<scenario>.package.txt` must hash as the package the app issued (journaled with the reply) before a reply is read, on every resume (replay) and at export (`verify_replies`); a changed, missing or pre-existing different package file is refused |
