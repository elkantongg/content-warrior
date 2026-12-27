// The private page: shows the rooms, keeps them in the owner's own store of this page (claude db) and asks Claude for each reply (claude sample). The rules are in talk.js. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", $ = id => document.getElementById(id), ZONE = { timeZone: "Asia/Singapore" };
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const svg = (tag, attrs, ...kids) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...kids); return e; };
const DAY = new Intl.DateTimeFormat("en-GB", { ...ZONE, day: "numeric", month: "long", year: "numeric" }), HOUR = new Intl.DateTimeFormat("en-US", { ...ZONE, hour: "numeric", minute: "2-digit" });
const when = t => (DAY.format(t) === DAY.format(Date.now()) ? "Today" : DAY.format(t)) + " · " + HOUR.format(t);
const kept = {};  // what the browser refused to keep; it still holds while the page is open
const keep = {
  get(k) { if (k in kept) return kept[k]; try { return JSON.parse(localStorage.getItem("room." + k)); } catch { return null; } },
  set(k, v) { try { v === null ? localStorage.removeItem("room." + k) : localStorage.setItem("room." + k, JSON.stringify(v)); delete kept[k]; } catch { kept[k] = v; } } };
const fresh = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
// The name under which this page answers a round. A reload keeps it, so that a tab can go on with its own round. A duplicated tab is given a copy of it: whoever holds the lock keeps the name, the other takes a new one.
const TAB = (async () => {
  let name = fresh();
  try { name = sessionStorage.tab ||= name; } catch { return name; }
  const own = (n, signal) => new Promise((yes, no) => navigator.locks.request("office." + n, signal ? { signal } : {}, () => { yes(n); return new Promise(() => {}); }).catch(no));
  try { return await own(name, AbortSignal.timeout(1500)); } catch { name = fresh(); try { sessionStorage.tab = name; own(name).catch(() => {}); } catch { /* used once */ } return name; }
})();

let db = null, sample = null, rooms = null, room = null, rounds = [], loaded = false, mine = null, busy = null, tab = "talk", leave = null, drawn = "", pick = -1, draft = null, moved = false;
const outcomes = new Map();  // as the store confirmed them; what is only on its way there is not shown as done
// rooms: all rooms as stored; room: the open one; rounds: its rounds as stored; leave: ends its subscription; moved: the founder chose a room by hand
// busy: what this page is doing, { room, stop, writing }; mine: the round it answers or answered, { room, round, live }. Both name their room: whatever ends after a pause belongs there and not to the room that is open by then.
// draft: the number under which the words in the field will be sent, so that a second tab cannot send them again
const here = Talk.arrival(location.hash, Date.now()), told = () => Talk.recentEnough(keep.get("state"), Date.now());
if (here && here.state) keep.set("state", here.state);

let blocked = "";  // why nothing can be sent on this page at all; it stays when another notice goes
function notice(text) { text = text || blocked; $("notice").hidden = !text; $("notice").textContent = text; }
const shows = id => !!room && room.id === id, own = () => mine && shows(mine.room) ? mine : null, busyHere = () => !!busy && shows(busy.room);
const all = () => { const m = own(), list = rounds.filter(r => !m || r.id !== m.round.id); return m ? [...list, m.round].sort((a, b) => a.at - b.at) : list; };
const written = id => [...outcomes.values()].filter(o => o.room === id).sort((a, b) => b.at - a.at);  // the outcomes of a room, the newest first
const known = id => ({ now: Date.now(), state: told(), decisions: [...outcomes.values()].filter(o => o.room !== id && o.room.startsWith("meeting-")).sort((a, b) => b.at - a.at).flatMap(o => o.decisions.map(d => DAY.format(o.at) + ": " + d)).slice(0, 15) });
const roundOf = (id, n) => db.doc("rooms/" + id + "/rounds/" + n);
const stored = x => JSON.parse(JSON.stringify(x));

