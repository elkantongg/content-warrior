# Project context for agents (keep under 4 KB)

**Who we are.** The Claude Project Office (ACE, NEO, ECHO, ORION, LUNA, NOVA, GHOST, PULSE) is the external team that builds Content Warrior. The app's own
virtual agency, specialists and Creative Partner are product features. Never merge the two: `docs/office/CHARTER.md`, "Two separate organisations".

**Product.** Local-first creative agency app for one founder. Python standard library server (`cw/`), plain JavaScript pages (`cw/web/`), SQLite (schema v28 in
code; founder data stays on v22). Conversation-first Creative Partner; user authority and provenance on every record. No model is connected. Resolve is the
authoritative timeline.

**Office, 2026-12-27.** The automatic path from queue to `main` passed its trial (#193, `docs/office/ACCEPTANCE.md`). Three packages finish the office: page #197, talk and meetings #198, acceptance #199. Product tasks stay on hold until the founder accepts the office.

**Status, 2026-12-24.** `main` holds the product code of `a9b7f0e` plus the merged backlog work (storage accounting, manual bridge, work package, project editing).
- F4-D.4 built. Last full regression 1,071/1,072 at `c751c2b` (FAILED); corrected afterwards, targeted 60/60. No full rerun yet.
- Stay FAILED: F4-B.1, Q12. Open: S1, S5, live validation, AI qualification. F4-E not started, not approved.

**Backlog.** What comes next: `docs/backlog/PRODUCT.md`. Its sources are 67 draft PRs from 20–21 December, most never executed; they are ported one by one, not merged. Table and dependencies: `docs/backlog/INVENTORY.md`. All of them edit
`docs/PROGRESS.md` and `docs/AGENT_HANDOVER.md`: take only their product, test and acceptance files.

**Tests.** `cw-tests` in GitHub Actions on Linux, with synthetic data and substituted heat readings. It is not the official full regression and does not replace it.
A skipped test is not a pass. Report run / passed / failed / skipped.

**Where to look, only when needed**
| Need | Read |
|---|---|
| What the founder wants, prefers, forbids and has decided | `docs/office/FOUNDER.md` |
| Rules of the office | `docs/office/CHARTER.md` |
| Requirement behind a feature | the matching heading of `docs/VIDEO_REQUIREMENTS.md` |
| Criteria and results of a feature | its `docs/*_ACCEPTANCE.md`, by heading |
| Which document holds what | `docs/DOCS_MAP.md` |
| Older decisions | search `docs/PROGRESS.md` and `docs/archive/`; never load them whole |
