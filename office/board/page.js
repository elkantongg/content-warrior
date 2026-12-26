// Reads GitHub's public interface without a login and shows Board.model. GitHub allows 60 calls an hour, so one reading of everything (5 calls) is made every 6 minutes.
// Reading and attempt are kept in the browser: reloads and further tabs use them and do not ask again. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const link = (url, text) => /^https:\/\/github\.com\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : el("span", {}, text);
const memory = {};  // what the browser refused to keep; it still holds while the page is open
// Where the browser refuses storage, or it is full, the tabs tell each other about readings, and a tab keeps them over a reload in its own history entry, which no other site can write. Only public records go there.
const CARRY = ["attempt", "snap", "seen", "told"];
const refused = (() => { try { localStorage.setItem("office.try", "x".repeat(400)); localStorage.removeItem("office.try"); return false; } catch { return true; } })();  // room for a whole record of an attempt, not for one letter
const line = (() => { try { return new BroadcastChannel("office"); } catch { return null; } })();
const lone = refused && !line;  // nobody can say what other tabs read: then each tab reads seldom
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
  if (!["attempt", "snap"].includes(k) || !v || !Number.isFinite(v.at) || v.at > Date.now() || (memory[k] && memory[k].at > v.at)) return;
  memory[k] = v; keepsake(); if (k === "snap" || v.done) show();
};
const store = {
  get(k, d) {
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem("office." + k)); } catch { /* refused or not JSON */ }
    return (k in memory && !(kept && memory[k] && kept.at > memory[k].at) ? memory[k] : kept) ?? d;
  },
  set(k, v) { try { localStorage.setItem("office." + k, JSON.stringify(v)); if (k in memory) { delete memory[k]; if (CARRY.includes(k)) keepsake(); } } catch { memory[k] = v; carry(k); } } };
const EVERY = (lone ? 30 : 6) * 60000, GIVE_UP = 40000, HOUR = 3600000;
let shown = 0, drawn = 0, picked = "project-lead", seen = store.get("seen", 0), scene = null, back = null, returning = false, said = "";  // seen: newest handover already walked; back: looking back at the records; said: the state a screen reader has heard

const past = (x, now) => x && Number.isFinite(x.at) && x.at <= now ? x : null;  // a time ahead of the clock is worth nothing
// The last reading that can be shown, the last attempt, and when the next one is due.
function known() {
  const now = Date.now(), attempt = past(store.get("attempt", null), now), snap = past(store.get("snap", null), now);
  const lost = attempt && !attempt.done && now - attempt.at > GIVE_UP;  // the page that began it was closed
  return { now, snap, attempt: lost ? { ...attempt, trouble: "The last reading did not finish" } : attempt, next: !attempt ? now : lost ? attempt.at + GIVE_UP : Math.max(attempt.at + EVERY, Math.min(Number.isFinite(attempt.until) ? attempt.until : 0, attempt.at + HOUR)) };
}

async function get(url) {
  let r;
  try { r = await fetch(url, { cache: "no-cache", credentials: "omit", signal: AbortSignal.timeout(20000) }); } catch { throw new Error("GitHub could not be reached"); }
  const until = r.headers.get("x-ratelimit-remaining") === "0" || r.status === 429 ? Math.max(1000 * +(r.headers.get("x-ratelimit-reset") || 0), Date.now() + 60000) : 0;
  if (!r.ok) throw Object.assign(new Error(until ? "GitHub's hourly limit for this connection is reached" : "GitHub refused or failed (" + r.status + ")"), { until });
  try { return { until, body: await r.json() }; } catch { throw new Error("GitHub's answer could not be understood"); }
}

