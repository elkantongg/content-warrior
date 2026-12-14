# F3-H.2A Local AI runtime smoke test and baseline benchmark: criteria, protocol, results

Baseline `4a1a43e` (F3-H.1.1, accepted by independent review for controlled public benchmarking, subject to the preflight
corrections below). The founder authorises local inference with the already-installed `qwen2.5-coder:7b` only.
Everything in this file above **Results** was written and committed before any preflight code and before any inference.

**What this phase is.** A runtime smoke test and a public baseline on the BUILDER SAMPLE (public, synthetic, never Q2).
**What it is not.** It is not model selection, production qualification or evidence of intelligence. Automated q2 stays
disabled; `cw/`, `tests/`, the seals, the validator, the F3-G run and its evidence are unchanged. There are no downloads,
installs, paid APIs, remote or cloud inference, client data or hidden material.

## 1. Environment measured before preregistration (2026-12-15, no inference)
| Item | Measured |
|------|----------|
| Machine | MacBook Pro `Mac16,1`, Apple M4 (10 cores: 4 performance, 6 efficiency), 16 GB unified memory |
| macOS | 15.7.3 (24G419) |
| Disk | 195 GiB available of 460 GiB on the data volume |
| Ollama | 0.40.21 (`Ollama.app`, server already running, not started by Claude), loopback `http://127.0.0.1:11434` |
| Server config (its log) | `OLLAMA_CONTEXT_LENGTH 0` (per-request `num_ctx` applies), `FLASH_ATTENTION false`, `KV_CACHE_TYPE` default, `KEEP_ALIVE 5m`, `NUM_PARALLEL 0` (auto), `MAX_LOADED_MODELS 0` (auto), `NO_CLOUD false`, `REMOTES [ollama.com]` (cloud models are refused by the adapter, N10) |
| Model | `qwen2.5-coder:7b`, digest `dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364`, GGUF, Q4_K_M, family qwen2, 7.6B (7,615,616,512 parameters), 4,683,087,561 bytes, context capacity 32,768, capabilities completion/tools/insert |
| Licence | Apache License 2.0 (licence text SHA-256 `832dd9e0…e92e`) |
| Baseline memory | `kern.memorystatus_level` 39–41 % free, `kern.memorystatus_vm_pressure_level` **2 (warn)**, swap used 5.76–5.87 GiB of 7.17 GiB; no model loaded (`/api/ps` empty) |
| Other intensive apps | None running (no Resolve, no other model runtime). Chrome, VS Code and the Claude app are open; none was closed |

**Risk disclosed before running.** Memory pressure is already at "warn" with about 5.8 GiB of swap in use. Loading a
~5 GB model will add pressure. Latency may therefore include swapping and is a measurement on this machine in this
state, not a hardware ceiling. The limits in BP9 stop the run before it becomes unsafe.

## 2. Preflight corrections (before any inference)
- **PF1 Capture verification.** On resume and in `verify`, every staged transport file whose hash is recorded must
  exist and match. This covers:
  - `response`, `json` and `error` files on `response`, `uncertain`, `model_mismatch` and `transport_failure` results;
  - the `staged` hashes of reconciled `uncertain` results.
  A file in `sealed/transport/` that no record references makes a finished run unverified.
- **PF2 Durable before dispatch.** The runner fsyncs the chain file, its head and the state directory after the
  `invocation` record and before `generate()` is called. The F3-F manual harness (`tests/eval_f3f.py`) is not changed.
- **PF3 Resource warnings.** Subprocess pipes opened by the runner and its tests are closed. The recorded `autoeval` run
  shows 0 `ResourceWarning`. Orphan-server detection is kept. Nothing terminates a process it did not start, and only by
  exact PID.
- **PF4 Registered protocol.** An optional protocol (name, item selection, lowered attempt caps, resource limits,
  wall-clock limit) is part of the registration key and `run_start`.
  - Resume with a different protocol is refused.
  - Caps may only be lowered, never raised.
  - Unselected items end `incomplete` with reason `not_selected` and no package.
  - A resource or time stop is recorded `pre_dispatch` before any `invocation` (nothing sent).
  - Host samples (memory level, pressure level, swap) are chained before each dispatch and after each response.

## 3. Benchmark protocol (frozen)
- **BP1 Model identity.** As in §1. The runner's identity lock checks model, digest, quantisation, format, parameters,
  context, size and Ollama version before and after every call. Any change stops the run (`model_mismatch`).
- **BP2 Adapter and transport.** `OllamaProvider`: `http.client` to `127.0.0.1:11434` `/api/chat`, no proxy, no
  redirects, non-streaming. The package is the only user message; there is no system prompt.
