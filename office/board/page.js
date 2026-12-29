// Reads GitHub's public interface without a login and shows Board.model. GitHub allows 60 calls an hour: the claim is read every 3 minutes, tasks, pull requests and comments every 6 (at once after a change,
// at most twice an hour early), the switch every 30. Every call is noted before it is sent; the page sends no more than 58 in any 60 minutes. Reading and attempt are kept in the browser. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const fill = (id, ...kids) => $(id).replaceChildren(...kids.filter(k => k !== null));
const link = (url, text) => /^https:\/\/github\.com\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : el("span", {}, text);
const memory = {};  // what the browser refused to keep; it still holds while the page is open
// Where the browser refuses storage, or it is full, the tabs tell each other about readings, and a tab keeps them over a reload in its own history entry, which no other site can write. Only public records go there.
const CARRY = ["attempt", "snap", "seen", "told"];
const refused = (() => { try { localStorage.setItem("office.try", "x".repeat(4000)); localStorage.removeItem("office.try"); return false; } catch { return true; } })();  // room for a whole record of an attempt with its call log, not for one letter
const line = (() => { try { return new BroadcastChannel("office"); } catch { return null; } })();
const lone = refused && !line;  // nobody can say what other tabs read: then each tab reads seldom
const CLAIM = 3 * 60000, FULL = 6 * 60000, SWITCH = 30 * 60000, ALONE = 30 * 60000, GIVE_UP = 40000, HOUR = 3600000, CAP = 58, EARLY = 2, LIVE = 7 * 60000, ELECT = 300;
const TAB = String((typeof crypto !== "undefined" && crypto.randomUUID && crypto.randomUUID()) || Math.random().toString(36)).slice(0, 8);
const KEYS = ["snap", "attempt", "seen", "told"];
let discarded = false;  // thrown away once in this opening
const sent = new Set(), rivals = {};  // sent: every call to api.github.com that this tab knows of, "time/tab/number"
const logged = entries => { if (Array.isArray(entries)) for (const e of entries) if (typeof e === "string" && e.length < 60) sent.add(e); };
try { const old = history.state.office; for (const k of CARRY) if (old[k] !== undefined) memory[k] = old[k]; } catch { /* a new tab */ }
function keepsake() {
  try { history.replaceState({ office: Object.fromEntries(CARRY.map(x => [x, memory[x]])) }, ""); } catch { /* the open page still knows */ }
}
function carry(k) {
  if (!CARRY.includes(k)) return;
  keepsake();
  if (line && memory[k] && (k === "attempt" || k === "snap")) line.postMessage({ k, v: memory[k] });
}
if (line) line.onmessage = e => {
  const { ask, k, v } = e.data || {};
  if (ask) { for (const x of ["snap", "attempt"]) if (memory[x]) line.postMessage({ k: x, v: memory[x] }); return; }
  if (k === "reading") { rivals[v] = Date.now(); return; }
  if (k === "attempt" && v) logged(v.log);  // also from an older message: no call of another tab is forgotten
  if (!["attempt", "snap"].includes(k) || !v || !Number.isFinite(v.at) || v.at > Date.now() || !written(k, v, Date.now()) || (memory[k] && Number.isFinite(memory[k].at) && memory[k].at > v.at)) return;
  memory[k] = v; keepsake(); if (k === "snap" || v.done) show();
};
const store = {
  get(k, d) {
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem("office." + k)); } catch { /* refused or not JSON */ }
    return (k in memory && !(kept && memory[k] && Number.isFinite(kept.at) && Number.isFinite(memory[k].at) && kept.at > memory[k].at) ? memory[k] : kept) ?? d;
  },
  set(k, v) { try { localStorage.setItem("office." + k, JSON.stringify(v)); if (k in memory) { delete memory[k]; if (CARRY.includes(k)) keepsake(); } } catch { memory[k] = v; carry(k); } } };
let present = null, shown = 0, drawn = 0, picked = null, older = null, seen = store.get("seen", 0), scene = null, back = null, returning = false, said = "", soon = 0, busy = false, calls = 0;  // seen: newest handover already walked; back: looking back at the records; said: the state a screen reader has heard; older: accomplishments from the ledger beside this page, null while it could not be read