async function read() {
  const at = Date.now(), { snap: before, attempt: last } = known();
  store.set("attempt", { at, trouble: last && last.trouble });  // a failure stays on show until a reading succeeds
  try {
    const cfg = (await get(CFG)).body;
    if (!cfg || !cfg.lock_branch || !cfg.founder || !cfg.limits) throw new Error("The office's settings could not be understood");
    const all = await Promise.all(["commits?sha=" + encodeURIComponent(cfg.lock_branch) + "&per_page=100", "issues?state=all&labels=cw:task&creator=" + cfg.founder + "&sort=updated&per_page=100",
      "pulls?state=all&sort=updated&direction=desc&per_page=50", "issues/comments?sort=created&direction=desc&per_page=100", "actions/workflows/cw-watch.yml/runs?per_page=30"].map(x => get(API + x)));
    const [lock, issues, pulls, comments, runs] = all.map(x => x.body);
    try {
      const data = Board.slim({ lock, issues, pulls, comments, runs: runs.workflow_runs }, cfg), misfit = Board.misfit(data);
      Board.model(data, cfg, at, at);
      store.set("snap", { at, cfg: { limits: cfg.limits, founder: cfg.founder }, data, misfit, sure: !!misfit && !!before && before.misfit === misfit });
    } catch { throw new Error("GitHub's answer could not be understood"); }
    store.set("attempt", { at, done: true, until: Math.max(...all.map(x => x.until)) });
  } catch (e) { store.set("attempt", { at, done: true, trouble: e.message, until: e.until || 0 }); }
  show();
}

// One tab at a time, where the browser can say so: tabs reloaded in the same instant do not all read. The others look again at their next tick.
async function alone() {
  let begun = false;
  const go = () => { begun = true; const k = known(); return k.now >= k.next ? read() : undefined; };
  try { await navigator.locks.request("office", { ifAvailable: true }, held => held ? go() : undefined); } catch (e) { if (begun) throw e; await go(); }
}

function tick() {
  const k = known();
  if (k.now >= k.next) return alone();
  if (k.now - drawn >= 60000 || (k.snap && k.snap.at !== shown)) show();
}

function when(t) { return el("time", { dateTime: t, title: new Date(t).toString() }, new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

function show() {
  const { now, snap, attempt, next } = known(), clock = t => new Date(t).toLocaleTimeString(), focus = document.activeElement && (document.activeElement.id || document.activeElement.href || document.activeElement.value);
  const trouble = (attempt && attempt.trouble) || (attempt && attempt.until > now && next > now ? "GitHub's hourly limit for this connection is reached" : "");
  let m = null;
  if (snap) try { m = Board.model(snap.data, snap.cfg, now, snap.at, snap.sure, attempt && attempt.trouble); } catch { store.set("snap", null); }
  drawn = now; shown = m ? snap.at : 0;
  const state = m ? m.office.title : trouble ? "Nothing can be shown: " + trouble + "." : "";
  if (state !== said) $("say").textContent = said = state;  // the banner's ages change every minute; only a new state is read out
  $("source").textContent = (trouble ? trouble + ". " : "") + (m ? "GitHub read at " + clock(snap.at) + ". " : "") + (lone ? "This browser keeps nothing between tabs, so each tab reads seldom. " : "") + "Next reading by itself at " + clock(Math.max(next, now)) + ", then every " + EVERY / 60000 + " minutes.";
  if (!m) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: " + trouble + "." : "Reading GitHub…"));
    for (const [tag, ids] of [["li", ["attention", "queue", "timeline"]], ["p", ["team", "person", "done"]]]) for (const id of ids) $(id).replaceChildren(el(tag, {}, "Unknown"));
    return; }
  const ago = t => Board.ago(now, t), none = text => el("li", {}, attempt && attempt.trouble ? "Unknown" : text);  // an empty list proves nothing after a failed reading
  $("banner").className = m.office.state;
  $("banner").replaceChildren(el("strong", {}, m.office.title), el("p", {}, m.office.text));
  document.title = (m.attention.length ? "(" + m.attention.length + ") " : "") + "Claude Project Office: " + m.office.title;
  $("attention").replaceChildren(...(m.attention.length ? m.attention.map(a => el("li", {}, link(a.url, a.text))) : [none("Nothing.")]));
  $("team").replaceChildren(...m.team.map(a => el("button", { className: "card " + a.state + (a.key === picked ? " picked" : ""), value: "card-" + a.key, onclick: () => pick(a.key) }, el("b", {}, a.call), el("span", { className: "state " + a.state }, word(a.state)),
    el("span", { className: "quiet" }, a.role), el("span", { className: "now" }, a.doing === "No assignment" ? (a.last ? "Last record " + ago(a.last.at) : "No record in the last 100") : a.doing + ": " + a.stage))));
  person(m, ago);
  place(m, snap);
  $("queue").replaceChildren(...(m.queue.length ? m.queue.map(i => el("li", {}, link(i.url, "#" + i.n + " " + i.title))) : [none("Empty.")]));
  $("done").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...["Task", "Change", "Result"].map(x => el("th", { scope: "col" }, x)))),
    el("tbody", {}, ...m.done.map(i => el("tr", {}, el("td", {}, link(i.url, "#" + i.n + " " + i.title)), el("td", {}, i.pull ? link(i.pull.url, "#" + i.pull.n) : "–"), el("td", {}, i.result))))));
  $("timeline").replaceChildren(...m.timeline.map(t => el("li", {}, when(t.at), el("span", { className: "quiet" }, t.kind), link(t.url, t.text))));
  if (focus && document.activeElement === document.body) { const e = [...document.querySelectorAll("main a, main button")].find(x => (x.id || x.href || x.value) === focus); if (e) e.focus(); }
  tell([...m.attention, ...m.resumed]);
}

