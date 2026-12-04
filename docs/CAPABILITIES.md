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
- **Not verified:** creative quality; real photography (EXIF orientation, large files, colour
  profiles); PDF visual fidelity or print specs (CMYK, bleed, PDF/X); colour contrast over
  imagery; licensing of the macOS system fonts in delivered files; interrupted-render recovery;
  layout rules per format (the 9:16 subhead is too small).

## C2 — LLM runtime (Claude API)
- **Maturity:** planned, **BLOCKED**. There is no API key on this machine. `ANTHROPIC_BASE_URL`
  belongs to the Claude Code harness and is not agency runtime access. A Claude Code or claude.ai
  subscription does not provide programmatic runtime access for the agency.
- **Needs:** founder-created API key, a spend limit set in the Anthropic console, `.env` (gitignored).

## Present but unassessed (inventory only, not capabilities)
- **DaVinci Resolve 21** is installed and its scripting directory exists. Whether external
  scripting works in this edition is unverified. Video is LATER.
- **Ollama** with `qwen2.5-coder:7b` (a coding model). It is not suitable for creative or
  strategic work and is not a runtime path.
- **PostgreSQL 17 client, SQLite 3.43, Node 24, pnpm, uv** — candidate tooling for project state.
- **Missing:** ImageMagick, Ghostscript/poppler (PDF rasterising), LibreOffice, Docker.
