# W1e acceptance criteria: operational creative intelligence (proposal runtime + manual bridge)

**Status: criteria fixed before implementation** (2026-12-06, session 11, baseline `af17192`).
They will not be changed after results are seen. Results go in §Results; failed attempts are kept in
`evidence/w1e/test_attempts.md`. W1d was conditionally accepted by the founder.

**Runtime decision taken before build (details in `docs/RUNTIME_CONTRACT.md` §7–8).** The smallest
practical zero-spend path is a **manual bridge**: the app exports a minimal, scoped context package;
the founder pastes it into an AI chat they already pay for; the founder pastes the JSON reply back;
the app validates it and shows it for selective acceptance. It is labelled *manual bridge*, never
"integrated AI". No integrated runtime is connected in W1e:
- installed local models: blocked by the agreed resource rule (measured at session start: 3.0 GB of
  4 GB swap used, ~0.1 GB free pages; exp 007 stopped at +1 GB swap growth);
- free hosted tiers (Gemini, Groq, GitHub Models): need a founder-created account/key and, for
  Gemini free tier, accept training and human review of inputs → founder decision;
- consumer subscriptions have no API; harness credentials must not be reused.

**Test material.** Fictional brands (`tests/fictional.py`) and synthetic exp 005 fixtures only.

## Definitions
- *Context package*: text built by deterministic code from exactly one `(brand, project)`: task,
  founder request, rules, response schema, and a JSON context of the sections the founder selected
  (brand, latest brief, approved direction, selected references' measurements, active annotations,
  current draft plan). Each section carries its source version. Untrusted text is fenced as data.
- *Request*: the stored package with per-section hashes (`ai_requests`, immutable).
- *Proposal*: one imported reply (`proposals`): raw text kept, parsed ops and claims, validation
  errors/warnings, founder-declared tool/model (declared, not verified). Every import is stored, valid
  or not (denominators kept).
- *Stale*: rebuilding the request's context from the current DB with the same selection gives a
  different hash for any section (brand, brief, direction, references, annotations, plan revision).
- *Op*: `set_field` (treatment), `add` / `update` / `remove` on scenes, cards, shots, tasks.
- *Claim*: `measurement` (about reference footage; must cite context evidence and every number in it
  must equal a value of a cited record) or `creative` (a suggestion or target; may contain any number;
  labelled as not a fact). Number checks are necessary, not sufficient: measurement claims are shown as
  "numbers checked · meaning not verified · review".
- *Rejected*: 4xx JSON error, DB unchanged except the stored invalid-import record where stated.

## Reliability corrections (each checked, result recorded either way)
| # | Finding | Pass | Fail |
|---|---------|------|------|
| R1 | Proposal validation must check all source versions | Changing any of brand, brief, approved direction, an annotation of a selected reference, or the plan revision after the request marks it stale at import and at accept (409, names the section) | Any change undetected |
| R2 | Factual vs creative claims need different rules | A measurement claim with a wrong number, no citation, or a citation outside the package is rejected; a creative claim with a non-measured target number is accepted and labelled creative | Rules not distinct |
| R3 | Large storyboard export memory | HTML export embeds images within a fixed budget (32 MiB raw); beyond it cards show "not embedded (export size limit)". Regression test: export of a plan whose embeds would exceed the budget stays ≤ budget × 1.4 + 1 MiB | Unbounded |
| R4 | Plan document size limit | Plan save, proposal import and accept accept bodies up to 1 MiB (other routes stay 64 KiB); a > 64 KiB realistic plan saves; > 1 MiB → 413 | Still 64 KiB |

## Demonstrations
| # | Demonstration | Pass | Fail |
|---|---------------|------|------|
| A1 | Existing tests | All W1a–W1d tests pass; contract changes listed | Regression |
| A2 | Scoped context | Package for brand A / project 1 contains A/1 records only: no other brand's or project's names, ids or text (checked against fixtures with distinctive strings) | Leak |
| A3 | No secrets or paths | Package contains no session/CSRF token, no file path (`/`-rooted or `~`), no workspace dir, no original filenames, no DB ids of other scopes | Any found |
| A4 | Genuine model proposal | A reply produced by a real model from an exported package is imported through the UI and validated. **Full pass only for a founder-run exchange.** If only the development assistant (the model running this build) produces the reply, record "bridge verified with dev-assistant reply; founder-run exchange BLOCKED" | Fixture claimed as model output |
| A5 | Malformed rejected | Non-JSON, wrong schema, unknown op, bad ids, oversize, prompt-injection-like text in values: rejected or stored `invalid` with errors; no 500; plan unchanged | 500 or accepted |
| A6 | Cross-brand and stale | Request of brand A imported under brand B → 404; reply naming another request id → rejected; stale (R1) → 409 | Accepted |
| A7 | Inspect and select | Founder sees each op (before → after) and each claim with its type and check result, edits an op's text, accepts a subset | Not selectable |
| A8 | New draft revision | Accept creates a new plan revision via the normal save path with history `proposal_accepted` naming the proposal; plan content equals the selected ops applied | No revision |
| A9 | Approved untouched | Proposals target only a draft; an approved plan, brief, brand and direction are byte-identical before/after import and accept | Changed |
| A10 | No duplicate | Second accept of the same proposal → 409; content not duplicated | Duplicated |
| A11 | Provenance persists | Accepted items carry `origin: ai_proposal` + proposal id; founder edits make it `ai_proposal_edited`; it survives later saves, export (JSON and HTML labels) and restart; a founder save cannot forge or strip it | Lost or forgeable |
| A12 | Costs disclosed | UI and `/api/session` show runtime mode `manual_bridge`, `integrated: false`, "no Content Warrior charge; your chat service's own terms apply"; docs list verified costs/terms | Misstated |
| A13 | Browser test | Headless Chrome: partner page → request → package shown → paste reply → review → edit → accept subset → plan shows labelled items | API shortcut for UI steps |
| A14 | No simulated intelligence | No fixture reply is shown in the app; no generated text in app code; disabled controls stay disabled; status strings truthful | Any simulation |

