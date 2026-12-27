// Reads GitHub's public interface without a login and shows Board.model. GitHub allows 60 calls an hour, so one reading of everything (5 calls) is made every 6 minutes.
// Reading and attempt are kept in the browser: reloads and further tabs use them and do not ask again. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const fill = (id, ...kids) => $(id).replaceChildren(...kids.filter(k => k !== null));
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
let present = null, shown = 0, drawn = 0, picked = null, older = null, seen = store.get("seen", 0), scene = null, back = null, returning = false, said = "";  // seen: newest handover already walked; back: looking back at the records; said: the state a screen reader has heard; older: accomplishments from the ledger beside this page, null while it could not be read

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

// The ledger lies beside the page and costs no call to GitHub.
async function ledger() { try { older = Board.ledger((await get("ledger.json")).body); } catch { /* the page says so */ } if (known().snap) show(); }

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
  ledger();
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

const SGT = { timeZone: "Asia/Singapore", hour: "numeric", minute: "2-digit" }, HOURS = new Intl.DateTimeFormat("en-US", SGT), DAYS = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Singapore", day: "numeric", month: "short" }), DATES = { format: d => DAYS.format(d) + ", " + HOURS.format(d) };  // made once: making one for each time is slow
function when(t, short) { return el("time", { dateTime: t, title: new Date(t).toString() }, (short ? HOURS : DATES).format(new Date(t))); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

function show() {
  const { now, snap, attempt, next } = known(), clock = t => HOURS.format(new Date(t)), focus = document.activeElement && (document.activeElement.id || document.activeElement.href || document.activeElement.value);
  const trouble = (attempt && attempt.trouble) || (attempt && attempt.until > now && next > now ? "GitHub's hourly limit for this connection is reached" : "");
  let m = null;
  if (snap) try { m = Board.model(snap.data, snap.cfg, now, snap.at, snap.sure, attempt && attempt.trouble, older || []); } catch { store.set("snap", null); }
  drawn = now; shown = m ? snap.at : 0; present = m && { m, at: snap.at };
  const state = m ? m.office.title : trouble ? "Nothing can be shown: " + trouble + "." : "";
  if (state !== said) $("say").textContent = said = state;  // the banner's ages change every minute; only a new state is read out
  $("source").textContent = (trouble ? trouble + ". " : "") + (m ? "GitHub read at " + clock(snap.at) + ". " : "") + (lone ? "This browser keeps nothing between tabs, so each tab reads seldom. " : "") + "Singapore time. Next reading by itself at " + clock(Math.max(next, now)) + ", then every " + EVERY / 60000 + " minutes.";
  if (!m) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: " + trouble + "." : "Reading GitHub…"));
    for (const id of ["attention", "parts"]) $(id).replaceChildren(el("li", {}, "Unknown"));
    $("count").textContent = $("fresh").textContent = "Unknown"; $("updated").textContent = ""; $("banner").hidden = false;
    for (const id of ["objective", "history", "plan"]) $(id).replaceChildren(el("p", {}, "Unknown"));
    person(null); return; }
  const ago = Board.ago, none = text => el("li", { className: "quiet" }, attempt && attempt.trouble ? "Unknown" : text), open = [...document.querySelectorAll("#history details")].filter(x => x.open).map(x => x.id);  // an empty list proves nothing after a failed reading
  $("banner").className = m.office.state; $("banner").hidden = m.office.state === "working";  // said in words only where the list of people does not say it already
  $("banner").replaceChildren(el("strong", {}, m.office.title), el("p", {}, m.office.text));
  const live = !trouble && !["Not up to date", "Reading failed"].includes(m.office.title); $("fresh").textContent = live ? "Live" : "Not live"; $("fresh").className = live ? "" : "bad";
  $("updated").textContent = "Updated " + (now - snap.at < 60000 ? "just now" : ago(now, snap.at)) + (trouble ? ". " + trouble + "." : "");
  document.title = (m.attention.length ? "(" + m.attention.length + ") " : "") + "Claude Project Office: " + m.office.title;
  $("needs").className = m.attention.length ? "waits" : "";
  $("count").textContent = m.attention.length ? m.attention.length + (m.attention.length === 1 ? " matter" : " matters") : trouble ? "Unknown" : "Nothing";
  $("attention").replaceChildren(...(m.attention.length ? m.attention.map(a => el("li", {}, el("b", {}, a.text), ...a.more.map(x => el("p", {}, x)), a.url ? el("p", {}, link(a.url, "Open on GitHub")) : null)) : [none("Nothing needs you.")]));
  person(m);
  place(m, snap);
  briefing(m.brief, m.team);
  $("ledger").textContent = older ? "" : "Older entries could not be read; only recent ones are shown.";
  past_work(m.history, attempt && attempt.trouble);
  $("plan").replaceChildren(...(m.roadmap.length ? m.roadmap.map(g => el("section", {}, el("h3", {}, g.what), el("ul", {}, ...g.tasks.map(i => el("li", {}, link(i.url, i.title), i.about ? el("p", { className: "quiet" }, i.about) : null))))) : [el("p", {}, "Nothing is planned on GitHub.")]));
  for (const x of document.querySelectorAll("#history details")) if (open.includes(x.id)) x.open = true;
  if (focus && document.activeElement === document.body) { const e = [...document.querySelectorAll("main a, main button, main summary")].find(x => (x.id || x.href || x.value) === focus); if (e) e.focus(); }
  tell([...m.attention, ...m.resumed]);
}

