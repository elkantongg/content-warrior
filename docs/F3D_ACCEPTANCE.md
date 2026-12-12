# F3-D Semantic conversational orchestration — acceptance

Baseline `e709c2f` (F3-C/C.1 accepted within verified scope; full regression 481/481 there). Architecture: `docs/F3A_ARCHITECTURE.md`
§2.2, §2.3, §2.6, §2.7(1), §2.10, §2.11, §3 (F3-D row). **Scope: F3-D only.** No F3-E execution, hidden Q2 access, live inference,
Resolve execution, paid API, dependency, migration or aesthetic redesign. Everything here is deterministic code: FIXED RULES, not AI
and not understanding. Fixture replies are NOT AI; a fixture pass proves CW logic only, never intelligence (Q2/Q1 measure that).
These criteria, `tests/fixtures/f3d_prompts.json`, `tests/fixtures/f3d_semantic_fixtures.json`, `tests/f3d_golden_capture.py` and
its baseline output `evidence/f3d/golden_baseline.json` (captured at `e709c2f`, twice, identical) are committed **before any F3-D
code**; expected outcomes do not change after results. Q2 sealed files, validator, registry (31 keys), thresholds unchanged.

## Terms
- **Primary path** = the two contract transports: the integrated runtime with `structured_reply` and the manual bridge.
- **Fallback path** = (a) no runtime; (b) an integrated runtime without `structured_reply` (free text, W1f-D keyword behaviour
  block, labelled); (c) a primary-path turn whose reply has **no valid contract** (`not_json`, `invalid_schema`, `envelope_broken`,
  refused, or an unbound unacknowledged bridge note).
- **Valid contract** = contract status `valid` (f3-1, or f2c-1 accepted for back-compatibility) and not `actionable: false`.

## Fixed rules
**S1 Prompts (exact text preregistered).** On the primary path the system rules are `interaction.F3_RULES` and the format is
`reasoning.RESPONSE_FORMAT_31` rendered with the bridge binding (bridge only) and `keys` = `capabilities.KEYS` joined by ", ".
No `HELP NOW` keyword-selected block is sent on the primary path. Exact texts: `tests/fixtures/f3d_prompts.json`
(`f3d-prompts-1`). SHA-256: F3_RULES `1a936488f85c9462b81397443248a666ced9b85cc8c2b85a05deb19a97978767`; RESPONSE_FORMAT_31 template
`e0b7fcbda73025a059b20e131402d943a6bb9556ec1297bcb4e8b7ad258cf331`; rendered without bridge
`2054a824d55415749d853106da0651a934bb4b74489699f999fb501e291ce200`. The bridge package head says `Contract: f3-1` (line format
unchanged). The f2c-1 constants (`CORE_RULES`, `BLOCKS`, `RESPONSE_FORMAT`, `response_format`) stay byte-identical and are used
only by fallback (b). This is the F3 architectural prompt change of F3-A §2.2; F2-E results remain historical (f2c-1 + keyword
blocks) and describe nothing about F3.

**S2 Contract acceptance.** The primary path requests f3-1. A valid f2c-1 reply is still accepted (back-compatibility, F3-A §2.2):
its K9 specialists are offered as before; it declares no help level (shown as "not declared"). Validation (`rs.validate`) is
unchanged, so F3-B fixtures and f2c-1 records classify exactly as before. On the primary path `validate` receives no keyword
reading, so no keyword note is produced; the keyword reading is recorded separately (S7).

**S3 Precedence (F3-A §2.10).** (1) authority records (V-C4, holds; code, refusal or hold) > (2) explicit restrictions, union of
model and code (S4; drop) > (3) validated semantic reading (help level and capability offers) > (4) keyword reading (fallback
path only; S8). A lower source never widens what a higher one restricts; permissions are never a union (an offer needs a kept
semantic capability and no restriction).

