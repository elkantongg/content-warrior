# Product and video requirements (authoritative)

This is the **single authoritative place** for the founder's product requirements and the video
workflow requirements, collected from the session 2, 3, 4, 12, 13 and 14 briefs (2026-12-04/06). It refines
`docs/SPECIFICATION.md` and does not replace it. The vision, mission, values and business model
there are unchanged. Change this file only on founder instruction. Implementation status lives in
`docs/CAPABILITIES.md`; this file states what is required, not what exists.

## Workspace-first architecture (founder clarification, session 12, 2026-12-06): authoritative
- **One user (the founder) and many independent creative workspaces.** Examples: personal branding,
  trading content, inspirational content, product advertisements. These are examples only; there are no
  mandatory or hard-coded categories. The founder can create unlimited custom workspaces, within
  practical limits (cap: 200 workspaces, plus the storage quota).
- Each workspace will operate as an independent AI creative agency, with its own creative partner, brand
  understanding, memory, conversations, specialist departments and production projects. Today: brand
  knowledge, projects, references, consultation and planning are built. The partner works through the
  manual bridge only. Memory, conversations, the marketing office and the editing studio are not built
  and are labelled that way.
- Knowledge never crosses workspaces automatically. Global application settings are kept apart from
  creative knowledge. The backend enforces the scope.
- The earlier instruction to build multi-user accounts is **superseded**. Multi-user authentication and
  commercial hosting are deferred.
- Built in W1.5 (`docs/W1_5_ACCEPTANCE.md`): a workspace is a brand record, a workspace rail sits on
  every page, and isolation is enforced by the server.

## Adaptive creative delegation and user control (founder amendment v10.2, session 13, 2026-12-06): authoritative
Full text: `docs/SPECIFICATION.md` → V10.2. Content Warrior is an adaptive, user-controlled AI creative
agency: maximum useful automation without losing the user's creative control. These are **fundamental
architectural requirements, not enhancements**. Every later milestone must design for them. Requirement
ids for acceptance criteria:

| # | Requirement | Spec V10.2 |
|---|-------------|------------|
| D1 | **Adaptive entry, no fixed wizard.** Users are never classified into a permanent level. For each request the app works out the goal, what is done, decided, available and missing, the help wanted, what is delegated and what must stay unchanged. Stages can be entered, skipped, repeated and revisited. Scenarios A (full guidance), B (execute an existing vision) and C (collaborative development), and the §5 workflows, are test cases, not modes. | §3–5 |
| D2 | **Decision authority in code.** Every consequential creative decision has provenance (user-supplied, AI proposal, delegated) and state (proposed, approved, locked, rejected, superseded). Delegation is per responsibility. The execution layer refuses to rewrite locked items, apply rejected recommendations, silently replace approved directions, widen a narrow task, or override user edits. Silence is never approval. Unlock, revise and supersede are explicit user actions. | §6 |
| D3 | **Conversation-first, one record.** The Creative Partner of each workspace is the central interface and brings tools, proposals and editable artifacts into the conversation. Dedicated pages stay, with no mandatory sequence. Conversation and editors read and write the same authoritative records; there are no disconnected copies. | §7 |
| D4 | **Visual consultation with labelled sources:** measured reference, illustrative example, user-supplied asset or AI proposal. Location concepts are kept apart from verified real locations, access, permissions and current suitability. Nothing illustrative is presented as coming from uploaded footage. | §8 |
| D5 | **Adaptive specialists.** The partner invokes only the functional responsibilities a request needs. These are not separate running models, and there is no fake staff or activity. | §9 |
| D6 | **Verified production.** A video is "complete" only when a real playable output and an editable project exist, checked against the user's requirements. Unresolved issues are reported. | §10 |
| D7 | **Direct manipulation, then AI revision** on the latest user-modified state: targeted, preserving unrelated edits, with history, conflict detection and recovery. | §11 |
| D8 | **User's final approval.** Editing, rendering, verification and delivery are separate states. Verified 1080p, suitable aspect ratios, delivery to computer and phone, and the editable source stays available. | §12 |

**Session 15 reconciliation (2026-12-06): the four session-13 gaps, checked against source and tests:**
1. *Proposals could exceed the requested task:* **resolved in W1f.** `TASK_SCOPE` in `cw/proposals.py` refuses
   ops outside the task (`test_w1f` f5). Within a broad task, such as `revision` or `script`, a narrow
   instruction ("only scene 2's duration") is not enforced by code. W1f-B measures whether the model complies
   (SB-N).