// ---------- rooms ----------
function home() {
  const focus = document.activeElement && document.activeElement.id, from = room && (room.kind === "talk" ? "open-" + room.who : "open-" + room.id);
  if (leave) leave();
  leave = null; room = null; drawn = "";
  $("home").hidden = false; $("room").hidden = $("end").hidden = $("back").hidden = true;
  $("over").textContent = "The Office"; $("title").textContent = "Private rooms";
  const last = r => r ? "Last " + when(r.touched) : "No talk yet";
  $("people").replaceChildren(...Talk.TEAM.map(([name, role]) => el("li", {}, el("button", { id: "open-" + name, onclick: () => enter(talk(name)) }, face(name), el("span", {}, el("b", {}, name), el("span", { className: "quiet" }, role + (rooms ? ". " + last(rooms.find(r => r.id === "talk-" + name)) : "")))))));
  const met = (rooms || []).filter(r => r.kind === "meeting");
  $("meetings").replaceChildren(...(met.length ? met.map(r => el("li", {}, el("button", { id: "open-" + r.id, onclick: () => enter(r) }, el("span", {}, el("b", {}, r.title), el("span", { className: "quiet" }, when(r.at) + (r.ended ? ", ended" : ", open")))))) : [el("li", { className: "quiet" }, rooms ? "No meeting yet." : "Not read yet.")]));
  const at = document.getElementById(moved && from || focus || "title"); if (at && (from ? moved : focus)) at.focus();  // the keyboard stays where it was
}
const enter = r => { moved = true; open(r); $("title").focus(); };
const talk = name => (rooms || []).find(r => r.id === "talk-" + name) || { id: "talk-" + name, kind: "talk", who: name };
const face = name => el("span", { className: "face f-" + name, ariaHidden: "true" }, name[0]);
// A meeting that nobody spoke in yet exists only here. Its number is kept, so that words typed in it are found again. byHand: the founder asked for a new one.
const begun = () => { const l = keep.get("meetings"); return Array.isArray(l) ? l.filter(m => m && typeof m.id === "string") : []; };
const pending = () => begun().find(p => { const d = keep.get("draft." + p.id); return d && d.text && !(rooms || []).some(r => r.id === p.id); }) || null;
function meeting(byHand = false) {
  const old = pending(); if (old) return old;
  const m = { id: "meeting-" + fresh(), kind: "meeting", who: "", at: Date.now(), title: "Meeting of " + DAY.format(Date.now()), byHand }; keep.set("meetings", [m, ...begun().filter((x, k) => k < 5 || keep.get("draft." + x.id))].slice(0, 30)); return m;
}

function open(r) {
  if (leave) leave();
  room = { title: "", ...r }; rounds = []; loaded = false; tab = "talk"; drawn = "";
  $("home").hidden = true; $("room").hidden = $("back").hidden = false;
  const m = room.kind === "meeting", [name, role] = m ? [] : Talk.TEAM.find(t => t[0] === room.who);
  $("over").textContent = "The Office / " + (m ? "Meeting room" : "Conversation");
  $("end").textContent = m ? "End meeting" : "Write outcome"; $("end").hidden = false;
  $("table").hidden = !m;
  $("who-title").textContent = m ? "Founder and all eight agents" : name + ", " + role;
  $("who-list").replaceChildren(el("ul", {}, ...Talk.TEAM.filter(t => m || t[0] === name).map(t => el("li", {}, el("b", {}, t[0]), " " + t[2] + ". ", chat(t[0])))),
    el("p", {}, "Each reply is one run of Claude on your own plan. Here everybody can speak and remember, but not open files, start work or see what happens outside" + (told() ? "; what they know of the office's present work came with the link that opened this page, from " + when(told().at) : "") + ". For work with the files use the Claude Code chat."));
  $("say").placeholder = m ? "Speak to the team…" : "Speak to " + name + "…";
  draft = keep.get("draft." + room.id); $("say").value = draft && draft.text || "";
  names(); draw();
  if (!db) return;
  let answered = false;
  const id = room.id, late = setTimeout(() => { if (!answered && room && room.id === id) notice("What was said earlier could not be read yet. Still trying."); }, 10000);
  const off = db.collection("rooms/" + id + "/rounds").orderBy("at").onSnapshot(s => {
    rounds = s.docs.map(d => ({ ...d.data(), id: d.id })).filter(r => typeof r.text === "string" && Array.isArray(r.replies) && Array.isArray(r.queue));
    if (!s.metadata.fromCache && !answered) { answered = loaded = true; clearTimeout(late); notice(""); }
    const now = own() && !busy && rounds.find(x => x.id === mine.round.id);
    if (now && !mine.round.unsaved && now.replies.length >= mine.round.replies.length) mine = null;  // from here on the store says how that round stands; another device may go on with it
    draw();
  }, e => { answered = true; clearTimeout(late); loaded = false; notice("What was said here cannot be read: " + e.code + ". Reload the page."); draw(); });
  leave = () => { clearTimeout(late); off(); };
}
const chat = name => el("a", { href: "https://claude.ai/code?prompt=" + encodeURIComponent(name + ", \n\n(The founder is speaking to " + name + " of the Claude Project Office. Follow .claude/skills/office/SKILL.md and answer as " + name + ". This chat is the front desk: do not claim or carry out office tasks here.)") + "&repositories=" + encodeURIComponent(REPO), target: "_blank", rel: "noopener noreferrer" }, "Claude Code chat");

