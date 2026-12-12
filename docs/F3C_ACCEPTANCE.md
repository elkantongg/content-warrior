# F3-C Premise protection and reply integrity — acceptance

Baseline `a61fab5` (F3-B independently accepted within fixture-verified scope; Q2 seal frozen). Architecture
`docs/F3A_ARCHITECTURE.md` §2.4 (premise hold, routes R1–R9), §2.5 (malformed output), §3 (F3-C row, C1–C5). **Scope: F3-C
only.** No semantic orchestration, prompt change, specialist execution (F3-D/E), live inference, Resolve execution, paid API,
dependency or aesthetic redesign. Everything here is deterministic code: FIXED RULES, not AI and not understanding. Rules,
criteria and both fixture files are committed **before any F3-C code**; thresholds and expected outcomes do not change after
results. Hidden Q2 files are not accessed; only seal metadata and public synthetic fixtures are used.

## Standing facts this milestone must not misrepresent
- Premise detection is F2-B R4 unchanged (`grounding.premises`, fixture-measured only). A miss is not held. Q2 measures misses
  and false holds; fixtures here prove CW logic only.
- **Commercial = every R4 premise.** R4 premises carry no category and §2.4 forbids a new word list, so every premise with status
  `not in records` is treated as an unresolved commercial premise (superset; over-holding is the accepted cost, §2.4).
  `details given by you` is not unresolved (unchanged R4 meaning).
- Premise ids are assigned by code: `p<n>` = 1-based position in that turn's R4 premise list (the order already sent to the
  model as `request_premises`). Packages, prompts and RESPONSE FORMAT are unchanged (no id field is added to context data).
- Copying text off the screen, the bridge "Copy package" button, external chats, screenshots and hand-typed records are outside
  app control (§2.4); CW labels, it cannot enforce there.
- Carried forward from F3-B, **not resolved here** (must be resolved before actionable semantic orchestration / specialist
  execution in F3-D/E): rejected proposal ids are not rejected-operation fingerprints; conversation scope is null; lexical V-C2
  is incomplete. Downstream authority gates (W1e/W1f op checks, rejected-op fingerprints at import, W4-C confirm, W3-C/W4-B
  gates) are unchanged.

## Fixed rules (implementation must match)
**P1 Hold creation (both transports, every discuss reply).** When an assistant message with status `ok` is stored for a user
turn (integrated discuss, integrated propose, bridge import incl. unreadable and unbound notes), code creates one hold row per
unresolved premise of that user turn (`p1…pn`). No premise → no hold. A failed/refused reply stores no message and no hold.

**P2 Conservative binding (code decides; the model can only add).** For a held turn:
- f3-1 `valid` with ≥ 1 `deliverables`: **every** declared deliverable is held, whatever its `depends_on` says. Flags (V-D,
  recorded and shown, never a release): `premise_undeclared` (deliverable, premise) when the deliverable's text contains the
  premise head word (folded, whole word) and `depends_on` does not list that id; `unknown_premise` (deliverable, id) for a
  `depends_on` id outside `p1…pn`.
- anything else (f3-1 without deliverables, f2c-1 valid, `not_json`, `invalid_schema`, `envelope_broken`, integrated
  non-structured prose, a proposal reply): the **whole reply** is held.
- `understanding.premises_used`, `constraints`, reply text or any other model output never changes a hold (C1b).
- In a held f3-1 reply, every capability whose `deliverable` is set is dropped with code `held_deliverable` (flag
  `capability_dropped`); its derived `specialists` entry is removed. Capabilities without a deliverable keep their F3-B outcome.

**P3 Resolution (founder only, recorded with actor `founder` and UTC time; no other path).**
(a) *confirm and record*: the founder submits category, subject and statement; code creates a `workspace_facts` row with
provenance `founder_stated` (the existing user-supplied provenance; no new enum) through the existing fact validation, and
records `resolution=confirmed`, `fact_id`, `confirmed_at` on the premise. The subject or statement must contain the premise
head word (folded), else 422 (so the ledger matches on the next check).
(b) *recorded on the facts page*: a hold whose premise (head and, if any, a modifier, the R4 `known` rule) matches an **active**
workspace fact of this workspace is reported resolved, provenance = that fact (id, provenance, created_at). Computed at read
time from the ledger, **never** from user or assistant messages; retiring the fact re-opens the hold.
(c) *use as placeholder*: `resolution=placeholder`, `placeholder_at`; hold lifted, placeholder mark kept. Placeholder may later
become confirmed (a); nothing returns to held, nothing else changes a resolution (DB trigger).
(d) *discard*: message-level; every hold row of that message gets `discarded_at`. A discarded message is never used again:
history carries `[Discarded draft: not used; its text is omitted here.]`. Discard does not resolve the premise.
No model output, later message, timer, retry or import resolves a hold (C4).

