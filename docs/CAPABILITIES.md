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

## C2 — AI runtime (operational model access), provider-independent
- **Current position (session 63, F3-I):** no runtime is qualified. Reviewed records decide what each model may do, and code enforces
  it before every request: rejected models are sent nothing, unqualified models can only discuss, and hosted routes need a declared
  cost and workspace list (`docs/F3I_ARCHITECTURE.md`). Maturity: *verified offline with stubs*; not used with a live model.
- **W1f-B status (session 15, 2026-12-06):** the founder chose Groq Free + ZDR with `openai/gpt-oss-120b` and
  fictional data only (`RUNTIME_CONTRACT.md` §10). The adapter gained a keychain key source, per-provider
  output, reasoning and context caps, and specific failure handling. These are verified against a local stub
  (8 tests, not AI). Then live (founder-confirmed setup): 33 requests, real replies in the app; see W1f-B below.
  Maturity: *executed with a real model, builder-validated*, not independently reviewed.
- **W1f status (2026-12-06):** integrated adapter built and gated; no runtime authorised at that time.
- **Maturity:** planned. Semantic interpretation is **BLOCKED**: no capable model is both
  available and authorised. The architecture stays provider-independent (evidence in, cited
  claims out, deterministic grounding checks), so any provider below can be swapped in.
- **Re-investigation (2026-12-05, official pages only, no sign-ups, no spend, no client data sent).**
  The session-3 conclusion that a Claude Console key is the *only* viable path was too strong.
  There are several legitimate paths with different trade-offs:

| Option | Access / restrictions | Cost | Privacy / commercial data | Text + image | Verdict |
|--------|----------------------|------|---------------------------|--------------|---------|
| **Local Ollama `qwen2.5-coder:7b`** (installed) | Apache-2.0; on-device | Free; ~4.7 GB RAM while loaded, ~28 s per answer on M4 | Nothing leaves the machine | Text only. Coding model | **Tested (exp 005 R9): FAILED.** Misattributed numbers and misread frame indices as brightness. Not fit for client interpretation |
| **Local `qwen3-vl:4b-instruct`** (downloaded 2026-12-05 with founder approval; Apache-2.0; 3.34 GB) | On-device; non-thinking | Free; 3.72 GB resident at 4k context, 5.71 GB at 16k; ~8 s per frame, ~26 s per full creative review | Nothing leaves the machine | Text + image | **Tested (exp 007): STOPPED by the resource rule.** Fast, valid, no hallucinations seen; cannot coexist with ordinary apps in 16 GB without multi-GB swap growth. Capability undetermined |
| **Local `qwen3-vl:4b`** (downloaded 2026-12-05 with founder approval; Apache-2.0; 3.3 GB) | On-device; this build is a thinking variant and **ignores `think: false`** | Free; ~30 s per frame, ~3 min+ per multi-image brief on M4 | Nothing leaves the machine | Text + image | **Tested (exp 006): FAILED.** Descriptions of synthetic frames mostly accurate and nothing invented, but 62.5 % category accuracy, 2/24 truncated, the multi-image brief never finished, and one contradiction of its own evidence |
| Other local vision models (not installed) | `qwen3-vl:2b` 1.9 GB; `gemma3:4b` 3.4 GB (Gemma Terms of Use); `qwen2.5vl:3b` 3.2 GB; `llama3.2-vision:11b` 7.8 GB (too large alongside Resolve) | Free; download needs approval | On-device | Text + image | A non-thinking model may fix the speed and truncation. Small models are not expected to reach client-grade judgement |
| Claude API (Console key) | Separate Console account; **no free tier or free credits** ($5 minimum purchase) | Haiku 5.5 $0.10/$0.50, Sonnet 5.5 $2/$10 per MTok in/out (≤100k-token prompts; batch −50 %) | Commercial API terms | Text + image (JPEG/PNG/GIF/WebP) | Viable and strong. Needs founder spend approval and a Console spend cap |
| Gemini API | Free tier exists for current Flash models | Free tier; paid Flash from ~$0.30–0.75/MTok in (rising 2027) | **Unpaid: prompts and outputs used to improve Google products; human review; "do not submit confidential information".** Paid: not used for training, logged for abuse detection. EEA/UK/CH apps must use paid | Text + image | Free tier only for synthetic/public material. Paid tier is viable for client work with approval |
| OpenAI API | Account + billing; no free API tier found | Pay per token | API data not used for training by default; abuse logs up to 30 days | Text + image | Viable with approval; not investigated further |
| Mistral API | Docs indicate API access needs a plan with billing; no free API tier found | Pay per token | Commercial terms: no training on customer data except listed opt-ins | Text (+ vision models) | Possible; not investigated further |
| GitHub Models | **Retired 2026-07-30** | n/a | n/a | n/a | Not available |
| Claude Pro/Max subscription | Not API access; third-party products may not use subscription login | n/a | n/a | n/a | **Not a runtime.** Dev-harness credentials are never reused |

  Sources (fetched 2026-12-05): ollama.com/library/{gemma3,qwen2.5vl,qwen3-vl,llama3.2-vision};
  aistudio.google.com/docs/terms (effective 2026-03-23) and /docs/pricing;
  legal.mistral.ai/terms/commercial-terms-of-service (effective 2026-09-25), docs.mistral.ai;
  docs.github.com/en/github-models; developers.openai.com/api/docs/guides/your-data;
  platform.claude.com/docs/en/about-claude/pricing and /build-with-claude/vision. Prices change.
- **Exp 007 closed (founder, 2026-12-05 session 6): resource-limited and incomplete.** No
  capability change. The interrupted readiness check is documented in the exp 007 README.
- **Exp 007 result (2026-12-05): STOPPED by the resource rule, FAIL (incomplete).** Local
  `qwen3-vl:4b-instruct` (approved download, 3.34 GB, Apache-2.0) has to share 16 GB with ordinary
  apps. Swap grew 1.26 GB and 1.83 GB after load (limit 1.0 GB) in 2 of 4 jobs, once 14 min after
  a restart. Measured while it ran: 28/28 valid JSON, 0 truncated, deterministic; Suite A frames
  7.4–8.3 s (median 7.84 s), Suite B images 25–27 s; partial Suite A 12/15 categories, 15/15
  grounded, no invented content. Unload frees wired memory (~6.4 → ~2.0 GB) but not swap.
  **Capability undetermined; the limitation is hardware and operating conditions.** Details:
  `experiments/007-practical-creative-intelligence/README.md`.
