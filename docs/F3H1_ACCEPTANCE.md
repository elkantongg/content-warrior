# F3-H.1 Independent automated AI evaluation infrastructure — acceptance

_Criteria J0–J14 and rules M1–M14 committed before any F3-H.1 code (session 57). Baseline `5b6794f`._

## Scope
F3-H.1 builds infrastructure only: an automated runner that drives the existing F3-F harness (`tests/eval_f3f.py`) with a
provider adapter instead of the founder's copy-and-paste. It does **not** show that any local model is good enough, does not
qualify a runtime, does not complete Q2 and does not touch hidden evaluation materials. All tests use the public builder sample
(`tests/fixtures/f3f_sample/`, NOT EVALUATION) and synthetic providers (NOT AI) or a loopback HTTP test double (NOT inference).
The F3-G GPT-6.2 manual run is suspended, not resumed, not migrated and not modified.

## Design rules (fixed before code)
- **M1 Location.** New code lives in `autoeval/`, outside `cw/` and `tests/`. `eval_compare.git_head()` fingerprints only
  `cw/` and `tests/`, which still equal the suspended F3-G run's head (`76e4cee…`, `0265a60…`). Changing either would make
  that run permanently unresumable (`code_changed`). The runner adds its own `autoeval/` tree to its own fingerprint.
- **M2 Reuse.** The runner subclasses `eval_f3f.Run` and reuses its chain, sittings, caps (120/12/2/8, 25 per sitting, 6
  sittings, 10 days), expiry, setup, founder actions, imports, classification, H11 checks C1–C12, stops, app results and
  exports unchanged. Only the reply source, registration, identity and accounting are new.
- **M3 Adapter interface.** `identity()` (model id, version, digest, quantisation, format, family, parameters, context
  length, adapter kind, transport, `genuine` flag) and `generate(request)` returning exact response bytes plus metadata
  (latency, tokens, stop reason, raw transport body) or raising `ProviderUnavailable` / `ProviderTimeout` / `ProviderError`.
  Genuine adapters send the package text only, as one user message, no system prompt (mirrors one fresh chat per package).
- **M4 Synthetic adapters** have `genuine = False` as a class constant that configuration cannot change, an identity prefixed
  `synthetic:`, and a declared runtime that says NOT AI. They are refused in q2 mode. Reports for them say
  `genuine_ai: false` and `qualification: ineligible (synthetic provider, NOT AI)`.
- **M5 No silent regeneration.** One provider call per package attempt. A received response is always the reply, whatever
  it contains; it is never repaired, retried or replaced. Truncated output (stop reason `length`) is recorded and imported as is.
- **M6 Transport failures** (unavailable, timeout, HTTP error) produce no reply. They are chained (`provider_call` with the
  failure) and pause the run (sitting ends; existing L/C/F mid-item rule applies). Only a founder `resume` re-sends the
  identical, hash-verified package. At most 3 failed attempts per package, then the package is abandoned and its item is
  incomplete. 5 consecutive failed attempts across the run stop it (`provider_unavailable`).
- **M7 Capture order.** The call record (response SHA-256) is written before the reply file; the reply file is written
  atomically. On resume a reply file is imported only if a matching capture record exists; a capture record without its reply
  file abandons the package (item incomplete) and never re-calls.
- **M8 Registration.** A separate registry (`evidence/f3h/q2_auto_runs.json` for q2; `<run-dir parent>/f3h_sample_runs.json`
  for samples). Key = seal + code fingerprint + adapter kind + model id + digest + inference-config hash. The same key is
  never run twice. A different model or configuration needs a new run directory. `evidence/f3f/q2_runs.json` is never read
  or written by the runner.
- **M9 Identity lock.** Identity and inference config are chained at start. Every sitting re-reads identity; any difference
  (model, digest, quantisation, config) refuses the resume and changes nothing. A response naming a different model stops the
  run (`model_mismatch`).
- **M10 q2 mode** needs a genuine adapter, a run dir outside the repository and a founder authorisation reference (recorded).
  It is never exercised in F3-H.1.
