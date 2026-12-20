# CW-PARALLEL-OVERVIEW-DECISION-TRIAGE-01 — overview decision and blocker triage (parallel, source only)

Status: **PROPOSED / UNTESTED** parallel branch work (founder parallel delegation `042fd97`, instruction `079e91c`). This doc does not
amend accepted W4-A / W4-B results; Q12, F4-B.1 and `c751c2b` 1,071/1,072 remain FAILED. No merge, release or gate change.

Baseline: main `079e91c26958e7d78bbff60228bdbc75d7239b27` (= `ca65268` + instruction). Excludes pinned navigation `4d7c401` / `ac74a29`,
versions `aff4bb0`, freshness `526e4e4` and evidence branches. No change to inline.js, versions.js, office.js, app.js, server, schema or API.

## Audit (before code)
- `GET /api/brands/{b}/projects/{p}/overview` → `state` from `Office._state` (`cw/office.py`): `pending[]` = `{kind, label, ref}` with
  kinds `direction_draft, plan_draft, plan_outdated, suggested_date, proposal, task_review, edit_proposal, output_decision`; `missing[]` =
  `{label, for, ref}` (ref kinds `task, edit_op, production`; no `kind` on the row). Sentinels: `{..., truncated: true}` rows for >50 editing
  proposals (pending), >20 reconciliation ops and >20 footage gaps (missing); `state.truncated` = their labels. `items[]` =
  `{key, label, states ⊆ STATES, detail, record|null, holder}`; records seen: `brief {kind, version}`, `direction {kind, id}`,
  `plan {kind, id, status, revision}`. `cw/overview.py` `_truncation` → `d.truncated` `{list: {total, shown}}` plus `state` labels.
- `cw/web/overview.js`: flat pending/missing lists (`li[data-pending]`, `ov-missing`), progress table (`tr[data-item]`, `stateChips`),
  truncation notice `ov-truncated`. No search, category, counts or progress deep links. `refHref` (app.js) maps
  `brief, direction, plan, proposal, task, edit_proposal, edit_op, asset, conversation, production`; `task/asset/conversation` need an id.
- Existing guards (`tests/test_w4a.py` U6/U8): no timers, no POST/PUT/DELETE, exactly one `await api(` in overview.js, no
  approve/execute/acknowledge/reject control text. `test_w2a_browser`/`test_w4a_browser` selectors on `[data-pending]`, `ov-pending`.

## Criteria (fixed before code)
- **OT1 decisions/blockers independent.** Decisions (`state.pending`) and blockers (`state.missing`) each get their own category filter
  (`ov-decision-cat`, `ov-blocker-cat`) and their own count (`ov-decision-count`, `ov-blocker-count`): "Showing N of M returned …", where
  M counts real rows only (no sentinels).
- **OT2 category.** Decision category = row `kind`; blocker category = `ref.kind`. Known kinds have a human-readable name; an unknown kind
  shows "Other (kind)"; no kind shows "Uncategorised". Category options are only those present in returned real rows, first-appearance order.
  Each row shows its category text.
- **OT3 search.** One search input (`ov-triage-search`) filters both lists, case-insensitive and trimmed, over label, `for` and category
  text of returned rows only; a visible hint says omitted items are not searched.
- **OT4 reset.** `ov-triage-reset` clears search, both categories and the progress state filter, restoring every row.
- **OT5 order and completeness.** Unfiltered, every returned row is shown in server order with its existing link, `data-pending` and
  `data-ref` attributes; filtering only hides rows (`hidden`), never reorders, ranks, marks resolved or adds rows.
- **OT6 empty vs no match.** A genuinely empty list keeps the existing empty text. A filter that hides every real row shows a distinct
  no-match message (`ov-decision-nomatch` / `ov-blocker-nomatch`), never "nothing waits". If only sentinels were returned, say so; never
  imply nothing waits.
- **OT7 truncation always visible.** Sentinel rows (`data-truncated`) stay visible under every filter and are excluded from counts; the
  `ov-truncated` notice is unchanged. No total is fabricated and no omitted row is fetched.
