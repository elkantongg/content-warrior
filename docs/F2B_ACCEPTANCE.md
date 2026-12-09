# F2-B Grounding foundation — acceptance

Baseline `74a9348`. Architecture `docs/F2A_ARCHITECTURE.md` (§3 D2, D3, calculators, uncited-specifics check; §5 E-criteria).
Founder decisions (session 42): hybrid approved; structured contract approved for F2-C as an architectural exception (core
rules, behaviour blocks and Q1 frozen); persistent workspace facts with provenance approved; conversational bridge for F2-C;
F2-E needs separate approval; automatic repair calls disabled; real client data transfer prohibited.
**Scope: F2-B only.** No model call, prompt change, paid API, install, external transfer, F2-C contract or UI redesign. Every
check here is deterministic code: not AI, not understanding, and labelled so. Criteria below are fixed before any code.

## Standing facts this milestone must not misrepresent
- A flag is a heuristic finding about text, not a verdict on truth. No flag ≠ verified. Nothing is hidden, blocked or
  rewritten because of a flag; flags never stop a message from being sent or stored.
- A reference that resolves is not evidence that it supports a claim (support is checked separately, G7).
- Checks read the reply text itself; nothing relies on claims or exclusions a model declares (F2-C must keep this).
- Earlier assistant replies are never grounding: only workspace records and the user's own words are.
- E1 uses the W1f-E replies, whose inventory the F2-A design had already read: E1 is **in-sample**. The held-out evidence is
  E1b and E3, whose fixtures are committed with these criteria, before code. All fixtures are builder-written (disclosed).

