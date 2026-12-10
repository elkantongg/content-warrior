# F2-D.1 Context priority closeout — acceptance

Baseline `2c1bee5`. F2-D accepted for its Z1–Z14 fixture-verified scope; regression 409/409. Z10 showed Y5's fixed cut order
drops **every** workspace fact and rejected change before trimming plan scenes in oversized projects. F2-D.1 replaces Y5 (and
the editing-context cut in Y6) with the priority rules below. Rules V1–V8 and criteria X1–X12 are fixed **before code** and may
not change after results. Reproduction tests: `tests/test_f2d1.py`, committed with this file. **Baseline runs (all kept, `evidence/f2d1/`):** run 1 —
X9 fixture defect (a handoff needs a deliverable); run 2 — X8 editing did not discriminate (a plan save changes every plan
ref and so the identity anyway); run 3 — still not discriminating (the baseline identity covers the cut counts); run 4, the
committed tests: **13/14 fail on `2c1bee5`** (X1–X9 and both X10 fail or error; X11, a preservation check, passes). The
baseline X9 Office case is a **500**: the last cut step calls `.get` on the change-request list.

**Scope.** Deterministic cutting of existing selections only. No new inference, dependency, runtime change, prompt
experimentation or UI overhaul. Selection rules Y1–Y4 and Y6–Y11 unchanged (caps 12 facts, 10 rejected changes, 3 references).
Package limits unchanged: Office/bridge assignment 12 KiB, editing `creative` 8 KiB. **G6 (E1) stays failed; Q1 untested.**

## Fixed rules (implementation must match)
**V1 Three tiers.**
- **Protected (never cut or shortened):** task identity and scope; `authority` (operations, scope, `scope_items`, locks rule,
  final approval); `selected.locks`, `selected.constraints`, `selected.user_material`, `selected.not_known`, the authorship
  rule; `founder_instructions` verbatim (delegation task, task description, every change request, provided information); the
  brief `constraints` field; plan items that are **in scope or locked** (as excerpted, ≤ 400 characters per field); holder,
  inputs, upstream, missing. Editing `creative`: locks, locked scenes, constraints, user material, not_known, authorship rule.
- **Relevant (kept alongside each other, down to floors):** workspace facts (least related cut first), rejected changes
  (oldest first), approved brand decisions (oldest first), other plan items (last position first); editing: facts, other
  scenes, brand decisions. **Floors:** facts 3, rejected changes 3, brand decisions 2, items per plan section 3 (or all
  available when fewer).
- **Peripheral (trimmed first):** redundant copies, descriptive text, measured references.

**V2 Cut order (Office package and bridge assignment, one function).**
1. Redundant: `task.description`, when identical to `founder_instructions.task_description`, becomes
   "(same as founder_instructions.task_description)".
2. Shorten peripheral text: brand fields other than name/version → 200 characters; brief fields other than `constraints` →
   200; approved-direction fields → 300; plan item fields of non-protected items → 120; rejected-change text → 80.
3. Remove measured references.
4. Balanced trimming: repeatedly cut one record from the relevant pool whose above-floor part is largest in bytes (ties in
   the fixed order facts, rejected, brand decisions, plan sections in plan order), never below its floor.
5. Still over the limit → **refuse** (409): "the essential context for this task does not fit the 12 KiB package (<n> bytes
   of protected context and minimum relevant records): <largest protected parts with sizes>; nothing was cut from them.
   Shorten or consolidate the task description or change requests, or narrow the scope." Nothing protected is ever cut.
Every cut is named in `omitted` (count and what; plan cuts with positions). The selection caps' `omitted` entries are
unchanged.

**V3 Editing context (Y6 cut replaced).** Same principles for `creative` ≤ 8 KiB: shorten non-locked scene `visual` and
`voiceover` to 120 and approved-direction fields to 200; then balanced trimming of facts, non-locked scenes (last first) and
brand decisions to floors 3/3/2; then refuse ("the essential creative context does not fit 8 KiB …"). At request creation the
refusal is a 409; at import a recomputation that refuses stores the reply invalid as stale.

