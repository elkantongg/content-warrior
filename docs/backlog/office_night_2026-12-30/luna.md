# LUNA: office page, read-only review for #199 (30 Dec, about 2:21 AM SGT)
subject: origin/main 0f5d55a; all five published static files have the same sha1 as main (no live page load)
method: local build in Chromium, one authenticated reading of the five API lists; 1440/1024/768/390/360; blocked, limited, slow, aged, replay
screenshots: night/luna/
verdict: not ready (B1, B2 against G2)

## Blocks acceptance
B1 [#227 point 1 covers] "About to start. Task #227 is next. Recovery starts it at its next check." although #227 carries CW-REFUSED grant (#228 open). A false reason (G2). w1440.png; site model.js:136. Repair: as #227.
B2 [NOT covered by #227] Eight people record live work, yet Happening Now is headed "The next assignment is starting", "Purpose: not recorded", all under "On record:". The present objective is not named (G2). w1440.png, w360.png; office/board/model.js:311. Probable cause: only the first direct record is looked up, and #199 is not among the tasks read, so NEO's #227 is never tried. Repair: take the first fresh record whose number is found; if none, head "Office work on #N". Add to #227 or a follow-up.

## Should
S1 [not covered] A row whose number is a pull request not in the reading has no link: "(#228)" for ECHO and GHOST is plain text, and the panel Task likewise. w1440.png; model.js:313. Repair: fall back to the record's own URL (x.url).
S2 [not covered] Replay slider has no aria-valuetext and #moment-text is aria-live="off": a screen reader hears a number only, not the time or "not live" (G11). replay1440.png; index.html:25,27, page.js:308. Repair: set aria-valuetext to the #moment-text sentence in look().
S3 [point 5 covers it] "Unknown" breaks into one letter per line on the unread page at 390. down390.png. Repair: as #227.
S4 [not covered] With nothing read, the room is a blank block and the reason sits below the fold on a phone. down390.png; page.js:193. Repair: one line in #stage with the same sentence as the banner.

## May
M1 Replay text repeats a raw record word: "ECHO on #223 (checking): checking"; the plates say "reviewing". replay1440.png; model.js:392. Repair: use Board.word and drop the repeat.
M2 Failed reading says "Not up to date" twice (objective head and banner) and each of 8 rows repeats the whole failure sentence. stale8.png. Repair: rows say "unknown" only.
M3 Desktop: opening the panel leaves focus on the plate, the panel is silent (aria-live off) and comes after the remaining plates in tab order. panel1440.png; page.js:271-275. Repair: focus the panel at every width.

## Checked and passing
G17: attention, room, replay, Happening now, talk and meeting, roadmap (folded), guide, Work history last (founder's later order). Panel: name, purpose, status, last working time plus Next action and Task (more than G17's "only"; record or repair the wording); 23% at 1440 and 1024, below the room at 768 and 390; Close and Escape work, focus returns to the plate.
G11: no sideways scrolling, no overlapping or clipped plates at the five widths; no page error; plates are reached by Tab and named with role and state.
G8: "Nothing" when nothing waits; "Unknown" when unread.
Same state word in room, panel and briefing. Failed reading at +8/+40/+75 min: all "unknown", dashed, "Disconnected", age of reading shown apart from age of newest record.
Replay: dashed amber frame, "Replay, not live", "Return to live".
G18: dark single column and room as DESIGN.md states; the founder's pictures were not available to this review, so not compared.
not checked: real screen reader, Safari or Firefox, a physical phone, light (day) setting.
