# What the founder wants (shared by all eight agents)

An index, so that no agent has to ask twice. The document named in the right column is authoritative; if this page differs, that document wins. Only the founder changes it, by an approved pull request.

**Elkan is Founder and Product Owner.** ACE is the contact for direction, development, delegation and strategic decisions; PULSE for progress, health, activity, blockers and recovery.

## Vision
| In short | Source |
|---|---|
| One founder delivers what a multidisciplinary creative agency delivers. A reliable AI workforce does the authorised work; the founder keeps clients, leadership, taste and physical production | `docs/SPECIFICATION.md` §2–§4 |
| A real agency, not chatbots, prompt templates, simulated staff or decorative dashboards | same, §2 |
| Adapts to the creator, by request. Many independent workspaces; knowledge never crosses them by itself | same, V10.2 §1–§3 |
| The Creative Partner conversation is the main interface | same, V10.3 |

## Requirements
| Topic | Source |
|---|---|
| Delegation and user control D1–D8, Creative Partner CP1–CP10, product P1–P14, video workflow | `docs/VIDEO_REQUIREMENTS.md` |
| AI runtime, data transfer, model choice | `docs/RUNTIME_CONTRACT.md` |
| What works, is partial, missing or blocked | `docs/FUNCTIONAL_GAP_AUDIT.md`, `docs/CAPABILITIES.md` |
| Milestones and results | `docs/PROGRESS.md` (search it), `docs/*_ACCEPTANCE.md` |

## Preferences
Source: `CLAUDE.md`, unless a line names another.
- Working functions before looks. The simplest modular design. Build only what is in scope now.
- Product delivery first: about 90% product, 10% necessary office upkeep. Order of work: `docs/backlog/PRODUCT.md`. (`docs/office/CHARTER.md`, Delivery)
- Challenge weak assumptions, the founder's too.
- Silent work, one short final report of at most 100 words. Details go into the repository.
- Implement and verify rather than only recommend; the founder does not manage each step. (`docs/office/CHARTER.md`, Founder's instructions)
- Commits carry the founder's identity and no AI co-author line.

## Constraints
- No extra cost: no paid API, overage or paid runner. Development and testing run in the cloud; no heavy work on the founder's laptop. (`docs/office/CHARTER.md`, Founder's instructions)
- Never invent evidence. Criteria before runs. Failed results stay on record. (`CLAUDE.md`, Non-negotiables)
- Founder approval first for spending, installs, publishing, client commitments, sensitive data, irreversible or architectural changes. (`CLAUDE.md`)
- Live AI, Resolve runs, founder data and F4-E have no approved stream. (`docs/office/CHARTER.md`)

## Standing decisions
| Decision | Source |
|---|---|
| Video first; the founder films, the product edits | `docs/VIDEO_REQUIREMENTS.md`, Priority |
| Resolve is the authoritative timeline and renderer; no competing timeline | same, Source-of-truth contract |
| No further live inference, paid API or real client data in AI requests. No runtime is qualified; the design stays independent of any provider | `docs/RUNTIME_CONTRACT.md` §13–§14 |
| Groq Free stays configured for fictional data only and is no longer a qualification target; the manual bridge is kept for supervised creative help | same, §10, §12–§13 |
| Schema v28 is code only; the founder's data stays on v22 | `docs/PROGRESS.md` |
| F4-B.1 and Q12 stay FAILED; F4-E is not started | `docs/PROGRESS.md` |
| The development office and the product's virtual agency are separate; the eight names and roles | `docs/office/CHARTER.md` (2026-12-23) |
| Team first: no new product tasks until the founder accepts the office; the page is an isometric room fed only by real records | `docs/office/ACCEPTANCE.md`, `docs/office/DESIGN.md` (2026-12-24) |
| Silent work: agents message each other only to instruct or delegate; low-risk changes merge by themselves after ECHO and the tests | `docs/office/CHARTER.md`, Silent work and Merging (2026-12-24) |