const past = (x, now) => x && Number.isFinite(x.at) && x.at <= now ? x : null;  // a time ahead of the clock is worth nothing
const when_ = (t, now) => Number.isFinite(t) && t <= now ? t : 0;
// What the browser keeps is used only with its lists and times in the form this page writes, and with no time of a reading ahead of the clock.
const text_ = x => x === undefined || x === null || typeof x === "string", list = (x, ok) => Array.isArray(x) && x.every(ok), words = x => list(x, w => typeof w === "string"), record_ = x => x && typeof x === "object" ? x : {};
const CALL = /^\d+\/[^/]*\/[^/]*$/;  // one noted call: "time/tab/number"
const plain_ = x => !!x && typeof x === "object" && !Array.isArray(x);
const passed_ = x => !!x && typeof x.call === "string" && Number.isInteger(x.n) && typeof x.from === "string" && Number.isFinite(Date.parse(x.from)) && typeof x.to === "string" && Number.isFinite(Date.parse(x.to));
const sound = (x, now) => !!past(x, now) && !!x.cfg && !!x.data && ["lock", "issues", "pulls", "comments", "work", "runs"].every(k => Array.isArray(x.data[k])) && x.data.lock.every(r => !!r && typeof r.at === "string" && Number.isFinite(Date.parse(r.at)) && (r.claims === undefined || words(r.claims)))
  && x.data.issues.every(i => !!i && text_(i.closed) && text_(i.updated) && words(i.labels) && (i.checkers === undefined || words(i.checkers)) && (i.depends === null || list(i.depends, Number.isInteger)) && (i.files === null || words(i.files)))
  && x.data.pulls.every(p => !!p && text_(p.at) && text_(p.merged)) && x.data.comments.every(c => !!c && text_(c.at)) && x.data.work.every(w => !!w && text_(w.at) && text_(w.since)) && x.data.runs.every(r => !!r && text_(r.at)) && text_(x.data.since) && !!x.data.more
  && !!x.times && when_(x.times.claim, now) > 0 && when_(x.times.full, now) > 0 && when_(x.times.sw, now) > 0 && Array.isArray(x.short) && x.short.every(passed_);
function written(k, v, now) {
  if (k === "snap") return sound(v, now);
  if (k === "seen") return Number.isFinite(v);
  if (k === "told") return words(v);
  return plain_(v) && ["at", "claim", "full", "sw", "until"].every(x => v[x] === undefined || Number.isFinite(v[x])) && (v.log === undefined || list(v.log, e => typeof e === "string" && CALL.test(e)))
    && (v.early === undefined || list(v.early, Number.isFinite)) && !(v.at === undefined && v.until > now + HOUR);
}
const usable = {};  // the stored text of each key that passed: it is walked once, not at every look
function unfit(now) {
  return KEYS.some(k => {
    try {
      let raw = null;
      try { raw = localStorage.getItem("office." + k); } catch { /* refused: nothing is kept there */ }
      if (raw !== null && raw === usable[k] && !(k in memory)) return false;
      // the record of attempts holds the noted calls: anything but a plain object, stored or in memory, loses them
      if (k === "attempt" && ((k in memory && !plain_(memory[k])) || (raw !== null && !plain_(JSON.parse(raw))))) return true;
      if (raw !== null && !(k in memory)) JSON.parse(raw);
      const v = store.get(k, null);
      if (v !== null && !written(k, v, now)) return true;
      usable[k] = raw;
      return false;
    } catch { return true; }
  });
}

// What cannot be used is thrown away, from storage, memory and history entry. The noted calls and GitHub's hold stay; calls that cannot be read count as made just now.
// The first time in an opening, the next reading is due at once; after that the usual schedule holds, so that a value that fails again and again cannot make the page read again and again.
function discard(hold = 0) {
  const now = Date.now(), found = "attempt" in memory ? [memory.attempt] : [];
  let raw = null;
  try { raw = localStorage.getItem("office.attempt"); } catch { /* refused: nothing is kept there */ }
  if (raw !== null) try { found.push(JSON.parse(raw)); } catch { found.push(raw); }  // not JSON: a text, no record
  let lost = found.every(plain_) ? 0 : CAP;  // a record that is none: which calls it noted cannot be read
  for (const a of found.filter(plain_)) {
    if (a.log !== undefined && a.log !== null) lost = Math.max(lost, Array.isArray(a.log) ? a.log.filter(e => !(typeof e === "string" && CALL.test(e))).length : CAP);
    if (Number.isFinite(a.until) && !(Number.isFinite(a.at) && a.at > now)) hold = Math.max(hold, Math.min(a.until, (Number.isFinite(a.at) ? a.at : now) + HOUR));
  }
  log();
  for (let i = 0; i < Math.min(lost, CAP); i++) sent.add(now + "/" + TAB + "/" + ++calls);
  for (const k of KEYS) { delete memory[k]; try { localStorage.removeItem("office." + k); } catch { memory[k] = null; } }
  keepsake();
  seen = 0;
  store.set("attempt", { ...(discarded ? { at: now, done: true } : {}), log: log(), until: hold });
  discarded = true;
}

// Every call noted in the last hour, by this tab or any other that shares storage or a channel.
function log() {
  const now = Date.now();
  logged((memory.attempt || {}).log);
  try { logged(JSON.parse(localStorage.getItem("office.attempt")).log); } catch { /* none, refused or not JSON */ }
  for (const e of sent) { const t = parseInt(e, 10); if (!(t > now - HOUR && t <= now + 60000)) sent.delete(e); }
  return [...sent].sort();
}
const note = patch => { store.set("attempt", { ...record_(store.get("attempt", null)), ...patch, log: log() }); };

