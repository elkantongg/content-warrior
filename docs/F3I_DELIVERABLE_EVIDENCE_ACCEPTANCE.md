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

## Amendment 1 — CW-PARALLEL-DELIVERABLE-EVIDENCE-VIEW-02 (fixed before code)
Corrective package for the 21 Dec 22:18 SGT review of `ba2c869` (PR #94). Branch `claude/epic-carson-fjkdnp` from `ba2c869`.
Scope: `statementsBlock`, `deliverablesBlock` and adjacent evidence helpers in `cw/web/partner.js`; `flagText` output unchanged
(also used by `agency.js`, `bridge.js`). E1–E10 stand except where tightened below. Source only, 0 executions.
- **A1 One index.** A single validated index governs both the legacy `deliverable-flags` summary and the full card panel. The
  summary and full flags appear only for a card whose id is a unique well-formed `d1`–`d5` and that has exactly one well-shaped
  check entry. Lookups use `Map`/own-property checks only: no `Object.fromEntries`, no last-wins, no prototype keys.
- **A2 Check rows.** `deliverable_checks` missing → `unavailable`; not an array → `uncertain` on every card. A row is well-shaped
  only if it is a plain object with string `id`, array `flags` whose every entry is an object with string `specific` and string
  `label`, and a nonnegative integer `flag_count` with `flags.length === min(flag_count, 50)` (producer `MAX_FLAGS_STORED`).
  Malformed or inconsistent row for the card (including positive `flag_count` with zero stored) → `uncertain`, no flags attached.
  Rows without a usable id make an otherwise unmatched card `uncertain`, not `unavailable`. Duplicate rows → `ambiguous`.
  `none` ("ran, nothing flagged; not a verdict") only for a valid row with `flag_count === 0`. No missing entry reads as clean.
- **A3 Statement envelope.** Valid only if `statements` is a plain object, `units` an array of length ≤ 200 (`MAX_UNITS`), `total`
  a nonnegative finite integer ≥ `units.length`, and `total > units.length` only when `units.length === 200`; `labels` a plain
  non-array object. Otherwise every card says `unavailable` (malformed). Truncation keeps `partial` on every card.
- **A4 Units and origins.** A unit is reliable only if it is a plain object with string `part`, `text`, `origin`. Malformed units
  are counted as unreadable and never attributed. An origin is known only if it is one of the eight fixed producer ids
  (`cw/provenance.py ORIGINS`) and `labels` has it as an own nonempty string; anything else (forged keys, `__proto__`,
  `constructor`, `toString`, non-string label) is "unrecognised, not checked", never verified and never shown with the forged label.
- **A5 Legacy statements list.** `statementsBlock` keeps its ordinary output byte-for-byte for valid producer data (selectors,
  summary wording, order, `data-origin`/`data-part`). It never throws: malformed envelope → `msg-statements` with
  `data-evidence="unavailable"` and an explicit notice; malformed `reply`/`counts` → neutral summary and no `data-undeclared`;
  malformed unit → a "sentence record unreadable" row; unknown origin → `data-origin="unrecognised"` with the unrecognised label.
  Omitted or non-string text is never invented.
- **A6 Holds (F3-C P2).** In a held or placeholder reply EVERY declared card shows the reply-level hold ("held with the reply"),
  regardless of `depends_on` or of missing/duplicate `hold.deliverables` entries. An exact single entry with a string-array
  `depends_on` may add "declares …" as non-authoritative information only. No "not listed among the held drafts", no
  individual eligibility. Discarded: no cards. Never "approved".
- **A7 Robustness.** Non-array `contract.deliverables`, non-object deliverable rows, non-string id/title/text do not throw; the card
  is ambiguous and keeps any string draft text. Read-only: no fetch, control, route or record change.
- **A8 Tests.** The focused test file gains assertions for A1–A7 (authored, 0 runs). Old tests, fixtures and evidence unchanged.

### Amendment 1 results
SOURCE ONLY / UNTESTED. Criteria `01c61ca`, source + tests `2f82e1c`. 0 executions (no runtime, syntax check, browser, CI).
- Source: `stmtEnvelope` (A3/A4), `checkIndex`/`cardCheck` (A1/A2, `Map` only), guarded `statementsBlock` (A5), all-card reply
  hold with optional exact declarations (A6), guarded deliverable rows (A7). `flagText` unchanged.
- Tests: `tests/test_f3i_deliverable_evidence_browser.py` now 14 methods (9 from -01, 4 of them amended: E4 partial now uses the
  200-unit producer cap, E5/E7 assert no legacy summary or full flags, E6 uses a producer-consistent 50/60 row, E8 all-card hold;
  5 new A1–A7 methods). Authored, 0 run.
- Predictions (not results): I15 (`tests/test_f3i_browser.py`) and C5 unaffected for producer-shaped data.
- Limits: an `-01` fixture with `flag_count` greater than stored flags below 50 is now `uncertain` by design (A2). Global
  `msg-statements` still does not disclose truncation (unchanged ordinary output). The page trusts only the eight fixed origin ids.
