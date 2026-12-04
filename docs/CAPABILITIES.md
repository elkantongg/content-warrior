# Capability registry

Maturity: planned → experimental → technically verified → production-ready.
"Verified" means verified by an experiment in this repo. Vendor documentation does not count.

## C1 — Static multi-format asset rendering (HTML/CSS → headless Chrome)
- **Maturity:** technically verified, narrowly. One template, one fictional brief, synthetic photo.
  See `experiments/001-static-asset-pipeline/`.
- **Operations verified:** create from a structured JSON spec; PNG export at exact dimensions;
  single-page PDF export; measured layout per slot; targeted revision with a pixel-diff scope
  proof; untouched assets byte-identical; versioned outputs and manifests (sha256); overflow and
  font-fallback guards.
- **Mechanism:** Python 3.13 stdlib + Google Chrome 158 (`--headless`, throwaway profile) +
  ffmpeg/ffprobe 8.1. No installs, no spend, no network.
- **Cost:** about 0.5 s per screenshot on M4. The full suite (8 assets × 4 versions, PNG+PDF+DOM,
  double-rendered PNGs) took 16.7 s. The harness used about 200 MB RSS.
- **Known failure modes:**
  - Rarely (≈1 in 42 observed), a screenshot is taken before an image tile is rastered.
    Mitigation: two consecutive identical renders are required.
  - `scrollHeight` overflow detection gives false positives with display serifs. A line-count
    check is used instead.
- **Status:** no longer the primary direction (video-first, session 2), but still valid.
- **Not verified:** creative quality; real photography (EXIF orientation, large files, colour
  profiles); PDF visual fidelity or print specs (CMYK, bleed, PDF/X); colour contrast over
  imagery; licensing of the macOS system fonts in delivered files; interrupted-render recovery;
  layout rules per format (the 9:16 subhead is too small).

## C2 — LLM runtime (Claude API)
- **Maturity:** planned, **BLOCKED**. There is no API key on this machine. `ANTHROPIC_BASE_URL`
  belongs to the Claude Code harness and is not agency runtime access. A Claude Code or claude.ai
  subscription does not provide programmatic runtime access for the agency.
- **Needs:** founder-created API key, a spend limit set in the Anthropic console, `.env` (gitignored).

## C3 — Editable video timeline round-trip (DaVinci Resolve free + in-app scripts + FFmpeg)
- **Maturity:** experimental, narrowly verified. Exp 002 (run `20261204-180505`), synthetic
  media, one run, 9/10 (G0 failed).
- **Executed and verified:** import clips; build a timeline (API); a GUI trim and delete-gaps
  edit persists across save, close/reload and an app restart; a targeted API append keeps prior
  GUI edits byte-for-byte in the structure (start, end, duration, source in); H.264 1920×1080 25
  fps MP4 render via the render queue (2.8 s for 18 s); ffprobe plus frame-exact per-segment pixel
  checks; `.drp` export and re-import; OTIO timeline export read with stdlib JSON.
- **Mechanism:** Resolve 21.0.3.7 **Mac App Store sandboxed free build** + Python 3.13 scripts
  run from Workspace ▸ Scripts (container `Fusion/Scripts/Utility`). File I/O only under
  `~/Movies` (sandbox entitlement). FFmpeg 8.1.2 for verification.
- **Hard limits found:** external scripting (`DaVinciResolveScript.scriptapp`) returns `None`,
  so every step needs a Scripts-menu trigger. It is **not unattended**. The API's `endFrame` in
  `AppendToTimeline` is exclusive (undocumented). The GUI multiframe trim nudge leaves a gap
  rather than rippling. Mouse drags via background computer-use did not register; menu commands
  did. The colour pipeline is unmanaged (≈19/channel drift on flat colours).
- **Update:** unattended control and 9:16 export are now covered by C4 (exp 003).
- **Not verified:** real footage (VFR/HEVC/rotation),
  titles, graphics, audio mix, colour, interrupted render, a human editor's workflow, FCPXML
  import, performance at real scale.

## C4 — Unattended Resolve control via in-app loopback bridge
- **Maturity:** experimental, verified once. Exp 003 (run `20261204-181620`), 9/9, synthetic media.
- **Verified:** one Scripts-menu click per Resolve session starts `cw_bridge.py`. After that an
  external stdlib client drives build, targeted append, a 9:16 derived timeline, renders, save
  and stop with no GUI triggers. Token auth, 127.0.0.1 only, op whitelist and media-path
  confinement are enforced in code and tested with negative requests. Resolve's UI stays usable
  for GUI edits while the bridge runs, and the bridge reads them live. 16:9 and 9:16 H.264 renders
  are verified frame-exact. A controlled `StopRendering` is reported as `Cancelled`, and its
  leftover stub is detected and rejected.
- **Limits:** a new click is needed after every Resolve restart; the bridge is single-threaded
  (blocked during renders); 9:16 is letterbox only; a cancelled render leaves a stub at the final
  filename; renders are not byte-reproducible.
- **Not verified:** crash or power-loss recovery, real footage, long renders, concurrent
  clients, titles, graphics and brand overlays.

## Present but unassessed (inventory only, not capabilities)
- **DaVinci Resolve 21.0.3** is the App Store sandboxed free build (see C3). The container's
  Scripts folder already holds third-party "resolve_bridge" scripts from an earlier project
  (2026-08-03). They are unverified and were not used.
- **CapCut 9.0, iMovie 10.4.3** are installed. No scripting interface is known; they were not
  tested.
- **Ollama** with `qwen2.5-coder:7b` (a coding model). It is not suitable for creative or
  strategic work and is not a runtime path.
- **PostgreSQL 17 client, SQLite 3.43, Node 24, pnpm, uv** are candidate tooling for project state.
- **Missing:** ImageMagick, Ghostscript/poppler (PDF rasterising), LibreOffice, Docker, MLT/melt,
  FFmpeg `drawtext` (no libfreetype in this build).