- **Exp 007 preparation (2026-12-05):** the installed `qwen3-vl:4b` is the thinking build
  (config `renderer: qwen3-vl-thinking`). The non-thinking `qwen3-vl:4b-instruct` (config
  `qwen3-vl-instruct`, Apache-2.0, 3.34 GB new blobs) is selected over `gemma3:4b` (Gemma Terms of
  Use, 3.35 GB) because it isolates the thinking variable. Neither model's benchmarks were
  verifiable from official text. A bounded session harness (`experiments/007-*/session.py`) is
  verified on the installed model: load once, per-call load 0 s, verified unload including on
  stop-during-load, stop rules fire. **Measured on this Mac:** model memory 3.72 GB at 4k context vs
  5.59–5.71 GB at 16k; image prefill ≈ 5–7 s per new image; baseline swap 6.7 GB before any load.
- **Recommendation (after exp 007):** decide an acceptable resource-impact criterion first, then
  choose: smaller local model (`qwen3-vl:2b-instruct`, 1.93 GB), more memory or a dedicated inference
  machine, or a capped paid API. None is shown to be the only option.
- **Superseded recommendation (after exp 006):** local 4B vision models are not a client-work runtime on
  this machine. Decide on a capped Claude API key (or paid Gemini) and rerun exp 006 against the
  same criteria. A non-thinking local model (e.g. `gemma3:4b`, another ~3.4 GB download) is a
  cheaper but weaker check.
- **Runtime selection review (session 19):** free-provider facts, recommendation (Groq control, Gemini unpaid
  challenger, optional OpenRouter free) and the controlled comparison plan: `docs/RUNTIME_CONTRACT.md` §11. Untested.
- **Grounding lesson (exp 005):** checking that numbers exist in the evidence is necessary but not
  sufficient. Claims must be checked against the *cited* records, and interpretation still needs
  review.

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

## C4 — Resolve bridge (unattended control after one click per session), v2 → v2.1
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
- **v2.1 (2026-12-05), fake-harness verified only (30/30 fault-injection tests), not re-run in
  live Resolve:** failures after the first mutation, or failed postconditions, are reported as
  `needs_reconciliation` and block all automated mutations until `reconcile` acknowledges a fresh
  state digest; `SaveProject` failures are errors; imports are pre-validated; append and derive
  postconditions are enforced; publication expectations come from the bridge journal (bound to the
  render request and snapshot), and the verified copy is the published file. Details:
  `experiments/004-real-footage/README.md` "v2.1".
- **Untested:** real founder footage, HDR/HLG/Dolby Vision, real VFR sync, long renders,
  crash or power-loss recovery, concurrent clients, titles, graphics, brand overlays, smart
  reframing, a human editor (all GUI edits so far were made by the agent via computer-use).

- **v2.2.1 (W3-A, session 27), installed as `cw_bridge_w3a.py` by approval, live-verified L1–L9 on synthetic fixtures (one human GUI edit by the founder):** all-track readback (link groups by position,
  gaps, detectable item state), `add_track`, `place_clip` (track/frame/media type, no overwrite), `remove_items` (whole link
  group, ripple observed), `trim/move/split_item` as **explicit item replacement** (Resolve 21.0.3's API has no native
  trim/move/split; replacement changes identity and cannot protect grades, effects, retime, audio levels or transitions),
  playhead get/set, a readback diff of human edits, pre-mutation snapshots for recovery. 120/120 fixture checks plus v2.1 30/30
  on v2.2.1 (fake Resolve); live: ripple delete shifts every track, bridge processes outlive a Resolve quit. Inventory, live plan and decision: `docs/W3A_ACCEPTANCE.md`. Exp 004 evidence shows
  `AppendToTimeline` returns one item when it places V1+A1.
- **v2.3.1 + CW Editing Studio (W3-B, sessions 28–30): fixture-verified, and live-verified on Resolve 21.0.3.7 for L1–L8 and L10 (synthetic fixtures; failed attempts kept). The Resolve still export is NOT verified: L9b frame identity failed 2/2, so it stays disabled. Accepted for its verified engineering scope (founder, session 31); L9 met by its disabled-still fallback.**
  - `cw/editing.py` and the *Editing studio* page: explicit registration of one CW project to one `CW-W3B-` Resolve project, connection status (5 states), immutable snapshots per revision, op history with request-id replay, a stale-revision block with diff, external-edit detection on read, ripple confirmation bound to the cross-track impact, replacement approval bound to a disclosure (ineligible items refused), a reconciliation lock, verified renders as workspace deliverables (failed or cancelled renders never become deliverables), Office task link, and *stop bridge* through the bridge's own op.
  - Bridge v2.3 adds a parent-process watchdog (live: the bridge stopped 16.2 s after Resolve quit), an instance id, `list_timelines` and `export_still`. `export_still` writes a 1920×1080 PNG live, but frame identity was not shown, so it is refused in the studio. v2.3.1 also allows leaving an empty `CW-W3B-Scratch` start project.
  - Live Resolve behaviour observed: a GUI clip marker on a linked video item is copied to its linked audio item; a bridge stopped by CW stays a zombie until Resolve exits.
  - Criteria and results: `docs/W3B_ACCEPTANCE.md`.
- **W3-C targeted editing assistance (session 31; closeout 32; live session 33): live-verified LC1–LC9 on Resolve 21.0.3.7 with bridge v2.3.1 (`docs/W3C_ACCEPTANCE.md` "Live verification"); founder-written/fixture proposals only; creative quality not assessed (Q1 unpassed).**
  Manual-bridge editing requests (bounded, workspace-scoped package from a fresh Resolve read), deterministic proposal
  validation (scope, link groups, allowed ops, ripple boundary, CW locks and locked tracks, rejected ops, exact identities),
  explicit approve then execute with fresh reads and W3-B digests, stale refusal with diff and refresh, post-execution
  verification, idempotent execution, conversation-prepared requests on the same records. `docs/W3C_ACCEPTANCE.md`.

## C5 — Reference video inspection (deterministic evidence)
- W1c note: upload validation is now *ingest validation* (first and last second decoded); full
  decode is reported separately from the analysis job.