// ---------- the discussion ----------
const words = text => { const p = el("p", { className: "words" }); let k = 0; for (const m of text.matchAll(/@[A-Za-z]+\b/g)) { if (!Talk.NAMES.includes(m[0].slice(1).toUpperCase()) && !/^@(everyone|all)$/i.test(m[0])) continue; p.append(text.slice(k, m.index), el("span", { className: "at" }, m[0])); k = m.index + m[0].length; } p.append(text.slice(k)); return p; };
const reply = (r, more) => el("article", { className: "reply" + (r.who === "ACE" ? " chair" : "") }, face(r.who), el("p", { className: "name" }, el("b", {}, r.who), el("span", {}, Talk.TEAM.find(t => t[0] === r.who)[1])), more || el("div", {}, words(r.text), r.cut ? el("p", { className: "quiet" }, "The answer was cut off at Claude's limit.") : null));
const waits = r => (r.queue.length || r.unsaved) && !(busyHere() && mine && mine.round.id === r.id);  // unanswered, and not by this page at the moment

const ready = () => !!(db && sample && loaded && rooms);
function draw() {
  if (!room) return;
  const list = all(), live = own() && mine.live, spoke = live ? live.who : room.kind === "meeting" ? "ACE" : "", low = innerHeight + scrollY > document.documentElement.scrollHeight - 160;
  $("title").textContent = room.kind === "meeting" ? room.title : Talk.TEAM.find(t => t[0] === room.who)[0] + ", " + Talk.TEAM.find(t => t[0] === room.who)[1];
  for (const [k, id] of [["talk", "discussion"], ["outcome", "outcome"]]) { $("tab-" + k).setAttribute("aria-selected", String(k === tab)); $("tab-" + k).tabIndex = k === tab ? 0 : -1; $(id).hidden = k !== tab; }
  board(spoke);
  let day = "";
  $("stream").replaceChildren(...list.flatMap(r => {
    const d = DAY.format(r.at), head = d === day ? [] : [el("p", { className: "day" }, when(r.at))]; day = d;
    const now = live && mine.round.id === r.id ? [reply(live, el("p", { className: "words" }, live.text || "…"))] : [];
    const end = waits(r) ? [el("div", { className: "trouble" }, (r.trouble || (r.state === "running" ? "This round was not finished." : "No answer yet.")) + (r.queue.length ? " Still to answer: " + r.queue.join(", ") + "." : ""), el("button", { onclick: () => go(r), disabled: !!busy || !sample }, r.unsaved ? "Save again" : "Go on"))] : [];
    return [...head, el("div", { className: "mine" }, el("b", {}, "You · Founder"), words(r.text)), ...r.replies.map(x => reply(x)), ...now, ...end];
  }), ...(list.length ? [] : [el("p", { className: "quiet" }, !db ? "" : !loaded ? "Reading…" : room.kind === "meeting" ? "The table is set. Say what you want to discuss; without a name ACE decides who speaks." : "Nothing said yet.")]));
  const able = ready();
  $("hint").textContent = busy && !busyHere() ? "An answer is still being written in another room." : room.kind === "meeting" ? "@ calls somebody by name" : "";
  $("send").disabled = !able || !!busy || !$("say").value.trim(); $("stop").hidden = !busyHere(); $("end").disabled = !able || !!busy || !list.some(r => r.replies.length);
  outcome();
  if (low && tab === "talk" && (list.length || live)) scrollTo(0, document.documentElement.scrollHeight);
}

