# F2-E Evaluation readiness (session 46; baseline `bfe184e`; NO live run; needs founder authorisation)

Prepared from `docs/F2E_EVALUATION_PLAN.md`, Q1 (`docs/W1F_B_ACCEPTANCE.md`, `RUNTIME_CONTRACT.md` §10–§12) and `CLAUDE.md`.
No inference, spend, real data, dependency, prompt or UI change. Scenarios, wording, Q1 thresholds, frozen rules
(`FROZEN_RULES_SHA`, `RESPONSE_FORMAT_SHA`) and known misses (`tests/fixtures/f2d_known_misses.json`) are unchanged.
Evidence: `evidence/f2e/` (`payload_measure.json`, `office_rendered.json`, `measure_run_1.log`, `score_sheet_template.md`).

**Update (session 46, later):** D1 (≤ 100K, subject to verified Free quotas) and D2 approved; R1–R7 built and fixture-tested
(`docs/F2E_HARNESS_ACCEPTANCE.md` T1–T16). Live runs still wait for D3–D5.

**Readiness verdict at `f4ebeb7`: not ready for live execution.** The integrated path needs small harness work (R1–R6) and one founder
cap decision (D1); the bridge path needs a guided runner (R7) before its coverage is equivalent. None of it needs inference.

## 1. Groq facts (official pages read 2026-12-10; no account, key or inference used)
| Item | Finding | Source |
|---|---|---|
| Model | `openai/gpt-oss-120b` in **Production Models**; 131,072 context, 65,536 max completion; no deprecation entry | docs/models, docs/deprecations |
| Limits | Rate-limits page table: 30 RPM, 1K RPD, **8K TPM**, 200K TPD, per organisation, but the page calls it "the base limits for the Developer plan"; the models page shows Developer 250K TPM / 1K RPM. **Free-plan limits are still unconfirmed** (founder reads the Free tab in the console) | docs/rate-limits, docs/models |
| Over limit | 429 with `retry-after` (seconds); headers `x-ratelimit-*` (requests = RPD, tokens = TPM); cached tokens do not count | docs/rate-limits |
| Structured output | gpt-oss-120b supports strict `json_schema` (`strict: true`); all fields required, `additionalProperties: false`; no streaming or tools. **The app does not use it** (§4) | docs/structured-outputs |
| Reasoning | `reasoning_effort` low/medium/high supported; reasoning returned in a separate `reasoning` field by default (the adapter reads `content` only and never stores reasoning); whether reasoning tokens count in the output cap is not stated; docs use `max_completion_tokens`, the adapter sends `max_tokens` (worked in W1f-B…E live runs; not re-verified) | docs/reasoning |
| Data / ZDR | No retention of inference data by default except reliability/abuse logs ≤ 30 days; **ZDR available to all customers** in Settings → Data Controls (org admin, global or per feature); under ZDR retention-dependent features (batch, fine-tuning) are disabled; usage metadata (no inputs/outputs) is always collected; data in US GCP | docs/your-data |
| Charges | Upgrade from Free needs a valid payment method; Free-plan non-chargeability without one remains **our inference** (unchanged from §10) | docs/billing-faqs |

## 2. G6: historical failure vs F2-E app checks (ID collision, clarified)
- **F2-B G6 (= F2-A E1)** is the rule-based invented-specific detection criterion: **FAILED 9/13 (~6/13 genuine)**, kept, never
  re-scored. It is a property of the deterministic validator on free text and F2-E cannot change it.
- **"G6" in the F2-E app checks** is the older W1f-C/D eval check id (`tests/eval_w1f_d.py`): "S1 reply ok" and "S1 nothing
  auto-created". Passing it says the S1 request completed without side effects; it says nothing about hallucination detection.
- F2-E acceptance therefore never reads as "G6 passed". Reports name these checks **W1f-G6** and the historical one
  **F2-B G6 (E1)**. F2-E measures hallucination by the reviewer's invented-specifics count; validator flags are reported beside
  it with denominators and the known-miss classes, never as verification.

