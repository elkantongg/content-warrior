// Reads GitHub's public interface without a login and shows Board.model. GitHub allows 60 calls an hour, so one reading of everything (5 calls) is made every 6 minutes.
// Reading and attempt are kept in the browser: reloads and further tabs use them and do not ask again. Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const link = (url, text) => /^https:\/\/github\.com\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : el("span", {}, text);
const memory = {};  // what the browser refused to keep; it still holds while the page is open
const store = {
  get(k, d) { if (k in memory) return memory[k] ?? d; try { return JSON.parse(localStorage.getItem("office." + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("office." + k, JSON.stringify(v)); delete memory[k]; } catch { memory[k] = v; } } };
const EVERY = 6 * 60000, GIVE_UP = 40000, HOUR = 3600000;
let shown = 0, drawn = 0;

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
  const at = Date.now(), before = known().snap;
  store.set("attempt", { at });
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

function tick() {
  const k = known();
  if (k.now >= k.next) return read();
  if (k.now - drawn >= 60000 || (k.snap && k.snap.at !== shown)) show();
}

function when(t) { return el("time", { dateTime: t, title: new Date(t).toString() }, new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

function show() {
  const { now, snap, attempt, next } = known(), clock = t => new Date(t).toLocaleTimeString(), focus = document.activeElement && (document.activeElement.id || document.activeElement.href || document.activeElement.value);
  const trouble = (attempt && attempt.trouble) || (attempt && attempt.until > now && next > now ? "GitHub's hourly limit for this connection is reached" : "");
  let m = null;
  if (snap) try { m = Board.model(snap.data, snap.cfg, now, snap.at, snap.sure); } catch { store.set("snap", null); }
  drawn = now; shown = m ? snap.at : 0;
  $("source").textContent = (trouble ? trouble + ". " : "") + (m ? "GitHub read at " + clock(snap.at) + ". " : "") + "Next reading by itself at " + clock(Math.max(next, now)) + ", then every 6 minutes.";
  if (!m) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: " + trouble + "." : "Reading GitHub…")); return; }
  const ago = t => Board.ago(now, t);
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
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => fact(k === "quota" ? "quota-limited" : k, v)));
chosen(); alerts(); show(); tick();
setInterval(tick, 15000 + Math.floor(Math.random() * 5000));  // looks whether a reading is due; two tabs opened together do not stay in step
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { show(); tick(); } });