// The last reading that can be shown, the last attempt, and when the next one is due.
function known() {
  const now = Date.now();
  if (unfit(now)) discard();
  const raw = store.get("attempt", null), stored = past(raw, now), snap = past(store.get("snap", null), now);
  const lost = stored && !stored.done && now - stored.at > GIVE_UP;  // the page that began it was closed
  const attempt = stored && lost ? { ...stored, trouble: { ...record_(stored.trouble), full: "The last reading did not finish" } } : stored;
  const t = k => attempt ? when_(attempt[k], now) || attempt.at : 0, troubles = [record_(attempt && attempt.trouble).full, record_(attempt && attempt.trouble).claim].filter(x => typeof x === "string");  // the switch is none of the four sources
  const due = { full: t("full") + (lone ? ALONE : FULL), claim: snap && !lone ? t("claim") + CLAIM : Infinity, sw: snap && !lone ? t("sw") + SWITCH : Infinity };
  // After a discard there is no last attempt, but GitHub's hold stays.
  const until = attempt ? Math.min(Number.isFinite(attempt.until) ? attempt.until : 0, attempt.at + HOUR) : raw && raw.at === undefined && Number.isFinite(raw.until) ? Math.min(raw.until, now + HOUR) : 0;
  let next = !attempt ? Math.max(now, until) : lost ? attempt.at + GIVE_UP : Math.max(Math.min(due.full, due.claim, due.sw), until);
  if (lost) due.full = 0;
  return { now, snap, attempt, next, due, until, trouble: troubles[0] || "" };
}

async function get(url) {
  if (url.startsWith(API)) {  // the call is noted before it is sent, and is not sent beyond the limit
    const l = log();
    if (l.length >= CAP) throw Object.assign(new Error("The page's own limit of " + CAP + " calls an hour is reached"), { until: parseInt(l[l.length - CAP], 10) + HOUR });
    sent.add(Date.now() + "/" + TAB + "/" + ++calls);
    note({});
  }
  let r;
  try { r = await fetch(url, { cache: "no-cache", credentials: "omit", signal: AbortSignal.timeout(20000) }); } catch { throw new Error("GitHub could not be reached"); }
  const until = r.headers.get("x-ratelimit-remaining") === "0" || r.status === 429 ? Math.max(1000 * +(r.headers.get("x-ratelimit-reset") || 0), Date.now() + 60000) : 0;
  if (!r.ok) throw Object.assign(new Error(until ? "GitHub's hourly limit for this connection is reached" : "GitHub refused or failed (" + r.status + ")"), { until });
  try { return { until, body: await r.json() }; } catch { throw new Error("GitHub's answer could not be understood"); }
}

// The ledger lies beside the page and costs no call to GitHub.
async function ledger() { try { older = Board.ledger((await get("ledger.json")).body); } catch { /* the page says so */ } if (known().snap) show(); }