2. *Rejected suggestions could be imported again:* **resolved in W1f.** Rejected ops are remembered (exact
   match) and refused on re-import (f6). Near-duplicates are not detected.
3. *Individual draft items could not be locked:* **resolved in W1f.** `locked` exists on scenes, cards, shots,
   tasks and treatment fields. No AI path changes a locked item (f5). Lock and unlock are explicit founder
   saves.
4. *The numbered workflow implied a mandatory sequence:* **resolved in session 15.** The flow strip is now an
   unnumbered status list ("any order, every area optional"), and W1f R5 removed the hidden direction gate.

**Architecture decision (founder, session 15), closing the open tension below:** option (a). DaVinci Resolve stays
the authoritative editable timeline and rendering engine. The long-term requirement stays: an integrated Content
Warrior editing interface with real direct manipulation (D7). The intended shape is a lightweight interface
that reads and writes the authoritative Resolve timeline through a verified execution layer. There is no
competing timeline database and no native editing engine now. If Resolve's limits block the required editing
experience, an evidence-backed architecture decision is raised in that milestone (W3).

**Vision preserved (founder, session 15; nothing here is reduced to three fixed modes):**
- One founder, many independent creative workspaces.
- Flexible help for creators of any experience level.
- No mandatory sequential workflow.
- Granular delegation.
- Locked user-supplied instructions.
- Optional recommendations that can be edited, accepted or rejected.
- Conversation first.
- Inline editable creative artifacts.
- Adaptive specialist coordination.
- Real editable video production.
- Direct manual editing followed by targeted AI revisions that keep the user's manual changes.

**What exists today against D1–D8 (2026-12-06, honest; updated by the reconciliation above):**
- D1: plans can be created without a brief or an approved direction (`cw/planning.py` treats both as
  optional), so no stage is a hard gate there. The UI still presents a numbered flow strip, which reads as a
  sequence. No "what is decided, missing or delegated" view exists.
- D2, partial: directions and plans go draft → approved (locked) → superseded. The decision log locks
  entries (W1a). AI proposals are labelled, never written directly, accepted per op, one-shot, and
  stale-checked (W1e). **Missing:** item-level locks inside a draft, per-responsibility delegation, a
  rejected-decision record that blocks re-application, and task-scope enforcement (the W1e task select is
  guidance only, which conflicts with "do not widen a narrow task").
- D3: blocked on an integrated runtime (C2); the manual bridge is a stop-gap. D4: W1c labels measurement vs
  rule vs founder; "illustrative" and "AI proposal" visuals do not exist yet. D5: not started. D6–D8: see
  P8–P12 below.

**Reconciled with older requirements (nothing earlier is deleted):**
- Video workflow requirement 4 (import → rough cut → manual edits → targeted revisions → export) is one valid
  path, not a mandatory order (D1).
- P1's "primary interface" is the per-workspace Creative Partner, conversation-first (D3). P7 documents are
  offered, never required (Scenario B). P13's virtual office is read through D5: departments appear only when
  they do real work.
- **Open tension (DECIDED in session 15: option (a); see "Architecture decision" above):** D7 asks for direct manipulation in
  the product, while the source-of-truth contract makes Resolve authoritative and forbids a competing CW
  timeline. Options: (a) a CW editing surface that writes through the bridge, with Resolve staying
  authoritative; (b) a CW-native timeline as the authority, which supersedes the contract and is an
  architecture change. Until decided, the contract below stands.

## Adaptive conversational Creative Partner (founder W1f brief, session 14, 2026-12-06): authoritative
Full text: `docs/SPECIFICATION.md` → V10.3. Refines D1–D3. Scenarios A (beginner, full guidance from strategy
and pillars to filming checklists and an editable first cut), B (expert supplies script, direction, references
and raw clips; follow them, offer optional improvements, no redundant ideation) and C (collaborative
development: several directions, scripts, methods and locations; direct edits, combination, selective
approval) are **test cases, not modes**. Also required: footage without scripts, scripts without footage,
technical-only requests, existing edited videos, campaigns, single videos, repurposing, partial projects,
brainstorming-only requests and targeted revisions.

