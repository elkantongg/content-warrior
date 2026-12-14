# F3-H.1.1 Automated evaluation integrity closeout — acceptance

_Criteria K0–K12 and rules N1–N16 committed before any F3-H.1.1 code (session 58). Baseline `25787dc`._

## Scope and status of F3-H.1
An independent architectural review conditionally accepted F3-H.1 (`25787dc`) and found integrity weaknesses. This milestone
fixes them inside `autoeval/` and its docs and evidence. `cw/`, `tests/`, the seals, the validator, the F3-F/F3-G criteria
and the suspended F3-G run stay unchanged. There is no live inference, download, install or spend, and no F3-H.2.

**Prospective corrective amendment (not retroactive).** The F3-H.1 criteria J0–J14 and results (`docs/F3H1_ACCEPTANCE.md`,
`evidence/f3h/f3h1_results.json`, `evidence/f3h/autoeval_run_1.txt`) are preserved unchanged. They remain the record of
what F3-H.1 tested. Under F3-H.1 rule M6, a timeout, HTTP error or interrupt after a request may have left this machine
paused the run, and `resume` re-sent the same package. That policy could let a second, regenerated response be evaluated
in place of the first. From F3-H.1.1 on, it is replaced by N2–N4. No F3-H.1 run evaluated a model (all were synthetic or
test doubles), so no qualification result is affected. F3-H.1 tests whose expectations encode the old retry policy (J4 mid-run
re-send, J4 attempt and streak limits, J5, J6 interrupt-before-capture, J6 capture-lost, J8 Ollama pause, J11 q2) are
amended to the new policy. Each amendment is listed in the results. Historical evidence files are not overwritten.

## Rules (fixed before code)
- **N1 Invocation ledger.** Before any inference request, the runner chains an `invocation` record (step, attempt, package
  hash). Each invocation ends in exactly one `invocation_result`: `not_dispatched` (conclusively never sent), `response`
  (captured), `transport_failure` (sent or possibly sent; no usable response), `uncertain` (completion unknown: crash,
  interrupt, lost process) or `model_mismatch`. `pre_dispatch` records failures before any invocation (identity
  unreachable, preflight refusal); they are not invocations. `import_started` precedes every import; the F3-F `reply` record
  is the import; `abandon` is chained with a `tainted` flag.
- **N2 Conclusive non-dispatch only.** A package may be attempted again only if every earlier attempt is `not_dispatched`
  or `pre_dispatch`. For Ollama, that means the TCP connection itself failed (no request bytes written). A synthetic script
  must raise `NotDispatched` explicitly. A timeout is never proof of non-dispatch.
- **N3 Taint.** An item whose package was dispatched (or possibly dispatched) without an imported reply is tainted: it is
  ended `incomplete` and no further package is issued for it. This covers transport failure, uncertain completion, a
  response model or digest change, expiry after dispatch and an uncertain import. This holds on every path: the same
  sitting, `resume`, and after a SIGKILL at any point.
- **N4 Reconciliation.** On `resume`, every invocation with no result is closed as `uncertain`, with any staged evidence
  hashed, and its item is tainted. A captured response whose reply file is missing is restored from the staged copy and
  imported (no new call). An `import_started` with no `reply` record taints the item.
- **N5 Capture order.** After `generate` returns, the runner writes the raw transport body and the response body to
  `sealed/transport/` (flushed and fsynced) first. It then chains the `response` result with their hashes, then writes the
  reply file atomically, then collects telemetry. Telemetry failure never discards a captured response. Error and malformed
  transport bodies are preserved the same way.
- **N6 Attempt caps.** Inherited package caps stay. In addition, invocations other than `not_dispatched` are counted
  against the same ceilings: 120 total, 25 per sitting, 12 specialist (2 per item), 8 more-context. Total → stop
  `attempt_cap`; sitting → sitting ends; specialist or more-context → package abandoned undispatched, item incomplete.
  Expiry after dispatch never re-exports (N3).
- **N7 Exclusive execution.** `start`, `resume` and `finalize` hold an exclusive non-blocking lock on `<run-dir>.lock`; a
  second process is refused (`busy`). Registration happens under an exclusive registry lock with an atomic write, and the
  run directory is created with an exclusive `mkdir`.
