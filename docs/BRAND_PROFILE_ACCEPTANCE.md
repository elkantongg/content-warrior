# CW-PARALLEL-BRAND-PROFILE-CONTINUITY-01 — brand profile editing continuity

Source-only package (dispatch #113, base main `301d71427be40f355c8cf7ee9444e4d4eb626729`). **0 executions** authorised
(no run, CI, browser, syntax check or parse). Criteria below were committed **before** any source change. Requirements:
W1a A2/A3/A7/A8, W1.5 W2/W3/W12, adaptive D1–D8. All test data fictional.

## Audit (actual producer, read before criteria)
- `POST /api/brands` → `h_brand_create` → `v.brand_create` (name required, unknown keys refused, each string `strip()`ped then
  control-character check, list caps values 20 / palette 24 / typography 12 / pillars 12; palette needs name + `#RRGGBB` hex,
  uppercased; typography needs role + family; pillar needs title; value non-empty) → `store.create_brand` (single transaction,
  `Conflict` 409 at `MAX_WORKSPACES`, no idempotency key) → 201 and the row from a separate `get_brand` read, version 1 unless a
  later write landed between commit and read.
- `PUT /api/brands/{id}` → `v.brand_update` (version positive int, at least one field) → `store.update_brand(id, base, fields)`:
  404 missing, 409 when `cur.version != base` (nothing written by this attempt), no-op returns `cur` and `[]` (version unchanged,
  no revision), otherwise one revision row + `version + 1`, then `{brand: get_brand(id), changed_fields}` from a separate read
  (the row may already be newer than `base + 1`). Validation 400 precedes the transaction.
- Shared `api()` returns only the JSON of a 2xx reply; the client cannot see the exact status code. It throws `StaleNavigation`
  when the workspace epoch changed (also after a committed mutation).
- Old page: palette filter dropped role-only rows, typography role/family filter dropped notes-only rows, pillar filter dropped
  description-only rows; no pending guard; no same-workspace leave guard; navigated unconditionally on any 2xx; any 409 called
  "nothing was overwritten" also for the create workspace cap.

## Rules (BP)
- **BP1 no silent omission.** A list row is *empty* only when every field is blank (palette hex blank or `#`). A non-empty row
  missing a required field (palette name or hex, typography role or family, pillar title) or with a hex that is not `#RRGGBB`
  is *incomplete*: Save is refused locally, each such row and field is marked with field-level text, the draft is untouched.
  Empty rows are dropped as before. Name blank refuses locally.
- **BP2 raw payload, server normalises.** The payload carries the raw typed strings (no client trim/uppercase); normalisation
  is the producer's. Field ordering, list order, limits, selectors (`#brand-form`, `#f-*`, `[data-list]`, `[data-k]`) and
  initial values are kept. `ws_color`/`ws_icon`, decisions and facts are never sent.
- **BP3 loaded shape.** Edit mode draws the form only when the GET row has the exact id, an integer version ≥ 1, string text
  fields and array lists; otherwise an error with no Save (no fabricated empty brand or version).
- **BP4 dirty.** Dirty = raw snapshot (8 texts + 4 ordered lists incl. empty rows, add/remove/picker) differs from the drawn
  snapshot, or an attempt is pending/unknown. Registered as `state.guards` (workspace switch) and `state.leave`
  (same-workspace navigation) and a page-local `beforeunload`, all owner-scoped; shared guards untouched.
- **BP5 owner.** Owner = mount generation + `state.nav` + `state.wsEpoch` + `location.hash` + form connected (+ active
  workspace = id in edit mode), checked immediately before every POST/PUT/GET and before every draw or navigation.
- **BP6 one attempt.** Submit freezes a deep copy of the payload and the loaded version, disables every fieldset control and the
  submit button, and refuses a second submit (also programmatic) while pending or after a definite save.
- **BP7 PUT receipt.** Definite only when the reply is `{brand, changed_fields}` with `brand.id === id`, integer version,
  `changed_fields` an array of known field names; `[]` ⇒ "No changes — version N unchanged" requires `version === base`;
  non-empty ⇒ this attempt committed version `base + 1`. Every sent field is compared with the row under conservative
  normalisation (trim only where JS trim and Python strip agree; hex uppercase); if the row is newer than `base + 1` or a field
  cannot be confirmed, the receipt is shown in place and names the newer version without attributing it.
- **BP8 create receipt.** A direct row with a `br_` id, version 1 and matching sent fields ⇒ definite; navigate only if owner.
  Malformed/other ⇒ unknown.
- **BP9 failure wording.** 400 = producer refused before writing (draft kept, editable). 404 = not in this scope. PUT 409 =
  this attempt rejected on a stale base (not "nothing was ever saved"). Create 409 = workspace limit. Network/5xx/malformed =
  "may or may not have been saved". No automatic retry, rebase, adoption or merge.
- **BP10 compare (PUT).** After 409 or unknown, an explicit "Compare with current version" does one GET per click (latest click
  wins), validates scope/shape, and lists per field: opened version vs current vs attempted (and the current unsent draft if
  it differs). Labels: unchanged / changed since you opened / matches / differs / unreadable. Never attributes a version.
  Changing the draft invalidates a shown comparison.
- **BP11 ambiguous create.** No automatic repeat POST, no invented id. Create is blocked with explanation; an explicit
  "Create again (may make a second workspace)" is the only path, plus the read-only workspace list link. Name matches are
  never treated as proof.
- **BP12 success navigation.** After a definite matching receipt: navigate to the brand page only if owner and no other
  registered guard is dirty; otherwise in-place receipt with a link.

## Test plan (authored, not executed) — `tests/test_brand_profile_browser.py`
T1 producer PUT no-op/changed_fields/version/409/400 (real server). T2 producer create 201 version 1 and normalisation.
T3 role-only palette, notes-only typography, description-only pillar, bad hex ⇒ local refusal, 0 PUT. T4 empty rows dropped.
T5 add/remove/picker dirty without input event; leave guard same workspace. T6 freeze + double submit ⇒ exactly one PUT.
T7 late reply after navigation ⇒ no draw/navigation. T8 real 409 ⇒ wording + compare one GET. T9 compare malformed/other-id
reply ⇒ unreadable. T10 after-commit lost reply (response-stage fault, real row committed) ⇒ unknown, not "not saved".
T11 real 400 ⇒ 0 revisions. T12 ambiguous create ⇒ no second POST without explicit click. T13 success ⇒ brand page,
ws_color/ws_icon/decisions unchanged. T14 escaping of current values in compare.

Predicted residuals (before code): the shared `api()` hides status codes; `StaleNavigation` after a committed mutation in a
switched workspace cannot be reported on the old page; same-hash redraw (`route()` on identical hash) can still redraw the
form; the workspace rail edit/create dialogs remain independent and are not covered; JS/Python whitespace differences are
handled conservatively ("could not confirm"), not exactly.

## Results (source only — nothing executed, nothing measured)
Criteria commit `4df2da4` precedes source `43d9444`; tests authored after. **0 of 14 planned methods executed** (none authorised),
so every BP item below is a *source claim*, not a pass.
- BP1–BP9, BP11, BP12 implemented in `brandEditPage` + `bpf*` helpers (`cw/web/app.js`). Shared `api`, `route`, `listEditor`,
  `readRows`, row factories, workspace dialogs, `brandPage`, decisions/facts untouched.
- **Deviation BP10a** (added during source, before any test, not in the preregistered list): after a valid comparison an explicit
  "Edit on top of version N" button rebases the draft onto the compared version; nothing is sent until the founder presses Save.
  Without it a PUT 409 was a dead end except reloading (losing the draft). Reviewer may reject it.
- Owner split: `mounted()` (generation, epoch, form connected) drives the dirty guards, because `route()` evaluates
  `state.leave`/`isDirty()` after the hash already changed; `owner()` (adds nav, hash, active workspace) gates every request and draw.
- A reply arriving while a leave dialog is open (form still mounted, hash changed) is not interpreted: the form unfreezes and the
  outcome is reported as unknown.
- The file splice was done with a short Python text-replacement script (a file edit, not a parse or run of product code).

## Residuals (expected, unverified)
R1 shared `api()` hides status codes: a 2xx with a malformed body is "unknown", never "saved". R2 `StaleNavigation` after a committed
mutation in a switched workspace cannot be reported on the old page. R3 same-hash redraw (`goHash` to the identical hash) skips
`state.leave` and can redraw the form. R4 the workspace rail create/edit dialogs are independent and not covered. R5 JS/Python
whitespace differences ⇒ "could not confirm", conservative only. R6 `collect()` marks are cleared only on the next Save. R7 the
`beforeunload` listener is removed lazily on the next unload event after the form is detached. R8 tests use the CDP Fetch domain;
response-stage faults (T10, T12) are simulated replies after a real commit, distinct from real producer outcomes (T1, T2, T8, T11).

## Amendment 1 — CW-PARALLEL-BRAND-PROFILE-CONTINUITY-02 (correction; preregistered before source)
Start: #114 `6e3790eb8e301f186ff693ea748022245911156c` + main `4a43aa1` (dispatch #115). Review 23:41 SGT findings. **0 executions**
authorised. These rules replace BP3, BP5, BP7, BP8, BP10, BP10a, BP11 and BP12 where they conflict.
- **BC1 no rebase, no repeat create.** BP10a button and the `force` path are removed. The base is the opened version for the life
  of the form; nothing changes it. After an unknown create every POST from this form is refused (button, Enter, programmatic
  `requestSubmit`); the page says how to check the workspace list, claims no identity, keeps the draft.
- **BC2 no retransmission.** After a PUT 409 or an unknown outcome, Save stays refused for this form; the only next steps are the
  read-only comparison and opening the brand page / reloading (leave guard still asks). 400/404/create-cap clear the attempt.
- **BC3 complete producer shape** (`bpfRowOk`), used for the initial GET, every receipt and every comparison: exact `br_` id (and
  equal to the route id), integer version ≥ 1, all 8 text fields strings (missing/null = malformed, `""` = genuine empty), lists
  arrays within caps; values non-empty strings; palette items exactly {name,hex,role} strings, name non-empty, hex `#[0-9A-F]{6}`;
  typography exactly {role,family,notes}, role/family non-empty; pillars exactly {title,description}, title non-empty.
- **BC4 canonical delta.** `bpfCanon` maps a sent value to the producer's form (strip, hex uppercase, missing optional item keys
  → `""`); a value with leading/trailing characters where JS trim and Python strip disagree (U+0085, U+FEFF, U+180E, U+200B) is
  *unconfirmable*. Expected `changed_fields` = fields whose canonical sent value differs from the opened row, in producer order.