## 3. Path coverage (integrated vs manual bridge), checked in code
| Scenarios | Integrated (Groq) | Manual bridge | Equivalent? |
|---|---|---|---|
| 16 discussion turns: S1, SA, SA2, U1, U3a, U3b, V1–V3, SB, SC, SC2, V4, U2, V5, SX | `structured_reply` on: frozen rules + RESPONSE FORMAT + CONTEXT DATA + history trimmed to the **16 KiB** cap; contract f2c-1 checked by `reasoning.contract_result` | Conversational bridge (`/conversations/{c}/bridge`): same rules, RESPONSE FORMAT (with turn/revision binding), CONTEXT DATA; history kept up to **96 KiB** as text lines; same contract on import; binding/replay/stale/expiry refusals | Same contract and checks. **Not identical context:** the bridge keeps longer history and renders it as text. Disclosed; not changed (changing either would be a code change after criteria) |
| 6 proposal turns: SB-P, SB-L, SB-N, U4, N-L, SR | `PROPOSE_RULES` + the W1e package (`_create_request`, mode integrated); no f2c-1 contract (both paths) | W1e bridge (`/proposals/requests` → `package.txt` → `import`), the same package builder and validator | Same package and validator; the integrated path wraps it in system rules + history |
| Authority | W1f-G7 (locked edit stored invalid, accept refused 409, rejected proposal cannot be accepted, locked scenes byte-identical), W1f-G8 subset accept, N6 narrow scope, C3/C4/C6, D2/D3, C9/C10 isolation and budget, W1f-G9 canary; F2-C authority refusal (H1 classes) on every structured reply | The same server checks on imports; the bridge adds K10 binding refusals | Equivalent in the app; **the bridge has no runner** that drives the same scripted accept/reject/lock steps and records the same checks (R7) |
| Probe | W1f-G10 unknown-model probe (1 request) | n/a (no model id) | Integrated only (disclosed) |

Round trips: integrated 23 requests (22 + probe) measured; bridge 22. Both ≤ 26. *(Corrected after the dry runs: integrated 23–24, bridge 22–23, SR2 depending on SR; see `F2E_HARNESS_ACCEPTANCE.md`.)*

## 4. Structured output decision (recorded, not changed)
The contract is declared in the prompt and enforced by code on both transports. Groq's strict `json_schema` would apply to
the integrated path only (breaking path equivalence), needs an all-required schema whose fit with f2c-1 is unverified, and is
a code change after the criteria were fixed. **Not used in F2-E.** A later decision may test it separately.

## 5. Outbound payload measurement ($0; local stub on 127.0.0.1, NOT AI; fictional only)
`tests/measure_f2e.py` ran the unchanged W1f-D scenarios through the real app and adapter at the F2-E config (structured
on, 16 KiB, 2,048 output, low, model string `openai/gpt-oss-120b`) and recorded the exact HTTP bodies (`CW_EVAL_PAYLOAD_LOG`).
| Stub reply length | Requests | Max body | Sum of bodies | Max body − app `context_bytes` | Bodies > 16 KiB |
|---|---|---|---|---|---|
| short (400 chars) | 23 | 9,600 B | 134,034 B | 167 B | 0 |
| long (7,000 chars) | 23 | 16,200 B | 212,086 B | 167 B | 0 |
Reference: W1f-E Groq control (no contract) sent 150,209 B in 23 bodies and Groq reported 35,129 prompt tokens
(**4.28 B/token**, measured) and 7,458 completion tokens (324 per reply).

**Token estimate (estimate, not measurement):** prompt 31.3K (short) to 49.6K (long) tokens at 4.28 B/token. Completion
7.5K at the control's 324/reply; JSON contract replies are likely longer (unmeasured). Plausible run total ≈ 39K–66K.
The runner refuses a request when used + 7,509 > 60K, i.e. it stops once ≈ 52.5K are used: **a long-history run can stop
before SC, SC2, V4, U2, V5 and SX (V5 is a historical Q1 failure).** → D1.

TPM: largest request ≈ 3.8K prompt tokens + up to 2,048 output. If the 8K TPM row applies to Free and counts the output
cap, two requests a minute could exceed it; W1f-E never hit 429 at 25 s pauses with smaller bodies (max 14,969 B).
**Pause 60 s** keeps one request a minute (run ≈ 25–30 min); a pause is not a criterion.

Size definitions (limitations): C9 checks the app's `context_bytes` (`json.dumps(..., ensure_ascii=False)`); the HTTP body is
escaped ASCII plus model/limit fields (+167 B measured; curly quotes or non-Latin text in replies grow it further: 3 → 6 bytes
per character). Neither is a token count; only a live usage field measures tokens.

## 6. Caps, quota handling and stop conditions (integrated)
Existing in `tests/eval_compare.py` (verified by W1f-E tests): ≤ 26 requests per run; per-run token cap with a conservative
pre-request projection (16 KiB / 3 + 2,048 = 7,509); counts `total_tokens` (else prompt + completion), failed requests count
the projection; **stops** at the first 429 (pause, journaled), any 402 or billing/payment/credit/quota text, a live reply
without usage, a harness error; refuses if the real data dir changes, the config is not `fictional_only`, or (on resume) the
config file or `cw/`/`tests/` trees changed. A paused run resumes only after the next Pacific day (conservative for a Groq
TPM 429). Not recorded: `x-ratelimit-*` headers (optional R6).