**V4 Selected, transmitted, omitted.** Office `selected.context`: `selected_refs` = every ref selected (facts, locks,
rejected changes) **before** size cuts (restores Y4's meaning); `transmitted_refs` = those present in the package;
`omitted_refs` = selected − transmitted, plus refs of plan items cut from the excerpt. Editing `creative.refs`: the same
three lists over facts, locks and scenes. Lists are disjoint where defined and transmitted ∪ omitted ⊇ selected.

**V5 Conservative staleness.** The identity covers the full selection before any cut, for Office (unchanged) and now for
editing (previously computed after cuts, so a change to a cut scene went undetected: a defect). A change in an omitted
relevant record therefore makes a prepared bridge request 409 / an editing import invalid "stale". Editing requests stored
before F2-D.1 carry an identity of the old form and will read as stale once (conservative; disclosed). Requests without
`creative` are still not checked.

**V6 Unchanged behaviour under the limit.** A package that fits needs no cut: it differs from the baseline only by the two new
context lists; nothing shortened, no "to fit" entry, `omitted_refs` empty.

**V7 Determinism and resources.** Same DB → byte-identical packages, assignments and `creative`. Ordinary packages ≤ 50 ms
median (Z14 unchanged); oversized fixture ≤ 250 ms median (n 10). No model request, process, polling or dependency.

**V8 Authority unchanged.** Scope enforcement (W2-A `check_ops`), lock refusal, rejected-op refusal and per-change founder
approval are untouched; a refusal never weakens them.

## Criteria (fixtures; fixture runtime; CW logic only; $0, no model call)
| ID | Criterion | Pass |
|---|---|---|
| X1 | Oversized project (60 facts, 40 rejected ops, 60 long scenes, 10 brand decisions, 1,900-char description): Office package ≤ 12 KiB and transmits ≥ 3 facts, ≥ 3 rejected changes, ≥ 2 brand decisions and ≥ 3 scenes; the redundant description is replaced; every shortening/peripheral `omitted` entry precedes the first relevant-record cut | All hold |
| X2 | Protected parts byte-equal to the uncut selection: `authority`, `selected.locks`, `selected.constraints`, `selected.user_material`, `selected.not_known`, `founder_instructions` | Equal |
| X3 | Narrow scope in the oversized project: scope targets scenes at positions 55 and 58, scene 50 locked: all three transmitted with their 400-character text, `in_scope` marks, `scope_items` complete; an out-of-scope op under the task's bridge request still refused | All hold |
| X4 | Rejected recommendations: the transmitted rejected changes are the newest by proposal order; `selected_refs` holds all 10 selected; `omitted_refs` holds exactly those not transmitted | All hold |
| X5 | Bridge assignment for the oversized task: ≤ 12 KiB, ≥ 3 facts and ≥ 3 rejected changes, protected parts equal to the Office package's | All hold |
| X6 | Editing context, oversized project (60 long scenes, scene 40 locked, 12 offering/policy facts, 5 decisions, exclusion and quote in the instruction): `creative` ≤ 8 KiB + identity; locked scene 40 present; ≥ 3 facts, ≥ 3 other scenes, ≥ 2 decisions; constraints and quote verbatim | All hold |
| X7 | V4 lists for X1 and X6: transmitted = refs present; omitted = selected − transmitted (+ cut plan items/scenes); disjoint | All hold |
| X8 | Conservative stale: editing (12 editing facts, all selected) — a fact cut from `creative` is retired and an unrelated fact (ranked last, also cut) added, so the transmitted facts are unchanged → import invalid "stale"; bridge — a selected fact that was cut from the package is retired → import 409 | All hold |
| X9 | Essential overflow: Office task whose founder instructions alone exceed 12 KiB (1,990-char description and 6 × 1,990-char change requests) → package 409 naming "essential context" and the founder instructions with sizes; bridge request creation 409 with the same reason; editing request with 30 locked 400-character scenes → 409 "essential creative context"; nothing protected shortened in any response | All hold |
| X10 | Under the limit (Z1 project, script/colour/final_approval tasks; Z5 editing): no "to fit" or "shortened" entry; `omitted_refs` empty; transmitted = selected | All hold |
| X11 | Determinism/resources: X1 package, X5 assignment and X6 `creative` identical on two builds; oversized build ≤ 250 ms median (n 10); 0 model requests; frozen hashes equal | All hold |
| X12 | Full regression with Resolve closed; existing-test changes disclosed, none weakened; Z13 known misses reproduced unchanged (G6 failed, Q1 untested) | All hold |

None of this measures creative quality. Fixtures are builder-written and fictional.

## Results — original criteria (session 45; implementation run 1 FAILED, kept; checkpoint `cff2458`)
**Implementation run 1** (`evidence/f2d1/impl_run_1.txt`, V1–V5 implemented as written): **4/14 pass** (X9 Office and editing,
X10 Office and editing). X1–X8 and X11 fail because the oversized fixtures are **refused**: at the floors the Office package is
15,453 B (> 12,288) and editing `creative` 9,431 B (> 8,192). Office composition at refusal (measured): V4 ref lists
**3,304 B** (`omitted_refs` 2,131 — 56 cut scene refs; `selected_refs` 883; `transmitted_refs` 290); protected in-scope/locked
scenes 2,093; founder instructions 2,025; floors (3 facts 1,279, 3 rejected 553, 2 decisions + direction 939); plan floors
and treatment ~1,300. Even with no ref lists the package would be ~12.1–12.6 KB. **Finding:** V4's bookkeeping and V1's
floors cannot both fit the fixed limits on these fixtures; the criteria did not account for ref-list size. Not changed after
results. Test-fixture defect fixed and disclosed: X9 bridge body used an unknown `include` field (400) → `INCLUDE_NONE`.
Refusal messages also count the bookkeeping as "protected context and minimum relevant records" (inaccurate wording).

## Investigation and amendment A1 (session 45; founder instruction: compact/lossless metadata only; committed before further code)
**Question:** is the conflict caused by redundant metadata rather than essential context? Measured at the floors on the X1
and X6 fixtures (`tests/measure_f2d1.py`; `evidence/f2d1/bytes_office.json`, `bytes_editing.json`):
| Office package (limit 12,288 B) | Bytes |
|---|---|
| As implemented (V4 lists inside `selected.context`) | 15,453 |
| T1 drop `transmitted_refs` (derivable from the records present) | 15,143 |
| T1 + T2 cut plan items as position ranges of the stored revision (lossless: plan revisions are stored) | 13,676 |
| T1 + T2 + T3 drop `selected_refs` (= transmitted ∪ omitted) | 12,776 |
| T4 all three ref lists internal (AI-facing `context` keeps `identity`, `left_out`) | **12,096** |
| T4 + brief constraints stated once | 12,059 |
| Editing `creative` (cap 8,192 B): as implemented 9,359 (refs 4,170: selected 2,065, omitted 1,868, transmitted 198); refs internal | **5,181** |

**Finding:** the conflict is ref bookkeeping, not essential context. Compacting the lists inside the package (T1–T3) still
fails (12,776 B); taking them out of the AI-facing package fits with every protected part and floor intact. The Office margin at
the floors is small (192 B) on this fixture: a larger protected part would be refused (V2 step 5), never truncated.

**A1 (amends V4 only; replaces it; original V4 kept above with its failed result).** The lists keep their exact definitions
and ref form (lossless) but are **internal bookkeeping, not AI-facing context**:
- Office: `delivery_record` = {`selected_refs`, `transmitted_refs`, `omitted_refs`, `identity`} in the work-package API
  response, outside the AI-facing package: not counted in the 12 KiB measure, not in `package_text`, not in the bridge
  assignment. AI-facing `selected.context` keeps `identity` and `left_out`; `omitted` still names every cut (counts and plan
  positions).
- Bridge requests: the assignment's record is stored as `selection.assignment_record` (not rendered, not hashed).
- Editing: `context.creative_refs` = {`selected`, `transmitted`, `omitted`} stored with the request; `creative` itself (rendered,
  8 KiB) no longer carries `refs`.
- Identities and stale checks unchanged (full selection, V5). **Consequence disclosed:** F2-D Y4's `context.selected_refs`
  moves from the package to `delivery_record` (test_f2d Z1/Z10 read the new location).
No change to V1–V3, V5–V8 or any threshold. **Criteria A1:** X4, X7, X8 and X10 read the lists from these locations; X7 adds:
the bridge request's `assignment_record` equals the lists of the bridge assignment, and no list key (`selected_refs`,
`transmitted_refs`, `omitted_refs`, `creative_refs`) appears in `package_text`, the bridge request package or the editing
package text.

