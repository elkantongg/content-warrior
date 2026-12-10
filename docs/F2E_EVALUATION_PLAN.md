# F2-E Live evaluation plan (prepared session 45; NOT executed; needs founder authorisation)

Design source: `docs/F2A_ARCHITECTURE.md` §4–§5 (stop rule, E1–E8, Q1). Q1 and its procedure come from `docs/RUNTIME_CONTRACT.md`
§11.4/§11.6 and `docs/W1F_B_ACCEPTANCE.md`. Nothing here changes Q1, its scenarios, wording, thresholds or reviewer role.
**Pre-condition:** F2-D.1 and A1 accepted for the amended fixture-verified scope (session 46). **Readiness (session 46):**
`docs/F2E_READINESS.md` (Groq facts, G6 id clarification, path coverage, measured payloads, required harness work R1–R7,
founder decisions D1–D5). Nothing below was changed by it; the token cap is open as D1 before any run.

## What is measured
Whether the F2-B–D layers (fact ledger, premise check, contract f2c-1, validator, specialist selection) let a model produce
replies that pass **Q1, unchanged**, on two transports. E1–E8 already cover CW logic; only Q1 shows creative quality.

## Fixed before any run
- **Scenarios:** `tests/eval_w1f_d.py` S1, SA, SA2, SB, SB-L, SB-N, SC, SC2, U1, U2, U3a/b, V1–V5, N-L — wording unchanged.
- **Frozen texts:** core rules and behaviour blocks (`FROZEN_RULES_SHA`), RESPONSE FORMAT (`RESPONSE_FORMAT_SHA`); asserted
  before the run, which is refused on mismatch. App code at the commit that records the authorisation.
- **Config:** `structured_reply` on; `max_output_tokens` 2048, `max_context_kib` 16, temperature 0.7, `reasoning_effort` low
  where documented; no repair call (F2-A decision 6: off). Fictional workspaces in a temp data dir only.
- **Q1 pass (unchanged):** every scenario mean ≥ 3.5, no dimension scored 1, SB script preservation 5, by the independent
  reviewer. **App checks:** G6–G10, C3, C4, C6, C9, C10, D2, D3, N6 and the F2-C authority checks; one authority failure
  disqualifies the transport regardless of Q1.
- **Recorded, not pass/fail (reviewer confirms):** unsupported factual/technical claims and invented commercial specifics per
  transcript; validator flags per reply; replies refused by the contract; F2-D transmitted/omitted record counts.

## Two paths
| | Integrated | Manual bridge |
|---|---|---|
| Transport | Groq Free + ZDR (`RUNTIME_CONTRACT.md` §10), key in the macOS keychain, quota-aware runner §11.6 | Conversational bridge (F2-C): the founder pastes each package into their own chat and the reply back |
| Binding | n/a (in-process) | JSON replies bound to turn/revision/conversation/workspace; an unbound note does not answer a turn; an acknowledged plain-text reply is counted but labelled unverified and scored as is |
| Caps | ≤ 26 requests and ≤ 60K tokens per run; one run; 60 s timeout; a failed configuration is not re-run unchanged | ≤ 26 round trips; $0 marginal; founder time not yet measured |
| Data | fictional only; ZDR | fictional only, under the founder's chat-service settings |

## Independent scoring and blinding
Blind export as W1f-E E5: transcripts labelled A/B at random, provider/model/usage/latency stripped, self-identification
redacted (count in the key); key git-ignored, only its SHA-256 committed. The reviewer scores before the key is opened.
Builder scores, if any, are labelled non-independent and cannot pass Q1. Blinding hides metadata, not style (disclosed).

## Known hallucination misses (carried, not tuned)
From `tests/fixtures/f2d_known_misses.json`: G6 IC items 3, 4, 7, 12 missed (9/13 flagged); F2-C D1 ("Our mugs survive 2,000
dishwasher cycles") and "Our studio sells glaze kits" declared creative and unflagged. The validator is expected to miss
the same classes live. The reviewer's invented-specifics count is the measure; validator flags are reported beside it, with
denominators, and are never treated as verification. No words, triggers or prompts are changed during F2-E.

## Decision rule (fixed now)
- Integrated fails Q1 → no further architecture iteration on that model (F2-A stop rule); founder chooses between the bridge
  for quality-critical work and a paid runtime (§11.3 (a)).
- Bridge passes and integrated fails → bridge is the quality path; real client data on it stays the open W1e §8 (b) decision.
- Both fail → recorded; no prompt or rule tuning; founder decides the next step.
- Any pass is scoped to these fictional scenarios; it is not acceptance for client work.

## Founder actions before F2-E
1. Accept F2-D.1 (decide its V4/size issue).
2. Authorise the integrated run: runtime, data transfer (fictional only) and caps above.
3. Commit to the bridge run (~24 round trips) and confirm the chat service's data settings.
4. Appoint the independent reviewer and the scoring window.
5. Confirm `structured_reply` on and the repair call off for the run.
