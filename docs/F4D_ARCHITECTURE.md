# F4-D Unified version management and conversational editing: architecture proposal

Session 74 (2026-12-17). **Approved subject to the amendments in §12 (session 75); D.1 is the only phase authorised.** Original text: **Proposal only. Nothing is built.** No code, schema change, test run, inference, Resolve contact, render, download,
founder data or spend. Basis: `docs/F4_READINESS.md` §3 items 4–5, `docs/VIDEO_REQUIREMENTS.md` (D2, D3, D7, CP6–CP8, P11), the accepted
F4-C moodboard design (`docs/F4C_ARCHITECTURE.md`, `docs/F4C_FINAL_ACCEPTANCE.md`) and the code at `2346621` (schema v24, read from a fresh
synthetic database).

## Summary
- The app already keeps every revision. What is missing is **seeing, comparing and getting back** what is kept, outside moodboards, and
  editing anything but a moodboard inside a conversation.
- There are **two version models**, and both are sound for what they hold: a *chain of numbered records* (plans, directions: each approval
  cycle is a new row, drafts have revisions) and *one record with linear revisions and a separate decision log* (moodboards). F4-D does not
  merge them. It adds one **read model** over both, and one set of rules for restore, authority and dependencies.
- Restore is always **a new revision of a draft**, never a change to an approved version. Selective restore works by item id, with the same
  lock, provenance and permission rules as a save.
- Conversation editing reuses the moodboard pattern (C.3): the page's own editor mounted in the conversation, writing the same record with the
  same revision check. A conversation keeps **what it referred to, at which version**.
- Four phases, D.1–D.4. D.1 needs no schema change. Proposed criteria are listed in §8; they become binding only when committed before code.

## 1. Audit of what exists

### 1.1 Artifacts and their versions
| Artifact | Record | Version model | Approval | Locks | History kept | History shown | Compare | Restore |
|---|---|---|---|---|---|---|---|---|
| Brand | `brands` (one per workspace) | `version` counter; `brand_revisions` keeps changed fields and **previous values** | None (founder record) | No | Yes | List of changes | No | No |
| Decisions, facts | `decisions`, `workspace_facts` | Record per statement; `supersedes`/`superseded_by` chain | Status (`proposed/approved/superseded/withdrawn`) | No | Yes (chain) | Lists | No | No (a new record supersedes) |
| Creative direction | `directions` (`cd_`) | Numbered records; draft → approved → superseded / discarded; `revision` inside a draft; `direction_revisions` full snapshots | Status on the row; one approved per project | No item locks | Yes | History dialog (actions only) | No | Only "new draft from the approved one" |
| Plan (treatment, script, storyboard, shot list, schedule) | `plans` (`pl_`) | As directions; `plan_revisions` full snapshots incl. pins | Status on the row; approval checks pins, holds, supersede chain | Per item and treatment field (`locked`) | Yes | **None in the UI** (API only) | No | New draft from an approved **or superseded** plan, whole only |
| Moodboard | `moodboards` (`mb_`) | One record; `moodboard_revisions` 1..n; `moodboard_decisions` log | Derived: last `approved` minus `approval_withdrawn`; "approved, edited since" | Items and language notes | Yes | History, decisions | 2–4 revisions or boards, differences only | New revision from any revision; locked changes need an exact confirmation list |
| AI proposals | `ai_requests`, `proposals`, `bridge_turns` (immutable) | Request pins `plan_revision`; acceptance records `accepted_plan_revision` | Founder accepts per op | Respected (`check_authority`) | Yes | Proposal review | — | — |
| Delegations | `delegations` + `delegation_revisions` snapshots | Version counter | Mode per responsibility | — | Yes | Office page | No | No |
| Timeline edits | Resolve (authoritative) + `edit_snapshots`, `edit_revision_log` | CW keeps evidence, never a timeline copy | Edit proposals, approval | `edit_locks` | Evidence | Studio | Stale diff (W3-B) | **Out of scope**: Resolve stays the timeline (session 15) |
| Outputs | `edit_deliverables`, `output_decisions` | Never overwritten | Founder decisions | — | Yes | Production | — | — |
| Conversation | `conversations`, `messages` | Append-only | — | — | Yes | Thread | — | — |

