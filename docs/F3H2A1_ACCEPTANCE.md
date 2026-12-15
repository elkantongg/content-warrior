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