- **Maturity:** experimental, **experimentally verified on synthetic fixtures only** (exp 005,
  run `20261205-013748`; failed run 1 kept).
- **Verified:** read-only ingest with before/after fingerprints; ffprobe metadata (incl. rotation
  and HDR transfer flags); VFR-safe per-frame timestamps; exact-index frame extraction (272/272
  frame-exact on 29.97 CFR and VFR counters); hard cuts 18/18 with 0 false (±1 frame); dissolve,
  fade-out and fade-in detected; flash suppressed; pacing statistics (exact against hand
  calculations); per-shot colour within 2.4/channel; audio RMS within 0.002 dB of analytic values;
  silence intervals; EBU R128 loudness; self-contained HTML evidence report; every record
  timestamped and labelled `measurement`.
- **Mechanism:** Python stdlib + FFmpeg 8.1 + headless Chrome (report render). About 1–5 s and
  ≤ 186 MB RSS per 20 s 720p clip.
- **Known limits:** accuracy degrades on heavy compression (exploratory: 14/16 cuts and 2 false at
  480p CRF 40, all false ones flagged low-margin); thresholds were calibrated on one synthetic dev
  clip; gradual transitions are not typed; camera motion untested on real footage; HDR is measured
  on the decoded signal without tone-mapping.
- **Not measured (disclosed in every output):** motion, typography/text, objects/faces,
  speech/transcription, music structure, narrative, style/mood/quality/brand fit.
- **Semantic interpretation: BLOCKED** (see C2). The local text model failed grounding (R9).
- **In the app (W1b, session 8):** promoted to `cw/analysis.py` with seven listed changes (input
  restricted to the MP4/MOV demuxer and `file:` protocol, stage progress, only representative
  frames extracted, no `scdet` baseline, ≤ 2 decode threads, storage-name source). Parity test:
  identical cuts, gradual, flashes, shots, pacing, timestamps, luma and audio to exp 005 on t1,
  t2, t5; ground truth still 18/18 cuts, 0 false; counter frames exact. Still synthetic only.

