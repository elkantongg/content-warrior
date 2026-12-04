# Progress — active record

_Last updated 2026-12-04 (session 1)._

## Current milestone: M0 — Feasibility and service selection (in progress)

## Verified state
- Started from an empty folder. The GitHub repo `elkantongg/content-warrior` was also empty.
  Local git was initialised and `origin` set. **Nothing committed or pushed yet.**
- Experiment 001 passed 8/8 on its final run (4 runs in total: 1 crash and 2 single-criterion
  failures, all fixed and recorded). Static multi-format assets can be rendered with provable
  targeted revisions using only installed tools. Details are in
  `experiments/001-static-asset-pipeline/README.md` and `docs/CAPABILITIES.md` (C1).

## Assumption ranking (session 1)
| # | Assumption | Status |
|---|------------|--------|
| 1 | Verifiable creative production with tools we own (create → targeted revision → proof → export) | **Reduced** by exp 001 for static assets. Video is untested. |
| 2 | Programmatic LLM runtime access and cost | **BLOCKED.** No API key. Needs a founder spend decision. |
| 3 | Commercial demand for the first service | **Untested.** Needs founder conversations; software can't test it. |
| 4 | Work continues while the founder is absent (hosted execution) | Deferred until 1–3 are resolved. Everything is local today. |

## Proposed first service (HYPOTHESIS, not validated)
**Campaign Launch Kit.** A short strategy brief, then 2 differentiated concepts, then one
approved direction rendered as a multi-format static asset set (feed, story, banner, one-pager
PDF) built on the **founder's own photography**.
- *Why this one:* it rests on the only verified production capability (C1). It uses the founder's
  physical-production role as the spec intends. Targeted revisions can be proven by pixel diff.
  The work is recurring by nature, so a retainer is possible.
- *Non-goals for M1:* video, AI image generation, websites, print production, CRM, multi-agent
  infrastructure.
- *Open risks:* demand and pricing are unknown; creative quality is unproven; fonts need
  licensing for delivery; type rules per format are missing.

## Blockers and decisions for the founder
1. **LLM runtime.** Create an Anthropic API key with a monthly spend limit, or decide to defer.
   Without it there is no autonomous strategy, copy or critique.
2. **Demand evidence.** Talk to about 5 prospective clients about the Launch Kit (the problem,
   what they buy today, what they would pay). This is the cheapest, highest-value test, and it
   can run in parallel with development.
3. **Real test material.** About 10 of your own photos (from any past shoot you're allowed to use
   internally) to replace the synthetic placeholder.
4. **Brand fonts.** Decide the licensing policy: macOS system fonts, open-licence fonts (e.g.
   Google Fonts/OFL) or client-supplied fonts.

## Next highest-value task
**If an API key is authorised:** experiment 002 tests whether the LLM can turn a realistic brief
into a structured, validated spec (requirements, then 2 concepts with copy, then critique) that
C1 renders. Set pass/fail criteria and a spend cap (e.g. ≤ $2 for the experiment) before running.
Measure real tokens and cost.
**If not:** build the persistent project/task/artifact state in SQLite (deterministic, no spend)
and promote the exp 001 renderer into a module with per-format layout rules. Test against
scenario C (targeted revision) and scenario F (interrupted render).

## Founder time this session
Not measured. Approximately: pasted the spec and pointed to the GitHub repo.