// One reading: the claim, the rest, the switch, each as far as it is due. The claim alone refreshes only the claim.
const who = x => x ? [x.state, x.issue, x.agent].join(" ") : "", claimed = x => x ? [x.state, x.run, x.issue].join(" ") : "";
// Do the kept values alone make a reading fail, without any new answer?
function unusable(x, at) {
  try { who(x.data.lock[0]); claimed(x.data.lock[0]); Board.misfit(x.data); Board.between(x.data, x.times.claim); Board.model(x.data, x.cfg, at, Math.min(x.times.claim, x.times.full)); return false; } catch { return true; }
}
async function read() {
  const { now: at, snap: before, attempt: last, due, until: stopped } = known();
  let full = !before || at >= due.full, claim = full || at >= due.claim;
  const sw = !before || at >= due.sw || (full && at - before.times.sw >= SWITCH);
  if (!full && !claim && !sw) return;
  const kept = record_(last && last.trouble), hold = stopped > at ? stopped : 0;  // a failure stays on show until a reading succeeds
  let early = ((last && last.early) || []).filter(t => t > at - HOUR && t <= at), until = hold, unanswered = false;
  note({ at, done: false, trouble: kept, ...(claim ? { claim: at } : {}), ...(full ? { full: at } : {}), ...(sw ? { sw: at } : {}) });
  const some = async urls => {
    const all = await Promise.allSettled(urls.map(x => get(API + x)));
    for (const a of all) until = Math.max(until, (a.status === "fulfilled" ? a.value.until : a.reason.until) || 0);
    const no = all.find(a => a.status === "rejected");
    if (no) { unanswered = true; throw no.reason; }
    return all.map(a => a.value.body);
  };
  try {
    const cfg = (await get(CFG)).body;
    if (!cfg || !cfg.lock_branch || !cfg.founder || !cfg.limits) throw new Error("The office's settings could not be understood");
    const LOCK = "commits?sha=" + encodeURIComponent(cfg.lock_branch) + "&per_page=100", RUNS = "actions/workflows/cw-watch.yml/runs?per_page=30",
      REST = ["issues?state=all&labels=cw:task&creator=" + cfg.founder + "&sort=updated&per_page=100", "pulls?state=all&sort=updated&direction=desc&per_page=50", "issues/comments?sort=updated&direction=desc&per_page=100"];
    const got = await some([...(claim ? [LOCK] : []), ...(full ? REST : []), ...(sw ? [RUNS] : [])]);
    const lock = claim ? got.shift() : null, runs = sw ? got.pop() : null;
    try {
      const slim = x => Board.slim({ lock: [], issues: [], pulls: [], comments: [], runs: [], ...x }, cfg);
      let data = before ? { ...before.data } : null, rest = got;
      if (lock) { const c = slim({ lock }); data = { ...data, lock: c.lock, broken: c.broken }; }
      if (runs) data = { ...data, runs: slim({ runs: runs.workflow_runs }).runs };
      if (!full && lock && !lone && who(data.lock[0]) !== who(before.data.lock[0]) && early.length < EARLY) {  // task, holder or state changed
        early = [...early, at]; full = true; note({ early, full: at });
        rest = await some(REST);
      }
      if (full) { const [issues, pulls, comments] = rest, f = slim({ issues, pulls, comments }); data = { ...data, issues: f.issues, pulls: f.pulls, work: f.work, comments: f.comments, since: f.since, more: f.more }; }
      // The reading of the claim alone counts for no contradiction check. Another claim than the one then seen ends what the last full reading found.
      const prior = before && claimed(before.data.lock[0]) === claimed(data.lock[0]) ? before.misfit : null;
      const misfit = full ? Board.misfit(data) : prior, sure = full ? !!misfit && prior === misfit : !!before && before.sure && !!prior && Board.misfit(data) === prior;
      const times = { claim: claim ? at : before.times.claim, full: full ? at : before.times.full, sw: sw ? at : before.times.sw };
      const passed = claim && before ? Board.between(data, before.times.claim) : [], seen_ = new Set(passed.map(x => x.url));
      const short = [...passed, ...(before ? before.short : []).filter(x => !seen_.has(x.url))].filter(x => Date.parse(x.to) > at - HOUR).slice(0, 8);
      Board.model(data, cfg, at, Math.min(times.claim, times.full));
      const next = { at, cfg: { limits: cfg.limits, founder: cfg.founder }, data, misfit, sure, times, short };
      if (!sound(next, Date.now())) throw new Error("unfit");  // what would be thrown away at once is not kept
      store.set("snap", next);
    } catch (e) {
      if (e.until !== undefined || unanswered) throw e;
      if (before && unusable(before, at)) throw Object.assign(new Error("kept"), { unusable: true });
      throw new Error("GitHub's answer could not be understood");
    }
    const trouble = { ...kept };
    if (full) { delete trouble.full; delete trouble.claim; }
    if (claim) delete trouble.claim;
    if (sw) delete trouble.switch;
    note({ at, done: true, trouble, until, early });
  } catch (e) {
    if (e.unusable) { discard(until); setTimeout(tick, 100); } else note({ at, done: true, trouble: { ...kept, [full ? "full" : claim ? "claim" : "switch"]: e.message }, until: Math.max(until, e.until || 0), early });
  }
  show();
  ledger();
}

// One tab at a time, where the browser can say so: tabs reloaded in the same instant do not all read. Tabs that only hear each other say first that they will read, and the lower name goes.
async function alone() {
  if (busy) return;
  busy = true;
  let begun = false;
  const go = async () => {
    begun = true;
    if (known().now < known().next) return;
    if (refused && line) {
      line.postMessage({ k: "reading", v: TAB });
      await new Promise(done => setTimeout(done, ELECT));
      if (Object.entries(rivals).some(([who, t]) => who < TAB && Date.now() - t < 2000) || known().now < known().next) return;
    }
    await read();
  };
  try {
    try { await navigator.locks.request("office", { ifAvailable: true }, held => held ? go() : undefined); } catch (e) { if (begun) throw e; await go(); }
  } finally { busy = false; }
}

// A due reading starts within 2 seconds: the last wait before it is timed on its own.
function tick() {
  const k = known();
  if (k.now - drawn >= 60000 || (k.snap && k.snap.at !== shown)) show();  // also while a reading is due and another tab has it: ages go on
  if (k.now >= k.next) return alone();
  if (!soon && k.next - k.now < 20000) soon = setTimeout(() => { soon = 0; tick(); }, k.next - k.now + 100);
}

