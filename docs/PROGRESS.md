# Progress — active record

_Last updated 2026-12-05 (session 3, exp 004)._

## Current milestone: M0 — Feasibility and service selection (in progress)
Brand-aware video is the priority (founder, session 2). The video workflow requirements and the
source-of-truth contract are in `docs/VIDEO_REQUIREMENTS.md`. The constitution
(`docs/SPECIFICATION.md`) is unchanged.

## Verified state
- Exp 001 (static assets): 8/8. See C1.
- Exp 002 (editable round trip, Resolve in-app scripts): 9/10, G0 failed (sandboxed App Store
  build, no external scripting). Narrow feasibility only.
- Exp 003 (loopback bridge v1): 9/9. Narrow feasibility. Its code was independently reviewed and
  the findings were confirmed (see the exp 004 README table). **Do not reuse exp 003's
  `verify_mp4.py`**: it exits 0 on failure.
- **Exp 004 (bridge v2 + heterogeneous footage): 13/13 criteria pass on the final attempts.**
  Run `20261204-184114`. Five failed attempts are kept. Details are in
  `experiments/004-real-footage/README.md`.
  - Fixed: project isolation (registry ids, no name access, no switching away from unregistered
    projects), expected-revision 409s, request-id replay, schema/size/timeout bounds,
    render-step enforcement, staging plus verified atomic publish, an exit-code verifier, wider
    snapshots, derived paths.
  - Found: `GetIsTrackEnabled` misreports non-current timelines. The bridge falsely flagged a
    conflict (fail-safe) until fixed, and the fix needed a second click in one session. A
    cancelled render can be a **playable partial MP4**, so only frame-count checks reject it. VFR
    is read as constant 24 fps (sync untested). Rotation metadata is honoured.
  - **Media was SYNTHETIC** (no founder footage existed), and the GUI edit was made by the agent.
    The rough cut is a deterministic rule, not AI editing. 9:16 is fit/letterbox, not a reframe.
- Cancellation during render: implemented by polling a file in the bridge thread (no concurrent
  API calls). HTTP requests still block during renders. This is documented and was not worked
  around.

## Architecture (provisional)
Hybrid: Resolve is authoritative for the editable timeline. CW holds workflow state (registry,
journal, job records) and verified snapshots, and FFmpeg verifies exports. A native CW editing
interface is **not rejected**; it is deferred. A full native NLE is out of scope.

## Assumption ranking
| # | Assumption | Status |
|---|------------|--------|
| 1a | Programmatic and manual edits coexist and export | Reduced (exp 002–004, synthetic media, agent-made GUI edits) |
| 1b | Unattended after one click per Resolve session | Reduced (exp 003–004) |
| 1c | Works on real phone/camera footage | **Untested.** Synthetic fixtures only; HDR/HLG, real VFR sync and large files are the main risks |
| 2 | Programmatic LLM runtime access and cost | **BLOCKED.** Investigated (see C2): the Console API key with a spend cap is the only viable path for client work |
| 3 | Commercial demand for brand-aware video | Untested |
| 4 | Work continues while the founder is absent | Deferred (Resolve is a local GUI app) |

## Decisions taken
- 2026-12-04: one Scripts click per Resolve session; the App Store free build stays (founder).

## Blockers and decisions for the founder
1. **Real footage (highest technical risk).** About 5 short clips of your own: ideally one HDR
   iPhone clip, one portrait, one with a different frame rate, one with no audio. Put them in
   `~/Movies/CW-EXP004/media/` (or tell me another folder). Nothing else will be read.
2. **LLM runtime.** Create a Console API key with a monthly spend limit, or keep deferring. A
   Claude Pro/Max subscription is not usable as the agency runtime. The Gemini free tier is
   unsuitable for client data.
3. **Demand evidence.** About 5 prospect conversations.
4. **Housekeeping (not deleted without asking).** Resolve projects `CW-EXP002-*` (2),
   `CW-EXP003-*`, `CW-EXP004-20261204-184114`, `…-other`, and `CW-EXP004-gui-start`. Test media
   and renders are in `~/Movies/CW-EXP002/`, `CW-EXP003/` and `CW-EXP004/` (about 15 MB in
   total). `cw_bridge.py` is installed in Resolve's Scripts/Utility folders.

## Next highest-value task
**Rerun exp 004 on founder footage** (same criteria, `run.py` phases, new fixture colour checks
replaced by frame-difference/sync checks, since real clips have no flat colours). Add an A/V sync
check for VFR and HDR handling. If footage does not arrive, the fallback is promoting the bridge
v2, `verify_export.py` and `publish.py` into a small `cw/` module with a SQLite job record and an
interrupted-render recovery test.

## Founder time this session
About 1 minute (brief), plus one full-screen-control approval. Resolve ran in full-screen
control for the GUI steps.
