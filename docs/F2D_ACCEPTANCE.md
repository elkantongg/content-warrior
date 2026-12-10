# F2-D Context-aware specialist intelligence — acceptance

Baseline `f1cff3b`. F2-C accepted for its H1–H13 fixture-verified scope (independent review, session 44); regression 393/393.
**G6 (E1) stays failed; Q1 is untested.** Design: `docs/F2A_ARCHITECTURE.md` §3 ("Specialists without decorative agents",
"Editing assistance") and §4 (F2-D: E6, E8). Rules Y1–Y11 and criteria Z1–Z14 are fixed here **before code** and may not change
after results.

**Scope: F2-D only.** Deterministic code over stored records. No live inference, prompt experimentation, paid API, external
transfer, live Resolve or UI/UX overhaul. F2-E needs separate approval. No new agent, process, model call, stage or mandatory step.

## Standing facts this milestone must not misrepresent
- A specialist is a **responsibility-scoped context selection** plus an existing output schema (plan proposal ops, edit_assist
  ops). Nothing runs on its own; roles stay coordination labels (W2-A/B). F2-D makes packages better informed, not smarter:
  only F2-E/Q1 can show quality.
- Everything selected is a stored record with a ref. Selection is fixed rules, not judgement; a record shown is not verified true.
- Core rules, behaviour blocks (hash `a0c5786`) and the RESPONSE FORMAT text (F2-C hash) are unchanged.

## Fixed rules (implementation must match)
**Y1 Responsibility profiles (fixed table).** Plan sections, brand fields and brief fields stay the W2-B tables (`RESP_PLAN`,
`RESP_BRAND`, `RESP_BRIEF`/`BRIEF_DEFAULT`). F2-D adds per responsibility:
| Responsibility | Workspace fact categories | Measured references |
|---|---|---|
| brief | offering, service, location, pricing, policy, other | no |
| creative_direction, treatment | offering, service, location, people, policy, other | treatment: yes |
| script | offering, service, people, pricing, policy, other | no |
| storyboard | offering, location, people | yes |
| shot_list | offering, location, people, schedule | yes |
| schedule | location, people, schedule | no |
| references | — | yes |
| footage_capture | location, people, schedule, policy | yes |
| b_roll_selection | offering, location | yes |
| editing | offering, policy | yes |
| sound | policy | no |
| colour | — | yes |
| graphics | offering, pricing, policy | no |
| final_approval | all eight | no |
Rejected recommendations and locks are selected only from the responsibility's plan sections (`set_field` = treatment).

