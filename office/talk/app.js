// The private page: shows the rooms, keeps them in the owner's own store of this page (claude db) and asks Claude for each reply (claude sample). The rules are in talk.js. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", $ = id => document.getElementById(id), ZONE = { timeZone: "Asia/Singapore" };
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const svg = (tag, attrs, ...kids) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...kids); return e; };
const DAY = new Intl.DateTimeFormat("en-GB", { ...ZONE, day: "numeric", month: "long", year: "numeric" }), HOUR = new Intl.DateTimeFormat("en-US", { ...ZONE, hour: "numeric", minute: "2-digit" });
const when = t => (DAY.format(t) === DAY.format(Date.now()) ? "Today" : DAY.format(t)) + " · " + HOUR.format(t);
const keep = { get(k) { try { return JSON.parse(localStorage.getItem("room." + k)); } catch { return null; } }, set(k, v) { try { v === null ? localStorage.removeItem("room." + k) : localStorage.setItem("room." + k, JSON.stringify(v)); } catch { /* only a convenience */ } } };
const fresh = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
const TAB = (() => { try { return sessionStorage.tab ||= fresh(); } catch { return fresh(); } })();  // the same after a reload, so that a tab can go on with its own round

let db = null, sample = null, rooms = null, room = null, rounds = [], loaded = false, mine = null, live = null, stop = null, tab = "talk", leave = null, writing = false, drawn = "", pick = -1, draft = null;
// rooms: all rooms as stored; room: the open one; rounds: its rounds as stored; mine: the round this page is answering; live: the reply that is being written; leave: ends the subscription of the open room; draft: the number under which the words in the field will be sent, so that a second tab cannot send them again
const here = Talk.arrival(location.hash, Date.now()), told = () => Talk.recentEnough(keep.get("state"), Date.now());
if (here && here.state) keep.set("state", here.state);

let blocked = "";  // why nothing can be sent on this page at all; it stays when another notice goes
function notice(text) { text = text || blocked; $("notice").hidden = !text; $("notice").textContent = text; }
const all = () => { const list = rounds.filter(r => !mine || r.id !== mine.id); return mine ? [...list, mine].sort((a, b) => a.at - b.at) : list; };
const known = () => ({ now: Date.now(), state: told(), decisions: (rooms || []).filter(r => r.kind === "meeting" && r.id !== room.id).flatMap(r => (r.outcomes || []).flatMap(o => o.decisions.map(d => DAY.format(o.at) + ": " + d))).slice(0, 15) });
const ref = (...path) => db.doc(["rooms", room.id, ...path].join("/"));
const stored = x => JSON.parse(JSON.stringify(x));

// ---------- rooms ----------
function home() {
  if (leave) leave();
  leave = null; room = null; drawn = "";
  $("home").hidden = false; $("room").hidden = $("end").hidden = $("back").hidden = true;
  $("over").textContent = "The Office"; $("title").textContent = "Private rooms";
  const last = r => r ? "Last " + when(r.touched) : "No talk yet";
  $("people").replaceChildren(...Talk.TEAM.map(([name, role]) => el("li", {}, el("button", { id: "open-" + name, onclick: () => open({ id: "talk-" + name, kind: "talk", who: name }) }, face(name), el("span", {}, el("b", {}, name), el("span", { className: "quiet" }, role + (rooms ? ". " + last(rooms.find(r => r.id === "talk-" + name)) : "")))))));
  const met = (rooms || []).filter(r => r.kind === "meeting");
  $("meetings").replaceChildren(...(met.length ? met.map(r => el("li", {}, el("button", { onclick: () => open(r) }, el("span", {}, el("b", {}, r.title), el("span", { className: "quiet" }, when(r.at) + (r.ended ? ", ended" : ", open")))))) : [el("li", { className: "quiet" }, rooms ? "No meeting yet." : "Not read yet.")]));
}
const face = name => el("span", { className: "face f-" + name, ariaHidden: "true" }, name[0]);
const meeting = () => ({ id: "meeting-" + fresh(), kind: "meeting", who: "", at: Date.now(), title: "Meeting of " + DAY.format(Date.now()) });

