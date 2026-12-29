// #227: one case for each sentence of points 1 to 5 that is wrong on today's code. No network, stand-in data.
// Run: node repro.js [office folder]   (default: ../../../office from this file). Exit code: number of failing cases.
"use strict";
const path = require("path"), fs = require("fs");
const OFFICE = path.resolve(process.argv[2] || path.join(__dirname, "../../../office"));
const B = require(path.join(OFFICE, "board/model.js")), open = require(path.join(OFFICE, "page_stub.js"));
const cfg = JSON.parse(fs.readFileSync(path.join(OFFICE, "office.json"), "utf8")), by = { login: cfg.founder };
const NOW = Date.parse("2026-12-29T18:30:00Z"), z = m => new Date(NOW - m * 60000).toISOString();

// ---- model stand-ins
const state = (m, more) => ({ state: "free", at: z(m), claims: [], note: "", ...more });
const held = (m, more) => state(m, { state: "held", issue: 4, run: "r", agent: "developer", note: "building", attempts: {}, kicks: {}, ...more });
const issue = (n, label, more = {}) => ({ number: n, title: "Task " + n, user: by, state: "open", html_url: "https://github.com/i/" + n, closed_at: null, updated_at: z(100), body: "Depends on: none\nFiles: a", labels: [{ name: "cw:task" }, { name: "cw:" + label }], ...more });
const closed = (n, label, more) => issue(n, label, { state: "closed", closed_at: z(100), ...more });
const pr = (n, ref, more = {}) => ({ number: n, title: "PR " + n, user: by, state: "open", draft: false, html_url: "https://github.com/p/" + n, created_at: z(200), merged_at: null, head: { ref, sha: "a".repeat(40) }, body: "", ...more });
const comment = (n, m, body, who = cfg.founder) => ({ user: { login: who }, created_at: z(m), updated_at: z(m), html_url: "https://github.com/c/" + n + "-" + m, issue_url: "https://api.github.com/x/issues/" + n, body });
const work = (n, m, agent, st = "working") => comment(n, m, "OFFICE-WORK " + JSON.stringify({ agent, state: st, note: "note" }));
const refused = (n, m, code = "grant") => comment(n, m, "CW-REFUSED " + code + "\n\n@x this task is not started: office/grants.json on main must open exactly office/board/model.js, office/test_office.py for this task.", "github-actions[bot]");
function see({ lock = [state(300)], issues = [], pulls = [], comments = [] }) {
  const raw = { lock: lock.map((s, k) => ({ sha: "" + k, html_url: "https://github.com/lock/" + k, commit: { message: JSON.stringify(s) } })), issues, pulls, comments, runs: [] };
  return B.model(B.slim(raw, cfg), cfg, NOW, NOW);
}
const said = m => m.office.title + " | " + m.office.text, all = m => said(m) + " | " + m.brief.title + " | " + m.brief.why;
const need = (ok, what) => { if (!ok) throw new Error(String(what)); };
const cases = [], test = (name, f) => cases.push([name, f]);

