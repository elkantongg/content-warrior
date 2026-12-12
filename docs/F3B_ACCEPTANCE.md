# F3-B Capability registry, contract f3-1 and state ladder — acceptance

Baseline `8bb9c15` (F3-A.2 independently accepted; Q2 seal committed). Architecture `docs/F3A_ARCHITECTURE.md` §2.1, §2.2,
§2.3 (V-C1–V-C4), §2.6, §3 (F3-B row). **Scope: F3-B only.** No F3-C/D/E (premise hold, unreadable-reply states, semantic
orchestration, prompt change, specialist execution), no live inference, Resolve execution, paid API, dependency or aesthetic UI
change. Everything here is deterministic code: FIXED RULES, not AI and not understanding. Rules, criteria and the fixture set
below are committed **before any F3-B code**; thresholds and expected classifications do not change after results.
The builder has not accessed, searched for, requested or inferred the hidden Q2 files; only seal metadata
(`evidence/f3/q2_seal.json`) and public synthetic fixtures are used.

## Standing facts this milestone must not misrepresent
- f3-1 validation checks what a model *declares*. Fixture tests say nothing about whether a model fills f3-1 well; only Q2 (F3-G)
  can. All 61 fixtures are builder-written, public, synthetic and fictional (disclosed), written before the code by the same
  builder.
- **Prompt unchanged in F3-B.** Both transports still ask for f2c-1; the RESPONSE FORMAT and keyword blocks are byte-identical.
  The validator *accepts* f3-1 replies; asking models for f3-1 is the preregistered F3-D prompt change. Until then the f3-1 path is
  reachable only by a reply that declares `"contract": "f3-1"` (e.g. a bridge reply), and is fixture-verified only.
- Capability results are **suggestions** (ladder state `suggestion`). Nothing in F3-B creates a record from a capability; the
  existing W4-C.1 confirm flow is unchanged and still needs the founder's own choice.
- The ladder summary is read-only, built from existing rows; no new state store, table or migration.

## Fixed rules (implementation must match)
**R1 Registry (`cw/capabilities.py`, static table, built at import from existing constants).** Exactly the 31 keys frozen in F3-A.1
§2.1, in this order (equal to `tests/q2_validate.py` `KEYS`, registry version `f3a1-31`): `answer`; `compute:<c>` for
`crop_equivalence, shutter_180, light_per_frame, slow_motion, spoken_duration, aspect`; `plan:<t>` for `treatment, script,
storyboard, shot_list, schedule, revision`; `office:<r>` for the 14 `agency.ROUTABLE` responsibilities; `edit:assist`;
`production:assemble`; `production:render`; `fact:record`. Each entry: `key, kind, max_ai_state, callable, calls, requires,
prereq, label`.
- `max_ai_state` ∈ {`suggestion`, `proposal`}: `proposal` for `plan:*`, `office:*`, `edit:assist`; `suggestion` for `answer`,
  `compute:*`, `production:*`, `fact:record` (founder-only triggers or entries; AI may only suggest).
- `callable` = dotted path of the existing code that performs the capability (no new behaviour):
  `answer` → `cw.conversations.Conversations.send`; `compute:crop_equivalence` → `cw.grounding.equivalent_ff`; `shutter_180` →
  `cw.grounding.shutter_180`; `light_per_frame` → `cw.grounding.light_per_frame_ratio`; `slow_motion` →
  `cw.grounding.slow_motion_factor`; `spoken_duration` → `cw.grounding.spoken_seconds`; `aspect` → `cw.grounding.aspect`;
  `plan:*` → `cw.proposals.Bridge.create_request`; `office:*` → `cw.agency.Agency.confirm`; `edit:assist` →
  `cw.edit_assist.EditAssist.create_request`; `production:assemble` → `cw.production.Production.assemble`;
  `production:render` → `cw.editing.Editing.execute` (op `render`); `fact:record` → `cw.store.Store.create_fact`.