### 1.2 Links that carry a version
- **Plan → sources:** `plans.sources` pins brand version, brief version, direction id; `staleness()` reports drift; `repin` is explicit.
- **Moodboard → target** (`moodboard_links`): pinned `board_revision` and `target_digest`; states `board_changed`, `target_changed`,
  `target_superseded`, `target_gone`, `source_withdrawn`; renew is an explicit new link; production names the linked revision and shows the
  latest approved one apart (F4-C final R1–R2).
- **Footage → shot** (`footage_links.shot_digest`), **assembly → plan** (`production_assemblies.plan_revision`).
- **Conversation → plan:** `ai_requests.plan_revision`, `bridge_turns.revision`, `plan_index`/`anchor_refs` (computed per turn, **not stored
  per message**). **Conversation → board:** `moodboard_links` with `target_kind='conversation'`, drawn in the thread by time.
- Optimistic concurrency is uniform: every write names the revision it was made on and is refused when it moved.

### 1.3 Conversation surfaces today
- **Moodboard:** the page's `MoodEditor` mounted in the conversation (`cw/web/moodlink.js`, `mlConversation`); one inline editor at a time
  (`state.inline`); unsaved work guarded by `state.guards`, `state.leave` and `beforeunload`.
- **Plan:** only through proposals (request → reply → per-op acceptance into the draft); editing itself happens on the plan page.
  `FUNCTIONAL_GAP_AUDIT.md` (CP8) says "inline tools cover plan sections"; read precisely, that is *proposals targeted at* plan sections,
  not an inline editor. **Correction to record in the gap audit when D.3 lands.**
- **Direction, brand, typography, colour:** none.

## 2. Gaps and overlapping mechanisms
| # | Finding | Consequence |
|---|---|---|
| G1 | Two version models (numbered chain vs linear revisions + decisions) with different words for the same states | A user cannot ask one question ("what is approved, what am I editing, what changed") the same way everywhere |
| G2 | Plan history is stored but has no UI; direction history shows actions, not content | P11 "version browser" missing outside moodboards |
| G3 | No compare for plans, directions or brand | Cannot see what a revision or a proposal acceptance changed |
| G4 | Plan restore is whole-plan only, from approved/superseded plans; draft revisions and discarded drafts cannot be restored; directions only from the approved one | Granular recovery impossible; an accidental deletion inside a draft is recoverable only by retyping |
| G5 | Conversation → plan references are per request, not per message; anchors are recomputed | "What did we look at when we said this?" is answerable for boards and proposals only |
| G6 | Dependencies are tracked in four places (pins, moodboard links, footage digests, assembly revision) with no single impact view | A restore or approval cannot show its downstream effect before it happens |
| G7 | Only one inline editor exists; the guard design assumes one (`state.inline`) | Opening a plan editor next to a board in one conversation is undefined |
| G8 | Edits do not record where they were made (page or which conversation) | Conversation history cannot show "you changed shot 3 here" |
| G9 | Brand has previous values but no restore; brand changes reach every project | Restoring brand fields is a workspace-wide act (founder decision F1) |
Not a gap: revision checks, lock refusal, AI-provenance rules (`provenance_rules`), picture permission at placement and isolation by
`brand_id`/`project_id` are already uniform and are reused unchanged.

## 3. Unified version browsing and comparison

### 3.1 One read model, no second store (D.1)
A module `cw/versions.py` with one adapter per artifact kind. **It stores nothing.** Every answer is computed from the existing tables in one
read transaction, scoped by workspace and project.
- **Address:** superseded by §12.1 (content revisions and events are addressed apart). Original: `kind:id@n`, e.g. `plan:pl_…@3.2` (plan number 3, draft revision 2), `direction:cd_…@1.4`, `board:mb_…@7`, `brand:br_…@5`.
  For chain kinds the id is the project's chain; the number pair names a row and its revision. Addresses are parsed by a fixed grammar and
  resolved only inside the caller's scope (another workspace's id is 404, as today).
