# Experiment 003 — Unattended Resolve control via an in-app loopback bridge

Status: see "Results". Results are filled in only from files under `out/`.

> **Superseded by exp 004 (bridge v2).** An independent review of this code was confirmed: name-based
> project access, no revision or retry contract, unchecked render steps, and `verify_mp4.py` exits 0
> even when `valid` is false. This code is kept as historical evidence only. Use
> `experiments/004-real-footage/`.

## Assumption under test
Exp 002 showed that the editable round trip works, but every step needed a Scripts-menu click.
The App Store sandboxed free Resolve rejects external scripting. The hypothesis here: **one**
Scripts-menu click per Resolve session can start a small in-app bridge that listens on loopback.
After that an external Content Warrior process can drive the whole sequence with no further GUI
interaction. Resolve's UI must stay usable for a human editor while the bridge runs.

## Design (kept minimal, permissions in code)
- `cw_bridge.py` is placed in the container's `Fusion/Scripts/Utility` and started once from
  Workspace ▸ Scripts. It runs a single-threaded HTTP server bound to **127.0.0.1 only**, on a
  random free port.
- Auth: a random 32-byte token, written with its port to `~/Movies/CW-EXP003/bridge.json`
  (mode 0600). Every request must carry it.
- **Whitelisted operations only.** There is no eval and no arbitrary code. Unknown ops are
  rejected. Media paths must resolve under `~/Movies/CW-EXP003/` (no path escape).
- `client.py` is the external driver: plain `python3` stdlib, no Resolve libraries.
- The written bridge is our own. The third-party bridge scripts already in that folder are
  **not** used.

## Inputs
- DaVinci Resolve 21.0.3.7, Mac App Store free build (same as exp 002).
- **SYNTHETIC** media from `../002-editable-video-roundtrip/make_media.sh` (A/B/C 150 frames,
  D 50 frames, 1920×1080 at 25 fps).
- The GUI edit is again made by the AI agent via computer-use, standing in for a human. It is
  not a founder edit.

## Pass/fail criteria (defined before execution, 2026-12-04)
| ID | Criterion |
|----|-----------|
| B0 | After exactly **one** Scripts-menu click, the external client receives an authenticated `probe` response with the Resolve version. No other GUI interaction occurs for any scripted step in the run. Interaction log: computer-use actions are listed in the results. |
| B1 | Requests with a missing or wrong token get HTTP 403. An unknown op is rejected (HTTP 400). A media path outside `~/Movies/CW-EXP003` is rejected. The listener is bound to 127.0.0.1 only (checked with `lsof`). |
| B2 | Via the bridge: project created, A/B/C imported, 16:9 timeline `main` at 0/150/300 with 1920×1080 at 25 fps. |
| B3 | While the bridge is running, a GUI edit (B ripple-shortened to 100 frames, C at 250) can be made in Resolve's UI, and a bridge snapshot taken afterwards sees it. Resolve's UI responds while the bridge is alive. |
| B4 | A targeted bridge edit appends D with **exactly 50 frames** at the end (fixes the exp 002 off-by-one). A, B and C are unchanged from the post-GUI snapshot. The timeline ID is unchanged. |
| B5 | Via the bridge, a 9:16 variant `main_9x16` is derived from the edited `main`. Its V1 structure (names, start, end, source in) equals `main`'s, and its resolution is 1080×1920. `main` is unchanged by the derivation. |
| B6 | Both renders verify with FFmpeg: H.264; 1920×1080 and 1080×1920 respectively; 25 fps; frame count = timeline length ±1; clean full decode; an audio stream; mid-segment centre colours match the source (±25/channel) for all 4 segments. |
| B7 | Controlled interruption: a render stopped mid-way via `StopRendering` is reported by the bridge as not Complete. Any leftover file is detected, by ffprobe failure or a frame count below the timeline length, and is not accepted. A re-render then passes the B6 checks. *(This is an API stop, not a crash or power loss.)* |
| B8 | `stop` op: the bridge returns, the port closes, Resolve keeps running, and the project reopens with the final structure. |