- **N8 Code fingerprint.** The fingerprint is a SHA-256 over the actual contents of every execution-relevant file: `cw/`
  (all files), `tests/*.py`, `tests/fixtures/f3f_sample/*`, `autoeval/*.py`; `__pycache__` is excluded. Any change refuses
  resume.
- **N9 Identity at inference boundaries.** For genuine adapters, identity (model, digest, quantisation, format, parameters,
  context, Ollama version) is re-read before every invocation and again after every response. A change before → stop
  `model_mismatch` (not dispatched). A change after → response preserved, not imported, stop `model_mismatch`. A digest
  change under an unchanged tag is a change. Limitation: Ollama does not report the digest per response, so a swap and
  swap-back inside one call is undetectable.
- **N10 Local-only transport.** Ollama calls use `http.client` directly to the literal loopback address (`localhost` →
  `127.0.0.1`), so there is no proxy and no redirect following. A 3xx is a failure with the body preserved. Remote or cloud
  models (`cloud` tags, `remote_host`/`remote_model` metadata) are refused. Identity fails closed when the digest,
  quantisation, format, parameters or size cannot be established. Chat bodies must be a JSON object with `done: true`, a
  string `model` and `message.role == "assistant"` with string `content`; otherwise `transport_failure`, raw body preserved.
- **N11 Finalization.** Finalization is idempotent and recoverable without inference. App results: an unchained file is
  moved aside (kept), recomputed and chained, with the recovery itself chained. Exports: written in a staging directory,
  renamed into place, then one `exports_sealed` record hashes every export file; unchained partial exports are moved aside
  and redone. Manifest: an unchained file is chained if byte-identical to the re-derivation, otherwise moved aside and
  rewritten. The report is re-derived from the sealed manifest. Sealed (chained) evidence is never rewritten.
- **N12 Verifier.** `verify` checks: chain; F3-F `verify_sealed()`; packages, reply files, staged responses and transport
  bodies against invocation results; transcripts; app results; export files and label mappings (key ⇄ transcripts labels,
  key covers every scenario item once, categories agree); manifest re-derivation; report re-derivation; completeness (run
  ended, results, exports, manifest, report). `verified: true` only when complete with no problems. The CLI exit status is
  non-zero otherwise.
- **N13 Registry location.** Registries must be outside the repository (refused inside), and so must automated run
  directories.
- **N14 q2 disabled.** Automated q2 runs are refused outright. A free-text authorisation string is not approval. Enabling q2
  needs a future, separately preregistered phase with a verifiable authorisation mechanism.
- **N15 Honesty.** The loopback Ollama double proves transport logic only, never genuine local inference.
- **N16 Confidentiality.** As M14: no reference to the founder's hidden directories.