function open(r) {
  if (leave) leave();
  room = { title: "", outcomes: [], ...r }; rounds = []; loaded = false; live = null; tab = "talk"; drawn = "";
  if (mine && mine.room !== room.id) mine = null;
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
  $("hint").textContent = m ? "@ calls somebody by name" : "";
  names(); draw();
  if (!db) return;
  let answered = false;
  const id = room.id, late = setTimeout(() => { if (!answered && room && room.id === id) notice("What was said earlier could not be read yet. Still trying."); }, 10000);
  const off = db.collection("rooms/" + id + "/rounds").orderBy("at").onSnapshot(s => {
    rounds = s.docs.map(d => ({ ...d.data(), id: d.id })).filter(r => typeof r.text === "string" && Array.isArray(r.replies) && Array.isArray(r.queue));
    if (!s.metadata.fromCache && !answered) { answered = loaded = true; clearTimeout(late); notice(""); }
    draw();
  }, e => { answered = true; clearTimeout(late); loaded = false; notice("What was said here cannot be read: " + e.code + ". Reload the page."); draw(); });
  leave = () => { clearTimeout(late); off(); };
}
const chat = name => el("a", { href: "https://claude.ai/code?prompt=" + encodeURIComponent(name + ", \n\n(The founder is speaking to " + name + " of the Claude Project Office. Follow .claude/skills/office/SKILL.md and answer as " + name + ". This chat is the front desk: do not claim or carry out office tasks here.)") + "&repositories=" + encodeURIComponent(REPO), target: "_blank", rel: "noopener noreferrer" }, "Claude Code chat");

// ---------- the discussion ----------
const words = text => { const p = el("p", { className: "words" }); let k = 0; for (const m of text.matchAll(/@[A-Za-z]+\b/g)) { if (!Talk.NAMES.includes(m[0].slice(1).toUpperCase()) && !/^@(everyone|all)$/i.test(m[0])) continue; p.append(text.slice(k, m.index), el("span", { className: "at" }, m[0])); k = m.index + m[0].length; } p.append(text.slice(k)); return p; };
const reply = (r, more) => el("article", { className: "reply" + (r.who === "ACE" ? " chair" : "") }, face(r.who), el("p", { className: "name" }, el("b", {}, r.who), el("span", {}, Talk.TEAM.find(t => t[0] === r.who)[1])), more || el("div", {}, words(r.text), r.cut ? el("p", { className: "quiet" }, "The answer was cut off at Claude's limit.") : null));
const waits = r => (r.queue.length || r.unsaved) && !(mine && mine.id === r.id && stop);  // unanswered, and not by this page at the moment