const word = s => ({ quota: "quota-limited", unverified: "unknown" })[s] || s;

// The chosen person: duty, assignment, progress and proof.
function person(m, ago) {
  const a = m.team.find(x => x.key === picked);
  $("person").replaceChildren(el("h2", {}, a.call), el("p", { className: "quiet" }, a.role), el("span", { className: "state " + a.state }, word(a.state)), el("p", {}, a.duty), el("dl", {},
    ...fact("Assignment", a.doing), ...fact("Progress", a.stage),
    ...fact("Last recorded activity", ...(a.last ? [link(a.last.url, ago(a.last.at)), a.last.text ? ": " + a.last.text : ""] : ["none in the last 100 records"])),
    ...fact("Last proof on GitHub", ...(a.proof ? [link(a.proof.url, a.proof.text), ", " + ago(a.proof.at)] : ["none kept for this person"])),
    ...fact("Worked on", ...(a.tasks.length ? a.tasks.slice(0, 5).flatMap((i, k) => [k ? ", " : "", link(i.url, "#" + i.n)]) : ["–"]))));
}

function pick(key, reveal = true) {
  if (key === "you") { $("needs").scrollIntoView({ block: "nearest" }); const a = $("attention").querySelector("a"); if (a) a.focus(); return; }
  picked = key; $("who").value = key; chosen(); show();
  if (scene) scene.chosen(key);
  if (reveal && window.matchMedia && window.matchMedia("(max-width: 1100px)").matches) { $("person").scrollIntoView({ block: "start" }); $("person").focus({ preventScroll: true }); }  // there the panel lies below the room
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
  if (back) return;
  $("moment").value = snap.data.lock.length;
  const s = snap.data.lock[0], id = JSON.stringify([s ? [s.at, s.url] : null, snap.data.issues.map(i => [i.n, i.open, i.labels]), (snap.data.work || []).map(w => [w.agent, w.n, w.state, w.at])]);  // everything that may move somebody
  scene.show(m, { id, move: !returning, handovers: passed.filter(h => Date.now() - Date.parse(h.at) < 15 * 60000).map(h => [h.from, h.to]) });
  returning = false;
  if (last) { seen = Date.parse(last.at); store.set("seen", seen); }
  $("moment-text").textContent = "Live. Newest record " + (snap.data.lock[0] ? Board.ago(Date.now(), snap.data.lock[0].at) : "unknown") + ".";
}

