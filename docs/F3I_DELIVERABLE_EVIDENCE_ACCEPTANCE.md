# CW-PARALLEL-DELIVERABLE-EVIDENCE-VIEW-01 — per-deliverable grounding inspection (source only, UNTESTED)

Task: `docs/AGENT_HANDOVER.md` (ChatGPT section, authority `042fd97`, priority `4284f76`). Branch `claude/epic-carson-774mf9` from main
`9d834d5` (= `49d16bb` + coordination-only commit). Takes over the 10:50Z claim, which produced no branch or PR (issue #93).
Display only. No server, data model, contract, route, fetch or inference change. Existing F3-I T1–T6 / I10–I15 remain authoritative.

## Producer shape (read statically, not inferred)
- `cw/provenance.py statements()`: `units[] = {part, text, origin}`, `part` = `"reply"` or the contract deliverable `id`;
  units capped at `MAX_UNITS = 200` while `total` counts all; `labels` = `ORIGINS` (8 keys); `verified` always 0.
- `cw/reasoning.py`: a valid f3-1 contract has at most 5 deliverables with unique ids `d1`–`d5` (`DELIV_ID`).
  Older or tampered rows are not guaranteed by the view; it re-checks.
- `cw/provenance.py deliverable_checks()`: `[{id, flags, flag_count}]` only when the reply had deliverables; flags from
  `grounding.check_reply` (`specific`, `label`; stored flags capped at `MAX_FLAGS_STORED = 50`, `flag_count` uncapped).
- `cw/conversations.py hold_binding()`: `m.hold = {state, premises, whole_reply, deliverables[{id,title,depends_on}], flags}`.

## Criteria (fixed before code)
- **E1** Each card groups only units whose `part` equals its own id exactly, and only when that id is a well-formed `d1`–`d5`
  id occurring once among the deliverables. No attribution by text, title or position.
- **E2** Per-card counts by origin with the server's label text; an origin not in `labels` is counted as "unrecognised", never
  as a known origin.
- **E3** Reply units and units whose part matches no single card are shown as separate, unassigned counts, never added to a card.
- **E4** Missing/malformed `statements`: card says evidence unavailable. `total > units.length`: card says partial. A card with
  zero units while evidence exists says "none recorded", not "no risk".
- **E5** Duplicate or malformed deliverable id: card evidence and flags shown as ambiguous; the draft text is still shown.
- **E6** Full flag inspection: every stored flag with exact `specific` and `label`; `flag_count` above the stored number is
  disclosed. The existing `deliverable-flags` summary (first five, same text) is unchanged. Flags are labelled "not a verdict".
- **E7** Missing check entry = "fixed-rule check not available"; an entry with zero flags = "ran, nothing flagged (not a verdict)";
  duplicate check entries for one id = ambiguous.
- **E8** Hold context per card only from `m.hold` with state held/placeholder and an exact single id match in
  `hold.deliverables`; whole-reply holds say the whole reply is held. Discarded replies still render no cards (unchanged).
  Never "approved", never implies eligibility.
- **E9** Unchanged: `msg-statements` (summary, list, order, `data-origin`/`data-part`), `msg-deliverables`, `data-deliverable`,
  "AI draft, not approved, not saved to any record", markdown renderer. All text via `textContent`.
- **E10** No new `api()` call, fetch, route, button or record mutation from the inspection.

## Predictions (not results)
Existing `tests/test_f3i_browser.py` I15 assertions predicted unaffected (E9). C5/hold flows predicted unaffected (read-only).

## Results
SOURCE ONLY / UNTESTED. 0 executions (no runtime, syntax check, browser, CI). Test file
`tests/test_f3i_deliverable_evidence_browser.py` authored, not run. Results section to be filled by an approved run.

## Limits
- Truncation (200 units) cannot be located per card, so every card is marked partial when the list is cut.
- Origins remain fixed-rule declarations; nothing is verified.
- The view trusts the server's `labels` map for known origins.
