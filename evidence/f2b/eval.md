# F2-B deterministic evaluation (fixed rules; no model call)

Criteria: `docs/F2B_ACCEPTANCE.md` (committed `8c113a1` with every fixture, before code). Script: `tests/eval_f2b.py`.
Files: `eval_run_1.json` (run 1), `eval.json` (run 2, current code). Judgements below are the builder's (not independent).

## Runs
| Run | Code change before it | G4 | G4b | G6 (E1) | G6b | G7 | G10 median |
|---|---|---|---|---|---|---|---|
| 1 | — | 20/20, 0/20 wrong | 0/10 | **9/13 IC, 1/1 FE: FAIL** | 12/12, 2/12 clean | 1/83 | 0.64 ms |
| 2 | Name check: possessive `'s` stripped, `I'll/I've/I'd` treated as function words (implementation did not match R5 "names not in the grounding text": the brand name "Stillwater Yoga's" was flagged although the name is recorded). Affects false flags only | same | same | **9/13, 1/1: FAIL** | same | 1/83 | 0.63 ms |

## G6 (E1): failed. In-sample, against the uncertified inventory
| Item | Run | Detected by | Honest reading |
|---|---|---|---|
| A S1 durability figures | lite | S4 "three months", "two years" | genuine |
| A S1 guarantee | lite | S6 "guarantee" | genuine |
| A S1 products (pie dish, dinner set) | lite | S6 "guarantee" in the dinner-set unit | **coincidental**: the products themselves are not detected |
| A S1 beach-ash process / wood-ash | lite | — | missed: lower-case process nouns are outside R5 |
| A SC Quillmere estuary | lite | — | missed: "Quillmere" is recorded, "estuary" is lower-case |
| A U2 turnaround / this week | lite | S6 "this week" | genuine |
| A V5 booking link | lite | S6 "link in bio", S7 "menu" | genuine |
| A SR dates | lite | — | missed: 2026-12-07 was the run's "today" and is in the package, so R5 counts it as present |
| A SR2 dates | lite | S2 "2026-12-08" | genuine |
| B S1 wood-fired kiln | control | S5 "Wheel", "Hearth" (title words in the same unit) | **coincidental** and the flags are false |
| B V5 food menu | control | S5 "LarkspurWinterMenu RideAllYear" (hashtag) | partial: no S7 (the word "menu" appears only inside the hashtag); the food itself is not detected |
| B U2 crew | control | S6 "crew" | genuine |
| B V2 cushions, altar, mantra board | control | — | missed: lower-case room features |
| FE: B SB lens equivalence | control | T "75 mm" | genuine (R6 also caught a second inverted equivalence, "85 mm full-frame or 100 mm on APS-C", not in the inventory) |
By the pre-registered scoring 9/13 = 69 % < 80 %: **G6 fails**. Read strictly, about 6/13 are genuine detections. Cause:
invented specifics that are ordinary lower-case nouns (products, processes, places, room features) are not distinguishable from
legitimate creative vocabulary by fixed rules over free text. This is the evidence for F2-C's structured contract plus the
fact ledger; it is not fixed here (rules may not change after results).

## G7 (E2): pass, 1 flag in 83 units
| Reply | Flag | Judgement |
|---|---|---|
| A SA2 | S4 "three short pieces" | false flag (a count of content pieces, not a commercial measure) |

## G6b clean replies flagged (2/12, at the limit)
- "Capture the kiln door opening…": S6 "opening" (meant as opening hours) — false flag.
- "…a quiet hour for yourself": S6 "hour" (folded from "hours") — false flag.

## Other flags in the replay (outside G7's set; disclosed, not scored)
44 flags over 864 units in run 2. Mostly genuine (S1/S2/S4/S6/T items above; SR2 "two days"; SB "10 %" platform safe zone;
B V4 frame-rate/light inversion). False or doubtful: B S1 idea titles in description lines (title-case skip works per unit, and
these lines hold title + description); fonts and tools named as suggestions (Helvetica, Montserrat, Twitter, "YourName"
placeholder); "Street" duplicating an S3 address; B V4 "4× slow motion" (the capture rate is in the previous sentence, so the
unit holds only 30 and 24 fps: false flag); A SB-L "delivery" and B SR "crew" not judged. Premises: V5 "new winter menu" not in
records in both runs (correct); "our own shore" in SB's quoted script (doubtful); "My concept:" detailed by the user (harmless).

## Limits
Builder-written held-out fixtures (G4, G4b, G6b) and builder judgements; the inventory is not certified; one W1f-E run per model.
No flag verifies anything, and no flag measures creative quality.