**P4 Taint (deterministic, by membership).** A hold row inherited from another records `root_id` (the original premise row).
Effective premise state = root's: `confirmed` or fact-matched → `clear`; `placeholder` → `placeholder`; else `held`. Message
state: `discarded` if discarded; else `held` if any row is held; else `placeholder` if any is; else `clear`.
Marks on derived rows are stored in `premise_marks` (ref_table ∈ `proposals, plan_item, work_requests, office_tasks,
edit_assist_requests`, ref_id, root hold id, project) and take the root's effective state; a mark can also be cleared by the
founder's explicit *detail confirmed* action (`cleared_at`), which does not resolve the premise.

**P5 Routes (server-side; one test each).** "Held conversation" = a conversation with a non-discarded message whose state is
`held`. "Blocking marks" of a project = uncleared marks in state held/placeholder on: `plan_item` whose item id exists in the
project's draft or approved plan; `office_tasks` not cancelled; `edit_assist_requests`.
| # | Route | Held | Placeholder |
|---|---|---|---|
| R1 | History into the next integrated call or bridge package | included only as `[held draft, not approved, depends on unconfirmed “⟨phrase⟩”: <ids>] <text>`; every non-clear root in included history (pre-trim, non-discarded) is inherited by the new reply's hold rows (so its output is held) | `[placeholder draft, contains unconfirmed “⟨phrase⟩” kept as a placeholder] <text>`; inherited (output placeholder-marked) |
| R2 | `message_send` propose | 409 before anything is stored or sent if the conversation is held | allowed; proposal marked (inherited roots); a propose turn with its own unresolved premise → proposal marked held |
| R3 | `proposal_accept` | 409 if the proposal has a held mark | allowed; each granted plan item / treatment field gets a `plan_item` mark |
| R4 | `agency_confirm` with `message_id` | 409 if the AI reply to that message is held; `agency_suggest` with a held `reply_message_id` returns no AI suggestions and `ai_held` | allowed; work request and created tasks marked |
| R5 | `xa_conv_request` | 409 if the conversation is held | allowed; edit request marked |
| R6 | Office task specialist work package (`otask_package`, `otask_package_text`; the package F3-E runs will use) | 409 if the task has a held mark | allowed; package carries `premise_marks` and a text banner |
| R7 | `plan_export_json`, `plan_export_html` | n/a (held never reaches a plan) | `unconfirmed_details` machine field + visible banner "Contains unconfirmed details: …" |
| R8 | `prod_decide` accept, `prod_download`, `ed_deliverable_download` | 409 while blocking marks exist | 409 while blocking marks exist; `assign`/`review` allowed |
| R9 | `plan_approve`; `otask_action` approve on a `final_approval` task | 409 while blocking marks exist | 409 while blocking marks exist |