**S4 V-X restriction union** — applied after `rs.validate`, before hold binding, to each kept capability (status `offered` or
`needs_first`), first match decides; a dropped capability gets status `dropped`, the code below, `sources` (sorted subset of
`founder`, `code`, `model`) and a `capability_dropped` flag; `office:*` drops are removed from `specialists`:
1. `consultation_only` — the turn is consultation-only and the capability kind is not `answer` or `compute`. Consultation-only =
   founder control (`consult_only: true` sent with the message; source `founder`) ∪ code (CONSULT_RX on the current message; `code`)
   ∪ model (`help_level == "discuss"`, or a constraint matching CONSULT_RX; `model`). CONSULT_RX (case-insensitive):
   `\b(?:(?:just|only) (?:talk|talking|chat|chatting|discuss|discussing)\b|(?:don'?t|do not) (?:create|make|start|set up|open) (?:anything|any (?:tasks?|proposals?|records?|changes?))|(?:don'?t|do not) change anything|no (?:tasks|proposals)\b|(?:consultation|discussion|talk) only)`.
2. `restricted_exclusion` — content words (`gr.content_words`, folded) of the reason intersect the content words of any model
   `understanding.exclusions` item (`model`), or the code exclusions (union of `rs.exclusions_in` over this conversation's user
   messages; `code`), or the reason's first occurrence (latest user message first, as V-C2) lies in a **negated clause** (`code`).
   Clause = a span of the message between boundaries `[.;:!?,—–]`, ` - `, or the words and/but/while/whereas (CLAUSE_SPLIT of
   W1f-C) and instead/except/however/although/though/just/rather. A position is negated when a clause token before it matches
   `rs.NEG` or is `skip`/`avoid`, unless that negation token is directly followed by sure/certain/know/convinced/decided.
3. `excluded_target` — target is an item mentioned in an exclusion clause of the current message (clauses and EXCLUDE_CUE of
   `proposals.interpret_scope`) or in a negated clause (`code`).
4. `outside_requested_scope` — the current message reads as a definite narrow scope (`proposals.interpret_scope(text, plan,
   "revision")["scope"]` not null) and the target is outside its refs (`code`).
Restrictions only remove offers; a restriction false positive (e.g. a wrongly negated clause) is safe and is stated as a limitation.

**S5 Authority (V-C4, refusal of the whole reply, order unchanged).** The conversation `cap_ctx` now carries: `rejected` = rejected
plan and edit proposal ids (as F3-B) **plus** each rejected op as `<proposal id>/<op id>` and its content fingerprint (from
`rejected_ops` and `edit_rejected_ops`); `scope` = the union of refs of confirmed narrow scopes of this conversation's proposal
requests whose proposal is still `proposed` (null when none). Targets in `rejected` → `rejected_target`; outside a non-null scope →
`outside_scope`; locked → `locked_target`. Downstream gates (scope gate, locks, rejected-op fingerprints at import, per-op accept,
holds R1–R9) are unchanged and still apply to anything created from an offer.

