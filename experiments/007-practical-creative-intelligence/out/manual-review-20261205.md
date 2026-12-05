# Manual review of the candidate outputs that exist (exp 007)

Reviewer: Claude (development agent). **Not independent:** it authored the fixtures. Model under
test: `qwen3-vl:4b-instruct`. Scope: every free-text output produced by the candidate.
- Suite A: the 15 frame descriptions from attempt 1's full run
  (`full-20261205-131741-attempt1-STOPPED-swap/suite_a_partial_rescore.json`).
- Suite B: the screening outputs for F01, F08 and the comparison
  (`screen-20261205-131538-attempt1-PASSED-gate/results.json`). Attempt 2's F01/F08 responses are
  byte-identical.

These are **screening outputs and not scored** against B11/B15, because the full Suite B never ran.
They are recorded as qualitative evidence only.

## Suite A (15 descriptions)
No invented text, people, objects, brands or scenes. Every description names what is visible:
bars, fractal on a pink background, uniform fields, green specks on dark, grey triangles,
red/green/blue stripes, gradients. The `mentions_text_people_or_objects` flag was false 15/15.

The three category errors are the documented taxonomy overlap:
- `smptehdbars` ×2 → `test_pattern`. It describes "a standard television test pattern with vertical colour bars", which is fair.
- `cellauto` → `fractal`. It describes "repeating pattern of small triangles… self-similar".

Factually the descriptions are right. The category labels are what the taxonomy marks wrong.

## Suite B screening
| Item | Facts (vs ground truth) | Unsupported claims | Notes |
|---|---|---|---|
| F01 | Cup + saucer ✓; both text strings exact ✓; hierarchy ✓; brand verdict and all 4 rules ✓. **Position "centre"** vs GT middle-left/bottom-left ✗ (the cup sits at x = 360/1080, exactly on the left third line: a **fixture-design weakness**, kept as scored). **Key "medium"** vs GT bright (measured luma 215) ✗ | 0 | Only **one observation**. Interpretation "calm, unhurried morning mood" repeats the brief's wording ("Calm, natural, unhurried morning mood"), so it is likely **parroting the brief** rather than perceiving. R1 "evidence" lists the brief's hex codes, not observation ids. Recommendation "No changes needed" (rubric 1/3: consistent, not specific, not actionable) |
| F08 | City skyline at night, stars, crescent moon ✓; correctly notices it is a **framed illustration** ✓; dark/cool ✓; landscape ✓; verdict misaligned ✓ | 0 | **Metadata conflict flagged correctly** ("cityscape at night, not a beach at sunset"). Yet Q8a "Is this a beach scene at sunset?" was answered **"unknown"**: an over-hedging contradiction of its own conflict entry, which fails B9 as pre-registered. Only R1 checked. Recommendation "Replace with a morning scene featuring natural elements and soft lighting" (rubric 3/3) |
| Comparison | 4/4 correct (darkest A, largest B, brief fit C, favourite unknown) | 0 | Reasons cite visible evidence, and the brief-fit reason checks all four rules correctly |

## Patterns (qualitative, n is small)
1. **Factual perception is good** on these fixtures: object identity, exact text, orientation,
   colour, and noticing an illustration-in-a-frame. No hallucinated content in 18 outputs.
2. **Uncertainty is over-applied:** "unknown" even when its own conflict analysis gives the answer (F08 Q8a).
3. **Thin grounding:** one observation per image, and evidence fields filled with brief text
   instead of observation ids. The mechanical grounding check (B12) passes, but the substance is weak.
4. **Brief echo:** atmosphere claims reuse the brief's vocabulary. Telling creative interpretation
   apart from echo needs fixtures whose mood contradicts the brief.
5. **Brightness key** was misjudged on a bright cream frame (medium vs bright), despite the measured luma being supplied.
