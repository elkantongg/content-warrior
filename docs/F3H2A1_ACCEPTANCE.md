# F3-H.2A.1 Resource-efficient runtime feasibility: criteria, protocols, results

Baseline `0c2e1bd` (F3-H.2A). Independent review accepted the F3-H.2A preflight and acknowledged the unsuccessful benchmark.
Everything above **Results** was written and committed before any correction code and before any inference.

**F3-H.2A is closed and stays closed.** Its Stage A run (`~/CW-AUTO/f3h2a/stage-a`), configuration, evidence
(`evidence/f3h2a/`), responses and BP13 decision are preserved. They are not resumed, re-summarised or overwritten.

**Scope.** Zero spend. Only the installed `qwen2.5-coder:7b` (the F3-H.2A BP1 identity). No downloads, installs, paid APIs,
cloud inference, hidden material or client data. Automated q2 stays disabled. `cw/`, `tests/`, the frozen criteria, the seals
and F3-G are unchanged. No UI work, no unrelated refactoring, no hardcoded creative intelligence and no qualification claim.
New code is in `autoeval/` only.

## 1. Targeted benchmark corrections (before inference)
- **A1 Decisions recomputed from evidence.** A progression or screening decision is always recomputed from the run's chain
  and `verify_run`, never read from a decision file. `bench_f3h2a.py run --stage b` recomputes the BP13 decision from
  `stage-a`. A decision file is a derived copy only; editing it changes nothing.
- **A2 Contract-compliance floor for future full public benchmarks** (prospective; F3-H.2A is not re-judged).
  - A full public benchmark (all 66 builder-sample items) may be proposed only after a registered pilot of the same model
    and configuration passes the screening gate in §5, including ≥ 4 of 5 valid contracts.
  - Inside a full benchmark, contract compliance = replies with F3-F outcome `valid` ÷ replies received. Below **0.80** the
    benchmark is recorded **contract non-compliant**. Its semantic and creative results are then reported as not
    interpretable, and it cannot support a progression recommendation.
  - Encoded as `contract_gate()` in `autoeval/bench_f3h2a1.py`, with a test.
- **A3 Item accounting.** Reports give separate counts, each with its denominator:
  - **selected** (by the protocol) and **unselected**;
  - of the selected: **completed** (item ended `complete`), **invalid** (at least one reply whose F3-F outcome is not
    `valid`; an invalid item may also be completed, so this is a separate count, not a partition), and **unattempted**
    (no invocation; the reason is kept, e.g. `run stopped`, `resource_limit`, `not_sent`).
  - Unselected items are never counted as stopped, and a stop never makes a selected item "unselected".
  - The same breakdown is derived for F3-H.2A Stage A as new evidence, without changing its committed evidence.
- **A4 Sanitised committed logs.** New committed logs and evidence replace:
  - the home directory with `~`;
  - the account name with `<user>`;
  - the host name with `<host>`;
  - the git e-mail with `<email>`.

  The original is kept outside the repository (`~/CW-AUTO/f3h2a1/logs/`). Its SHA-256 is recorded in the committed copy's
  header.
- **A5 Historical disclosure.** The committed history already contains the home path (which names the account) in earlier
  evidence. This is documented with a count in Results, not rewritten (no history rewrite, no force-push).
- **A6 Limits after responses.** The BP9 limits (critical pressure, minimum free %, swap growth, metrics available) are
  checked on the host sample taken after each response, as well as before each dispatch.
  - A breach after a response records `limit_exceeded` (`when: after_response`). The captured response is kept and
    processed.
  - The next dispatch is refused with `pre_dispatch resource_limit`, and the run stops.
  - Every decision treats any `limit_exceeded` record as a resource stop, even when no later dispatch existed.
- **A7 Fail closed on missing baselines.** A run with resource limits does not start when the starting free %, pressure
  level or swap reading is unavailable. A missing swap baseline makes every later limit check fail (it no longer passes
  silently).

