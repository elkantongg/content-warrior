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