| # | Requirement |
|---|-------------|
| CP1 | **Conversation first.** The Creative Partner is the primary interface. A conversation starts without a brief, consultation, project or plan. |
| CP2 | **Two scopes.** Workspace-level conversations and project conversations. Every conversation belongs to exactly one workspace (`RUNTIME_CONTRACT.md` §0); a project link is optional and must be in the same workspace. |
| CP3 | **No unnecessary artifacts.** A conversation never auto-creates projects, briefs, plans or proposals. A structured proposal is produced only when the user asks for one. |
| CP4 | **Assistance chosen per request**, not per user: discuss / brainstorm / guide (natural language only), propose (structured, reviewable changes to a named task), and later delegated execution. The user can move between them in one project. |
| CP5 | **Ask only material questions.** Clarifying questions only when missing information materially changes the task. |
| CP6 | **Authority states in code:** user supplied, AI proposed, delegated, approved, locked, rejected, superseded. Validation refuses ops on locked items, re-application of rejected proposals, ops outside the requested task, and silent overwrite of approved artifacts. Unlock, revise and supersede are explicit user actions. |
| CP7 | **User-supplied material is preserved.** A user's script or mandatory instruction is never rewritten without an explicit acceptance; locked items cannot be changed by any AI path. |
| CP8 | **One record.** Inline conversation tools (scripts, storyboard cards, filming recommendations, typography previews, colours) and dedicated pages edit the same authoritative records. Later milestone. |
| CP9 | **Honest memory.** Conversation history is stored per workspace (optional project). It is retrieved only through the scoped context builder. Stored messages are not presented as long-term memory; no speculative memory inference. |
| CP10 | **Runtime gate.** Only a founder-authorised runtime and data transfer may be called. Status, limits and real costs are shown. A test fixture is never presented as AI. |

## Product vision requirements (founder clarification, session 4, 2026-12-05)
Status key: **built** (verified, narrow) · **partial** · **not started** · **blocked**. Spec
sections are the constitutional basis. "Now" means the current milestone may work on it.

| # | Requirement | Spec basis | Status (2026-12-05; updated 2026-12-06 for W1a–W1.5) |
|---|-------------|------------|---------------------|
| P1 | **One primary, brand-aware conversational AI creative partner** that the founder (and later clients) talk to. It coordinates the workforce; the founder does not route work between specialists. | §7 (Chief of Staff as primary interface), §20 | **Blocked** for an integrated runtime (C2). W1e: manual bridge (founder-carried proposals, validated). Nothing conversational exists. Now one partner per workspace (W1.5, D3). |
| P2 | **Persistent, isolated brand/client knowledge** (brand guides, preferences, approved decisions), scoped per client and never leaked between clients. | §10, §19, §22 | **Built, narrow** (W1a brand knowledge; W1.5 workspace isolation enforced by the server). Fixture-based. |
| P3 | **Meaningful specialist collaboration** (strategy, creative direction, production, QA) coordinated by the primary AI, used only where it adds value, never staged for show. | §7, §14 | Not started (multi-agent infrastructure is out of scope until P1 works). |
| P4 | **Project-specific recommendations** and **selectable deliverables** (the founder or client picks which formats and outputs are produced). | §8, §9, §16 | **Partial**: W1d deliverable selection (planned outputs only). AI recommendations blocked on C2. |
| P5 | **Actual analysis of uploaded reference videos with timestamped evidence** (what was measured, where, at which timestamp). | §16, §18 | **Partial**: deterministic measurement only (exp 005, C5). Semantic understanding is blocked on P1's runtime. |
| P6 | **Interactive visual consultation**: typography, colours, composition, editing rhythm, transitions, illustrated with examples drawn from footage. | §15, §16 | **Partial**: W1c consultation with measured evidence and live still previews. AI interpretation blocked on C2. |
| P7 | **Pre-production documents**: scripts, storyboards, moodboards, shot lists, production plans. | §16 | W1d: founder-written treatment, script, storyboard, shot list and schedule (versioned, exportable). AI drafting blocked on C2. Moodboards not built. |
| P8 | **Autonomous editing of uploaded raw footage** into an **actual editable AI first cut** (not only a render). | §11, §16 | **Partial**: editable Resolve timelines are built programmatically (C3/C4), but the cut is a deterministic rule, not AI editing. Real footage untested. |
| P9 | **Direct manipulation** of canvas objects and timeline clips (drag, trim, move), not settings-only editing. | §16, §21 | **Partial**: provided today by the Resolve GUI. A CW-native canvas/timeline is deferred, and a full native NLE is out of scope (see "Architecture position"). |
| P10 | **Subsequent conversational AI revisions that preserve manual edits.** | §16 (targeted revision), §27-C | **Partial**: programmatic targeted revisions preserve covered manual edits with conflict detection (C4). The conversational part is blocked on P1. |
| P11 | **Version history and non-destructive editing.** | §16 | **Partial**: originals never modified; revision hashes and snapshots; deliverables never overwritten. No user-facing version browser. |
| P12 | **Actual Full HD video downloads to computer and phone.** | §16, §17 | **Partial**: verified 1920×1080 and 1080×1920 MP4s are produced locally. No download or delivery surface (computer or phone) exists. |
| P13 | **A professional virtual office representing genuine operational state** (no decorative or fake activity). | §21 | Not started, deliberately: it must follow real functionality. |
| P14 | **Optional Notion integration**, subject to feasibility. | §13 | Not started. Not assessed. Optional. |