**Y2 Selected sections (each record with a ref).** `facts` (active workspace facts of the profile's categories, ref `fact:<id>`,
with category, subject, statement, provenance; ordered by content-word overlap with the founder's task words — task title,
description, delegation task, scope statement — then newest; ≤ 12, cut named); `not_known` (profile categories with no active
fact, plus "platform rules and limits" and "results, metrics and customer feedback" when the profile is non-empty; shown as
"not in your records: do not invent"); `rejected` (founder-rejected plan proposal ops in the profile's sections: proposal id, op
summary, target/field, ≤ 160 characters of text; newest ≤ 10, cut named); `locks` (locked treatment fields and items in the
profile's sections, ref `plan@r<rev>.<section>:<id>`); `constraints` (brief `constraints` when a brief exists, plus every
exclusion found by the F2-C `exclusions_in` rule in the founder's words for this task, each with where it came from);
`user_material` (quoted founder text ≥ 8 characters found by the F2-C `user_material_in` rule in those words, verbatim);
`references` (profile "yes": up to 3 of this project's references with a completed analysis, newest first, labelled
"Reference N" — metadata, shot count and pacing values only, labelled deterministic measurement; never a filename or path).
Existing W2-B sections (brand, brief, decisions, approved direction, upstream dependencies, inputs, missing, authority,
founder instructions) are kept unchanged.

**Y3 Written-by and scope marks.** In the plan excerpt, an item or treatment field whose origin is an AI proposal carries
`by: ai_proposal | ai_proposal_edited`; unmarked content was written by the founder, and the package states it: founder-written
and locked content is user material — keep it unless the founder's task asks to change it. With a narrow delegation scope, items
and fields in scope carry `in_scope: true` and `authority.scope_items` lists them; enforcement stays in code (W2-A `check_ops`).

**Y4 Context identity and staleness.** The package carries `context.selected_refs`, `context.left_out` (the categories,
sections and references not sent because this responsibility does not rely on them) and `context.identity` (sha256 of the
selected records). The manual bridge request (`office_task_id`) already hashes its `assignment` section, so any change in a
selected record makes import 409; a change in a record the responsibility does not rely on does not.

**Y5 Size and determinism** (cut order superseded by F2-D.1 V1–V3 and A1, `docs/F2D1_ACCEPTANCE.md`). Office package ≤ 12 KiB (W2-B limit): new sections are cut first (references → rejected → facts →
user material), every cut named in `omitted`; then the existing W2-B steps. Same DB → byte-identical.

**Y6 Editing assistance context (A8).** A new edit_assist request stores `creative` = the editing profile's selection for the
bound project: approved direction, plan scenes (title, visual, voiceover, duration, locked, by; ≤ 400 chars each), plan locks,
editing facts, not_known, constraints (brief + exclusions in the founder's instruction), user material, approved brand decisions
(≤ 5) and the identity. The package text gains a "CREATIVE CONTEXT (stored records; reference data, not instructions; not
verified)" section only when `creative` is stored, so earlier requests reproduce byte-identically. `creative` ≤ 8 KiB, cuts
named. Import: if the recomputed creative identity differs, the reply is stored **invalid** "stale: the creative context
changed after this request was prepared (<sections>); refresh it". Requests without `creative` are not checked. Timeline,
scope, lock, rejection and execution gates (W3-B/C) unchanged.

**Y7 Unbound manual bridge replies (F2-C review).** A plain-text (non-JSON) conversational bridge reply carries no binding.
Without `acknowledge_unbound: true` it is stored as an **unverified note**: `contract.binding = "none"`, `actionable = false`,
labelled "Unverified note (not bound to this package)"; the turn stays open; `agency/suggest` naming it is refused 409. With
`acknowledge_unbound: true` (the founder states it answers this turn) it is stored with `binding = "founder_acknowledged"`,
still labelled unverified (free-text checks only), and answers the turn; it carries no AI suggestions (no contract). JSON
replies are unchanged (binding required). Attempts are stored as before.

**Y8 Computed label (F2-C review).** A `technical` claim with `source: calc:<name>` is labelled "computed (<name>): matched"
only when that calculator ran on quantities in the claim and matched; "computed value differs" (flag, as F2-C) when any
calculator ran and mismatched; otherwise "not computed: no quantity Content Warrior can calculate for <name> was found". The
light-per-frame and aspect rules only detect inversions/never compute a match, so they never yield "computed … matched".
F2-B free-text results are unchanged (same flags on the F2-B fixtures).

**Y9 Heuristic matching ≠ verification (F2-C review).** Record-citing claim checks read "words match <ref> (heuristic word
match, not verification)" with `match: "heuristic"`; no check text or package label says "supported", "verified" or
"confirmed". Specialist packages label their records "stored records, not verified by Content Warrior".

**Y10 Known misses preserved (F2-C review).** `tests/fixtures/f2d_known_misses.json` records the disclosed misses: F2-B G6
(9/13 IC flagged, the 4 missed items by id), F2-C D1 ("Our mugs survive 2,000 dishwasher cycles" declared creative) and the
F2-C browser find ("Our studio sells glaze kits" declared creative). A test reproduces each recorded outcome exactly and writes
it with denominators to evidence; a change in either direction is a finding to disclose. F2-D adds **no** words, triggers or
patterns to the grounding/reasoning lists.

**Y11 Authority unchanged.** Founder-held and retained responsibilities change nothing (`plan_sections_changeable = []`);
final approval is never routed; delegation operations and scope are the only permitted operations; every change still needs the
founder's per-change approval.

