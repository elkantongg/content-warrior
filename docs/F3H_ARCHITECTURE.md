# F3-H automated evaluation infrastructure: architecture, setup, limitations

Criteria and rules:
- `docs/F3H1_ACCEPTANCE.md` (J0–J14, M1–M14).
- The integrity closeout `docs/F3H11_ACCEPTANCE.md` (K0–K12, N1–N16, which supersede M6/M7 prospectively).
- The first local benchmark `docs/F3H2A_ACCEPTANCE.md` (B0–B12, PF1–PF4, frozen protocol BP1–BP13, results).
- Alternative model screening `docs/F3H2B_ACCEPTANCE.md` (D0–D8); runtime options `docs/F3H_RUNTIME_OPTIONS.md`.
- Resource-efficient feasibility `docs/F3H2A1_ACCEPTANCE.md` (C0–C12, A1–A7, RG1–RG5, pilots U/S, S1–S5). Local model research: `docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md`.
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
autoeval/host.py        macOS host samples (sysctl: free %, pressure level, swap), machine facts; read-only
autoeval/bench_f3h2a.py F3-H.2A driver: frozen config, identity and stage protocols; env, run, decide (BP13), summary
autoeval/test_f3h2a.py  F3-H.2A PF1–PF4 and the offline driver test
autoeval/bench_f3h2a1.py F3-H.2A.1 driver: readiness RG1–RG5 (metadata only), pilots U (num_ctx 8192) and S (f3-1 JSON
                        schema via Ollama `format`), A3 item accounting, S1–S5 screen and A2 contract floor recomputed
                        from the chain, sanitised logs
autoeval/test_f3h2a1.py F3-H.2A.1 corrections A1–A7 and the pilot driver, offline
autoeval/bench_f3h2b.py F3-H.2B candidate registration (`qwen3-vl:4b-instruct`); everything else reused from Pilot S
autoeval/test_f3h2b.py  F3-H.2B configuration, identity lock and readiness refusal, offline
```
- **Registered protocol (PF4).** An optional protocol is part of the registration and `run_start`. It may:
  - select items (others end `not_selected`, with no package);
  - lower attempt caps;
  - set resource limits and a wall-clock limit, checked before each dispatch; a failed check is `pre_dispatch` and a stop.

  Host samples are chained before each dispatch and after each response.
  F3-H.2A.1: the limits are also checked on the after-response sample (A6: `limit_exceeded`, the reply is kept, the
  next dispatch is refused), and a missing swap baseline fails closed (A7). Decisions are recomputed from the chain (A1).
- **Durability (PF2).** After every `invocation` record, the chain file, head and state directory are synced with
  `F_FULLFSYNC` before `generate()`. Ledger records (results, pre-dispatch, imports, abandons) are fsynced.
- **Capture verification (PF1).** Every staged file whose hash is recorded is checked, for every outcome. In a finished
  run, an unreferenced transport file fails `verify`.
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
- Live inference so far: 17 calls. `qwen2.5-coder:7b`: 2 in F3-H.2A Stage A, stopped by its swap limit
  (`docs/F3H2A_ACCEPTANCE.md`), and 5 each in pilots U and S (`docs/F3H2A1_ACCEPTANCE.md`; rejected on S5).
  `qwen3-vl:4b-instruct`: 5 in F3-H.2B (`docs/F3H2B_ACCEPTANCE.md`). Reliability at scale, JSON
  validity rates and thermals are unmeasured. The loopback
  double proves transport logic only.
- The identity lock includes the Ollama version, and Ollama updates itself on restart. An update between sessions therefore
  refuses the next run until the identity is amended (seen in F3-H.2A.1, 0.40.21 → 0.40.22). `readiness` does not check this.
- Staged files written just before an abrupt kill get their hashes recorded at reconcile time. A change made between the
  kill and the resume cannot be detected.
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

## 6. Architectural risk register
Updated in F3-I (session 63). Design and limits: `docs/F3I_ARCHITECTURE.md`.

| ID | Risk | Evidence | Status |
|----|------|----------|--------|
| R1 | **Ungrounded statements in reply text.** A false statement that the model does not declare in `claims` can reach the user, and a reply with no claims is still `valid` | F3-H.2A.1: pilots U and S both said a draft plan was locked, in `reply` only. F3-H.2B: all five replies declared no claims, and one gave wrong technical advice. **Correction (F3-I):** the first wording said reply text is not checked. Fixed-rule checks did already flag some undeclared specifics (prices, dates, names, offerings); project-state statements and deliverable text were the gap | **Partly mitigated.** Every statement now shows an origin (default `undeclared`), deliverables, proposals and advice get the same checks, and current records are shown beside the reply. **Open:** nothing decides whether a sentence is true. That needs a new contract version and a qualified model or checker |
| R2 | **Fixed-rule false negatives.** An invented specific can pass when part of it appears in the records | F3-I: "£30" is not flagged if a bare 30 is recorded | Open. The frozen check is unchanged, because earlier results depend on it. The statement still shows as `undeclared` |
| R3 | **Claims can be mislabelled.** A model can declare a fact as a creative idea, or a claim with the opposite meaning in the same words | By design of word matching | Open. Such text is never shown as verified |
| R4 | **Earlier AI replies return to the model unmarked** as conversation history, so an error can be repeated as if established | F3-I audit | Open. Marking them changes the evaluated context; belongs in a new contract version |
| R5 | **Cost, workspace and fictional-data settings are declarations.** The app cannot check a price or tell fictional data from real data | F3-I design | Accepted limit. Undeclared or metered routes send nothing |
| R6 | **Runtime identity is weak in the app.** A provider can return the right name for another model; a missing name is recorded as unknown; a renamed copy of a rejected model counts as unqualified, not rejected; a local address can hide a tunnel | F3-I design; `autoeval/` checks a digest, the app does not | Partly mitigated: a different name, a redirect and Ollama cloud tags are refused, and unqualified runtimes get no quality-critical work |
| R7 | **App changes stop the suspended F3-G run from resuming** in the main checkout | Code fingerprint in `tests/eval_compare.py` | Accepted. It stays resumable from a separate checkout of `302d119` |
| R8 | **No qualified runtime exists**, so creative drafting depends on the founder's manual bridge | F2-E, F3-H.2A.1, F3-H.2B | Open. F4 work that needs no model: `docs/F4_READINESS.md` |
