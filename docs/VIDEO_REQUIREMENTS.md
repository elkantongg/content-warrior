# Video workflow requirements (authoritative)

This file holds the founder's video workflow requirements, collected from the session 2 and
session 3 briefs (2026-12-04). It refines `docs/SPECIFICATION.md` and does not replace it. The
vision, mission and values there are unchanged. Change this file only on founder instruction.
Implementation status lives in `docs/CAPABILITIES.md`.

## Priority
- Brand-aware video creation is the immediate product priority. The static Campaign Launch Kit
  (C1) is a documented fallback. *(founder, session 2)*
- The founder does physical photo and video capture. Content Warrior does the authorised editing
  work to professional standard. *(CLAUDE.md, spec)*

## Workflow requirements (founder, session 3 brief)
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
   damaged by a later failure.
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