**Tensions to keep visible (challenge, not decided):**
- P9 asks for direct manipulation inside the product. Today that means "in Resolve", which a
  client cannot use. A lightweight CW review canvas/timeline that writes back through the bridge
  may be needed; that is an architecture decision for the founder, not assumed here.
- P1, P3, P5 (semantic), P6, P7 and P10 (conversational) all depend on one decision: an
  authorised AI runtime (see `docs/CAPABILITIES.md` C2). Until it exists, none of them can be
  honestly demonstrated, and deterministic output must not be presented as AI judgement.
- P12 "to phone" implies hosting or a transfer mechanism, which is external publication of client
  material and needs founder approval.

## Priority
- Brand-aware video creation is the immediate product priority. The static Campaign Launch Kit
  (C1) is a documented fallback. *(founder, session 2)*
- The founder does physical photo and video capture. Content Warrior does the authorised editing
  work to professional standard. *(CLAUDE.md, spec)*

## Video workflow requirements (founder, session 3 brief)
1. **Real footage, editable output.** Input is real camera or phone footage. The deliverable
   includes an **editable project**, not only rendered files.
2. **Heterogeneous footage must work:** mixed frame rates, portrait and landscape, variable frame
   rate, H.264 and HEVC, clips with and without audio.
3. **Originals are never modified.** Ingest inspects metadata and preserves source files.
4. **Pipeline:** import → rough-cut timeline → manual GUI edits by a human → targeted
   programmatic revisions → export.
5. **Manual edits survive programmatic revisions.** A stale or retried automated request must
   never silently overwrite newer manual work or duplicate edits.
6. **Outputs:** landscape (1920×1080) and vertical (1080×1920) Full HD. Always state whether a
   vertical version is fit/letterbox or a genuine reframe.
7. **Verified deliverables only.** Failed or cancelled renders can never become deliverables.
   Outputs are independently validated before publication, and existing valid exports are never
   damaged by a later failure. An uncertain or partly completed mutation is never reported as a
   success; automation stops until the state is reconciled (session 4 brief).
8. **Honest labelling.** A deterministic rough cut is not AI creative editing and must not be
   presented as one.
9. **Project isolation.** Automation acts only on projects it is authorised for, identified
   explicitly, never on unrelated projects.

## Operating model (founder decision, 2026-12-04)
- DaVinci Resolve (free App Store build) is the editing and render engine. **One Scripts-menu
  click per Resolve session** starts the bridge; everything else is automated. Revisit if the
  click becomes a bottleneck or a headless run is needed.

## Architecture position (founder, session 3)
- The hybrid architecture (Resolve as engine plus Content Warrior workflow) is **provisional**.
  A native Content Warrior editing interface is **not permanently rejected**. A full native NLE is
  out of scope for now.

## Source-of-truth contract
- **Resolve is authoritative for the actual editable timeline.**
- Content Warrior holds **workflow state** (registry of authorised projects and assets, request
  journal, job records) and **verified snapshots** with revision hashes. A snapshot is evidence of
  a past state. It is never replayed to rebuild a timeline over newer manual work.
- There is one authoritative timeline. CW never keeps a competing editable timeline model.
- Revision protection covers only properties Resolve exposes reliably. The uncovered areas are
  listed in `experiments/004-real-footage/README.md` and must be stated wherever conflict
  protection is claimed.

## Reference analysis requirements (founder, session 4 brief)
- Reference media is analysed only when the founder has explicitly authorised the file. Unrelated
  personal folders are never searched. Source files are never modified.
- Every observation links to actual source timestamps. **Measured visual properties are not
  creative understanding**: deterministic measurements, model inference, creative judgement and
  independently verified execution are labelled separately.
- Capabilities that cannot be measured reliably (motion, typography, narrative, transcription,
  music structure) are reported as unverified, never guessed.
- The AI runtime stays provider-independent. No client asset is sent to a hosted model without
  approval.