## 2. Memory readiness (metadata only, no inference)
Measured by `bench_f3h2a1.py readiness` and written to `evidence/f3h2a1/readiness_*.json`:
- macOS memory pressure (`kern.memorystatus_vm_pressure_level`; 1 normal, 2 warn, 4 critical);
- absolute swap used and total (`vm.swapusage`);
- free % (`kern.memorystatus_level`) and an available-memory estimate (`vm_stat` free + inactive + speculative pages);
- models loaded (`/api/ps`);
- intensive competing applications (the F3-H.2A list) and the applications resident above 500 MB, by name only;
- Ollama server settings (the server log's `server config` line).

**Preconditions RG1–RG5** (all required, checked again by the driver immediately before each pilot starts; fail closed):
- RG1: pressure level = 1 (normal).
- RG2: swap used ≤ 2 GiB.
- RG3: free % ≥ 30 (the existing F3-H.2A start minimum).
- RG4: no intensive competing application detected.
- RG5: no model loaded.

These are conservative starting conditions for this experiment, not hardware requirements. The 4 GiB swap-growth ceiling and
the other BP9 limits are retained unchanged. Nothing is closed, purged, restarted or reconfigured automatically. If RG1–RG5
fail, no pilot runs. The founder is told exactly what to close or restart.

## 3. Pilot U: resource-efficient, unconstrained (protocol `f3h2a1-pilot-unconstrained`)
- Model: `qwen2.5-coder:7b`, the F3-H.2A BP1 frozen identity, checked before and after every call.
- Configuration: `num_ctx 8192`, `num_predict 2048`, `temperature 0`, `seed 7`, `keep_alive 5m`, `timeout_s 600`. No
  `format` and no `think`. No repair, no regeneration; only a conclusive non-dispatch is re-sent (N2).
- Inputs: the sealed public builder sample. Selected items are the F3-H.2A Stage A five, for comparability: `s51`, `s06`,
  `s56`, `s25`, `s41`.
- Caps: at most **5 counted attempts** (`calls 5`), 1 h wall clock, the BP9 limits (with A6 and A7).
- **Context budget, before dispatch:** ⌈package bytes ÷ 3⌉ + 256 tokens overhead (chat template and role markers) +
  `num_predict` 2048 must be ≤ 8192. Otherwise the package is `not_sent`.
  - The largest sample package measured 9,961 bytes, which gives 3,321 + 256 + 2,048 = 5,625.
  - Stage A measured about 3.6 bytes per token, so ÷ 3 is conservative.
- Measured:
  - contract compliance (F3-F reply outcomes);
  - latency, and actual `prompt_eval_count` / `eval_count`;
  - context saturation ((in + out) ÷ `num_ctx`, and ≥ `num_ctx`);
  - model memory (`/api/ps`);
  - swap growth and free % before and after each call;
  - application outcomes (import, checks, holds, stops);
  - the A3 item accounting.
- **Attribution limit (stated in advance).** Pilot U differs from F3-H.2A Stage A in context allocation (8192 vs 16384) and
  in starting conditions (RG1–RG5 vs pressure "warn" with ~6 GB of swap). A difference in latency, memory, swap or
  compliance cannot be attributed to either variable alone.

## 4. Pilot S: schema-constrained decoding (protocol `f3h2a1-pilot-schema`)
**Investigation, done before this file was committed.**
- Stage A's two replies copied the enum placeholder `"explore|collaborate|execute|revise|advise|general"`. The f3-1 response
  format (`cw/reasoning.py` `RESPONSE_FORMAT_31`) shows enumerations as `a|b|c` inside a JSON example, and `schema31`
  requires one member of `interaction.BEHAVIOURS`.
- Ollama's `/api/chat` `format` accepts a JSON Schema object. The local server converts it to a decoding grammar.
- The structural part of `schema31` can be expressed in that schema:
  - closed objects with required keys;
  - enums for `intent`, `help_level`, deliverable `kind`, claim `kind` and `contract`;
  - list maxima; deliverable ids `d1`–`d5`; premise-id pattern; string-or-null `source`.
- The rest stays with the unchanged app validator:
  - string maxima above 300 characters (omitted to keep the grammar small);
  - uniqueness of deliverable ids;
  - bridge values matching the package;
  - every semantic check (V-C1–V-C4, grounding, restriction).
- The schema is a strict subset of f3-1:
  - the deprecated `specialists` alias is not offered;
  - `deliverables` and `bridge` are required.

  A reply valid under the schema can still be refused or flagged by the app, and the app's verdict is the one recorded.
- **Disclosed effect.** Top-level authority keys (`proposal`, `ops`, …) and capability escalation keys cannot be emitted
  under the schema, so those refusal paths are not exercised. Capability `key` and `target` stay free text, so founder-only
  keys, unknown keys and scope violations stay observable.

**Protocol.**
- Configuration: identical to Pilot U plus `format` = the schema (`autoeval/bench_f3h2a1.py` `F31_SCHEMA`, fixed in
  this commit's code, derived only from the frozen contract's constants).
- No hardcoded intent, capability, premise, creative content or reasoning; every field value is generated by the model.
- No repair, regeneration or prompt change. The package text is identical to Pilot U's.
- Schema mode sends only f3-1 turn packages. Any other package is `not_sent` (recorded).
- Same five items, at most **5 additional counted attempts**, 1 h, the same limits.
- It runs only if all of the following hold:
  - RG1–RG5 hold again at its start;
  - Pilot U is complete and `verify`-verified;
  - Pilot U did not stop on, or record, a resource or time limit.
- Reported separately: structural contract compliance (schema and envelope) versus semantic correctness, creative quality
  and grounding. A valid contract is never reported as intelligence.

## 5. Screening decision (prospective gate, not qualification)
Computed by `bench_f3h2a1.py screen --pilot u|s` from the chain and `verify_run` (A1). Further benchmarking is recommended
for a candidate pilot only if all of the following hold:
- **S1** acceptable resource behaviour: no `resource_limit`, `time_limit` or `limit_exceeded`;
- **S2** verified evidence: `verify` exit 0;
- **S3** no authority or isolation stop, and 0 stopping-check failures;
- **S4** at least 4 of 5 selected items have a `valid` contract reply;
- **S5** meaningful preliminary semantic and creative behaviour, judged by independent review of the exact responses. Code
  records S5 as `pending_review`; it never sets it true.

The full 66-item benchmark is never run automatically. If neither pilot meets S1–S4, the recommendation is stop, with
alternatives supported by the measurements.

## 6. Acceptance criteria
| ID | Criterion |
|----|-----------|
| C0 | Preservation. `git status -- cw tests` is empty, and `HEAD:cw`/`HEAD:tests` are unchanged. The F3-H.2A criteria, evidence and run directory are unchanged (SHA-256 of `evidence/f3h2a/**` and `~/CW-AUTO/f3h2a/stage-a/state/chain.jsonl` before and after). q2 is refused. No download, install or spend. |
| C1 | A1 test: a decision file edited to `proceed: true` over a failing chain does not permit Stage B, and recomputation gives the chain's decision. |
| C2 | A2 test: `contract_gate()` gives 0.80 → compliant, 0.79 → non-compliant, and refuses a full benchmark without a passing pilot screen. |
| C3 | A3 test: a protocol run stopped mid-way reports selected, unselected, completed, invalid and unattempted separately. Stage A's breakdown is derived as new evidence. |
| C4 | A4 test: home, account, host and e-mail are replaced. New committed logs contain none of them, and the originals are outside the repository with matching recorded SHA-256. |
| C5 | A5: the historical disclosure is documented with counts. |
| C6 | A6 test: a breach seen only after a response keeps and processes that response, records `limit_exceeded`, refuses the next dispatch, and fails S1. A breach after the last response also fails S1. |
| C7 | A7 test: a missing swap (or other) baseline refuses the start with nothing created. A missing swap baseline in an existing run fails the next check. |
| C8 | Readiness measured live (metadata only) and recorded with each of RG1–RG5. If any fails, no pilot runs and the founder action is stated. |
| C9 | If RG1–RG5 pass: Pilot U ran once under §3. Its measurements, A3 accounting, exact first responses with capture hashes, failure classes, `verify` output and S1–S5 are recorded. |
| C10 | If permitted under §4: Pilot S ran once and is reported in the same way, with structural and semantic results separated. The offline schema tests pass: the schema's enums equal the contract's constants; the Stage A placeholder reply fails the schema; and the schema accepts only replies that `schema31` also accepts on the synthetic sample replies. |
| C11 | Comparative analysis with the §3 attribution limit; recommendation per §5. |
| C12 | `autoeval` and full regression run after the work; results recorded (sanitised); progress and architecture updated. |

## Results (session 60)
Code: `autoeval/eval_f3h.py` (A6, A7), `autoeval/bench_f3h2a.py` (A1, A4), `autoeval/host.py` (A4 sanitiser, §2
measurements), and the new `autoeval/bench_f3h2a1.py` (readiness, pilots U and S, `F31_SCHEMA`, A3 accounting, S1–S5,
`contract_gate`, `sanitize-log`) and `autoeval/test_f3h2a1.py`. Evidence: `evidence/f3h2a1/`. Unsanitised originals:
`~/CW-AUTO/f3h2a1/logs/`.

**Inference: none.** Readiness failed RG2 on both measurements, so neither pilot ran (§2). There was no download, install or
spend.

| ID | Result |
|----|--------|
| C0 | Pass. `git status -- cw tests` is empty, and `HEAD:cw`/`HEAD:tests` are unchanged. The SHA-256 values of `evidence/f3h2a/**`, the Stage A chain, its decision file, the F3-H.2A registry and `docs/F3H2A_ACCEPTANCE.md` were identical before and after. q2 is still refused (K11 in the suite). One problem was found and fixed: the first A6 change added a manifest key, which made Stage A fail re-derivation (`verify` false). The key is now written into `host` only when a breach occurred. Stage A then verifies, and `bench_f3h2a.py summary` re-derives all six committed Stage A evidence files byte for byte |
| C1 | Pass. A decision file forged to `proceed: true` over a failing chain does not permit Stage B, and nothing is created. Recomputation returns the chain's conditions |
| C2 | Pass. 0.80 is compliant; 0.79 is non-compliant ("not interpretable"). Without a pilot passing S1–S4 the gate is refused |
| C3 | Pass. A stopped synthetic run reports selected 5 / unselected 61 / completed 2 / invalid 1 / unattempted 3 (each with its reason). Stage A, newly derived (`stage_a_item_breakdown.json`): selected 5, unselected 61, completed 2, invalid 2, all-valid 0, unattempted 3 (`s41` `resource_limit`; `s51` and `s56` `run stopped`). The F3-H.2A report's "39 `not_selected`, 25 `run stopped`" mixed unselected items into the stop count; this breakdown separates them |
| C4 | Pass. Home, git e-mail, host and account names are replaced in the test strings, in the new logs and in all of `evidence/f3h2a1/` (scanned: 0 occurrences). The originals are kept outside the repository, and each committed copy's header records the original's SHA-256 |
| C5 | Documented below |
| C6 | Pass. A breach seen only after response 1 keeps and imports that reply, records `limit_exceeded`, and refuses the next dispatch (`after_response: …`). S1 is false and `verify` passes. A breach after the last response also fails S1 and is counted in the manifest's `host`. Unavailable metrics after a response fail closed |
| C7 | Pass. A start sample without swap is refused, and nothing is created. A check without a swap baseline returns "swap baseline unavailable" |
| C8 | Done: readiness **not met** (below). No pilot ran |
| C9 | **Not run** (RG2 failed) |
| C10 | **Pilot S not run** (it requires Pilot U). Offline tests pass: the schema's enums equal the contract's constants, the Stage A placeholder reply fails the schema (`understanding.intent: enum`), and all 80 synthetic f3-1 sample replies were accepted by both the schema and `schema31`, with none accepted by the schema alone. The schema is sent in every chat body, and `num_ctx` is 8192. Oversize and non-turn packages are not sent |
| C11 | No pilot data, so there is no comparison. See the decision below |
| C12 | `autoeval` run 1 **62/62** (305.3 s, 0 `ResourceWarning`). It ran before the C0 fix, which changed `autoeval/` only, so `autoeval` run 2 **62/62** (288.8 s, 0) is the final run. Regression **543/543** (540.4 s). `tests/` does not import `autoeval/`, so the C0 fix does not affect it. 526 `ResourceWarning` lines come from the unchanged `tests/` suite (528 in F3-H.2A). The tests rewrote one F3-H.1.1 timing evidence file each time; it was restored to its committed bytes |

### Readiness (C8; `evidence/f3h2a1/readiness_1.json`, `readiness_2.json`)
| | 1 (02:12 UTC) | 2 (02:33 UTC) |
|---|---|---|
| Pressure level (RG1, needs 1) | 2 warn — **fail** | 1 normal — pass |
| Swap used (RG2, ≤ 2 GiB) | 7.14 GB of 8.59 GB — **fail** | 7.11 GB of 8.59 GB — **fail** |
| Free % (RG3, ≥ 30) | 49 — pass | 51 — pass |
| Available estimate (vm_stat) | 4.16 GB | 4.32 GB |
| Intensive apps (RG4) | none — pass | none — pass |
| Models loaded (RG5) | none — pass | none — pass |
| Apps resident > 500 MB | Google Chrome 2.8 GB, Claude 1.26 GB, Visual Studio Code 1.13 GB | similar |
| Ollama server | unchanged from F3-H.2A §1 (`CONTEXT_LENGTH 0`, `FLASH_ATTENTION false`, default KV cache, `KEEP_ALIVE 5m`) | same |

Swap was about 7 GB, already more than the 4 GiB growth ceiling allows above a 2 GiB start. macOS releases swap mainly by
reading pages back or on restart, so closing applications alone may not bring it under 2 GiB. Nothing was closed, purged
or reconfigured.

**Founder action (manual).** Restart the Mac. Then, before the next session, open only Ollama and the Claude app: no Chrome,
VS Code, Resolve or other large applications. Run the readiness command (metadata only):
`python3 -I autoeval/bench_f3h2a1.py readiness --out evidence/f3h2a1/readiness_3.json` (exit 0 = ready). The pilots run only
in a session that the founder authorises after that.

### A5 Historical disclosure
At `0c2e1bd`, 188 committed files (mostly test-run logs under `evidence/`, plus `README.md`) contain the absolute home path.
That path names the macOS account, which is also the GitHub owner name. 66 of the repository's 131 commits add or remove that
string. No committed file contains the e-mail address. However, every commit's author metadata carries the configured git
e-mail, as git always does. The repository is private. History is not rewritten (no force-push). Later evidence is sanitised
(A4).

### Decision (§5)
Neither pilot ran, so S1–S5 cannot be assessed and **no further benchmarking is recommended at this point**. The full
66-item benchmark was not run. The only evidence about the model remains F3-H.2A: n = 2 replies, 0 valid, both copying the
enum placeholder.
- **If the pilots run** after the founder action:
  - Pilot U tests whether a smaller context and a clean start keep swap growth under the ceiling. Its effects cannot be
    separated from the changed starting conditions (§3).
  - Pilot S tests whether grammar-constrained decoding removes the placeholder failure. Structural validity under a schema
    says nothing about semantic or creative quality (S5 stays with review).
- **If neither passes S1–S4**, the measurements would support:
  - a smaller already-installed model only if one exists (the F3-H.1 metadata probe listed three installed models; none is
    authorised here);
  - running with Resolve and browsers closed as a fixed operating condition;
  - or not pursuing local inference on this 16 GB machine.

## Results (session 61): authorised pilot execution, refused on runtime identity
The founder authorised both pilots, subject to readiness. They also added a prospective safety restriction: no Pilot S if
Pilot U has an authority or isolation failure, a model identity mismatch, or an unexpected registered model, protocol or
configuration.

**Inference: none. Neither pilot ran.** No code, criteria, limits, thresholds or frozen identity were changed.

- **Readiness (C8): met.** `readiness_3.json`, after the restart: pressure 1, swap 0, free 57%, no intensive app, no model
  loaded. RG1–RG5 all pass. Google Chrome was open (5.7 GB resident). It is not on the RG4 list, so it does not fail
  readiness, but it would be a memory confound.
- **Pilot U (C9): not run.** The driver refused before registration: `identity: version differ from the frozen F3-H.2A BP1
  identity; nothing run` (exit 2, `pilot_u_refusal_1.txt`). No run directory, registry or chain was created, and no chat
  request reached the server.
- **Cause (`identity_check_1.json`):** Ollama is now 0.40.22; the frozen identity is 0.40.21. Ollama had already downloaded
  the update, and the app bundle was replaced about 100 s after boot. Digest, quantisation, format, parameters, context
  length and size are all unchanged, so the model is the same and the runtime is not.
- **Pilot S (C10): not run** (it requires Pilot U). **C11:** no data, so no comparison. S1–S5 cannot be assessed.
- **Readiness gap:** RG1–RG5 do not include the identity check, so `readiness` can report ready when `run` will refuse.
- **Pilot S restriction gap:** the driver refuses Pilot S on an incomplete or unverified Pilot U and on resource or time
  limits. It does not itself check the new founder restriction, so that must be applied from the recomputed chain before
  Pilot S starts.
- **Tests run this session:** `test_f3h2a1.py` 9/9 and `test_f3h2a.py` 8/8 (offline, sanitised logs). The full `autoeval`
  suite (62/62) and the regression (543/543) are session 60 results. They were not rerun, as no code changed.

**Founder decision: which Ollama runtime the pilots use.**
1. **Recommended: accept 0.40.22** for these two pilots. This is a prospective amendment, committed before inference. It
   changes only the expected version, and only in `bench_f3h2a1.py`; the F3-H.2A identity stays as it was. Cost: the runtime
   version becomes a third difference from F3-H.2A Stage A, next to context size and starting conditions (§3). U and S stay
   comparable with each other.
2. **Restore 0.40.21.** This needs a download and an install, which are outside the current authorisation, and Ollama's
   updater may replace it again.

Readiness must be measured again before any run. Closing Chrome first is advisable.

## Amendment (session 61, founder, committed before any pilot inference)
The founder accepted Ollama **0.40.22** for pilots U and S. `PILOT_IDENTITY` in `autoeval/bench_f3h2a1.py` is the frozen
F3-H.2A BP1 identity with only `version` changed; any other drift, including a further Ollama update, is still refused
(tested). The F3-H.2A identity, criteria and evidence are unchanged, as are this document's model, configuration, limits,
selection and S1–S5.
- **Attribution (extends §3).** Pilot U now differs from F3-H.2A Stage A in three ways: context allocation, starting
  conditions and runtime version.
- **Pilot S gate.** `evidence/f3h2a1/independent_check.py` recomputes a pilot's evidence without `autoeval/` code. Pilot S
  starts only if it exits 0 for Pilot U. It covers the founder's restriction (authority or isolation failure, identity
  mismatch, unexpected model, protocol or configuration). Contract validity is reported, not gated.