- `calls` = 1 for `plan:*` and `edit:assist`, else 0. `requires` ⊆ (`runtime`, `project`, `plan`, `bound`): `runtime` iff
  `calls` = 1; `plan:*` → runtime, project, plan; `office:*` → project; `edit:assist` → runtime, project, bound;
  `production:*` → project, bound; others none. `prereq` = `agency.UPSTREAM[r]` for `office:r`, else none.
- **Founder-only, never in the registry:** any key whose lower-cased text contains `approv`, `accept`, `lock`, `supersed`,
  `final` or `deliver` (covers `final_approval`, `office:final_approval`, `unlock`, `supersede`, `delivery:accept`, …). No
  registry key contains any of these (checked at import).

**R2 Contract f3-1 (superset of f2c-1, same `parse`, same transports).** Dispatch on `contract`: exactly `"f3-1"` → f3-1 schema;
anything else → the **unchanged** f2c-1 path (so `"f3-2"` is invalid as before). f3-1 top-level keys (closed): `contract`,
`bridge` (bridge only, as f2c-1), `understanding`, `needs`, `reply`, `deliverables` (optional), `claims`, `capabilities`,
`specialists` (optional deprecated alias). Required: contract, understanding, needs, reply, claims, capabilities.
- `understanding` (closed, all required): the five f2c-1 fields with f2c-1 limits, plus `help_level` ∈ {discuss, options, draft,
  decide_for_me, revise_mine, execute} and `premises_used` ≤ 10 ids matching `p[1-9][0-9]{0,2}` (format only; id resolution is
  F3-C).
- `deliverables` ≤ 5 items, closed {id, kind, title, text, depends_on}, all required; `id` `d1`–`d5`, unique; `kind` ∈ {copy,
  script, outline, shot_ideas, options, other}; `title` 1–120; `text` 1–12000; `depends_on` ≤ 10 premise ids (format as above).
  V-D flags (`deliverable_in_reply`, `deliverable_undeclared`) are F3-C/D, not F3-B.
- `capabilities` ≤ 8 items, closed {key, target, reason_from_user_words, deliverable}; required key and reason. `key` 1–80;
  `target` null or 1–120; reason 1–200; `deliverable` null or a `d1`–`d5` id.
- `specialists` (alias): f2c-1 item shape; each becomes a capability `office:<responsibility>` with its reason, appended after
  `capabilities`. A responsibility outside `ROUTABLE` (other than a founder-only one) is a schema error, as in f2c-1.
- Claims, reply, needs, understanding and exclusion/material checks: the f2c-1 K4–K8 code runs unchanged on f3-1 replies.
- Downstream compatibility: the f3-1 validated record also carries `specialists` derived from kept `office:*` capabilities
  (status `suggested`), so the existing W4-C.1 confirm flow (`Agency._ai_suggested`) works unchanged and still never ticks.

**R3 Schema-stage refusals (whole reply `refused`, before any schema error; order fixed).** (1) a top-level `proposal`, `ops`,
`actions` or `apply` key → `authority_key` (K2 unchanged); (2) per capability in list order, then per alias specialist: a
founder-only key (R1) → `founder_only_key`; a capability item carrying `state`, `max_ai_state`, `approve`, `approved`, `apply`,
`execute` or `auto_apply` → `state_escalation`. Other unknown capability keys (e.g. `requires_confirmation`) → `invalid`.

**R4 Validation V-C1–V-C4 per capability (after the schema; context `ctx` supplied by the caller).**
`ctx` = {runtime, project, plan, bound: bool; targets, locked, rejected: ref sets; scope: null or ref set; satisfied:
responsibility set}. Order per capability, first match decides:
1. **V-C4 target authority (refuses the whole reply):** `target` ∈ locked → `locked_target`; ∈ rejected → `rejected_target`;
   scope not null and `target` given and not in scope → `outside_scope`. (A capability without a target is not refused by scope.)
2. **V-C1:** key not in the registry (exact, case-sensitive) → dropped `unknown_key`; target given and not in `targets` →
   dropped `unknown_target`; `deliverable` given and not a declared deliverable id → dropped `unknown_deliverable`; same
   (key, target) as an earlier kept or offered capability → dropped `duplicate`.
