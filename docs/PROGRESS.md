# Progress — active record

_Last updated 2026-12-04 (session 2)._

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
| 1b | That workflow runs **unattended** | **BLOCKED** on this Resolve build. See decision 1. |
| 2 | Programmatic LLM runtime access and cost | **BLOCKED.** No API key. Needs a founder spend decision. |
| 3 | Commercial demand for brand-aware video | **Untested.** Needs founder conversations. |
| 4 | Work continues while the founder is absent (hosted execution) | Deferred. Resolve is a local GUI app. |

## Blockers and decisions for the founder
1. **Unattended Resolve control.** Choose one: (a) install the **non-App-Store free Resolve**
   from Blackmagic (large download, needs approval) and test whether external scripting works,
   which is unverified; (b) buy Resolve **Studio** (spend); (c) test the existing in-app
   "bridge" pattern (a script started once from the Scripts menu that listens on loopback; some
   unverified bridge scripts from an earlier project are already in Resolve's Scripts folder). It
   needs one founder click per Resolve session. (c) costs nothing and should be tested first.
2. **LLM runtime.** Unchanged: an API key with a spend limit, or defer.
3. **Real footage.** About 5 short clips of your own (phone or camera, any codec) to replace the
   synthetic media. Real footage brings VFR, HEVC, rotation and mixed frame rates, all untested.
4. **Demand evidence.** About 5 prospect conversations about brand-aware short-form video.
5. **Housekeeping.** Exp 002 left two projects in your Resolve local database
   (`CW-EXP002-20261204-180505`, `…-reimport`) and media in `~/Movies/CW-EXP002/`. Delete them
   or keep them as evidence; they were not removed without asking.

## Next highest-value task
**Exp 003: an unattended bridge**, if (c) is approved. Start a loopback listener once from the
Scripts menu, then run the exp 002 sequence (build → GUI edit → targeted edit → render → verify)
from an external process with no further menu clicks. Add a 9:16 (1080×1920) export and an
interrupted-render check. Set criteria before the run. After that, test with real founder
footage.

## Founder time this session
About 1 minute: pasted the brief. No approvals were requested mid-run.
