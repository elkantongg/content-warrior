# CW-PARALLEL-BRAND-KNOWLEDGE-LINEAGE-01 — decision and fact lineage on the Brand knowledge page (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction main `701c2f6` (base `2569cc4`), issue #37.
Source only, **UNTESTED**. Not a release, not an acceptance, not merged, not an acceptance gate. Q12, F4-B.1 and historical regression
`c751c2b` 1,071/1,072 remain FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not authorised. Fictional data only. No server,
schema, API, grounding, ledger, frozen-contract, AI, Resolve or media change. Independent of every other unmerged parallel branch.

## Audit (main `701c2f6`, before code)
- `brandPage` (`cw/web/app.js`) loads `GET /api/brands/{b}/decisions` and `/facts` in one `Promise.all`; `decisionsSection` lists
  decisions newest first (`slice().reverse()`), `factsSection` lists active facts then a `<details>` "N retired". Neither shows which
  record replaced which; a retired fact looks the same whether it was corrected or retired on its own.
- Server returns every row of the workspace, `ORDER BY created_at, id` (`store.list_decisions` / `list_facts`), all columns.
  Decisions: `id` `dc_`+16 hex, `brand_id`, `title`, `decision`, `rationale`, `status` ∈ proposed/approved/superseded/withdrawn, `source`,
  `supersedes`, `superseded_by`, `created_at`, `approved_at`, `updated_at`. Facts: `id` `wf_`+16 hex, `brand_id`, `category`, `subject`,
  `statement`, `provenance` ∈ founder_stated/client_supplied, `source_note`, `status` ∈ active/retired, `supersedes`, `superseded_by`,
  `created_at`, `retired_at`. Timestamps `datetime.isoformat(timespec="milliseconds")` UTC.
- Transitions: a superseding decision must be created `approved` (validation) and its predecessor must be `approved`; the predecessor
  becomes `superseded` with `superseded_by` = new id and `updated_at` = that time; `approved_at` is kept (trigger). Withdraw: proposed →
  `withdrawn`, `superseded_by` stays null. A correcting fact retires the active predecessor with `retired_at` and `superseded_by` = new
  id; plain retire sets `retired_at` only (`superseded_by` null). `supersedes` is FK-scoped to the same brand. Facts and closed
  decisions are immutable by trigger.

## Criteria (fixed before code)
- **BL1** Each decision article and each fact row (active and retired) gets one native closed `<details data-testid=lineage
  data-lineage=<id> data-kind=decision|fact data-link-state=…>`. No request, timer, storage, navigation or mutation; it reads only the
  list the page already loaded. Existing order, text, tags, meta lines, retired disclosure, buttons, forms and payloads are unchanged.
- **BL2** Identity: a record takes part only if it is an object with own `id` matching `^dc_[0-9a-f]{16}$` (decision) or
  `^wf_[0-9a-f]{16}$` (fact) and `brand_id ===` the page brand id. Duplicate ids make every copy unverifiable. An unverifiable record shows
  "This record's identity could not be verified; no lineage is shown." (`data-link-state=unverifiable`) and is not indexed.
- **BL3** Pointers: `supersedes` / `superseded_by` must be own properties that are `null` or a same-kind typed id. Missing → "not
  recorded"; any other value → malformed. Never resolved by title/subject/text, never across kinds.
- **BL4** Groups: records connected by any pointer form one group (linear union-find, iterative). A group is **verified** only when
  every pointer resolves uniquely inside the scoped list, every link is reciprocal (`P.superseded_by === S.id` ⇔ `S.supersedes ===
  P.id`), no self-link, no fork (two records naming one predecessor), no cycle, and expected statuses hold: decision predecessor
  `superseded`, successor `approved` or `superseded`; fact predecessor `retired`, successor `active` or `retired`. Any failure marks the
  whole group `inconsistent`: "Lineage could not be verified: <reason>"; no predecessor/successor titles, no current claim, no
  "independent" claim, no unresolved ID or other-workspace detail is shown.
- **BL5** Verified chain: shows "Record k of n in this lineage", predecessor and successor each with exact ID, literal title (decision)
  or subject (fact) and recorded status label; for facts the predecessor's changed fields (category, subject, statement, source). The
  relation is worded explicitly: fact "Corrected by" / "Corrects"; decision "Superseded by" / "Supersedes". `data-link-state=linked`.