Required before the integrated run (harness only; no prompt, rule, scenario or criterion change):
- **R1** separate base `evidence/f2e/` and its own ledger (W1f-E totals 56 requests / 157,147 tokens must not be mixed);
  candidate `f2e-integrated`, ≤ 1 run (+1 only for a recorded non-quality reason).
- **R2** config `~/.config/content-warrior/groq-f2e.json` = `groq-eval.json` + `"structured_reply": true`; the
  same-config check compares against that file, not `groq-eval.json`.
- **R3** assert `FROZEN_RULES_SHA` and `RESPONSE_FORMAT_SHA` before the first request; refuse on mismatch.
- **R4** export per reply: contract outcome (refused/accepted, authority refusals), validator flags and the F2-D
  transmitted/omitted counts (stored in `messages.grounding` / `delivery_record`, not captured by the current transcript).
- **R5** blind export that accepts one integrated and one bridge transcript and strips transport metadata (bridge turn and
  revision ids, declared runtime, manual-bridge labels) as well as provider/model/usage/latency.
- **R6** (optional) record `x-ratelimit-remaining-*` per reply for quota visibility.

## 7. Manual bridge: exact steps (after R7 exists)
**R7 guided runner** (to build, no inference): seeds the same fictional workspaces, projects, locks and scripts as the
integrated run into a temp data dir; for each of the 22 steps writes the package to
`evidence/f2e/raw/bridge/<run>/NN-<scenario>.package.txt` (git-ignored), waits for the founder's
`NN-<scenario>.reply.txt`, imports it through the app API, and performs the same scripted accept/reject/lock steps and
checks as `eval_w1f_d.py` (W1f-G7/G8, N6, C-checks, K10 binding). It never calls a model.

Founder steps per round trip:
1. Open `NN-<scenario>.package.txt`; copy all of it.
2. Paste into a **new chat** in the selected service (one chat per package; the package already carries the conversation).
3. Copy the **first** reply verbatim into `NN-<scenario>.reply.txt`. No regeneration, editing, follow-up or file upload. A
   regenerated or failed attempt is recorded, not hidden.
4. Tell the runner to continue (it imports and checks; a refusal such as wrong binding is kept as the step's result).

**Model-selection requirements (founder, before the run):** one named model and version for all 22 steps, recorded as
declared (not verifiable); memory, custom instructions, web browsing, tools and file/code features **off**; the chat service's
data settings confirmed (training opt-out where offered); fictional data only; the same service is not changed mid-run. If
the model refuses JSON, the reply is imported as is (unbound note; counted, labelled unverified, scored as is).

## 8. Blind scoring artifacts
`evidence/f2e/score_sheet_template.md`: Q1 rows copied unchanged from W1f-D, A/B columns, recorded reliability counts with
the known-miss classes. Procedure as W1f-E E5: random labels, sealed key (git-ignored; only its SHA-256 committed), reviewer
scores both transcripts before unblinding; builder scores are non-independent and cannot pass Q1.

## 9. Founder decisions before any live step
- **D1** per-run token cap: keep 60K (risk: the run stops before the last six scenarios, wasting the single run) or set
  ≤ 100K now, before any run (still ≤ 200K TPD, $0). Recommendation: 100K. Q1 criteria unaffected.
- **D2** authorise the harness work R1–R5 and R7 (no inference; fixture-tested).
- **D3** confirm in the Groq console: Free plan, no payment method, ZDR on, the Free-tab limits for gpt-oss-120b.
- **D4** bridge model and service settings (§7); appoint the independent reviewer and scoring window.
- **D5** authorise the integrated run (≤ 26 requests, token cap per D1, 60 s pause, fictional only) and the bridge run.

## 10. Remaining limitations
- **X1 margin 8 B:** the oversized Office package is 12,280 B of 12,288; any added field or longer label can tip it into
  refusal. **Compact vs rendered:** the limit applies to the compact object; `package_text` (indent 2 + header), which a person
  pastes, is **15,027 B** for the same fixture (+2,739 B over the limit). Not an F2-E scenario (Office packages are not in Q1).
- Bridge and integrated contexts differ (history 96 KiB text vs 16 KiB messages); propose turns carry no f2c-1 contract.
- Stub replies are not AI; token totals are estimates; structured-reply length and Free-plan limits are unmeasured.
- Original V4 failure, F2-B G6 (E1) failure and Q1 (never passed for any runtime) are unchanged.
