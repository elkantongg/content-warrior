# Progress — active record

_Last updated 2026-12-04 (session 2, exp 002 + exp 003)._

## Current milestone: M0 — Feasibility and service selection (in progress)

## Direction change (founder, session 2)
**Brand-aware video creation is now the immediate product priority.** The static Campaign Launch
Kit is no longer the primary development direction. It stays a documented fallback, and C1 still
stands. The founding constitution (`docs/SPECIFICATION.md`) is unchanged. This is a
prioritisation within M0, not a change of vision.

## Verified state
- Exp 001 (static assets): 8/8 on its final run. See C1.
- **Exp 002 (editable video round-trip): 9/10.** Run `20261204-180505`, details in
  `experiments/002-editable-video-roundtrip/README.md`.
  - **G0 FAIL:** the installed DaVinci Resolve 21.0.3 is the **Mac App Store sandboxed free
    build**. External Python scripting cannot connect (`scriptapp` → `None`).
  - **V1–V9 PASS** via in-app scripts (Workspace ▸ Scripts). Clips were imported and a timeline
    built. A GUI ripple trim was made and saved, and it survived reload. A programmatic targeted
    append then left the GUI edit intact. A 1920×1080 H.264 MP4 rendered, with ffprobe and
    per-segment pixel checks frame-exact. The project reopened intact after an app restart and a
    `.drp` round trip.
  - **Caveats:** the "manual" edit was made by the agent via computer-use, not by a human. Every
    script step needed a Scripts-menu click, so this is **not unattended**. The GUI trim left a
    gap first. Defect: one off-by-one, an end card 49 frames instead of 50 (`endFrame` is
    exclusive). One failed render attempt (a script bug) is kept.

- **Exp 003 (unattended bridge): 9/9 PASS.** Run `20261204-181620`, details in
  `experiments/003-resolve-bridge/README.md`. **One Scripts-menu click per Resolve session**
  starts an in-app loopback bridge (token auth, 127.0.0.1 only, op whitelist, path
  confinement). An external process then ran build, targeted append (now exactly 50 frames),
  9:16 derivation, 6 renders, save and stop with zero GUI triggers. The UI stayed usable for a
  GUI edit, which the bridge read live. 16:9 and 9:16 renders were verified frame-exact. A
  cancelled render leaves a stub at the final filename; FFmpeg catches it. Caveats: one click is
  needed again after every Resolve restart; the first interruption attempt didn't interrupt
  (kept); synthetic media; 9:16 is letterbox only.

## Recommended architecture (from exp 002, proposed, not yet decided)
**Hybrid.** Resolve is the editing and render engine, and the Resolve project/`.drp` is the
editable deliverable. Content Warrior keeps its own record of every state as OTIO read-back
snapshots (JSON, stdlib-parseable) and makes **targeted** edits, never blind rebuilds. FFmpeg
verifies every export. A native CW editor is rejected: it means rebuilding an NLE (spec §16).
Pure integration is rejected: there is no independent record or verification. Comparison table
in the exp 002 README.

## Assumption ranking
| # | Assumption | Status |
|---|------------|--------|
| 1a | Editable video: programmatic + manual edits coexist on a real NLE timeline and export | **Reduced** by exp 002 (synthetic media, one run). |
| 1b | That workflow runs **unattended** | **Reduced** by exp 003: unattended after one click per Resolve session. Not headless. |
| 2 | Programmatic LLM runtime access and cost | **BLOCKED.** No API key. Needs a founder spend decision. |
| 3 | Commercial demand for brand-aware video | **Untested.** Needs founder conversations. |
| 4 | Work continues while the founder is absent (hosted execution) | Deferred. Resolve is a local GUI app. |

## Decisions taken
- **2026-12-04 — Resolve operating model: one click per Resolve session (founder).** After
  opening Resolve, the founder (or computer-use) runs Workspace ▸ Scripts ▸ cw_bridge once.
  Everything else is driven by Content Warrior through the bridge. Rationale: zero cost,
  verified by exp 003. The App Store free build stays. No direct-download Resolve install and no
  Studio purchase for now. Revisit if the click becomes a real bottleneck or a headless or
  hosted run is needed.

## Blockers and decisions for the founder
1. **LLM runtime.** Unchanged: an API key with a spend limit, or defer. Needed for any brand-aware
   or creative decisions; everything so far is deterministic.
2. **Real footage.** About 5 short clips of your own (phone or camera, any codec). This is now
   the highest technical risk (VFR, HEVC, rotation, mixed frame rates, colour), all untested.
3. **Demand evidence.** About 5 prospect conversations about brand-aware short-form video.
4. **Housekeeping.** Your Resolve local database now holds 3 test projects
   (`CW-EXP002-20261204-180505`, `…-reimport`, `CW-EXP003-20261204-181620`), and test media and
   renders are in `~/Movies/CW-EXP002/` and `~/Movies/CW-EXP003/`. They were not deleted
   without asking.

## Next highest-value task
**Exp 004: real footage through the bridge**, once decision 3 delivers clips. Ingest
heterogeneous camera/phone clips, auto-conform them to a 25 fps (or chosen) timeline, run a
rough-cut plus targeted revision, and do 16:9 and 9:16 renders with FFmpeg verification. Set
criteria before the run. If no footage is available, the alternative is
promoting the bridge and verifier into a small module with persistent job/state records
(SQLite), with an interrupted-run recovery test.

## Founder time this session
About 1 minute: pasted the brief, then approved exp 003. No approvals were requested mid-run.