## Results
Run on 2026-12-06 (session 11). Evidence: `evidence/w1e/` (`test_run.txt`, `test_attempts.md`, 7 screenshots,
`a4/`). Criteria unchanged.

| # | Result | Evidence |
|---|--------|----------|
| R1 | **Pass.** Brand, brief, annotation, direction and plan changes each make a pre-imported proposal unacceptable (409, section named) and a new import 409; plan content unchanged | `test_z_r1_stale_every_source` |
| R2 | **Pass.** Wrong number, no citation and foreign citation are rejected; a creative 3.5 s target is accepted and labelled; measured-footage wording in an op raises a review warning | `test_r2_*`, `test_a05_*` |
| R3 | **Pass.** 9 cards × 4.9 MiB: 6 embedded, 3 labelled "not embedded"; export ≤ 32 MiB × 1.4 + 1 MiB | `test_r3_export_embed_budget` |
| R4 | **Pass.** A 150-scene plan body over 64 KiB saves; > 1 MiB → 413; other routes keep 64 KiB | `test_r4_large_plan_body` |
| A1 | **Pass.** 82/82 in three consecutive full runs. Contract changes: `ai_runtime` is now the manual-bridge object (was `null`); the partner capability text and nav status name the manual bridge; the disabled `partner-message` box is replaced by the bridge panel; the sidebar reads "manual bridge only · no model connected"; `bridge.js` joins the innerHTML/eval scan | `test_run.txt` |
| A2 | **Pass.** Package holds A/pA records only; B's name and story, other project and asset ids are absent; deselected sections are absent; another project's asset → 404 | `test_a02_a03_*` |
| A3 | **Pass.** No CSRF token, workspace path, home path, rooted path, media filename, or brand/project/asset/job id | `test_a02_a03_*` |
| A4 | **Partly met; founder-run exchange BLOCKED.** Bridge verified with a reply from the development assistant (Claude Opus 5.5, this build session) written from the exported package: imported via the UI, 16/16 ops valid, 3 claims (1 measurement number-checked, 2 creative), accepted into revision 3. Not counted as a full pass by the criterion | `evidence/w1e/a4/` |
| A5 | **Pass.** 19 malformed replies stored `invalid` with errors, none acceptable; empty, missing or oversize input → 400; injection-like text is only stored as text; plan unchanged; no traceback | `test_a05_*`, `test_zz_*` |
| A6 | **Pass.** A's request under B or another project → 404 with DB unchanged; proposal get/accept/reject cross-scope → 404; a reply naming another request id → invalid; stale → 409 | `test_a06_*`, R1 |
| A7 | **Pass.** UI shows before/after per op, dependencies, claims with type and check; founder deselects an op, edits text and accepts a subset; a dependency-breaking subset → 400 | browser test, `test_a07_*` |
| A8 | **Pass.** Acceptance makes revision n+1 with `proposal_accepted` naming the proposal and the ops not accepted | `test_a07_*`, browser |
| A9 | **Pass.** Brand, briefs and directions identical after accept; accepting into a since-approved plan → 409 with the plan identical; no request can target an approved plan | `test_a07_*`, `test_a09_*` |
| A10 | **Pass.** Second accept → 409 (UI button removed); content not duplicated | `test_a07_*`, browser |
| A11 | **Pass.** `ai_proposal` / `ai_proposal_edited` with proposal id survive later saves, JSON and HTML export labels and a server restart; forged provenance (item and field) → 400; stripping is undone by the server | `test_a07_*`, browser |
| A12 | **Pass.** `/api/session`, the partner panel and the sidebar state manual bridge, not integrated, no model connected, "No Content Warrior charge"; verified terms and costs in RUNTIME_CONTRACT §7 | `test_a12_*`, browser |
| A13 | **Pass.** Headless Chrome: request → package → malformed reply rejected → test-fixture reply → review → deselect and edit → accept → plan labels | `test_w1e_browser` |
| A14 | **Pass.** No reply is generated or shipped by the app (test replies live in tests, declared "test fixture (not a model)"); the forbidden-pattern scan covers `bridge.js`; page text has no "thinking", "generating" or "AI connected" | `test_a10_*`, browser |

**Observed limits.** Validation does not check meaning: the A4 reply's summary says shots average about 2.5 s
while its ops use 3 s shots, and nothing flagged it. The package's task select defaulted to "treatment"
for a script request; the task is guidance only.
