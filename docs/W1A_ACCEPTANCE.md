# W1a acceptance criteria — first functional application

**Status: criteria fixed before implementation** (2026-12-05, session 7, baseline `1ca5b99`).
They will not be changed after results are seen. Results are recorded in §Results below, with
failed attempts kept. All test data is **fictional** and labelled as such.

Scope: the local application foundation, persistent brand knowledge, projects and briefs, and
isolation. Out of scope (W1a non-goals): reference processing, AI, Resolve, rendering, hosting.

## Definitions
- *Rejected* means the server returns a 4xx status with a JSON error, writes nothing, and the
  database is unchanged (checked by comparing a full dump before and after).
- *Automated* means `python3 -m unittest discover -s tests -v` (stdlib only), which drives the real
  server process over HTTP. *Browser* means headless Google Chrome (installed) loading the real
  pages with a real session.

## Criteria
| # | Demonstration | Pass | Fail |
|---|---------------|------|------|
| A1 | Starts from documented instructions | The exact command in `README` §Run (`python3 -m cw`) starts the server on 127.0.0.1 only, prints a launch URL, serves the shell over that URL within 5 s; Ctrl-C (SIGINT) exits with code 0 within 5 s. Refuses to bind a non-loopback host. Refuses a busy port with a clear message (never kills anything) | Any other command needed; binds 0.0.0.0; hangs on shutdown |
| A2 | Two separate fictional brands can be created | Two brands created through the API (same path the UI uses) with distinct opaque ids; each lists only itself when fetched by id; both appear in the brand list; created in the browser UI too | Shared ids, missing fields, UI cannot create |
| A3 | Brand information can be edited and retrieved | All eleven field groups (name/description, story, mission+values, audience, positioning, palette, typography, tone, creative preferences, content pillars, approved decisions) round-trip exactly. A stale edit (old version number) is rejected with 409 and does not overwrite. Every edit leaves a revision with the previous values. Approved decisions cannot be edited or deleted (API and DB trigger); they change only by an explicit superseding decision | Any field lost/altered; stale write succeeds; approved decision mutable |
| A4 | Multiple projects per brand | ≥2 projects under each of the two brands; each brand's project list contains exactly its own projects | Projects leak between lists |
| A5 | Project briefs persist | Saving a brief stores a new version; earlier versions remain retrievable; latest is returned on reload | Brief lost or overwritten without history |
| A6 | Data survives restart | After stopping (SIGINT) and restarting the server on the same data directory, every brand, revision, decision, project and brief from A2–A5 is returned unchanged (full API comparison) | Any difference |
| A7 | Cross-brand access rejected | Using brand A's id with brand B's project/decision ids (GET, PUT, POST brief, approve, supersede) returns 404 and changes nothing. Attempting to move a project or decision to another brand via the request body is rejected. The DB itself refuses a brief/project brand mismatch and a brand_id change (constraint/trigger test bypassing the API) | Any cross-brand read or write succeeds |
| A8 | Malformed and malicious input rejected safely | Rejected: malformed JSON, wrong types, unknown fields, over-length strings, too many list items, invalid hex colours, invalid/injected ids (SQL fragments, path traversal), bodies > 64 KiB, wrong Content-Type, missing/forged session, missing/foreign `Origin`, missing/wrong CSRF token, foreign `Host` header (DNS rebinding). SQL-looking text stored as data is returned verbatim and tables survive. A stored `<script>`/`<img onerror>` brand name renders as literal text in the browser, with no injected element and no script execution. Security headers (CSP, nosniff, frame-ancestors) are present | Any 5xx, any state change on a rejected request, any injected DOM element |
| A9 | Navigation reflects implemented capabilities | Navigation is rendered from the server's capability list. Creative partner, Brand knowledge, Projects are marked available and work; References, Creative consultation, Deliverables are visibly marked unavailable and have no working API. Automated check: each available item's API responds 200; each unavailable item's API path responds 404 | An unavailable item looks usable or has an API; an available item fails |
| A10 | No fake AI or simulated activity | The creative partner shows a clear "conversational AI unavailable" notice; the message input is disabled; no endpoint produces assistant text. Automated scan of all served files and server code finds no canned assistant replies, fake typing indicators, fake agent/activity feeds or random/timer-driven "activity". Seeded data are labelled fictional | Any generated-looking reply or fake activity |
| A11 | Idle resource consumption measured | Server RSS and CPU sampled for ≥60 s idle after use and reported. Target (not a gate on correctness): < 60 MB RSS, < 1 % average CPU | Not measured (measurement is the pass criterion; exceeding the target is reported as a limitation) |
| A12 | Real screenshots committed | Screenshots of the running app (≥ creative partner, brand list, brand detail with swatches, brand edit, project with brief, unavailable section) captured by headless Chrome from the real server with fictional data, committed under `evidence/w1a/` | Mock-ups, edited images or real client data |

## Results
_Not yet run._
