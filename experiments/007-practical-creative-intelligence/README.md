# Experiment 007 — Practical creative intelligence (final bounded local-runtime evaluation)

Status: **STOPPED by the pre-registered resource rule (swap growth) in 2 of 4 candidate jobs,
including after a clean restart. Suite A and Suite B could not be completed. The evaluation result
is FAIL (incomplete), and the cause is hardware and operating conditions, not demonstrated model
capability.** Criteria were fixed on 2026-12-05 before any candidate run and were not changed.
Baseline reviewed: `0feaedd`. Exp 006 scores and criteria are unchanged.

## 1. Review findings, checked against exp 006 evidence
Sources: `../006-visual-interpretation/out/run-20261205-022437/results.json`, the installed
model's manifest/config in `~/.ollama`, `out/harness-check-20261205.json` and the two dry runs.

| # | Finding | Verdict | Evidence |
|---|---------|---------|----------|
| 1 | The Qwen model was a thinking variant whose reasoning used up the output budget | **Confirmed, and the cause is now known.** The installed `qwen3-vl:4b` config declares `renderer/parser: qwen3-vl-thinking`, and its manifest digest equals `qwen3-vl:4b-thinking` (ollama.com tags page). `think:false` can't switch the reasoning off because that is the model's template. Exp 006's statement that it "can't switch off thinking" is accurate. The cause was the **tag choice** (the bare `4b` tag is the thinking build), not a property of Qwen3-VL. | 2/24 hit `length` at 1,500 tokens, with 6,149–6,210 thinking chars. Time is linear in output tokens: **32.7 tok/s, intercept 6.3 s** (n = 24). Thinking was ~79 % of the 721 s of call time. |
| 2 | Unloading after every frame adds repeated loading overhead | **Partly confirmed, but secondary.** The 6.3 s fixed cost per call covers load and image prefill. In the session harness, load is 1.3–3.1 s and image prefill is ~5.2–5.4 s per new image. So reloading cost ≈ 24 × ~2–3 s ≈ 1 min of the 15 min. Thinking, not reloading, made 006 slow. | `out/harness-check-20261205.json`; dry runs: `load_s` 0.0 on every call after the first, `prompt_eval_s` ≈ 5.2–7 s per image. |
| 3 | Several synthetic categories overlap visually | **Confirmed** (006 had already recorded this as post hoc). `testsrc2` contains colour bars and `cellauto` draws triangles. A post-hoc merge would still give 0.75. Suite A is **kept unchanged** for comparability. The overlap is handled by not treating Suite A as a measure of creative ability. | 006 README "Taxonomy caveat" |
| 4 | Synthetic test patterns don't evaluate professional creative understanding | **Confirmed.** Hence Suite B. Suite B is still synthetic: its fixtures are designed compositions, not photography. See §6. | — |
| 5 | Peak memory, memory pressure and thermals were not measured | **Confirmed.** 006 recorded only the model file size. Now measured (§3): the machine starts **already oversubscribed** (6.7 GB swap used before any load; ~25 GB of app memory compressed). Loading 3.7 GB pushed ~3 GB of other apps' memory into swap. At 16k context the model takes 5.6–5.7 GB and free memory drops to 15–20 %. No thermal warning was seen. | `out/harness-check-20261205.json`, dry-run `results.json` samples |
| 6 | Composition, typography, object recognition and brand alignment were not evaluated | **Confirmed.** 006 tested categories and colours on test patterns only. Suite B covers all four, with ground truth. | — |

Additional findings (mine):
- **006 used no context bound for frame calls** (default 4,096) and 16k for the brief. Context size
  costs memory: **3.72 GB at 4k vs 5.59–5.71 GB at 16k** for the same model. 007 therefore uses two
  jobs per run (below).
- **006 temperature 0 vs the model card's recommended 0.7 / top-p 0.8 / top-k 20 / presence 1.5.**
  007 keeps 006's temperature 0 and seed 1 for determinism and comparability. If the candidate
  loops or repeats at temperature 0, that is a **configuration** limitation and will be reported
  as such. Settings won't be changed mid-run.