- **BC5 PUT receipt.** Definite only when shape ok, `changed_fields` is an array of unique known names exactly equal to the
  expected delta, and: `[]` ⇒ version = base and every sent field equals the row; non-empty ⇒ version = base + 1 and every sent
  field equals the row. Anything else (malformed, duplicate, unrelated delta, older/newer version, mismatch, unconfirmable) ⇒
  *unknown*: draft stays dirty, Save refused, no "saved"/"no changes" claim, no clean baseline. A readable current version in
  the reply is reported separately as "the reply showed version N; this page cannot confirm it contains your save".
- **BC6 create receipt.** Definite only when shape ok, version = 1 and every sent field equals the row; then navigation by the
  route's own brand lookup (no extra list refresh). Otherwise unknown with no id or link.
- **BC7 comparison.** Explicit, one GET per click, latest click wins; drawn only if owner, attempt identity and draft snapshot are
  unchanged since the click and the reply passes BC3 with version ≥ opened version. Per field it shows the opened, current,
  attempted and unsent draft values (incomplete draft rows labelled) with labels: unchanged/changed since opened; attempted
  matches/differs/could not confirm against current; no attribution. Any input, picker, add or remove (capture-phase click, so
  detached Remove rows count) invalidates a shown or pending comparison.
- **BC8 owner.** Captured before the initial await: mount generation, `state.nav`, `state.wsEpoch`, `location.hash`,
  `state.shownHash`, `state.ws`. Checked before every request, draw and navigation, and the form must be connected inside
  `main()`. A reply received while not owner changes nothing on screen; it is recorded as unknown (late) and revealed only after
  the page is owner again and the founder clicks the status line. No timers, polling or automatic refresh.
