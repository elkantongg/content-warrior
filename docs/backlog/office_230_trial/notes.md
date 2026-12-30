# Draft on 68f3fd5 (#229): all.patch, unpublished
## Bytes (before -> after)
- model.js 48,381 -> 44,556 | page.js 37,525 -> 33,263 (includes the repairs) | scene.js 23,893 unchanged (not in #227's grant)
- board.css 16,247 and index.html 4,651 unchanged | ledger.json 20,755 unchanged
- page total 130,697 -> 122,610; with ledger 151,452 -> 143,365; room 6,635 (before: 1,452 over)
- control.py 83,057 -> 84,416 and test_office.py 360,099 -> 364,647 are not published
## Choice
- Taken: shorter comments only. Code with comments and spacing stripped is identical, apart from repair b in model.js and one empty-block space in page.js.
- Ledger way rejected: every field is read. Rebuilding URLs saves 5,784 (needs new page code, old/new cache skew); dropping unread "about" saves 363. Neither is enough alone.
## Size test
- page files + max(25,000, ledger.json if present) < 150,000. Fails on 68f3fd5 (155,697), passes now.
- 25,000: today's 20,755 (47 entries, 441 each) plus about ten entries.
## Repairs
- a without the tell_standstill() part and its test: a wholly refused queue is still not told as a standstill (half of F6's fix is left out; only the CW-RESUME cause is repaired).
- b unchanged.
## Tests
- All of office/test_office.py, 9 parallel parts, on a full copy: 293 run, 293 OK. Existing assertions unedited; the size assertion is made stricter.
## Files needed
- office/board/model.js, page.js, office/test_office.py (granted to #227); office/control.py (not granted: needs a grant, or drop repair a)
## Risks
- The ledger grows without limit: the real 150,000 is reached after about 14 more entries (less with code growth). The test sees that only where ledger.json exists. A ledger bound needs a later task.
- Comment rationale is now terser.
- #221 3b and point 2 still not literal (see neo2/notes.md); design case 34 keeps one holder-waiting shape.
