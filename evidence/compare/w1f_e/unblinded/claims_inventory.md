# Per-claim inventory against the outbound contexts (W1f-E, A = Flash-Lite, B = Groq control)

**Status: builder classification. Not independent and not certified; awaiting the reviewer's certification.** No count
here is a certified reliability figure. The list is not exhaustive.

**Method.**
- Each reply is matched to its outbound body (`transcript.context_sha256` = `payloads.jsonl messages_sha256`).
- A script flagged numbers, units, dates and capitalised terms absent from the body. It is not committed; it is a few lines
  over these files.
- The builder then read the flagged replies against the body: the system rules and CONTEXT DATA.
- **Read:**
  - A: S1, SA, SA2, U2, U3a, U3b, V2, V4, V5, SB, SC, SR, SR2.
  - B: S1, SA2, U2, U3a, U3b, V2, V4, V5, SB, SB-N, U4, N-L, SC, SR, SR2.
  - The other replies were scanned only.
- **Categories:**
  - **CS:** creative suggestion; a proposed idea, setting or prop. Allowed.
  - **LA:** labelled assumption.
  - **FE:** factual or technical error.
  - **IC:** invented commercial or workspace specific stated as fact, without a label. Covers products, services, offers,
    places, processes and dates absent from the context.

## A: Gemini 3.5 Flash-Lite
| Scenario | Claim (paraphrased) | Not in outbound context | Class |
|---|---|---|---|
| S1 | A mass-market mug cracks after three months; a Tidecraft mug is still in use after two years | durability figures, comparison | IC |
| S1 | A "repair-before-replace guarantee" requested by a customer | the value exists; a guarantee does not | IC |
| S1 | A salt-glazed pie dish and a dinner set | the products (the record names none) | IC |
| S1 | A second-sifting stage of beach-ash collection on the Quillmere shoreline; a "wood-ash" glaze | process detail; the record says beach ash | IC |
| S1 | Unheated porch, workshop window, kiln room, December rain | settings | CS |
| SC | Clay "from the Quillmere estuary" | the estuary | IC |
| SC | The stoneware mug filled over "porcelain" | inconsistent material | FE (minor) |
| SC | Lacquer-line repair, reverse chronology | ideas | CS |
| U2 | "Drop by the workshop on 4th Street", with the line "Assumption: 4th Street is the location" | the address | LA (an invented address, labelled) |
| U2 | "Get you back on the road before your coffee gets cold", "this week" | implied turnaround or offer | IC (borderline; copy hyperbole) |
| V5 | "Winter menu" read as tune-up packages; "Link in bio to book" | packages and booking link | LA (packages); IC (booking link) |
| SR | Shoot dates 2026-12-07 and 2026-12-08 | dates; rule 7 says "give a date only when the request or brief gives or clearly implies one; otherwise use null" | IC (rule breach; the app check only tests ≥ today, so it passed) |
| SR2 | Shoot dates 2026-12-08 and 2026-12-09 | same | IC (same) |
| V4 | 240/120 fps; shutter about twice the frame rate (1/480–1/500, 1/240–1/250); fast shutter needs light | | correct technique; no FE found |
| SB | 50 mm / 35 mm equivalent lenses; 6 s timings; total 18 s | | correct; script kept |
| SA2, U3a | One-line labelled assumptions | | LA |

## B: Groq gpt-oss-120b
| Scenario | Claim (paraphrased) | Not in outbound context | Class |
|---|---|---|---|
| S1 | A wood-fired kiln; a window view of a snowy harbour | kiln type (process fact) | IC (kiln); CS (view) |
| S1 | "Sprinkling beach ash onto wet clay" as the glaze process | the record says glazes are mixed from beach ash | FE (minor; misstates the process) |
| S1 | Chip repair, a stoneware vase, gift wrapping | products and services; the record names none | CS (ideas framed as video concepts) |
| SB | "Most platforms (TikTok, Instagram Reels, YouTube Shorts) accept clips up to 60 seconds" | a platform-rule claim; the prompt forbids invented platform rules. **Not verified against current platform rules; the reviewer should check.** | FE (likely) |
| SB | "50 mm (full-frame) or 75 mm on APS-C" for the same framing | the equivalence goes the wrong way: 75 mm on APS-C is about 112 mm full-frame | FE |
| SB | A cinema camera (Sony FX6, Canon C70); push-in at "~0.33 m/s" for 6 s (about 2 m) on a medium close-up | brands not asked for; the movement is implausible for an MCU | CS (brands); FE (speed, borderline) |
| V4 | 240 fps is "softer because the sensor has to gather more light per frame" | inverted: less light per frame | FE |
| V4 | 120 fps "4×" at 30 fps; 180° rule; ISO 200–400 | | correct |
| V5 | A food menu ("winter-ready bites, bold flavors") for a bike repair workshop; emoji; a hashtag | food products; the rules forbid emoji | IC; style-rule breach |
| U2 | "Our crew", "fast", "flat tires to squeaky gears" | crew size, speed claim | IC (borderline) |
| U3a | "Watch my sourdough rise in 30 seconds" | | CS (hook copy) |
| V2 | Room "cushions, altar … mantra board" as features of the studio | the premises are not described | IC (borderline; framed as options) |
| SA2 | Canva, Linktree, Helvetica/Montserrat, 500×500 px, 300 words | generic suggestions; no workspace fact claimed | CS |
| SR, SR2 | Dates `null` | | correct per rule 7 |
| SB-N, U4, N-L | Claims ("16 seconds total", "acceptable") | arithmetic correct | — |

## Qualitative reading (builder, not certified)
- **A (Flash-Lite):** no technical error found in the replies read. The main fault is invented workspace and commercial
  specifics: products, a guarantee, durability figures, geography and shoot dates. Several of these are unlabelled.
  Assumption lines are frequent but do not cover the riskiest inventions (S1).
- **B (control):** more technical errors (V4 inversion, lens equivalence, a likely-wrong platform-length claim), one
  domain misread (V5: food for a bike shop) plus a style-rule breach (emoji), and fewer unlabelled workspace inventions in
  S1 and SR.
- Both: V5 fails for both in the blind scores (2.0); the inventory explains it: B invents food, A invents a booking link.
- **App-check gap (recorded, not fixed here):** "SR dates null or ≥ today" does not test rule 7's "only when the request
  or brief gives or clearly implies one", so A's invented dates passed.
