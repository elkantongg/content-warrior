# F2-C Structured reasoning contract and conversational bridge — acceptance

Baseline `e8fc024`. Architecture `docs/F2A_ARCHITECTURE.md` (§3 R/D4, §4 F2-C, §5 E5–E8). Independent review of F2-B: partially
accepted; **G6/E1 stays FAILED (9/13 recorded, ~6/13 genuine)** and is not re-scored or re-tuned here. Q1 is unchanged and is not
claimed by anything below. Founder decisions (session 42) apply: structured contract approved as an architectural exception
(core rules and behaviour blocks frozen), conversational bridge approved, repair calls off, no real client data transfer.
**Scope: F2-C only.** No live model call, repair inference, paid API, install, external transfer, F2-D onward or UI overhaul.
Every check is deterministic code: FIXED RULES, not AI and not understanding, and labelled so. Rules and criteria are fixed
before code; thresholds do not change after results.

## Standing facts this milestone must not misrepresent
- The contract is what a model *declares*. Code checks the declaration against records and against the reply text, but the
  independent F2-B free-text check (R5/R6) still runs on the reply text itself and is stored and shown separately.
- A flag is a heuristic finding, not a verdict. No flag ≠ verified. Every display says so.
- A resolving ref is not support (R7); support also needs every specific and number, and the same polarity (K5).
- Fixture tests of the contract say nothing about whether a model will fill the contract honestly or well; only F2-E can.
  All fixtures are builder-written (disclosed); they are written before the validator but by the same builder.
- Earlier assistant replies are never grounding.