function draw() {
  if (!room) return;
  const list = all(), spoke = live ? live.who : room.kind === "meeting" ? "ACE" : "", low = innerHeight + scrollY > document.documentElement.scrollHeight - 160;
  $("title").textContent = room.kind === "meeting" ? room.title : Talk.TEAM.find(t => t[0] === room.who)[0] + ", " + Talk.TEAM.find(t => t[0] === room.who)[1];
  for (const [k, id] of [["talk", "discussion"], ["outcome", "outcome"]]) { $("tab-" + k).setAttribute("aria-selected", String(k === tab)); $("tab-" + k).tabIndex = k === tab ? 0 : -1; $(id).hidden = k !== tab; }
  board(spoke);
  let day = "";
  $("stream").replaceChildren(...list.flatMap(r => {
    const d = DAY.format(r.at), head = d === day ? [] : [el("p", { className: "day" }, when(r.at))]; day = d;
    const now = live && mine && mine.id === r.id ? [reply(live, el("p", { className: "words" }, live.text || "…"))] : [];
    const end = waits(r) ? [el("div", { className: "trouble" }, (r.trouble || (r.state === "running" ? "This round was not finished." : "No answer yet.")) + (r.queue.length ? " Still to answer: " + r.queue.join(", ") + "." : ""), el("button", { onclick: () => go(r), disabled: !!stop || !sample }, r.unsaved ? "Save again" : "Go on"))] : [];
    return [...head, el("div", { className: "mine" }, el("b", {}, "You · Founder"), words(r.text)), ...r.replies.map(x => reply(x)), ...now, ...end];
  }), ...(list.length ? [] : [el("p", { className: "quiet" }, !db ? "" : !loaded ? "Reading…" : room.kind === "meeting" ? "The table is set. Say what you want to discuss; without a name ACE decides who speaks." : "Nothing said yet.")]));
  const able = !!(db && sample && loaded);
  $("send").disabled = !able || !!stop || !$("say").value.trim(); $("stop").hidden = !stop; $("end").disabled = !able || !!stop || writing || !list.some(r => r.replies.length);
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
const ask = async (prompt, live) => { try { return await sample(prompt, { onText: x => live && live(x.text === "Thinking..." ? "" : x.text), signal: stop.signal, cache: false }); } catch (e) { throw stop && stop.signal.aborted ? { code: "cancelled" } : e; } };
const save = path => async value => { try { await ref(...path).set(stored(value)); } catch { throw { code: "storage" }; } };
async function claim(id) { const got = await ref("rounds", id).acquire({ holder: TAB, ttlMs: 300000 }); return got.acquired; }
const saveRoom = async more => { room = { ...room, ...more }; const { id, ...rest } = room; await save([])(rest); };

async function send() {
  const text = $("say").value.trim();
  if (!text || stop || !sample || !db || !loaded) return;
  if (text.length > Talk.LONGEST) return notice("The message is longer than " + Talk.LONGEST + " characters.");
  let id = draft && draft.id || fresh();
  const round = { id, room: room.id, at: Date.now(), text, queue: Talk.order(room, text), replies: [], state: "running", trouble: "" };
  stop = new AbortController(); notice(""); draw();
  let sent = false;
  try {
    let old = await ref("rounds", id).get();
    if (old.exists && typeof old.data().text === "string" && old.data().text !== text) { id = round.id = fresh(); old = null; }  // sent by another tab and changed here since: a new message
    if (!(await claim(id))) throw { code: "busy" };  // the same message is being sent by another tab
    old = await ref("rounds", id).get();
    if (!(old.exists && typeof old.data().text === "string")) {
      await saveRoom({ touched: Date.now(), at: room.at || Date.now(), ended: 0 });
      await save(["rounds", id])(round);
      sent = true;
    }
    draft = null; keep.set("draft." + room.id, null); $("say").value = "";
  } catch (e) { notice(e.code === "busy" ? "This message is already being sent from another window." : "Not sent: the page's storage did not take it. Your words are still in the field."); }
  if (sent) await finish(round); else { stop = null; draw(); }
}
async function go(r) { if (stop) return; stop = new AbortController(); await finish({ ...r, room: room.id }); }
async function finish(round) {
  const at = room, before = all().filter(r => r.id !== round.id && r.at < round.at);
  mine = round; draw();
  const shows = () => room && room.id === at.id;
  try {
    const old = Talk.condense([...before, round], at.memo);
    if (old) try { const memo = await ask(old.prompt); if (memo.text.trim()) await saveRoom({ memo: { text: memo.text.trim().slice(0, 8000), upto: old.upto } }); } catch (e) { if (e.code === "cancelled") throw e; /* without the note the participants are told that a part is missing */ }
    const heard = shows() ? room : at;
    mine = await Talk.answer({ hold: () => claim(round.id), ask, save: async r => { if (!shows()) return db.doc("rooms/" + at.id + "/rounds/" + r.id).set(stored(r)); await save(["rounds", r.id])(r); }, now: () => Date.now(), known: () => shows() ? known() : { now: Date.now(), state: told(), decisions: [] },
      tell: (r, l) => { mine = r; live = l; if (shows()) { draw(); if (!l && r.replies.length) $("spoken").textContent = r.replies[r.replies.length - 1].who + " answered."; } } }, heard, before, round);
  } catch (e) { mine = { ...round, state: "stopped", trouble: Talk.trouble(e) }; }
  live = null; stop = null;
  if (mine && mine.state === "elsewhere") { const say = mine.trouble; mine = null; notice(say); }
  if (!shows()) mine = null;
  draw();
}

// ---------- the outcome ----------
async function write() {  // ACE writes down what was said. A meeting ends by it; the next message opens it again.
  const list = all(); if (stop || writing) return;
  stop = new AbortController(); writing = true; tab = "outcome"; draw();
  try {
    const got = Talk.outcome(await sample.json(Talk.outcomePrompt(room, list, known()), { signal: stop.signal, cache: false, modelTier: "complex" }));
    if (!got) throw { code: "unreadable" };
    await saveRoom({ outcomes: [{ ...got, id: "o" + fresh(), at: Date.now(), upto: list[list.length - 1].id }, ...(room.outcomes || [])].slice(0, 10), ...(room.kind === "meeting" ? { ended: Date.now(), title: got.title || room.title } : {}) });
  } catch (e) { notice("No outcome was written. " + Talk.trouble(stop.signal.aborted ? { code: "cancelled" } : e) + " The discussion is kept; try again."); }
  stop = null; writing = false; draw();
}
function outcome() {
  const o = (room.outcomes || [])[0], key = [room.id, writing, o && o.id, o && o.approved, o && o.opened, all().length].join();
  if (key === drawn) return;  // the founder may be editing: drawn again only when it is another outcome or another state
  drawn = key;
  if (writing) return $("outcome").replaceChildren(el("p", { className: "quiet" }, "ACE is writing the outcome…"));
  if (!o) return $("outcome").replaceChildren(el("p", { className: "quiet" }, "No outcome yet. \"" + $("end").textContent + "\" lets ACE write down decisions, open questions and assignments."));
  const part = (title, xs, none) => [el("h3", {}, title), xs.length ? el("ul", {}, ...xs.map(x => el("li", {}, x))) : el("p", { className: "quiet" }, none)], newer = all().filter(r => r.at > o.at).length;
  const boxes = o.assignments.map((a, k) => {
    const field = (name, kind, value) => { const e = Object.assign(document.createElement(kind), { id: name + k, value }); if (kind === "input") e.type = "text"; if (kind === "textarea") e.rows = name === "done" ? a.done.length : 2; e.disabled = !!o.approved; return e; }, choice = (name, xs, value) => { const e = el("select", { id: name + k, disabled: !!o.approved }, ...xs.map(([v, t]) => el("option", { value: v }, t))); e.value = value; return e; };
    const f = { take: el("input", { id: "take" + k, type: "checkbox", checked: a.taken !== false, disabled: !!o.approved }), title: field("title", "input", a.title), goal: field("goal", "textarea", a.goal), why: field("why", "textarea", a.why), done: field("done", "textarea", a.done.join("\n")), lead: choice("lead", Talk.NAMES.map(n => [n, n]), a.lead), stream: choice("stream", [["product", "Content Warrior"], ["office", "The office"]], a.stream) };
    f.box = el("fieldset", {}, el("label", { className: "take" }, f.take, "Take on"), el("label", {}, "Assignment", f.title), el("label", {}, "What exists afterwards", f.goal), el("label", {}, "What for", f.why), el("label", {}, "Done when (one per line)", f.done), el("div", { className: "two" }, el("label", {}, "Lead", f.lead), el("label", {}, "For", f.stream)));
    return f;
  });
  const read = () => boxes.map(f => ({ ...Talk.assignment({ title: f.title.value, goal: f.goal.value, why: f.why.value, done: f.done.value.split("\n"), lead: f.lead.value, stream: f.stream.value }), taken: f.take.checked }));
  const approve = async () => {
    const list = read(), chosen = list.filter(a => a.taken);
    if (!chosen.length) return notice("No assignment is ticked.");
    if (chosen.some(a => !a.title)) return notice("Each ticked assignment needs a name, a goal and at least one line under \"Done when\".");
    if (!links(o, chosen)) return notice("One assignment is too long to hand over. Shorten it.");
    notice("");
    try { await saveRoom({ outcomes: room.outcomes.map(x => x.id === o.id ? { ...x, approved: Date.now(), assignments: list.map((a, k) => a.title ? a : { ...o.assignments[k], taken: false }) } : x) }); } catch { notice("Your approval could not be saved. Try again."); }
    draw();
  };
  const taken = o.assignments.filter(a => a.taken !== false), urls = o.approved ? links(o, taken) || [] : [];
  $("outcome").replaceChildren(el("p", { className: "day" }, when(o.at) + ", written by ACE" + (newer ? ". " + newer + (newer === 1 ? " message was" : " messages were") + " sent after it" : "")),
    ...part("Agreed decisions", o.decisions, "None."), ...part("Open questions", o.questions, "None."), ...part("Next steps", o.next, "None."),
    ...(o.approval.length ? [el("div", { className: "gate" }, ...part("Needs your explicit approval", o.approval, ""), el("p", { className: "quiet" }, "Nothing here goes on by itself. Decide it in the discussion, then write a new outcome."))] : []),
    el("h3", {}, "Assignments"), ...(boxes.length ? boxes.map(f => f.box) : [el("p", { className: "quiet" }, "None.")]),
    ...(!boxes.length ? [] : o.approved ? [el("p", {}, "Approved " + when(o.approved) + ". " + (o.opened ? "Opened on GitHub " + when(o.opened) + "; press Create there if you have not. Pressing twice makes no second set." : "One step is left: open GitHub's form and press Create. ACE then takes them over.")), ...urls.map((u, k) => el("a", { className: "go", href: u, target: "_blank", rel: "noopener noreferrer", onclick: () => { if (!o.opened) saveRoom({ outcomes: room.outcomes.map(x => x.id === o.id ? { ...x, opened: Date.now() } : x) }).then(draw, () => {}); } }, "Create on GitHub" + (urls.length > 1 ? " (" + (k + 1) + " of " + urls.length + ")" : "")))]
      : [el("p", { className: "quiet" }, "The text of ticked assignments becomes public on GitHub. Nothing else leaves this room."), el("button", { id: "approve", onclick: approve }, "Approve ticked assignments")]));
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
  names(); $("send").disabled = !(db && sample && loaded) || !!stop || !text.trim();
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
$("stop").onclick = () => { if (stop) stop.abort(); }; $("end").onclick = write; $("back").onclick = home; $("new").onclick = () => open(meeting());
for (const k of ["talk", "outcome"]) { $("tab-" + k).onclick = () => { tab = k; draw(); }; $("tab-" + k).onkeydown = e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { tab = tab === "talk" ? "outcome" : "talk"; draw(); $("tab-" + tab).focus(); } }; }

function arrive() {
  if (!here) return home();
  if (here.kind === "talk") return open((rooms || []).find(r => r.id === "talk-" + here.who) || { id: "talk-" + here.who, kind: "talk", who: here.who });
  const last = (rooms || []).find(r => r.kind === "meeting" && !r.ended && Date.now() - r.touched < 12 * 3600000);  // a meeting under way goes on, also after a reload
  open(last || meeting());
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
    rooms = s.docs.map(d => ({ outcomes: [], ...d.data(), id: d.id })).filter(r => r.kind === "meeting" || Talk.NAMES.includes(r.who)).sort((a, b) => b.touched - a.touched);
    if (first) { clearTimeout(late); if (db && sample) notice(""); }
    if (!room) return home();
    if (first && !stop) { const words = $("say").value; arrive(); if (words && !$("say").value) { $("say").value = words; typed(); } return; }
    const kept = rooms.find(r => r.id === room.id); if (kept && !stop) room = { ...room, ...kept };
    draw();
  }, e => { clearTimeout(late); notice("Your rooms cannot be read: " + e.code + ". Reload the page."); });
}
begin();
