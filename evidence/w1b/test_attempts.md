# W1b test attempts (session 8) — every failed run is kept here

Criteria were committed first (`ff1cc8f`, errata `before any result`). No criterion was changed
after a result. Each failure below is classified as an app defect (fixed in the app) or a
test-authoring/harness error (fixed in the test).

| Suite | Attempt | Result | Cause | Class |
|-------|---------|--------|-------|-------|
| W1a regression | 1 | 14/15 | A12 opened `#/references` for a brand with no project, so no upload zone could appear | test authoring |
| W1a regression | 2 | 15/15 | — | — |
| A10 scan (pre-run) | — | would fail | My first job-status polling used `setTimeout`, which A10 forbids as timer-driven activity. Replaced by a server long-poll that returns only on a real state change (A10 left unchanged) | app design |
| analysis | 1 | 9/10 | B5 decoded PNG luma as full-range gray instead of the exp 005 R2 limited-range mapping | test authoring |
| analysis | 2 | 10/10 | — | — |
| server | 1 | 9/15 | **App defect:** on macOS `killpg` returns EPERM while the cancelled worker is an unreaped zombie; the runner crashed and recorded the job `failed` instead of `cancelled`. Fixed by reaping during the kill loop. Also: test client broke on early 403/404/413 refusals (server correctly answered without reading the body) | app + harness |
| server | 2 | 12/15 | Test client still used http.client for refused uploads (broken pipe) → raw-socket helper | harness |
| server | 3 | 14/15 | Leftover check ran while an allowed job was legitimately still processing | test authoring |
| server | 4 | 15/15 | — | — |
| browser | 1 | 1/5 | **App defect:** after the unauthorised attempt the file input kept the same file, so choosing it again fired no `change` event (upload never started). Fixed: input cleared after every attempt. Dependent tests failed with it | app |
| browser | 2 | 0/1 (single test) | Driver clicked before layout settled and hit a neighbouring link → click now hit-tests with `elementFromPoint` before pressing | harness |
| browser | 3 | 4/5 | B7 path parser split histogram keys such as `0-0.5s` on the dot | test authoring |
| browser | 4 | 5/5 | — | — |
| full | final | see `test_run.txt` | — | — |