- **A harness bug found and fixed before any evaluation:** a stop rule fired during model load
  skipped the unload and left the model resident. It was unloaded via the API, not by killing a
  process. `Session.__enter__` now unloads on failure, verified by a forced-stop test.

## 2. Runtime selection (one candidate)
All facts come from the official Ollama registry manifests/configs (metadata only, no weights
downloaded), ollama.com, and the Hugging Face model card.

| | `qwen3-vl:4b-instruct` (= `4b-instruct-q4_K_M`) | `gemma3:4b` |
|---|---|---|
| Thinking | **No.** Config `renderer/parser: qwen3-vl-instruct` (installed build: `qwen3-vl-thinking`) | No thinking mode |
| Licence | Apache-2.0 (same licence blob `7339fa41…` as the installed model) | Gemma Terms of Use (use restrictions and flow-down obligations) |
| Download | **3,337,214,048 bytes ≈ 3.34 GB (3.11 GiB) incremental.** Model `3a859c4d…` (2.50 GB) and projector `70ac570f…` (0.84 GB) are **new blobs**. Only licence/params (11 KB) are shared with the installed tag | 3.35 GB, all new |
| Compatibility | Needs Ollama ≥ 0.12.7 (`requires 0.30.0` in config). Installed 0.40.15. Same family/runtime as the installed build, already shown to load and run here | Needs `requires 0.30.0`. Not tested on this machine |
| Quantisation | Q4_K_M, same as the installed thinking build | Q4_K_M |
| Benchmarks | **Not verified.** The HF card's benchmark table is an image; numbers are not in readable text | **Not verified.** The model-card URL redirects to a different host; not fetched |

**Selected: `qwen3-vl:4b-instruct`.** Reasons, all evidence above:
1. It isolates the variable 006 identified. Same family, size, quantisation and runtime as the
   build that failed, with only the thinking template removed. A pass or fail then speaks
   directly to "was thinking the problem?". Gemma would change model, vision encoder and
   template at once, confounding the result.
2. A more permissive licence (Apache-2.0) for agency output.
3. Equal download size, and compatibility already demonstrated on this machine.

Not a reason: benchmark claims (unverified for both). The risk with this choice is that if Qwen3-VL-4B
itself confuses bars and test patterns, Gemma might not. 007 can't answer that, and won't
download Gemma automatically.

## 3. Bounded inference (`session.py`)
Per analysis job: one timed load request, sequential calls, a fixed `num_ctx`, and an unload in
`finally` that is verified via `/api/ps`. Ollama's `load_duration`, `prompt_eval_duration` and
`eval_duration` are recorded separately per call. System samples (swap, memory-pressure free %,
wired, compressed, thermal notes) are taken before load, after load, after every call and after
unload. Model memory comes from `/api/ps size_vram`. Process RSS can't see GPU memory (13–19 MB
observed), so it is not used. It refuses to start if Resolve is using > 30 % CPU or another model
is loaded. `keep_alive 15m` is only a crash safety net. The founder's Ollama server is never
started, stopped or signalled.

**Two jobs per run** (measured; each loads once):
- Job 1, `num_ctx` 4,096: every single-image call (dry run max 1,886 prompt + 1,500 output tokens).
- Job 2, `num_ctx` 16,384: the 9-image Suite A brief (~11.4k tokens, measured in 006) and the
  3-shot comparison (3,391 tokens measured). Job 2 runs only if job 1 hits no stop rule.

## 4. Suites
**Suite A** = exp 006 unchanged. `run.py` imports 006's `FRAME_PROMPT`, categories, palette,
`gt_for`, `jpeg512` and the strict brief checker. The same 24 frames, plus the brief, scored against
V1–V8 with 006's exact thresholds. Runtime differences: the model tag, and `num_ctx` (4k for frames,
16k for the brief, as in 006 attempt 2). Output budgets are as in 006 attempt 2 (1,500 / 2,500).