const SEATS = { YOU: [400, 116], ACE: [218, 160], NEO: [582, 160], ORION: [126, 311], ECHO: [674, 311], LUNA: [194, 457], GHOST: [606, 457], NOVA: [319, 523], PULSE: [481, 523] };
function board(who) {
  const seat = ([name, [x, y]]) => svg("g", { class: name === who ? "on" : "" }, svg("rect", { class: "plate", x: x - 51, y: y + 37, width: 102, height: 27, rx: 6 }), svg("circle", { class: "ring", cx: x, cy: y, r: 33 }), svg("circle", { cx: x, cy: y - 9, r: 11, fill: "#dcb795" }), svg("path", { class: "coat", d: `M${x - 18} ${y + 20}a18 15 0 0 1 36 0z` }), svg("text", { x, y: y + 57 }, name));
  $("board").replaceChildren(svg("ellipse", { cx: 400, cy: 324, rx: 203, ry: 129, fill: "#574b3b" }), svg("ellipse", { cx: 400, cy: 309, rx: 203, ry: 129, fill: "#a2917a" }), svg("ellipse", { cx: 400, cy: 309, rx: 186, ry: 112, fill: "#c0b197", stroke: "#dccdb2", "stroke-width": 2 }),
    svg("text", { class: "big", x: 400, y: 299 }, "BOARDROOM"), svg("text", { class: "small", x: 400, y: 329 }, "ACE · Chairperson"), ...Object.entries(SEATS).map(seat));
}

// ---------- sending ----------
const asking = stop => async (prompt, live) => { try { return await sample(prompt, { onText: x => live && live(x.text === "Thinking..." ? "" : x.text), signal: stop.signal, cache: false }); } catch (e) { throw stop.signal.aborted ? { code: "cancelled" } : e; } };
const put = async (ref, value) => { try { await ref.set(stored(value)); } catch { throw { code: "storage" }; } };
const claim = async (id, n, ttlMs = 300000) => (await roundOf(id, n).acquire({ holder: await TAB, ttlMs })).acquired;
const release = async (id, n) => { try { await claim(id, n, 1000); } catch { /* it ends by itself */ } };  // there is no way to give a lease back, only to make it short: others need not wait for it
// Only the named fields are changed: another device may have changed the others.
async function touch(at) {
  const ref = db.doc("rooms/" + at.id), now = { touched: Date.now(), ended: 0 };
  try { await ref.update(now); } catch (e) { if (!e || e.code !== "invalid_argument") throw { code: "storage" }; await put(ref, { kind: at.kind, who: at.who, title: at.title, at: at.at || Date.now(), ...now }); }  // the first message makes the room
}
const rest = (now, sent) => now.startsWith(sent) ? now.slice(sent.length).trimStart() : now;  // what was typed while the message was on its way

