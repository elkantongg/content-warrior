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

## Results
_Pending._
