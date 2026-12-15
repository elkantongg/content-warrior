# F3-I Runtime independence and grounding integrity: acceptance criteria and results

Baseline `302d119`. Everything above **Results** is written and committed **before code**. No live inference, download, install,
provider account, spend, hidden evaluation material or client data. Automated q2 stays disabled.

## 1. Decisions recorded (independent architectural review, session 63)
- F3-H.2B accepted. **S5 FAIL for `qwen3-vl:4b-instruct`**: missed `plan:shot_list`, wrong capture frame-rate advice, no declared
  claims despite stating workspace facts, creative work not put into structured deliverables, weak contextual help. No 66-item
  benchmark.
- The local-model screening campaign is **closed**. F3-H.3 (independent qualification) is **deferred**: no eligible candidate.
- Permanent direction: provider independence, not dependence on one model or subscription.

## 2. Preservation and its one consequence
Unchanged: contracts f2c-1 and f3-1 (schema, prompts, response format), the registry (`f3a1-31`), every evaluation criterion,
fixture, seal, validator and threshold, `autoeval/`, and all committed evidence.
**Consequence of changing `cw/` and `tests/`:** the suspended F3-G run refuses to resume when those trees differ from
`76e4cee…`/`0265a60…`. It is not migrated or touched. It stays resumable from a separate checkout of `302d119` (criterion I0).

## 3. Runtime rules (E1–E10)
- **E1 One dispatch point.** The policy is evaluated inside `Runtime.complete`, immediately before anything is sent, and earlier by
  each caller so that a refusal stores no reservation and no request.
- **E2 States.** `unconfigured`, `unavailable`, `configured_unqualified`, `public_screening_rejected`, `development_only`,
  `independently_qualified`. Qualification and availability are separate facts; `state` is their summary.
- **E3 Default deny.** A model with no record is `configured_unqualified`. A connection, valid JSON, a valid contract, a successful
  call or a synthetic test never changes a state.
- **E4 Records.** Decisions live in one reviewed, committed file (`cw/runtime_records.json`), each with its evidence. `runtime.json`,
  the environment and the web app cannot grant a state. An unreadable or malformed file refuses every integrated call.
- **E5 Qualification identity.** A qualified record names the exact model, a configuration fingerprint (provider, address, model,
  limits, adapter and prompt text) and a scope of routes. Any difference lapses it. The file ships with **no** qualified record.
- **E6 Route classes.** Exploratory: `conversation`, `retry`, `more_context`. Quality-critical: `proposal`, `specialist_run`.
  Quality-critical work needs `independently_qualified` for that route. The only exception is evaluation: a `development_only`
  runtime in a data folder the founder declared entirely fictional, labelled as such. A rejected model is sent nothing on any route.
- **E7 Cost.** A route that leaves this computer needs a declared cost. `metered` is refused: the app has no spend control.
- **E8 External transfer.** A route that leaves this computer needs the founder's list of workspaces (or the declaration that the
  whole data folder is fictional). A workspace not listed is sent nothing. A cloud-backed model tag behind a local address counts as
  leaving this computer.
- **E9 No substitution.** There is no fallback to another provider or to the bridge. A reply that names another model than the one
  configured is not used. Redirects are not followed; a local address never goes through a proxy.
- **E10 Honest states.** A refusal says why. A founder message is kept as "not sent", never answered by anything else. The manual
  bridge is labelled a development and reference route, not a qualified runtime.

## 4. Grounding rules (T1–T6)
- **T1 Origins.** Every statement of a reply or deliverable gets exactly one origin: `user_statement` (the founder's own words,
  verbatim), `computed_value` (a calculator ran on that sentence and matched), `creative_suggestion`, `assumption`,
  `external_unverified` (declared technical), `model_assertion` (declared as a workspace fact, or flagged), `question`, or
  `undeclared`. The default is `undeclared`.
- **T2 No model text is verified.** No origin of model text means true or verified. A word match with a record stays a heuristic.
- **T3 Records shown from records.** A project conversation shows the current application records (state of play, draft plan,
  locks) read from the database at view time, next to the AI text and labelled as the authority. Nothing in it comes from a reply.
- **T4 Same check everywhere.** The existing fixed-rule free-text check also runs on deliverables, proposal text and specialist
  advice. Flags never block. Deliverable text is shown, labelled as an unapproved draft.
- **T5 No authority from structure.** No reply, however valid, creates, changes, approves, locks or sends anything.
- **T6 Generic only.** No rule names a plan state, frame rate, capability or pilot input. No semantic verification is claimed.