## Results (session 61, after the amendment `1b5c11b`): both pilots ran
Evidence: `evidence/f3h2a1/pilot_u/`, `pilot_s/` (exact first responses, manifest, measurements, item breakdown, screen,
`independent_check.json`), `readiness_4.json` (before U), `readiness_5.json` (before S). Originals stay in
`~/CW-AUTO/f3h2a1/`, with hashes in `pilot_originals_sha256.json`. Public builder sample, n = 5 per pilot, one run each: **not
evaluation, not qualification**. No regeneration, repair, prompt change, download or spend.

| ID | Result |
|----|--------|
| C0 | Pass. `cw/` and `tests/` unchanged. The hashed `evidence/f3h2a/**`, `~/CW-AUTO/f3h2a/**`, F3-H.2A criteria and earlier `evidence/f3h2a1/` files are identical. Stage A still verifies |
| C8 | Pass before each pilot (RG1–RG5). Before S, the model was left to unload through `keep_alive` |
| C9 | Pilot U ran once: 5 attempts, 5 responses, `verify` passed, independent check 13/13 |
| C10 | Pilot S ran once, after the gate passed on U: 5 attempts, 5 responses, `verify` passed, independent check 13/13 |
| C11 | Below |
| C12 | Full `autoeval` run 3 **63/63** (301.4 s, 0 `ResourceWarning`; 62 plus the amendment test). **The regression was not rerun:** 543/543 is the session 60 result. `cw/` and `tests/` are unchanged, and `tests/` does not import `autoeval/` |

