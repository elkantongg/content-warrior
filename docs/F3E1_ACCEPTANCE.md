# F3-E.1 Execution integrity closeout: acceptance criteria and results

Baseline `f1897a1`. F3-E is conditionally accepted, and amendment A1 is ratified. Everything above **Results** was written and
committed **before code**. All data is fictional. Only the TEST FIXTURE runtime and pasted text are used (NOT AI). There is no
hidden Q2 access, F3-F/G, live inference, Resolve, spend, dependency or redesign. F3-E criteria, fixtures, A1, historical evidence
and the Q2 seal are unchanged.

## Investigation (code read before criteria)
1. **Accounting.**
   - `conversations.send` checks the cap by counting today's assistant messages with status `ok`/`failed` (non-bridge). It
     counts **before** the call, outside any reservation. The count includes failures where nothing was sent: no runtime, a
     context over budget.
   - `runs` counts those messages plus `specialist_runs.calls`.
   - Check-then-call is not atomic. Concurrent or mixed-route requests at 49/50 can each pass the check, so the cap can be
     exceeded.
   - Retry and more-context go through `send`; they are counted, but are indistinguishable by route.
   - A run counts a `RuntimeFailed` as 1 call. A conversation counts every `failed` as 1, including nothing-sent failures.
2. **Import parity.**
   - The run import route marks the proposal with the task's placeholder marks.
   - The ordinary route (`/proposals/requests/{rq}/import`, `Bridge._import`) for the same run-linked request does **not**. This
     is a bypass of R6 "output marked".
   - Neither route re-checks a held task mark at import.
   - W2-B (non-run) requests for an Office task neither refuse a held task (R6 "refused if any input is held") nor mark the
     proposal.
   - Validation, authority, delegation, rejected fingerprints and staleness already run in `_import`, so they are shared by both
     routes.
3. **Repeats.**
   - A double-clicked or retried confirm creates a second batch and repeats the calls; there is no replay key.
   - Failure paths keep stored identities, but this is not tested.

## Fixed rules (R1–R8)
- **R1 One ledger.**
  - Every integrated model call goes through one ledger: table `ai_calls`, migration v21, module `cw/calls.py`.
  - Each row has a route (`conversation` | `proposal` | `retry` | `more_context` | `specialist_run`), a reference, a UTC day
    (`runtime.today()`) and a state: `reserved` → `sent` | `failed` | `released`.
  - **Counted** = rows of today in `reserved`, `sent` or `failed`, across all workspaces (the cap is per runtime, as before).
  - The manual bridge is never counted (0 calls).
- **R2 Atomic reservation.**
  - A slot is reserved inside `BEGIN IMMEDIATE`: count, then insert. Reservation happens immediately before the call, or, for a
    batch, for all its runs in the transaction that creates the batch.
  - If `counted + n > DAILY_CAP` (50), nothing is reserved. Then:
    - a conversation route raises `CapReached` (429) before the user message is stored, using the unchanged early check;
    - a cap lost to a race between that check and the reservation stores the turn as `failed` with "the daily limit … nothing
      was sent", 0 calls;
    - a batch is refused with `daily_cap` (409), and no batch or run is created.
- **R3 Consistent failure counting.**
  - `sent`: a reply arrived (whatever its contract state).
  - `failed`: the request may have left Content Warrior (`RuntimeFailed`: timeout, HTTP error, malformed provider response);
    counted.
  - `released`: nothing left Content Warrior (`RuntimeUnavailable`, context over budget, a refused or stale run, or a run not
    reached after a stop); not counted.
  - A crash between reserving and settling leaves `reserved`, which is counted (the conservative side).
- **R4 Import parity.** Both import routes use `Bridge._import`. For a request whose selection names an Office task, `_import`
  reads the task's marks:
  - `held` → stored `invalid` with the error "held: …";
  - `placeholder` → the proposal gets the same marks.
  - The run route adds no marks of its own. Request creation for an Office task (W2-B and runs) is refused while the task is
    `held`.
  - Staleness, validation, authority, delegation and rejected-fingerprint checks are unchanged and shared by both routes.