- **BC9 guards.** `state.leave` composes with any previous handler instead of replacing it; the workspace guard is appended,
  never clearing others; a definite receipt clears only this form's dirty state. The previous mount's `beforeunload` listener is
  removed at the next mount, and on the first unload event after detachment.

Planned fictional tests (authored, not executed): U1 nested malformed/partial producer shapes refuse the form; U2 duplicate /
unrelated / no-op-with-version-change `changed_fields` and older/newer version ⇒ unknown, no success text, still dirty;
U3 real 400 vs simulated after-commit lost reply; U4 stale hash with still-mounted form ⇒ no status change; initial-load
staleness; U5 pending/done/unknown/409 refuse further PUT/POST incl. `requestSubmit`, and no rebase/create-again control exists;
U6 Remove and picker invalidate a pending comparison; complete ordered comparison values; U7 escaping; U8 leave-guard
composition keeps a prior handler.

## Amendment 1 results (source only — nothing executed, nothing measured)
Amendment commit `fa71566` precedes source `cb56a75`. **0 of 22 authored methods executed** (3 producer + 19 page: T3–T10, T12
rewritten, U1 ×1, U2 ×5, U4, U5, U6, U8; U3 = T10/T11, U7 = T8). Every BC item is a source claim, not a pass.
- BC1/BC2: rebase button, `force` path and create-again control removed; `send()` refuses whenever an attempt exists or a create
  ended unknown, so 409/unknown/done all block PUT/POST including `requestSubmit`. 400/404/create-cap clear the attempt.
- BC3–BC6: `bpfRowOk`, `bpfCanon`, `bpfEq`, `putDefinite`; old `bpfShapeOk`/`bpfSame`/`receiptOk` removed. The create path
  no longer refreshes the brand list (route() does its own lookup).
- BC7: five-column comparison; capture-phase click and draft-snapshot/attempt identity checks. BC8: `live()` captured before the
  GET; late replies set `late` and are revealed by clicking the status line. BC9: `state.leave` composed, `bpfUnload` cleanup.
- Residuals: R1, R2, R4, R5 (now "could not confirm" for U+0085/FEFF/180E/200B edges) unchanged. R3 same-hash `goHash` redraw still
  bypasses `state.leave` (shared route; not edited). R6 unchanged. R7 reduced to: listener stays until next mount or unload.
  R8 unchanged; U1's request matching and U8's direct `brandEditPage` call are test-only harness choices that may need adjustment
  on first run. After a 409/unknown the founder must reload (leave guard asks) to edit from the current version — deliberate
  (BC2), may feel restrictive. A 2xx whose row is newer than base+1 is reported unknown even if the save did commit.