const SGT = { timeZone: "Asia/Singapore", hour: "numeric", minute: "2-digit" }, HOURS = new Intl.DateTimeFormat("en-US", SGT), DAYS = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Singapore", day: "numeric", month: "short" }), DATES = { format: d => DAYS.format(d) + ", " + HOURS.format(d) };  // made once: making one for each time is slow
function when(t, short) { return el("time", { dateTime: t, title: new Date(t).toString() }, (short ? HOURS : DATES).format(new Date(t))); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

// A drawing that fails with what is kept throws it away and shows that there is no reading.
function show() {
  try { draw(); } catch { discard(); draw(); }
}
function draw() {
  const { now, snap, attempt, next, until, trouble: failed } = known(), clock = t => HOURS.format(new Date(t)), focus = held();
  const trouble = failed || (until > now && next > now ? (log().length >= CAP ? "The page's own limit of " + CAP + " calls an hour is reached" : "GitHub's hourly limit for this connection is reached") : "");
  const readAt = snap && Math.min(snap.times.claim, snap.times.full);
  const m = snap ? Board.model(snap.data, snap.cfg, now, readAt, snap.sure, failed, older || []) : null;
  drawn = now; shown = m ? snap.at : 0; present = m && { m, at: snap.at };
  const state = m ? m.office.title : trouble ? "Nothing can be shown: " + trouble + "." : "";
  if (state !== said) $("say").textContent = said = state;  // the banner's ages change every minute; only a new state is read out
  // Live only while claim, tasks, pull requests and comments were each read successfully at most 7 minutes ago.
  const odd = m && ["Unreadable record", "No record", "Wrong date", "Contradictory record"].includes(m.office.title);
  const [mark, reason] = trouble ? ["Disconnected", trouble] : !m ? ["Reading", ""] : now - readAt > LIVE ? ["Delayed", "GitHub was last read " + Board.ago(now, readAt)] : odd ? ["Unverified", m.office.title]
    : lone ? ["Delayed", "This tab reads every 30 minutes"] : ["Live", ""];
  const fresh = () => { $("fresh").textContent = mark; $("fresh").className = mark === "Live" ? "" : "bad"; };  // last: "Live" stands only over a drawn reading
  $("source").textContent = (reason ? reason + ". " : "") + (m ? "GitHub read at " + clock(snap.times.full) + (snap.times.claim > snap.times.full ? ", the claim alone " + Board.ago(now, snap.times.claim) : "") + ". Office switch read " + Board.ago(now, snap.times.sw) + ". " : "")
    + (lone ? "This browser keeps nothing between tabs, so each tab reads when opened and every 30 minutes. More than six such tabs, or twelve newly opened in an hour, pass GitHub's limit. " : "")
    + "Singapore time. Next reading by itself at " + clock(Math.max(next, now)) + ", then every " + (lone ? "30 minutes." : "3 minutes for the claim and 6 for the rest.");
  if (!m) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: " + trouble + "." : "Reading GitHub…"));
    for (const id of ["attention", "parts"]) $(id).replaceChildren(el("li", { className: "rest" }, "Unknown"));  // one line: not a row of the grid
    $("count").textContent = "Unknown"; $("banner").hidden = false;
    for (const id of ["objective", "history", "plan"]) $(id).replaceChildren(el("p", {}, "Unknown"));
    $("latest").replaceChildren(); $("short").replaceChildren();
    person(null); fresh(); return; }
  const ago = Board.ago, none = text => el("li", { className: "quiet" }, failed ? "Unknown" : text), open = [...document.querySelectorAll("#history details")].filter(x => x.open).map(x => x.id);  // an empty list proves nothing after a failed reading
  $("banner").className = m.office.state; $("banner").hidden = m.office.state === "working";  // said in words only where the list of people does not say it already
  $("banner").replaceChildren(el("strong", {}, m.office.title), el("p", {}, m.office.text));
  document.title = (m.attention.length ? "(" + m.attention.length + ") " : "") + "Claude Project Office: " + m.office.title;
  $("needs").className = m.attention.length ? "waits" : "";
  $("count").textContent = m.attention.length ? m.attention.length + (m.attention.length === 1 ? " matter" : " matters") : trouble ? "Unknown" : "Nothing";
  $("attention").replaceChildren(...(m.attention.length ? m.attention.map(a => el("li", {}, el("b", {}, a.text), ...a.more.map(x => el("p", {}, x)), a.url ? el("p", {}, link(a.url, "Open on GitHub")) : null)) : [none("Nothing needs you.")]));
  person(m);
  place(m, snap);
  briefing(m.brief, m.team);
  $("ledger").textContent = older ? "" : "Older entries could not be read; only recent ones are shown.";
  fill("short", ...(snap.short.length ? [el("p", { className: "quiet" }, "Past: began and ended between two readings"), el("ul", {}, ...snap.short.map(x => el("li", {}, x.call + " on ", link(x.url, "#" + x.n), ", ", when(x.from, true), " to ", when(x.to, true))))] : []));
  past_work(m.history, failed);
  $("plan").replaceChildren(...(m.roadmap.length ? m.roadmap.map(g => el("section", {}, el("h3", {}, g.what), el("ul", {}, ...g.tasks.map(i => el("li", {}, link(i.url, i.title), i.about ? el("p", { className: "quiet" }, i.about) : null))))) : [el("p", {}, "Nothing is planned on GitHub.")]));
  for (const x of document.querySelectorAll("#history details")) if (open.includes(x.id)) x.open = true;
  if (focus && document.activeElement === document.body) { const e = held.find(focus); if (e) e.focus(); }
  tell([...m.attention, ...m.resumed]);
  fresh();
}