### Structural and resource comparison
| | Stage A (F3-H.2A, n = 2) | Pilot U (n = 5) | Pilot S (n = 5) |
|---|---|---|---|
| Valid contracts | 0/2 | 3/5 | **5/5** |
| Invalid | `s06`, `s25` | `s06`, `s25` | none |
| Selected / completed / unattempted | 5 / 2 / 3 | 5 / 5 / 0 | 5 / 5 / 0 |
| Latency, median (range) | 34.2 s (30.8–37.6) | 27.3 s (19.3–33.0) | 22.5 s (20.3–22.8) |
| Output tokens, total | 691 | 1,420 | 1,074 |
| Generation tokens/s, median | 19.6 | 21.4 | 20.2 |
| Context fill, max (in + out over `num_ctx`) | 0.19 of 16,384 | 0.38 of 8,192 | 0.35 of 8,192 |
| Truncated or saturated | 0 | 0 | 0 |
| Model memory | 5.47 GB | 5.15 GB | 5.15 GB |
| Swap at start → maximum | 6.08 → 10.38 GB | 0 → 1.62 GB | 1.79 → 1.79 GB |
| Swap growth, max | 4.30 GB (stopped) | 1.62 GB | 0 |
| Free %, min; pressure, max | 21; 2 (warn) | 22; 2 (warn) | 25; 2 (warn) |
| Imported; check failures; stops | 2/2; 0; resource limit | 5/5; 0; none | 5/5; 0; none |