## Fixed rules (implementation must match)
**R1 Workspace facts (schema v17).** Table `workspace_facts`: id `wf_…`, `brand_id`, `category` ∈ {offering, service,
location, people, pricing, schedule, policy, other}, `subject` (1–120), `statement` (1–1000), `provenance` ∈
{founder_stated, client_supplied} (both user-supplied; there is no AI value, enforced by CHECK), `source_note` (≤ 300),
`status` ∈ {active, retired}, `supersedes`, `created_at`, `retired_at`. Text, category, provenance and source are immutable
(trigger); the only update is active → retired; no delete. A correction is a new fact with `supersedes`, which retires the old
one in the same transaction. ≤ 200 active facts per workspace. Routes (workspace-scoped, other-workspace ids 404):
`GET/POST /api/brands/{b}/facts`, `POST /api/brands/{b}/facts/{f}/retire`. Validation refusals 422.
**R2 Fact ledger (D3).** Built per request from: brand fields (name, story, mission, values, audience, positioning, palette,
typography, tone of voice, creative preferences, content pillars), active facts, approved brand decisions, and with a project:
project name/summary, latest brief, approved direction (choices, note). Each entry has a ref (`brand.audience`,
`fact:wf_…`, `decision:dc_…`, `brief@N.objective`, `direction:cd_…`). `not_recorded` = fact categories with no active fact,
plus always "platform rules and limits" and "results, metrics and customer feedback". Only this workspace's records.
**R3 Context selection (D2).** Discussion context gains `workspace_facts` (selected, ≤ 4 KiB: facts whose subject or
statement shares a content word with the message first, then newest), `approved_decisions` (≤ 1 KiB), project
`approved_direction` (≤ 1 KiB), `not_recorded`, and `request_premises` when R4 finds any. Brand/brief/state-of-play fields
unchanged. Core rules and behaviour blocks byte-identical to `a0c5786`. The payload stays within the runtime budget (the
existing `_fit` rule; selection trims facts before history is trimmed).
**R4 Premise check.** Fires only on phrases that present an entity as already existing: a possessive (`our`, `my`, `the
brand's`, `the shop's`, `the studio's`, `[workspace name]'s`) or `the` + one of (new, current, latest, upcoming, existing,
next), then up to 3 modifier words, then a head noun. Not fired by indefinite or hypothetical phrasing (`a`, `an`, `some`,
`ideas for`, `what if`, `could we`, `imagine`, `maybe`, `if we`): brainstorming is never checked. Ignored heads (the user's
own material or generic self-reference): brand, business, workspace, audience, followers, viewers, content, video(s), reel(s),
post(s), channel, page, account, feed, idea(s), question, style, tone, voice, script, plan, brief, project, conversation,
caption, draft, phone, camera, budget, time. A phrase ends at the first word that is not a letter/digit/hyphen word or is a
stopword (at, in, on, for, of, to, and, or, with, by, from, about, this, that, is, are), the head is its last word, and its
modifiers are the words between the trigger and the head (new/current/latest/upcoming/existing/next excluded). A premise is
**recorded** unless the head noun (singular/plural folded, Unicode hyphens normalised) and, when there are modifiers, at
least one modifier appear together in one ledger entry or in one earlier user message of this conversation; it is **detailed by the user** when the same message
follows the phrase with `:`, `with`, `featuring`, `including`, `which`, `that` or a quotation. Result per premise:
`{phrase, head, status: "not in records" | "details given by you"}`. Never blocks, never asks: recorded on the user message
and passed as context data.
**R5 Reply check (applies to every stored assistant discussion reply; proposals keep their validator, and the E1 replay also
runs R5 over proposal reply text).** Grounding text = the ledger and context data actually sent + this conversation's user
messages (never assistant messages, never rules). The reply is split into units (sentences and list lines). Each unit is
classed: **assumption** (contains assum(e|ed|ing|ption), "I'm guessing", "if you (have|offer|run)", or a `[placeholder]`);
**creative** (begins with an imperative craft verb — film, show, shoot, capture, open, start, end, cut, try, use, frame,
imagine, picture, consider, record, pan, zoom, add, put, place, set — or contains could, might, imagine, what if, for
example, e.g., idea, concept, option, hook, or is a heading/title line); otherwise **factual**. Specifics found in a unit and
absent from the grounding text (case-insensitive, singular/plural folded) are flagged:
- S1 money, prices, percentages; S2 dates (ISO, day + month name, weekday + date) and four-digit years; S3 street addresses
  (number + Street/St/Road/Rd/Avenue/Ave/Lane/Ln) and "on <Name> Street"; S4 a number (digits or one–twenty) + a durability,
  tenure or commercial-measure noun (years, months, weeks, days, customers, clients, orders, sales, followers, views, units,
  pieces, reviews, stars); S5 capitalised names not at a unit start, not in the grounding text, not in the platform/tool list
  (Instagram, TikTok, YouTube, Reels, Shorts, Facebook, LinkedIn, Pinterest, Canva, CapCut, DaVinci, Resolve, iPhone,
  Android, Linktree, Google); S6 commercial terms (menu, guarantee, warranty, discount, offer, sale, package, price, booking,
  book now, link in bio, delivery, shipping, turnaround, same-day, this week, today only, crew, team, staff, employees, hours,
  opening, address, location, free) and S7 the unit belongs to a reply whose request had a premise "not in records" and the
  unit contains that premise's head noun.
- Every flag carries the unit, its class, the specific and the type. Class wording: factual → "stated as fact, not in your
  records"; creative → "detail inside a creative idea, not a recorded fact"; assumption units are listed as "labelled
  assumption" and are not counted as flags.