// The control with the keyboard, named by the part it stands in, so that a redraw gives the focus back to the same one and not to its twin elsewhere.
const REDRAWN = ["attention", "person", "tags", "objective", "parts", "latest", "short", "spans", "history", "plan"];
const controls = id => [...document.querySelectorAll("#" + id + " a, #" + id + " button, #" + id + " summary")], sign = e => e.id || e.href || e.value;
function held() {
  const on = document.activeElement;
  for (const id of on ? REDRAWN : []) { const all = controls(id); if (all.includes(on)) return { id, sign: sign(on), k: all.filter(x => sign(x) === sign(on)).indexOf(on) }; }
  return null;
}
held.find = f => controls(f.id).filter(x => sign(x) === f.sign)[f.k];

const fold = (id, title, ...kids) => el("details", { id }, el("summary", { id: id + "-title" }, title), ...kids);
const listed = names => names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names[names.length - 1];

// What the office works on, who has which part, and the last thing it accomplished. The words come from the records.
// The reason behind the word, without saying the word twice: "waiting for NEO", "working: building".
function reason(x, text) {
  if (!text || text === Board.word(x.state)) return [];
  const own = new RegExp("^" + Board.word(x.state) + " (?=for )", "i");
  return own.test(text) ? [" " + text.replace(own, "")] : [": " + text];
}
function briefing(b, people) {
  const role = call => people.find(a => a.call === call).role, task = x => x.n ? [" (", link(x.url, "#" + x.n), ")"] : [];
  const row = a => el("li", {}, el("i", { className: "dot " + a.state }), el("b", { title: role(a.call) }, a.call), el("span", {}, el("em", { className: "state " + a.state }, Board.word(a.state)), ...reason(a, a.part), ...(a.planned ? [", planned"] : []), ...task(a),
    ...(a.at ? [" ", when(a.at)] : [])));
  $("objective").replaceChildren(el("h3", {}, b.none ? b.title : link(b.url, b.title)), ...(b.about ? [el("p", {}, b.about)] : []), el("p", {}, b.none && b.why ? b.why : "Purpose: " + (b.why && b.why !== b.about ? b.why : "not recorded")), ...(b.then ? [el("p", {}, b.then)] : []));
  fill("parts", ...b.people.map(row), ...(b.others.length ? [el("li", { className: "rest" }, b.none ? "On record:" : "Beside it:"), ...b.others.map(row)] : []), b.free.length ? el("li", { className: "rest" }, listed(b.free) + (b.free.length > 1 ? " are" : " is") + " available: no assignment recorded.") : null);
  $("latest").replaceChildren(el("p", { className: "quiet" }, "Last verified accomplishment"), b.last ? el("p", { className: "tick" }, link(b.last.url, b.last.what), " ", el("span", { className: "quiet" }, when(b.last.at))) : el("p", {}, "Not recorded."));
}

// One entry answers: what, what for, who, when. The newest day, week or month is open, the others are one press away, and so is the proof.
let span = Board.SPANS[0];
const done = g => el("ul", {}, ...g.entries.map(e => el("li", { className: "tick" }, el("div", { className: "head" }, el("b", {}, e.what), when(e.at, span === "day")), el("p", {}, e.why || "What for: not recorded." + (e.about ? " Its text begins: “" + e.about + "”" : "")), el("p", { className: "who" }, e.who.join(" · ") || "Who: not recorded"),
  fold("proof-" + e.n, "Evidence", el("p", {}, link(e.url, "#" + e.n), ...e.pulls.filter(p => p.n !== e.n).flatMap(p => [", ", link(p.url, "pull request #" + p.n)]), ...e.pulls.filter(p => p.sha).flatMap(p => [", commit " + p.sha]))))));