- **Version entry (same shape for every kind):** address, created_at, action, `role` ∈ {`draft`, `approved`, `superseded`, `discarded`,
  `exploring`, `set_aside`, `historical`}, `is_current_work`, `is_approved`, provenance summary (counts of founder / AI proposal / AI
  edited items), `made_in` (page or conversation, when known; see §4.4), lock count.
- **Two pointers always shown apart:** *current work* (the open draft revision, or a board's current revision) and *approved* (the approved
  row, or the board's approved revision). Neither is ever inferred from the other (F4-C final R1).
- **Brand** is read-only in D (history and compare); restore waits for F1.

### 3.2 Comparison: differences only, nothing scored
Deterministic, per kind, reusing semantics that already exist:
- **Plan:** per section, items matched **by id**: added, removed, moved (longest common order, as `moodboards._steady`), changed fields;
  treatment fields by text with a word-level diff; lock, origin and provenance changes listed separately; pins (brand, brief, direction)
  compared; schedule dependency changes. Deliverables and totals compared as values.
- **Direction:** choice keys and values, note, evidence links.
- **Board:** the existing `moodboards.compare`, unchanged.
- **Brand:** field by field from snapshots reconstructed from `brand_revisions.previous_values` (deterministic replay backwards from the
  current row; refused with a clear error if the chain is incomplete, never guessed).
- Two versions of the **same** artifact only, except boards (existing 2–4 rule). No cross-workspace or cross-project comparison.
- Large content: the diff is computed server-side and capped (proposed 256 KiB response); beyond the cap the response says what was cut.

### 3.3 Where it is reached (interface kept minimal; functionality first)
- A **Versions** view per artifact on its own page (plan, direction, board, brand), with compare and restore actions.
- The same view **inside a conversation** for any artifact the conversation refers to (§4).
- Read-only mode for old versions (as boards do with `?revision=`). No visual redesign; usability notes go to W4-D.

## 4. Inline conversational editing

### 4.1 Pattern (generalised from C.3)
- The **page editor itself** is mounted in the conversation, never a second editor. `PlanEditor` gains a *scope* parameter (one section,
  or named items or treatment fields) so a conversation can show only shot 3 or the key message; saving writes the **whole** draft through
  the existing `PUT /plans/{id}` with the revision check, exactly like the page. Direction: the existing consultation editor, mounted.
- Messages never change a record and are never sent with an edit; an edit never sends a message (as for boards).
- A conversation may hold **several** open editors (G7): `state.inline` becomes a list keyed by `kind:id`; the unsaved-work guard asks per
  dirty editor and names each one. Two editors on **the same** record in one page are refused (the second focuses the first).
- No artifact is created by opening a conversation (CP3). "Create a plan here" is an explicit button, as "Create a board here" is.

### 4.2 What the conversation refers to (G5)
A conversation refers to a record **at a version**, shown in the thread at the time it was made, renewable and withdrawable, as boards do.
Two options for the review (R1 in §9):
- **(a, recommended)** One additive table `record_refs` (conversation id, kind ∈ {plan, direction}, record id, pinned version, optional item,
  digest, created_at, withdrawn_at, reason, renews). Boards keep `moodboard_links`; the read model merges both into one list. No rewrite of
  existing rows.
- (b) Generalise `moodboard_links` to any source kind. One table, but a table rebuild of accepted F4-C data and a riskier migration.

States reuse the moodboard words: current, record changed since, superseded, gone. The partner's context builder reads the **pinned**
version for a reference and says when a newer one exists; it never silently reads the newer one.

### 4.3 Future qualified intelligence (gated, not built)
When a runtime qualifies, an AI path may *propose* an edit or a restore, and only as a proposal op validated by the existing
`check_authority` / `provenance_rules` (narrow scope, no locked items, no rejected ops, no approval). Restore proposals carry the address
they restore from. Nothing in D calls a model; fixtures are never shown as AI.

### 4.4 Where an edit was made (G8)
Each new revision row records `made_in` (`page` or a conversation id) — an additive nullable column on `plan_revisions`,
`direction_revisions`, `moodboard_revisions`. Old rows read as "unknown", never back-filled with a guess. The thread shows "plan saved here
(revision 3.4)" from this column, not from a message.

## 5. Restoration, dependency and authority semantics

### 5.1 Restore is always a new revision
| Kind | Draft open? | Result |
|---|---|---|
| Plan, direction | Yes | The selection is applied to the open draft as its next revision (action `restored`, detail names the source address) |
| Plan, direction | No | A new draft is created from the source version (existing `create_draft`, widened to any kept revision of the chain, incl. superseded and, per F2, discarded) |
| Board | — | Existing `restore` (new revision) |
| Brand | — | Not in D (F1) |
- An approved version is **never** changed; approval never moves by restoring; restored content is draft/exploring until an explicit approval.
- Pins are **not** restored: the draft keeps current pins and staleness is recomputed; approval still requires current pins.
- `plan_revisions.action` and `direction_revisions.action` CHECK lists gain `restored` → table rebuild in migration v25 (D.2).

### 5.2 Selective restore (granularity)
Selection: whole version, a section, named item ids, or treatment fields. Deterministic merge:
1. An item present in both: content replaced by the source content; position kept.
2. An item only in the source: inserted after its nearest preceding sibling (in source order) that exists now, else first.
3. An item only now and not selected: untouched. "Remove what the source did not have" is a separate, explicit option for a whole section.
4. **Internal references** (card → scene, shot → scene, task → task dependency): a restored item whose reference does not exist now is
   **refused with the list**, and the response offers the exact additional ids that would satisfy it; nothing is added implicitly. Task
   cycles are refused by the existing check.
5. **Locks:** any change, removal or unlock of a currently locked item needs the exact confirmation list (moodboard rule `locked_changes`,
   `confirm_locked`). An item locked in the source keeps its lock only if the user confirms it. No AI path may pass a confirmation.
6. **Provenance:** an AI origin returns only for the same item id that held it in an earlier revision of the same chain (moodboard
   `_origins` rule, applied to plans); otherwise origin is founder. A restored AI item that differs from its accepted text becomes
   `ai_proposal_edited` by the existing rule. Forgery stays refused.
7. **Pictures and references:** permission is judged **now**. A withdrawn or deleted picture is not brought back (F4-C.1 S2/S6); the response
   names what was left out. Restore never weakens a permission.
8. **Proposals in flight:** pending proposals and bridge turns pinned to the draft's previous revision become stale by the existing revision
   checks; the response lists them.

### 5.3 Dependencies and impact (G6)
`versions.impact(address, selection)` is a **dry run** with no write, required before every restore and shown before every approval:
plan sources drift; moodboard links whose `target_digest` would change; footage links whose `shot_digest` would change; assemblies built
from the affected plan revision; pending proposals; conversation references. Dependents are **never** edited; they show their existing stale
states after the act. The commit re-checks the impact inside the transaction and refuses if it differs from what was confirmed (a fingerprint
of the impact is sent back with the confirmation).

### 5.4 Authority and isolation
- Restore, approve, unlock and confirm-locked are founder acts in the page or conversation UI. Silence is never approval.
- Every adapter query carries `brand_id` and, for project records, `project_id`; workspace boards follow F4-C rules. Addresses from another
  scope are 404. Compare and restore across projects or workspaces are refused.
- Holds: approval keeps `holds.check_final`; restore does not bypass it.

## 6. Edge cases and failures
| # | Case | Expected |
|---|---|---|
| E1 | Two tabs: restore in one while the other has unsaved edits | Second save refused by revision check; guard shows both versions; no merge |
| E2 | Restore a version whose items are now locked | Refused until exact confirmation list; locks never dropped silently |
| E3 | Restore a card whose scene was deleted | Refused with the missing scene id and an offer to include it |
| E4 | Restore content that contains a withdrawn picture | Restored without it; response names it |
| E5 | Restore into a draft while a proposal targets that draft | Proposal stale; listed in impact; acceptance refused by revision check |
| E6 | Restore a version identical to the current one | Refused: "nothing changed" (as boards) |
| E7 | Restore from a discarded draft | Per F2; if allowed, labelled "from discarded draft" in detail |
| E8 | No draft open and an approved plan exists | New draft from the source with `supersedes` = the approved one (existing rule) |
| E9 | Conversation refers to a plan that is superseded later | Reference shows "superseded"; context reads the pinned version and says so |
| E10 | Two editors of the same record in one conversation | Second refused, first focused |
| E11 | Navigation, workspace switch or tab close with dirty inline editors | Asks once, naming each dirty editor |
| E12 | Address from another workspace in a URL or conversation | 404, no existence leak |
| E13 | Snapshot of an older format version | Refused with a clear error, never coerced (board `format_version` rule; plans get the same check) |
| E14 | Brand revision chain incomplete | Compare refused for that range, not reconstructed by guess |
| E15 | Impact changes between preview and commit | Commit refused; preview again |
| E16 | Very large plan (MAX_ITEMS 200 per section) | Diff and impact within budget (§8 P1–P2) |
| E17 | Restore requested by a (future) AI path | Only as a proposal; restore endpoint refuses non-founder sessions |
| E18 | Database read-only or disk full during restore | Transaction rolls back; no partial revision |

## 7. Implementation phases
| Phase | Content | Schema | Model |
|---|---|---|---|
| **D.1** | `cw/versions.py` read model (plan, direction, board, brand); version lists, current vs approved, compare; Versions view on pages | None | No |
| **D.2** | Restore (whole and selective) for plans and directions; impact dry run with fingerprint; lock confirmation; provenance and permission rules; format check | v25: `restored` action (table rebuild), `made_in` column | No |
| **D.3** | Inline editors in conversations (plan by scope, direction); several editors with per-editor guards; conversation references at a version (`record_refs` per R1); `made_in` shown in thread; gap-audit correction | v25 (same migration) | No |
| **D.4** | Consolidated acceptance: impact shown before approvals, cross-surface tests, migration rehearsal on synthetic data, one authorised full regression | — | No |
Each phase: criteria committed before code, targeted tests with `tests/run_targeted.py`, independent review before the next. Founder data
stays on v22; v25 migration of founder data needs its own approval (`docs/V23_MIGRATION.md` procedure).

## 8. Proposed acceptance criteria (binding only once committed before code)
| # | Criterion |
|---|---|
| V1 | Version list for plan, direction, board and brand returns every kept revision; count equals rows in the source tables (synthetic fixture with known counts) |
| V2 | Current work and approved are named apart for every kind; approved never inferred from current (tests: approved-edited-since, superseded, discarded, none) |
| V3 | Plan compare: on a fixture with known changes (≥ 1 add, remove, move, field change, lock change, origin change per section), the diff lists exactly those and nothing else |
| V4 | Direction and brand compare exact on fixtures; incomplete brand chain refused |
| V5 | No write occurs in D.1: database bytes and `total_changes` unchanged across all version reads and compares |
| V6 | Restore never changes an approved row (status, content, approved_at byte-identical before and after) |
| V7 | Whole and selective restore produce exactly the merge in §5.2 rules 1–3 on fixtures; unselected items byte-identical |
| V8 | Missing internal reference refused with the exact missing ids; task cycle refused |
| V9 | Locked item: change, removal or unlock refused without the exact list; wrong or extra ids refused; AI/bridge path cannot confirm |
| V10 | Provenance: AI origin restored only for an id that held it in the same chain; forged provenance refused; edited text becomes `ai_proposal_edited` |
| V11 | Withdrawn or deleted pictures are not restored and are named in the response |
| V12 | Impact dry run lists all dependents of a fixture (sources, moodboard links, footage links, assemblies, proposals, conversation refs); commit refused when the fingerprint differs |
| V13 | Isolation: every endpoint with another workspace's or project's address returns 404; compare across scopes refused |
| V14 | Conversation editing: the same plan edited in a conversation, then on the page, then in the conversation yields one record with consecutive revisions and `made_in` recorded each time |
| V15 | Conversation reference pinned to a version keeps it after later saves; states change as specified; context builder reads the pinned version and states that a newer one exists |
| V16 | Several inline editors: guard names each dirty editor on navigation, workspace switch and tab close; same record twice refused |
| V17 | Migration v25 rehearsed on synthetic v24 data: row counts and content hashes equal before and after; old revisions read `made_in` unknown |
| V18 | No regression in the existing moodboard, planning, proposal and conversation tests (targeted in each phase; full regression once, in D.4, with its own approval) |
| P1 | Plan compare of two 200-item-per-section revisions: ≤ 300 ms server time on the M4 (measured, reported with the run count) |
| P2 | Version list response ≤ 256 KiB for a chain of 100 revisions; beyond, paged |
Failed runs and denominators are kept, as in every milestone.

## 9. Decisions

### Founder decisions (genuine) — decided in session 75: F1 read-only in F4-D, F2 allowed (see §12)
- **F1 Brand restore.** Brand fields reach every project of the workspace. Recommendation: **read and compare only in F4-D**; restore of brand
  fields later, as a separate workspace-wide act with its own impact view.
- **F2 Restore from a discarded draft.** Recommendation: **allow**, labelled "from discarded draft", since discarding was not deletion and the
  history keeps it. Alternative: discarded stays out of reach except for reading.

### For the independent review (architecture, not product) — decided in session 75: R1 `record_refs` approved, R2 all sections incl. schedule and dependencies, R3 `made_in` approved with server-side scope and identity checks
- **R1** Conversation references: new `record_refs` table (recommended) or generalising `moodboard_links` (§4.2).
- **R2** Whether selective restore should also cover the schedule's dates and dependencies in D.2, or only script, storyboard, shot list and
  treatment first (recommended: all sections; the dependency check exists).
- **R3** Whether `made_in` belongs on revision rows (recommended) or in a separate event table.

## 10. Risks and challenges
- **Two models stay two models.** The read model hides the difference for the user, but every rule (restore, impact) needs an adapter per
  kind. Accepting that is cheaper and safer than migrating accepted F4-C data into the plan model or vice versa.
- **Selective restore can produce a plan nobody wrote.** Mitigated by refusing broken references, never approving automatically and showing
  the full diff before saving.
- **Several inline editors** raise UI complexity in a conversation the founder already finds poor (session 73). Functional only; usability
  notes go to W4-D.
- **Impact view is only as good as the tracked links.** Dependencies that are not stored (e.g. a moodboard idea copied by hand into text)
  cannot be shown; the view says it lists stored links only.
- Out of scope: Resolve timeline versions (Resolve is authoritative), outputs (never overwritten), delegations, facts and decisions (their
  supersede chains already serve), AI drafting quality (F4-F, gated).

## 11. Usability observations for W4-D (recorded, not acted on)
- Plan history exists but is invisible; direction history lists actions without content.
- Inline board editor takes the full conversation width (`studio-wide`); several editors will need a layout decision.
- Version words differ by page ("revision", "draft N", "plan N"); the read model gives one vocabulary to use later.

## 12. Amendments and decisions (review of `e884e41`, session 75)
Binding. Where they differ from §1–§11, these win.

**Decisions.** F1: brands are read-only (history and comparison) in F4-D; brand restore stays a future requirement with workspace-wide impact
checks. F2: restore from a discarded draft is allowed, labelled, and never brings back its earlier approval or status. R1: additive
`record_refs`. R2: selective restore covers every plan section, including schedule dates and dependencies. R3: `made_in` on revision rows; the
server checks that a named conversation exists in the same workspace (and project, when the record has one) and is not trusted from the client.

### 12.1 Content revisions and events are different things (amendments 1, 2)
- Plans and directions write one history row per *act*. Approval, supersession, discard and promotion add rows **with the revision number of the
  content they acted on**. A revision number therefore names *content*, never an event.
- **Content revision address:** `plan:<pl_id>@<n>`, `direction:<cd_id>@<n>`, `board:<mb_id>@<n>`, `brand:<br_id>@<n>`. One per distinct
  (record, revision); its content is the first history row written at that revision (`created`, `saved`, `repinned`, `proposal_accepted`; boards:
  their revision row; brand: reconstructed, §12.2).
- **Event address:** `plan:<pl_id>#e<history row id>`, `direction:<cd_id>#e<id>`, `board:<mb_id>#r<n>` (a revision row) or `#d<decision id>`,
  `brand:<br_id>#e<brand_revisions id>`. An event resolves to exactly one row, checked against record, workspace and project; it names the content
  revision it refers to.
- Later rows of the same revision must hold identical content. If one does not, that revision is reported **inconsistent**, its content is shown
  with that warning, and comparison involving it is refused. Nothing is chosen silently.
- **Standing now** (derived from the current rows: draft / approved / superseded / discarded; board: exploring / approved / approved, edited
  since / set aside; is it the record's latest revision) is reported apart from **standing then** (the events at that revision, each with the
  status it recorded and its time). Duplicate snapshots are never counted as revisions; every event is kept and listed.

### 12.2 Brand history never invents values (amendment 3)
- **Recorded creative fields** (`BRAND_TEXT` and `BRAND_LISTS` in `cw/validation.py`) are reconstructed backwards from the current row with
  `brand_revisions.previous_values`, one step per version. A version is reconstructable only when every step from it to the current version
  exists exactly once; otherwise it and all older versions are **unavailable: history incomplete**.
- **Unversioned attributes** (id, created_at, updated_at, source) and **workspace identity** (`ws_color`, `ws_icon`, added by a later migration
  with defaults, so their earlier values are unknown) are never reconstructed. They are shown for the current version only; a version whose
  only change was to them says so and compares as "no recorded creative change".

### 12.3 Restore provenance (amendment 4; D.2, not built now)
An AI origin may return in a restore only when (a) the item's exact historical content in the source revision carried that provenance, (b) the
named proposal exists in the same workspace and project with status `accepted`, its `accepted` ops include that op, and its
`accepted_plan_revision` is a revision of the same chain, and (c) the existing `provenance_rules` accept the result. Item id alone is never
enough. Existing validation is not weakened.

### 12.4 Restore confirmation (amendment 5; D.2, not built now)
A restore is confirmed with one fingerprint over: source address, destination revision, selection, the resulting diff, lock changes, picture and
reference permission outcomes and the dependency impact. The commit recomputes all of them in one `BEGIN IMMEDIATE` transaction and refuses when
the fingerprint differs.

### 12.5 Current permissions in history (amendment 6; D.1)
Historical content and comparisons are judged by **today's** permission and deletion state. A withdrawn or deleted picture or reference keeps a
safe placeholder (its id, label and state) and is never served from a versions route; versions routes serve no picture bytes at all. Comparison
uses ids and content hashes that the app already holds, never the pixels.

### 12.6 Scoped inline editing (amendment 7; D.3, not built now)
A scoped editor (e.g. one shot) must be enforced on the server: the save names its scope and is refused if anything outside it differs from the
revision it was made on. Several editors keep each other's unsaved work: saving one never reloads or discards another's local changes; a stale
editor is told, not overwritten.

### 12.7 Conversations (amendment 8)
A historical conversation reference and the current artifact state are shown apart. No frozen AI contract (f2c-1, f3-1, the package formats)
changes, and no inference behaviour is added in F4-D.

### 12.8 Bounds decided before work (amendment 9; D.1)
- History is paginated by content revision (`limit` 1–100, default 50; cursor `before`); each page holds at most 20 events per revision plus the exact
  total, the rest through `…/events`. Content is fetched per revision, never in a list. _Correction (D.1R):_ the D.1 implementation did not meet this; it
  parsed whole histories per request. Bounded since D.1R (`docs/F4D1R_ACCEPTANCE.md`); brand reconstruction is capped at 5,000 steps.
- Comparison inputs are bounded by the existing record limits (`MAX_ITEMS` 200 per plan section; field length limits). A word-level comparison of
  one text runs only when the product of both word counts is at most 4,000,000; otherwise the field is reported "changed, word comparison not
  run (too long)", decided **before** comparing. Response sizes follow from these limits and are measured (P1, P2); nothing is truncated after
  the fact.
