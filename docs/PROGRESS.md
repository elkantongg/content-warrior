# Progress — active record

_Last updated 2026-12-05 (session 4: bridge v2.1, requirements P1–P14, exp 005, exp 006)._

## Current milestone: M0 — Feasibility and service selection (in progress)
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
| 2 | An authorised AI runtime capable of grounded creative interpretation | **BLOCKED.** Local text model failed (exp 005 R9); local 4B vision model failed (exp 006). Options are in C2 |
| 2b | Deterministic reference measurement is accurate on real adverts | **Untested.** Synthetic only; it degrades under compression |
| 3 | Commercial demand for brand-aware video | Untested |
| 4 | Work continues while the founder is absent | Deferred |

## Decisions taken
- 2026-12-04: one Scripts click per Resolve session; the App Store free build stays.
- 2026-12-05: exp 004 accepted as narrow feasibility; priority is creative intelligence (founder).

## Blockers and decisions for the founder
1. **AI runtime (blocks P1, P3, P5-semantic, P6, P7, P10).** Local models are now tested and
   not fit (exp 005, 006). Decide: a capped Claude API key (recommended) or paid Gemini, then I
   rerun exp 006 unchanged. Optional, weaker: approve `gemma3:4b` (~3.4 GB, non-thinking).
   `qwen3-vl:4b` (3.3 GB) stays installed unless you want it removed.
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
**Rerun exp 006 with an approved capable runtime** (same frames, criteria and checkers; add real
authorised references if blocker 2 is met). If that passes, extend it to frame-grounded editor
briefs (pacing, colour, transitions), with blind human review of a sample. Without a runtime
decision, the fallback is exp 005 on real references (blocker 2).

## Founder time this session
About 2 minutes (brief) plus one approval (local vision model download, 3.3 GB). Nothing was
paid for, and no data left the machine.
