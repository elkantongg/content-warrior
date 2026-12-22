# CW-PARALLEL-GROUNDING-TRACE-VIEW-01 — grounding trace view (source only)

Handover: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-GROUNDING-TRACE-VIEW-01 (instruction commit `b5b032c`, main baseline
`92b59e4` + coordination-only instruction). Authority: F2-B R4–R8/G9 (`docs/F2B_ACCEPTANCE.md`), F3-I T1–T5, F3-C holds.
Scope: `groundingLine` in `cw/web/partner.js` and new `gt*` read-only helpers beside it; this document; new test source
`tests/test_f2b_trace_browser.py`. Display only: no backend, rule, contract, hold, provenance or route change.

## Producer shapes read (before criteria)
- Assistant discussion reply, `cw/grounding.py check_reply` (stored in `messages.grounding`, optionally plus `contract`,
  `deliverable_checks`, `premise_provenance`): `{version: "f2b-1", units: int, flags: [≤50 of {unit, class: factual|creative,
  type: S1..S7|T, specific ≤80, label, text ≤200}], flag_count: int (all flags, before the 50 cap), assumptions: [≤20 of
  {unit, text ≤200}]}`. Only the first 64 KiB (Python characters) of the shown reply is checked. Assumption units are never flagged.
- Refused / unreadable replies: `{version, contract}` only; `groundingLine` is not reached for them (status/reply_state guard).
- User message (`conversations.py` send): `{version, premises: [{phrase, head, status: "not in records" | "details given by you"}],
  consult_only?, offer?}`. Older messages: `grounding` NULL.
- Holds (`m.hold.state`: held | placeholder | discarded | clear). A discarded reply's text stays stored and shown by
  `messageItem`; this task must not add to that.

## Criteria (fixed before code; predictions, 0 executed)
| ID | Criterion | Pass |
|----|-----------|------|
| GT1 | Legacy R8: a well-formed f2b-1 check keeps `msg-grounding`, `data-flags` = count, and the exact existing summary text (first five `“specific” — label`, `; and N more` from the total, zero wording "no unrecorded specifics found. This does not verify the reply."). NULL grounding keeps the "not checked" line. | Text and selectors equal the old renderer for well-formed input |
| GT2 | A native `<details data-testid=grounding-trace>` lists **every stored** flag in stored order: type (code + plain name), class, specific, label, unit index and the stored excerpt, explicitly labelled an excerpt of the checked text, not the full sentence and not verified. No link to other evidence, no invented reason. | All stored rows, order kept |
| GT3 | Total vs stored shown separately. `flag_count > 50` with exactly 50 stored = limited (cap explains it; omitted rows not shown, not fabricated). Any other count ≠ stored length = partial (mismatch). | `data-trace` complete / limited / partial |
| GT4 | Zero only from a well-formed zero (`flag_count === 0`, `flags` = []). Missing / non-integer / negative count or non-array flags = partial, data-flags `unknown`, never "no unrecorded specifics". | No fake zero |
| GT5 | Unknown/missing version, unknown type/class (raw string shown only if a string), missing/invalid unit (non-integer, negative, ≥ units when units valid), non-string specific/label/text = row or check partial. A visible warning (`grounding-trace-partial`) outside the collapsed disclosure. | Visible when collapsed |
| GT6 | Stored assumptions listed as assumptions: not counted as flags, stored up to 20 (at 20 "more may exist"), not approved facts. Missing/malformed assumptions = partial, not "none". | No inferred totals |
| GT7 | Hold: `discarded` → only a non-content status line (no specific, label or excerpt from the check). `held`/`placeholder` → trace shown with a note that the check does not change the hold or make the reply usable. Non-discuss, non-ok, unreadable and refused replies unchanged (no line). | No revived discarded content |
| GT8 | Reply text longer than 64 KiB (JS length) → note that only the first 64 KiB was checked (may be partial). | Note present |
| GT9 | User premises: existing not-in-records line and suggestion unchanged; `premise-trace` disclosure lists every readable stored row with its status; "details given by you" = this message only, not recorded or verified; earlier fixed-rule check, not the hold, not re-checked. NULL grounding → nothing (older message). `premises` = [] → nothing. Missing/non-array premises or unknown version → visible partial note. Unreadable/unknown-status rows visible as partial. | Missing ≠ empty |
| GT10 | Escaped text (textContent only), no new controls except native `details/summary`, no fetch, no mutation, no new dataset of raw contract. | 0 active elements added |
| GT11 | Scope held: only `groundingLine` + `gt*` helpers changed in `cw/web/partner.js`. | Diff review |
| GT12 | Tests authored, 0 executed; no acceptance claimed. | Stated |

## Results (source only; 0 executions)
Criteria `225ac31` before source `ee2307c`; test source `b0e2098` (`tests/test_f2b_trace_browser.py`, 10 methods: 1 full-page producer
case, 9 isolated renderer cases). **No test, syntax check, browser or CI run** (task cap). Every outcome below is a prediction.
| ID | Status | Note |
|----|--------|------|
| GT1–GT10 | Implemented, UNTESTED | Mapped one-to-one to test methods `test_gt1`…`test_gt10`. |
| GT11 | Held (diff review) | Only `groundingLine` replaced and `gt*` helpers added in `cw/web/partner.js`. |
| GT12 | Held | 0 executions; nothing accepted. |

Limits: legacy compatibility is predicted from the copied old summary text (`legacy()` in the test), not measured. The full-page case's
counts (≥ 60 S1 flags, 50 stored, an assumption, an R4 premise) are predictions about the actual producer on fictional text. The 64 KiB note
uses JS string length (UTF-16), which can exceed the Python character count the producer slices; it can fire for a reply just under the
limit with astral characters. Assumption-only problems mark the check partial while the legacy flag summary stays (flags well formed). A
discarded reply's text is still shown by `messageItem` (out of scope); only the grounding line stops repeating its specifics. A user message
with a check of unknown version and no premises shows a partial note (previously nothing).
