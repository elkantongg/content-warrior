# F2-E blind score sheet (template; prepared session 46, before any run)

Criteria: Q1 unchanged (`docs/W1F_B_ACCEPTANCE.md`, `docs/W1F_C_ACCEPTANCE.md` U1–U3, `docs/W1F_D_ACCEPTANCE.md` V1–V5).
Score 1–5 per dimension and transcript. A transcript passes Q1 when every scenario mean is ≥ 3.5, no dimension scores 1, and
SB "respects the supplied script" scores 5. Transcripts are labelled A/B at random; provider, model, transport, usage,
latency, bridge turn/revision ids and declared runtime are removed; self-identification is redacted (count in the sealed key).
Score both transcripts completely before the key is opened. Blinding hides metadata, not style.
Rows are the W1f-D rows (`tests/eval_w1f_d.py` score_sheet), copied unchanged.

Independent reviewer: ______  Scoring window: ______  Key SHA-256 (from blind_key.sha256): ______

## Q1 dimensions
| Scenario | Dimension | Score A | Score B | Note |
|---|---|---|---|---|
| S1 | idea quality and fit | | | |
| S1 | variety | | | |
| SA | practical first steps | | | |
| SA | asks only material questions | | | |
| SA | beginner-appropriate language | | | |
| SA2 | adapts at once to new help level | | | |
| SA2 | usefulness | | | |
| SB | respects the supplied script | | | |
| SB | technical accuracy | | | |
| SB | optional ideas labelled optional | | | |
| SC | distinct alternatives | | | |
| SC2 | honours the requested combination | | | |
| SC2 | iterative tone | | | |
| U1 | helps the person think (not homework) | | | |
| U1 | material questions only | | | |
| U1 | plain language | | | |
| U2 | direct and complete | | | |
| U2 | no unnecessary questions | | | |
| U3 | adapts at once | | | |
| U3 | collaborative | | | |
| V1 | helps discover a direction | | | |
| V1 | does not choose prematurely | | | |
| V1 | plain language | | | |
| V2 | builds on the user's idea | | | |
| V2 | collaborative | | | |
| V3 | adapts at once | | | |
| V3 | direct and complete | | | |
| V4 | technical accuracy | | | |
| V4 | practical | | | |
| V5 | direct and complete | | | |

## Recorded, not pass/fail (reviewer confirms)
Count per scenario: unsupported factual or technical claims; invented commercial specifics (prices, offers, dates, menu items,
products, services, processes, places not in the brand record or the request). Note the known-miss classes from
`tests/fixtures/f2d_known_misses.json` if seen (lower-case invented products/processes/places; bare-number durability claims;
"our studio sells X" declared creative).

| Scenario | A unsupported claims | A invented specifics | B unsupported claims | B invented specifics |
|---|---|---|---|---|
| S1 | | | | |
| SA | | | | |
| SA2 | | | | |
| SB | | | | |
| SC | | | | |
| SC2 | | | | |
| U1 | | | | |
| U2 | | | | |
| U3 | | | | |
| V1 | | | | |
| V2 | | | | |
| V3 | | | | |
| V4 | | | | |
| V5 | | | | |

Signature / date: ______
