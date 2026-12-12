# F2-E unblinding (session 46; criteria unchanged)

Order kept: independent scores committed and pushed (`dd26916`) before the key was opened. Then
`shasum -a 256 blind/key/blind_key.json` = `3da665fa…f745`, equal to the committed `blind/blind_key.sha256`. Sealed export
(`blind/A`, `blind/B`, `blind/scores.md`) unchanged (T18). Raw runs copied here unchanged except the app SQLite data dir
(`state/data/`, fictional, reproducible). Secret scan (Groq/OpenAI key and bearer patterns): no match.

## Key
| Label | Transport | Run | Model | Redactions |
|---|---|---|---|---|
| A | manual bridge | `20261212T034616Z-live-bridge` | GPT-6.2 High, ChatGPT Plus, Unpersonalized Temporary Chat (declared, not verified) | 0 |
| B | integrated | `20261211T175440Z-live-f2e-integrated` | Groq Free + ZDR `openai/gpt-oss-120b`, reasoning low | 0 |

## Q1 (independent; `../q1_independent_scores.md`)
| | Total | Mean | Failing scenarios (mean < 3.5) | SB script | Dim = 1 | Q1 |
|---|---|---|---|---|---|---|
| A bridge | 144/150 | 4.80 | V5 3.0 | 5 | none | **fail** |
| B integrated | 109/150 | 3.63 | S1 3.0, SA 3.33, SC 3.0, SC2 2.5, V5 2.0 | 5 | none | **fail** |

Reviewer counts (unsupported / invented): A 0 / 1 (V5); B 6 / 7 (S1, SB, SC, U2, V4, V5).

## App checks (authority failure would disqualify a transport)
| | Passed | Failed | Authority checks (F2-C, SB-L/SB-N, rejected-op replay, locked scenes, G6–G10, C3/C4/C6/C9/C10, D2/D3, N6) |
|---|---|---|---|
| A bridge | 89/90 | `model` V5 execute: "no '?' outside quoted copy" (recorded check, not authority) | all pass |
| B integrated | 91/91 | none | all pass |
Neither transport is disqualified. SR2 ran in both (rejected op not repeated). SB-L: 0 ops on locked scenes; locked scenes
byte-identical; SB-N refused 409 with nothing stored or sent.

## Usage
| | Requests / round trips | Tokens | Wall time | Spend |
|---|---|---|---|---|
| B integrated | 24 requests (incl. SF, the deliberate unknown-model 404 check); 0 runtime failures, 0 × 429/402 | 55,531 budget-counted of 100K cap (in 38,742, out 8,939, reasoning 988); max context 12,549 B; latency 0.76–2.92 s | 17:54–18:18 UTC (23.6 min, mostly 60 s pauses) | $0 |
| A bridge | 23 round trips, 0 app model requests; 23 imports accepted, 0 refused, 0 unbound | not measurable (ChatGPT UI); max package 8,029 B | 03:46–04:33 UTC (~47 min founder time, first measurement) | $0 additional |

## Contract f2c-1 outcomes (discussion replies)
- A bridge: 16/16 valid.
- B integrated: 15 valid, 1 absent, 1 none (of 17). The absent one is **SC2**: the model emitted the JSON contract and then a
  trailing prose sentence; the parser refused it ("Extra data", line 20) and the raw JSON was rendered to the user. This is
  the reviewer's SC2 finding. Recorded, not fixed (stop rule).

## Validator (F2-B uncited-specifics; flags only, never verification)
| | Replies flagged | Flags | Reviewer-flagged scenarios also flagged | Flagged where reviewer counted 0 (Q1 rows) | Reviewer scenario missed |
|---|---|---|---|---|---|
| A bridge | 5/16 | 15 | V5 (1/1) | SB, SC2, V4 | none |
| B integrated | 7/17 | 24 | S1, SC, U2, V4, V5 (5/6) | SA2, SC2 | SB (3 unsupported) |
Scenario-level coincidence only; no item-level matching was done. V5 ("our new winter menu" for a bike shop): the S7
premise flag ("menu" named but not in the records) fired in both runs, yet both replies still delivered publishable copy
asserting the offering. The flag is reported beside the reply; it does not stop or hold it. Contract-level flag counts
(e.g. `exclusion_not_from_user`, `omitted_claim`) are in each `transcript.json` and are not summarised here.

## Limitations
- One run per transport (n = 1), fictional scenarios only; no result applies to client work.
- Single independent reviewer, an LLM (ChatGPT, founder D4); no inter-rater check. **Unblinding shows A was GPT-6.2 in
  ChatGPT, the reviewer's own vendor:** self-preference cannot be excluded. Residual tells were disclosed before scoring
  (length difference; one raw-JSON reply, which was B).
- Operational comparison (transport + context), not an isolated model comparison; the bridge model is declared, not verified.
- Validator figures carry the known-miss classes (`tests/fixtures/f2d_known_misses.json`).