## Results — amended criteria A1 (session 45; fixtures; fixed rules only; $0, no model call, Resolve closed)
**Runs kept (`evidence/f2d1/`):** impl run 2 13/14 (X1 measured the API response including `delivery_record`, which A1 excludes
from the 12 KiB measure: test oversight under A1, fixed); impl run 3 13/14 (X1's classifier counted "rejected changes: … texts
shortened" as both peripheral and relevant; the cut order itself was correct: test defect, fixed); **impl run 4 14/14**.
| ID | Result | Evidence |
|---|---|---|
| X1 | Pass: AI-facing package 12,280 B ≤ 12,288; transmits facts 3, rejected 4, brand decisions 2, scenes 7 (baseline: 0/0/0/0); redundant description replaced; all shortenings precede relevant cuts | `x1_oversized.json` |
| X2 | Pass: authority, founder instructions, locks, constraints, quoted material, not_known, brief constraints byte-equal to the uncut build | `test_x2_*` |
| X3 | Pass: in-scope scenes 55/58 and locked 50/2 transmitted unshortened with marks; `scope_items` complete; out-of-scope op refused | `test_x3_*` |
| X4 | Pass: transmitted rejected changes are the newest prefix of the 10 selected; `omitted_refs` holds exactly the rest | `test_x4_*` |
| X5 | Pass: bridge assignment ≤ 12 KiB with ≥ 3 facts and rejected changes; protected parts equal to the Office package | `test_x5_*` |
| X6 | Pass: `creative` 8,252 B (≤ 8 KiB plus identity); locked scene 40 unshortened; facts 5, scenes 7, decisions 5; exclusion and quote verbatim | `x6_editing.json` |
| X7 | Pass (A1): lists exact in `delivery_record` and `creative_refs`; bridge `assignment_record` matches the assignment; no list key in package text, bridge request package or editing package | `test_x7_*`, `test_x6_*`, `test_x10_*` |
| X8 | Pass: retiring a cut fact makes the bridge import 409; editing import invalid "stale" when only a cut fact changed (baseline: proposed) | `test_x8_*` |
| X9 | Pass: Office package and bridge request 409 "essential context … founder instructions N bytes …"; editing 409 "essential creative context"; nothing truncated (baseline Office: 500) | `x9_overflow.json` |
| X10 | Pass: under the limit no "to fit"/"shortened" entry, nothing omitted, transmitted = selected | `test_x10_*` |
| X11 | Pass: identical builds; oversized build median 21.95 ms (n 10) ≤ 250; 0 model requests; frozen hashes equal | `x11_resources.json` |
| X12 | Pass: full regression **423/423 in run 2**, Resolve closed; run 1 422/423 kept (W2-B B7 measured the API response including `delivery_record`; fixed per A1); Z13 known misses unchanged | `test_run_*.txt` |

**Disclosed existing-test changes (none weakened):** `test_f2d` Z1 reads `delivery_record.selected_refs`; Z10 measures the
AI-facing package and now asserts the transmitted fact refs equal those sent (Z10 now keeps 7 facts and 10 rejected changes
where F2-D kept none, `z10_after_a1.json`); `test_w2b` B7 measures the AI-facing package (regression run 1 failure).
**Limitations.** Floors are fixed counts, not judgement; on the X1 fixture the Office package fits with 8 B to spare, so a
slightly larger protected part is refused (never truncated). Editing requests stored before F2-D.1 read as stale once (V5).
The founder sees bookkeeping only through the API (no UI change). Nothing here measures creative quality; **G6 (E1) stays
failed; Q1 unchanged and untested.** F2-E plan unchanged (`docs/F2E_EVALUATION_PLAN.md`).