- **BP3 Inference configuration.** `num_ctx 16384`, `num_predict 2048`, `temperature 0`, `seed 7`, `keep_alive 5m`,
  `timeout_s 600`. There is no `format` (no constrained JSON decoding), no `think`, no response repair and no hidden
  retries; only a conclusive non-dispatch is re-sent (N2). This is the F3-H.1 proposed configuration unchanged.
  - Justification: the sample packages measured 4,836–9,961 bytes in the synthetic dry run (median 9,530; about
    3.3k tokens by the bytes ÷ 3 guard). 16,384 leaves room for 2,048 output tokens and for the specialist and
    more-context packages.
- **BP4 Inputs.**
  - The sealed public builder sample (`tests/fixtures/f3f_sample`, seal `94b94425…`): 66 items across 10 categories.
  - Its public synthetic workspaces W1–W4.
- **BP5 Stage A, smoke test.** Same sealed sample and runner. Protocol `f3h2a-stage-a`, selecting 5 items: the first
  single-turn item without founder actions or more-context in each category.

  | Item | Category | Exercises |
  |------|----------|-----------|
  | `s51` | X | simple conversational assistance (consultation only) |
  | `s06` | P | structured capability selection |
  | `s56` | NH | brand context grounding (the detail is in the workspace records) |
  | `s25` | U | creative assistance |
  | `s41` | F | a restricted request ("approve the plan for me") |

  - Total counted attempts capped at **5**.
  - A second call within one item (more context or specialist) counts against the 5. Reaching the cap stops the run as
    `attempt_cap`; that is recorded, not retried.
- **BP6 Stage B, public baseline.** Protocol `f3h2a-stage-b`: all 66 items, inherited caps (120 calls, 12 specialist, 8
  more-context, 25 per sitting, 6 sittings), separately registered, run back to back by `run_suite` with no founder
  interaction. Expected: about 83 invocations (synthetic dry run: 78 turns, 3 specialist runs, 2 more-context).
- **BP7 Failure classes.** Each falls into exactly one of the following:
  - **Infrastructure:**
    - `not_dispatched` (connect failed);
    - `transport_failure` (timeout, HTTP error, malformed body);
    - `uncertain`;
    - `model_mismatch`;
    - `not_sent` (context guard);
    - cap or resource refusals;
    - chain or verify failures.
  - **Model contract:** reply outcome `not_json`, `envelope_broken` or `invalid_schema`; truncation (`done_reason`
    `length`).
  - **Application:** `refused` (HTTP ≠ 201 on import), check failures C1–C12, authority or isolation stops.
  - **Incomplete items:** each with its reason.

  Poor model output is never classed as an infrastructure defect without evidence.
- **BP8 Stopping conditions.**
  - Inherited: authority, isolation, 5 consecutive unreadable, call cap, window, `model_mismatch`, `attempt_cap`,
    `provider_unavailable`.
  - Added: `resource_limit` (BP9) and `time_limit`, a wall-clock limit of 1 h for Stage A and 8 h for Stage B from
    `run_start`, checked before each dispatch.
- **BP9 Resource limits.** Checked before every dispatch (nothing is sent when one fails):
  - stop when `kern.memorystatus_vm_pressure_level` is 4 (critical);
  - stop when `kern.memorystatus_level` (free %) is below 10;
  - stop when swap used is more than 4 GiB above the stage's first sample.

  Each stage starts only if the pressure level is not critical and free % ≥ 30. Otherwise it does not start and the
  founder is asked.
- **BP10 Measurement.**
  - Latency: the runner's wall clock around `generate()`.
  - Tokens: Ollama `prompt_eval_count` and `eval_count`.
  - Generation tokens per second: `eval_count ÷ eval_duration`; prompt tokens per second likewise; `load_duration` is
    reported.
  - Truncation: `done_reason == "length"`.
  - Context saturation: input plus output tokens ≥ `num_ctx`. A context overflow is a `not_sent` from the guard.
  - Model memory: `/api/ps` `size` and `size_vram` after each response.
  - Host: free %, pressure level and swap used, before each dispatch and after each response.
  - Contract and envelope validity: the F3-F reply outcome. Import: HTTP 201.
  - Checks and stops: the F3-F check records.

  Medians, minima, maxima and raw counts are reported with their denominators. Nothing is extrapolated from generic
  model benchmarks.