- **OT8 progress filter.** `ov-progress-state` lists only states present in returned `items[].states` (vocabulary order, unknown appended),
  plus "not tracked" when an item has none. A row shows when its states include the chosen state; all chips/details stay; count
  `ov-progress-count`; no-match `ov-progress-nomatch`.
- **OT9 progress deep link.** A new "Record" column links (`ov-item-link`) only when `item.record` exists and `refHref` returns a target
  (kinds needing an id require one); otherwise an explicit "no direct link" marker (`data-link=unavailable`). No mutation controls, no
  stage ordering.
- **OT10 local, reset by route.** Controls are created per render, hold no global state, and reset on project/workspace/route change; no
  cross-scope rows. Filter actions make zero network requests and no writes.
- **OT11 guards kept.** One `await api(` per render, no timers/polling/caching, no POST/PUT/DELETE, no forbidden control text; editing,
  production, relationships, conversations, entry, agency and moodboard sections unchanged.
- **OT12 safe text, accessible.** All server text via `textContent`; every control has an accessible label and is a native keyboard
  control; counts are `aria-live="polite"`.

## Tests (authored, not run)
`tests/test_parallel_overview_triage_browser.py` (new). Existing tests and the inventory pin 1,012 are unchanged. Results below.

## Results (source only, UNTESTED)
- SHAs: criteria `2b463cdcfbc2252d0b7a81d9d4b698590bcdccb3` before code `83283d897e15ab1b927fc06d2b1b38a27216f5a5`; tests
  `6652d9a5e751a01007f639402e5bc8b94bfa4b0f`; report = branch `claude/epic-carson-qbmhjc` head.
- Changed: `cw/web/overview.js` only (pending/missing block rebuilt by `ovTriage`/`ovTriageList`; progress table gains a state filter and a
  "Record" column; other sections untouched). New `tests/test_parallel_overview_triage_browser.py`: 7 test methods (6 browser: 5
  browser-only fixture `synthetic_state`, 1 real endpoint; 1 static source guard). **0 executed** — no syntax check, discovery, browser or
  test run (no admission). Static self-review against OT1–OT12 and the existing W4-A U6/U8 guards (one `await api(`, no timers, no writes,
  no forbidden control text) only.
- Discovery delta when admitted: tests 1,012 → 1,019 (+7); the pin in `tests/run_regression.py` is deliberately unchanged.
- Evidence-write isolation: the new module writes nothing under `evidence/` and uses its own Studio temp dir; it needs Chrome and the
  ffmpeg-backed W3-B fixture (real-endpoint case and fixture setup), so it is a Mac/admitted-runner job.
- Limits: unverified in a browser; the existing `test_w4a_browser`/`test_w2a_browser` selectors are kept by construction, not by run.
  Category names for known kinds are presentation text chosen here. Search covers returned rows only. Rows now carry a category span, so
  any external test comparing whole `li` text exactly would change (none found in `tests/`). Real-endpoint case borrows `test_w4b` helpers
  (`call`, `plan`, `pb`, `shot`); a change there affects this test.

