# Experiment 006 — Grounded visual interpretation with a local vision model

Status: see "Results". Results are filled in only from files under `out/`.

## Question
Can a free, on-device vision model (founder-approved download, 2026-12-05) look at reference
frames extracted by exp 005 and make claims that are (a) **grounded** in the cited evidence and
(b) **visually correct** against known ground truth? Is it any better than the text-only coding
model that failed exp 005 R9?

This is **model inference**, not creative judgement. A correct description of a test pattern is
not evidence of taste, strategy or editing skill.

## Runtime
Ollama 0.40.15 (already installed, the founder's own server on 127.0.0.1) with `qwen3-vl:4b`
(about 3.3 GB). Its licence is recorded from `ollama show` after the download. Nothing leaves
the machine. Each call has a 180 s timeout, 400 output tokens, temperature 0 and a fixed seed.
The model is unloaded after each call (`keep_alive: 0`). The tag is a "thinking" variant; thinking is switched off (`think: false`) so answers fit the token limit. Licence from `ollama show`: Apache-2.0. One job at a time.

## Inputs (all SYNTHETIC, non-confidential)
The representative frame of every detected shot in exp 005 run `20261205-013748` for `t1_cuts_25`,
`t2_hard_25` and `t3_portrait_30` (24 frames), downscaled to 512 px wide JPEG, plus that shot's
evidence record (id, timestamps, mean RGB, luma). Ground truth comes from
`experiments/005-reference-intelligence/media/ground_truth.json` (the source generator of each
shot).

Ground-truth categories (fixed list given to the model):
`solid_colour` (lavfi `color`, except black) · `black` (`color` 000000) · `colour_bars_or_stripes`
(`smptehdbars`, `rgbtestsrc`) · `test_pattern` (`testsrc2`, incl. the rotated one) · `fractal`
(`mandelbrot`) · `smooth_gradient` (`gradients`) · `noisy_texture` (`life`, `cellauto`).
Colour names for solid shots (fixed palette): red, orange, yellow, green, blue, purple, pink,
brown, grey, white, black. Ground-truth names: c03030 red · 3060c0 blue · 40a040 green · a0a0a0
grey · 3c3c3c grey · 4b4b4b grey · d08020 orange.

## Tasks
- **A. Per-frame perception (scored):** one call per frame. JSON answer: `category` (from the
  list), `dominant_colour` (palette), `description` (≤ 2 sentences), `mentions_text_people_or_objects`
  (bool), `evidence_ids`, `timestamps`.
- **B. Editor brief (comparison with exp 005 R9):** the same t2 evidence and prompt that the coding
  model failed, plus the 9 representative frames. Checked with the strict cited-record checker,
  then read manually.

## Acceptance criteria (defined 2026-12-05, before the model was run)
| ID | Criterion | Threshold |
|----|-----------|-----------|
| V1 | Category accuracy (task A) | ≥ 0.80 of 24 frames |
| V2 | Dominant colour on solid-colour/black shots (task A) | ≥ 0.80 of those frames |
| V3 | No invented content (task A) | `mentions_text_people_or_objects` false on every frame (none contain text, people or objects), **and** a manual read of all 24 descriptions finds no invented text, people, objects, brands or scenes. Every invention is listed |
| V4 | Grounding (task A) | 100 %: every answer cites its own shot's evidence id and a timestamp within ±0.05 s of that record |
| V5 | Editor brief (task B) | Every claim passes the strict checker **and** the manual read finds no misattribution or misreading. Same bar the coding model failed |
| V6 | Valid output | ≥ 95 % of calls return parseable JSON with the required fields. Failures are counted, never retried silently |
| V7 | Resources | Wall time per call, total time and loaded model size are recorded. No call over the 180 s limit is counted as a success |
| V8 | Labelling | All outputs stored as `kind: "model_inference"` with the model name. Nothing is presented as creative judgement |

Overall PASS requires V1–V8. A PASS would show only basic perception and grounding on test
patterns. It would not show suitability for client creative work.

## Limits
No real references (none authorised yet). Test patterns are much easier to categorise than
adverts and much less meaningful. Time box about 1 h. 24 + 1 calls.

## Results (2026-12-05, Apple M4 / 16 GB)
Evidence: `out/run-20261205-022437/results.json` (attempt 2) and
`out/run-20261205-021623-attempt1-FAILED/results.json` (attempt 1, kept).

### Attempts
| Attempt | Outcome | Cause |
|---------|---------|-------|
| 1 `021623` | **FAILED** (7/24 valid) | This `qwen3-vl:4b` build is a thinking variant and **ignores `think: false`**. About 1,400 characters of hidden reasoning used the whole 400-token budget (`done_reason: length`), so the replies were empty. Task B was rejected: ~11.4k tokens with 9 images exceeded the default 4,096 context. |
| 2 `022437` | **FAILED** | Runtime settings only (criteria unchanged): 1,500 output tokens for task A; 16k context and 2,500 tokens for task B. |

### Criteria (attempt 2)
| ID | Result | Evidence |
|----|--------|----------|
| V1 | **FAIL** 0.625 (15/24) | 7 wrong of 22 answered, plus 2 with no answer. Wrong: 4 swaps between `colour_bars_or_stripes` and `test_pattern`; 2 cellular-automaton textures called `test_pattern` or `fractal`; 1 dark-grey frame called `black`. |
| V2 | PASS 0.875 (7/8) | The miss is the 0x3c3c3c frame (mean luma 59 in its own evidence record), called black. |
| V3 | **FAIL** | One frame (t3 rotating test pattern) set the text/people/objects flag to true. The manual read of 22 descriptions found **no invented people, objects, text, brands or scenes**; descriptions name what is visible (bars, fractal on a pink background, purple→yellow gradient, triangles in the automaton). |
| V4 | **FAIL** 0.917 | All 22 answers cite the right evidence id and timestamp; the 2 non-answers count as failures. |
| V5 | **FAIL** | Task B: 178.8 s, 6,568 characters of thinking, hit the 2,500-token limit, no answer. |
| V6 | **FAIL** 0.917 | 2/24 frames truncated at 1,500 tokens mid-thinking. |
| V7 | Recorded | 24 frame calls: mean 30.1 s, range 12.7–52.4 s; total 15.0 min; 3.3 GB model, loaded per call and unloaded after. |
| V8 | PASS | Stored as `model_inference` with the model name. |

**Overall: FAIL.**

### What this shows
- **Perception is plausible on simple synthetic frames.** Most descriptions are accurate and
  nothing was invented. That is better than exp 005's text-only coding model, which misread
  numbers.
- **Not usable as it stands.** It can't skip thinking, so it is slow (about 30 s per frame, about
  3 min for one brief) and unreliable: it truncates, and the multi-image brief never finished.
  It also contradicted its own evidence once (luma 59 called "black").
- **Taxonomy caveat (post-hoc, not a re-score):** `testsrc2` really does contain colour bars, and
  `cellauto` really does draw triangles. Four of the seven "wrong" categories are arguable.
  Merging bars and test pattern would still give only 18/24 (0.75), below the threshold.
- Test patterns are far easier than adverts. Even a pass would not show creative judgement.
