# CW-PARALLEL-CONTRACT-DECISION-INSPECTION-01 — acceptance (source only)

Task: `docs/AGENT_HANDOVER.md` (ChatGPT section, CW-PARALLEL-CONTRACT-DECISION-INSPECTION-01). Authority `042fd97` / priority
`4284f76`. Baseline main `31ddff6` (coordination-only successor of `de222ab`). Branch `claude/epic-carson-20tgvh`.
Scope: `contractBlock`/`CLAIM_KIND` and new adjacent read-only helpers in `cw/web/partner.js`, this document, new test file
`tests/test_f2c_contract_decision_browser.py`, PROGRESS, Claude handover. Source only: **0 executions** of any test, syntax check,
browser or runtime. Every result below is a static prediction, not a measurement.

## Producer shapes read (static)
- f3-1 `cw/reasoning.py` `_validate_f31`: `capabilities` = `check_capabilities` records `{key, target, reason, deliverable, status
  (offered|needs_first|dropped), code, needs, max_ai_state?}`; `office:` specialist items are capability records too. Dropped items
  add a `capability_dropped` flag `{type, text, why, code}`. `flag_count = len(flags)`.
- `govern` (V-X/V-H1/S10): offered/needs_first → dropped with `code` (restriction id) and `sources`, `needs` removed; flag adds `sources`.
  Adds `restrictions`, `help_mismatch`, `deliverable_in_reply`, `deliverable_undeclared`, `unknown_premise` flags; resets `flag_count`.
- `cw/holds.py` `bind`: non-dropped capability citing a deliverable → dropped `held_deliverable`; premise flags carry
  `deliverable`/`premise`; resets `flag_count`. `_core` flags may carry `claim` (index) or `unit`.
- f2c-1 `validate`: `specialists` `{key, reason, status (suggested|dropped), why}`; `govern` may add `code`/`sources`. No `capabilities`.
- refused: `{status, errors, flags: [], code}`; invalid: `{status, errors, flags: [], bridge}`; conversations may add `bridge_note`,
  `binding`, `actionable`. Contract flags are stored uncapped; `flag_count` normally equals `len(flags)`.

## Rules (fixed before code)
- R1 Read-only: no new button, link, form, fetch, route, record write, inference or automatic action. Native `<details>` only.
- R2 Never join a flag to a capability by key or text; never infer an f3-1 status from f2c-1 text or the reverse.
- R3 Decision records are labelled an earlier fixed-rule record, not current eligibility or approval; offers, hold and current
  records govern. A held/discarded or non-actionable reply says nothing here is usable.
- R4 Malformed rows, unknown enums, missing fields and contradictory counts show unavailable/partial/unrecognised; never a clean
  "no flags" and never a fabricated decision; never throw inside the block.
- R5 Text is only stored strings, rendered with `textContent` (via `h`). No stored value becomes an attribute name or handler.

## Criteria (fixed before code)
- C1 Existing valid K11 output unchanged: `msg-contract` `data-contract`/`data-flags`, `msg-contract-line` text (first five + "and N
  more"), notes, `msg-claims`, `msg-needs`, `msg-bridge-note`, f2c-1 "AI specialist suggestions not offered: key (why)".
- C2 `msg-contract-flags` (details) lists every stored flag in order: type, text, why, and only where supplied and well-typed: code,
  sources, claim index, unit, deliverable/premise. `data-evidence` = `none` (valid empty array and count 0), `all`, `partial`
  (malformed rows or count mismatch), `unavailable` (flags not an array).
- C3 `flag_count` disclosed when a non-negative integer that differs from the listed rows; missing/malformed count is labelled
  "not recorded", not consistent. Positive count with zero stored flags is never "no flags".
- C4 f3-1 `msg-contract-decisions` lists each capability record in original order with key, target, deliverable, your-words reason,
  human status (offered / needs something first / not offered / unrecognised), code (known text plus exact code), needs, sources,
  max AI state. Duplicate key+target+deliverable rows stay separate and are marked `data-duplicate`.
- C5 Unknown status → `data-status="unrecognised"`, never shown as an offer; malformed row → `data-status="unreadable"` with no fields;
  `capabilities` not an array → `data-evidence="unavailable"`; empty array → "none recorded".
- C6 f2c-1 shows `msg-contract-specialists` (older format; specialist suggestions only, no capability decisions) with key, reason,
  status, why, code, sources. No f3-1 decision block for f2c-1, and no f2c-1 block for f3-1.
- C7 refused/invalid/absent keep their wording; malformed `errors` does not throw ("no reason recorded"); no decisions or
  flag panel with capability content is shown for them; unreadable reply states still render nothing.
- C8 Held/discarded hold state or `actionable === false` adds the not-usable note (R3).
- C9 Escaping: markup in any stored string appears as text; no script/img/button/a/form inside the block.
- C10 No fetch is made by rendering or opening the details; record counts unchanged.

## Results (source only, 0 executions)
- Criteria `e933f15` committed before source `e757832`. Tests: `tests/test_f2c_contract_decision_browser.py`, 8 methods authored, 0 run.
- C1–C10: predicted by static reading only; none measured. Valid K11 text, selectors and the f2c-1 "not offered" line are unchanged
  for well-formed records; only malformed shapes change (no throw, "no reason recorded", "unreadable flag", "unrecognised kind").
- Existing assertions read (static): `test_f2c_browser` K11 (contract line, data-contract, msg-needs, "sound (negated in your words)")
  predicted to pass; `test_f3d_browser` `msg-not-offered` is in `offersBlock`, untouched. Not demonstrated.
- `test_c4_real_producer_message` uses the actual f3-1 producer; the first `plan:shot_list` status (offered vs needs_first) depends on
  the fixture project and is asserted as either.

## Limits
- Nothing here proves a decision valid or current; records are as stored when the reply arrived. Flags are never joined to decisions.
- The new details are collapsed by default; `innerText` of closed details excludes them, `textContent` includes them.
- `max_ai_state` is shown exactly as stored. Restriction codes reuse the existing `RESTRICT_TEXT` map; unknown codes show the raw code.
- No syntax check, browser run or CI was performed.