- **R5 Drafts.**
  - Rejected-op fingerprints keep refusing exact repeats on every route.
  - Run packages keep withholding rejected, unapproved and invalid AI text (F3-E X7).
  - **Limitation (documented, not fixed):** a reworded repeat of a rejected change is not detected. Matching is exact by
    fingerprint, and run packages no longer carry the rejected text that would let a model avoid paraphrases.
- **R6 Replay key.**
  - `confirm` accepts an optional `request_key` (W4-C.1 key format) and stores it with a digest of the body.
  - The same key with the same body returns the existing batch with `replayed: true`, 200 and no new reservation or call. The
    same key with a different body is refused (409).
  - Concurrent submissions are serialised by the batch-creating transaction.
  - The UI sends one key per preview.
- **R7 Identities on failure.** A stored run identity is never rewritten. After a failure or stop, `next` on that batch is
  refused (409). A new attempt needs a fresh preview and confirm. A bridge run accepts exactly one reply (a second import is 409).
- **R8 Fixture sentinels (test-only).**
  - In TEST FIXTURE mode a queued reply `__CW_FIXTURE_FAIL__` logs the payload (an attempted call) and raises `RuntimeFailed`.
  - `__CW_FIXTURE_UNAVAILABLE__` raises `RuntimeUnavailable` without logging.
  - Real runtimes are unaffected.

## Preregistered expectation changes (mechanical, from migration v21)
- `PRAGMA user_version` 20 → 21 in `test_f2b.py`, `test_f2c.py`, `test_w1_5.py`, `test_w1e.py`, `test_w2a.py`, `test_w4c.py`,
  `test_w4c1.py`.
- `ai_calls` added to the A1 new-table sets in `test_w1_5.py` and `test_w2a.py`.
- `ai_calls` excluded and asserted empty in `test_w4c.py`.

No other existing expectation, F3-E fixture or criterion changes.

## Controls: `tests/fixtures/f3e1_controls.json`, SHA-256 `a873863d9fa32028c6f9c2a3b22163d43ceabc992e985e611c8ff7755a2f0497`
27 controls: A1–A10b (accounting and cap), B1–B5b (import parity), C1–C3 (drafts), D1–D5 (repeats and failures).
B1, B2 and B5 are expected to **fail at baseline** (the bypasses above). The baseline outcome is recorded before code.

## Amendment B1 (disclosed after regression run 1, before any further test change; founder ratification requested)
Regression run 1 (`evidence/f3e1/regression_run_1.txt`, kept) gave 517/518. The one failure is
`test_f2c.F2c.test_h12_tables_immutable_and_cap`, line 304. It is a source-text check that `conversations.py` still contains
the message-count clause excluding `manual_bridge` "that gates the cap". R1 replaces that count with the ledger, so the clause
is gone by design. The preregistered list missed this expectation.

Proposed edit, which keeps H12's intent (a bridge reply is never counted toward the cap):
- the source check becomes `calls.counted(c)` in `conversations.py`;
- add a behavioural check that the bridge reply added no `ai_calls` row.

The H12 SQL assertion on the stored message is unchanged. No F3-E.1 criterion, control, rule or threshold changes. G6 is
reported for run 1 (failed: 1) and run 2 (under B1) separately.

## Acceptance criteria (fixed before code)
| # | Criterion |
|---|---|
| G0 | Preserved: the F3-E fixtures SHA, A1, registry `f3a1-31`, the Q2 validator SHA, `PROPOSE_RULES`/`ADVICE_RULES`; `test_f3e` 9/9 and `test_f3e_browser` pass unchanged |
| G1 | Each route records exactly one ledger row per call, with the right route and state (A1–A5); failures are counted per R3 (A6a/b, A7a/b) |
| G2 | The cap holds across routes and under concurrency: A9a/b exact; A10a/b counted never > 50 and fixture calls = slots granted |
| G3 | Import parity on both routes for placeholder, held, stale and authority (B1–B4); W2-B held refused and placeholder marked (B5a/b) |
| G4 | Exact rejected repeats refused on both transports (C1); canaries 0 (C2); the semantic-repeat limitation is shown and documented (C3) |
| G5 | Replays and failures: D1–D5 exact; `calls_made` = ledger counted rows for every batch in the suite |
| G6 | Full regression 0 failures; Resolve closed |