const word = s => ({ quota: "quota-limited", unverified: "unknown", idle: "resting" })[s] || s;

const fold = (id, title, ...kids) => el("details", { id }, el("summary", { id: id + "-title" }, title), ...kids);
const listed = names => names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names[names.length - 1];

// What the office works on, who has which part, and the last thing it accomplished. The words come from the records.
function briefing(b, people) {
  const role = call => people.find(a => a.call === call).role, row = a => el("li", {}, el("i", { className: "dot " + a.state }), el("b", { title: role(a.call) }, a.call), el("span", {}, ...(["working", "reviewing"].includes(a.state) ? [el("span", { className: "sr" }, word(a.state) + ": ")] : []), a.part && a.part !== "–" ? a.part : a.state === "completed" ? "Finished" : a.state === "unverified" ? "Its present work" : "No note",
    ...(b.others.includes(a) && a.n ? [" (", link(a.url, "#" + a.n), ")"] : []), ["working", "reviewing"].includes(a.state) ? null : el("em", {}, " " + word(a.state))));
  $("objective").replaceChildren(el("h3", {}, b.none ? b.title : link(b.url, b.title)), el("p", {}, [b.about, b.why].filter(Boolean).join(" ")));
  fill("parts", ...b.people.map(row), ...(b.others.length ? [el("li", { className: "rest" }, b.none ? "On record:" : "On other work:"), ...b.others.map(row)] : []), b.resting.length ? el("li", { className: "rest" }, listed(b.resting) + (b.resting.length > 1 ? " are" : " is") + " currently resting.") : null);
  $("latest").replaceChildren(el("p", { className: "quiet" }, "Latest accomplishment"), b.last ? el("p", { className: "tick" }, link(b.last.url, b.last.what), " ", el("span", { className: "quiet" }, when(b.last.at))) : el("p", {}, "None is recorded yet."));
}

// One entry answers: what, what for, who, when. The newest day, week or month is open, the others are one press away, and so is the proof.
let span = Board.SPANS[0];
const done = g => el("ul", {}, ...g.entries.map(e => el("li", { className: "tick" }, el("div", { className: "head" }, el("b", {}, e.what), when(e.at, span === "day")), el("p", {}, e.why || "What for: not recorded." + (e.about ? " Its text begins: “" + e.about + "”" : "")), el("p", { className: "who" }, e.who.join(" · ") || "Who: not recorded"),
  fold("proof-" + e.n, "Evidence", el("p", {}, link(e.url, "#" + e.n), ...e.pulls.filter(p => p.n !== e.n).flatMap(p => [", ", link(p.url, "pull request #" + p.n)]), ...e.pulls.filter(p => p.sha).flatMap(p => [", commit " + p.sha]))))));
function past_work(entries, unread) {
  $("spans").replaceChildren(...Board.SPANS.map((s, k) => { const b = el("button", { id: "span-" + s, onclick: () => { span = s; show(); } }, ["Daily", "Weekly", "Monthly"][k]); b.setAttribute("aria-pressed", String(s === span)); return b; }));
  $("history").replaceChildren(...(entries.length ? Board.periods(entries, span).map((g, k) => k ? fold("past-" + g.title, g.title + " (" + g.entries.length + ")", done(g)) : el("section", {}, el("h3", {}, g.title), done(g))) : [el("p", {}, unread ? "Unknown" : "Nothing is recorded yet.")]));
}