async function send() {
  const at = room, words = $("say").value, text = words.trim(), key = "draft." + room.id, before = all();
  if (!text || busy || !ready()) return;
  if (text.length > Talk.LONGEST) return notice("The message is longer than " + Talk.LONGEST + " characters.");
  if (!draft) typed();
  const first = draft.id, round = { id: first, at: Date.now(), text, queue: Talk.order(at, text), replies: [], state: "running", trouble: "" }, stop = new AbortController();
  busy = { room: at.id, stop }; notice(""); draw();
  let sent = false, claimed = false;
  try {
    let old = await roundOf(at.id, round.id).get();
    if (old.exists && typeof old.data().text === "string" && old.data().text !== text) round.id = fresh();  // sent by another tab and changed here since: a new message
    if (!(await claim(at.id, round.id))) throw { code: "busy" };  // the same message is being sent by another tab
    claimed = true;
    old = await roundOf(at.id, round.id).get();
    if (!(old.exists && typeof old.data().text === "string")) { await touch(at); await put(roundOf(at.id, round.id), round); sent = true; }
    const d = keep.get(key), more = d && d.id === first ? rest(d.text, words) : "";
    if (d && d.id === first) keep.set(key, more.trim() ? { id: fresh(), text: more } : null);
    if (shows(at.id)) { $("say").value = rest($("say").value, words); draft = keep.get(key); }
  } catch (e) { notice(e.code === "busy" ? "This message is already being sent from another window." : "Not sent" + (shows(at.id) ? "" : " in the other room") + ": the page's storage did not take it. Your words are still in the field."); }
  if (sent) return finish(at, before, round, stop);
  if (claimed) await release(at.id, round.id);
  busy = null; draw();
}
// Go on with a round, from what the store holds: another device may have answered it since, and this page may not have heard of it.
async function go(r) {
  if (busy || !ready()) return;
  const stop = new AbortController(), at = room, before = all(); let trouble = "";
  busy = { room: at.id, stop }; notice(""); draw();
  try {
    if (!(await claim(at.id, r.id))) throw { code: "busy" };
    const s = await roundOf(at.id, r.id).get(), now = s.exists && s.data();
    if (now && Array.isArray(now.replies) && Array.isArray(now.queue) && (!r.unsaved || now.replies.length >= r.replies.length)) r = { ...now, id: r.id };
  } catch (e) { trouble = e.code === "busy" ? Talk.trouble(e) : "The page's storage did not answer. Press Go on again."; }
  if (!trouble && (r.queue.length || r.unsaved)) return finish(at, before, r, stop);
  if (trouble) { if (shows(at.id)) notice(trouble); } else { mine = { room: at.id, round: r, live: null }; await release(at.id, r.id); }  // nobody is missing any more: nobody is asked
  busy = null; draw();
}
async function finish(at, before, round, stop) {
  const ask = asking(stop), tell = (r, live) => { mine = { room: at.id, round: r, live }; if (shows(at.id)) { draw(); if (!live && r.replies.length) $("spoken").textContent = r.replies[r.replies.length - 1].who + " answered."; } };
  before = before.filter(r => r.id !== round.id && r.at < round.at);
  tell(round, null);
  try {
    at = { ...at, ...((rooms || []).find(r => r.id === at.id) || {}) };
    const old = Talk.condense([...before, round], at.memo);
    if (old) try { const memo = await ask(old.prompt); if (memo.text.trim()) { at.memo = { text: memo.text.trim().slice(0, 8000), upto: old.upto }; await db.doc("rooms/" + at.id).update({ memo: at.memo }); } } catch (e) { if (e.code === "cancelled") throw e; /* without a stored note the next message makes it again */ }
    round = await Talk.answer({ hold: () => claim(at.id, round.id), ask, save: r => put(roundOf(at.id, r.id), r), now: () => Date.now(), known: () => known(at.id), tell }, at, before, round);
  } catch (e) { round = { ...round, state: "stopped", trouble: Talk.trouble(e) }; }
  mine = { room: at.id, round, live: null };
  if (round.state === "elsewhere") { mine = null; if (shows(at.id)) notice(round.trouble); }
  else await release(at.id, round.id);
  busy = null; draw();
}

