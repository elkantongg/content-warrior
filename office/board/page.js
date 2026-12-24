// Reads GitHub's public interface without a login and shows Board.model. The claim is read every 3 minutes, the rest every 12 or when a task begins or ends,
// within Board.budget. An answer counts as read only when it could be understood. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const link = (url, text) => /^https:\/\/github\.com\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : el("span", {}, text);
const memory = {};  // when the browser keeps nothing, the count of calls must still hold while the page is open
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem("office." + k)) ?? memory[k] ?? d; } catch { return memory[k] ?? d; } }, set(k, v) { memory[k] = v; try { localStorage.setItem("office." + k, JSON.stringify(v)); } catch { /* memory has it */ } } };
const EVERY = 3 * 60000, REST = 12 * 60000;
let raw = null, rest = null, cfg = null, readAt = 0, trouble = "", waitUntil = 0, busy = false;

async function get(url, kind) {
  if (kind) { const b = Board.budget(store.get("calls", {}), Date.now()); store.set("calls", { claim: b.claim.calls, click: b.click.calls, rest: b.rest.calls, [kind]: [...b[kind].calls, Date.now()] }); }
  let r;
  try { r = await fetch(url, { cache: "no-cache", credentials: "omit", signal: AbortSignal.timeout(20000) }); } catch { throw new Error("GitHub could not be reached"); }
  if (kind && (r.headers.get("x-ratelimit-remaining") === "0" || r.status === 429)) waitUntil = Math.max(1000 * +(r.headers.get("x-ratelimit-reset") || 0), Date.now() + 60000);
  if (!r.ok) throw new Error(waitUntil > Date.now() ? "GitHub's hourly limit for this connection is reached" : "GitHub refused or failed (" + r.status + ")");
  try { return await r.json(); } catch { throw new Error("GitHub's answer could not be understood"); }
}

async function read(all) {
  const spare = Board.budget(store.get("calls", {}), Date.now()), have = store.get("claim", null);
  // another tab, or this page before a reload, may have read the claim just now
  const recent = have && have.at <= Date.now() && Date.now() - have.at < (all ? 20000 : EVERY - 20000) ? have : null;
  if (busy || Date.now() < waitUntil || (all && !recent && !spare.click.ok)) return show();
  if (!all && !recent && !spare.claim.ok) { trouble = "This page's own hourly limit is reached"; waitUntil = spare.claim.next; return show(); }
  busy = true; $("refresh").disabled = true;
  try {
    const c = cfg && !all ? cfg : await get(CFG);
    const claim = recent || { at: Date.now(), data: await get(API + "commits?sha=" + encodeURIComponent(c.lock_branch) + "&per_page=100", all ? "click" : "claim") }, lock = claim.data;
    if (!rest) { const old = store.get("rest", null); if (old && old.at <= Date.now() && Date.now() - old.at < REST) try { Board.slim({ lock: [], ...old.data }, c); rest = old; } catch { /* not usable: read anew */ } }
    const now = Date.now(), share = Board.budget(store.get("calls", {}), now).rest, turned = !rest || (raw && Board.turn(lock[0]) !== Board.turn(raw.lock[0])) || Board.tooOld({ lock }, rest.at);
    let next = rest;
    if (now >= waitUntil && (turned ? share.ok : share.spare && now - rest.at > (all ? EVERY : REST))) {
      const [issues, pulls, comments, runs] = await Promise.all(["issues?state=all&labels=cw:task&creator=" + c.founder + "&sort=updated&per_page=100", "pulls?state=all&sort=updated&direction=desc&per_page=50",
        "issues/comments?sort=created&direction=desc&per_page=100", "actions/workflows/cw-watch.yml/runs?per_page=30"].map(x => get(API + x, "rest")));
      try { next = { at: Date.now(), data: Board.trim({ issues, pulls, comments, runs: runs.workflow_runs }) }; } catch { throw new Error("GitHub's answer could not be understood"); }
    }
    if (!next) throw new Error(Date.now() < waitUntil ? "GitHub's hourly limit for this connection is reached" : "This page's own hourly limit is reached");
    const whole = { lock, ...next.data };
    try { Board.model(Board.slim(whole, c), c, Date.now(), claim.at, next.at); if (!recent) store.set("claim", { at: claim.at, data: Board.slight(lock) }); } catch { store.set("claim", null); throw new Error("GitHub's answer could not be understood"); }
    if (next !== rest) store.set("rest", next);
    raw = whole; rest = next; cfg = c; readAt = claim.at;
    trouble = "";
  } catch (e) { trouble = e.message; } finally { busy = false; setTimeout(() => { $("refresh").disabled = false; }, 20000); }
  show();
}