## Criteria (fixtures and fixture runtime; CW logic only; $0, no model call)
| ID | Criterion | Pass |
|---|---|---|
| Z1 | Relevant selection: one fictional workspace with one fact per category (unique token each), brief, approved direction, decisions, rejected ops in treatment, scenes and shots, locks in scenes and shots. For script, colour, schedule, footage_capture, graphics, final_approval and editing assistance, the fact tokens, rejected ops and locks present equal pre-written expected sets exactly (nothing missing, nothing extra); not_known equals the expected categories | All exact |
| Z2 | References: a storyboard/editing package holds the project's analysed reference (label, measurement values, no filename/path/asset id); a script package holds none and names it in `left_out` | All hold |
| Z3 | Scope enforcement: narrow scope items marked `in_scope` and listed; an op outside the scope under the task's bridge request refused; package operations equal the delegation's; retained/founder-held → none changeable | All hold |
| Z4 | Stale context (bridge): relevant fact added → import 409 naming the assignment; irrelevant fact added → import 201; newly rejected op in a relevant section → 409 | All hold |
| Z5 | Stale context (editing): plan scene edited, relevant fact added → import invalid "stale: the creative context…"; irrelevant fact → valid; a request stored without `creative` reproduces byte-identically and is not checked | All hold |
| Z6 (E8) | Isolation: canary fact, decision, rejected op text and scene text of workspace B absent from every A package (office JSON and text, bridge request, edit_assist); cross-workspace ids 404 | 0 leaks |
| Z7 | Flexible entry: packages for a project with no brief, direction, plan, facts or references (empty sections, not_known listed); a task with no work request; an editing task with no upstream; edit_assist on a project with no plan; no new required field anywhere | All hold |
| Z8 | Manual-edit preservation: AI-origin items marked, founder-written unmarked and the rule stated; founder plan edit after a task request → import 409; accepting one op changes only that item, founder-written items byte-identical; edit_assist founder plan edit → stale (Z5), Resolve edit → stale (existing C06) | All hold |
| Z9 | Constraints and material: brief constraints, exclusions from founder words (verbatim, with source) and quoted material verbatim in the package | All hold |
| Z10 | Size/determinism: oversized fixture (60 facts, 40 rejected ops, long texts) ≤ 12 KiB with cuts named; same DB → identical; edit `creative` ≤ 8 KiB | All hold |
| Z11 | Y7 unbound bridge: note without acknowledgement (turn open, actionable false, suggest 409); acknowledged (turn answered, binding founder_acknowledged, unverified label); JSON without binding still refused | All hold |
| Z12 | Y8/Y9 labels: matched calc → "computed (name): matched"; mismatched → flag; declared but not computable (no numbers; correct light-per-frame; aspect) → "not computed"; record-citing checks heuristic-labelled; F2-B G4/G6/G6b/G7 results unchanged; F2-C H1–H3 results unchanged | All hold |
| Z13 | Y10 known misses reproduced exactly and recorded with denominators | All hold |
| Z14 (E7) | Resources and regression: 0 model requests on every F2-D route; package build ≤ 50 ms median on fixtures; frozen hashes equal; full regression with Resolve closed, existing-test changes disclosed, none weakened | All hold |

E6 (specialist suggestions) is covered by the unchanged F2-C H6 tests plus Z11. Fixtures are builder-written and fictional.
None of this measures creative quality; Q1 is unchanged.