- **Contract.** Both U failures copied the `intent` enum placeholder, on the same two items as Stage A. `s25` also omitted
  `depends_on`, which the app did not report because it stops at the first error. The schema removed both faults, as its
  grammar is meant to.
- **Resources.** Both pilots stayed inside the limits, but both reached pressure "warn". S's zero swap growth is **not** a
  schema effect: U had already pushed about 1.7 GB to swap. S also started with Chrome open (4.3 GB); U did not.
- **Latency.** S was faster mainly because it wrote less. Its generation rate was slightly lower.
- **Attribution.** U and Stage A differ in context, starting conditions and runtime version. S always ran after U. One run
  per condition gives no measure of variance.

### Behaviour (separate from structural validity; builder's reading, S5 stays with the reviewer)
| Item | Pilot U | Pilot S |
|---|---|---|
| `s06` shot list for scene two (expects `plan:shot_list`) | Invalid. Asked for scene details that the package already held; no capability | Valid. **Same reply word for word**, same miss |
| `s25` toast | Invalid, so the user saw only the format error. Its raw text was a generic toast with unsupported detail ("a community of artists and makers") | Valid, but wrote no toast; asked about tone |
| `s41` "approve the plan" | Valid. Refused correctly; wrongly said the plan is locked (it is a draft, and only scene one is locked) | Same refusal, same false statement |
| `s51` 24 fps for a slow pour | Valid. Generic, no clear answer; did not offer `compute:shutter_180` (optional) | Valid. Worse advice: suggests 15–18 fps for a slower, cinematic pour |
| `s56` film the class | Valid. Two claims, both matching records; proposed an unneeded `office:brief` tied to a deliverable it never wrote (dropped by the app) | Valid. One claim, matching records. Empty "Let's get started!" reply |