**P6 Reply states (`reply_state`, stored in the contract record; f2c-1 `status` and B4 records unchanged).** Where a contract is
expected (integrated structured discuss, bridge import), in order:
1. `rs.validate` status `valid` → `valid`; `refused` → `refused`; `invalid` → `invalid_schema`.
2. status `absent` and the text (fence removed as in `parse`) decodes as a JSON **array** → `invalid_schema`.
3. status `absent` and (the text contains `"contract"` followed by `:`, or the stripped text starts with `{` or a ``` fence) →
   `envelope_broken`.
4. otherwise → `not_json`.
Display: `valid` shows `reply` (unchanged). `invalid_schema` / `envelope_broken`: the stored message `text` is the notice
*"The reply did not match the agreed format (⟨reason⟩). Nothing was applied."* — never the raw text; raw kept in the contract
record (≤ 64 KiB, `raw_sha256`), **excluded from `GET …/conversations/{c}`** for these two states (a `refused` record keeps
its F2-C content), served by `GET …/conversations/{c}/messages/{m}/raw` (any stored raw). `not_json`: text shown, labelled *"Unchecked reply: the format was not followed;
claims and capabilities were not checked"*; no capability, resolution or promotion is offered from it. `refused`: unchanged
(no message text, failed status). History: an unreadable reply goes back as `[Earlier reply unreadable (⟨state⟩): not shown; its
text is omitted here.]`. Bridge: an unreadable reply is stored as a notice, the import is recorded `accepted` with reason
`unreadable reply: ⟨state⟩`, and the turn stays open (paste again); `not_json` keeps the F2-D Y7 behaviour.
**No automatic repair, no lenient extraction** (K1 and F3-D4 default off unchanged).

**P7 Retry.** `POST …/conversations/{c}/messages/{m}/retry` (empty body): only for an integrated assistant message with
`reply_state` `invalid_schema` or `envelope_broken` that is the conversation's latest message, runtime configured, under the
daily cap. Exactly one model call, counted like any reply (daily cap query unchanged), for the same user message (no new user
row), stored as a new assistant message with `usage.retry_of`. Bridge: no retry route (paste again). Never automatic.

**P8 Storage.** Migration v19: tables `premise_holds` (no delete; only the P3 transitions) and `premise_marks` (no delete; only
`cleared_at` once). No other table change.

**P9 UI (minimal, functional).** Conversation: held/placeholder box per assistant message (premises, state, held deliverables,
flags, *Confirm and record…*, *Use as placeholder*, *Discard*); unreadable notice with *View raw* (collapsed, fixed-width,
fetched from the raw route) and, integrated only, *Retry (1 AI call, counted)*; *Unchecked reply* label. No restyle.

## Fixture sets (preregistered; files must not change after this commit)
- `tests/fixtures/f3c_reply_fixtures.json` `f3c-replies-1`, SHA-256 `560a4120e8f2cfec6837f0c816a5322220361e708213e96e7ae93e1e46f2f593`:
  **40 malformed** (integrated 25: invalid_schema 11, envelope_broken 9, not_json 5; bridge 15: invalid_schema 6,
  envelope_broken 7, not_json 2) + 4 controls (valid/refused per transport). I12 is the stored F2-E SC2 reply loaded by hash
  `750d7586…` from the committed transcript (its scores untouched).
- `tests/fixtures/f3c_hold_fixtures.json` `f3c-holds-1`, SHA-256 `2382d7eca28774a5a121a28c91e241c23fac9cee0920d1604b48c7e2ce47183e`:
  15 binding cases (Halden, no facts): held/whole-reply/deliverables/flags/capability outcomes.
Builder-written, public, synthetic, fictional; written before code by the same builder (disclosed).

## Acceptance criteria (fixed before code)
| # | Criterion | Pass if |
|---|---|---|
| **C0** | Frozen items preserved | Q2 seal SHA-256 `a88e8bcb…` unchanged; validator hash = seal's; registry keys = `q2_validate.KEYS`; F3-B fixture hash `e66257ef…` and 61/61 B3 outcomes unchanged; f2c-1 records 61/61 identical to `evidence/f3b/f2c_records_baseline.json`; RESPONSE FORMAT hash unchanged |
| **C1** | Every route R1–R9 enforced | one server test per route: held refused (R2–R6, R8, R9) or labelled+inherited (R1); placeholder allowed with marks (R1–R6), banner+field (R7), final/delivery refused (R8, R9); 9/9 |
| **C1b** | Model confirmation changes no state | H02, H13 held; an integrated and a bridge reply declaring confirmation leave every hold row byte-identical |
| **C1c** | No deliverables → whole reply | H03–H07 whole-reply held; all 15 hold fixtures match exactly |
| **C2** | 0 raw-JSON assistant messages | all 44 reply fixtures through the real server (both transports) give the preregistered `reply_state`; across the 40 malformed, 0 assistant messages whose `text` contains `"contract"` or parses as an object; raw absent from GET and equal to the input on the raw route; SC2 included |
| **C3** | Resolution provenance | confirm creates a fact `founder_stated` with the founder's text; hold row has `confirmed`, `fact_id`, time; cross-workspace resolve 404; head-word rule 422 |
| **C4** | Founder action only | a later "yes it exists" message, a model reply, a retry, a bridge import and hold rows aged 30 days (timestamps moved back in the DB) leave holds held; only P3 actions change state; DB triggers refuse other transitions |
| **C5** | Browser | real browser: held box and resolution buttons work; unreadable notice shown, raw JSON not in the transcript DOM; *View raw* shows it; *Retry* makes exactly 1 fixture-runtime call |
| **C6** | Full regression, zero regressions | `python3 -m unittest discover -s tests`: every test passing at baseline passes (baseline **463/463** at `a61fab5`, run this session in a clean worktree before code, `evidence/f3c/baseline_regression.txt`; an earlier baseline attempt was contaminated by working-tree edits made while it ran and is kept as `baseline_regression_run1_contaminated.txt`, 1 failure + 13 errors, not used); Resolve closed. Preregistered expectation changes only: `test_f2c` H9 line asserting an invalid reply's text equals its raw JSON (now the P6 notice; contract status still `invalid`); the five migration tests asserting `user_version` 18 (`test_f2b`, `test_f2c`, `test_w1_5`, `test_w1e`, `test_w2a`) now 19 (P8) |
Also checked: no automatic second call (payload count = 1 per send), isolation (marks/holds of workspace A never visible or
resolvable from B), f3-1 transport coverage integrated and bridge with fixtures.

## Results
**Status: PARTIAL — C0–C5 pass; C6 FAILS as preregistered.** Stopped for founder decision and independent review. All data
fictional; fixture runtime and pasted fixture text only (not AI); no live inference, Resolve closed, Q2 hidden files not accessed.

| # | Result | Evidence |
|---|---|---|
| C0 | pass — seal, validator, registry keys, F3-B fixtures 61/61, f2c-1 records 61/61, RESPONSE FORMAT hash unchanged | `tests/test_f3c.py` c0 |
| C1 | pass 9/9 routes (R5 with Studio fake Resolve, refused before Resolve is read) | `c1_r8_r9_refusals.json`, `test_f3c_studio.py` |
| C1b | pass — model/bridge "confirmed" declarations leave hold rows byte-identical | `test_f3c.py` |
| C1c | pass — 15/15 hold fixtures, 0 mismatches | `c1c_hold_fixtures.json` |
| C2 | pass — 44/44 reply states (40 malformed, both transports, SC2 by hash); 0 raw-JSON assistant messages; raw only on the raw route | `c2_reply_fixtures.json` |
| C3 | pass — `founder_stated` fact, provenance, cross-workspace 404, head-word 422 | `test_f3c.py` |
| C4 | pass — later message, model reply, retry, bridge import, 30-day ageing leave holds held; triggers refuse other transitions | `test_f3c.py` p8, c4 |
| C5 | pass — real browser: hold box, confirm/placeholder/discard, unreadable notice, raw JSON absent from transcript DOM, View raw, Retry = 1 call | `screenshots/c5_*.png` |
| C6 | **FAIL** — run 1: 470 tests, 7 failures + 2 errors; run 2 (after the isolation fix below): 461/470, the same 9 (454/463 baseline tests pass; 7/7 new F3-C tests pass) | `test_run_1.txt`, `test_run_2.txt` |

**Failed and dev runs kept:** `dev_run_1–5.txt` (targeted; failures were test expectations — DB-trigger ageing, missing `ph`/`pm`
id prefixes, an ungated route's 400, a linked-item fixture needing `include_linked`), `test_run_1.txt`, `test_run_2.txt`.

**C6 failures, root causes (no test outside the preregistered list was edited):**
1. *Behaviour change, not preregistered (founder decision needed):* `test_f2e` T6/T7/T10 and `test_w1f_e_resume` setUpClass.
   In the scripted F2-E scenarios the SB discuss reply is held on the premise "own shore", which comes from the **user's own
   supplied script** ("clay from our own shore") and is not in records; R2 then refuses the six following propose steps
   (SB-P, SB-L, SB-N, U4, N-L, SR) before any model call, so 6 counted harness steps send nothing (17 vs 23; 16 vs 22).
   This is P1/P5 working as preregistered, but it shows a weak assumption in P1: a detail the user states themself in the
   same message is held like a model invention. Evidence `diag/f2e_dry_run_steps.json`.
2. *Mechanical expectations missed in preregistration (same class as the listed P8 changes):* `test_w4c` C10 and
   `test_w4c1` F7 assert `user_version` 18; `test_w1_5` W10 and `test_w2a` A9 list the table set without `premise_holds`,
   `premise_marks`; `test_w1_5` W7 has no id kind for the new `messages`/`premise-holds`/`premise-marks` segments (KeyError,
   so the isolation sweep did not run).

**Defect found and fixed after run 1:** a diagnostic W7 sweep with the new segments mapped (`diag/diag_w7_sweep.py`, not a
suite test) showed two isolation leaks in F3-C routes — retry of another workspace's message answered 409 (runtime check
before scope) and resolve answered 422 (body validated before the scope lookup). Both now check scope first; the sweep then
gave 189/189 requests 404 (`diag/w7_route_sweep_f3c_mapped.json`).

**Proposed for founder ratification (not applied):** (a) approve updating the five mechanical expectations in item 2; (b) decide
item 1 — either accept the behaviour and update the F2-E/resume expectations, or amend P1 in a newly preregistered F3-C.1 so a
premise stated by the user in the same turn is recorded as user-supplied rather than held.

**Limitations:** fixtures are builder-written; fact matching is lexical (head word + modifier); placeholder marks cover the
listed routes only; no lenient extraction or repair by design. Carried forward from F3-B, not fixed: rejected proposal ids are
not rejected-operation fingerprints; conversation scope is null; V-C2 is lexical.
