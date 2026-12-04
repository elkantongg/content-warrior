# Experiment 002 — Editable video round-trip (DaVinci Resolve + scripting + FFmpeg)

Status: see "Results". Results are filled in only from files under `out/`.

## Assumption under test
Content Warrior can drive a **real professional editor** (DaVinci Resolve 21.0.3, free edition,
already installed) so that a programmatic edit and a manual edit made in the editor's own
UI can coexist on one editable timeline. The programmatic edit must not destroy the manual one,
the result must export as a playable 1080p MP4, and the project must reopen as an editable
project afterwards.

The highest-risk operation is the round trip **manual edit, then targeted programmatic edit,
with the manual edit preserved**. Successful scripting alone does not prove this.

## Inputs and access
- DaVinci Resolve 21.0.3 (bundle id `com.blackmagic-design.DaVinciResolveLite` = free edition).
  It had never been launched on this account before this experiment.
- FFmpeg/ffprobe 8.1.2, Python 3.13 (framework install, all users).
- Media: **SYNTHETIC** clips from `make_media.sh` (flat colour plus a moving corner pattern
  and a tone). A_red, B_green, C_blue are 150 frames each. D_endcard is 50 frames. All are
  1920×1080 at 25 fps. They are not client or founder footage.
- "Manual edit" = an edit made through Resolve's **GUI** (mouse/keyboard), performed by the AI
  agent via macOS computer-use and standing in for a human editor. It is **not** a founder edit,
  and it is never made through the scripting API. If GUI control is unavailable, this is recorded
  as a blocker. It is not simulated through the API.

## Plan (smallest experiment that exercises every required step)
1. S1 (script): create project `CW-EXP002-<run>`, import A/B/C, build timeline `main`
   (1920×1080, 25 fps): A, B, C on V1 at record frames 0/150/300. Save. Snapshot the structure.
2. M (GUI): shorten clip B with a ripple trim (target 150 → 100 frames, so C moves to start 250).
   Save in the GUI.
3. Persistence check (script): close and reload the project, then read the structure back.
4. P (script): targeted edit = append D_endcard at the end of V1, on the **existing** timeline.
   No rebuild. Save.
5. Render via the scripting render queue: H.264 MP4 at 1920×1080.
6. Quit Resolve, relaunch, load the project, read the structure back. Also export a `.drp` and
   re-import it under a new name.
7. FFmpeg/ffprobe verify the MP4 (format, decode, per-segment colour).

## Pass/fail criteria (defined before execution, 2026-12-04)
| ID | Criterion | Measured by |
|----|-----------|-------------|
| G0 | Gate: a script outside the Resolve process (`python3` + `DaVinciResolveScript`) obtains a working `resolve` object from the free edition. If this fails, record the exact failure and test in-app script invocation (Workspace ▸ Scripts) before declaring a blocker. | API return values |
| V1 | 3 media pool items imported, each reporting 1920×1080 and 150 frames. | API clip properties |
| V2 | Timeline `main` exists with exactly 3 items on V1 at start frames [0,150,300] relative to timeline start, each 150 frames. | `GetItemListInTrack` |
| V3 | A GUI action (not an API call) changes B's duration from 150. C's start moves accordingly (ripple). A and C keep their source in/out. | API read-back before and after |
| V4 | The manual change persists after save and project close/reload. | API read-back |
| V5 | The programmatic edit appends D at the end of V1 on the **same** timeline (same `GetUniqueId`), with no re-creation. | API |
| V6 | Preservation: after P, A, B and C have exactly the same start, end, duration and source start as the post-M snapshot. | Snapshot diff |
| V7 | Export: MP4 exists; ffprobe reports H.264, 1920×1080, 25 fps; frame count equals the timeline length (±1); full decode with `ffmpeg -v error` produces no errors; it has an audio stream. | ffprobe/ffmpeg |
| V8 | Content: a frame sampled from the middle of each expected segment has the expected source colour at the frame centre (each RGB channel within ±25 of the source). This proves the render reflects the edited timeline. | ffmpeg rawvideo sample |
| V9 | Reopen: after a full Resolve quit and relaunch, the project loads and the V1 structure equals the post-P snapshot. A `.drp` export exists and, re-imported as a new project, shows the same V1 structure. | API |

Overall PASS requires all of G0 and V1–V9. Every run is kept, including failed ones.

## Resource limits
No spend, no installs, no network. One Resolve instance, started by this experiment and quit by
it (`resolve.Quit()` or the GUI, never a pattern kill). Rendering 2 × ~18 s 1080p clips.
Time box: about 90 minutes of agent time. If G0 and the in-app fallback both fail, stop and report.

## Explicitly not tested
Creative quality; real camera footage (codecs, VFR, log/HDR, mixed frame rates); audio mixing;
titles and graphics; colour grading; Studio-only features; FCPXML/OTIO import fidelity into
other NLEs; interrupted-render recovery; performance at real project scale; a human editor's
real workflow.