// ---- 1. Queue
const notAbout = m => need(!/About to start|The next assignment is starting/.test(all(m)), all(m));
const waitsOn = (dep, words) => () => { const m = see({ issues: [issue(3, "queued", { body: "Depends on: #222\nFiles: a" }), ...dep] }); notAbout(m); need(new RegExp("#3 .*#222.*" + words).test(m.office.text), said(m)); };
test("1 first waits for a task that waits for the founder (D1)", waitsOn([issue(222, "review")], "waits for your decision"));
test("1 first waits for a blocked task", waitsOn([issue(222, "blocked")], "is blocked"));
test("1 first waits for an unfinished task", waitsOn([issue(222, "held")], "is not finished"));
test("1 closed cw:done whose latest pull request is unmerged is not finished", waitsOn([closed(222, "done")], "is not finished"));
test("1 what was not read is said to be not known", waitsOn([], "not known"));
test("1 no readable dependency line", () => { const m = see({ issues: [issue(3, "queued", { body: "no line" })] }); notAbout(m); need(/#3 /.test(m.office.text), said(m)); });
test("1 refusal newer than the last change", () => { const m = see({ issues: [issue(227, "queued", { updated_at: z(20) })], comments: [refused(227, 20)] }); notAbout(m); need(/refused/.test(m.office.text), said(m)); });
test("1 the first that can start is named, not the first in order", () => { const m = see({ issues: [issue(3, "queued", { body: "Depends on: #9" }), issue(5, "queued"), issue(9, "blocked")] }); need(/Task #5 is next/.test(m.office.text), said(m)); });
test("1 a missing permission needs your attention, with task and files, until start or change", () => {
  const m = see({ issues: [issue(227, "queued", { updated_at: z(5) })], comments: [refused(227, 20), work(227, 5, "developer")] }), a = m.attention.find(a => /#227/.test(a.text));
  need(a && /office\/board\/model\.js, office\/test_office\.py/.test(a.more.join()), JSON.stringify(m.attention));
  const count = i => see({ issues: [i], comments: [refused(227, 20)] }).attention.length;
  need(count(issue(227, "active", { updated_at: z(20) })) === 0 && count(issue(227, "queued", { updated_at: z(1) })) === 0, "stays after start or after the task changed");
});

// ---- 2. Empty queue, and work outside the queue
const empty = { issues: [issue(5, "held"), issue(6, "held"), issue(7, "review")], pulls: [pr(217, "office/evidence", { draft: true })] };
test("2 nothing queued, tasks on hold and decisions are said", () => { const m = see(empty); need(/Nothing is queued/.test(m.office.text) && /2 tasks are on hold/.test(m.office.text) && /#7/.test(m.office.text), said(m)); });
test("2 the open office pull request is a second fact, not the objective; state unknown", () => { const m = see(empty); need(m.office.state === "unverified" && /^Nothing is queued.*#217/.test(m.office.text) && m.brief.n !== 217, said(m) + " | objective #" + m.brief.n + " " + m.brief.title); });
// Shaped after the records of 29 Dec 18:30 UTC: eight people on #199, #227, #228; #227 queued and refused. #228 is a pull request outside the branches the page reads.
const real = {
  issues: [issue(199, "direct", { title: "Office: final acceptance", updated_at: z(8) }), issue(227, "queued", { title: "True reason", updated_at: z(9.6) })],
  comments: [refused(227, 9.9), work(227, 9.6, "developer"), work(199, 9.7, "project-lead"), work(199, 8, "systems-architect", "reviewing"), work(199, 9, "qa-engineer", "reviewing"),
    work(199, 8.6, "ui-ux-designer", "done"), work(199, 8.5, "product-strategist", "done"), work(199, 8, "operations", "done"), work(228, 8, "security-cost-auditor", "reviewing")] };
test("2 fresh work outside the queue is the objective while a queued task waits", () => { const m = see(real); need([199, 227, 228].includes(m.brief.n) && m.office.title === "Office work", all(m) + " #" + m.brief.n); });
test("2 the objective is the newest such record whose issue was read", () => { const m = see({ ...real, comments: [...real.comments, work(228, 1, "security-cost-auditor", "reviewing")] }); need(m.brief.n === 199, "#" + m.brief.n + " " + m.brief.title); });
test("2 else 'Office work on #N'", () => { const m = see({ issues: [issue(227, "queued")], comments: [work(228, 1, "security-cost-auditor")] }); need(m.brief.title === "Office work on #228", m.brief.title); });
test("2 the queue's reason follows as second fact", () => { const m = see({ issues: [issue(3, "queued", { body: "Depends on: #9" }), issue(9, "blocked")], comments: [work(199, 1, "developer")] }); need(/^Outside the queue.*#3 .*#9.*blocked/.test(m.office.text), said(m)); });
test("2 each such row links to its issue, else to the record", () => { const m = see(real), rows = m.brief.people.concat(m.brief.others).filter(r => r.n); need(rows.length >= 8 && rows.every(r => r.url), JSON.stringify(rows.map(r => [r.call, r.n, !!r.url]))); });

// ---- 3. Silence
test("3 no cause that no record names", () => { const m = see({ lock: [held(45)], issues: [issue(4, "active")] }); need(!/long tests/.test(m.office.text), said(m)); });

// ---- 4. Stored values (the real page.js in page_stub.js)
const task = issue(4, "active", { title: "t" });
const hub = () => url => {
  if (url.startsWith("https://raw.")) return { body: cfg };
  if (url.includes("/commits?")) return { body: [held(5), held(8, { agent: "qa-engineer" }), held(9)].map((s, k) => ({ sha: "" + k, html_url: "https://github.com/lock/" + k, commit: { message: JSON.stringify(s) } })) };
  if (url.includes("/issues/comments?")) return { body: [work(4, 3, "operations")] };
  if (url.includes("/issues?")) return { body: [task] };
  if (url.includes("/pulls?")) return { body: [] };
  return { body: { workflow_runs: [] } };
};
const api = p => p.calls.filter(c => c.url.startsWith("https://api.github.com/"));
const busiest = cs => Math.max(0, ...cs.map(c => cs.filter(x => x.at > c.at - 3600000 && x.at <= c.at).length));
let most = 0;
const settle = p => p.settle().then(() => new Promise(setImmediate));
const boot = async (at, store, github = hub()) => { const p = open(at, github, store); await settle(p); return p; };
async function stored() {  // what a good page of today keeps
  const a = await boot(NOW - 60000, {});
  return { snap: JSON.parse(a.store["office.snap"]), attempt: JSON.parse(a.store["office.attempt"]) };
}
const keep = s => ({ "office.snap": JSON.stringify(s.snap), "office.attempt": JSON.stringify(s.attempt) });
const odd = () => ({ toString: 1, valueOf: 1 });
// Alters what is kept, opens a page, lets 8 minutes pass: it must be Live and keep no copy of the value.
const altered = (name, change) => test(name, async () => {
  const s = await stored(), extra = change(s) || {}, p = await boot(NOW, { ...keep(s), ...extra });
  await p.pass(8); await new Promise(setImmediate);
  most = Math.max(most, busiest(api(p)));
  need(p.text("fresh") === "Live", "shows " + p.text("fresh") + " after 8 min, " + api(p).length + " calls");
  need(!/"(toString|valueOf)"/.test(Object.values(p.store).filter(v => typeof v === "string").join()), "the value is still kept");
});
altered("4 F4 short[].url", s => { s.snap.short = [{ call: "NEO", n: 4, url: odd(), from: z(30), to: z(20) }]; });
altered("4 F5 attempt.early", s => { s.attempt.early = [odd()]; });
altered("4 F6 lock[0].state", s => { s.snap.data.lock[0].state = odd(); });
altered("4 F6 lock[0].run", s => { s.snap.data.lock[0].run = odd(); });
altered("4 #226 finding 1 data.lock.1.agent", s => { s.snap.data.lock[1].agent = odd(); });
altered("4 #226 finding 1 data.lock.2.agent", s => { s.snap.data.lock[2].agent = odd(); });
altered("4 #226 finding 1 office.seen", () => ({ "office.seen": JSON.stringify(odd()) }));
altered("4 #226 finding 2 issues[].url", s => { s.snap.data.issues[0].url = odd(); });
altered("4 issues[].why", s => { s.snap.data.issues[0].why = odd(); });
test("4 a non-number attempt.full is discarded from storage", async () => {
  const s = await stored(); s.attempt.full = "x";
  const p = await boot(NOW, keep(s));
  need(typeof JSON.parse(p.store["office.attempt"]).full === "number", "full is still " + JSON.parse(p.store["office.attempt"]).full);
});
test("4 noted calls that cannot be read count as used up", async () => {
  const s = await stored(); Object.assign(s.attempt, { log: 7, at: NOW - 1200000, claim: NOW - 1200000, full: NOW - 1200000, sw: NOW - 1200000 });
  const p = await boot(NOW, { "office.attempt": JSON.stringify(s.attempt) });
  need(api(p).length === 0, api(p).length + " calls");
  await p.pass(62); need(p.text("fresh") === "Live" && api(p).length, "after an hour: " + p.text("fresh"));
});
// What the page of 7ee6fd1 kept: no times, no short list, no call log.
async function old() {
  const s = await stored();
  for (const i of s.snap.data.issues) for (const k of ["dep", "old", "bare", "touched"]) delete i[k];
  delete s.snap.data.cut;
  return { "office.snap": JSON.stringify({ at: NOW - 60000, cfg: s.snap.cfg, data: s.snap.data, misfit: null, sure: false }), "office.attempt": JSON.stringify({ at: NOW - 60000, done: true, until: 0 }) };
}
test("4 a reading of the page of 7ee6fd1, 60 s old, is read anew at once", async () => {
  const p = await boot(NOW, await old()); need(p.text("fresh") === "Live", p.text("fresh") + ", " + api(p).length + " calls");
});
test("4 two tabs with reloads: one reads, both live, at most 58 an hour", async () => {
  const s = await stored();
  s.snap.short = [{ call: "NEO", n: 4, url: odd(), from: z(30), to: z(20) }];
  const box = { locks: {}, ...keep(s) }, pages = [open(NOW, hub(), box), open(NOW, hub(), box)], gone = [];
  for (const p of pages) await settle(p);
  const first = pages.flatMap(api).length;
  for (let m = 0; m < 60; m++) { await open.together(pages, 1); gone.push(...api(pages[0])); pages[0].close(); pages[0] = await boot(pages[1].now(), box); }
  const calls = [...gone, ...pages.flatMap(api)]; most = Math.max(most, busiest(calls));
  need(first === 5 && busiest(calls) <= 58 && pages.every(p => p.text("fresh") === "Live"), "first " + first + ", most " + busiest(calls) + ", " + pages.map(p => p.text("fresh")));
});
test("4 a value that comes back forces at most one early reading per opening", async () => {
  const p = await boot(NOW, {}), bad = () => { const x = JSON.parse(p.store["office.snap"] || "null"); if (!x) return; x.short = 7; p.store["office.snap"] = JSON.stringify(x); };
  const start = api(p).length; for (let k = 0; k < 3; k++) { bad(); await p.pass(1); }
  most = Math.max(most, busiest(api(p)));
  need(!/short":7/.test(p.store["office.snap"] || "") && api(p).length > start && api(p).length - start <= 5, (api(p).length - start) + " calls in 3 min; bad value kept " + /short":7/.test(p.store["office.snap"]));
});
test("4 Live never stands without a drawn reading", async () => {
  const s = await stored(); s.snap.data.lock[1].agent = odd();
  let p; try { p = await boot(NOW, keep(s), () => "down"); } catch (e) { need(false, "the page stops: " + e.message); }
  need(!(p.text("fresh") === "Live" && !p.text("objective")), "Live with nothing drawn");
});

// ---- 5. Layout
test("5 a single Unknown in #parts stands on one line", async () => {
  const p = await boot(NOW, {}, () => "down"), li = p.ids.parts.kids[0], css = fs.readFileSync(path.join(OFFICE, "board/board.css"), "utf8");
  need(li.textContent === "Unknown" && li.className === "rest" && /#parts \.rest \{ display: block/.test(css), "li class '" + (li.className || "") + "' stands in the 7px grid column");
});

// Guard, right today and after: a failed GitHub call discards nothing.
async function guard() {
  const a = await boot(NOW - 60000, {}), snap = a.store["office.snap"], p = await boot(NOW + 600000, a.store, () => "down");
  need(p.store["office.snap"] === snap, "a failed call changed the stored reading");
}

process.on("unhandledRejection", () => {});
(async () => {
  let failed = 0;
  for (const [name, f] of cases) {
    try { await f(); console.log("pass  " + name); }
    catch (e) { failed++; console.log("FAIL  " + name + ": " + String(e.message).replace(/\s+/g, " ").slice(0, 150)); }
  }
  try { await guard(); console.log("guard ok: a failed call discards nothing"); } catch (e) { failed++; console.log("FAIL guard: " + e.message); }
  console.log(cases.length + " cases, " + failed + " failing; most api calls in 60 min in these cases: " + most);
  process.exitCode = failed;
})();