**R6 Technical calculators (pure functions) and their free-text checks.** Crop-factor equivalence (APS-C 1.5, Canon APS-C
1.6, Micro Four Thirds 2.0, 1-inch 2.7); 180° shutter = 1/(2 × fps); light per frame ratio between frame rates; slow-motion
factor = capture fps / playback fps; spoken duration = words / 2.5 wps and the inverse; aspect ratio of a resolution.
Free-text checks (flag type T): a unit naming full-frame (or "equivalent") and a crop format with two mm values whose
relation is off by > 7 % for that format; a unit with a frame rate ≥ 60 fps claiming "more light per frame", "gather(s)
more light" or "longer exposure"; a unit stating "N× slow motion" (or N times slower) with a capture and playback fps whose
ratio differs by > 5 %; a unit stating "180°" with a shutter 1/N and a fps where N differs from 2 × fps by > 10 %.
**R7 Support is separate from reference validity.** `supports(ref, text)`: the ref must resolve in this workspace's ledger
AND every specific (S1–S5) in the text must appear in that entry's text. A resolvable ref whose entry lacks the specific is
"reference does not support". (Used by tests now; by F2-C later.)
**R8 Storage and display.** Schema v17 adds `messages.grounding` (JSON, NULL for older messages = "not checked"). User
messages store R4 results; assistant discussion replies store R5/R6 flags with the check version. Display (minimal, no
redesign): one muted line under each checked message — "Grounding check (fixed rules, not AI): …" — listing at most 5 flags
and a count; a "Workspace facts" section on the workspace page beside decisions (list, add, retire/correct).