## Results (session 54)
**Code:**
- `cw/calls.py` (new ledger) and `cw/store.py` v21 (`ai_calls`, which can be settled only once and never deleted; batch
  `request_key`).
- `cw/conversations.py`: every integrated send reserves just before the call and settles after.
- `cw/runs.py`: the whole batch is reserved with the batch; the replay key; the run route adds no marks of its own.
- `cw/proposals.py`: R4 held/placeholder handling in `_import`, plus the held refusal at request creation.
- `cw/runtime.py`: R8 fixture sentinels. `cw/server.py`: a replay returns 200. `cw/web/agency.js`: one key per preview.

**Evidence** (`evidence/f3e1/`):
- `baseline_probe.json`: recorded before code, from `tests/f3e1_baseline_probe.py`.
- `controls_results.json`, dev runs 1–2, regression runs 1–2. All are kept.

**Baseline (before code):**
- B1 confirmed: an ordinary-route import of a run-linked placeholder request had 0 marks.
- B2 confirmed: a held task imported as `proposed`.
- B5a returned 409 for a different reason, missing role delegation, not "held".

| # | Result |
|---|---|
| G0 | **Pass**: controls SHA, F3-E fixtures SHA, registry, Q2 validator SHA, ADVICE rules/label. `test_f3e` 9/9 and the browser test 1/1 pass without being edited. |
| G1 | **Pass**: A1–A5 each wrote exactly one ledger row per call, on the right route. The bridge wrote 0 rows. A6a: conversation `failed`, 1 attempted call. A6b: `failed` + `released`, `calls_made` 1, runs [failed, not_run], batch stopped. A7a/A7b: `released`, 0 calls sent. |
| G2 | **Pass**: A9a: 48 + 3 refused, 409, 0 batches, 0 calls. A9b: the batch of 2 reaches 50; then message, retry and more-context each got 429, and a batch of 1 got 409. Two fixture calls in total. A10a: 6 concurrent messages at 49 → 1 call, counted 50. A10b: a batch and 4 messages concurrently → 1 call, counted 50. Requests that lost the race were stored as `failed` "nothing was sent". |
| G3 | **Pass** on both routes: B1 placeholder marks on the proposal. B2 held → `invalid` "held: …", plan unchanged. B3 stale → 409 and `invalid`. B4 locked → `invalid`. B5a: a W2-B request for a held task → 409 "held", nothing created. B5b: a W2-B placeholder import is marked. |
| G4 | **Pass**: C1 exact repeat → `invalid` "repeats a change you rejected", on both transports. C2: 0 rejected and 0 unapproved canary hits in payloads and packages. C3: a reworded repeat is `proposed`; the limitation is confirmed and documented. |
| G5 | **Pass**: D1 replay → 200, same batch, 0 new calls or rows. D2 → 409. D3: 4 concurrent confirms → 1 batch, 2 calls. D4: identities unchanged; `next` → 409; a fresh preview has the same identity and finishes. D5: a second import → 409, 1 proposal. `calls_made` equals the ledger's counted rows for every batch. |
| G6 | **Run 1: failed** 517/518: H12's source-text cap clause (amendment B1, committed `1eb12a4` before the edit). **Run 2: 518/518** under B1, which awaits founder ratification. Resolve was closed. |

**Limitations:**
- Semantic repeats of a rejected change are not detected (R5): matching is exact by fingerprint, and run packages withhold
  rejected text.
- The cap counts whole days in UTC.
- Rows `reserved` by a crash stay counted for that day.
- The cap is per runtime across workspaces, as before; it is not per workspace.
- Ledger rows start at v21; earlier calls are not backfilled, so the first day after migration can exceed the old count.
- Held marks on an existing task are placed directly in the B2/B5a tests: no route creates one.