## Correction 02 — CW-PARALLEL-OVERVIEW-DECISION-TRIAGE-02 (criteria fixed before code)
Instruction main `2553f9a` (review of `b37d9c6`, PR #14). Continues from `b37d9c6` on `claude/epic-carson-ssxsjo`. OT1–OT12 and
W4-A/W4-B criteria remain. Only `cw/web/overview.js`, this file, the existing parallel test file, PROGRESS and the Claude handover change.
Shared `refHref`/`stateChips` (app.js/office.js) are not modified.
Prerequisites verified at source: `Production.state_items` emits footage gaps and the P10b sentinel only when a `footage_links` row
exists; `W4bProduction.plan` builds/approves only; `test_w4b.test_p10b_truncation_disclosed` POSTs one link to `sh_m0000` with
`assets["a"]` → 21 `Footage capture` rows (20 + sentinel). Real ids match `[A-Za-z0-9_]` (`store.new_id`, `planning.ITEM_RE`).
- **OC1 real-endpoint fixture.** After the valid 25-shot plan, POST one founder-declared footage link (`sh_t0000`, Studio's fake
  `assets["a"]`, 0–9) → 201. Assert 24 gaps: exactly 21 `Footage capture` missing rows, the last the only truncated one, labelled
  "4 more shots …"; `state.truncated` contains it; a real `edit_proposal` pending row. Exact GET rows equal the visible rows (label,
  order, sentinel flag) before filters, after filters (sentinel only visible) and after reset; `ov-truncated` text identical before/after.
  No real Resolve/media (fake Resolve, synthetic files) as in W4-B.
- **OC2 own-key category.** Category text only from an own key of the known-kind table; `constructor`, `toString`, `__proto__`,
  `hasOwnProperty` and any other unknown kind show literal "Other (kind)"; non-string/empty kind "Uncategorised".
- **OC3 own-key state chips (overview only).** Known states keep label, `tag sop-<state>` class and `data-state`, in given order, every
  state kept. Unknown states (incl. inherited names) show the literal text with class `tag` only and literal `data-state`; non-array
  states → "not tracked". State filter option text from own key, else literal; known vocabulary order then unknown in first appearance.
- **OC4 safe links.** Overview triage/progress link only when the ref is a non-null, non-array object whose `kind` is an own key of
  the supported kinds (`brief, direction, plan, proposal, task, edit_proposal, edit_op, asset, conversation, production`); `task, asset,
  conversation` need an id; any present id must be a string matching `^[A-Za-z0-9_-]{1,128}$`; the `refHref` result is used only if a
  nonempty string starting `#/`. Otherwise literal text (decisions/blockers) or "no direct link" (progress). No new route or invented
  target. Other overview sections keep the existing `link`.
- **OC5 synthetic fixture consistency.** Synthetic `truncated.state` lists both sentinel labels; the test asserts both in `ov-truncated`.
  Literal-escaping checks are scoped to `ov-pending` and `ov-progress` only.
- **OC6 adversarial cases.** Synthetic rows with kinds/states/ref kinds `constructor`, `toString`, `__proto__`, an ordinary unknown,
  absent required ids, malformed ids (non-string, `a&b`), non-object refs, plus existing valid links: asserted labels/links/chips/no fake
  `href`.
- **OC7 unchanged behaviour.** All real rows and sentinels shown, counts/empty/no-match/reset unchanged, zero requests on local
  filters, one `await api(`, no timers/writes; decisions-made-elsewhere, relationships, agency and server contract unchanged.

## Correction 02 — results (source only, UNTESTED)
- SHAs: criteria OC1–OC7 `0517a65bf1b496b9172faecde8fa02f97c872c80` before code `2c0652dfcd93bde02f8936b7a733a622eaec9b95`; tests
  `c0b723dd4caf559bf83440fa997c5f4b7c4c81fe`; report = branch `claude/epic-carson-ssxsjo` head (descendant of `b37d9c6`, no merge/rebase).
- Code (`cw/web/overview.js` only): `ovOwn` own-key lookup for category and state text; `OV_REF_KINDS` supported-kind allowlist with
  required ids, `OV_ID_RE` id check, `refHref` result accepted only as a `#/` string; triage/progress use local `ovLink`/`ovStateChips`;
  other sections keep the existing `link`; shared `refHref`/`stateChips`/app.js unchanged. `data-ref` only from a string id.
- Tests (`tests/test_parallel_overview_triage_browser.py`): 8 methods (7 browser: 6 `synthetic_state` incl. new OC6 adversarial case,
  1 real endpoint now with the W4-B P10b footage link; 1 static guard). Escaping scoped to `ov-pending`/`ov-progress`; synthetic
  `truncated.state` names both sentinels. **0 executed** (no syntax check, discovery, browser or test run; no admission). Discovery delta
  when admitted: 1,012 → 1,020 (+8); pin unchanged.
- Evidence-write isolation prerequisites (unchanged): writes nothing under `evidence/`; own Studio temp dir; needs Chrome and the
  ffmpeg-backed W3-B fixture (fake Resolve) → Mac/admitted-runner job only.
- Limits: unverified in a browser. Expected strings (counts, "4 more shots …", category texts) are derived from source reading, not
  observed. Ids outside `[A-Za-z0-9_-]{1,128}` now render as text without a link (none exist in current id generators). A future
  `refHref` kind needs adding to `OV_REF_KINDS` to link from the overview triage.
