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

## Results
_Pending._
