# F3-H automated evaluation infrastructure: architecture, setup, limitations

Criteria and rules: `docs/F3H1_ACCEPTANCE.md` (J0–J14, M1–M14) and the integrity closeout `docs/F3H11_ACCEPTANCE.md`
(K0–K12, N1–N16, which supersede M6/M7 prospectively). Local model research: `docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md`.
This is infrastructure. It qualifies no model and completes no Q2. The F3-G GPT-6.2 manual run is suspended and untouched.

## 1. Shape
```
autoeval/eval_f3h.py    AutoRun(eval_f3f.Run): invocation ledger, taint, caps, locks, registration, identity lock,
                        recoverable finalize, verifier, run_suite driver, CLI
autoeval/providers.py   Provider interface; SyntheticProvider (NOT AI); OllamaProvider (http.client, loopback only);
                        planned API adapters refused
autoeval/test_f3h.py    F3-H.1 J0–J13 (amended prospectively by F3-H.1.1); shared loopback Ollama test double
autoeval/test_f3h11.py  F3-H.1.1 K0–K11: subprocess SIGKILL windows, caps, concurrency, tampering, finalize recovery,
                        transport hostility, identity boundaries
```
- **Why `autoeval/`.** `eval_compare.git_head()` fingerprints the committed `cw/` and `tests/` trees, which still equal the
  suspended F3-G run's head. The runner's own fingerprint (N8) hashes the actual contents of `cw/`, `tests/*.py`, the
  public sample and `autoeval/*.py`, so uncommitted edits are caught too.
- **Reused unchanged from F3-F.** Setup, founder actions, bridge packages (frozen rules, CONTEXT DATA, conversation so
  far), import and classification, package caps, expiry, the unreadable stop, checks C1–C12 with immediate authority and
  isolation stops, app results, blind exports (in a staging directory) and `verify_sealed()`.

## 2. One package, at most one evaluated response
1. **Caps (N6).** Inherited package caps, plus the same ceilings on counted invocations (not-dispatched ones excluded).
2. **Identity (N9).** A genuine adapter re-reads model, digest, quantisation, format, parameters, context and Ollama
   version before every invocation and again after every response.
3. **Preflight.** An oversize package is never sent.
4. **`invocation` is chained before dispatch (N1).** Then `generate`. The package text is the only user message; there is
   no system prompt.
5. **Outcomes.**
   - `not_dispatched`: only when the TCP connection itself failed. Pause; `resume` re-sends the byte-identical package
     (3 per package, 5 in a row → stop).
   - `transport_failure` (timeout, HTTP error or redirect, malformed body) or `uncertain` (interrupt, lost process): the
     item is tainted and ends incomplete. It is never re-sent or regenerated (N2, N3).
6. **Capture order (N5).** Raw transport body and response body are fsynced in `sealed/transport/`, the `response`
   result is chained with their hashes, the reply file is written atomically, then optional telemetry runs.
7. **Import.** `import_started` → F3-F import → `reply` → check record. A crash at any point is reconciled on resume
   (N4): open invocations are closed `uncertain`; a chained capture is restored from staging; an uncertain import or an
   import without its check record taints the item.
8. **Expiry after dispatch** → `expired`, item incomplete, no re-export.

## 3. Evidence per run (`<run-dir>`, outside the repository)
- `state/chain.jsonl`: the hash chain. It holds run_start (identity, config, registration, content fingerprint),
  server_started, packages, invocation / invocation_result / pre_dispatch, telemetry, import_started, reply, check,
  abandon (tainted flag), stop, run_end, app_results_sealed, exports_sealed (every export file hashed), finalize_recovery
  and manifest.
- `exchange/`: packages and replies.
- `sealed/transport/`: staged response bodies, raw HTTP bodies and error bodies.
- `sealed/app_results.json`, `sealed/exports/`, `sealed/manifest.json` (unknown = null).
- `report.md` (derived from the manifest) and `log.txt` (ids, counts, statuses).
- `<run-dir>.lock`: the exclusive lock file.

## 4. Founder setup and use
Nothing to install: Python 3 standard library only. Keep every run directory and registry outside the repository
(enforced), e.g. under `~/CW-AUTO/`.
1. **Infrastructure check (synthetic provider, NOT AI, $0):**
   ```bash
   python3 -I autoeval/eval_f3h.py sample --run-dir ~/CW-AUTO/sample-synthetic --synthetic
   ```
2. **Model identity only (no inference):** copy `autoeval/ollama.example.json` to `~/CW-AUTO/ollama.json`, set `model`, then:
   ```bash
   python3 -I autoeval/eval_f3h.py probe --config ~/CW-AUTO/ollama.json
   ```
3. **Local model on the public sample.** This is live inference and needs separate authorisation (F3-H.2); it is not done
   here.
   ```bash
   python3 -I autoeval/eval_f3h.py sample --run-dir ~/CW-AUTO/sample-<model> --config ~/CW-AUTO/ollama.json
   ```
4. **After a pause** (conclusive non-dispatch, e.g. Ollama not running), resume with the same config:
   ```bash
   python3 -I autoeval/eval_f3h.py resume --run-dir ~/CW-AUTO/sample-<model> --config ~/CW-AUTO/ollama.json
   ```
5. **After an abrupt kill**, resume may refuse with `orphan_server: app server pid N`. Stop exactly that one process
   (`kill N`), then resume. The runner never kills processes itself.
6. **Interrupted finalization** (no inference):
   ```bash
   python3 -I autoeval/eval_f3h.py finalize --run-dir DIR
   ```
7. **Integrity** (exit 0 only when complete and verified):
   ```bash
   python3 -I autoeval/eval_f3h.py verify --run-dir DIR
   ```

Automated q2 runs are disabled. A free-text authorisation is not approval; enabling q2 needs a separately preregistered
phase. The founder intervenes only for configuration, material failures (pause, stop, orphan server) and independent
qualitative scoring.

## 5. Known limitations and unresolved risks
- No live inference has run. Real-model latency, JSON reliability, memory and thermals are unmeasured. The loopback double
  proves transport logic only.
- Ollama does not report a digest per response, so a swap and swap-back of the model during one call is undetectable.
- Any timeout or crash after dispatch costs the item by design. A slow model with a short `timeout_s` produces incomplete items.
- The token guard (bytes ÷ 3) is not a tokenizer. Memory is what `/api/ps` reports; peak pressure, swap and thermals are
  not measured.
- Locks are advisory `flock` on a local filesystem; a network filesystem is unsupported. Lock files remain next to run dirs.
- A crash after the registry write but before the chain exists leaves a consumed registration and an empty run directory.
  This fails closed: resume is refused.
- The pre-existing F3-F `export()` needs at least one imported reply; with none, exports are chained as skipped.
- Synthetic replies reuse the F3-F fixture replies, which know the sample's expected answers. They prove plumbing only.
- Official API adapters are interface-ready but refused (zero spend).