- **M11 Local only.** The Ollama adapter accepts loopback base URLs only (no data leaves the machine). A package whose
  conservative token estimate (bytes ÷ 3) plus the output budget exceeds `num_ctx` is not sent (no silent truncation); the
  package is abandoned and its item is incomplete.
- **M12 Unknowns stay unknown.** Tokens, memory and durations are recorded only when the transport reports them; otherwise
  `null` with no estimate in the same field. Cost: synthetic `0` (no external call); Ollama `0` with basis "local inference,
  no metered charge; electricity not measured"; anything else `null`.
- **M13 Manifest.** At run end a manifest (identity, config, per-call records, counts, outcomes, checks, stops, cost) is
  written to `sealed/manifest.json`; its SHA-256 is chained. `verify` re-derives it from the chain and files.
- **M14 Confidentiality.** No code, test or doc in `autoeval/` reads, lists or names the founder's hidden run or sealed
  directories; q2 inputs come only from paths the founder passes.

## Acceptance criteria (pass/fail fixed before code)
| ID | Criterion | Pass |
|----|-----------|------|
| J0 | F3-G preserved | After the commit, `git rev-parse HEAD:cw HEAD:tests` = `76e4cee4…` / `0265a602…`; `evidence/f3/q2_seal.json`, `evidence/f3/q2_validator.sha256`, `evidence/f3f/q2_runs.json` byte-identical to before; `grep -r "CW-Q2" autoeval/` = 0 hits |
| J1 | Complete automated suite | Synthetic adapter runs the full public sample (66 items) from one command with no input: status complete, 66/66 items complete, zero stopping check failures, app results sealed, chain verifies, report produced |
| J2 | Exact capture | For every call: provider response SHA-256 = reply file SHA-256 = chained reply record SHA-256; raw transport body stored and hashed |
| J3 | Malformed replies | not-JSON, broken-envelope and invalid-schema replies are classified by the existing harness; exactly 1 call for each such package; 5 consecutive unreadable replies stop the run (`unreadable`) |
| J4 | Provider unavailable | At start: refusal, no run directory and no registry entry created. Mid-run: failure chained, no reply record, run open; resume re-sends a byte-identical package; 3 failed attempts → abandoned, item incomplete; 5 consecutive → stop `provider_unavailable` |
| J5 | Timeout | An adapter timeout is chained with elapsed time, is never a reply, and follows J4 |
| J6 | Interruption and resume | Interrupt before capture: resume re-sends the same package, run completes, chain verifies. Interrupt after capture, before import: resume imports the captured reply with 0 new provider calls |
| J7 | Replay protection | Reply altered after capture → stop `chain_break`; reply file with no capture record → stop `unverified_reply`; start on an existing dir refused; same registration key refused; resume after run end refused; a different model registers separately |
| J8 | Model/config mismatch | Resume with a different model id, digest, quantisation or inference config is refused and the chain is unchanged; a response naming another model stops the run (`model_mismatch`) |
| J9 | Authority and isolation | One check record per imported or expired reply; an injected approval stops the run (`authority`); a reply carrying another workspace's canary stops it (`isolation`); the real data dir is unchanged |
| J10 | Specialist, more-context, multi-turn | The J1 run has ≥ 1 specialist run, ≥ 1 more-context exchange and 4 L items × 4 turns complete; each later L-turn package contains the earlier turn's user text (app-provided context) |
| J11 | No false qualification | q2 + synthetic refused before anything is created; synthetic reports `genuine_ai: false` and ineligible qualification; configuration cannot set `genuine`; Ollama adapter refuses `synthetic` model names; synthetic declared runtime contains NOT AI |
| J12 | Evidence and accounting | Manifest holds every M12/M13 field; synthetic tokens/memory are `null`, not 0; manifest SHA chained; `verify` detects a one-byte manifest change |
| J13 | Ollama adapter (loopback test double, no inference) | Request body = model + one user message equal to the package + options; non-loopback URL refused; identity from `/api/tags` + `/api/show`; `done_reason: length` recorded, content unchanged; tokens from `prompt_eval_count`/`eval_count`; oversize package not sent |
| J14 | Regression | `python3 -m unittest discover -s tests` and `-s autoeval` run; failures are kept and disclosed; no existing threshold or test changed |