function past_work(entries, unread) {
  $("spans").replaceChildren(...Board.SPANS.map((s, k) => { const b = el("button", { id: "span-" + s, onclick: () => { span = s; show(); } }, ["Daily", "Weekly", "Monthly"][k]); b.setAttribute("aria-pressed", String(s === span)); return b; }));
  $("history").replaceChildren(...(entries.length ? Board.periods(entries, span).map((g, k) => k ? fold("past-" + g.title, g.title + " (" + g.entries.length + ")", done(g)) : el("section", {}, el("h3", {}, g.title), done(g))) : [el("p", {}, unread ? "Unknown" : "Nothing is recorded yet.")]));
}

// The chosen agent: purpose, state with its reason, next action, task, last working time with its evidence. Closed until somebody is chosen.
function person(m) {
  const a = m && m.team.find(x => x.key === picked);
  $("person").hidden = !a; $("room").className = a ? "open" : "";
  if (!a) return $("person").replaceChildren();
  const address = n => (m.brief.people.concat(m.brief.others).find(x => x.n === n) || {}).url, none = "Not recorded";
  fill("person", el("button", { id: "shut", title: "Close", onclick: () => close() }, "Close"), el("h2", {}, a.call), el("p", { className: "quiet" }, a.role), back ? el("p", { className: "now" }, "As of now, not of the replay.") : null, el("dl", {}, ...fact("Purpose", a.duty),
    ...fact("Status", el("span", { className: "state " + a.state }, Board.word(a.state)), ...reason(a, a.why), ...(a.planned ? [", planned"] : []), ...(a.at ? [" ", when(a.at)] : [])), ...fact("Next action", a.next || none), ...fact("Task", a.n ? link(address(a.n), "#" + a.n) : none),
    ...a.also.flatMap(x => fact("Also", Board.word(x.state), ...reason(x, x.why), " (", link(x.url, "#" + x.n), ")")),
    ...fact("Last working time", ...(a.last ? [when(a.last.at), " (" + Board.ago(Date.now(), a.last.at) + ") ", link(a.last.url, "Evidence")] : [none]))));
}
function close() {
  const was = picked; picked = null; show(); if (scene) { scene.chosen(null); scene.person[was].tag.focus(); }
}

function pick(key, reveal = true) {
  if (key === "you") { $("needs").open = true; $("needs").scrollIntoView({ block: "nearest" }); const a = $("attention").querySelector("a"); if (a) a.focus(); return; }
  picked = key; $("who").value = key; chosen(); show();
  if (scene) scene.chosen(key);
  if (reveal && window.matchMedia && window.matchMedia("(max-width: 900px)").matches) { $("person").scrollIntoView({ block: "nearest" }); $("person").focus({ preventScroll: true }); }  // there the panel lies below the room
}

// The room. A handover is walked once, when its record is first read; opening the page later does not repeat old ones.
function place(m, snap) {
  if (!scene) {
    scene = Scene.mount($("scene"), $("tags"), Board.TEAM, pick);
    scene.chosen(picked);
    if ("IntersectionObserver" in window) new IntersectionObserver(e => { $("stage").className = e[e.length - 1].isIntersecting ? "" : "hushed"; }).observe($("stage"));  // out of sight, nothing is drawn
  }
  const passed = Board.handovers(snap.data, seen), last = passed[passed.length - 1];
  $("moment").max = snap.data.lock.length;
  $("earliest").textContent = snap.data.lock.length ? "Since " + DATES.format(new Date(snap.data.lock[snap.data.lock.length - 1].at)) : "";
  if (back) return;
  const newest = m.team.map(a => a.last ? a.last.at : "").concat(snap.data.lock[0] ? snap.data.lock[0].at : "").filter(Boolean).sort((a, b) => Date.parse(b) - Date.parse(a))[0];
  $("moment").value = snap.data.lock.length;
  const s = snap.data.lock[0], id = JSON.stringify([s ? [s.at, s.url] : null, snap.data.issues.map(i => [i.n, i.open, i.labels]), (snap.data.work || []).map(w => [w.agent, w.n, w.state, w.at])]);  // everything that may move somebody
  scene.show(m, { id, move: !returning, handovers: passed.filter(h => Date.now() - Date.parse(h.at) < 15 * 60000).map(h => [h.from, h.to]) });
  returning = false;
  if (last) { seen = Date.parse(last.at); store.set("seen", seen); }
  $("moment-text").textContent = "Newest record " + (newest ? Board.ago(Date.now(), newest) : "unknown") + ".";
}