## Results (2026-12-04, run `20261204-180505`, Apple M4 / 16 GB)
Evidence: `out/run-20261204-180505/` (step result JSON, OTIO exports of each state, `.drp`,
`verify_mp4.json`, `results.json`). The MP4 render and synthetic media are gitignored and
reproducible.

**Outcome: 9/10.** G0 FAILED. V1–V9 PASSED via the in-app fallback the criteria defined.

| ID | Result | Evidence (summary) |
|----|--------|--------------------|
| G0 | **FAIL** | External `python3` → `scriptapp("Resolve")` returned `None` (2 attempts, Resolve fully up). The installed build is the **Mac App Store sandboxed free edition** (`_MASReceipt`, `com.apple.security.app-sandbox`). Fallback: a script placed in the container's `Fusion/Scripts/Utility` and run from Workspace ▸ Scripts gets a live `resolve` object (Python 3.13.7). |
| V1 | PASS | 3 clips, 1920x1080, 150 frames, 25 fps. |
| V2 | PASS | `main`: A 0–150, B 150–300, C 300–450. |
| V3 | PASS* | GUI only: Trim mode, B out-point, Trim ▸ Nudge ▸ Multiframe Left ×10 → B = 100 frames. **That left a 50-frame gap rather than rippling.** It was closed with a second GUI action (Edit ▸ Delete Gaps) → C at 250. *The edit was made by the AI agent through computer-use, not by a human. An attempted mouse drag of the edit point did not register.* |
| V4 | PASS | Save → `CloseProject` → `LoadProject`: B 100 frames, C at 250. |
| V5 | PASS (defect) | D appended at 400 on the same timeline (`cbcd8e83-…`). **Defect:** D is 49 frames, not 50. `AppendToTimeline` `endFrame` is exclusive, and the doc does not say so. |
| V6 | PASS | A/B/C start, end, duration and source start are identical before and after the programmatic edit. |
| V7 | PASS | h264 1920×1080, 25 fps, 449 frames (= timeline), AAC 48 kHz, 18.03 s, clean full decode. Render took 2.8 s. |
| V8 | PASS | Mid-segment centre colours match all 4 segments. The first and last frame of every segment also match (frame-exact cuts). Colour drift is up to ~19/channel (colour management untested). |
| V9 | PASS | After a full app quit and relaunch, the structure is **equal** to the post-P snapshot. The `.drp` (33 KB) re-imports as a new project with an identical V1. |

Failed attempts (kept): render attempt 1 crashed because of a script bug: it called
`SetRenderFormatAndCodec`, but the real name is `SetCurrentRenderFormatAndCodec`. It was fixed
and re-run.
Timeline OTIO exports (`s1/m_raw/p/after_relaunch_main.otio`) are plain JSON and parse with
the stdlib. They captured each state, including the transient gap, so Content Warrior can keep
its own authoritative record of every editor state.

### What this does and does not prove
- **Proven (executed):** on this machine, one real Resolve timeline took a programmatic build,
  then a GUI edit, then a programmatic targeted edit, and the GUI edit survived. It rendered a
  verified 1080p MP4 and reopened intact after an app restart and a `.drp` round trip.
- **Not proven:** unattended operation. **Every script step needed a click on Workspace ▸
  Scripts** (done via computer-use), because external scripting is unavailable in this build.
  A human editor's workflow, real footage, titles/graphics/audio mix, Studio features, FCPXML
  import, and failure recovery are also unproven.
- **Inferred from docs, not tested:** Resolve **Studio** (paid licence; price not checked here) or the
  non-App-Store free download from Blackmagic may allow external scripting (README:
  "Preferences → External scripting using: Local"). Third-party "bridge" scripts already in the
  container's Scripts folder (installed 2026-08-03 by an earlier, separate project) claim a
  loopback listener started once from the Scripts menu. They were **not used or verified**.

## Architecture comparison (for the video-first direction)
| | Native CW editor | Integrate a professional NLE (Resolve) | **Hybrid (recommended)** |
|---|---|---|---|
| What it is | Own timeline model + UI + FFmpeg render | Resolve project is the truth; CW only scripts it | CW keeps an authoritative timeline record (OTIO-like JSON); Resolve is the editing/render engine; FFmpeg verifies |
| Editable by a pro editor | No (we'd rebuild an NLE; spec §16 forbids without need) | Yes | Yes — the `.drp`/Resolve project is the deliverable source |
| Programmatic targeted edits | Full control | Yes (V5/V6) but only via in-app scripts on this build | Same as integration, with CW diffing state via OTIO read-back |
| Verification | FFmpeg | Weak alone | FFmpeg + OTIO snapshots (exp 002 pattern) |
| Cost / effort | Very high | Low | Low–medium |
| Main risk | Scope explosion | Vendor lock-in, scripting access in this build | Bridge/unattended triggering; sync drift if CW model and Resolve diverge (mitigate: Resolve is truth for structure, CW stores read-back snapshots, never blind rebuilds) |
