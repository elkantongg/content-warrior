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
_(filled after the run)_