// The chosen agent: name, purpose, status, last working time. Closed until somebody is chosen.
function person(m) {
  const a = m && m.team.find(x => x.key === picked);
  $("person").hidden = !a; $("room").className = a ? "open" : "";
  if (!a) return $("person").replaceChildren();
  fill("person", el("button", { id: "shut", title: "Close", onclick: () => close() }, "Close"), el("h2", {}, a.call), el("p", { className: "quiet" }, a.role), back ? el("p", { className: "now" }, "As of now, not of the replay.") : null, el("dl", {}, ...fact("Purpose", a.duty), ...fact("Status", el("span", { className: "state " + a.state }, word(a.state))),
    ...fact("Last working time", ...(a.last ? [when(a.last.at), " (" + Board.ago(Date.now(), a.last.at) + ")"] : ["Not recorded lately"]))));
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
  const p = Board.past(snap.data, all - 1 - n, snap.cfg), begun = !back;
  back = { n, timer: back && back.timer };
  $("floor").className = document.body.className = "past"; $("live").setAttribute("aria-pressed", "false"); $("live").textContent = "Return to live"; $("moment").value = n;
  scene.show(p, { handovers: p.handover ? [p.handover] : [], move, when: new Date(p.at) });
  $("moment-text").textContent = "Replay, not live. " + DATES.format(new Date(p.at)) + " Singapore time: " + p.text;
  if (begun && picked) show();  // the open panel says that it is not part of the replay
}
function stop() { if (back && back.timer) clearTimeout(back.timer); if (back) back.timer = 0; $("play-text").textContent = "Replay records"; }
function live() { stop(); returning = !!back; back = null; $("floor").className = document.body.className = ""; $("live").setAttribute("aria-pressed", "true"); $("live").textContent = "Viewing now"; if (scene) scene.settle(); show(); }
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
  if (!known || !("Notification" in window) || Notification.permission !== "granted") return;
  for (const i of items.filter(i => !known.includes(i.key)).slice(0, 4)) try { new Notification("Claude Project Office", { body: i.text, tag: i.key }); } catch { /* some phones refuse; GitHub's mention still arrives */ }
}

function alerts() {
  const p = "Notification" in window ? Notification.permission : "missing";
  $("alerts").hidden = p !== "default";
  $("alertnote").textContent = { granted: "Alerts are on while this page is open.", denied: "This browser blocks alerts for this page.", missing: "This browser has no alerts." }[p] || "";
}

function chosen() { const u = Board.kept(store.get("chat." + $("who").value, "")); $("resume").hidden = !u; $("resume").href = u || ""; $("code").href = Board.chat($("who").value || "project-lead", "", REPO); $("keep").value = u || ""; $("keepnote").textContent = ""; $("keep-who").textContent = $("who").value ? Board.TEAM.find(x => x[0] === $("who").value)[1] : "this agent"; }

$("who").append(...Board.TEAM.map(([key, call, role]) => el("option", { value: key, title: role }, call)));
$("who").onchange = chosen;
$("live").onclick = live; $("play").onclick = play; $("moment").oninput = () => { stop(); look(+$("moment").value, false); };
// Talk and meetings happen on a private page in the founder's own Claude account (office/talk). It gets the name and the public state shown here, nothing else.
const ROOMS = "https://claude.ai/artifact/CBNNziFuWwTHeiScuDCSo8", enter = where => window.open(ROOMS + "#" + where + (present ? "-" + Board.pack(present.m, present.at) : ""), "_blank", "noopener,noreferrer");
$("talk").onclick = () => enter("talk-" + Board.TEAM.find(x => x[0] === $("who").value)[1].toLowerCase());
$("meet").onclick = () => enter("meeting");
$("save").onclick = () => { const u = Board.kept($("keep").value.trim()); if (u || !$("keep").value.trim()) { store.set("chat." + $("who").value, u || ""); chosen(); $("keepnote").textContent = u ? "Kept in this browser." : "Removed."; } else $("keepnote").textContent = "This is not the address of a Claude chat."; };
$("alerts").onclick = async () => { await Notification.requestPermission(); alerts(); };
$("places").append(...[["At the desk, screen on", "Working, testing or reviewing, with a record from the last 30 minutes."], ["At the desk, screen off", "Completed its work, or no record of work now; at work in the last day."], ["At the round table", "Waits for a colleague or for a run to start."],
  ["At your desk", "Needs your decision. The papers on it are the things that wait."], ["Under the clock", "The office's share of runs is used up for now."], ["In the lounge", "No record in the last day."], ["Drawn in outline", "Nobody can say: the record is old or could not be read."],
  ["Walking across", "Passed the work to a colleague. Seen once per record, or in a replay."], ["Board on the wall", "Tasks queued, running, waiting for you and blocked."]].flatMap(([k, v]) => fact(k, v)));
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => [el("dt", {}, el("i", { className: "dot " + k }), word(k)), el("dd", {}, v)]));
chosen(); alerts(); show(); ledger();
if (refused && line) { line.postMessage({ ask: true }); setTimeout(tick, 500 + Math.floor(Math.random() * 1000)); } else tick();  // first hears what other tabs know
setInterval(tick, 15000 + Math.floor(Math.random() * 5000));  // looks whether a reading is due; two tabs opened together do not stay in step
document.addEventListener("keydown", e => { if (e.key === "Escape" && picked) close(); });
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { show(); tick(); } else { stop(); if (scene) scene.settle(); } });
