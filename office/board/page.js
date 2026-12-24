// Reads GitHub's public interface without a login and shows Board.model. GitHub allows 60 such calls an hour, so the record is read every 3 minutes (1 call)
// and the rest every 12 minutes, or at once when the record changed (4 calls). Everything is written as text, never as HTML.
"use strict";
const REPO = "elkantongg/content-warrior", API = "https://api.github.com/repos/" + REPO + "/", CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";
const $ = id => document.getElementById(id);
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k !== null && k !== undefined)); return e; };
const link = (url, text) => /^https:\/\/github\.com\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, text) : el("span", {}, text);
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem("office." + k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem("office." + k, JSON.stringify(v)); } catch { /* a full or closed store only loses convenience */ } } };
let raw = null, cfg = null, readAt = 0, fullAt = 0, trouble = "", waitUntil = 0, left = 60, busy = false;

async function get(url) {
  const r = await fetch(url, { cache: "no-cache", credentials: "omit" });
  if (url.startsWith(API)) {
    left = +(r.headers.get("x-ratelimit-remaining") ?? left);
    if (left === 0 || r.status === 429) waitUntil = Math.max(1000 * +(r.headers.get("x-ratelimit-reset") || 0), Date.now() + 60000);
  }
  if (!r.ok) throw new Error(r.status === 403 || r.status === 429 ? "GitHub's hourly limit for this connection is reached" : "GitHub answered " + r.status);
  return r.json();
}

async function read(all) {
  if (busy || Date.now() < waitUntil) return show();
  busy = true; $("refresh").disabled = true;
  try {
    cfg = cfg && !all ? cfg : await get(CFG);
    const lock = await get(API + "commits?sha=" + encodeURIComponent(cfg.lock_branch) + "&per_page=100");
    const changed = !raw || !raw.lock[0] || !lock[0] || lock[0].sha !== raw.lock[0].sha;
    if (all || changed || Date.now() - fullAt > 12 * 60000) {
      const [issues, pulls, comments, runs] = await Promise.all(["issues?state=all&labels=cw:task&creator=" + cfg.founder + "&sort=updated&per_page=100", "pulls?state=all&sort=updated&direction=desc&per_page=50",
        "issues/comments?sort=created&direction=desc&per_page=100", "actions/workflows/cw-watch.yml/runs?per_page=30"].map(x => get(API + x)));
      raw = { lock, issues, pulls, comments, runs: runs.workflow_runs }; fullAt = Date.now();
    } else raw = { ...raw, lock };
    readAt = Date.now(); trouble = "";
  } catch (e) { trouble = e.message; } finally { busy = false; setTimeout(() => { $("refresh").disabled = false; }, 20000); }
  show();
}

function when(t) { return el("time", { dateTime: t, title: new Date(t).toString() }, new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })); }
function fact(term, ...value) { return [el("dt", {}, term), el("dd", {}, ...value)]; }

function show() {
  const next = waitUntil > Date.now() ? " Next try at " + new Date(waitUntil).toLocaleTimeString() + "." : "";
  $("source").textContent = (trouble ? trouble + "." + next + " " : "") + (readAt ? "GitHub read at " + new Date(readAt).toLocaleTimeString() + ". Refreshes by itself every 3 minutes." : "");
  if (!raw) { $("banner").className = "unverified"; $("banner").replaceChildren(el("p", {}, trouble ? "Nothing can be shown: GitHub could not be read." : "Reading GitHub…")); return; }
  const now = Date.now(), m = Board.model(Board.slim(raw, cfg), cfg, now, readAt), ago = t => Board.span(Board.mins(now, t)) + " ago";
  $("banner").className = m.office.state;
  $("banner").replaceChildren(el("strong", {}, m.office.title), el("p", {}, m.office.text));
  document.title = (m.attention.length ? "(" + m.attention.length + ") " : "") + "Claude Project Office: " + m.office.title;
  $("attention").replaceChildren(...(m.attention.length ? m.attention.map(a => el("li", {}, link(a.url, a.text))) : [el("li", {}, "Nothing.")]));
  $("team").replaceChildren(...m.team.map(a => el("article", { className: "agent" }, el("h3", {}, a.call), el("p", { className: "quiet" }, a.role), el("span", { className: "state " + a.state }, a.state === "quota" ? "quota-limited" : a.state),
    el("dl", {}, ...fact("Assignment", a.doing), ...fact("Stage", a.stage),
      ...fact("Last recorded activity", ...(a.last ? [link(a.last.url, ago(a.last.at)), a.last.text ? ": " + a.last.text : ""] : ["none in the last 100 records"])),
      ...fact("Last proof on GitHub", ...(a.proof ? [link(a.proof.url, a.proof.text), ", " + ago(a.proof.at)] : ["none kept for this department"])),
      ...fact("Worked on", ...(a.tasks.length ? a.tasks.slice(0, 5).flatMap((i, k) => [k ? ", " : "", link(i.url, "#" + i.n)]) : ["–"]))),
    el("button", { onclick: () => { $("who").value = a.key; chosen(); $("words").focus(); } }, "Talk to " + a.call))));
  $("queue").replaceChildren(...(m.queue.length ? m.queue.map(i => el("li", {}, link(i.url, "#" + i.n + " " + i.title))) : [el("li", {}, "Empty.")]));
  $("done").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ...["Task", "Change", "Result"].map(x => el("th", { scope: "col" }, x)))),
    el("tbody", {}, ...m.done.map(i => el("tr", {}, el("td", {}, link(i.url, "#" + i.n + " " + i.title)), el("td", {}, i.pull ? link(i.pull.url, "#" + i.pull.n) : "–"), el("td", {}, i.result))))));
  $("timeline").replaceChildren(...m.timeline.map(t => el("li", {}, when(t.at), el("span", { className: "quiet" }, t.kind), link(t.url, t.text))));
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
$("talk").onclick = () => window.open(Board.chat($("who").value, $("words").value, REPO), "_blank", "noopener,noreferrer");
$("save").onclick = () => { const u = Board.kept($("keep").value.trim()); if (u || !$("keep").value.trim()) { store.set("chat." + $("who").value, u || ""); chosen(); $("keepnote").textContent = u ? "Kept in this browser." : "Removed."; } else $("keepnote").textContent = "This is not the address of a Claude chat."; };
$("alerts").onclick = async () => { await Notification.requestPermission(); alerts(); };
$("refresh").onclick = () => read(true);
$("words-mean").append(...Object.entries(Board.STATES).flatMap(([k, v]) => fact(k === "quota" ? "quota-limited" : k, v)));
chosen(); alerts(); read(true);
setInterval(() => read(false), 3 * 60000);