// ---------- the outcome ----------
async function write() {  // ACE writes down what was said. A meeting ends by it; the next message opens it again.
  const at = room, list = all(), stop = new AbortController(); if (busy || !ready()) return;
  busy = { room: at.id, stop, writing: true }; tab = "outcome"; draw();
  try {
    const handed = written(at.id).filter(o => o.approved).flatMap(o => o.assignments.filter(a => a.taken !== false).map(a => a.title));
    const got = Talk.outcome(await sample.json(Talk.outcomePrompt(at, list, known(at.id), handed), { signal: stop.signal, cache: false, modelTier: "complex" }));
    if (!got) throw { code: "unreadable" };
    const id = "o" + fresh(), o = { ...got, room: at.id, at: Date.now(), upto: list[list.length - 1].id };
    try { await db.doc("outcomes/" + id).set(stored(o)); } catch { throw { code: "unkept" }; }
    outcomes.set(id, { ...o, id });
    if (at.kind === "meeting") try { await db.doc("rooms/" + at.id).update({ ended: Date.now(), title: got.title || at.title }); } catch { notice("The outcome is written, but the meeting could not be marked as ended."); }
  } catch (e) { notice("No outcome was written" + (shows(at.id) ? "" : " in the other room") + ". " + Talk.trouble(stop.signal.aborted ? { code: "cancelled" } : e) + " The discussion is kept; try again."); }
  busy = null; draw(); if (shows(at.id) && tab === "outcome") $("tab-outcome").focus();
}
const change = async (o, more) => { await db.doc("outcomes/" + o.id).update(stored(more)); outcomes.set(o.id, { ...(outcomes.get(o.id) || o), ...more }); };  // shown only after the store took it
function outcome() {
  const [o, ...earlier] = written(room.id), writing = busyHere() && busy.writing, key = [room.id, writing, o && o.id, o && o.approved, o && o.opened, earlier.map(x => x.approved + "." + x.opened)].join();
  const newer = o ? all().filter(r => r.at > o.at).length : 0, since = o ? when(o.at) + ", written by ACE" + (newer ? ". " + newer + (newer === 1 ? " message was" : " messages were") + " sent after it" : "") : "";
  if (key === drawn) { if (o && !writing) $("since").textContent = since; return; }  // the founder may be editing: drawn again only when it is another outcome or another state
  drawn = key;
  if (writing) return $("outcome").replaceChildren(el("p", { className: "quiet" }, "ACE is writing the outcome…"));
  if (!o) return $("outcome").replaceChildren(el("p", { className: "quiet" }, "No outcome yet. \"" + $("end").textContent + "\" lets ACE write down decisions, open questions and assignments."));
  const part = (title, xs, none) => [el("h3", {}, title), xs.length ? el("ul", {}, ...xs.map(x => el("li", {}, x))) : el("p", { className: "quiet" }, none)];
  const edited = !o.approved && keep.get("edit." + o.id), shownOf = (a, k) => Array.isArray(edited) && edited[k] ? { ...a, ...edited[k] } : { ...a, done: a.done.join("\n") };  // what the founder has changed so far
  const boxes = o.assignments.map(shownOf).map((a, k) => {
    const field = (name, kind, value) => { const e = Object.assign(document.createElement(kind), { id: name + k, value }); if (kind === "input") e.type = "text"; if (kind === "textarea") e.rows = name === "done" ? a.done.split("\n").length : 2; e.disabled = !!o.approved; return e; }, choice = (name, xs, value) => { const e = el("select", { id: name + k, disabled: !!o.approved }, ...xs.map(([v, t]) => el("option", { value: v }, t))); e.value = value; return e; };
    const f = { take: el("input", { id: "take" + k, type: "checkbox", checked: a.taken !== false, disabled: !!o.approved }), title: field("title", "input", a.title), goal: field("goal", "textarea", a.goal), why: field("why", "textarea", a.why), done: field("done", "textarea", a.done), lead: choice("lead", Talk.NAMES.map(n => [n, n]), a.lead), stream: choice("stream", [["product", "Content Warrior"], ["office", "The office"]], a.stream) };
    f.box = el("fieldset", {}, el("label", { className: "take" }, f.take, "Take on"), el("label", {}, "Assignment", f.title), el("label", {}, "What exists afterwards", f.goal), el("label", {}, "What for", f.why), el("label", {}, "Done when (one per line)", f.done), el("div", { className: "two" }, el("label", {}, "Lead", f.lead), el("label", {}, "For", f.stream)));
    return f;
  });
  const read = () => boxes.map(f => ({ ...Talk.assignment({ title: f.title.value, goal: f.goal.value, why: f.why.value, done: f.done.value.split("\n"), lead: f.lead.value, stream: f.stream.value }), taken: f.take.checked }));
  const raw = () => boxes.map(f => ({ title: f.title.value, goal: f.goal.value, why: f.why.value, done: f.done.value, lead: f.lead.value, stream: f.stream.value, taken: f.take.checked }));
  if (!o.approved) for (const f of boxes) f.box.oninput = f.box.onchange = () => keep.set("edit." + o.id, raw());
  const approve = async () => {
    const list = read(), chosen = list.filter(a => a.taken);
    if (!chosen.length) return notice("No assignment is ticked.");
    if (chosen.some(a => !a.title)) return notice("Each ticked assignment needs a name, a goal and at least one line under \"Done when\".");
    if (!links(o, chosen)) return notice("One assignment is too long to hand over. Shorten it.");
    notice("");
    keep.set("edit." + o.id, raw()); $("approve").disabled = true;
    try {
      const ref = db.doc("outcomes/" + o.id); if (!(await ref.acquire({ holder: await TAB, ttlMs: 5000 })).acquired) throw { code: "busy" };
      const s = await ref.get(), there = s.exists && s.data();
      if (there && there.approved) { outcomes.set(o.id, { ...there, id: o.id }); keep.set("edit." + o.id, null); notice("This was already approved in another window or on another device. That text counts."); return draw(); }
      await change(o, { approved: Date.now(), assignments: list.map((a, k) => a.title ? a : { ...o.assignments[k], taken: false }) }); keep.set("edit." + o.id, null); } catch { notice("Your approval could not be saved. Try again."); if (shows(o.room) && $("approve")) $("approve").disabled = false; }
    draw();
  };
  const press = x => (x.approved ? links(x, x.assignments.filter(a => a.taken !== false)) || [] : []).map((u, k, us) => el("a", { className: "go", href: u, target: "_blank", rel: "noopener noreferrer", onclick: () => { if (!x.opened) change(x, { opened: Date.now() }).then(draw, () => {}); } }, "Create on GitHub" + (us.length > 1 ? " (" + (k + 1) + " of " + us.length + ")" : "")));
  $("outcome").replaceChildren(el("p", { id: "since", className: "day" }, since),
    ...part("Agreed decisions", o.decisions, "None."), ...part("Open questions", o.questions, "None."), ...part("Next steps", o.next, "None."),
    ...(o.approval.length ? [el("div", { className: "gate" }, ...part("Needs your explicit approval", o.approval, ""), el("p", { className: "quiet" }, "Nothing here goes on by itself. Decide it in the discussion, then write a new outcome."))] : []),
    el("h3", {}, "Assignments"), ...(boxes.length ? boxes.map(f => f.box) : [el("p", { className: "quiet" }, "None.")]),
    ...(!boxes.length ? [] : o.approved ? [el("p", {}, "Approved " + when(o.approved) + ". " + (o.opened ? "Opened on GitHub " + when(o.opened) + "; press Create there if you have not. Pressing twice makes no second set." : "One step is left: open GitHub's form and press Create. ACE then takes them over.")), ...press(o)]
      : [el("p", { className: "quiet" }, "The text of ticked assignments becomes public on GitHub. Nothing else leaves this room."), el("button", { id: "approve", onclick: approve }, "Approve ticked assignments")]),
    ...(earlier.some(x => x.approved) ? [el("h3", {}, "Approved earlier"), ...earlier.filter(x => x.approved).flatMap(x => [el("p", { className: "quiet" }, when(x.approved) + ": " + x.assignments.filter(a => a.taken !== false).map(a => a.title).join(", ") + (x.opened ? ". Opened on GitHub " + when(x.opened) : "") + "."), ...press(x)])] : []));
}
const links = (o, chosen) => Talk.handover(o.id, chosen.map(({ taken, ...a }) => a), REPO);

