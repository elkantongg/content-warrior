# CW-PARALLEL-WORKSPACE-IDENTITY-CONTINUITY-01 — criteria (fixed before source) and results

Task: `docs/AGENT_HANDOVER.md` (ChatGPT section, READY 22 Dec 2026). Base main `f71c7a2` (= `8ec762f` + coordination only).
Source-only package. **0 executions** of any test, syntax check, parse, browser, CI, install or inference. Not acceptance.

## Scope
`wsForm`, `createWorkspaceDialog`, `editWorkspaceDialog` and new `wi*`-prefixed local helpers in `cw/web/app.js`; this file;
`tests/test_wic01_browser.py`; `docs/PROGRESS.md`; Claude's handover section. No change to `dialog()`, `api()`, `route()`, guards,
`setWorkspace`/`switchWorkspace`/`applyWorkspace`/`wsTile`/`renderRail`, `brandEditPage`, backend, schema, contracts or evidence.

## Producer facts (read from source at base)
- `POST /api/brands` → 201 with the full brand row (`create_brand` re-reads after COMMIT). `version` starts at 1. Validation 400
  (`ws_color` `#RRGGBB` upper-cased, `ws_icon` in the fixed set, `name` stripped, 1–120 code points, no control characters).
  Cap 200 → 409 Conflict. No idempotency key: a resent POST creates a second workspace.
- `PUT /api/brands/{id}` with `version` → 200 `{brand, changed_fields}`; stale version → 409; identical values → same version, `[]`
  (no revision). Any changed field records one `brand_revisions` row and `version + 1`. The returned row is re-read after COMMIT, so
  it can already include a later concurrent update.
- `GET /api/brands/{id}` → row; foreign/unknown id → 404.

## Criteria (WI1–WI14)
| ID | Criterion |
|----|-----------|
| WI1 | Existing identity UI kept: `#ws-name-input`, `#ws-color-input`, `.swatch[data-color]`, `.icon-opt[data-icon]`, preview, `#dialog-confirm`, `#dialog-cancel`, `dialog[data-testid=ws-dialog]`, explicit Create/Save. Existing W1.5 W1/W2/W12 click-through paths unchanged in outcome. |
| WI2 | Form read is total: name (trimmed, 1–120 code points, no control characters or lone surrogates), colour **only** from the typed hex (`#RRGGBB`), icon from the fixed set. Any invalid field ⇒ visible inline message and **no request**. An incomplete/invalid typed hex never falls back to the previous swatch; the preview and swatch state show no colour for it. |
| WI3 | Edit opens only after a scoped, validated `GET`: exact `id`, positive integer `version`, name/colour/icon valid. A malformed reply opens a read-only notice with Save disabled, never a form pre-filled with invented values. Genuine new-input defaults (create) are distinct from malformed existing data. |
| WI4 | Owner `{nav, hash, wsEpoch, ws}` is captured before the first await of each dialog. Edit is not opened if the owner changed while the `GET` was pending (or if the id is not the active workspace). Every settled path rechecks the owner before any switch, refresh, route or redraw. |
| WI5 | While a request is pending all form controls, Confirm and Cancel are disabled and Escape is blocked; a second confirm (click or programmatic) sends no second request. |
| WI6 | Create receipt is accepted only if: object, `id` `br_` + 16 hex, id not already in the pre-create list, `version === 1`, name/colour/icon equal the submitted canonical values, `created_at`/`updated_at` strings. |
| WI7 | Definite refusal (HTTP 400/409/413/422 with a reply) ⇒ draft kept, explicit message, user may correct and submit again. Anything else (network failure, non-JSON/invalid receipt, 5xx, other status, workspace changed before the reply could be shown) ⇒ "outcome unknown": draft kept, Confirm stays disabled for this dialog, no retry, no guessed identity, instruction to check the rail. |
| WI8 | After a valid create receipt the list is refreshed (existing `brands(true)`); the new id must appear in it. Switch to it only if the owner is exact and `isDirty()` is false; otherwise the dialog stays open with a truthful receipt and an explicit "Open workspace" action that uses the existing `switchWorkspace` guard. Guards and `formDirty` are never cleared by these functions. |
| WI9 | Edit sends exactly `{version (frozen at open), name, ws_color, ws_icon}`. No local change ⇒ no request, explicit notice. |
| WI10 | Edit receipt accepted only if: `brand.id` exact, `changed_fields` an array of unique identity field names equal to the set expected from opened→attempted, `brand.version === opened + 1` when changes are expected, brand values equal the attempted canonical values. Otherwise "saved state uncertain": no success claim, Confirm disabled, comparison available. |
| WI11 | 409 conflict: draft and opened base kept, no rebase/adopt/overwrite, Confirm disabled; explicit "Compare with current" does one owner-checked read-only `GET` and shows opened / current / attempted name, colour, icon. No other request. |
| WI12 | After a verified edit with exact owner: refresh list and header (existing `brands(true)` + `applyWorkspace()`); redraw the page (`route()`) only if nothing is dirty, otherwise keep the page and say so. Not owner ⇒ no refresh/route; truthful receipt. |
| WI13 | Requests: create sends one `POST /api/brands` (+ existing refresh `GET /api/brands` + existing route behaviour after switch, incl. its `PUT /api/workspace-state`); edit sends one `GET /api/brands/{id}`, at most one `PUT /api/brands/{id}`, existing refresh/route; comparison one `GET`. No polling, persistence, new route or record. |
| WI14 | All text via `textContent`; no cross-workspace data rendered; no inference. |

## Test plan (authored, not executed)
`tests/test_wic01_browser.py`, fresh temp server per class, fictional names. Real producer: create, edit/version/revision, no-op,
cap via API setup (labelled), independence of two workspaces. Simulated faults (labelled): `Fetch.fulfillRequest` with malformed,
wrong-scope or contradictory bodies; held requests across workspace switch / hash change; network failure. Producer row counts and
request logs asserted. Bounded waits only.

## Results (source only, 0 executed)
Commits: criteria `4977c07` → source `e1e8718` → tests `bfa5f6a`. 15 authored test methods in `tests/test_wic01_browser.py`,
**0 executed** (no syntax check, parse, browser or CI). No criterion is claimed as passed.

Residuals and disclosed limits:
- Held outcomes (receipt, not-opened, conflict, uncertain) are shown through the shared `dialog()` status area, which styles them as
  `errorBox` alerts. Changing that is a shared-dialog change, out of scope.
- Name canonicalisation is approximated (`trim` vs Python `strip`, which also removes `\x1c`–`\x1f`); a mismatch fails closed
  ("outcome unknown"/"uncertain"), never a false success.
- Removed the open-time discard prompt from create (creating discards nothing); the existing `switchWorkspace` guard is used for the switch.
- A committed edit whose reply arrives after a route change is reported, but the rail/header are not refreshed until the next list load.
- `edit` `version === opened + 1` rejects a reply re-read after a concurrent later commit (fails closed as uncertain).
- Shared `api()` GET discard and shared `dialog()` lifecycle are unchanged; the mutation uses a local `wiSend` so a committed reply
  is always read. Escape is blocked only while pending.
- The old create path's `state.formDirty = false; state.guards = []` clear is gone; W1.5 test_a/test_c outcomes are expected unchanged but unverified.