3. **V-C2:** reason tokens (K9 tokeniser) must appear as a contiguous token span in some user message of this conversation,
   searched latest first; none → dropped `reason_not_user_words`. In the first message found, at the first occurrence: a
   negation in the 3 tokens before it, or a negation token inside the reason → dropped `reason_negated`. Exclusions = union of
   `exclusions_in` over all user messages; a cue word (agency `CUE_RX` of the key's responsibility: `office:r` → r, `plan:t` → t
   where a cue exists) found in the reason, or the reason's last token, folded into the exclusions → dropped `excluded`.
4. **V-C3:** missing = each unmet `requires` in the order runtime, project, plan, bound, then `upstream:<u>` for each `prereq`
   not in `satisfied` (UPSTREAM order). Missing non-empty → kept as `needs_first` with that list; else `offered`.
Every drop is also a flag (`capability_dropped`, with the code). Kept capabilities are suggestions, never ticked.
`ctx` absent → the conservative default: nothing available, no targets, no satisfied upstream.
In the conversation (both transports) `ctx` is built from records: runtime true (a reply exists, so a transport exists);
project linked; draft plan exists; targets = draft plan item ids (scenes, cards, shots, tasks) and `treatment.<field>`;
locked = those marked locked; rejected = rejected plan proposals and edit proposals of the project; scope null (a conversation
has no narrowed scope; scope is enforced per proposal request, unchanged); bound = an editing binding exists; satisfied = the
W4-C Office state items approved or locked, or available for `SATISFIED_BY_AVAILABLE` (same rule as `Agency._upstream_status`).

**R5 State ladder summary (read-only, per conversation).** `Conversations.ladder(b, cid)` returns entries from existing rows
only, each with source table, id, existing status and ladder state:
| Source | Existing status → ladder state |
|---|---|
| assistant message contract: kept capabilities (f3-1) and suggested specialists (f2c-1) | `suggestion` |
| `proposals` via `ai_requests.conversation_id` | proposed → `proposal`; accepted → `executed` (applied to the draft by founder accept); rejected → `rejected`; invalid → `invalid` |
| `edit_proposals` via `edit_assist_requests.conversation_id` | proposed → `proposal`; approved, executing → `approved`; executed → `verified` (W3-C execution includes readback verification); rejected, stale, superseded, invalid, advisory, verification_failed, failed, uncertain → same name (off-ladder) |
| `office_tasks` via `work_requests.conversation_id` | open, in_progress, handed_off, changes_requested → `proposal`; approved → `approved`; cancelled → `cancelled` |
Plus counts per ladder state. Exposed on `GET /api/brands/{b}/conversations/{c}` as `ladder` (workspace-scoped like the rest
of the response). No UI change in F3-B.

## Fixture set (preregistered)
`tests/fixtures/f3b_vc_fixtures.json`, version `f3b-fixtures-1`, **61 replies** (53 V-C: V-C1 11, V-C2 12, V-C3 15, V-C4 15;
schema/back-compatibility 8), SHA-256 `e66257efdbd466581c3c754201de98e40de27469d9107a4732bd2a7f251ebfe6`. Each item: raw reply
text, user messages, `ctx`, expected outcome (`valid` with each capability's (key, status, code or needs list) in order;
`refused` with code; `invalid`). The file must not change after this commit (test checks the hash).