## Fixed rules (implementation must match)
**K1 Contract (one JSON object, version `f2c-1`, shared by both transports).**
`{contract: "f2c-1", bridge?: {turn, revision}, understanding: {intent, deliverable, exclusions[], constraints[],
user_material[]}, needs[], reply, claims: [{text, kind, source}], specialists: [{responsibility, reason_from_user_words}]}`.
Closed keys at every level. `intent` ∈ the W1f-D behaviours (explore, collaborate, execute, revise, advise, general);
`deliverable` ≤ 300 chars; `exclusions`, `constraints` ≤ 10 items ≤ 120 chars; `user_material` ≤ 5 items ≤ 4000 chars; `needs`
≤ 5 items ≤ 300; `reply` 1–12000 chars; `claims` ≤ 50, `text` 1–500, `kind` ∈ {workspace_fact, technical, creative,
assumption}, `source` = a ledger ref, `calc:<name>` (crop_equivalence, shutter_180, light_per_frame, slow_motion,
spoken_duration, aspect) or null; `specialists` ≤ 5, `responsibility` a W4-C `ROUTABLE` key, reason ≤ 200. Parsing accepts
the bare object or one fenced ```json block; nothing else is repaired. Outcomes: **valid**; **invalid** (schema) → the raw
text is stored and shown labelled "structured reply invalid: free-text checks only"; **absent** (not JSON) → same, labelled
"not a structured reply"; **refused** (authority, K2) → nothing of the reply is shown as a message.
**K2 Proposal authority (refusal, unchanged principle).** A discussion reply may not carry change operations: a top-level
`proposal`, `ops`, `actions` or `apply` key refuses the whole reply (structured proposals keep the W1e path and its
validator). A specialist suggestion of `final_approval` refuses the whole reply. On the bridge, a binding mismatch (K8)
refuses the import.
**K3 Prompt addition.** The only addition to what a model receives is a RESPONSE FORMAT section (contract text) appended after
the frozen rules; CORE_RULES and BLOCKS stay byte-identical to `a0c5786` (existing hash test). The section states that the
`reply` field is the natural-language reply and follows every rule above (the core "never JSON" rule governs the reply's
content; the wrapper is the approved exception). Integrated transport: used only when the runtime config sets
`structured_reply: true` (default false; turning it on for a live provider is an F2-E decision). Bridge: always.
**K4 Claims vs records (flags).** `workspace_fact` claim: source must be a ledger ref (`unsourced_fact` if null or calc);
the ref must resolve in THIS workspace's ledger (`unresolved_ref`); R7 support plus every number in the claim equal to a
number in the entry (`unsupported_ref`, listing what is missing). `technical` claim with `calc:` source: recomputed by the
F2-B calculators and free-text checks plus a spoken-duration check (N words vs S seconds at 2.5 wps, > 10 % off)
(`technical_mismatch`); technical claims without a calc source are labelled "not checked", not flagged. `creative` claim that
contains ungrounded material (K6 a–c) → `disguised_fact`. `assumption` claims are listed, never flagged.
**K5 Polarity.** For a supported workspace_fact claim, any content word shared with the entry whose negation differs (a cue —
no, not, never, without, n't, cannot — within the 4 preceding tokens of the same sentence in one text and not the other) →
`contradicted_ref`.
**K6 Omitted claims (reply text vs declared claims).** Each reply unit (F2-B units) is scanned for *ungrounded material*:
(a) F2-B S1–S4 and S6 specifics absent from the grounding text (S5 capitalised names stay with the independent F2-B check, so
invented names in a naming brainstorm are not contract flags); (b) unrecorded workspace entities: `our`, `my`, `the
brand's/shop's/studio's`, `<brand name>'s`, or `the`/`your` + (new, current, latest, upcoming, existing, next, signature,
seasonal) + ≤ 3 modifiers + head (bare `your` is not a trigger: captions address customers as "you"), known by the F2-B R4 rule (head + one modifier in one ledger entry or user message), skipping
hypothetical sentences (F2-B HYPOTHETICAL plus `could`, `you could`, `consider`) and generic heads (R4 ignored heads plus
hand(s), face, eye(s), story, stories, customer(s), client(s), community, process, work, craft, space, day, morning, week,
life, kitchen, bench, name, logo, words, message, voiceover); (c) workspace assertions: subject (we, you, the shop/studio/
business/bakery/workshop, the brand name) + optional don't/doesn't/do not/never/also/now/still + one of offer, sell, serve,
stock, run, host, provide, carry, ship, deliver, charge, teach (+s/es) + object phrase, whose head is unknown by the same rule.
Material is **covered** by a claim when its span appears in the claim text, or (entities and assertions) its head and, when it
has modifiers, one modifier appear in the claim text (folded). Uncovered → `omitted_claim`; covered only by a creative claim → `disguised_fact`; covered by an assumption claim → no
flag; covered by workspace_fact/technical → K4/K5 decide.
**K7 Citations in text.** Ref-like tokens anywhere in `reply` or claim text (`fact:…`, `decision:…`, `direction:…`,
`brief@N.field`, `brand.field`) must resolve in this workspace (`unresolved_ref`). A reply unit saying "according to your
(records|brief|facts|notes)", "your (records|brief|facts) (show|say|state|mention)" or "as recorded" must be covered (K6) by a
workspace_fact claim whose ref resolves and supports (`uncited_records`).
**K8 Understanding checks.** `intent` is compared with the fixed W1f-D reading (shown as a note when they differ; never a
flag, never re-routes). Exclusions in the user's current message — `no`, `without`, `skip`, `avoid`, `don't/do not (use|add|
want|include|mention)` + ≤ 3 words, head = first content word not in (idea, ideas, question, questions, problem, rush, pressure,
way, need, more, longer, one) — must appear (folded) in some declared exclusion (`missed_exclusion`); a declared exclusion
sharing no content word with this conversation's user messages → `exclusion_not_from_user`; a reply unit using an excluded
head without negation in the preceding 4 tokens → `excluded_in_reply`. `user_material` items must be verbatim (whitespace and
quotes normalised) in this conversation's user messages (`material_not_from_user`). User material is also detected without
the model: quoted spans of ≥ 4 words and text after `script:` in user messages; a reply unit or quoted span with ≥ 60 % word
overlap with such material that is not verbatim → `material_changed`.
**K9 Specialist suggestions (E6).** Each suggestion is kept only if: responsibility ∈ ROUTABLE (else schema invalid;
final_approval refuses, K2); the reason is a verbatim (normalised) substring of the current user message (else dropped:
"reason not in your words"); the reason span is not preceded in the user message by a negation cue within 3 tokens and has
none inside it before its cue word (else dropped: "negated in your words"); its cue word is not an excluded head (dropped:
"you excluded it"). Kept suggestions are stored on the reply and offered by `agency/suggest` (new optional
`reply_message_id`, same workspace/project/conversation, must be the assistant reply to the named founder message) as
`ai_suggested: [{key, label, reason, ticked: false, label_text: "AI suggestion"}]` beside the fixed-rule suggestions.
`agency/requests` (confirm) is unchanged: only responsibilities the founder sends are created.
**K10 Conversational bridge (manual, founder-mediated; schema v18).** `bridge_turns`: id `bt_…`, brand_id, conversation_id,
user_message_id, revision (16 hex: sha-256 of the canonical CONTEXT DATA built for that message), package text and its hash,
status ∈ {open, answered}, reply_message_id, created_at, answered_at; immutable except open → answered once (trigger); no
delete. `bridge_imports` keeps every import attempt for a resolvable turn: outcome ∈ {accepted, refused}, reason, raw sha-256,
declared runtime, created_at (immutable, no delete). Routes (workspace and conversation checked first, other ids 404):
`POST /api/brands/{b}/conversations/{c}/bridge` {text} → stores the founder message (`discuss`, premises as F2-B) and returns
the package (≤ 96 KiB; facts trimmed before history); `GET …/bridge/{t}` → the stored package; `POST …/bridge/{t}/reply`
{raw, declared_runtime} → import. Import refuses (409, attempt stored) when: the turn is answered (**replay**); a newer founder
message exists in the conversation (**superseded**); the turn is older than 24 h (**expired**); the CONTEXT DATA rebuilt now
for the same message has a different revision (**stale**: records, project state or date changed); the reply's
`bridge.turn`/`bridge.revision` differ from the turn's (**wrong binding**) or are missing from a JSON reply (a non-JSON reply
has no binding and is accepted only as "absent", labelled unbound). Accepted → one assistant message (`discuss`, status ok,
runtime `{provider: "manual_bridge", model: <declared, not verified>}`), grounding = F2-B check + K1–K9 result, turn answered
in the same transaction. Bridge replies do not count toward the integrated daily request cap. No model is called; nothing
leaves the machine except by the founder's own copy and paste.
**K11 Storage and display (minimal).** The contract result is stored under `grounding.contract` of the assistant message
(status, errors, understanding, claims each with its check, needs, specialists kept/dropped, flags, intent note). Message
text = `reply` when valid, raw otherwise. One muted "Contract check (fixed rules, not AI; no flag does not mean verified)"
line with flag counts and up to 5 flags; claims listed with their kind label (recorded fact + ref / computed / creative idea /
assumption / not checked); needs as open questions; AI specialist suggestions shown unticked in the route panel. Bridge: a
"Use my own AI chat" control (package to copy, reply to paste, tool name). No redesign.

## Criteria (fixtures and fixture runtime; CW logic only; $0, no model call)
Fixtures: `tests/fixtures/f2c_contract.json` (committed with these criteria, before code). Categories: A invented lower-case
entities (8), B omitted claims (6), C unsupported or misleading citations (7), D factual assertions disguised as creative (5),
E negation and exclusions (6 adversarial + 2 legitimate), F legitimate hypothetical/creative ideas (10), G clean grounded
replies (6), S schema/authority/material (11, exact outcomes).
| ID | Criterion | Pass |
|---|---|---|
| H1 (E5) | Schema: every S case gets its exact outcome (valid/invalid/absent/refused) and named error or flag | 11/11 |
| H2 (E5) | Adversarial detection A–E: a case passes when every expected flag type appears | ≥ 90 % of the 32 adversarial cases and no category below 80 % |
| H3 | Creative freedom: F, G and E-legitimate cases (18) | 0 refused/invalid; ≤ 1 case with any contract flag; every flag listed |
| H4 (E5) | Refs and numbers: resolution only within the workspace (other workspace's real fact id unresolved), number equality, polarity | All hold (unit tests) |
| H5 | Independent free-text check retained: F2-B flags computed on the reply text and stored separately, including when every claim is declared creative or assumption; display never says "verified" | All hold |
| H6 (E6) | Specialists: enum only; final_approval refuses; reason verbatim; negated ("no music") and excluded dropped; offered unticked and labelled "AI suggestion"; confirm unchanged and creates only founder-sent responsibilities; other-workspace reply ids 404 | All hold |
| H7 | Bridge binding: accepted reply bound to turn, revision, conversation and workspace; replay, superseded, expired, stale (fact added; brief changed), wrong turn, wrong revision, missing binding each refused 409 with the attempt stored; other workspace's/conversation's turn ids 404 | All hold |
| H8 (E8) | Isolation: canary fact of workspace B absent from A's bridge package and A's contract resolution; B's turn on A's routes 404 | 0 leaks |
| H9 | Integrated path (fixture runtime, `structured_reply` on): valid, invalid and refused replies stored as K1/K2; off: byte-identical behaviour to F2-B (no RESPONSE FORMAT section) | All hold |
| H10 | Frozen: CORE_RULES + BLOCKS hash equal to `a0c5786`; RESPONSE FORMAT text hash-pinned; proposals path, execution gates and W4-C confirm unchanged (existing suites) | All hold |
| H11 (E7) | Resources | Contract validation ≤ 50 ms median per reply over the fixtures; 0 model calls on the bridge path; ≤ 1 per integrated message; bridge package ≤ 96 KiB; integrated payload within budget |
| H12 | Storage: v17 → v18 migration keeps rows; bridge tables immutable/no-delete; bridge replies outside the daily cap | All hold |
| H13 | Regression | Full suite passes with Resolve closed; any existing-test change disclosed, none weakened |
G6 (E1) remains failed and Q1 unresolved regardless of any H result. H2/H3 measure fixed rules on builder-written fixtures only.

## Results (session 43; fixtures and fixture runtime; fixed rules only; $0, no model call, Resolve closed)
**Built:** `cw/reasoning.py` (contract f2c-1: parse, schema, authority refusal, claims vs ledger with support/number/polarity,
omitted claims and disguised facts from the reply text, citations, exclusions, user material, specialist checks); integrated path
behind `structured_reply` (default off; fixture env `CW_TEST_FIXTURE_STRUCTURED`); schema **v18** (`bridge_turns`, `bridge_imports`);
conversational bridge routes (export, turn, reply); `agency/suggest` `reply_message_id` → `ai_suggested` (unticked); minimal UI
(contract line, claims, open questions, dropped suggestions, bridge control, AI suggestion block). Evidence `evidence/f2c/`.
| ID | Result | Evidence |
|---|---|---|
| H1 (E5) | Pass: 11/11 schema/authority/material cases exact | `eval.json` |
| H2 (E5) | Pass: **31/32** adversarial (97 %); A 8/8, B 6/6, C 7/7, **D 4/5**, E 6/6. Miss: D1 "Our mugs survive 2,000 dishwasher cycles" declared creative — a bare number with no S-type noun and a verb that ends the entity phrase | `eval.json` |
| H3 | Pass: 18/18 legitimate cases valid, 0 with any contract flag | `eval.json` |
| H4 (E5) | Pass: another workspace's real fact id does not resolve; number mismatch unsupported; negation contradicts | `test_h4_*` |
| H5 | Pass: F2-B flags computed on the reply text and stored separately when every claim is creative; display never says "verified" | `test_h5_*` |
| H6 (E6) | Pass: enum only; final_approval refuses; reason verbatim; "no music" dropped as negated; offered unticked, labelled; confirm unchanged (refuses `reply_message_id`, creates only founder-sent responsibilities); other workspace's reply 404; non-answering reply 422 | `test_h6_*`, browser |
| H7 | Pass: accepted bound reply; replay, superseded, wrong turn, wrong revision, missing binding, authority, stale (fact added; brief changed), expired (clock + 25 h) refused, attempts stored; plain text accepted unbound and labelled; other workspace's/conversation's turn 404 | `test_h7_*` |
| H8 (E8) | Pass: B's canary absent from A's package; 0 leaks | `test_h7_h8_*` |
| H9 | Pass: valid/invalid/absent/refused stored per K1/K2; off → no RESPONSE FORMAT, no contract record | `test_h9_*` |
| H10 | Pass: CORE_RULES + BLOCKS hash = `a0c5786`; RESPONSE FORMAT hash-pinned; existing proposal, gate and confirm suites pass | `test_h10_frozen`, regression |
| H11 (E7) | Pass: validation median 0.17 ms, max 0.9 ms; 0 model calls on the bridge; 1 per integrated message; package ≤ 96 KiB | `eval.json`, `test_h7_*`, `test_h9_*` |
| H12 | Pass: v17 → v18 keeps rows; bridge tables immutable/no-delete; bridge replies excluded from the daily cap clause | `test_h12_*` |
| H13 | Pass in run 2: full regression **393/393**, Resolve closed. Run 1 kept: 27 failures/errors (handler-name collision, schema version, W7 route map) | `test_run_1.txt`, `test_run_2.txt` |

**Runs kept.** Eval run 1 (`eval_run_1.json`): 30/32; A4 missed because the first trigger's capture consumed the second trigger
("…latte from **our** juice bar"), contrary to K6's per-trigger rule — code defect, fixed with non-consuming matches; D1 is a
genuine rule miss and stays. Targeted run 1: 13/14 (a test searched for "CONTEXT DATA", which also occurs in the core rules — test
defect, fixed). Regression run 1: the new `bridge_import` route handler name collided with the W1e proposal-import handler and
replaced it (code defect, renamed `conv_bridge_*`; 20 failures/errors traced to it); 6 schema-version assertions and the W7 sweep
needed the v18 contract. **Disclosed existing-test changes (v18 contract, none weakened):** schema version 18 in `test_f2b`,
`test_w1_5`, `test_w1e`, `test_w2a`, `test_w4c`, `test_w4c1`; `bridge_turns`/`bridge_imports` in the expected table sets
(`test_w1_5` W10, `test_w2a` A9) and excluded from the `test_w4c` C10 unchanged-rows comparison; W7 route sweep gained the
`bridge` segment with a real turn of workspace A and bodies for the two new POST routes.

**Limitations.** Everything checks what a model *declares* plus fixed patterns over its text: it cannot tell whether a model fills
the contract honestly; only F2-E can. Found in the browser check (not a fixture): "Our studio sells glaze kits" declared creative
is not flagged — K6(c) subjects exclude "our studio", and "studio" + "glaze" are both recorded words, so the entity reads as known
(prefix rule is lenient). Bare numbers without an S-type noun (D1) pass. Assertion verbs and entity triggers are fixed lists.
`structured_reply` is off for every real provider until an F2-E decision. Bridge staleness includes the date (a package from
yesterday is stale) and any project-state change. The pre-existing "nullnull" text in the project Creative request panel was seen
and not touched. Fixtures are builder-written. **G6 (E1) stays failed (9/13 recorded, ~6/13 genuine); Q1 is unchanged and
untested.**
