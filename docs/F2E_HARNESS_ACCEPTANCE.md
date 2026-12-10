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