function when(t) { return el("time", { dateTime: t, title: new Date(t).toString() }, new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

function show() {
  const clock = t => new Date(t).toLocaleTimeString(), resting = waitUntil > Date.now(), focus = document.activeElement && (document.activeElement.id || document.activeElement.href || document.activeElement.value);
  $("source").textContent = (resting ? (trouble || "GitHub's hourly limit for this connection is reached") + ". Next try at " + clock(waitUntil) + ". " : trouble ? trouble + ". " : "")
    + (readAt ? "Activity read at " + clock(readAt) + ", the rest at " + clock(rest.at) + "." + (Date.now() - rest.at > REST + 4 * 60000 ? " Tasks, results and timeline may have changed since." : "") : "") + (resting ? "" : " Refreshes by itself every 3 minutes.");
  if (!raw) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: " + trouble + "." : "Reading GitHub…")); return; }
  const now = Date.now(), m = Board.model(Board.slim(raw, cfg), cfg, now, readAt, rest.at), ago = t => Board.ago(now, t);
  $("banner").className = m.office.state;
  $("banner").replaceChildren(el("strong", {}, m.office.title), el("p", {}, m.office.text));
  document.title = (m.attention.length ? "(" + m.attention.length + ") " : "") + "Claude Project Office: " + m.office.title;
  $("attention").replaceChildren(...(m.attention.length ? m.attention.map(a => el("li", {}, link(a.url, a.text))) : [el("li", {}, "Nothing.")]));
  $("team").replaceChildren(...m.team.map(a => el("article", { className: "agent" }, el("h3", {}, a.call), el("p", { className: "quiet" }, a.role), el("span", { className: "state " + a.state }, a.state === "quota" ? "quota-limited" : a.state),
    el("dl", {}, ...fact("Assignment", a.doing), ...fact("Stage", a.stage),
      ...fact("Last recorded activity", ...(a.last ? [link(a.last.url, ago(a.last.at)), a.last.text ? ": " + a.last.text : ""] : ["none in the last 100 records"])),
      ...fact("Last proof on GitHub", ...(a.proof ? [link(a.proof.url, a.proof.text), ", " + ago(a.proof.at)] : ["none kept for this department"])),
      ...fact("Worked on", ...(a.tasks.length ? a.tasks.slice(0, 5).flatMap((i, k) => [k ? ", " : "", link(i.url, "#" + i.n)]) : ["–"]))),
    el("button", { value: "talk-" + a.key, onclick: () => { $("who").value = a.key; chosen(); $("words").focus(); } }, "Talk to " + a.call))));
  $("queue").replaceChildren(...(m.queue.length ? m.queue.map(i => el("li", {}, link(i.url, "#" + i.n + " " + i.title))) : [el("li", {}, "Empty.")]));
  $("done").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...["Task", "Change", "Result"].map(x => el("th", { scope: "col" }, x)))),
    el("tbody", {}, ...m.done.map(i => el("tr", {}, el("td", {}, link(i.url, "#" + i.n + " " + i.title)), el("td", {}, i.pull ? link(i.pull.url, "#" + i.pull.n) : "–"), el("td", {}, i.result))))));
  $("timeline").replaceChildren(...m.timeline.map(t => el("li", {}, when(t.at), el("span", { className: "quiet" }, t.kind), link(t.url, t.text))));
  if (focus && document.activeElement === document.body) { const e = [...document.querySelectorAll("main a, main button")].find(x => (x.id || x.href || x.value) === focus); if (e) e.focus(); }
  tell([...m.attention, ...m.resumed]);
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
$("who").onchange = chosen;
$("talk").onclick = () => { const u = Board.chat($("who").value, $("words").value, REPO); if (u) window.open(u, "_blank", "noopener,noreferrer"); };
$("words").oninput = () => { const over = $("words").value.trim().length - Board.LONGEST; $("talk").disabled = over > 0; $("long").textContent = over > 0 ? "Too long by " + over + " characters. Open the chat with a short message and paste the rest there." : ""; };
$("save").onclick = () => { const u = Board.kept($("keep").value.trim()); if (u || !$("keep").value.trim()) { store.set("chat." + $("who").value, u || ""); chosen(); $("keepnote").textContent = u ? "Kept in this browser." : "Removed."; } else $("keepnote").textContent = "This is not the address of a Claude chat."; };
$("alerts").onclick = async () => { await Notification.requestPermission(); alerts(); };
$("refresh").onclick = () => read(true);
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => fact(k === "quota" ? "quota-limited" : k, v)));
chosen(); alerts(); read(false);
setInterval(() => read(false), EVERY + Math.floor(Math.random() * 15000));  // so that two pages opened together do not stay in step
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { show(); if (Date.now() - readAt > EVERY) read(false); } });