- **BL6** End states, only from explicit values: fact `retired` with own `superseded_by === null` and no successor → "Retired without
  replacement <retired_at>"; decision `withdrawn` with `superseded_by === null` → "Withdrawn, not replaced <updated_at>" (distinct from
  superseded). Fact retired / decision superseded or withdrawn with `superseded_by` missing → `incomplete`: "Whether it was replaced is not
  recorded". A record with both pointers explicitly null, nobody naming it, and a recognised status → `independent`: "Independent record:
  not part of any correction or supersession". Missing pointer on an otherwise unlinked record → `incomplete`, never independent.
- **BL7** Authority wording: only the chain tip with status `approved` reads "Current approved decision of this lineage"; every
  replaced decision reads "Replaced — not currently approved or locked" and its `approved_at` appears as "approval recorded <t>
  (historical)". A fact is "current" only if it is the tip and `active`. The existing "Approved … · locked" meta line is untouched.
- **BL8** Values: timestamps shown only when a string that parses as ISO date-time (`<time datetime>` + `fmtDate`), else "not recorded";
  statuses and provenance only from the fixed vocabularies above, else "status not recognised" / "source not recorded" (no inference of
  client-supplied). Titles/subjects only as text nodes, cut at 200 characters; no HTML from data, no decision/statement bodies copied.
- **BL9** Bounds: one pass to index, union-find with path halving, chain walk bounded by group size and a visited set. No recursion,
  no per-record copy of the history. Non-array input → every record `unverifiable`; the helper never throws into the page.
- **BL10** Code: `brandLineage(kind, list, brandId)` and `lineageView(kind, info, rec)` adjacent to `decisionsSection` in
  `cw/web/app.js`, plus one call in each of `decisionsSection` and `factsSection`. Nothing else.
- **BL11** Authored tests `tests/test_parallel_brand_knowledge_lineage_browser.py` (real server + headless Chrome harness, fictional
  workspaces): L1 decisions A→B→C via real supersede, independent approved/proposed/withdrawn; exact ids, states, authority wording. L2
  facts A→B→C with changed subject/category/provenance, explicit retire without replacement, active independent; retired disclosure
  intact. L3 workspace switch: other workspace's ids/titles absent; same title/subject collisions resolved by id only; cross-workspace
  supersede 404; unknown brand route shows no lineage. L4 no request on opening lineage; existing controls present. L5 synthetic
  in-page helper calls (labelled) for malformed id/brand/duplicate/missing/one-sided/self/cycle/fork/unknown status and provenance/null
  vs missing successor/hostile text/non-array. L6 static scope guard. Existing tests and pin 1,012 preserved. Not executed in this package.

## Results (source only, UNTESTED)
- Commits on `claude/epic-carson-sogpu5` from instruction main `701c2f6`: criteria `f32b569c852b94e76f130f2c152dfca8cca48267` before source
  `36ede6a82a1166e7797507163c904dedbed04a77` (`cw/web/app.js` +150/−2: `LIN*` constants, `brandLineage`, `lineageView`; one lineage child
  per decision article and fact row), tests `9d3b8c87866d9ee9e5d65dd5c0e7c72874f11e78`; this report is the branch head.
- Authored 7 methods: L1 (real decisions A→B→C, title collision, independent approved/proposed/withdrawn, authority wording, controls,
  DB unchanged), L2 (real facts A→B→C with changed subject/category/provenance, plain retire, retired disclosure, controls), L3 (other
  workspace ids/titles absent, real route switch, cross-workspace supersede 404 on both kinds, unknown brand route has no lineage), L4
  (open/close sends no request; no link/button/input inside), L5 and L5b (SYNTHETIC in-memory lists: one-sided, missing target, self,
  cycle, fork, unknown status, wrong-kind pointer, malformed pointer, duplicate, wrong brand, bad id, null vs missing successor, unknown
  provenance, hostile text, bad time, non-array), L6 static scope guard. **0 executed**: no syntax check, discovery, browser or test run
  (bounds: 0 runtime without admission). Existing tests unchanged; pin 1,012 unchanged.
- Limits / untested expectations: behaviour, CSS appearance and harness compatibility (B2 `Base` reuse, global-scope access to `const`
  helpers from CDP evaluation, error-page selector in L3, millisecond `created_at` ties) are unverified. Timestamps of a transition
  are the predecessor's recorded `updated_at` / `retired_at`; equality with the successor's `created_at` is not checked. A singleton
  approved decision also reads "Current approved decision of this lineage". Request observation covers the toggle window only, not
  exhaustive attribution. The legacy fact meta line still shows "Stated by you" for an unknown provenance (unchanged, out of scope).
  Later evidence needs an independently admitted run of this module plus `test_w1a`, `test_f2b` and the brand-page browser modules.