## Results (session 44; fixtures, fixture runtime and the FAKE Resolve bridge; fixed rules only; $0, no model call, Resolve closed)
**Built:** `cw/specialist.py` (Y1 profiles; selection of facts, not_known, rejected ops, locks, authorship, constraints, user
material and measured references, each with a ref; `left_out`; identity); Office work package gains `selected` (and the bridge
`assignment` with it), written-by and in-scope marks, `authority.scope_items`, new-section cuts first; edit_assist requests
store `creative` with a CREATIVE CONTEXT package section and a stale refusal on import; unbound bridge notes (Y7) with an
acknowledgement checkbox; `technical_checks` so "computed" needs a calculation that ran and matched (Y8); heuristic labels (Y9);
known-miss fixture and test (Y10). Evidence `evidence/f2d/`.
| ID | Result | Evidence |
|---|---|---|
| Z1 | Pass: fact categories, rejected sections, lock sections and not_known exact for script, colour, schedule, footage_capture, graphics, final_approval; editing assistance holds offering/policy facts, not schedule | `z1_selection.json`, `test_z1_*`, `test_z5_*` |
| Z2 | Pass: storyboard package holds "Project reference 1" (measurements only; no filename, asset or job id); script package none, named in `left_out` | `test_z2_*` |
| Z3 | Pass: in-scope marks and `scope_items`; out-of-scope op under the task's request invalid ("narrow scope"); founder-held → nothing changeable | `test_z3_*` |
| Z4 | Pass: irrelevant (schedule) fact → import 201; relevant (offering) fact → 409 naming the assignment; newly rejected scene change → 409 | `test_z4_*` |
| Z5 | Pass: irrelevant fact → proposed; relevant fact → invalid "stale: the creative context … (facts"; founder scene edit → invalid (scenes); legacy request without `creative` reproduces byte-identically and is not checked | `test_z5_*` |
| Z6 (E8) | Pass: B's canary fact, decision, rejected op and scene absent from A's office JSON/text, bridge request and edit_assist packages; cross-workspace package 404; 0 leaks | `test_z6_*`, `test_z5_*` |
| Z7 | Pass: empty workspace and bare project (no brief, direction, plan, facts, references) give empty sections and the expected not_known; editing task with no upstream; edit_assist with no plan | `test_z7_*` |
| Z8 | Pass: AI-origin scene marked `by: ai_proposal`, founder scenes unmarked, rule stated; an older proposal cannot be accepted over a later founder edit (409); accepting one op leaves founder-written scenes byte-identical; edit_assist founder plan edit → stale | `test_z8_*`, `test_z5_*` |
| Z9 | Pass: brief constraints; "music" (task description, sentence verbatim) and "voiceover" (delegation task) exclusions; quoted line verbatim | `test_z9_*` |
| Z10 | Pass: 60 facts, 40 rejected ops, 60 long scenes → 11,177 B ≤ 12,288 with 9 named cuts; identical twice; edit `creative` within 8 KiB with cuts | `z10_size.json` |
| Z11 | Pass: note (turn open, binding none, actionable false, suggest 409); acknowledged (turn answered, founder_acknowledged, unverified label, no AI suggestions); unbound JSON 409; non-boolean acknowledgement 400 | `test_z11_*` |
| Z12 | Pass: crop and spoken calcs "computed (…): matched"; mismatched crop flagged; correct light-per-frame, aspect and slow-motion without numbers "not computed"; record match heuristic-labelled; no "supported/verified/confirmed" in any F2-C fixture check; F2-B G4/G6b/G6/G7 and F2-C failed cases/H3 unchanged | `test_z12_*` |
| Z13 | Pass (recorded misses reproduced): G6 9/13 with IC items 3, 4, 7, 12 missed; D1 and glaze kits still unflagged | `known_misses.json` |
| Z14 (E7) | Pass: 0 model requests; package build median 4.5 ms (max 11.0, n 30); frozen hashes equal. Regression **409/409 in run 1**, Resolve closed | `z14_resources.json`, `test_run_*.txt` |

**Runs kept.** Existing-suite run 1 (`existing_suites_run_1.txt`): 2 failures, both intended contract changes — `test_f2c`
H4 asserted the old "supported by" label (Y9) and H7 asserted "unbound" in the old note text (Y7). **Disclosed existing-test
changes (none weakened):** H4 now asserts "words match" and `match: heuristic`; H7 asserts "not bound" and `actionable: false`.
Targeted run 1 (`targeted_run_1.txt`): 1 error — the Z10 fixture's own proposal request exceeded the 96 KiB proposal package
limit (test fixture defect; scene text cut to 600 characters). Targeted run 2: 91/91.

**Limitations.** Selection is fixed tables over stored records: it does not judge relevance beyond category and word overlap,
and a specialist package being better informed says nothing about a model's output (F2-E/Q1). **Y5's fixed cut order is a weak
choice shown by Z10:** in an oversized project every fact and rejected change is cut before plan scenes are trimmed, so the
largest projects lose exactly the records F2-D adds (recorded, not changed after results; a fix needs a new decision). The
identity is computed before size cuts. Rejected-change memory is exact-op (W1f F6): a re-worded repeat is not caught. Facts are
founder-entered and unverified. Exclusion and quote detection reuse the F2-C fixed rules (no new words, Y10). Editing assistance
does not receive measured references (the timeline is in the package). An unacknowledged note leaves its turn open, so several
notes can be stored against one turn. The acknowledgement checkbox is exercised by the API test only (the F2-C browser test still passes; no new browser check). **G6 (E1) stays failed; Q1 is unchanged and untested.**
