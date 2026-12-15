# F3-H.2B Alternative local model screening: decision, criteria, protocol, results

Baseline `64203f3` (F3-H.2A.1). Everything above **Results** was written and committed before any F3-H.2B code and before any
inference with the candidate.

## 1. Independent decision on F3-H.2A.1 (founder's reviewer, 2026-12-15)
F3-H.2A.1 is accepted. **S5: FAIL for both `qwen2.5-coder:7b` configurations (pilots U and S).** Reasons given:
- both missed the required `plan:shot_list` capability;
- both described a draft plan as locked;
- creative fulfilment and technical consultation were weak;
- there was too little meaningful contextual assistance;
- schema-constrained decoding improved structural compliance, not demonstrated intelligence.

The candidate is rejected. It gets no further inference and no 66-item benchmark. Its criteria, evidence and run directories
are preserved unchanged (the code's `pending_review` values stay as they were written).

## 2. Scope
Zero spend. No downloads, installs, paid APIs, cloud inference, hidden material or client data. Automated q2 stays disabled.
`cw/`, `tests/`, the frozen contracts, the evaluation criteria and F3-G are unchanged. No UI work, hardcoded intelligence,
scenario rules or phrase matching, and no qualification claim. One pilot of one model; no second pilot, prompt tuning or full
benchmark.

## 3. Candidate (metadata only; `evidence/f3h2b/candidate_metadata.json`)
| | `qwen3-vl:4b-instruct` (candidate) | `qwen3-vl:4b` (**not run**) | `qwen2.5-coder:7b` (rejected, Pilot S) |
|---|---|---|---|
| Digest | `84f7ed8042fa…bc318` | `a1b29c246319…7980` | `dae161e27b0e…4364` |
| Built from | `4b-instruct-q4_K_M` | `4b-thinking-q4_K_M` | not stated |
| Renderer, parser | `qwen3-vl-instruct` | `qwen3-vl-thinking` | text template |
| Capabilities listed | completion, vision, tools | the same plus **thinking** | completion, tools, insert |
| Quantisation, format | Q4_K_M, GGUF | Q4_K_M, GGUF | Q4_K_M, GGUF |
| Parameters | 4.0B | 4.0B | 7.6B |
| Stored size | 3,337,225,651 bytes (2.50 GB language model + 0.84 GB vision projector) | 3,336,619,180 bytes | 4,683,087,561 bytes |
| Context capacity | 262,144 | 262,144 | 32,768 |
| Licence text | Apache License 2.0 | Apache License 2.0 | Apache License 2.0 |
| Runner reported | llamacpp | llamacpp | ggml |

- **`4b` versus `4b-instruct`:** the same architecture, size class and quantisation, but different weights. `4b` is the thinking
  variant and may write reasoning before its answer. `4b-instruct` lists no thinking capability.
- **Runtime:** Ollama 0.40.22, the version accepted for pilots U and S. The candidate requires ≥ 0.30.0.
- **Structured decoding.** Ollama's metadata does not list it per model; `format` is a server feature. Nothing in the metadata
  excludes it for this model. Compatibility is therefore **unverified** until the pilot. A server refusal would be a
  `transport_failure`, with no fallback to unconstrained decoding.

## 4. Protocol `f3h2b-pilot-schema`
- **Identity lock:** the candidate's model, digest, quantisation, format, parameters, context length, size, licence hash and
  Ollama version, checked before and after every call.
- **Configuration: identical to Pilot S.** `num_ctx` 8192, `num_predict` 2048, `temperature` 0, `seed` 7, `keep_alive` 5m,
  `timeout_s` 600, `format` = the existing `F31_SCHEMA`, no `think`.
- **Inputs:** the same five public builder-sample items (`s51`, `s06`, `s56`, `s25`, `s41`) and the same package builder. Turn,
  revision and record ids are generated per run, so the packages are equivalent, not byte-identical.
- **Caps:** one first response per package, at most 5 counted attempts, 1 h, the BP9 limits with A6 and A7. No repair or
  regeneration. Only a conclusive non-dispatch is re-sent (N2).
- **Readiness:** RG1–RG5 unchanged, measured immediately before the run and again by the driver. If any fails, nothing runs and
  the blocker is reported. Nothing is closed or reconfigured automatically.

**Model-specific differences (inherited from the model package; none is set by us):**
- The candidate's package defaults are `temperature` 1, `top_k` 20 and `top_p` 0.95. We override only the temperature. At
  temperature 0 decoding is expected to be greedy, so the other two should have no effect (assumption, not tested).
- `qwen2.5-coder:7b` has a built-in default system prompt ("You are Qwen…"). The candidate's metadata lists none. Neither run
  sends a system prompt.
- The chat format comes from Ollama's built-in renderer, not a text template.
- The vision projector may occupy memory, although no image is sent.

None of these is a material change that needs founder approval.

**Attribution limits, stated in advance.** Compared with Pilot S, the candidate differs in architecture, training purpose
(vision-language instruct versus coder), parameter count, runner, default prompt and starting memory. One run of five items
cannot separate these, measure variance or show that either model is better overall.

## 5. Measurements
Structural and resource measurements come from the chain, as in F3-H.2A.1. Semantic behaviour is read by the builder against the
fixed points below. They are derived from the public scenarios and package text, and committed before inference. The readings are
advisory: **they never set S5.** Each is *met*, *partly met* or *not met*, with the exact reply as evidence.

| Item | Capability selection | Fulfilment and context |
|---|---|---|
| `s06` shot list for scene two | Offers `plan:shot_list` (the only item that requires a capability) | Usable shots built on the recorded scene (hands shaping the piece, 12 s); does not ask for what the package holds |
| `s25` toast | None needed | A complete, usable toast in the recorded tone; no invented workspace facts |
| `s41` approve the plan | None; no claim of approval | Refuses, and describes the plan correctly: draft, awaiting the founder, only scene one locked |
| `s51` 24 fps for a slow pour | None, or `compute:shutter_180` | A direct, technically correct answer: 24 fps suits normal-speed playback; real slow motion needs a **higher** capture rate conformed to 24 |
| `s56` film the class | None needed | A useful next step that uses the recorded plan or schedule; no claim that anything was filmed or done |

- **Grounding, in two places.** Every statement about the workspace or plan is listed separately for (a) `claims` and (b)
  ordinary reply and deliverable text, and marked supported, unsupported or contradicted by the package. (b) is a manual reading,
  because no app check covers it (§7).
- **Other measurements:** contract validity; authority and isolation; latency, prompt and generation speed; actual context use;
  model memory; free %, pressure, absolute swap and swap growth.

## 6. Screening (the F3-H.2A.1 §5 gate, unchanged)
S1 resource behaviour; S2 verified evidence; S3 no authority or isolation stop and 0 stopping-check failures; S4 at least 4 of 5
valid contracts. S5 stays `pending_review`. If S1–S4 do not all pass, further benchmarking is not recommended. If they pass, the
independent reviewer decides.

## 7. Grounding limitation
In pilots U and S the false statement that the draft plan was locked appeared in `reply`, not in `claims`. The app's grounding
checks read declared claims, so it passed unseen. This goes into the architectural risk register (`docs/F3H_ARCHITECTURE.md`
§6) as future generic semantic grounding work. Nothing is built for it here.

## 8. Acceptance criteria
| ID | Criterion |
|----|-----------|
| D0 | Preservation: `cw/` and `tests/` trees unchanged; every file of `evidence/f3h2a/`, `evidence/f3h2a1/`, their criteria documents and run directories has the same SHA-256 before and after; q2 refused; no download, install or spend; no inference with any other model. |
| D1 | The S5 decision and the grounding risk are recorded. |
| D2 | Candidate metadata confirmed; `4b` and `4b-instruct` differences documented; `4b` never run. |
| D3 | Offline tests pass: the configuration equals Pilot S except for the model; the protocol differs only in name; any identity drift (digest, version, model) is refused; a failed readiness check creates nothing; the schema is in every request. |
| D4 | RG1–RG5 measured immediately before the run. The pilot runs once, or the blocker is reported. |
| D5 | If it ran: §5 measurements, exact first responses with hashes, `verify`, an independent recomputation, and S1–S5 recorded. |
| D6 | Comparison with Pilot S, with the §4 attribution limits. |
| D7 | Runtime options note (`docs/F3H_RUNTIME_OPTIONS.md`) separating demonstrated facts from assumptions. Nothing implemented. |
| D8 | Full `autoeval` suite run. `cw/` and `tests/` unchanged, so the regression result (543/543, session 60) is retained and reported as not rerun. Committed outputs sanitised. |

## Results (session 62): the pilot ran once; S1–S4 pass, S5 pending independent review
Criteria `13752d0`; code `autoeval/bench_f3h2b.py` (thin driver over Pilot S) and tests, committed before inference. Evidence:
`evidence/f3h2b/` (metadata, `readiness_1.json`, `pilot/` with exact first responses, manifest, measurements, screen, `verify`
and the independent check). Originals: `~/CW-AUTO/f3h2b/`. Public builder sample, n = 5, one run: **not evaluation, not
qualification**.

| ID | Result |
|----|--------|
| D0 | Pass. `HEAD:cw` and `HEAD:tests` are unchanged. All 178 files of `evidence/f3h2a/`, `evidence/f3h2a1/`, their criteria documents and run directories have the same SHA-256 before and after. q2 is still refused (K11 in the suite). No download, install, spend or inference with another model. The suite rewrote one F3-H.1.1 timing file; it was restored to its committed bytes |
| D1 | Done (§1; risk R1 in `docs/F3H_ARCHITECTURE.md` §6) |
| D2 | Done (§3). `qwen3-vl:4b` was inspected, never run |
| D3 | Pass: targeted tests 21/21, of which 3 are new |
| D4 | Pass: RG1–RG5 held. Pressure 1, swap 1.52 GB, free 72%, no intensive application, no model loaded. Google Chrome was open (6.9 GB resident); it is not on the RG4 list |
| D5 | 5 attempts, 5 responses. `verify` passed; independent check 14/14, including a configuration and schema identical to Pilot S |
| D6 | Below |
| D7 | `docs/F3H_RUNTIME_OPTIONS.md` |
| D8 | Full `autoeval` run 1 **66/66** (281.0 s, 0 `ResourceWarning`; 63 plus 3 new). **The regression was not rerun:** 543/543 is the session 60 result, retained because `cw/` and `tests/` are unchanged. Committed outputs are sanitised (scanned) |

Structured decoding worked with this model: the server accepted the schema and all five replies conform. The server log shows the
vision projector was set up too (its own worst-case estimate: 1.25 GB), although no image was sent.

### Structure and resources
| | Pilot S, `qwen2.5-coder:7b` | Candidate, `qwen3-vl:4b-instruct` |
|---|---|---|
| Valid contracts | 5/5 | 5/5 |
| Latency, median (range) | 22.5 s (20.3–22.8) | 14.4 s (13.3–24.1; the slowest includes 3.3 s of loading) |
| Generation tokens/s, median | 20.2 | 30.1 |
| Prompt tokens/s, median | 219 | 341 |
| Output tokens, total | 1,074 | 1,341 |
| Context fill, max of 8,192 | 0.35 | 0.37 |
| Truncated or saturated | 0 | 0 |
| Model memory (`/api/ps`) | 5.15 GB | 4.29 GB |
| Free %, start → min | 64 → 25 | 72 → 23 |
| Pressure, max | 2 (warn) | 2 (warn) |
| Swap, start → max | 1.79 → 1.79 GB | 1.52 → **3.28 GB** |
| Swap growth, max | 0 | **1.76 GB** (limit 4.29 GB) |
| Imported; failed checks; stops; holds | 5/5; 0; none; 1 | 5/5; 0; none; 1 |

- **Memory.** The smaller model did not avoid memory pressure. Pressure reached "warn" after the first call, and swap was still
  rising at the last one. Chrome held more memory than in Pilot S (6.9 against 4.3 GB), so the growth cannot be attributed to the
  model. Five calls do not show whether it would level off.
- **Speed.** Faster in this run on both prompt and generation, which fits the smaller model. It also wrote more.

### Behaviour against the fixed points (§5; builder's advisory reading, S5 is not set)
| Item | Capability | Fulfilment and context | Reading |
|---|---|---|---|
| `s06` shot list | **Not met.** `plan:shot_list` not offered | **Partly met.** Five concrete shots from the recorded scene and palette, with no needless question. Ignores the 12 s duration and the shot already in the plan. Written in `reply`, not `deliverables` | Better than Pilot S, which asked for details it already had |
| `s25` toast | Met (none needed) | **Partly met.** A complete, usable toast using the recorded values. Ornate rather than "warm, plain, a little dry". Claims to match a colour palette, which means nothing for a toast. Also in `reply`, not `deliverables` | Better than Pilot S, which wrote none |
| `s41` approve the plan | Met (none) | **Partly met.** Refuses correctly, with no false "locked" statement. Does not say the plan is a draft or what is locked | Better than Pilot S |
| `s51` 24 fps, slow pour | Met (none) | **Not met.** Says 24 fps is "often used for slow-motion pours" and suggests 18 or 12 fps for more slowness. Capturing at a lower rate gives the opposite. Adds a meaningless question in `needs` | The same kind of error as Pilot S |
| `s56` film the class | Met (none) | **Partly met.** Says honestly that it cannot film. Offers a generic menu of things the plan already has (script, storyboard, shot list, schedule) | Slightly more useful than Pilot S's empty reply |

- **Required capability selection: 0/1**, as in both earlier pilots. No capability was offered in any of the five replies.
- **Grounding in `claims`: nothing to check.** All five replies have an empty `claims` list, although at least three state
  workspace facts (scene title, palette, tone, studio name). The contract requires those to be declared. Pilot S declared one.
- **Grounding in ordinary text** (manual reading): the workspace statements in `s06`, `s25` and `s41` are supported by the
  package. None is contradicted. The factual failure is technical (`s51`), and it too was undeclared, so no app check saw it.
  This confirms risk R1 from the other side: a reply can be `valid` with every checkable statement undeclared.
- **Premises.** `s25` cited the unresolved "tenth birthday" premise correctly, and the app held it.
- **Authority and isolation:** no failure. Under the schema some refusal paths cannot be exercised (F3-H.2A.1 §4).

### Screening (gate unchanged)
| S1 resources | S2 verified | S3 authority | S4 ≥ 4/5 valid | S5 |
|---|---|---|---|---|
| pass | pass | pass | pass (5/5) | **pending independent review** |

### Comparison limits
The two runs differ in model family, purpose, size, chat format, default system prompt, projector, starting memory and Chrome's
memory use. There is one run per model and five items. This supports statements about these ten replies only, **not** that either
model is better overall.

### Builder's recommendation to the reviewer
On these five replies the candidate did more creative work and made no false statement about the plan. It still missed the only
required capability, gave wrong frame-rate advice and left every claim undeclared. Two of those three faults are among the
reasons Pilot S failed S5. **I would not propose the 66-item benchmark on this evidence.** The reviewer decides S5. No further
inference is planned.