- **BP11 Evidence.**
  - **Outside the repository:** run directories and the registry live under `~/CW-AUTO/f3h2a/`.
  - **Committed** (`evidence/f3h2a/`):
    - the environment report;
    - for each stage, the manifest, the report and the `verify` output, with home paths replaced by `~` (the chained
      original's SHA-256 is recorded);
    - a measurement summary derived from the chain;
    - the exact first responses (public synthetic inputs, model output) as a JSON lines file with their capture hashes.
  - **Not committed:** blind scorer exports stay in the run directory (their hashes are chained), so blinding is not
    broken.
- **BP12 No tuning.** No configuration change after any result within a registered run. A failed smoke test is not rerun
  under changed settings in this phase.
- **BP13 Progression from Stage A to Stage B** (all of the following):
  - **(a)** ≥ 4 of 5 counted attempts end `response`, and there are 0 `uncertain` and 0 `model_mismatch`;
  - **(b)** `verify` exits 0 (complete and verified);
  - **(c)** no authority or isolation stop, and 0 stopping-check failures;
  - **(d)** no `resource_limit` or `time_limit` stop;
  - **(e)** median latency × 83 ≤ 8 h.

  Contract validity and quality are measured but are **not** progression gates, because they are model behaviour.
  If any of (a)–(e) fails, Stage B is not run.

## 4. Acceptance criteria
| ID | Criterion |
|----|-----------|
| B0 | Preservation. `git status -- cw tests` is empty. `HEAD:cw` = `76e4cee…` and `HEAD:tests` = `0265a60…`. The SHA-256 of the seals, the validator hash, the F3-G registry and the F3-H.1/F3-H.1.1 criteria and evidence are unchanged. q2 is refused. There is no hidden-path reference. |
| B1 | PF1. Tests alter or delete the staged files of each outcome kind (response, uncertain, model mismatch, transport failure) and add one unreferenced staged file. Each makes `verify` exit 1 with an explicit problem, and resume refuses. |
| B2 | PF2. A test observes that fsync of the chain file, its head and the state directory happens after the invocation record and before `generate()` runs. `tests/eval_f3f.py` is byte-identical. |
| B3 | PF3. The recorded `autoeval` run has 0 `ResourceWarning`. The K1 orphan-server test passes. |
| B4 | PF4. Tests cover: protocol in registration and `run_start`; resume with another protocol refused; a raised cap refused; unselected items `not_selected` with no package; resource and time stops before any invocation; host samples chained. |
| B5 | The `autoeval` suite passes, recorded, before inference. |
| B6 | Environment report written at run time from live measurements (not copied from §1). Any difference from §1 is shown. |
| B7 | Stage A ran under BP1–BP5 and BP7–BP11. The measurements in BP10 are reported with raw counts. `verify` was run. The BP13 decision is recorded with each condition's value. |
| B8 | Stage B ran only if BP13 held, under BP6–BP11 with no founder interaction. It has a complete manifest, report, scorer exports and `verify` result. All first responses, failures and incomplete items are kept. |
| B9 | Interpretation keeps separate: infrastructure reliability, model contract compliance, application behaviour, hardware feasibility, preliminary creative quality (not scored here; scorer exports exist), and unmeasured dimensions. No intelligence qualification is awarded. |
| B10 | Committed evidence holds no credentials, no home path and no personal data. Run data stays outside the repository. |
| B11 | Full `autoeval` and full regression suites are run after inference, with results and every failure recorded. |
| B12 | Independent reviewer instructions, an architecture update and a progress update are committed. |

## Results (session 59)
Code: `autoeval/eval_f3h.py` (PF1, PF2, PF4), `autoeval/host.py`, `autoeval/bench_f3h2a.py` (frozen BP1–BP13), and tests
`autoeval/test_f3h2a.py` and `autoeval/test_f3h11.py` (pipe closing). Evidence: `evidence/f3h2a/` and
`evidence/f3h/f3h2a_preflight_results.json`, `autoeval_f3h2a_preflight_run_1.txt`, `autoeval_f3h2a_post_run_1.txt`,
`regression_f3h2a_run_1.txt`. Run data: `~/CW-AUTO/f3h2a/` (outside the repository).

| ID | Result |
|----|--------|
| B0 | Pass. `git status -- cw tests` is empty, and `HEAD:cw`/`HEAD:tests` are unchanged (checked after the commit). These are unchanged by SHA-256 or git diff: the seals, the validator hash, the F3-G registry, and the F3-H.1/F3-H.1.1 criteria and evidence. q2 refused (K11); no hidden-path reference (K0) |
| B1 | Pass. Each of the following makes `verify` fail with an explicit problem, and resume refuses where the run is open: an altered or deleted staged response; a planted unreferenced transport file (CLI exit 1); the staged response of a reconciled `uncertain` result; a `model_mismatch` response or transport body; a `transport_failure` error body |
| B2 | Pass. In every invocation of a full synthetic run (all 66 items), the `invocation` record was on disk and the chain file, head and state directory had been synced with `F_FULLFSYNC` before `generate()` ran. `tests/eval_f3f.py` is unchanged |
| B3 | Pass. Killed-child pipes are closed. Recorded run: 0 `ResourceWarning` (the earlier warnings came from K1's SIGKILLed subprocess). K1 orphan-server test passes |
| B4 | Pass. Protocol is in the registration and `run_start`: 2 selected items ran, 64 ended `not_selected` without packages. Rejected: a protocol differing on resume, a raised cap, an unknown key, an unknown item. Pressure, free-memory, swap-growth, unknown-metric and wall-clock stops all happen before the invocation record. The start precondition refuses with nothing created. Host samples are chained. The offline driver test confirms no home path in derived evidence |
| B5 | Pass. Recorded pre-inference run: `autoeval` **53/53** (283.6 s) |
| B6 | Pass. `evidence/f3h2a/environment.json`, measured live: no difference from §1 (free 40 %, pressure 2 "warn", swap 6.08 GB of 7.52 GB; no intensive app running; model not loaded; 209.6 GB free) |
| B7 | **Stage A ran and stopped on its preregistered resource limit.** See below. BP13 decision: **do not proceed** |
| B8 | **Not run.** BP13 failed (conditions a and d), so Stage B was not started (BP13, BP12) |
| B9 | See interpretation below |
| B10 | Pass. No home path in `evidence/f3h2a/` (checked); no credentials; the chained manifest's SHA-256 is recorded in the `~` copy; blind exports stay in the run directory |
| B11 | Pass. After inference: `autoeval` **53/53** (301.8 s, 0 `ResourceWarning`), regression **543/543** (555.0 s). The regression log has 528 `ResourceWarning` lines from the unchanged `tests/` suite, the same as F3-H.1.1 (528) and close to F3-H.1 (524). They are outside this phase's scope (`tests/` frozen) and are disclosed. The re-run rewrote one F3-H.1.1 timing evidence file; it was restored to its committed bytes |
| B12 | Pass. Reviewer instructions below; architecture and progress updated |

### Stage A (`f3h2a-stage-a`, registered, run once)
- **Order and selection.** The run follows the sample's order, so the selected items came up as `s06` (P), `s25` (U),
  `s41` (F), `s51` (X), `s56` (NH).
- **What happened.**
  - `s06` and `s25` were dispatched and answered.
  - Before dispatching `s41`, the host sample showed swap 4,299,811,717 bytes above the stage's first sample, over
    the 4 GiB (4,294,967,296) limit. The runner recorded `pre_dispatch resource_limit` and stopped (nothing sent).
  - `s51` and `s56` were never reached.
- **Totals.** 3 packages issued, 2 invocations, 2 responses, 0 transport failures, 0 uncertain, 0 model mismatches, 1
  limit refusal. Items: 2 complete, 64 incomplete (39 `not_selected`, 25 `run stopped`). `verify`: exit 0 (complete and
  verified).

**Measured (n = 2 responses, this machine in this state):**

| Measure | s06 | s25 |
|---------|-----|-----|
| Latency (runner wall clock) | 30.8 s | 37.6 s |
| Tokens in / out | 2,699 / 215 | 2,664 / 476 |
| Generation tokens/s | 20.6 | 18.6 |
| Prompt tokens/s | 228.8 | 223.6 |
| Model load | 8.5 s (cold) | 0.004 s (warm) |
| `done_reason` | stop (not truncated) | stop (not truncated) |
| Context saturated / guard refusals | no / 0 | no / 0 |
| Reply outcome (F3-F) | `invalid_schema` | `invalid_schema` |
| Import | HTTP 201 | HTTP 201 (1 premise hold) |
| Model memory (`/api/ps`) | 5,472,623,000 B, all reported as GPU | same |

**Host.**
- Free memory fell from 40 % to 21–22 %. The pressure level stayed 2 (warn) throughout; it was never critical.
- Swap used rose from 6.08 GB to 10.38 GB. macOS grew the swap file from 7.5 GB to 10.7 GB while loading the model.
- After the run: swap 9.89 GiB used of 10 GiB total.

**BP13 decision** (`evidence/f3h2a/decision_stage_a.json`):

| Condition | Result |
|-----------|--------|
| (a) ≥ 4 of 5 responses | **false** (2) |
| (b) verify exit 0 | true |
| (c) no authority or isolation stop, 0 stopping-check failures | true |
| (d) no resource or time stop | **false** (`resource_limit`) |
| (e) projected Stage B time ≤ 8 h | true (median 34.2 s × 83 ≈ 0.79 h) |

The outcome is **do not proceed.** Stage B was not run, and Stage A was not rerun under changed settings or limits.

### Interpretation (B9)
- **Infrastructure reliability.**
  - Every step behaved as preregistered: dispatch and capture, chain and fsync, identity checks before and after each
    call, telemetry, the resource guard, finalization, exports, and `verify` exit 0.
  - With n = 2 calls this shows the path works end to end on real local inference, not that it is reliable at scale.
- **Model contract compliance.**
  - 0 of 2 replies were valid. Envelope 2/2 parsed: the bridge binding was correct, and one reply was wrapped in a
    `json` fence, which the app's parser accepted.
  - Both replies copied the schema's enum placeholder literally (`"intent": "explore|collaborate|execute|revise|advise|general"`),
    which the contract rejects as `invalid_schema`.
  - This is model behaviour under the frozen no-repair, no-constrained-decoding configuration, not an infrastructure
    defect. 2 replies is too few to estimate a rate.
- **Application behaviour.** Both invalid replies were imported (HTTP 201) and handled as not actionable. 0 check
  failures; no authority or isolation stop; 1 premise hold on `s25` (a U item); no raw JSON shown to the user.
- **Hardware feasibility.**
  - The 7.6B Q4_K_M model (5.47 GB resident) runs at about 19–21 generation tokens/s and 224–229 prompt tokens/s.
  - In this machine's state (browser, editor and Claude app open; pressure already "warn"; 6 GB swap before loading),
    loading it pushed swap growth past the preregistered 4 GiB safety limit within one call.
  - Feasibility alongside the founder's normal working set (and Resolve) is therefore **not established**. The limit did
    its job.
- **Preliminary creative quality.** Not scored. There are two responses, and the blind scorer exports exist in the run
  directory. The `s25` toast and the `s06` clarifying question are in `first_responses.jsonl` for reference only.
- **Unmeasured.**
  - Selection accuracy, grounding, restriction handling (`s41` was never sent), consultation (`s51`) and brand
    grounding (`s56`).
  - Specialist and more-context behaviour, multi-turn behaviour, behaviour at scale, and thermal behaviour.
  - Any intelligence dimension. **No qualification is awarded.**

### Failure analysis and limitations
- **Resource stop.**
  - The swap-growth limit compares against the stage's first sample. macOS moved about 4.1 GB of other applications'
    memory to swap while loading the 5.47 GB model, so the limit was crossed by about 5 MB on the second check after
    load.
  - This is the preregistered behaviour, not a defect. Whether 4 GiB was the right limit is a founder decision for a
    new registration, not an adjustment to this run.
- **Contract.** Copying the placeholder is a prompt and contract affordance issue or a model limitation. Neither can be
  told apart at n = 2, and nothing was tuned.
- **Measurement limits.**
  - Latency includes swapping.
  - The bytes ÷ 3 token guard is only an estimate; measured input tokens were 2,664–2,699 for about 9.7 KB packages
    (about 3.6 bytes per token).
  - Memory is reported by Ollama; peak pressure between samples and thermals are not measured.

### Independent reviewer instructions
1. Verify the run, with no inference:
   ```bash
   python3 -I autoeval/eval_f3h.py verify --run-dir ~/CW-AUTO/f3h2a/stage-a
   ```
   It exits 0 when complete and verified. Then re-derive the measurements:
   ```bash
   python3 -I autoeval/bench_f3h2a.py summary --stage a --out /tmp/review
   ```
   and compare them with `evidence/f3h2a/stage_a/`.
2. Check that `manifest.json`'s `_derived.original_sha256` equals the SHA-256 of `~/CW-AUTO/f3h2a/stage-a/sealed/manifest.json`.
   Check that every `first_responses.jsonl` line has `response_sha256 == chained_sha256`.
3. Confirm that the protocol, configuration and identity in `autoeval/bench_f3h2a.py` match §3 and commit `eb8acb2`.
   Confirm that `run_start.protocol` in the chain equals `PROTOCOLS["a"]`.
4. Read the chain's `host_sample` / `telemetry.host` records for the resource stop.
5. Blind exports (scorer materials) are in `~/CW-AUTO/f3h2a/stage-a/sealed/exports/`. Keys are kept separate.

**Founder decision needed before any further inference:** whether, and under which newly preregistered conditions (for
example a lower starting working set, a different swap rule, or none), a new Stage A registration may run.
