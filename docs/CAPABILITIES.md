# Capability registry

Maturity: planned → experimental → technically verified → production-ready.
"Verified" means verified by an experiment in this repo. Vendor documentation does not count.
Evidence labels: **experimentally verified** (an experiment in this repo, with evidence) ·
**independently reviewed** (an outside review read the code/evidence) · **untested** ·
**blocked** · **proposed**. None of them implies production readiness.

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

## C2 — LLM runtime (operational AI access)
- **Maturity:** planned, **BLOCKED** on a founder spend decision. Nothing is implemented.
- **Investigation (2026-12-05, docs only, no sign-ups, no spend, no data sent):**

| Option | Access condition | Cost | Privacy | Verdict |
|--------|------------------|------|---------|---------|
| Claude API (Console key) | Separate Console account and API key; prepaid credits; usage tiers with a monthly spend cap, plus optional per-workspace spend limits | Pay per token (cached skill table 2026-11-03: Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 per MTok in/out; verify live before spending) | Commercial API terms | **Viable, recommended path.** Needs a founder key and a cap |
| Claude Pro/Max subscription | A subscription does **not** include API/Console access. Third-party apps (including Agent SDK products) may not use claude.ai login or subscription limits | n/a | n/a | **Not a runtime.** The dev harness's credentials must not be reused |
| Gemini API free tier | Google account; low rate limits | Free | **Free-tier prompts and outputs may be used to improve Google products, and humans may review them**, so it is unsuitable for client material | Only for non-confidential tests; enabling billing changes the data terms |
| Local Ollama `qwen2.5-coder:7b` | Installed | Free | On-device | A coding model. Not fit for creative or strategy work. Larger local models need a download (approval) and 16 GB RAM limits size |
| Deterministic code | n/a | Free | Local | Covers everything built so far (rough cut, verification) |

  Sources: Claude Help Center article 9876003 (subscription vs API billing); Claude Code
  legal-and-compliance and Agent SDK overview (no subscription login for third-party products);
  Claude platform rate-limits and spend-limits docs; Gemini API Additional Terms (unpaid-service
  data use). Policy pages change, so re-check before deciding.
- **Needs:** a founder-created Console API key, a monthly spend limit set in the Console, and
  `.env` (gitignored). Enforce per-task token/time/retry limits in code. The Console cap is the
  only hard cap; code limits are best-effort.

## C3 — Editable video timeline round-trip (DaVinci Resolve free + in-app scripts + FFmpeg)
- **Maturity:** experimental, experimentally verified (narrow), independently reviewed (the review led to C4 v2). Exp 002 (run `20261204-180505`), synthetic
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
- **Not verified:** real footage (synthetic VFR/HEVC/rotation fixtures covered by exp 004),
  titles, graphics, audio mix, colour, interrupted render, a human editor's workflow, FCPXML
  import, performance at real scale.

## C4 — Resolve bridge (unattended control after one click per session), v2
- **Maturity:** experimental, **experimentally verified** by exp 003 (v1, 9/9) and exp 004
  (v2, 13/13 on final attempts, 5 failed attempts kept). The v1 code was **independently
  reviewed**, and its findings were fixed in v2 (`experiments/004-real-footage/cw_bridge.py`).
  Media is synthetic in both experiments.
- **Verified (v2):** one Scripts click per Resolve session; loopback only; header token checked
  before reading the body; per-op schema, 64 KiB body limit, 411/413/405 handling, stalled
  sockets dropped after 10 s; **project registry** (bridge-issued ids, no name-based access, never
  switches away from a project it did not create); **expected-revision conflict detection**
  (409); **request-id journal** (identical retries replay; the revision check is the backstop);
  render enforcement (each API step checked, `completed` only on Complete/100 %, timeline
  re-checked after render); **staging-only output**, with `publish.py` promoting a file only after
  `verify_export.py` (exit-code contract) and fixture content checks pass, atomically and with no
  overwrite; file-polled cancel and `max_seconds` inside the single thread. Survives a GUI project
  close and reopens by registry identity after a Resolve restart.
- **Heterogeneous fixtures (synthetic):** 25p/29.97p/30p/50p, HEVC, portrait, rotation metadata
  (honoured upright), no audio, VFR (read as 24 fps CFR; sync unverified). 16:9 and 9:16 are
  fit/letterbox, not reframes.
- **Limits:** a click is needed after every Resolve restart (and after a bridge code change);
  HTTP requests wait during a render; revision coverage excludes grades, Fusion, transitions,
  audio levels and effects; there is a small check-to-mutate race window; same-user processes can
  read the token or cancel renders; `GetIsTrackEnabled` is wrong on non-current timelines (worked
  around).
- **Untested:** real founder footage, HDR/HLG/Dolby Vision, real VFR sync, long renders,
  crash or power-loss recovery, concurrent clients, titles, graphics, brand overlays, smart
  reframing, a human editor (all GUI edits so far were made by the agent via computer-use).

## Present but unassessed (inventory only, not capabilities)
- **DaVinci Resolve 21.0.3** is the App Store sandboxed free build (see C3). The container's
  Scripts folder already holds third-party "resolve_bridge" scripts from an earlier project
  (2026-08-03). They are unverified and were not used. `cw_bridge.py` (v2) is now installed in
  both container Scripts/Utility folders.
- **CapCut 9.0, iMovie 10.4.3** are installed. No scripting interface is known; they were not
  tested.
- **Ollama** with `qwen2.5-coder:7b` (a coding model). It is not suitable for creative or
  strategic work and is not a runtime path.
- **PostgreSQL 17 client, SQLite 3.43, Node 24, pnpm, uv** are candidate tooling for project state.
- **Missing:** ImageMagick, Ghostscript/poppler (PDF rasterising), LibreOffice, Docker, MLT/melt,
  FFmpeg `drawtext` (no libfreetype in this build).