// ---------- names after @ ----------
function names() {
  const box = $("say"), before = box.value.slice(0, box.selectionStart ?? box.value.length), m = room && room.kind === "meeting" && /(^|[^\w@])@([A-Za-z]*)$/.exec(before);
  const some = m ? [...Talk.TEAM.map(t => [t[0], t[1]]), ["everyone", "All eight give their view"]].filter(t => t[0].toUpperCase().startsWith(m[2].toUpperCase())) : [];
  if (!some.length) { $("names").hidden = true; pick = -1; box.setAttribute("aria-expanded", "false"); return; }
  if (pick < 0 || pick >= some.length) pick = 0;
  const take = name => { const at = before.length - m[2].length; box.value = box.value.slice(0, at) + name + " " + box.value.slice(before.length); box.focus(); box.setSelectionRange(at + name.length + 1, at + name.length + 1); typed(); };
  $("names").replaceChildren(...some.map(([name, role], k) => { const li = el("li", { id: "name-" + name, onmousedown: e => { e.preventDefault(); take(name); } }, el("b", {}, name), el("span", {}, role)); li.setAttribute("role", "option"); li.setAttribute("aria-selected", String(k === pick)); return li; }));
  $("names").hidden = false; $("names").take = () => take(some[pick][0]); $("names").count = some.length;
  box.setAttribute("aria-expanded", "true"); box.setAttribute("aria-activedescendant", "name-" + some[pick][0]);
}
function typed() {
  const text = $("say").value;
  draft = text ? { id: draft && draft.id || fresh(), text } : null; keep.set("draft." + room.id, draft);
  names(); $("send").disabled = !ready() || !!busy || !text.trim();
}

