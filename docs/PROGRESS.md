# Progress — active record

_Last updated 2026-12-05 (session 7: W1a built and tested; stop for independent review)._

## Current milestone: W1 — first functional application (W1a done; W1b awaits review)
**W1a (session 7, founder-authorised architecture):** `python3 -m cw` → open the single-use link
it prints (`http://127.0.0.1:8765/launch?code=…`), then `http://127.0.0.1:8765/`. Data:
`~/Movies/CW-WORKSPACE/cw.sqlite3` (created, currently empty). It is a stdlib Python server
(loopback only) with SQLite and vanilla HTML/JS, and nothing was installed. It has brand
knowledge (all P2 fields, swatches, revision history, decision log with locked approvals),
several projects per brand, append-only versioned briefs, and founder preferences kept apart
from brand data. The creative partner is the primary page: brief capture, an explicit "AI
unavailable" notice and a disabled composer. References, consultation and deliverables are
visibly unavailable. Isolation is enforced in the API and the DB (composite FKs, triggers).
- **Tests:** criteria committed before the code (`docs/W1A_ACCEPTANCE.md`, commit `f3cd3cc`).
  Final run 15/15 (`evidence/w1a/test_run.txt`); the first run, 11/14 (3 test-authoring errors),
  is kept. A11 idle: 26.6 MB RSS max, 0.022 % CPU over 90 s. A12: 8 real screenshots of fictional
  data in `evidence/w1a/screenshots/`.
- **State:** executed and technically validated by the builder. **Not independently reviewed,
  not founder-accepted.**
- **Limitations:** no scripted end-to-end UI click test (one UI create was checked by hand; the
  rest are DOM and screenshot checks). No brand delete or archive. Sessions are in memory, so
  each restart needs a new link. Single user, local only. Experiment code is not yet promoted
  into `cw/`.

## Previous milestone: M0 — Feasibility and service selection
Project management decision (founder, session 4): exp 004 is accepted as **narrow infrastructure
feasibility evidence, not production readiness**. Priority has moved to **creative
intelligence**. Do not expand bridge infrastructure, generic databases or speculative
architecture. The product requirements (P1–P14) and the video requirements now live in one
authoritative file, `docs/VIDEO_REQUIREMENTS.md`. The constitution is unchanged.

## Verified state
- Exp 001 (static assets) 8/8 · exp 002 (Resolve round trip) 9/10 · exp 003 (bridge v1) 9/9 ·
  exp 004 (bridge v2, heterogeneous **synthetic** footage) 13/13. All narrow.
- **Bridge v2.1** (session 4): seven review findings checked; six confirmed and corrected, one
  (revision coverage / concurrent GUI edits) still open. Uncertain or partial mutations are now
  reported as `needs_reconciliation` and block automation until reconciled. Publication is bound
  to the bridge journal and publishes the verified copy. **30/30 fault-injection tests on the fake
  Resolve (2 failed attempts kept, one of which found a real v2.1 bug). Not re-run in live
  Resolve.**
- **Exp 005 (reference video inspection, deterministic):** run `20261205-013748` passes R1–R8,
  R10, R11 on **synthetic** fixtures: 18/18 hard cuts with 0 false, frame-exact extraction on
  CFR/VFR counters, exact pacing, colour and audio within tolerance, inspected HTML evidence
  report. Run 1 failed (an extraction bug and a fixture bug, both fixed). The exploratory
  compression test drops to 14/16 cuts with 2 false at 480p CRF 40.
- **R9 semantic probe FAILED:** the installed local model (`qwen2.5-coder:7b`) produced
  plausible-looking but wrong claims (misattributed numbers; frame indices called brightness).
  The automatic number-checker initially passed them, so it was tightened, but number-matching
  cannot catch misinterpretation.
- **Exp 006 (local vision model `qwen3-vl:4b`, downloaded with founder approval): FAILED.**
  Descriptions of synthetic frames were mostly accurate and nothing was invented, but category
  accuracy was 62.5 % (needs 80 %), 2/24 answers were truncated, and the multi-image editor brief
  never finished. This build cannot switch off "thinking", which makes it slow (~30 s per frame).
  Two attempts are kept.
- **Exp 007: CLOSED (founder, session 6) as resource-limited and incomplete.** An interrupted
  readiness check (`wait_ready.py`, 2 samples, no verdict) is documented in its README "Closure"
  and kept. No further benchmarks, restarts, downloads or paid APIs. Original record:
  (final bounded local-runtime evaluation, `qwen3-vl:4b-instruct`, founder-approved
  3.34 GB download): STOPPED by the pre-registered swap rule in 2 of 4 jobs, once after a clean
  restart. Suite A and B incomplete, so the result is FAIL (incomplete).** Primary cause: hardware and
  operating conditions. 16 GB shared with ordinary apps can't hold a 3.72 GB (4k) / 5.71 GB (16k)
  model without multi-GB swap growth; 14 min after boot, relaunched apps had already filled memory.
  The model itself was fast and valid: 28/28 JSON, 0 truncated, frames 7.4–8.3 s (006: ~30 s),
  deterministic, no hallucinations in 18 outputs; partial Suite A 12/15 categories. Capability is
  **not determined**. Unload releases model memory but not swap. No thermal warnings.
  Background: founder decision
  (session 5): one more local evaluation before recommending paid APIs. Review findings checked:
  the installed `qwen3-vl:4b` is the **thinking build** (config `qwen3-vl-thinking`; same digest as
  `4b-thinking`), so 006 failed on the tag choice, not necessarily the model family. Reloading per
  frame cost only ~1 of 15 min; thinking was ~79 % of call time. Built: a bounded session (load once
  per job, measured context, verified unload, stop rules on swap, memory, thermal and time), Suite A
  (006 unchanged, imported) and Suite B (12 synthetic creative fixtures plus a 3-shot set for a
  fictional brand, with ground truth and scorer), all pre-registered. Harness and pipeline were
  checked on the installed model (labelled dry runs, not evidence).