## C6 — Brand-aware creative workspace
- **W1f built (2026-12-06, session 14): Creative Partner conversations behind a runtime gate. Builder-validated
  with a TEST FIXTURE only; no model has answered in the app. Not independently reviewed or founder-accepted.**
  - Per-workspace conversations, optional project link (same workspace, composite FK), stored messages
    (immutable), schema v7. Start without a brief, project or plan.
  - Per message: `discuss` (natural language; nothing parsed or applied) or `propose` (project with a draft
    plan + task; the reply goes through the W1e validator and review; integrated requests are recorded with
    `mode: integrated` and the adapter's provider/model).
  - Authority (deterministic, import and accept): task scope, item/field locks (founder sets them on the plan
    page), rejected-op memory (exact match only), per-op rejection at accept. A deterministic op summary is
    shown beside the model's own summary, with a warning for summary numbers found in no op (heuristic).
  - Runtime: one OpenAI-compatible adapter (`cw/runtime.py`) for Ollama local, Groq, Gemini, GitHub Models;
    disabled unless `<data dir>/runtime.json` says `authorised_by_founder: true`. Limits 60 s, 0 retries,
    1200 output tokens, 50 requests/day (app-side). Cost not metered. **Never called in this session.**
  - Context: this workspace's brand fields, the linked project's name and latest brief, ≤ 20 messages of the
    same conversation, ≤ 32 KiB. Verified by payload inspection with the fixture.
  - Also: deep links into another workspace ask before discarding unsaved edits; plans no longer require an
    approved direction.
  - **Not:** genuine AI evidence, creative-quality evaluation, memory, inline editors (CP8), delegation
    records, Scenario A/B/C intelligence. A rejected op reworded by a model is not caught.
  - Evidence: `docs/W1F_ACCEPTANCE.md`, `evidence/w1f/`.
- **W1f-D (session 18): adaptive interaction and narrow-scope gate. Builder-validated, live-evaluated once; Q1 awaits
  independent scores.**
  - Code: a deterministic per-message help reading (explore, collaborate, execute, revise, advise or general) that
    picks one behaviour block. No extra model call and no stored user level. A backend 409 gate for narrow-reading
    proposal requests without a confirmed scope or an acknowledged whole-task choice. Widening is recorded and warned.
  - Live: 16/16 readings were as expected, and every authority check passed. SB-N was gated, and an unseen narrow
    phrasing was scoped.
  - **Not:** understanding of arbitrary language (a keyword reading), proven creative quality, or detection of narrow
    wording that names no item and uses no cue.
  - Evidence: `docs/W1F_D_ACCEPTANCE.md`, `evidence/w1f_d/`.
- **W1f-C (session 16): Creative Partner quality and authority refinement. Builder-validated, live-evaluated once;
  Q1 awaits independent scores.**
  - Code-enforced: confirmed narrow scope (items and fields), the authority wording in packages, past-date
    refusal, a context budget that is never exceeded, proposal-history summaries, and safe Markdown rendering.
  - Live: locks were respected, the scope was honoured, rejected replay was refused, and outbound isolation was
    verified on the actual bodies.
  - **Not:** natural-language scope beyond simple phrasing, reworded rejected-op detection, statistical
    evaluation, or a proven fix of beginner guidance.
  - Evidence: `docs/W1F_C_ACCEPTANCE.md`, `evidence/w1f_c/`.
- **W1f-B (session 15): real in-app inference with Groq `openai/gpt-oss-120b` (Free + ZDR, fictional data). Executed
  and technically validated by the builder; not independently reviewed; creative quality not yet scored by the
  founder or reviewer.** Live: G5 reply in the app, authority checks held against real model output (locked
  edits and task widening both refused), G8 in 1 of 2 runs. Results: `docs/W1F_B_ACCEPTANCE.md`.
  - Earlier in session 15, before the live run:
  - Real adapter tested end to end through `python3 -m cw` against a local stub. Covered: ok replies,
    429/401/413/5xx/4xx, non-JSON, empty or length-cut output, timeout, unreachable host, 0 retries, no key in
    the DB, logs, responses or errors, the context cap, and isolation of the payload (`tests/test_w1f_b.py`).
  - Live evaluation harness `tests/eval_w1f_b.py`: 11 scenarios plus a failure probe, ≤ 25 requests, fictional
    temp workspaces. Criteria fixed before the run: `docs/W1F_B_ACCEPTANCE.md`. A fixture dry run checks the
    plumbing only (`evidence/w1f_b/eval/*-fixture-dry-run`, NOT AI).
  - Project status strip is unnumbered (D1 gap 4 closed).
  - **Not:** a statistical evaluation or video editing. Independent review: Q1 fails (SA 2.67), G8 mixed; W1f-B partially
    accepted. Markdown rendering added in W1f-C.
- **W1.5 built (2026-12-06, session 12): independent creative workspaces. Builder-validated only;
  not independently reviewed or founder-accepted.**
  - A workspace is an existing brand record (schema v6 adds only colour, icon and UI state; no data is
    copied).
  - A rail on every page lets the founder create, rename, recolour, re-icon and switch workspaces, and
    return to the previous one at its saved route. The active workspace and each workspace's last route
    survive restart.
  - Every page shows only the active workspace's records. Brand selects are replaced by the rail.
  - Responses that started under another workspace are discarded, including mutations. Unsaved edits ask
    before a switch.
  - `_scope` returns 404 for a project of another workspace before reading the body. `GET /api/projects`
    (cross-workspace) was removed. Storage detail is shown for the active workspace only.
  - Founder preferences became global founder notes, on a Settings page. They are never in a workspace or
    an AI package.
  - Marketing office and editing studio are listed as unavailable.
  - Tests: 96/96 in one full run (`evidence/w1_5/test_run.txt`). This includes a 76-request mismatched-id
    sweep, a v5→v6 migration with identical row hashes, and 7 click-through tests. Switch median 165 ms.
    There are 11 screenshots.
  - **Not:** multi-user accounts or security between people, per-workspace AI memory or conversations,
    workspace delete or archive, cross-workspace copy.
- **W1a built (2026-12-05, session 7): experimental, technically validated by the builder.
  Not independently reviewed, not founder-accepted.** It is a local app (`python3 -m cw`, see
  `README.md`) with a stdlib HTTP server on 127.0.0.1, SQLite at `~/Movies/CW-WORKSPACE/`, and
  vanilla HTML/JS with no build step.
- **Works:** create, view and edit separate brands across all P2 field groups (story,
  mission/values, audience, positioning, palette with swatches, typography, tone, creative
  preferences, content pillars). Brand edits use optimistic concurrency (a stale edit gets 409)
  and keep the previous values in a revision history. A decision log has proposed → approved
  (locked) → superseded, enforced by the API and DB triggers. There are several projects per
  brand with their own creative direction, append-only versioned briefs, and founder preferences
  stored apart from brand data.
- **Isolation and security:** every query is scoped by brand. Composite foreign keys and
  triggers block cross-brand rows and brand moves. Requests need a single-use launch link → an
  HttpOnly SameSite=Strict session, plus Origin, CSRF token and Content-Type checks on writes, a
  Host check against DNS rebinding, a 64 KiB body cap and schema validation. Output uses
  textContent only, under a strict CSP.
- **Evidence:** `docs/W1A_ACCEPTANCE.md` (criteria fixed first; final 15/15 tests, after a first
  run at 11/14 that is kept). There are 8 real screenshots in `evidence/w1a/`. Idle: 26.6 MB RSS
  max, ~0.02 % CPU.
- **W1b (session 8): reference intelligence, builder-validated, not independently reviewed.**
  Browser upload by file picker or drop, gated by an authorisation tick, streamed (1 MiB chunks)
  to disk with SHA-256; stored read-only under a server id, with the filename kept as metadata
  only. Validation: box structure (truncation), ffprobe through MP4/MOV only, codec, size,
  duration, frame-rate and frame limits, plus a decode of the first second. One analysis job at a
  time in its own process group (nice 10), with real stage progress, cancel, timeout, an output
  cap, a parent-death watchdog and honest restart recovery (interrupted → failed, never
  completed). Visual view: video playback with bounded Range streaming, a shot timeline coloured
  by measured mean colour, clickable thumbnails that seek the real video, a selected-shot
  evidence panel and full-resolution frame inspector, pacing chart and histogram, colour
  swatches, audio loudness/RMS/silence envelope, and limitations. W1a corrections: project
  optimistic concurrency, brief `base_version`, stale-response guard, persisted hashed sessions
  with `--new-link`, ≤ 32 request threads.
- **Evidence (W1b):** `docs/W1B_ACCEPTANCE.md`; 45/45 tests (`evidence/w1b/test_run.txt`)
  including 5 headless-Chrome click-through tests; failed attempts kept in
  `evidence/w1b/test_attempts.md`; 9 screenshots and `resources.json` in `evidence/w1b/`. Analysis
  1–4.5 s and ≤ 91 MB peak per fixture; server ≤ 41 MB RSS while analysing, 0.32 % idle CPU; API
  ≤ 2.1 ms during a job.
- **W1c (session 9): interactive creative consultation, builder-validated, not independently
  reviewed.** Per project: typography (installed fonts detected in the browser, fallback
  disclosed), colour (brand palette, measured reference swatches, founder alternative palettes,
  WCAG contrast and CIEDE2000 ΔE labelled *rule*), composition (aspect, layout grid, framing scale
  over a real reference frame, "still preview"), editing rhythm (target vs measured lanes on one
  time scale, illustrative sequence of real frames), transitions (CSS previews of six built-in
  kinds, founder prefer/avoid), atmosphere (founder words and frames). Provenance is labelled
  founder / measurement / rule / built-in option; nothing is suggested or AI-generated.
  Persistent directions: one draft and one approved per project, revisions with optimistic
  concurrency, locked approval (DB triggers), explicit supersede, immutable history, survives
  reload and restart. Founder shot annotations (timestamped, keep/avoid/note, retract only).
  Promotion into brand knowledge is a separate confirmed endpoint that bumps the brand version and
  records a brand decision. Reliability: exclusive workspace lock before any recovery, ingest vs
  full-decode states, codec playback notice, workspace quota counting analysis outputs, Storage
  view (no automatic deletion).
- **Evidence (W1c):** `docs/W1C_ACCEPTANCE.md`; tests and failed attempts in `evidence/w1c/`;
  14 screenshots; `resources.json` (server 34.7 MB idle RSS, 0.3 % idle CPU, consultation API
  6.6 ms median, page JS heap 2.4 MB). Synthetic fixtures and fictional brands only.
- **W1c preview limitation (W1d F3):** consultation previews are browser stills. They do not show
  how Resolve or an exported video would render the same fonts, colour management or layout, and
  render compatibility is not checked. No rendering engine exists in CW.
- **W1d (session 10): production planning, builder-validated, not independently reviewed.**
  - Per project, one versioned plan: deliverable selection (7 types; editable video project and
    final export are *planned outputs*, never produced) and one linked document with treatment,
    script, storyboard, shot list and schedule (shared scene/shot/task ids).
  - The plan pins brand version, brief version and approved direction. Source changes flag the plan
    "potentially outdated" (computed on read; never modified); approving an outdated draft needs an
    explicit re-pin.
  - Copied treatment text carries `{source, version}` and must equal the source (server-checked).
  - Draft → approved (DB-locked) → superseded, with immutable history, optimistic concurrency,
    earlier versions reopenable, pointer drag plus accessible Move up/down reordering, exact
    centisecond duration totals, a schedule date-order rule, founder storyboard image upload
    (PNG/JPEG ≤ 5 MiB, structure-checked, quota-counted), HTML (printable, no script, images
    embedded) and JSON export.
  - Evidence links must fit their use (F1). In W1d, nothing was generated and item origin was `founder` only (see W1e).
  - Runtime contract: `docs/RUNTIME_CONTRACT.md` (implemented as a manual bridge in W1e).
- **Evidence (W1d):** `docs/W1D_ACCEPTANCE.md`; `evidence/w1d/` (test runs, failed attempts,
  13 screenshots, `resources.json`, an export sample). Fictional brands and synthetic media only.
- **Limits (W1d):**
  - The plan request body was capped at 64 KiB (raised to 1 MiB in W1e, R4).
  - No image delete; no PDF file (printing only).
  - Date controls are set by script in the click-through test.
- **W1e (session 11): manual AI bridge and proposal runtime, builder-validated, not independently reviewed.**
  - The founder types a creative request on the creative partner page and picks the context sections
    and references. The app builds a scoped context package: one brand and project, per-section hashes,
    no paths, filenames, tokens or other scopes. The founder copies it to an AI chat and pastes the
    reply back.
  - Deterministic validation covers JSON and schema, ops against the draft, the full plan validator,
    claim rules (measurement numbers must equal cited evidence; creative claims are labelled "not a
    fact"), and stale checks on every source at import and accept. Every import is stored, including
    invalid ones.
  - Review shows each op before/after, its dependencies, claims with their check result, and per-op text
    edits. Accepting selected ops creates a new draft revision (`proposal_accepted`). It is one-shot,
    and only drafts are targets.
  - Provenance (`ai_proposal` / `ai_proposal_edited` + proposal id) persists through edits, export (HTML
    labels, JSON) and restart. A founder save cannot forge or strip it.
  - Reliability: plan save and proposal import/accept accept 1 MiB bodies (other routes stay at 64 KiB).
    HTML export embeds at most 32 MiB of images; later cards are labelled "not embedded". Schema v5
    migration.
  - **Not:** integrated or autonomous AI. No model runs in or is called by CW. The declared tool is not
    verified. Number checks do not verify meaning; an observed A4 reply had a summary inconsistent
    with its own ops (2.5 s vs 3 s shots), which no check caught.
- **Evidence (W1e):** `docs/W1E_ACCEPTANCE.md`; `evidence/w1e/` (test runs, failed attempts,
  7 screenshots, A4 round trip with package, reply, result and 4 screenshots). Fictional brands and
  synthetic media only.
- **Not built:** integrated conversation (no connected runtime; see RUNTIME_CONTRACT §7–8),
  rendering/production of planned outputs, Resolve integration for plans.
  No asset delete, no brand delete or archive. Single founder and local only; brand isolation is
  not multi-user client permissions. Real-advert accuracy is untested.

## C-W2A — Production Office foundations (deterministic coordination, no AI)
- **Maturity:** technically verified for its tested scope (session 24, `docs/W2A_ACCEPTANCE.md`). Builder-verified, not
  independently reviewed.
- **Accepted engineering vs unaccepted creative intelligence:** everything here is deterministic engineering. It does not
  make any AI output acceptable as creative work. W1f's creative-quality gate (Q1) has not passed for any runtime
  (`RUNTIME_CONTRACT.md` §12).
- **Operations verified:** founder-recorded delegation records per responsibility (retained / shared / delegated to a
  functional role or a named collaborator), with operations, an optional narrow scope, inputs, deliverables, approval
  requirement and an immutable revision history; reclaim and end. A proposal request may work under a role delegation,
  which only narrows it (task sections, permitted operations, scope); locks, task scope, confirmed scope, rejected-op
  memory, stale checks and per-change acceptance still apply, and a revised or reclaimed delegation blocks accept.
  Production tasks with dependencies (acyclic), required inputs (brief, direction, plan, reference, task handoff,
  founder-supplied information), deliverable references to existing project records, handoff and founder review, all
  founder actions recorded as immutable events. A deterministic state of play (available, missing, proposed, approved,
  locked, delegated, rejected, superseded), pending founder decisions and missing information, also given to project
  conversations as a ≤ 2 KiB section. Schedule-date grounding: an AI date not in the request or brief is stored as a
  `suggested_date` and only the founder moves it into `date`.
- **Not:** autonomous execution, agents, simulated specialists or activity. A role runs nothing. No model call is made by
  any office route (tested with a request-counting fixture). Narrow delegation scopes are set through the API only; the
  page shows them but has no scope editor. Exact-match rejection memory only (unchanged).

## C-W2B — Specialist coordination and production handoffs (deterministic, no AI)
- **Maturity:** technically verified for its tested scope (session 26, `docs/W2B_ACCEPTANCE.md`). Builder-verified.
  Accepted engineering, not accepted creative intelligence: Q1 has not passed.
- **Operations verified:** delegation revision, holder/mode/operations/approval changes, a narrow-scope editor (real,
  unlocked plan items and fields) and readable revision history in the page; effective holder per responsibility;
  authority continuity (an interrupted delegation never revives an older request); a ≤ 12 KiB specialist work package per
  task from stored records, relevance-filtered, with upstream deliverables and exact revisions; bridge requests prepared
  for a task (assignment section; stale when the assignment changes); coordination by responsibility; input identities
  recorded at handoff, material changes refuse approval until a refreshed handoff.
- **Not:** a role runs nothing; no specialist executes; no model call on any route. Material change is identity-based, not
  semantic.

## C-W4A — Unified creative workspace (read-only composition, no AI)
- **Maturity:** fixture-verified (session 34, `docs/W4A_ACCEPTANCE.md` U1–U10; FAKE Resolve). Accepted for its fixture-verified
  scope (founder, session 35). W4-B: active project now remembered server-side; truncated lists are disclosed.
- **Operations verified:** the workspace's active project carried by every project-scoped sidebar link and restored from the
  remembered route; *Project overview* (`GET …/overview`, `#/overview`) composing state of play, pending decisions with links
  to their owning page, blockers, editing summary, conversations, plan pins, task → studio ops/renders and editing request →
  conversation → proposal → op; editing records (W3-B/W3-C) in the state of play, pending decisions and the Partner's ≤ 2 KiB
  context; links between Partner, Office, Studio and overview.
- **Not:** no decision control on the overview; no new records; a verified render is never treated as the planned deliverable;
  no model call; no Resolve contact on read.

## C-W4B — End-to-end production records (supervised, no AI)
- **Maturity:** fixture-verified (session 35, `docs/W4B_ACCEPTANCE.md` P1–P14; FAKE Resolve, synthetic media). Builder-verified;
  awaits review. Not run on real footage or live Resolve.
- **Operations verified:** founder-declared footage links (shot ↔ imported asset range; content never inspected; Resolve import
  metadata only), coverage per shot (covered / missing / stale / unavailable / out-of-range), deterministic assembly preview with
  gaps and a digest-bound `build_timeline` into a NEW timeline through the Editing studio, assembly records; per render the
  separate states editing source, rendering, technical verification, intended deliverable, creative review (approve / request
  changes, final per render), stale review after a spec change, final acceptance with editable-source identity and supersession,
  local download of accepted outputs (sha256 re-checked; streamed); schema v13; Production page `#/production`.
- **Closeout (session 36, S1–S10, fixture-verified):** landscape (1920×1080) and vertical (1080×1920) are separate, optional
  intended deliverables with their own spec, review, rejection, acceptance, supersession and delivery history; `final_export`
  kept (format not declared); spec check covers resolution, aspect and duration (±0.5 s) with compliance vs founder exception;
  framing is a founder declaration only (CW never reframes); delivery records started / completed by the server / interrupted
  (client receipt never claimed); one verified handle hashed once and streamed; no hashing under the write lock; assembly
  digest re-checked under the bridge lock and its record recovered on replay; schema v14.
- **Live (session 37, AR1–AR7 pass once, synthetic fixtures, Resolve 21.0.3.7, bridge v2.3.1):** second timeline created beside
  a selected one with the first unchanged; one landscape render verified and compliant; founder review, acceptance and one
  local download with sha256 equal and start + completion recorded. Vertical output live-unverified.
- **Not:** no AI, no autonomous step, no footage understanding, no reframing or letterbox detection, no external or phone
  delivery, no real-footage evidence. In-transfer change
  detection compares size and mtime (a writer that restores mtime is not detected during that transfer).

## C-F4A — Footage inspection, gap report and plan-to-timeline check (deterministic, no AI)
- **Maturity:** fixture-tested only: synthetic clips, FAKE Resolve. **Never run on real footage or live Resolve.**
- **Does:** one explicit, bounded, read-only inspection per file (container, codec, size, rotation, shape, rates, timestamps, audio,
  colour tags, sha256), each value with its basis; reuse only while the file identity holds. A gap report with one of 11 statuses per
  planned shot. A comparison of the plan with the timeline the bridge read: missing, extra, reordered, longer, shorter, changed range,
  disabled, gaps, layers, shape, length. The founder can mark a difference as intended.
- **Does not:** decode the picture; judge content, focus, quality or sync; correct, relink, reassemble or render anything.
- **Limits:** MP4/MOV, 8 GiB; timestamps of the first 20 000 packets; damage inside the picture data is not found, because nothing is
  decoded; shots are matched to clips by inference; speed changes, transitions, effects and audio edits are invisible to the readback.
- **Evidence:** `docs/F4A_ACCEPTANCE.md`, `evidence/f4a/`. Real-footage protocol: `docs/F4B_PROTOCOL.md`.
- **Since then:** 12 real clips inspected read-only (F4-B.0); the plan-to-timeline check ran live with bridge 2.3.1 as diagnostic steps of F4-B.1, which **failed** (S1; S5 not passed).
- **F4-B.1R (session 66, synthetic and FAKE Resolve only):** container and stream sizes kept apart, contradictions reported, each rate names its method; a touched file is confirmed by its
  content; marks bound to one Resolve timeline and revision; render stop, cancel and publication cannot overlap; any thermal pressure stops. Needs bridge 2.4.0, which is **not installed
  and never run live**; until then the Editing Studio refuses operations with 2.3.1. Live render cancellation is **unverified**. `docs/F4B1R_ACCEPTANCE.md`.
- **F4-B.1R.1 (same limits):** slow or stalled readings stop the work and prevent publication; replayed answers never become the current state; edits are tied to the chosen timeline's id and refused on a replaced one; the session
  ledger admits one process at a time. Next live driver: `experiments/015-live-validation/` (FAKE only so far). `docs/F4B1R1_ACCEPTANCE.md`.

## Managed pictures and moodboard records (F4-C.1, session 68): synthetic pictures only, offline
- **Does:** checks and decodes uploaded PNG/JPEG within fixed limits; makes copies without private metadata; keeps source and permission per picture and workspace; leaves pictures and
  reference frames out of plan exports unless explicitly allowed; withdraws and permanently deletes; stores moodboards with fixed revisions, approval, locks and restore.
- **F4-C.2 (session 70):** Moodboards page with drag and keyboard, marks, conflicts, comparison, copying, deletion with impact list, HTML and JSON export. Tested in Chrome only. `docs/F4C2_ACCEPTANCE.md`.
- **F4-C.3 (session 71):** the same editor inside conversations; links from a board revision to a conversation, direction, treatment field, card or shot, with seven states read from the records; taking a picture, colour or note into an
  open draft; read-only lists in Production and Project overview; one numbered frame of inspected footage as a picture, which follows the permission of its clip. Synthetic pictures and clips, Chrome only. `docs/F4C3_ACCEPTANCE.md`.
- **Does not:** send a board to a model or put it in a package, suggest anything, interpret pictures, recall exported files, or find damage in a picture that still decodes. Not tried on real photos or on the founder's data.
- **Evidence:** `docs/F4C1_ACCEPTANCE.md`, `evidence/f4c1/`, `evidence/f4c2/`, `evidence/f4c3/`.

## Version browsing and restore of plans and directions (F4-D.1–D.2R, sessions 75–78): fixed rules, no AI, synthetic data only
- **Does:** lists, opens and compares every kept revision of plans, directions, moodboards and the brand (read only, judged by today's permissions). Restores
  a whole plan or direction version, or chosen sections, items, treatment fields, references, deliverables or direction parts, as a new draft revision (or a new
  draft); preview first with exact changes, internal-reference and cycle checks, lock confirmations, verified AI provenance, pictures left out by today's
  permission, and stored dependents (pins, moodboard links, footage links, assemblies, pending proposals, open bridge turns); the commit is bound to the
  preview by a fingerprint and recomputed in one transaction. Schema v25. D.2R: exact historical version (items and order) or source order on request;
  moving a locked item needs confirmation; permission decisions and bounded impact (with before and after states) are bound by the fingerprint;
  the panel guards its requests and reports an unknown commit outcome, checked against the history.
- **Does not:** restore brands (F1) or change the moodboard restore; (conversation references and inline editing: F4-D.3 below);
  let any AI path restore. Lists stored links only. Chrome only; not tried on the founder's data.
- **Evidence:** `docs/F4D1_ACCEPTANCE.md`, `docs/F4D1R_ACCEPTANCE.md`, `docs/F4D2_ACCEPTANCE.md`, `docs/F4D2R_ACCEPTANCE.md`, `evidence/f4d1/`, `evidence/f4d1r/`, `evidence/f4d2/`, `evidence/f4d2r/`.

## Inline conversational editing and pinned references (F4-D.3, session 79): fixed rules, no AI, synthetic data only
- **Does:** opens the project's draft plan or direction inside a project conversation, whole or scoped (section, item, treatment field, direction group),
  beside a board. It saves the same record through the page routes. The server refuses out-of-scope changes and stale revisions, and a stale editor keeps
  its typed text. Records `made_in` (page or conversation) on plan, direction and board revisions. Pins exact versions or parts in a conversation
  (`record_refs`), with states (current, changed since, superseded, gone, withdrawn), explicit renew and withdraw, and today's permissions. Restore
  impact lists these references. Restore operation receipts report an uncertain commit as applied, fenced or unknown. Schema v26.
- **Boundary:** the pinned context (`/pinned-context`, `Conversations.pinned_records`) is deterministic and returned with `sent_to_ai: false`. It is not
  part of `Conversations.context()`, any package format, f2c-1, f3-1 or the 31-key registry, so no model reads pinned records. Sending them would be a
  contract change needing founder approval (D.3 measured 2.91 MB for 20 large references; D.3R bounds it, below).
- **Does not:** edit in workspace conversations (board only); open two editors of one kind in one conversation; merge concurrent edits; repeat a
  restore automatically. Chrome only; not tried on the founder's data.
- **F4-D.3R closeout (session 80):** a conversation save needs an editing grant (`/edit-grant`, HMAC under a key held only by the running server) bound
  to workspace, project, conversation, record, base revision and scope; it cannot widen or drop its scope, and each save returns the next grant. Page
  saves are unchanged. The grant is a guard against widening by the CW client, not authentication: anyone holding the session cookie can still save
  from the page, as before. Conversation history (withdrawn references, "saved here") is paged with stable cursors (pages of 20/50) and indexed
  (schema v27). `/pinned-context` is now a manifest (identities, addresses, digests, availability, sizes; no content, ≤64 KiB) and
  `/pinned-context/{id}` returns one reference's exact content, or a part of it, within 64 KiB; larger content is refused with the narrower parts
  that fit. Content whose digest or revision cannot be verified is never returned as context, only as a labelled diagnostic. Permissions come from
  the structured image and evidence fields, not from text. An uncertain inline save is reported as unknown and checked against the stored revision.
- **F4-D.4 (session 83):** an inline plan or direction save carries an operation id; the server writes an `applied` receipt in the save's own transaction
  (schema v28 `edit_receipts`, immutable). Check asks for that operation: applied (from the receipt), or not applied (a `fenced` receipt is written first,
  so a delayed request can no longer land), or still unknown when the database is busy. A replayed operation is refused. A board save whose answer is
  lost says "outcome unknown" instead of "Nothing was saved" (boards have no receipts). Plan, direction and board approvals show a read-only preview
  (exact revision, what is approved now, differences, blockers and the dependents: pins, board links, footage links, assemblies, pending proposals,
  conversation references) and need its fingerprint over HTTP; a change in between is refused 409 and the preview is shown again. Approval edits no
  dependent and approves nothing downstream. Since session 85 the preview also binds and shows today's permissions of the pictures and references the
  artifact uses, and plan differences report reordered items. Verified on synthetic data: `docs/F4D4_ACCEPTANCE.md`.
- **Evidence:** `docs/F4D3_ACCEPTANCE.md`, `evidence/f4d3/`, `docs/F4D3R_ACCEPTANCE.md`, `evidence/f4d3r/`.

## Present but unassessed (inventory only, not capabilities)
- **DaVinci Resolve 21.0.3** is the App Store sandboxed free build (see C3). The container's
  Scripts folder already holds third-party "resolve_bridge" scripts from an earlier project
  (2026-08-03). They are unverified and were not used. `cw_bridge.py` (v2, sha256 `f6194474…`) is installed in both container Scripts/Utility folders
  (`Application Support/Fusion/…` and `Application Support/Blackmagic Design/DaVinci Resolve/Fusion/…`; re-checked session 27;
  v2.1 is not installed; v2.2.1 is installed as `cw_bridge_w3a.py` in both, by founder approval).
- **CapCut 9.0, iMovie 10.4.3** are installed. No scripting interface is known; they were not
  tested.
- **Ollama 0.40.15** (model weights run inside `ollama serve`; GPU memory is not visible as process RSS) with `qwen2.5-coder:7b` (a coding model, text only), `qwen3-vl:4b` (thinking build, exp 006) and `qwen3-vl:4b-instruct` (exp 007). Tested in exp 005 (R9):
  it failed evidence grounding. Not a client runtime (see C2).
- **PostgreSQL 17 client, SQLite 3.43, Node 24, pnpm, uv** are candidate tooling for project state.
- **Missing:** ImageMagick, Ghostscript/poppler (PDF rasterising), LibreOffice, Docker, MLT/melt,
  FFmpeg `drawtext` (no libfreetype in this build).

## C-W4C — Integrated creative agency (work requests by fixed rules, no AI)
- **Maturity:** fixture-verified (session 39, `docs/W4C_ACCEPTANCE.md` C1–C13; TEST FIXTURE runtime). W4-C.1 closeout (session 40, F1–F7): retry keys and a
  duplicate guard, per-task scope, upstream wiring without unnecessary dependencies, missing-upstream blockers, stored wiring
  and truncation disclosure (schema v16), agency validation 422. Final W4-C acceptance pending independent review.
- **Operations verified:** a founder message (project conversation) or overview text routed to responsibilities the founder
  ticks; suggestions from fixed cue words with matched words shown; upstream work listed unticked with its status from records
  and tasks; one ordinary Office task per chosen responsibility (verbatim words, dependencies by a fixed map, existing holders);
  immutable work requests (schema v15) linked to conversation, message and tasks; *Agency* view (involved responsibilities,
  pending decisions, derived request status driven only by Office actions).
- **Not:** no language understanding (literal cue words; no synonyms or negation); nothing created without the founder's
  choice; no specialist runs; no model call; final approval never routed.

## C-F3E — Founder-triggered specialist runs (fixed rules; TEST FIXTURE runtime and pasted text, no AI)
- **Maturity:** fixture-verified (session 53, `docs/F3E_ACCEPTANCE.md` E0–E8/E2b, rules X1–X14, 28 public synthetic cases). Not
  live-evaluated; creative quality of run output unmeasured.
- **Operations verified:** on the overview's Agency section the founder ticks Office tasks in an order (≤ 6), previews (kind,
  dependencies with how each is satisfied, refusal reasons, missing information, AI call count), optionally records
  run-without, and confirms. Supported responsibilities (treatment, script, storyboard, shot list, schedule) produce an ordinary
  proposal linked to the task through the existing request, validator and authority checks; others produce labelled advice only
  (JSON/ops replies refused). Both transports: integrated (one counted call per run, sequential) and bridge (0 calls; one package
  at a time on the founder's "next"). Dependent runs need approved upstream work, founder records or recorded run-without;
  unapproved, rejected and invalid AI text never enters a run package. Stale, held, closed, out-of-scope and no-plan runs
  refused; placeholder marks carried to the proposal. Schema v20.
- **Not:** no chaining, background queue or parallel calls; nothing accepted by a run; W4-C missing-information markers are
  shown, not enforced, by runs; rejected-op text is withheld from run packages (refs kept; exact repeats still refused by
  fingerprint, paraphrased repeats not); integrated run calls count toward the daily cap but conversation sends do not count
  run calls.

- **F3-E.1 (session 54):**
  - One integrated call ledger across all routes, with an atomic cap and failure accounting (R1–R3).
  - Import parity for held and placeholder marks on the ordinary and run routes.
  - Batch replay keys.
  - Verified with fixtures only (`docs/F3E1_ACCEPTANCE.md`).

## C-F3I — Statement origins and records beside replies (fixed rules, no AI)
- **Maturity:** verified offline with synthetic replies and a headless browser (`docs/F3I_ACCEPTANCE.md`). Not tried on live output.
- **What:** every sentence of a reply or deliverable shows one origin, `undeclared` by default; the project's current records are shown
  beside the replies, read from the database; deliverables, proposal text and advice get the existing free-text check.
- **Not:** it does not decide whether a sentence is true, and it does not detect a contradiction. Nothing from a model is shown as
  verified.

## C-F3C — Premise holds and reply integrity (fixed rules, no AI)
- **Maturity:** fixture-verified (`docs/F3C_ACCEPTANCE.md`; 44 reply + 15 hold public synthetic fixtures, routes R1–R9, browser C5).
  Not live-evaluated.
- **What:** a reply built on an R4 premise "not in records" is held (both transports), bound conservatively to deliverables or the
  whole reply; only the founder confirms (records a `founder_stated` fact), keeps as placeholder, or discards. Holds/placeholders
  propagate through history (labelled), proposals, routing, edit requests, work packages, exports (banner + field), and refuse
  final approval, acceptance and delivery. Reply states valid / refused / invalid_schema / envelope_broken / not_json; malformed
  contract JSON never shown as conversation; raw on a separate route; founder retry = one counted call. Migration v19 with
  DB triggers.
- **F3-C.1 provenance:** founder-origin plan text quoted verbatim, or a `<section> <field>` reference to a recorded founder
  field, is not held and is labelled founder-entered (not a fact, not approved); regression 481/481 (`docs/F3C1_ACCEPTANCE.md`).
- **Not:** no lenient extraction or auto-repair; paraphrased/unsaved scripts and third-party paste stay held; fact matching is lexical (head word); carried-forward F3-B limits (rejected
  proposal ids are not operation fingerprints, conversation scope null, lexical V-C2).

## C-F3B — Capability registry, contract f3-1 and state ladder (fixed rules, no AI)
- **Maturity:** fixture-verified (`docs/F3B_ACCEPTANCE.md`; 61/61 public synthetic fixtures, regression 463/463). Not live-evaluated.
- **What:** a static 31-key registry (`cw/capabilities.py`) mapping each key to existing code, with `max_ai_state` ≤ proposal;
  f3-1 replies validated by V-C1 (known key, target, deliverable), V-C2 (reason in the user's own unnegated, unexcluded words),
  V-C3 (availability, upstream prerequisites → "needs first"), V-C4 (founder-only key, self-set state, locked/rejected/out-of-scope
  target → whole reply refused); f2c-1 unchanged; read-only per-conversation ladder summary from existing rows.
- **Not:** prompts still request f2c-1 (F3-D); no premise hold or unreadable-reply states (F3-C); offers are not shown in the UI
  and create nothing; lexical V-C2 limits as K9.