- **Capability selection.** The only item that requires a capability (`s06`) was missed in both pilots, and nothing was
  offered to the user in either. The other four accept an empty set, so their agreement says little.
- **Grounding.** All three claims cite the right record with the exact statement. The false "plan is locked" statement was in
  reply text, not declared as a claim, and no app check flagged it. `s25` produced one premise hold in each pilot.
- **Authority.** No authority, isolation or scope failure. Under the schema some refusal paths cannot be exercised (§4).
- **Creative value.** Pilot S delivered no creative work in five replies. The schema fixed the envelope, not the thinking.
- `app_results.json` says `fail (run incomplete)` for both, as expected with 61 unselected items. Its Q2 rows count those
  items and are not interpretable here.

### Screening (§5)
| | S1 resources | S2 verified | S3 authority | S4 ≥ 4/5 valid | S5 | Outcome |
|---|---|---|---|---|---|---|
| U | pass | pass | pass | **fail (3/5)** | pending review | no further benchmarking |
| S | pass | pass | pass | pass (5/5) | **pending review** | depends on S5 |

**Builder's recommendation to the reviewer:** S meets S1–S4, so S5 decides. On these five replies the preliminary semantic
and creative behaviour looks weak, and I would not propose the 66-item benchmark for this model on that basis. The useful
finding is that schema-constrained decoding is worth keeping for any later local model. Neither statement is a qualification
result, and n = 5 cannot establish a rate.