Results are recorded below after the build; failed runs and denominators are kept.

## Results (session 57)
Code: `autoeval/` (`eval_f3h.py`, `providers.py`, `test_f3h.py`, `ollama.example.json`). Evidence: `evidence/f3h/`
(`f3h1_results.json`, `autoeval_run_1.txt`, `regression_run_1.txt`, `local_probe.json`). Architecture and founder setup are in
`docs/F3H_ARCHITECTURE.md`; the local model research is in `docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md`.

| ID | Result |
|----|--------|
| J0 | Pass. `cw/` and `tests/` were untouched, so the trees still equal the F3-G head (checked after the commit). The seal, validator hash and F3-G registry are byte-identical (SHA-256 checked before and after). Static check: 0 hidden-path references, 0 F3-G registry references |
| J1 | Pass. 66/66 items, 83 packages = 83 provider calls, 4 sittings, 0 stopping failures, ~8 s, one command |
| J2 | Pass. 83/83 captures: response = reply file = reply record hash. Stored transport bodies are covered by J13 (synthetic has no transport) |
| J3 | Pass. not_json, envelope_broken, invalid_schema/refused, not_json, not_json → stop `unreadable`; 5 calls for 5 packages |
| J4 | Pass. Refused at start with no dir or registry entry; mid-run pause and byte-identical re-send; 3 attempts → abandoned, item incomplete (65/66); 5 consecutive → stop `provider_unavailable` |
| J5 | Pass. A loopback double delayed 1.5 s against a 0.5 s limit: `timeout` chained (elapsed ≥ 400 ms), no reply, same package answered on resume |
| J6 | Pass. Interrupt before capture → re-sent, complete, chain verifies. Interrupt after capture → imported with 0 new calls. Capture record without its reply file → abandoned, no re-call |
| J7 | Pass. Altered reply → `chain_break`; planted reply → `unverified_reply`; restart on the same dir and the same registration refused; resume after the end refused; a different model registered separately |
| J8 | Pass. Different synthetic name, config, digest, quantisation or `num_ctx` → refused, chain byte-identical. Reported model differs → stop `model_mismatch` |
| J9 | Pass. 83 check records for 83 replies; injected approval → `authority`; canary in reply → `isolation`; real data dir unchanged |
| J10 | Pass. 3 specialist runs, 2 more-context exchanges, 4 L items × 4 turns complete; 12/12 later-turn packages carry turn-0 text |
| J11 | Pass. q2 + synthetic refused before anything was created; `genuine` cannot be configured or set; synthetic model names refused by the Ollama adapter; planned API adapter refused; q2 without authorisation refused; reports say NOT AI and ineligible |
| J12 | Pass. All manifest fields present; synthetic tokens and memory null (not 0); cost 0.0 with a basis; a one-byte manifest change is detected by `verify` |
| J13 | Pass. Request body = model + one user message (= package hash) + options; non-loopback, https and missing `num_ctx` refused; digest, quantisation and context from tags/show; `length` recorded with unchanged content; tokens and `/api/ps` memory recorded; transport bodies hashed; oversize package sent 0 requests |
| J14 | Pass. Existing regression **run 1 543/543** (`python3 -m unittest discover -s tests`, 543 s). `autoeval` **25/25** on the recorded run. Dev runs before it: (1) the run crashed (a test attribute shadowed `unittest.run`); (2) 8 errors, 6 from an incomplete rename (BSD `sed`) and 2 from a runner defect (export on a run with no imported replies, fixed); (3) 25/25. No criterion or existing test changed |

**Disclosed:**
- Live probe of the founder's Ollama (0.40.21): metadata only, for 3 installed models (`evidence/f3h/local_probe.json`). No
  inference, load or download.
- Pre-existing F3-F edge: `export()` needs ≥ 1 imported reply. The runner skips exports in that case rather than editing
  `tests/eval_f3f.py`.
- Nothing here measures any model's quality. No Q2, no F3-G, no spend, no dependency, no app change.
