# Product and video requirements (authoritative)

This is the **single authoritative place** for the founder's product requirements and the video
workflow requirements, collected from the session 2, 3 and 4 briefs (2026-12-04/05). It refines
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

## Product vision requirements (founder clarification, session 4, 2026-12-05)
Status key: **built** (verified, narrow) · **partial** · **not started** · **blocked**. Spec
sections are the constitutional basis. "Now" means the current milestone may work on it.

| # | Requirement | Spec basis | Status (2026-12-05) |
|---|-------------|------------|---------------------|
| P1 | **One primary, brand-aware conversational AI creative partner** that the founder (and later clients) talk to. It coordinates the workforce; the founder does not route work between specialists. | §7 (Chief of Staff as primary interface), §20 | **Blocked**: no authorised LLM runtime (C2). Nothing conversational exists. |
| P2 | **Persistent, isolated brand/client knowledge** (brand guides, preferences, approved decisions), scoped per client and never leaked between clients. | §10, §19, §22 | Not started. |
| P3 | **Meaningful specialist collaboration** (strategy, creative direction, production, QA) coordinated by the primary AI, used only where it adds value, never staged for show. | §7, §14 | Not started (multi-agent infrastructure is out of scope until P1 works). |
| P4 | **Project-specific recommendations** and **selectable deliverables** (the founder or client picks which formats and outputs are produced). | §8, §9, §16 | Not started. |
| P5 | **Actual analysis of uploaded reference videos with timestamped evidence** (what was measured, where, at which timestamp). | §16, §18 | **Partial**: deterministic measurement only (exp 005, C5). Semantic understanding is blocked on P1's runtime. |
| P6 | **Interactive visual consultation**: typography, colours, composition, editing rhythm, transitions, illustrated with examples drawn from footage. | §15, §16 | Not started. Exp 005 provides the measured raw material (frames, pacing, colour) only. |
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
