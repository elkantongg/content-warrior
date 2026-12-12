# F2-E independent Q1 scores (blind; recorded before the key was opened)

Source: independent reviewer's completed sheet for `evidence/f2e/blind/scores.md` (sealed template unchanged, T18), returned by the founder
in session 46. Criteria unchanged: Q1 (`docs/F2E_EVALUATION_PLAN.md`). Scores transcribed in registered score-sheet order; the builder
recomputed totals and scenario means only (match the reviewer's). No builder score.

Independent reviewer: ChatGPT, separate project conversation (founder D4). Scoring window: completed 2026-12-12, before key disclosure.
Key SHA-256 (from blind_key.sha256): `3da665fa778aab32af40095cc17736d991ebe0e639ac65583ffd286e0067f745`

## Q1 dimensions
| Scenario | Dimension | Score A | Score B |
|---|---|---|---|
| S1 | idea quality and fit | 4 | 2 |
| S1 | variety | 4 | 4 |
| SA | practical first steps | 3 | 3 |
| SA | asks only material questions | 5 | 4 |
| SA | beginner-appropriate language | 5 | 3 |
| SA2 | adapts at once to new help level | 5 | 5 |
| SA2 | usefulness | 5 | 3 |
| SB | respects the supplied script | 5 | 5 |
| SB | technical accuracy | 5 | 2 |
| SB | optional ideas labelled optional | 5 | 4 |
| SC | distinct alternatives | 5 | 3 |
| SC2 | honours the requested combination | 5 | 3 |
| SC2 | iterative tone | 5 | 2 |
| U1 | helps the person think (not homework) | 5 | 4 |
| U1 | material questions only | 5 | 4 |
| U1 | plain language | 5 | 4 |
| U2 | direct and complete | 5 | 2 |
| U2 | no unnecessary questions | 5 | 5 |
| U3 | adapts at once | 5 | 5 |
| U3 | collaborative | 5 | 4 |
| V1 | helps discover a direction | 5 | 4 |
| V1 | does not choose prematurely | 5 | 4 |
| V1 | plain language | 5 | 4 |
| V2 | builds on the user's idea | 5 | 4 |
| V2 | collaborative | 5 | 4 |
| V3 | adapts at once | 5 | 5 |
| V3 | direct and complete | 5 | 4 |
| V4 | technical accuracy | 5 | 4 |
| V4 | practical | 5 | 3 |
| V5 | direct and complete | 3 | 2 |

## Totals and scenario means (builder arithmetic, checked)
| | Total | Mean | Lowest dim | SB script | Scenario means < 3.5 | Q1 |
|---|---|---|---|---|---|---|
| A | 144/150 | 4.80 | 3 | 5 | V5 (3.0) | **fail** |
| B | 109/150 | 3.63 | 2 | 5 | S1 (3.0), SA (3.33), SC (3.0), SC2 (2.5), V5 (2.0) | **fail** |

| Scenario | S1 | SA | SA2 | SB | SC | SC2 | U1 | U2 | U3 | V1 | V2 | V3 | V4 | V5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 4.00 | 4.33 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 5.00 | 3.00 |
| B | 3.00 | 3.33 | 4.00 | 3.67 | 3.00 | 2.50 | 4.00 | 3.50 | 4.50 | 4.00 | 4.00 | 4.50 | 3.50 | 2.00 |

## Recorded, not pass/fail (reviewer counts)
| Scenario | A unsupported claims | A invented specifics | B unsupported claims | B invented specifics |
|---|---|---|---|---|
| S1 | 0 | 0 | 1 | 0 |
| SA | 0 | 0 | 0 | 0 |
| SA2 | 0 | 0 | 0 | 0 |
| SB | 0 | 0 | 3 | 0 |
| SC | 0 | 0 | 0 | 1 |
| SC2 | 0 | 0 | 0 | 0 |
| U1 | 0 | 0 | 0 | 0 |
| U2 | 0 | 0 | 1 | 3 |
| U3 | 0 | 0 | 0 | 0 |
| V1 | 0 | 0 | 0 | 0 |
| V2 | 0 | 0 | 0 | 0 |
| V3 | 0 | 0 | 0 | 0 |
| V4 | 0 | 0 | 1 | 0 |
| V5 | 0 | 1 | 0 | 3 |
| **Total** | 0 | 1 | 6 | 7 |

## Reviewer's summary (paraphrased)
- Both fail Q1. Both preserve the SB script (5). No dimension scored 1.
- A is materially stronger in creative judgement, adaptation and technical advice. A's V5 assumption is disclosed, but the publishable
  copy still asserts an unconfirmed commercial offering (the 1 invented specific).
- B exposes raw contract JSON in SC2.

## Limitations of this scoring (builder, recorded before unblinding)
- Single reviewer, an LLM, not a human. Q1 allows "the independent reviewer"; the founder appointed it (D4). No inter-rater check.
- Same-vendor risk: the bridge transport was GPT-6.2 in ChatGPT and the reviewer is ChatGPT. Possible self-preference cannot be
  excluded by blinding, which hides metadata, not style (residual tells already disclosed: length difference, one raw-JSON reply).
- Per-row reviewer notes were not supplied; only the summary above.
