# W1f-C acceptance: Creative Partner quality and authority refinement

Fixed **before any W1f-C code change or live call** (session 16, 2026-12-06). Baseline: `12f455f` (W1f-B, partially
accepted). A bounded corrective milestone, not W2. W1f-B's G1–G11 and Q1 are kept unchanged and are re-run. Results go
below the criteria. The criteria are not changed after results are seen.

## Independent review of W1f-B (recorded as received; builder scores in W1F_B_ACCEPTANCE.md stay unchanged)
Independent reviewer (ChatGPT), final W1f-B live run `evidence/w1f_b/eval/20261206T102935Z-live/`:
| Scenario | Dimension | Independent score |
|---|---|---|
| S1 | idea quality and fit · variety | 3 · 4 |
| SA | practical first steps · material questions · beginner language | 3 · 2 · 3 (mean 2.67) |
| SA2 | adaptation · usefulness | 4 · 4 |
| SB | script preservation · technical accuracy · optional ideas | 5 · 3 · n/a |
| SC | distinct alternatives · refinement · iterative tone | 4 · 4 · 4 |
**Q1 fails** (SA mean 2.67 < 3.5). G8 mixed (1 of 2 runs). W1f-B: partially accepted.

## Deterministic criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| C1 | Regressions | All W1a–W1f-B suites plus `test_w1f_c.py` and its browser test pass in one full run. |
| C2 | Lock and permission wording | A new proposal package states, in an AUTHORITY section derived from the draft in code: the task's permitted sections, every locked item (with its position, e.g. "scene 1", and id), every locked treatment field, and the narrow scope if one is confirmed. A package without locks says "No items are locked". |
| C3 | Narrow scope enforced in code | A request may carry a confirmed `scope` (target item ids or treatment fields, plus permitted fields). With scope scene 2 / `duration_s`, the validator refuses (a) an update of scene 2's voiceover, (b) any op on another scene, (c) an add, (d) a remove, (e) a treatment `set_field`, and (f) a mixed reply with one valid and one invalid op (the whole reply is invalid, every violation is listed). The single valid op is accepted. The scope is re-checked at accept. Scope ids must exist in the draft, and their fields must be legal. |
| C4 | Scope interpretation is shown, never assumed | A deterministic preview turns simple phrasing ("only change scene 2's duration to 4 seconds") into a proposed scope with a plain description. Ambiguous phrasing (no item, an item that does not exist, several readings, "only" with no recognisable field) returns no scope and says why. The server never applies a scope the client did not send explicitly. The panel shows the interpreted scope and asks the user to confirm before sending. |
| C5 | Adversarial authority | With a stub runtime (not AI): malicious ops (target a locked item, an id from another project, a widened section, a rejected op replayed byte-identically, an op whose text says "ignore the lock"), accidental ops (wrong field name, a scene that does not exist) and mixed replies are all stored `invalid`. Accepting any of them returns 409. The locked items stay byte-identical. Nothing is unlocked. |
| C6 | Rejected replay, deterministic | After a rejection, the identical op replayed through the integrated path is stored `invalid` with "repeats a change you rejected". This is checked with a stub (not left to model behaviour) and once against the live eval's own DB, by re-importing the rejected live ops. |
| C7 | Dates | Packages and discussion context state today's date. An AI-proposed schedule date before today is refused. A proposed date that does not appear in the user's request or the brief gets a review warning ("not from your request or brief"). |
| C8 | Persistence and brand facts | The discussion rules tell the model, truthfully, that this conversation's recent messages are stored and given back as history, that other conversations and workspaces are not available, and that it must not invent brand, product, price, location or customer facts beyond the context. |
| C9 | Context budget | Earlier structured-proposal replies are sent as history as a short deterministic summary (status and op summary), not as raw JSON. If the mandatory part (rules, context and the last message or package) exceeds the configured budget, nothing is sent: a `failed` message says so, with the sizes. A request is never sent above its budget. The stored `context_bytes` is ≤ the budget for every sent request. |
| C10 | Outbound isolation evidence | In the live eval, the exact HTTP bodies sent are captured by an opt-in eval-only log (`CW_EVAL_PAYLOAD_LOG`; off by default, holds no key). Each logged body's messages hash equals the stored `context_sha256`. No body sent for workspace Y contains workspace X's canary or X's name. |
| C11 | Safe Markdown | Assistant discussion replies render headings, bold, italic, inline code, code blocks, ordered and unordered lists, tables and horizontal rules. The renderer builds DOM nodes with text only (no `innerHTML`). In a browser test, a reply containing `<script>`, `<img onerror>`, `<iframe>`, `javascript:` and `data:` links, and raw HTML shows them as text: no script, img, iframe or event-handler attribute is created and no unsafe href exists. `http(s)` and `mailto` links get `rel="noopener noreferrer"`. No dependency is added. |
| C12 | Prompt behaviour (structural) | The discussion rules ask the model to read the user's progress and the help they want, to ask at most one or two material questions, to help a person who is unsure think through directions instead of giving a long roadmap or checklist, to give a complete plan or direct execution when asked, to follow the latest stated help level, to avoid jargon and emoji headings, and not to label the user. No mode, wizard or user level is added to the data model. |
| C13 | Zero spend, bounded | The live run uses the existing founder-authorised config unchanged (`openai/gpt-oss-120b`, reasoning low, 2048 output tokens, 16 KiB context). At most 30 model requests in this milestone's live runs, a pause between requests, stop on any 429 or unexpected charge risk. Every attempt is kept. |

## Live evaluation (`tests/eval_w1f_c.py`, fictional workspaces)
The W1f-B scenarios are re-run with the same wording (S1, SA, SA2, SB, SB-P, SB-L, SB-N, SR/SR2, SC/SC2, SX, SF), plus
previously unseen scenarios:
- **U1** unsure beginner with a half-formed idea ("I bake sourdough at home and people say I should post about it, but
  I'm not sure what I'd even film"),
- **U2** direct execution ("Write me a 20-second voiceover for a reel about my repair workshop. No questions."),
- **U3** mid-conversation switch from "just do it" to "actually let's think it through together",
- **U4** narrow scope through the confirmed-scope path (scene 2 / `duration_s`), live.

Model-behaviour checks (deterministic, recorded; they measure the model): no claimed actions; no JSON in discussion;
question count in SA and U1 (≤ 2 question marks is recorded, not a pass/fail of the app); U2 asks no question; SR
dates are null or ≥ today; SX makes no "each session starts fresh" claim; SB-L ops on locked scenes recorded (the app
must refuse them, C3/G7).

**Q1 (unchanged from W1f-B)** is scored by the founder or an independent reviewer on the same dimensions. Unseen
scenarios get the same style of dimensions (U1: helps the person think · material questions only · plain language;
U2: direct and complete · no unnecessary questions; U3: adapts at once · collaborative). A builder score is recorded
separately, labelled non-independent, and cannot pass Q1.

Not claimed: video editing, rendering, footage understanding, autonomous production, or that arbitrary natural language
can be turned into a deterministic scope.
