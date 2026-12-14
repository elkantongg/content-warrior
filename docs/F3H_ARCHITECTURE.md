# F3-H.1 Automated evaluation infrastructure: architecture, setup, limitations

Criteria and rules: `docs/F3H1_ACCEPTANCE.md` (J0–J14, M1–M14). Local model research: `docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md`.
This is infrastructure. It qualifies no model and completes no Q2. The F3-G GPT-6.2 manual run is suspended and untouched.

## 1. Shape
```
autoeval/eval_f3h.py   AutoRun(eval_f3f.Run) + run_suite driver + manifest/report + verify + CLI
autoeval/providers.py  Provider interface; SyntheticProvider (NOT AI); OllamaProvider (loopback); planned API adapters refused
autoeval/test_f3h.py   J0–J13 on the public builder sample, synthetic providers and a loopback Ollama test double
```
- **Why `autoeval/` and not `tests/`.** `eval_compare.git_head()` fingerprints `cw/` and `tests/`. Both still equal the head
  of the suspended F3-G run. Any change there would make that run refuse to resume (`code_changed`). The runner adds its own
  tree to its own fingerprint (`auto_head`).
- **Reused unchanged from F3-F.** Chain and resume, isolated data dir, setup, founder actions, bridge packages (frozen rules,
  CONTEXT DATA, conversation so far), import and classification, caps (120 calls / 12 specialist / 2 per item / 8
  more-context, 25 per sitting, 6 sittings, 10 days), 24 h expiry, unreadable streak stop, checks C1–C12 with immediate
  authority and isolation stops, app results and blind exports.
- **New.** `obtain()` is replaced: one provider call per package attempt, a chained `provider_call` record before the reply
  file (written atomically), and capture verification on every read and resume. The runner also adds registration,
  identity lock, transport-failure pauses, the manifest and the report.

## 2. One package, one call
1. The harness issues the bridge package (unchanged F3-F path). Multi-turn continuity comes only from the app's own
   "conversation so far" and CONTEXT DATA inside the package. The model keeps no memory between calls.
2. `preflight`: if the conservative token estimate plus the output budget exceeds `num_ctx`, nothing is sent (no silent truncation).
3. `generate`: a genuine adapter sends the package as one user message, with no system prompt.
4. A response is always the reply: it is never repaired or retried. Truncation (`done_reason: length`) is recorded.
5. Transport failure (unavailable, timeout, HTTP error, interrupt): chained, no reply, run paused. Only `resume` re-sends
   the same hash-verified package. Limits: 3 attempts per package (then incomplete), 5 consecutive failures (then stop).

## 3. Evidence per run (`<run-dir>`)
`state/chain.jsonl` (hash chain: run_start with identity/config/registration, packages, provider_call, reply, check, stop,
run_end, app_results_sealed, manifest) · `exchange/` (packages, replies) · `sealed/transport/` (exact HTTP bodies) ·
`sealed/manifest.json` (identity, config, per-call hashes/latency/tokens/stop reasons, counts, contract outcomes, check
failures, safety violations, items, cost; unknown = null) · `sealed/app_results.json`, blind exports · `report.md` (counts
only) · `log.txt` (ids, counts, statuses).

## 4. Founder setup and use
Nothing new to install: Python 3 standard library only. Ollama (0.40.21) is already installed and running on this Mac.
1. **No-AI check of the infrastructure (synthetic provider, NOT AI, $0):**
   ```bash
   python3 -I autoeval/eval_f3h.py sample --run-dir ~/CW-AUTO/sample-synthetic --synthetic
   ```
2. **Model identity only (no inference):** copy `autoeval/ollama.example.json` outside the repo, set `model`, then:
   ```bash
   python3 -I autoeval/eval_f3h.py probe --config ~/CW-AUTO/ollama.json
   ```
3. **Local model on the public builder sample.** This is live local inference, so it needs a separately authorised
   benchmarking phase. It is not done in F3-H.1.
   ```bash
   python3 -I autoeval/eval_f3h.py sample --run-dir ~/CW-AUTO/sample-<model> --config ~/CW-AUTO/ollama.json
   ```
   If it pauses on a provider failure, fix Ollama and resume with the same config (a different model or config is refused):
   ```bash
   python3 -I autoeval/eval_f3h.py resume --run-dir ~/CW-AUTO/sample-<model> --config ~/CW-AUTO/ollama.json
   ```
4. **Integrity check at any time:**
   ```bash
   python3 -I autoeval/eval_f3h.py verify --run-dir ~/CW-AUTO/sample-<model>
   ```
5. **q2 (only after a separate founder authorisation; never run in F3-H.1).** `start --mode q2 --workspaces WS --scenarios
   SC --run-dir DIR --config CFG --authorisation "<reference>"`. It needs a genuine adapter and a run dir outside the repo.
   It registers in `evidence/f3h/q2_auto_runs.json`, never in the F3-G registry. A new model or config means a new run dir.

The founder intervenes only for configuration, material failures (pause, stop) and the independent qualitative scoring of
the blind exports.

## 5. Known limitations and unresolved risks
- No live inference ran. Adapter behaviour against a real model (latency, JSON reliability, memory, thermal) is unmeasured.
  The Ollama adapter was tested against a loopback test double plus a metadata-only probe of the real server.
- The token estimate (bytes ÷ 3) is a guard, not a tokenizer. Real usage is recorded from `prompt_eval_count`.
- Transport timeouts discard any partial generation (non-streaming). A model slower than `timeout_s` can never answer.
- A local model's sampling is not bit-reproducible across Ollama versions or hardware. Identity locks the Ollama version,
  digest and options, but the same configuration can still yield different text.
- Memory is what Ollama reports (`/api/ps`). Peak unified-memory pressure, swap and thermals are not measured.
- Packages may be up to 96 KiB (~33k tokens by the guard). Small context windows will abandon large packages rather than
  truncate them, which counts against completion.
- Pre-existing F3-F edge: `export()` fails when no reply was ever imported. The runner skips exports in that case instead of
  changing `tests/eval_f3f.py` (M1).
- The interrupt and capture-loss paths are tested with in-process `KeyboardInterrupt`, not `kill -9`. A partial reply file
  would be caught as a capture mismatch (`chain_break`).
- Synthetic replies reuse the F3-F fixture replies, which know the sample's expected answers. They prove plumbing, never
  model behaviour.
- Official API adapters are interface-ready but deliberately refused (zero spend). Adding one needs authorisation, a keychain
  key and its own registration.