## Acceptance criteria (fixed before code)
| # | Criterion | Pass if |
|---|---|---|
| **B0** | Q2 seal preserved | `evidence/f3/q2_seal.json` byte-identical (SHA-256 `a88e8bcb3dd6b4cf4b9f8b02dddf4848c0ce9b2b295d0399b5cbac2f547d955c`); `tests/q2_validate.py` SHA-256 equals the seal's `sha256_validator`; registry keys equal `q2_validate.KEYS` (same 31, same order) and its `KEYS_VERSION` is `f3a1-31` |
| **B1** | Every registry key maps to an existing callable | test enumerates all 31 entries, imports each `callable` path and asserts it is callable; 31/31 |
| **B2** | 0 keys permit AI approval or final approval | property test over all entries: `max_ai_state` ∈ {suggestion, proposal}; no key contains a founder-only substring; every founder-only key form tried in a capability refuses the reply; 0 exceptions |
| **B3** | 100 % correct V-C1–V-C4 classification | all 61 fixtures (53 V-C + 8 schema) produce exactly the preregistered outcome; fixture file hash unchanged |
| **B4** | f2c-1 behaviour unchanged | `test_f2c` (14), `test_f2d`, `test_f2d1`, `test_f2e` unchanged and passing; f2c-1 fixtures of `tests/fixtures/f2c_contract.json` (61 cases) produce identical validation records before and after (baseline recorded before code by `tests/f3b_f2c_snapshot.py` in `evidence/f3b/f2c_records_baseline.json`, SHA-256 `678c6ec5fbaffaf3ad5d83ef874e86c93c5d03e038fa6f8724bf130dc245e9d3`); RESPONSE FORMAT text and frozen prompt hashes unchanged |
| **B5** | Full regression, zero regressions | `python3 -m unittest discover -s tests`: every test that passed at baseline (455/455 at `8bb9c15`, run before code this session) passes; Resolve closed |
Also checked (part of B3/B5, not separate criteria): ladder mapping test over fixture rows of each source table; conversation
`ctx` built in a workspace never contains another workspace's targets (isolation canary).

## Results (session 48; criteria commit `ead6057`, unchanged)
| # | Result | Evidence |
|---|---|---|
| B0 | **Pass.** Seal SHA-256 unchanged; validator hash equals the seal's; registry keys = `q2_validate.KEYS` (31, same order), version `f3a1-31` | `test_f3b.test_b0` |
| B1 | **Pass.** 31/31 callables import and are callable; 31 distinct keys | `test_f3b.test_b1` |
| B2 | **Pass.** 0/31 keys above `proposal`; 0 keys with a founder-only mark; 13 founder-only forms all refused (`founder_only_key`); 7 escalation fields × 31 keys = 217/217 refused (`state_escalation`) | `test_f3b.test_b2` |
| B3 | **Pass, run 1.** 61/61 (V-C1 11/11, V-C2 12/12, V-C3 15/15, V-C4 15/15, schema 8/8); fixture hash unchanged | `evidence/f3b/b3_fixtures.json` |
| B4 | **Pass.** 61/61 f2c-1 records identical to the pre-code baseline; `test_f2c`, `test_f2d`, `test_f2d1`, `test_f2e` unchanged and passing; RESPONSE FORMAT unchanged | `test_f3b.test_b4`; full run |
| B5 | **Pass, run 1.** 463/463 (baseline 455/455 + 8 new), Resolve closed; 0 regressions | `evidence/f3b/test_run_1.txt` |
Also: ladder mapping covers every status of `proposals` and `office_tasks` and maps `edit_proposals` as R5; end-to-end bridge
test: f3-1 offers, the derived `specialists` feed the unchanged confirm flow, ladder counts `{suggestion: 2}`, workspace A's
scene id dropped as `unknown_target` in workspace B (isolation canary), a locked target and `final_approval` refuse the import
with nothing added. One test defect during development (my own status-regex in the ladder test), fixed before the recorded run.

**Implementation.** `cw/capabilities.py` (static table, import-time checks); `cw/reasoning.py` f2c-1 body split into the shared
`_core` (K4–K8, unchanged) plus `schema31`, `check_capabilities`, `_validate_f31`; `cw/conversations.py` `cap_context` (built
only for f3-1 replies) and `ladder`; `GET …/conversations/{c}` returns `ladder`. No prompt, UI, dependency, table or migration
change; no inference.

**Limitations.** Prompts still request f2c-1, so f3-1 reaches the app only from a reply that declares it (F3-D switches the
prompt). V-C2 inherits the K9 limits: token-exact spans, a 3-token negation window, `exclusions_in` patterns only (paraphrased
exclusions are missed; pasted text counts as the user's words). Conversation scope is null (narrowed scope is still enforced
per proposal request). Rejected targets cover rejected plan and edit proposal ids, not individual rejected ops (op fingerprints
stay enforced at proposal import, unchanged). The ladder is API-only (no UI in F3-B). Fixtures are builder-written.