## 5. Acceptance criteria
| ID | Criterion (pass = all of it, offline) |
|----|-----------|
| I0 | Preservation: `autoeval/`, contracts, prompts, registry, seals, validator and existing fixtures byte-identical to `302d119`; committed earlier evidence unchanged; a separate checkout of `302d119` reports the F3-G code fingerprint. |
| I1 | Audit document covers the twelve listed areas, separates application support from evaluation-only adapters, and cites code. |
| I2 | All six states are reachable and reported; each forged or malformed qualification source (E4) leaves the runtime unqualified or refused. |
| I3 | Unqualified runtime: a proposal and a specialist run send nothing, reserve nothing and create no request; discussion still works and is labelled. |
| I4 | Rejected candidate: nothing is sent on any route, including under a variant tag or registry prefix. A renamed copy is still refused quality-critical work. |
| I5 | A synthetic qualified record allows only its routes; changing the model, address, a limit or the prompt text lapses it. |
| I6 | Unavailable runtime: missing key, unreachable host and server error each give an honest state, no fabricated reply and no second destination. |
| I7 | Substitution: a reply naming another model, and a redirect, are refused; the redirect target receives nothing. |
| I8 | Cost: an undeclared or metered external route sends nothing. |
| I9 | Transfer: an unlisted workspace, a missing list, and a cloud-backed tag declared local send nothing; a listed workspace passes the policy. |
| I10 | Unsupported prose in a valid contract with no claims: every statement is `undeclared`, the count is shown, and nothing is called verified. |
| I11 | A deliverable with an invented specific is flagged; a partly covering claim does not cover the rest of a sentence. |
| I12 | A reply contradicting the records: the record panel shows the database values, and no table of records changes. |
| I13 | Creative suggestions, questions and ordinary conversation are never blocked, held or refused because of T1–T4. |
| I14 | Proposal text and advice carry the free-text check; acceptance rules are unchanged. |
| I15 | The interface shows the state, the reason for a refusal, the record panel, statement origins and deliverable text (headless browser). |
| I16 | Full regression and full `autoeval` suites run; every run and its denominator kept. Any changed existing test is named with the reason. |
| I17 | Remaining semantic limits, the risk register, the F4 readiness assessment and the roadmap are documented. Nothing of F4 is built. |

## Results (session 63, 2026-12-15)
Built after the criteria commit `cfc1702`. Everything ran offline against stubs, fixtures and synthetic replies: **no live inference,
download, install, account or spend**. Evidence: `evidence/f3i/` (home and temporary paths replaced). These are the builder's results and
wait for independent review.

| ID | Result |
|----|--------|
| I0 | Pass. `git diff 302d119` is empty for `autoeval/`, the contract, registry, grounding and hold modules, `tests/fixtures/`, `q2_validate.py`, `eval_f3f.py`, `eval_compare.py` and the F3-H evidence. A clean checkout of `302d119` reports the F3-G fingerprint `76e4cee…`/`0265a60…`. Test runs rewrite older evidence files on disk; none of those changes is committed |
| I1 | Pass. `docs/F3I_ARCHITECTURE.md` §1 |
| I2 | Pass. Six states reached; 11 of 11 forged or malformed records refused |
| I3 | Pass. Proposal and specialist run refused before dispatch; discussion works and is labelled |
| I4 | Pass. Variant tags and registry prefixes are also refused. A renamed copy is unqualified, so it can still discuss |
| I5 | Pass, with a synthetic qualified record. No real one exists |
| I6 | Pass |
| I7 | Pass |
| I8 | Pass |
| I9 | Pass |
| I10 | Pass. 3 of 3 statements `undeclared` in a valid contract with no claims |
| I11 | Pass |
| I12 | Pass. The reply said approved, locked and delivered; the panel said draft; 0 tables changed. The contradiction itself is **not detected** |
| I13 | Pass |
| I14 | Pass |
| I15 | Pass. Three screenshots in `evidence/f3i/screenshots/` |
| I16 | Pass after one failed run. Regression **run 1: 564/569**; **run 2, final code: 569/569** (562 s). `autoeval` **66/66** (310 s) |
| I17 | Pass. `F3I_ARCHITECTURE.md` §3, `F3H_ARCHITECTURE.md` §6, `F4_READINESS.md`, `WORKSPACE_PROPOSAL.md` §7. Nothing of F4 is built |

**Run 1 failures (5) and the two changed existing test files.** All five failed for one reason: rule E6 now refuses proposals from a
development-only runtime unless the data folder is declared entirely fictional, and two older stub setups did not declare it.
- `tests/eval_f2e.py`: the local stub's configuration gained `"workspaces": "all_fictional"`. The evaluated configuration (`F2E_FIXED`),
  scenarios and scoring are unchanged.
- `tests/test_w1f_e_diag.py`: the stub configuration gained the same key.

A development-only record for `gemini-3.8-flash` was also added, from its existing session-22 outcome. No assertion or threshold changed.

**Findings**
1. The risk register overstated R1; it is corrected there. Project-state statements and deliverable text were the real gap.
2. A price such as "£30" is not flagged when a bare 30 is in the records. Left unchanged and recorded as R2.
3. The README example named the rejected `qwen3-vl:4b-instruct`; it now uses a placeholder.

**Consequences for the founder**
- The existing Groq configuration sends nothing until `cost` and `workspaces` are added (`RUNTIME_CONTRACT.md` §14).
- Integrated proposals and specialist runs are refused for real work, because no runtime is qualified. The bridge still works.

**Limits:** `F3I_ARCHITECTURE.md` §2 and §3. In short: statement origins say where text came from, not whether it is true, and nothing here
was tried on live model output.

**Stopped here.** F3-H.3, provider qualification and F4 wait for independent architectural review.
