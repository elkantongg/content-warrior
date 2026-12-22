# CW-PARALLEL-TIMELINE-CHECK-TRACE-01 — shot-by-shot timeline check (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction `1857f48` (base main `096b63d`). Source only, **UNTESTED**. Not a release,
not an acceptance, not merged. Q12, F4-B.1 and historical regression `c751c2b` 1,071/1,072 remain FAILED. Synthetic/fictional data only.

## Audit (main `096b63d`, before code)
- `cw/timeline_check.py` `_compute` returns, when available: `shots` (plan order, current-plan shots only, never truncated) with
  `shot_id` (`sh_[0-9a-z]{4,16}`, `production.SHOT_RX`), `subject` (string or null), `planned_s` (number or null), `actual_s` (number or null:
  null when no frame rate, no live item or unknown position), `on_timeline` (int ≥0, clips matched by inference), `expected_from`
  (`assembly` | `link` | null), `ambiguous` (bool), `in_plan` (true), `trace` (`found` | `missing` | `untraceable`), `result`
  (`matches` | `differs` | `unknown`); `plan` {id `pl_<16 hex>`, number int ≥1, status `draft|approved|superseded`, revision int ≥1};
  `revision` (64-hex snapshot revision); `identity` {binding_id, timeline, timeline_unique_id (Resolve string or null), revision,
  snapshot_verified (bool), assembly_revision (64-hex or null), same_timeline_as_assembly (true|false|null), chosen_timeline (bool)};
  `read` {live, at, text}; counts, discrepancies, unknown, notes, truncated, not_compared. Unavailable: `{available:false, reason, timeline,
  discrepancies:[], unknown:[], notes:[]}` with no shots or identity.
- TI5 semantics: marks count for the Resolve timeline id in the named reading, not the name. `chosen_timeline` false = Resolve's timeline
  replaced since chosen; `same_timeline_as_assembly` false = same name, different timeline; null = cannot be established.
- `cw/web/footage.js` `timelineCheckSection` (used by Production and the Editing studio) shows headline, 10-char revision, plan
  number/status, differences, unknowns, notes, never-compared and truncation, but no shots table or identity detail.

## Criteria (fixed before code)
- **TC1** Provenance block (`tl-provenance`, read-only): exact plan number, revision and status (allowlisted label; other value →
  "unrecognised status"); exact full timeline revision (64-hex else "unavailable"); Resolve timeline id as literal text (≤200 chars, string
  only, else "unavailable"); assembly revision (64-hex) or "none recorded". No validity inferred from a matching name.
- **TC2** Reading: "live read" only when `read.live === true`, "stored reading" when `=== false`, else "unknown"; snapshot "verified" only when
  `snapshot_verified === true`, "not verified" when `=== false`, else "unavailable"; chosen timeline "chosen" / "replaced since chosen" /
  "unknown"; same as assembly "same" / "different timeline" / "cannot be established" (null) / "unknown" (other). Data attributes carry the
  same canonical tokens.
- **TC3** Shots table (`tl-shots`) on an available report, rows in returned order, `data-shot` only for a valid shot id (else row shows "—").
  Columns: shot id/subject (string only), planned s, measured s (finite ≥0 numbers to 2 dp; null or invalid → "—", never 0), clips matched
  (non-negative integer else "—"), expected source (assembly / current link / none: untraceable / unknown), trace (found / missing / untraceable /
  unknown), matching (inferred, or ambiguous), comparison (server result, labelled technical, not quality or approval).
- **TC4** A row with `result === "matches"` that is ambiguous, or shown while `snapshot_verified !== true`, is labelled "matches (unconfirmed)",
  never a plain match. Missing ≠ untraceable ≠ no footage (expected source none). Unknown stays unknown. Unrecognised enum → neutral "unknown"
  label and `data-*` token `unknown`; lookups use own-property allowlists (no inherited names).
- **TC5** Zero returned shots → explicit "The plan has no shots to compare." distinct from unavailable report; `shots` absent/non-array on an
  available report → "Shot detail is not available in this report."; no completeness or target claim.
- **TC6** Unavailable report renders no provenance or shots table (reason, read button as before).
- **TC7** Existing headline, `tl-summary`, `tl-read-state`, diffs and their mark buttons, `tl-unknown`, `tl-notes`, `tl-not-compared`,
  truncation notice, `dataset.result`, test IDs and order of those blocks unchanged; new blocks appended after them and before the read button.
- **TC8** Text only (`h` with `text`), no innerHTML, links, media names, paths, arbitrary object printing or new controls.
- **TC9** No new network, cache, timers or polling; no change to read/mark payloads, revision guard or errors. New blocks rebuilt by each
  existing `draw` (replaceChildren), so scope change and unavailable leave no stale rows.
- **TC10** Only `timelineCheckSection` and new read-only helpers in `cw/web/footage.js`; no server/API/schema/shared helper changes.

## Test source (authored, not run)
`tests/test_parallel_timeline_check_browser.py`: REAL ENDPOINT over the FAKE Resolve with the existing F4-A browser fixture pattern
(Studio, links, assembly, `FL.gui_trim_end`, one founder click per Resolve read) for both Production and Editing; BROWSER-ONLY fixtures
labelled `synthetic_state` (api wrapper replaces fields of one real GET) for ambiguous/unknown/replaced/unverified/malformed/zero shots.
Asserts order, null vs zero, read vs stored, scope redraw, no extra requests/timers/controls, legacy labels intact. Writes nothing under
`evidence/`. Inventory pin 1,012 (`tests/run_regression.py`) is unchanged; discovery would add the authored methods only when admitted.

## Results (source only, UNTESTED)
- Commits: criteria `e30371039acea763a1238ce5e97d349d4ed1a989` before source `bc0e1defd39701a8d4648da4c65edf2fe4c24019`; tests
  `8bc55ce98e8fa122094e119c22f3d81aa2996824`; report = branch head. Branch `claude/epic-carson-lspbjc` from main `1857f48` (= `096b63d` +
  instruction) only; excludes every other parallel branch.
- `cw/web/footage.js`: `timelineCheckSection` appends `tlProvenance(d)` and `tlShots(d)` before the read button; new read-only helpers only.
  `footageSection`, production.js, editing.js, app.js, server and payloads unchanged.
- Tests: 6 methods authored (3 REAL ENDPOINT, 2 `synthetic_state`, 1 static), **0 executed**: no syntax check, discovery, browser or test run
  (no admission). Pin 1,012 unchanged; an admitted run would discover +6.
- Limits: unexecuted, so selectors, fixture timing (`clip` needs ffmpeg; `gui_trim_end` 1.60 s expectation copied from the F4-A journey)
  and the B-workspace project helper are unverified. Durations are shown to 2 dp (server stores 4). `timeline_unique_id` is printed as literal
  text (≤200 chars) because no grammar is documented. Legacy `tl-read-state` still truncates the revision and assumes a valid shape (unchanged
  by scope). "Matches (unconfirmed)" is a presentation rule over the server row result, not a server change.