// Looking back: the same records once more, one after another. Never shown as live.
function look(n, move) {
  const snap = known().snap;
  if (!snap || !scene) return;
  const all = snap.data.lock.length;
  if (n >= all) return live();
  try { replay(snap, all, n, move); } catch { discard(); live(); }
}
function replay(snap, all, n, move) {
  const p = Board.past(snap.data, all - 1 - n, snap.cfg), begun = !back;
  back = { n, timer: back && back.timer };
  $("floor").className = document.body.className = "past"; $("live").setAttribute("aria-pressed", "false"); $("live").textContent = "Return to live"; $("moment").value = n;
  scene.show(p, { handovers: p.handover ? [p.handover] : [], move, when: new Date(p.at) });
  $("moment-text").textContent = "Replay, not live. " + DATES.format(new Date(p.at)) + " Singapore time: " + p.text;
  if (begun && picked) show();  // the open panel says that it is not part of the replay
}
function stop() { if (back && back.timer) clearTimeout(back.timer); if (back) back.timer = 0; $("play-text").textContent = "Replay records"; }
function live() { stop(); returning = !!back; back = null; $("floor").className = document.body.className = ""; $("live").setAttribute("aria-pressed", "true"); $("live").textContent = "Viewing now"; if (scene) scene.settle(); show(); tick(); }
function play() {
  if (back && back.timer) return stop();
  const snap = known().snap;
  if (!snap || !snap.data.lock.length) return;
  const from = back ? back.n + 1 : Math.max(0, snap.data.lock.length - 40), next = n => { look(n, true); if (back) { back.timer = setTimeout(() => next(n + 1), 2600); $("play-text").textContent = "Pause"; } };
  next(from);
}

function tell(items) {
  const known = store.get("told", null);
  store.set("told", items.map(i => i.key));
  if (!Array.isArray(known) || !("Notification" in window) || Notification.permission !== "granted") return;
  for (const i of items.filter(i => !known.includes(i.key)).slice(0, 4)) try { new Notification("Claude Project Office", { body: i.text, tag: i.key }); } catch { /* some phones refuse; GitHub's mention still arrives */ }
}

function alerts() {
  const p = "Notification" in window ? Notification.permission : "missing";
  $("alerts").hidden = p !== "default";
  $("alertnote").textContent = { granted: "Alerts are on while this page is open.", denied: "This browser blocks alerts for this page.", missing: "This browser has no alerts." }[p] || "";
}

function chosen() { $("code").href = Board.chat($("who").value || "project-lead", "", REPO); }

$("who").append(...Board.TEAM.map(([key, call, role]) => el("option", { value: key, title: role }, call)));
$("who").onchange = chosen;
$("live").onclick = live; $("play").onclick = play; $("moment").oninput = () => { stop(); look(+$("moment").value, false); };
// One permanent conversation for each employee and the boardroom, in the founder's own Claude account. The addresses open for nobody else. Nothing travels along.
const CHATS = {
  "project-lead": "session_01ToXH26sFcqaUjt1qGC6Ts7",
  "developer": "session_01ToXH27Zt8cAQ7rtcVecUWQ",
  "systems-architect": "session_01ToXH27tFBPSGf3BwN2RKnR",
  "qa-engineer": "session_01ToXH29KKadbCXVheSRusyJ",
  "ui-ux-designer": "session_01ToXH29rChUtP9GJ1d4Ttmg",
  "product-strategist": "session_01ToXH27Kt22JntmLH1abcJi",
  "security-cost-auditor": "session_01ToXH27uTMRbVJ6ap5LdRTZ",
  "operations": "session_01ToXH2BGSWFBrgACay47rtE",
  "boardroom": "session_01ToXH297zhQAAjpZSbwSv9R"
}, enter = k => window.open("https://claude.ai/code/" + CHATS[k], "_blank", "noopener,noreferrer");
$("talk").onclick = () => enter($("who").value);
$("meet").onclick = () => enter("boardroom");
$("alerts").onclick = async () => { await Notification.requestPermission(); alerts(); };
$("places").append(...[["At the desk, screen on", "Working, testing or reviewing, with a record from the last 30 minutes."], ["At the desk, screen off", "Delivered its work, is being restarted, or has no record of work now but was at work in the last day."], ["At the round table", "Waits for a colleague or for a run to start."],
  ["At your desk", "Needs your decision. The papers on it are the things that wait."], ["Under the clock", "The office's share of runs is used up for now."], ["In the lounge", "Available: no record in the last day."], ["Drawn in outline", "Nobody can say: the record is old or could not be read."],
  ["Walking across", "Passed the work to a colleague. Seen once per record, or in a replay."], ["Board on the wall", "Tasks queued, running, waiting for you and blocked."]].flatMap(([k, v]) => fact(k, v)));
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => [el("dt", {}, el("i", { className: "dot " + k }), Board.word(k)), el("dd", {}, v)]));
chosen(); alerts(); show(); ledger();
if (refused && line) { line.postMessage({ ask: true }); setTimeout(tick, 500 + Math.floor(Math.random() * 1000)); } else tick();  // first hears what other tabs know
setInterval(tick, 15000 + Math.floor(Math.random() * 5000));  // looks whether a reading is due; two tabs opened together do not stay in step
document.addEventListener("keydown", e => { if (e.key === "Escape" && picked) close(); });
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { show(); tick(); } else { stop(); if (scene) scene.settle(); } });