Overall PASS requires all of B0–B8. Every run is kept, including failures.

## Limits
No spend, installs or network beyond loopback. One Resolve instance, started and quit by this
experiment. Renders: ~3 × 18 s clips. Client timeout is 600 s per op. Time box is about 90
minutes.

## Not tested
Real footage; titles, graphics, brand overlays and smart reframing (a 9:16 variant here is
letterbox/fit, not a creative reframe); audio mix; crash or power-loss recovery; multiple
concurrent clients; running across a Resolve restart without a new click.

## Results (2026-12-04, run `20261204-181620`, Apple M4 / 16 GB)
Evidence: `out/run-20261204-181620/`: `calls.jsonl` (every bridge request and response),
`bridge.log`, `verify.jsonl`, `lsof_listen.txt`, `after_stop.txt`, `renders.sha256` and
`results.json`. MP4s are gitignored.

**Outcome: 9/9 PASS** on the criteria above. One sub-attempt failed (B7 attempt 1) and is kept.

| ID | Result | Evidence (summary) |
|----|--------|--------------------|
| B0 | PASS | One Scripts-menu click; authenticated probe 4 s later. **19 requests** in session 1 (build, append, derive, 6 renders, save, stop) with **zero GUI triggers**. The only other GUI use was the manual edit under test (B3) and quitting. |
| B1 | PASS | Wrong token → 403, empty token → 403, `exec_python` → 400 unknown op, `../../Desktop/…` and `/etc/hosts` → 400 denied. `lsof`: listening on `127.0.0.1:49198` only (process `fuscript`, a child of Resolve). |
| B2 | PASS | `main` at 1920×1080, 25 fps: A 0–150, B 150–300, C 300–450 (2.4 s round trip). |
| B3 | PASS | The UI accepted clicks and menu commands while the bridge was alive. A bridge snapshot saw the live GUI trim (B = 100) and then the gap closed (C at 250). The gap behaviour is the same as in exp 002. |
| B4 | PASS | D appended at 400–450, **exactly 50 frames** (exp 002 off-by-one fixed). Same timeline ID; A/B/C unchanged. |
| B5 | PASS | `DuplicateTimeline` + `useCustomSettings` → `main_9x16` at 1080×1920 with identical V1 cuts. `main` is unchanged. |
| B6 | PASS | `main_16x9.mp4` 1920×1080 and `main_9x16.mp4` 1080×1920: h264, 25 fps, 450 frames, AAC, clean decode, 12/12 colour samples each, with first and last frame of every segment frame-exact. 9:16 is **letterbox** (top band black), not a reframe. ~3 s per render. |
| B7 | PASS | Attempt 1 (stop at ≥30 %): **interruption not achieved**, because the 2.8 s render finished before the poll saw 30 % (output complete and valid). Attempt 2 (stop at first poll): job `Cancelled` after 0.89 s and left a **3.7 KB stub with the final filename**, which ffprobe exits 0 on but which has no video stream, so it was rejected. A re-render passed all B6 checks. |
| B8 | PASS | `stop` → listener closed, `bridge.json` removed, no `fuscript` left, Resolve still running. In a fresh Resolve session (quit, relaunch, one click), `main` and `main_9x16` snapshots were **equal** to the final states. |

### Findings that change how Content Warrior must work
- **One click per Resolve session is the floor** on this build. The bridge does not survive a
  Resolve restart. This needs founder (or computer-use) action at session start, so Resolve is
  a local, attended-start engine, not a headless server.
- **Never accept a render on file existence or on the job status alone.** A cancelled job
  leaves a stub at the final filename. FFmpeg verification is mandatory.
- Renders of the same timeline are not byte-identical (different sha256, identical size). Verify
  by content, not by hash.
- `AppendToTimeline` `endFrame` is exclusive, now confirmed. The GUI multiframe nudge leaves
  gaps.
- Not proven: real footage, crash or power-loss recovery (only an API stop), concurrent clients,
  long renders (the bridge is single-threaded, so it is busy for the whole render), and real
  brand overlays or reframing.