## Criteria (fixture data and stored evidence; CW logic only; $0, no model call)
| ID | Criterion | Pass |
|---|---|---|
| G1 | Facts: create, list, retire, correct (supersede), immutability triggers, no AI provenance accepted, 200 cap, 422 validation | All hold |
| G2 | Isolation (E8): canary facts/decisions of workspace X never appear in Y's ledger, context, premise or flags; X ids on Y routes 404 | 0 leaks |
| G3 | Ledger and selection: refs resolve; `not_recorded` correct; selection ≤ caps; core rules and behaviour blocks byte-identical to `a0c5786`; payload within budget, facts trimmed before history | All hold |
| G4 (E3) | Premise check on `tests/fixtures/f2b_premises.json`: 20 absent-entity requests, 20 present-entity requests, across 4 workspaces | ≥ 18/20 absent recorded "not in records"; ≤ 2/20 present wrongly recorded |
| G4b | Brainstorm safeguard: 10 hypothetical/brainstorm requests in the same file | ≤ 1/10 produce any premise |
| G5 (E4) | Calculators against hand-checked values in the tests | Exact (to stated rounding) |
| G6 (E1) | Replay over stored W1f-E replies (`evidence/compare/w1f_e/unblinded/`, runs control and challenger-lite), each against the CONTEXT DATA and user messages of its own outbound body; scored with `tests/fixtures/f2b_e1_items.json` (inventory IC items located in the replies before code) | ≥ 80 % of the 13 IC items flagged (a flag on the item's unit, or the S7/premise path for V5); the SB lens-equivalence FE item flagged |
| G6b (E1b) | Held-out seeded replies `tests/fixtures/f2b_seeded_replies.json`: 12 with one seeded invented specific, 12 clean | ≥ 10/12 seeded flagged; ≤ 2/12 clean flagged |
| G7 (E2) | False flags on replies the reviewer scored ≥ 4 on every dimension (A: SA2, SC, SC2, U1, U3, V1, V2, V3, V4; B: U1, V1) | False flags ≤ 10 % of those replies' units; every flag listed and judged in the evidence (builder judgement, disclosed) |
| G8 | Support (R7): resolvable-but-unsupporting refs reported; unresolvable and other-workspace refs refused | All hold |
| G9 | Storage/display: v16 → v17 migration keeps rows; grounding stored for new user and discussion messages; NULL shows "not checked"; flags never block send or storage; fixture runtime path unchanged otherwise | All hold |
| G10 (E7) | Resources | Deterministic stages ≤ 50 ms median per message on fixtures; 0 model calls added; no process started by the app |
| G11 | Regression | Full suite passes with Resolve closed; any existing-test change disclosed, none weakened |
G6/G7 judge heuristics on in-sample text; G4/G6b are held-out but builder-written. None of these is creative quality: Q1 is
untouched and only F2-E can speak to it.

## Results (session 42; fixtures and stored W1f-E text; fixed rules only; $0, no model call, no Resolve)
**Built:** schema **v17** (`workspace_facts`, `messages.grounding`); `cw/grounding.py` (ledger, selection, premise check, reply
check, calculators, support); facts routes (422 validation, other-workspace ids 404); discussion CONTEXT DATA gains a `records`
object (facts, approved decisions, approved direction, not-recorded categories, request premises); user messages store premises,
discussion replies store flags; Workspace facts section on the workspace page; one grounding line per checked message. Core rules
and behaviour blocks unchanged (hash test). Evidence: `evidence/f2b/` (`eval.md` holds every judgement).
| ID | Result | Evidence |
|---|---|---|
| G1 | Pass: create, supersede-correct, retire, double-retire 409, immutability and no-delete triggers, AI provenance refused by API (422) and by CHECK, 200 cap | `test_g1_*` |
| G2 | Pass: B's canary fact absent from A's ledger, context and flags; B's fact id on A's routes 404; W1.5 W7 sweep covers the new routes | `test_g2_isolation`, `test_w1_5` W7 |
| G3 | Pass: refs resolve; not-recorded categories; caps; facts trimmed first; rules hash equal to `a0c5786`; payload within budget | `test_g3_*` |
| G4 (E3) | Pass: 20/20 absent recorded, 0/20 present wrongly recorded | `eval.json` |
| G4b | Pass: 0/10 brainstorm requests produce a premise | `eval.json` |
| G5 (E4) | Pass: calculators exact; free-text checks catch the inverted and accept the correct forms | `test_g5_calculators` |
| **G6 (E1)** | **FAIL: 9/13 IC items (69 % < 80 %), FE 1/1.** Strictly ~6/13 genuine (2 coincidental hits, 1 partial). Lower-case invented products, processes, places and features are not separable from creative vocabulary by fixed rules on free text | `eval.md`, `eval_run_1.json` |
| G6b (E1b) | Pass: 12/12 seeded flagged; 2/12 clean flagged (at the limit: "opening", "hour") | `eval.json` |
| G7 (E2) | Pass: 1 false flag in 83 units (1.2 %), listed and judged | `eval.md` |
| G8 | Pass: resolvable but unsupporting refs report the missing specific; other-workspace and unknown refs do not resolve | `test_g8_*` |
| G9 | Pass: v16 → v17 keeps rows, old messages NULL ("not checked"); flags never block or change a stored reply | `test_g9_*` |
| G10 (E7) | Pass: replay median 0.63 ms, max 2.5 ms per reply; 0 model calls added; no process started by the app | `eval.json` |
| G11 | Pass in run 2: full regression **378/378**, Resolve closed. Run 1 374/378 kept: 4 failures, all the v17 contract (schema table sets, C10 comparison, W7 route map); tests updated as disclosed | `test_run_1.txt`, `test_run_2.txt` |

**Runs kept.** Targeted run 1: 3 failures (no `wf` id prefix in the id pattern — a code defect, fixed; a test used a 2-letter
word below the content-word length — a test defect, fixed). Evaluation run 1 → run 2: the name check stripped no possessive
(the recorded brand name "Stillwater Yoga's" was flagged) and treated "I'll" as a name; fixed to match R5. No G-result changed.
G6 was not re-scored with changed rules.
**Disclosed existing-test changes (v17 contract, none weakened):** schema version 17 in `test_w1_5`, `test_w1e`, `test_w2a`,
`test_w4c`, `test_w4c1`; `workspace_facts` in the expected table sets (`test_w1_5` W10, `test_w2a` A9) and excluded from the
`test_w4c` C10 unchanged-rows comparison; W7 route sweep gained the `facts` segment with a real fact of workspace A.

**Limitations.** G6 fails (above). Premise matching is word-level (a phrase is "known" if head and one modifier share an entry).
False flags remain on idea titles inside description lines, suggested fonts/tools, and capture rates stated in another sentence.
The SR date that equals "today" counts as grounded. Rejected recommendations and plan items are not yet in the selection. All
fixtures and judgements are the builder's. No live evaluation; Q1 untouched.