// Looking back: the same records once more, one after another. Never shown as live.
function look(n, move) {
  const snap = known().snap;
  if (!snap || !scene) return;
  const all = snap.data.lock.length;
  if (n >= all) return live();
  const p = Board.past(snap.data, all - 1 - n, snap.cfg);
  back = { n, timer: back && back.timer };
  $("floor").className = document.body.className = "past"; $("live").setAttribute("aria-pressed", "false"); $("moment").value = n;
  scene.show(p, { handovers: p.handover ? [p.handover] : [], move, when: new Date(p.at) });
  $("moment-text").textContent = "Replay, not live. " + new Date(p.at).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) + ": " + p.text;
}
function stop() { if (back && back.timer) clearTimeout(back.timer); if (back) back.timer = 0; $("play").textContent = "Replay the records"; }
function live() { stop(); returning = !!back; back = null; $("floor").className = document.body.className = ""; $("live").setAttribute("aria-pressed", "true"); if (scene) scene.settle(); show(); }
function play() {
  if (back && back.timer) return stop();
  const snap = known().snap;
  if (!snap || !snap.data.lock.length) return;
  const from = back ? back.n + 1 : Math.max(0, snap.data.lock.length - 40), next = n => { look(n, true); if (back) { back.timer = setTimeout(() => next(n + 1), 2600); $("play").textContent = "Pause"; } };
  next(from);
}

function tell(items) {
  const known = store.get("told", null);
  store.set("told", items.map(i => i.key));
  if (!known || !("Notification" in window) || Notification.permission !== "granted") return;
  for (const i of items.filter(i => !known.includes(i.key)).slice(0, 4)) try { new Notification("Claude Project Office", { body: i.text, tag: i.key }); } catch { /* some phones refuse; GitHub's mention still arrives */ }
}

function alerts() {
  const p = "Notification" in window ? Notification.permission : "missing";
  $("alerts").hidden = p !== "default";
  $("alertnote").textContent = { granted: "Alerts are on while this page is open.", denied: "This browser blocks alerts for this page.", missing: "This browser has no alerts." }[p] || "";
}

function chosen() { const u = Board.kept(store.get("chat." + $("who").value, "")); $("resume").hidden = !u; $("resume").href = u || ""; $("keep").value = u || ""; $("keepnote").textContent = ""; }

$("who").append(...Board.TEAM.map(([key, call, role]) => el("option", { value: key }, call + ", " + role)));
$("who").onchange = () => pick($("who").value, false);  // chosen to talk to: the focus stays in the list
$("live").onclick = live; $("play").onclick = play; $("moment").oninput = () => { stop(); look(+$("moment").value, false); };
$("talk").onclick = () => { const u = Board.chat($("who").value, $("words").value, REPO); if (u) window.open(u, "_blank", "noopener,noreferrer"); };
$("words").oninput = () => { const over = $("words").value.trim().length - Board.LONGEST; $("talk").disabled = over > 0; $("long").textContent = over > 0 ? "Too long by " + over + " characters. Open the chat with a short message and paste the rest there." : ""; };
$("save").onclick = () => { const u = Board.kept($("keep").value.trim()); if (u || !$("keep").value.trim()) { store.set("chat." + $("who").value, u || ""); chosen(); $("keepnote").textContent = u ? "Kept in this browser." : "Removed."; } else $("keepnote").textContent = "This is not the address of a Claude chat."; };
$("alerts").onclick = async () => { await Notification.requestPermission(); alerts(); };
$("places").append(...[["At the desk, screen on", "Working, testing or reviewing, with a record from the last 30 minutes."], ["At the desk, screen off", "Completed its work, or no record of work now; at work in the last day."], ["At the round table", "Waits for a colleague or for a run to start."],
  ["At your desk", "Needs your decision. The papers on it are the things that wait."], ["Under the clock", "The office's share of runs is used up for now."], ["In the lounge", "No record in the last day."], ["Drawn in outline", "Nobody can say: the record is old or could not be read."],
  ["Walking across", "Passed the work to a colleague. Seen once per record, or in a replay."], ["Board on the wall", "Tasks queued, running, waiting for you and blocked."]].flatMap(([k, v]) => fact(k, v)));
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => fact(word(k), v)));
chosen(); alerts(); show();
if (refused && line) { line.postMessage({ ask: true }); setTimeout(tick, 500 + Math.floor(Math.random() * 1000)); } else tick();  // first hears what other tabs know
setInterval(tick, 15000 + Math.floor(Math.random() * 5000));  // looks whether a reading is due; two tabs opened together do not stay in step
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { show(); tick(); } else { stop(); if (scene) scene.settle(); } });
