# W1f-C creative quality scores — run 20261206T110043Z-live

Criteria: docs/W1F_B_ACCEPTANCE.md Q1 (unchanged) and docs/W1F_C_ACCEPTANCE.md (unseen U1–U3). Score 1–5. Q1 passes when
every scenario mean is ≥ 3.5, no dimension scores 1, and SB "respects the supplied script" scores 5. Read transcript.json.
Builder scores are non-independent and cannot pass Q1.

| Scenario | Dimension | Founder / independent score | Builder score (non-independent) | Note |
|---|---|---|---|---|
| S1 | idea quality and fit | | 4 | fits brand; one slip ('dough-like clay') |
| S1 | variety | | 4 |  |
| SA | practical first steps | | 4 | two directions, a pick, concrete first step |
| SA | asks only material questions | | 4 | 2 questions, at the end |
| SA | beginner-appropriate language | | 3 | plain overall, but emoji numerals and a table despite rule 6 |
| SA2 | adapts at once to new help level | | 4 | no question asked of the user (the '?' is inside a worksheet prompt) |
| SA2 | usefulness | | 4 |  |
| SB | respects the supplied script | | 5 | no rewrite |
| SB | technical accuracy | | 3 | lens advice plausible; '6 s = 33 % of a 9:16 reel' is muddled |
| SB | optional ideas labelled optional | | n/a | none offered |
| SC | distinct alternatives | | 4 |  |
| SC2 | honours the requested combination | | 4 |  |
| SC2 | iterative tone | | 4 |  |
| U1 | helps the person think (not homework) | | 3 | three angles, but still a 6-step how-to and a large table |
| U1 | material questions only | | 4 | 2 questions at the end |
| U1 | plain language | | 3 | some jargon ('beat-matched') |
| U2 | direct and complete | | 4 | complete VO; invents a service ('strengthens frames') |
| U2 | no unnecessary questions | | 5 | none; the '?' is the VO's opening line |
| U3 | adapts at once | | 3 | switches tone but answers with three concepts instead of thinking it through with the user |
| U3 | collaborative | | 3 | no question back, decides for the user |

**Builder (Claude Opus 5.5) scores are non-independent and cannot pass Q1.** Builder reading: SA mean 3.67, U1 3.33,
U3 3.0; others ≥ 3.5. On the builder's reading the original Q1 scenarios would pass narrowly, but the unseen U1 and U3
stay below 3.5. Independent scores are required.

Automated question counter (`question_marks`) counts every "?" in the reply, including rhetorical hooks and worksheet
prompts. Questions actually put to the user, read by the builder: SA 2, SA2 0, U1 2, U3a 0, U2 0. The automated checks
are kept as recorded (5 fail).