$("say").oninput = typed; $("say").onclick = names; $("say").onblur = () => { $("names").hidden = true; };
$("say").onkeydown = e => {
  if (e.isComposing) return;
  if (!$("names").hidden) {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) { e.preventDefault(); pick = (pick + step + $("names").count) % $("names").count; names(); return; }
    if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); $("names").take(); return; }
    if (e.key === "Escape") { $("names").hidden = true; return; }
  }
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
};
$("compose").onsubmit = e => { e.preventDefault(); send(); };
$("stop").onclick = () => { if (busyHere()) busy.stop.abort(); }; $("end").onclick = write; $("back").onclick = () => { moved = true; home(); }; $("new").onclick = () => enter(meeting(true));
for (const k of ["talk", "outcome"]) { $("tab-" + k).onclick = () => { tab = k; draw(); }; $("tab-" + k).onkeydown = e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { tab = tab === "talk" ? "outcome" : "talk"; draw(); $("tab-" + tab).focus(); } }; }

function arrive() {
  if (!here) return home();
  if (here.kind === "talk") return open(talk(here.who));
  const last = (rooms || []).find(r => r.kind === "meeting" && !r.ended && Date.now() - r.touched < 12 * 3600000);  // a meeting under way goes on, also after a reload
  const p = pending(), d = p && keep.get("draft." + p.id);
  if (last && d && !p.byHand && !keep.get("draft." + last.id)) { keep.set("draft." + last.id, d); keep.set("draft." + p.id, null); }  // words typed before the running meeting was read go there
  open(last && !(p && p.byHand) ? last : meeting());
}
async function begin() {
  arrive();
  const use = async name => { try { return await self.claude.use(name); } catch { return null; } };
  [db, sample] = await Promise.all([use("db"), use("sample")]);
  if (!db || !sample) notice(blocked = (!db ? "This page cannot reach its storage" : "Claude cannot be asked on this page") + ". Nothing can be sent here now. Open it in your own Claude account, or use a Claude Code chat with the agent.");
  if (!db) return draw();
  const late = setTimeout(() => { if (!rooms) notice("Your rooms could not be read yet. Still trying."); }, 10000);
  db.collection("rooms").onSnapshot(s => {
    if (s.metadata.fromCache && !s.docs.length) return;
    const first = !rooms;
    rooms = s.docs.map(d => ({ ...d.data(), id: d.id })).filter(r => r.kind === "meeting" || Talk.NAMES.includes(r.who)).sort((a, b) => b.touched - a.touched);
    if (first) { clearTimeout(late); if (db && sample) notice(""); }
    if (!room) return home();
    if (first && !moved) return arrive();
    const now = rooms.find(r => r.id === room.id); if (now) room = { ...room, ...now };
    draw();
  }, e => { clearTimeout(late); notice("Your rooms cannot be read: " + e.code + ". Reload the page."); });
  db.collection("outcomes").orderBy("at", "desc").limit(300).onSnapshot(s => {
    const there = new Set(s.docs.map(d => d.id));
    for (const id of [...outcomes.keys()]) if (!there.has(id) && !s.metadata.fromCache && !s.metadata.hasPendingWrites && !busy) outcomes.delete(id);
    for (const d of s.docs) { const o = d.data(); if (!d.metadata.hasPendingWrites && typeof o.room === "string" && Array.isArray(o.assignments) && Array.isArray(o.decisions)) outcomes.set(d.id, { ...o, id: d.id }); }
    draw();
  }, e => notice("The outcomes cannot be read: " + e.code + ". Reload the page."));
}
begin();