- **Measured resource constraint:** before the restart the Mac was oversubscribed (6.7–11.8 GB
  swap, ~25 GB compressed). After the restart it started at 293 MB swap, but relaunched apps
  (~5 GB of browser and Claude renderers, Spotify, Spotlight) had filled memory within 14 min, and
  one 6-call job raised swap to 3.9 GB. Free memory minimum during candidate jobs: 18–23 %.
- **No creative intelligence exists yet.** Everything so far is deterministic measurement and
  execution.

## Architecture (provisional)
Hybrid: Resolve is authoritative for the editable timeline; CW holds workflow state (registry,
journal, job records), verified snapshots and evidence records. The AI runtime is
provider-independent: evidence in → cited claims out → deterministic grounding checks → human or
independent review for interpretation. Analysis (`experiments/005-*/analyze.py`) is the first
building block of P5.

## Assumption ranking
| # | Assumption | Status |
|---|------------|--------|
| 1a | Programmatic and manual edits coexist and export | Reduced (exp 002–004, synthetic) |
| 1b | Unattended after one click per Resolve session | Reduced (exp 003–004) |
| 1c | Works on real phone/camera footage | **Untested.** No founder footage exists (`~/Movies/CW-EXP004/media/` holds only synthetic fixtures) |
| 2 | An authorised AI runtime capable of grounded creative interpretation | **BLOCKED.** Exp 005 R9 and 006 failed; exp 007's non-thinking 4B model is fast and valid but cannot coexist with ordinary apps in 16 GB under the agreed swap rule. Capability undetermined |
| 2b | Deterministic reference measurement is accurate on real adverts | **Untested.** Synthetic only; it degrades under compression |
| 3 | Commercial demand for brand-aware video | Untested |
| 4 | Work continues while the founder is absent | Deferred |

## Decisions taken
- 2026-12-04: one Scripts click per Resolve session; the App Store free build stays.
- 2026-12-05: exp 004 accepted as narrow feasibility; priority is creative intelligence (founder).
- 2026-12-05: one final bounded local evaluation (exp 007) before any paid API (founder).
- 2026-12-05: exp 007 attempt 1 kept as STOPPED; attempt 2 after a restart, criteria unchanged;
  a clean restart must not become an operating requirement (founder).
- 2026-12-05: exp 007 closed as resource-limited and incomplete; no more benchmarks, restarts,
  downloads or paid APIs for now; prepare (not implement) a workspace proposal (founder).
- 2026-12-05 (session 7): move to functional product development; implement W1a only, with the
  reviewer-supported local app / Python / SQLite / light frontend and the CW-WORKSPACE data
  location (founder). Stop after W1a for independent review.

## Blockers and decisions for the founder
1. **AI runtime after exp 007 (blocks P1, P3, P5-semantic, P6, P7, P10).** First decide the
   resource criterion: what impact on ordinary apps is acceptable (exp 007's 1 GB swap-growth rule
   fired while free memory stayed ≥ 18 %). Then choose one of: `qwen3-vl:2b-instruct` (1.93 GB,
   needs download approval); more memory or a separate inference machine (spend); a capped paid API
   (spend, client-data terms). Exp 007 does **not** show a paid API is the only option. Installed:
   `qwen3-vl:4b-instruct` (3.34 GB) and the thinking `qwen3-vl:4b` (3.3 GB). Remove either?
2. **Real reference videos.** 2–3 adverts or reels you are authorised to analyse (yours, or
   public ones you are allowed to use for internal study). Put them in
   `~/Movies/CW-REF/` or name a folder. Nothing else will be read.
3. **Real camera footage (exp 004 rerun, HDR/VFR sync).** As before: ~5 clips in
   `~/Movies/CW-EXP004/media/` (ideally one HDR iPhone clip, one portrait, one other frame rate,
   one without audio).
4. **Demand evidence:** about 5 prospect conversations.
5. **Housekeeping (not deleted without asking):** Resolve projects `CW-EXP002-*`, `CW-EXP003-*`,
   `CW-EXP004-*`. Media and renders in `~/Movies/CW-EXP00{2,3,4}/` (~15 MB). Installed
   `cw_bridge.py` in Resolve is **v2**, so reinstall v2.1 before the next live run.

## Next highest-value task
**Stop: independent review of W1a** (`docs/W1A_ACCEPTANCE.md`, `cw/`, `tests/`, `evidence/w1a/`).
Suggested focus: the isolation design (store scoping, triggers), the session/CSRF model, and
whether the creative partner page is useful enough without AI. Do **not** start W1b (reference
upload + C5 analysis into evidence records) until the review is done and the founder approves
it. The runtime decision (blocker 1), real references/footage and live Resolve v2.1 validation
remain open.

## Founder time this session
Session 7: one instruction. No downloads, installs or spend. Processes started: only this
session's own test servers and headless Chrome, all stopped by PID.
Session 6: one instruction; no downloads, spend, restarts or benchmarks; no processes started.
Session 5: four short decisions (proceed, download approval, attempt 2, restart) plus one Mac
restart. One approved 3.34 GB download; no spend; no data left the machine.