**S6 V-H1 / V-D (flags, shown, never hidden, never a gate).** `help_mismatch`: `discuss` with any deliverable of kind copy/script;
`options` with exactly one deliverable of kind copy/script and none of kind options; `execute` with no deliverables and non-empty
`needs`. `deliverable_in_reply`: a deliverable text of ≥ 12 words whose normalised text appears in the normalised reply; the
hold binding then treats the reply as one undifferentiated deliverable (whole reply). `deliverable_undeclared`: no deliverables,
non-empty `understanding.deliverable`, help level draft/decide_for_me/execute. `unknown_premise`: a `premises_used` id not among
the ids code assigned this turn (deliverable `depends_on` stays F3-C's check).

**S7 V-H2 (diagnostic only).** Every primary-path reply records `contract.vh2` = {keyword reading (`interaction.infer`), keyword
responsibilities (`agency.match`), model intent and help level (null without a valid contract), `agrees` (keyword behaviour ==
model intent, null without one)}; every valid f3-1 reply records `contract.vh1` = {help_level, deliverable count and kinds, needs
count, mismatch}. Never shown as guidance, never a gate.

**S8 Keyword fallback (labelled, filtered).** `agency.suggest` for a founder message whose following assistant reply carries a
valid contract returns **no** keyword suggestions (`keyword_used: false`; AI suggestions from that reply, unticked; upstream from
those). Otherwise (fallback) keyword suggestions are returned labelled "fixed word rules", filtered: none when the message is
consultation-only (CONSULT_RX or its stored founder flag); a responsibility is removed when every occurrence of its matched cues
is in a negated clause (S4.2 clause rule) or a matched cue folds into the conversation's code exclusions. Removed ones are listed
as `restricted`. The same filter applies to free-text suggestions. The fallback (b) prompt and its `usage.interaction` are
unchanged. The help line shows the semantic help level for a valid f3-1 reply, "not declared" for f2c-1, the keyword reading
(labelled fixed word rules) only on the fallback path, and nothing for an unreadable reply.

**S9 Context selection, intent-agnostic (F3-A §2.11), primary path only.** CONTEXT DATA = existing context (workspace, project,
brief, state of play, records with facts/decisions/direction/not-recorded, `request_premises`) plus: `authority` (locked refs;
rejected changes as ref/target/summary, newest 20; active narrowed scope; open held phrases), `unresolved_premises` (this turn's
held premises with the code ids `p1..` that F3-C binding uses), `plan_index` (draft plan: per section ref, position, title ≤ 60
chars, locked; treatment fields; ≤ 4 KiB, cut count recorded) and `anchored` (full items ≤ 1.5 KiB each, ≤ 8 KiB total, for refs
the founder requested (S10), then refs named in the current message — item ids, "scene/shot/card/task N", or an exact item title
of ≥ 2 words — then those named in the previous 3 user messages). Nothing is selected or ordered by a keyword or intent reading.
Budget (existing floors): rules, format, workspace/project/authority/unresolved premises/plan index and the message are never
trimmed (if they alone exceed the budget nothing is sent, as today); trimming order: facts full → ½ → ¼ → 0 (F2-B), then earlier-
turn anchors, then current anchors (founder-requested refs are never trimmed), then history (newest kept). The bridge revision
covers the whole CONTEXT DATA, the founder control and requested refs (so a plan change makes a package stale).

**S10 Founder-triggered additional context.** A valid f3-1 reply's `needs` items are scanned for plan-index refs; found refs are
stored as `contract.context_requests` (≤ 10). Integrated: `POST …/conversations/{c}/messages/{m}/more-context {refs}` with `m` the
latest assistant reply, `refs` ⊆ its `context_requests` ∩ current index → the same user message is sent once more with those refs
anchored (one call, counted against the daily cap, recorded `more_context_of`); otherwise refused, nothing sent. Bridge:
`bridge_export` accepts `refs` under the same rule against the latest assistant reply. No automatic or hidden second call.

**S11 Proposal offers from one turn.** A kept `plan:<task>` capability with status `offered` in a valid, non-held f3-1 reply is
shown with a control that sends a structured proposal request for that task with the founder's own message text, through the
existing propose path (scope gate, locks, rejected ops, holds, delegation unchanged), body `offer: {reply_message_id, key}`. The
server refuses an offer that is not an `offered` capability of that reply, a reply that does not answer that text, or a held
reply. `office:*` offers appear pre-listed unticked in the existing route panel. Nothing is created until the founder clicks;
the propose/discuss toggle and task select stay as explicit founder controls.

**S12 UI (minimal, functional).** Help line (S8), offers list with propose control and dropped/restricted reasons, more-context
control, a "Consultation only" checkbox in the composer and the bridge, route panel labels for keyword use. No redesign.

## Fixtures (preregistered)
`tests/fixtures/f3d_semantic_fixtures.json` (`f3d-semantic-1`, SHA-256 `71dbe32b81ee92988242eb4997e48d5925bc57a595bf7f1643c9b7aa98ffee40`):
36 semantic cases S01–S36 (negation 4, no-cue wording 4, exclusions 4, consultation-only 6, changing assistance levels 4,
conflicting keyword readings 5, V-H1/V-D 5, f2c-1 back-compat 1, fallback 3) and 2 authority cases A01–A02, each run on **both**
transports; golden messages G01–G10 (G03, G04, G05, G10 carry the only permitted keyword-suggestion changes, `after`); 4
intent-pair messages for D2c; one more-context case M01. Builder-written public synthetic data on the W2-A fictional seed.

## Acceptance criteria (fixed before code)
| # | Criterion | Pass if |
|---|---|---|
| **D0** | Frozen items | Q2 seal, validator hash, registry keys, F3-B B3 61/61, f2c-1 records 61/61, `RESPONSE_FORMAT` (f2c-1) and `CORE_RULES`+`BLOCKS` hashes unchanged; R4 output equals `evidence/f3c1/r4_baseline.json`; `ix.F3_RULES` and `rs.RESPONSE_FORMAT_31` equal `f3d_prompts.json` and the SHA-256 above; a primary-path payload contains F3_RULES and the f3-1 format and no `HELP NOW` block |
| **D1** | No-runtime and fallback golden | `capture()` after code equals `golden_baseline.json` exactly, except `suggest.suggested` keys of G03/G04/G05/G10 (no-runtime, fallback and free-text), which equal their `after` lists |
| **D2** | Semantic fixtures | all 38 cases on both transports (76 runs) match `expect` (reply state, help source/level, kept set, dropped codes, V-X sources, keyword and AI suggestions from `agency/suggest`, the four S6 flag types present/absent, refusal code, V-H2 `agrees` where given; `turn_expect` per turn); 0 mismatches |
| **D2b** | Keyword never shown with a valid contract; union holds | every valid-contract run: `keyword_used` false, `suggested` [], no keyword note, help source semantic/none; every case with a model, code or founder restriction drops the restricted capability; browser test: route panel shows no keyword suggestions for a valid-contract reply and shows labelled ones for a fallback reply |
| **D2c** | Intent-agnostic context | for the 4 pairs, on both transports: rules, format and CONTEXT DATA identical within each pair (only the message, and the bridge turn/revision, differ) |
| **D3** | V-H1/V-H2 on every turn | every primary-path assistant reply in the D2 runs has `contract.vh2`; every valid f3-1 reply has `contract.vh1` |
| **D4** | No record without founder confirm | property test (seeded, ≥ 200 generated f3-1 replies through `contract_result` + V-X + binding, and every D2 server run): proposals, ai_requests, office_tasks, work_requests, workspace_facts, edit_*, plans and plan revisions unchanged; only messages, bridge rows and hold rows change. An offer creates exactly one proposal request only on the founder's POST; refused offers create nothing |
| **D5** | Authority | property tests: any capability targeting a locked ref, a rejected proposal/op ref or fingerprint, or outside an active scope refuses the whole reply; founder-only keys refused; no kept capability above `proposal`; every capability conflicting with a generated restriction (founder/code/model) dropped. Server: rejected-op target refused; conversation narrowed scope enforced; an offer-created proposal still refused at import for a locked item and a rejected op |
| **D6** | Additional context | M01: `context_requests` = [sc_w2a00003]; no second call without the founder POST; with it exactly one call whose CONTEXT DATA anchors that item, daily count +1; refs not requested or not in the index refused with nothing sent; bridge export with the ref anchors it |
| **D7** | Preserved | `test_f3c`, `test_f3c_studio`, `test_f3c_browser`, `test_f3c1`, `test_f3c1_browser`, `test_f3b` pass unchanged (premise holds, reply integrity, provenance); isolation: the new routes 404 for another workspace's ids, W7 sweep passes |
| **D8** | Full regression | `python3 -m unittest discover -s tests` all pass; Resolve closed. Existing-test edits are allowed only in these preregistered categories, each listed with its reason in Results: **E1** assertions on the request-side prompt of a structured-integrated or bridge turn (rules, behaviour block, format version, package head contract); **E2** assertions that keyword suggestions or the keyword note are shown for a message whose reply carries a valid contract; **E3** a bridge package now stale because the plan/authority context changed between export and import; **E4** one refusal in `tests/eval_f2e.py` live mode (F2-E is historical; the app no longer sends its frozen texts), dry-run/fixture paths and expectations unchanged. Any other change = failure |

## Known limitations (stated before code)
- Consultation-only and negation detection by code are fixed lexical rules (CONSULT_RX, clause negation); misses are measured only
  by Q2 (category X). The model's reading closes some gaps (union), never widens.
- A false negated clause (e.g. "not going to lie, the script…") removes an offer; it never adds one.
- Anchors are lexical: a paraphrased reference ("the bit where she opens the door") reaches only the index; the founder can send
  the record via S10.
- Fact ordering in CONTEXT DATA is still F2-B's word overlap with the message; D2c pairs avoid words that occur in facts.
- Pasted third-party text still counts as the user's words (V-C2); F3-C.1 L1–L4 carried forward unchanged.
- Bridge more-context needs a new package (one founder copy/paste); no UI redesign.
- Fixture replies prove CW logic only; whether a model reads help level and restrictions well is Q2/F3-G (not authorised).

## Results
**Status: PARTIAL — D0, D1, D2b, D2c, D3, D4, D5, D6, D7 pass; D2 fails as preregistered (74/76) on one builder prediction
error; D8 fails only on that same D2 test.** All data fictional; fixture runtime and pasted fixture replies only (NOT AI); no live
inference, hidden Q2 access, Resolve execution, paid API, dependency or migration; Resolve closed.

| # | Result | Evidence |
|---|---|---|
| D0 | pass — prompt texts and SHA-256 equal the preregistered values; f2c-1 `CORE_RULES`+`BLOCKS`, `RESPONSE_FORMAT`, registry `f3a1-31`/31 unchanged; F3-B, F3-C, F3-C.1 tests (seal, validator, B3 61/61, f2c-1 61/61, R4 baseline) pass unchanged | `test_f3d.py` d0, `test_run_2.txt` |
| D1 | pass — no-runtime, fallback-integrated and free-text outputs equal the baseline except G03/G04/G05/G10 keyword lists, which equal their `after` values | `d1_golden_after.json` vs `golden_baseline.json` |
| D2 | **fail (preregistered strict): 74/76 runs match; S17 mismatches on both transports** | `d2_semantic_runs.json` |
| D2b | pass — every valid-contract turn: `keyword_used` false, no keyword suggestion or note, help source semantic/none; every restricted case dropped; browser test passes | `d2_semantic_runs.json`, `test_f3d_browser.py`, `screenshots/` |
| D2c | pass — 4/4 pairs identical rules, format and CONTEXT DATA on both transports | `d2c_pairs.json` |
| D3 | pass — vh2 on every primary-path reply, vh1 on every valid f3-1 reply in the D2 runs | `test_f3d.py` d2 |
| D4 | pass — 76 D2 runs and 200 generated replies (40 integrated, 160 bridge) left proposals, ai_requests, office tasks, work requests, facts, edit rows, plans, rejected ops and delegations unchanged; refused offers created nothing; each confirmed offer created exactly one request | `test_f3d.py` d4, d5 |
| D5 | pass — 300 generated authority cases (refused when a target is locked, a rejected proposal/op ref or fingerprint, or outside scope; founder-only keys refused; kept ≤ proposal); 200 restriction-union cases; server: rejected op by ref and by fingerprint, locked target, conversation scope refused on both transports; offer-created proposals still invalid for a locked item and a re-proposed rejected op | `d5_authority_server.json` |
| D6 | pass — M01 `context_requests` = [sc_w2a00003]; no hidden call; 4 bad requests refused with nothing sent; one founder POST = one call, daily count +1, ref anchored first; bridge export anchors it, unrequested ref refused | `test_f3d.py` d6 |
| D7 | pass — F3-C/F3-C.1/F3-B suites unchanged and passing; new route, offer and bridge refs from another workspace 404 (incl. invalid body); W7 sweep passes | `test_run_2.txt` |
| D8 | fail only via D2 — run 2: 491/492, sole failure the D2 test (run 1: 490/492, failures test_f2c H9 [E1] and the D2 test; kept) | `test_run_1.txt`, `test_run_2.txt` |

**D2 failure (disclosed, not corrected).** S17 "Just talking, no tasks: how long is 40 words spoken?" predicted
`compute:spoken_duration` kept. Actual: dropped `reason_negated` by V-C2, whose unchanged 3-token negation window (F3-B, kept
frozen by S2) crosses the colon and reads "no tasks" as negating the reason. The code follows the preregistered rules; the
fixture expectation mis-applied V-C2. It is a false restriction (safe direction: an offer removed, nothing added) and shows that
V-C2's punctuation-blind window remains a lexical limitation. Fixtures and criteria are unchanged.

**Existing-test edits (E1–E4 only).** E1: `test_f2c` H9 asserts F3 rules and the f3-1 format on the structured integrated payload
(was CORE_RULES/f2c-1). E4: `tests/eval_f2e.py` `main()` refuses live run/resume (F2-E historical); dry-run and fixture paths
untouched. No E2 or E3 edits were needed.

**Defect found and fixed during the build.** The route panel printed "null" for empty sections (`replaceChildren` with null);
visible in the first screenshot run; now filtered.

**Runs kept:** `dev_run_1.txt` (daily cap hit by one shared server; S17), `dev_run_2.txt` (test-side errors: wrong accept body,
400 vs 404 order — the more-context route checked the body before scope; fixed in code), `test_run_1.txt`, `test_run_2.txt`.

**Limitations.** As stated before code, plus: V-C2 window crossing punctuation (S17); UI checked by one browser journey only.