## Acceptance criteria (pass/fail fixed before code)
| ID | Criterion | Pass |
|----|-----------|------|
| K0 | Preservation | `git rev-parse HEAD:cw HEAD:tests` after the commit = `76e4cee4…` / `0265a602…`; seal, validator hash and the F3-G registry byte-identical; F3-H.1 historical evidence files byte-identical; 0 hidden-path references |
| K1 | Abrupt termination after dispatch | A subprocess SIGKILLed (by exact PID) while the loopback double holds its chat request: resume closes the invocation as `uncertain`, the item is incomplete, the double receives 0 further chat requests for that item, the run completes and verifies |
| K2 | Timeout after receipt | The double receives the request and stalls past `timeout_s`: `transport_failure` (timeout), item incomplete, 0 re-sends across resume |
| K3 | Crash windows | SIGKILL (a) after `generate` returns, before staging → `uncertain`, incomplete, no re-call; (b) after staging, before the result is chained → `uncertain` with the staged hashes recorded, incomplete; (c) after the result is chained, before the reply file → restored from staging, imported, 0 new calls; (d) after `import_started`, before the reply record → incomplete, no re-call; (e) after the reply record, before `step_done` → no new package for that step |
| K4 | Non-dispatch retry | Conclusive `NotDispatched` pauses the run, and resume re-sends the byte-identical package (3 per package, streak 5 → stop); a dispatched failure (synthetic `ProviderUnavailable`) is never retried |
| K5 | Attempt caps | With the ceilings lowered in test, the total (→ stop `attempt_cap`), sitting, more-context and specialist attempt limits bind on invocations; `not_dispatched` attempts are not counted; expiry after dispatch → incomplete with no re-export |
| K6 | Concurrency | Concurrent start on one dir: exactly one run; concurrent start with the same registration in two dirs: exactly one; resume while another process holds the run: refused `busy`; chain verifies; at most one chat request per package |
| K7 | Evidence verification | A clean finished run → `verified: true`, exit 0. Each of these → explicit problem and exit ≠ 0: altered transcript line, app results, export file, label mapping, transport body, staged response, reply file, manifest, report; a missing manifest; an unfinished run (`verified: false`) |
| K8 | Interrupted finalization | Interrupts after app results write, after export staging, after export rename, and after manifest write: `finalize` recovers with 0 provider calls; the recovery is chained; moved-aside files are kept; the run verifies |
| K9 | Transport hostility | Redirect (307) on chat → `transport_failure`, hostile target 0 requests, body preserved; redirect on metadata → start refused; `HTTP_PROXY`/`http_proxy`/`ALL_PROXY` pointing at a hostile server → 0 requests to it; non-JSON chat body and missing `message` → `transport_failure` with the raw body preserved; missing digest, `remote_host` or a `cloud` model → refused |
| K10 | Identity boundaries | Digest change under the same tag between calls → stop `model_mismatch` before the next chat; digest change during a call → response preserved, not imported, stop; quantisation change → stop |
| K11 | Fingerprint, telemetry, registry, q2 | A content change in a fingerprinted file refuses resume (`code_changed`); `/api/ps` failure (500 or malformed) after a response → response imported, telemetry null with a reason; registry or run dir inside the repo refused; q2 refused even with an authorisation string |
| K12 | Regression | `python3 -m unittest discover -s autoeval` (F3-H.1 tests as amended + F3-H.1.1) and `python3 -m unittest discover -s tests` run; every failure is kept and disclosed; no `tests/` or `cw/` file changes |

## Results (session 58)
Code: `autoeval/eval_f3h.py`, `autoeval/providers.py`; tests `autoeval/test_f3h11.py` (new) and `autoeval/test_f3h.py` (F3-H.1,
amended prospectively). Evidence: `evidence/f3h/f3h11_results.json`, `f3h1_tests_under_f3h11.json`, `autoeval_f3h11_run_1.txt`,
`regression_f3h11_run_1.txt`. The F3-H.1 evidence files are byte-identical (SHA-256 checked).