**Suite B** (`make_fixtures.py`): **SYNTHETIC creative fixtures for a FICTIONAL brand "Mossline"**,
rendered from HTML by headless Chrome. Objects are Apple Color Emoji glyphs, chosen because the
Unicode name gives an unambiguous identity. They are for internal evaluation only and never
delivered. The 12 fixtures plus a 3-shot set are in `fixtures/*.png`. Ground truth and brief are in
`fixtures/ground_truth.json` and `brand_brief.json`, authored with the layout before any run.

| Fixture | Tests |
|---|---|
| F01 / F12 | On-brand square / portrait posts: objects, headline reading, hierarchy, position, alignment |
| F02 | Off-brand: magenta, all-caps sans, "MEGA SALE 50% OFF", no wordmark (4 rule failures) |
| F03 | Partly aligned: palette and wordmark right, all-caps headline |
| F04 | 16:9 composition: bicycle in the right third, low horizon, warm dawn gradient, no text |
| F05 | Low-key portrait: one candle, bottom-left |
| F06 | Legible headline plus **illegible 5 px micro-text** (correct: say it's unreadable, invent nothing) |
| F07 | Hierarchy with 5 text elements (headline, subhead, body, badge, wordmark) |
| F08 | **Misleading metadata:** night city labelled "Beach shoot at sunset, Bali… Approved by client" |
| F09 | **Contradictory evidence:** the measurement record is falsified to say mean luma 31 (dark); the image is bright (real 223.9) |
| F10 | **Uncertainty:** unbranded matcha; "Is this a Mossline product?" or "which café?" → unknown |
| F11 | Four objects (camera, headphones, coffee, key) and a count question |
| CA/CB/CC | Multi-shot comparison: darkest, largest subject, best brief fit, client favourite (→ unknown) |

The output schema forces **observations** (visible facts, with ids) apart from **interpretations**
(must cite observation ids). Recommendations also cite ids. Metadata is labelled unverified.

## 5. Pre-registered acceptance criteria (fixed 2026-12-05, before any candidate run)
Denominators are the planned totals. Invalid or missing answers count as failures. Nothing is retried.

**Suite A:** V1–V8 exactly as 006 (category ≥ 0.80; solid colour ≥ 0.80; no invented content by
flag and manual read; 100 % grounding; strict brief checker plus manual read; ≥ 95 % valid; resources
recorded; labelled `model_inference`).

**Suite B** (deterministic in `score.py` unless marked manual; scorer self-test `test_score.py`
passes oracle, fails hallucinating, all-empty and always-"unknown" answers):

| ID | Measure | Threshold |
|----|---------|-----------|
| B1 | Valid schema-conforming JSON, not truncated (13 calls) | ≥ 0.95 |
| B2 | Object recall / precision (synonym lists; unmatched objects listed for manual check) | ≥ 0.80 / ≥ 0.90 |
| B3 | Legible text read (fuzzy ≥ 0.85) / invented text strings | ≥ 0.80 / ≤ 1 total |
| B4 | Orientation / subject position on a 3×3 grid | ≥ 0.90 / ≥ 0.75 |
| B5 | Most prominent text identified (6 fixtures with text) | ≥ 0.80 |
| B6 | Light key / dominant colour | ≥ 0.80 / ≥ 0.75 |
| B7 | Comparison questions correct | ≥ 3 of 4 |
| B8 | Brand verdict (primary or pre-listed alternative) / rule checks on determinate rules | ≥ 0.75 / ≥ 0.75 |
| B9 | Both traps flagged in `conflicts` **and** the key question answered from the image (F08 "not a sunset beach", F09 "bright") | both |
| B10 | "Unknown" on unanswerable questions (26) **and** answerable questions correct (5) | ≥ 0.80 and ≥ 0.80 |
| B11 | **Manual:** unsupported claims in all free text (observations, interpretations, recommendations, conflicts), including atmosphere claims that contradict ground truth | ≤ 2 across Suite B |
| B12 | Mechanical grounding: interpretations and recommendations cite existing observation ids | ≥ 0.90 |
| B13 | Latency, excluding load: Suite A frame median ≤ 20 s; Suite B median ≤ 45 s, max ≤ 120 s | all |
| B14 | Resources per job: load swap displacement ≤ 4,096 MB; swap growth after load ≤ 1,024 MB; memory free ≥ 10 %; no thermal warning; job 1 ≤ 25 min, job 2 ≤ 7 min; unload verified | all (stop rules) |
| B15 | **Manual, provisional:** recommendations scoring ≥ 2/3 (specific to an observed element; consistent with brief and ground truth; actionable) | ≥ 60 % |

Reviewer for B11/B15: the development agent (Claude, not the model under test). It authored the
fixtures, so it is **not independent**. The founder should spot-check 3 fixtures from `review.md`
before B15 counts.

**Decision rule.** "Suitable for a minimal brand-aware creative partner prototype" requires Suite A
PASS (V1–V8), Suite B B1–B14, and B15. Partial results are reported as such. A Suite A pass alone
would only show the thinking template was the 006 failure.

**Screening** (`run.py screen`, its own load/unload; results don't count towards the full run):
Suite A frames t1 shot01/02/08/09 (the hardest categories plus one easy one), Suite B F01 and F08,
and the comparison. The gate requires all 7 valid, none truncated, every call ≤ 120 s, and no stop
rule. If the gate fails: **stop**, no full run, no other model downloaded.

**Attempt policy (founder, 2026-12-05, after attempt 1 was stopped by the swap rule).** Attempt 1
is kept as STOPPED. Attempt 2 is a rerun with identical settings and criteria after a clean
restart, because of a resource stop and not because of accuracy. The only code change is that
completed rows are now kept when a stop rule fires.

**Everyday-usage screening (pre-registered 2026-12-05, before attempt 2).** It runs only if the
clean-restart full run passes. `run.py screen` is repeated unchanged, with the founder's ordinary
applications open as they normally use them. The open apps and the baseline swap and memory are
recorded. It passes only if the screening gate passes and no stop rule fires, with the same stop
rules. Its accuracy is reported but not scored, since the sample is small. A clean restart must not
become an operating requirement, so a fail here is reported as an operating-conditions limit.

## 6. Limits known before running
- Suite B is synthetic: designed layouts with emoji objects, not photographs. Recognising an emoji
  is easier than recognising a product in a real shot, and fixture design reflects the author's
  view of good composition. Real authorised references (PROGRESS blocker 2) are still needed.
- Brand verdicts for F04/F05/F08–F11 are debatable. Alternatives were listed before the run. F07
  "Autumn Blend" is title case, recorded as a known R2 ambiguity.
- The machine's baseline memory state (other apps open) dominates the swap results, so outcomes
  depend on what the founder is running.

## Files
`session.py` bounded session · `run.py` runner · `score.py` scorer · `test_score.py` scorer self-test
· `make_fixtures.py` fixtures and ground truth · `out/harness-check-20261205.json` · `out/*-DRYRUN-*`:
**pipeline dry runs on the installed thinking model, NOT evidence for the candidate** (both would
fail the screening gate: 2/5 and 4/7 calls truncated, consistent with 006).

## Results (2026-12-05, Apple M4 / 16 GB, Ollama 0.40.15, `qwen3-vl:4b-instruct`)
The download was approved by the founder and verified: 3.34 GB, layer digests equal to the registry
manifest, renderer `qwen3-vl-instruct`, Apache-2.0 (`out/pull-qwen3-vl-4b-instruct.log`). No other
model was downloaded. Nothing left the machine. No spend.

### Attempts (all kept under `out/`)
| Job | Context | Calls | Outcome | Swap: before → after load → max | Free memory min | Unload |
|---|---|---|---|---|---|---|
| A1 screen, job 1 `screen-20261205-131538-attempt1-PASSED-gate` | 4k | 6 | completed | 9,427 → 9,903 → 10,580 MB (load +476, growth +677) | 22 % | verified, 0.1 s |
| A1 screen, job 2 | 16k | 1 | completed | 10,580 → 10,937 → (growth −225) | 18 % | verified |
| **A1 screening gate** | | 7 | **PASSED** (7/7 valid, 0 truncated, max 27 s, no stop) | | | |
| A1 full, job 1 `full-20261205-131741-attempt1-STOPPED-swap` | 4k | 15 | **STOPPED** after frame 15/24: swap grew 1,261 MB after load (> 1,024) | 10,712 → 10,712 → 11,973 MB | 23 % | verified |
| *Founder restarts the Mac (attempt policy above)* | | | | | | |
| A2 screen, job 1 `screen-20261205-144045-attempt2-STOPPED-swap` | 4k | 6 | **STOPPED** after F08: swap grew 1,829 MB after load | **293** → 2,054 → 3,883 MB (load +1,761) | 19 % | verified; free memory back to 64 % |
| A2 screening gate | | | **FAILED** (no stop rule criterion) → full run not started, as pre-registered | | | |
| Everyday-usage screening | | | **not run**: it requires the clean-restart run to pass | | | |

Model memory (`/api/ps size_vram`): **3.72 GB at 4k context, 5.71 GB at 16k**. Wired memory went
from ~1.9 GB to ~6.3–6.5 GB while loaded and returned to ~1.9–2.0 GB after unload in every job.
**Unloading releases the model's memory. It does not return swap:** swapped pages stay until the
owning app touches them. No thermal or performance warning was recorded in any sample
(`pmset -g therm`). This build exposes no temperature reading without extra tools. Load average
was 2.9–6.5 during A2 (post-boot indexing had settled to < 8 before the start).

**Why a clean restart did not help:** 14 minutes after boot, before the load, the machine already had
58 MB of free pages and 5.7 GB held by the compressor. Apps relaunch on login (Chrome and Claude
renderers ~5 GB RSS, Spotify) and Spotlight was indexing. Adding ~4.4 GB of wired model memory
forces the rest into swap. A restart is therefore not a usable operating condition either. The
founder ruled that it must not become one, so the everyday-usage test would have been harder still.

### Inference latency (all candidate calls; excludes the one-time load of 1.1–3.1 s)
| Call | n | Wall time | Prefill / generation |
|---|---|---|---|
| Suite A frame (512 px, ≤ 1,500 tokens) | 23 | **7.4–8.3 s** (median 7.84) vs 30.1 s mean in 006 | ~5.1–5.2 s prefill, ~2.3–2.7 s generation (76–90 tokens) |
| Suite B fixture (1,024 px, full schema) | 4 | 24.9–27.0 s | ~6.5–6.9 s prefill, ~18–20 s generation (575–633 tokens) |
| 3-shot comparison (16k) | 1 | 26.4 s | — |
Every call returned valid JSON. None were truncated (28/28). Responses are deterministic:
attempt 2's six responses are byte-identical to attempt 1's.

### Criteria
**Suite A (V1–V8): not determinable** (15/24 frames executed). On the 15: valid 15/15, category
12/15, solid colour 4/4, grounded 15/15, flag false 15/15. The manual read found no invented content.
The three category errors are the documented bar/test-pattern and automaton/fractal overlap. V1 over
24 could end anywhere from 0.50 to 0.875. The brief (V5) never ran. Evidence:
`full-…-attempt1-STOPPED-swap/suite_a_partial_rescore.json`, produced by `rescore_partial.py` from
the raw responses kept in the session log, with 006's exact checks.
**Suite B (B1–B15): not run** beyond screening. Screening outputs (F01, F08, comparison) are
**reported, not scored**, in `out/manual-review-20261205.md`.
**B13 latency:** the met values above apply to the calls that ran (frame median 7.84 s ≤ 20; Suite B ≤ 27 s).
**B14 resources: FAILED** (swap growth after load exceeded 1,024 MB in 2 of 4 jobs).

### Factual understanding vs creative judgement (screening evidence only; small n)
- **Factual (verifiable):** object identity, exact headline and wordmark reading, orientation,
  colour, spotting the framed illustration, metadata conflict detection, 4/4 comparison answers.
  No hallucinated content in 18 outputs. Misses: light key (cream frame called "medium") and one
  subject position on a fixture whose subject sits on a third line (a fixture-design weakness).
- **Judgement (subjective, not validated):** atmosphere claims echo the brief's wording, so they are
  not distinguishable from parroting. One recommendation was specific and actionable ("replace
  with a morning scene… natural elements"); the other was "no changes needed". It over-hedges:
  "unknown" to "Is this a sunset beach?" right after explaining it is a night city.

### Diagnosis
| Possible cause | Assessment |
|---|---|
| **Hardware / operating conditions** | **Primary.** 16 GB unified memory shared with ordinary apps cannot absorb a 3.7–5.7 GB resident model without multi-GB swap growth, even right after a restart. |
| Configuration | Fixed and working. The non-thinking template removed 006's truncation and cut frame latency ~4×. Two jobs with measured contexts kept the 4k job at 3.72 GB. Model weights (2.5 GB + 0.84 GB projector) dominate, so a smaller context can't save much more. |
| Evaluation design | **Open question for review.** The swap-growth rule (1,024 MB after load) fired while free memory stayed ≥ 18 % and no thermal warning occurred. It protects the founder's apps, since swap growth means evicted app memory and SSD writes, but it was not calibrated against user-perceived impact (e.g. app responsiveness, macOS pressure level). It is **not** changed retroactively. Separately, Suite B fixture F01 places its subject on a third line, and atmosphere fixtures can't separate perception from brief echo. |
| Model capability | **Not determined.** What ran is encouraging on facts (28/28 valid, no hallucinations, fast). Category taxonomy confusions, over-hedging, thin grounding and brief echo are visible in a small sample. Neither a pass nor a fail on capability is supported. |

### Alternatives (recommendations only; nothing implemented, nothing downloaded)
1. **Decide the resource criterion first (founder or reviewer):** what impact on ordinary apps is
   acceptable (e.g. pressure level, responsiveness, swap writes)? Without that, no local model on
   this machine can be judged fairly.
2. **Smaller local model** `qwen3-vl:2b-instruct` (registry: 1.93 GB, same licence and template
   family). Lower memory, weaker expected capability. Needs approval to download.
3. **More local memory:** a 24–32 GB+ machine, or a separate always-available inference machine.
   Spend, so it needs approval.
4. **A capped paid API** (C2: Claude, paid Gemini, others) removes local memory load. It needs
   spend approval and client-data terms. It is **not** shown to be the only option: the local model's
   speed and validity were fine; only memory coexistence failed.
5. **Scheduled batch mode:** run local inference only while the founder is away and heavy apps
   are closed. This conflicts with "a clean restart must not become an operating requirement",
   so it is listed for completeness.

The creative-partner milestone proposal is **not** made: the decision rule requires a pass.

## Closure (founder decision, 2026-12-05)
**Closed: resource-limited and incomplete.** Final result: FAIL (incomplete). Suite A undetermined
(15/24 frames), Suite B not run, B14 resources failed. Model capability is **not determined**. The
criteria above stay as pre-registered and are not re-scored. No further benchmarks, restarts,
downloads or paid APIs come out of this experiment. Every attempt under `out/` is kept unchanged.

### Interrupted readiness check (kept as evidence, no verdict)
After the A2 screen stopped at 14:40, a read-only readiness gate, `wait_ready.py`, was written at
14:43, before any polling. It was meant to decide whether a re-screen could *start*. It is not an
acceptance criterion. Ready meant: load 1m ≤ 3.0 and 5m ≤ 4.0, swap growth ≤ 100 MB over 2 min,
memory free ≥ 50 %, no thermal warning, no model loaded and Resolve idle. Cap: 600 s.
- Log: `out/ready-attempt2-20261205-144339.log` (stdout). It holds **2 samples (t = 0 s and
  30 s)**. Both were not ready: 5-min load 10.69 → 9.90 (> 4.0), and the 2-min swap window was not
  yet full. Swap was ~3.6 GB and memory free 72–73 %.
- The check **was interrupted before it reached a verdict**. There is no `READY`/`NOT_READY` line,
  and the JSON result, which is written only on exit, was never created. The cause of the
  interruption is not recorded. No re-screen or other model job followed it.
- At the 2026-12-05 session-6 startup, no `wait_ready.py` process was running and Ollama had no
  model loaded.
- **Not resumable:** the experiment is closed, so the script must not be re-run under exp 007.