| ID | Result |
|----|--------|
| K0 | Pass. `git status -- cw tests` empty; `HEAD:cw`/`HEAD:tests` unchanged (`76e4cee…`/`0265a60…`); SHA-256 of the F3-H.1 criteria, evidence, Q2 seal, validator hash and F3-G registry unchanged; no hidden-path reference in `autoeval/` |
| K1 | Pass. The runner subprocess was SIGKILLed (exact PID) while the double held its chat request. Resume was first refused (`orphan_server`, chain unchanged; see finding 1). After that exact app-server PID was stopped: `uncertain`, item incomplete, 1 chat for the package in total, run complete 65/66, verified |
| K2 | Pass. A stall after receipt led to `transport_failure` (`ProviderTimeout`), 1 chat for the package, item incomplete, the run continued; a changed stored transport body fails `verify` |
| K3 | Pass. Subprocess self-SIGKILL at each window: (a) after receive → `uncertain`, no staged evidence, 0 re-calls; (b) after staging → `uncertain` with the staged hash recorded, 0 re-calls; (c) after the result is chained → restored from staging, imported, 0 re-calls, 66/66; (d) after `import_started` → `import_uncertain`, incomplete, 0 re-calls; (e) after the reply record, before its check record → no new package, item incomplete (the import's checks were never recorded: tainted, finding 2) |
| K4 | Pass. A dispatched failure (synthetic `ProviderUnavailable`) → 1 attempt, `transport_failure`, incomplete, no pause; conclusive non-dispatch → J4 (amended): pause, identical re-send, limits 3/5 |
| K5 | Pass. Total 3 → stop `attempt_cap` after 3 counted invocations (+1 `not_dispatched`, not counted); sitting 2 → [2, 2, 2, 2, 2, 2] then the F3-F sitting cap; more-context/specialist 0 → 3 packages abandoned undispatched; expiry after dispatch → `expired`, item incomplete, 0 re-exports |
| K6 | Pass. Concurrent start on one dir → one run, one refused; same registration in two dirs → one run, other `one_shot`; resume and finalize while held → `busy`; chain verifies; ≤ 1 dispatched invocation per package |
| K7 | Pass. Clean → exit 0, `verified: true`. Altered transcript, app results, export file, label mapping, staged response, reply file, manifest, report and a missing manifest → exit 1 with an explicit problem; transport body (K2) detected; unfinished run → `verified: false`, missing `run not ended` |
| K8 | Pass. Unchained app results, interrupts after export staging, after export rename and after the manifest write, then a subprocess `finalize`: recoveries `app_results_unchained, exports_staging, exports_staging, exports_unchained` chained and moved-aside files kept; 0 provider calls; verified. SIGKILL during finalize → unverified until `finalize` recovered, then verified |
| K9 | Pass. Chat 307 → `transport_failure` with status 307, body preserved, hostile target 0 requests; metadata redirect → start refused; `HTTP_PROXY`/`http_proxy`/`ALL_PROXY` → hostile 0 requests; non-JSON and message-less bodies → `transport_failure`, raw preserved; missing digest and `remote_host` → refused, nothing created; `cloud` names refused |
| K10 | Pass. Digest or quantisation change between calls → stop before the next chat (2 chats); digest change during a call → response staged, not imported, stop `model_mismatch` |
| K11 | Pass. Content change in a fingerprinted file → `code_changed`; `/api/ps` 500, malformed or a raising `resources()` → response imported, telemetry null with a reason; run dir or registry inside the repo refused (no files, no lock); q2 refused with an authorisation string |
| K12 | Pass. Regression run 1 **543/543** (538.7 s); `autoeval` run 1 **45/45** |

**Findings made during the build (fixed, disclosed):**
1. A SIGKILLed runner leaves the app server it started (`harness.Server`, a child of the runner) running on the run's data
   dir. The runner now chains `server_started` (PID). `resume` refuses with `orphan_server` while that exact PID, with
   this run's data dir in its command line, is alive. The founder stops that one process; the runner never kills
   processes. Two such orphans, left by this session's own dev test runs, were stopped by exact PID after their command
   lines were checked.
2. A runner killed between an import and its check record left an import whose app checks (C1 needs the before-snapshot)
   could never be recorded. Such items are now tainted (incomplete).
3. `reconcile` records lacked the package hash. They now carry `package_sha256` and `sub`.

**Amended F3-H.1 tests (prospective, N2–N4, N12, N14):** J4 mid-run, J4 three attempts and J4 five consecutive (now
`NotDispatched`); J5 (timeout → incomplete, no re-send); J6 interrupt-before-capture (→ `uncertain`, incomplete); J6
capture-lost (→ restored and imported); J7/J8 pauses (now `NotDispatched`; the Ollama pause uses metadata down before the
first chat); J1 verifier output shape; J11 (q2 → `q2_disabled`); J13 telemetry read from `telemetry` records. All other
expectations are unchanged.

**Dev runs before the recorded run (kept):**
- F3-H.1 tests under the new code: 1 failure and 3 errors (a test variable shadowing a helper; the verifier crashing on a
  malformed manifest, made robust; the J1 verifier shape).
- F3-H.1.1 module run 1: 4 errors (two test registries reused; two orphan app servers, finding 1).
- Run 2: 2 failures (finding 3; a reused K3 registry).
- K1/K3 re-run: pass.
- Recorded `autoeval` run 1: **45/45**.

**Limitations:**
- Ollama reports no digest per response, so a swap and swap-back inside one call is undetectable (N9).
- A timeout or crash after dispatch always costs the item (by design: no regeneration).
- The orphan-server guard needs the founder to stop one process after an abrupt kill.
- Locks are advisory `flock` on the local filesystem; a network filesystem is unsupported.
- The loopback double proves transport logic, not genuine inference.
- Nothing here measures any model.
