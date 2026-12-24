// Runs the real office/board/page.js without a browser, for test_office.py: a small document, a clock that the test moves, and a GitHub that answers what the test says.
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path");
const BOARD = path.join(__dirname, "board");

module.exports = function open(start, github, kept = {}) {
  let now = start, active = null;
  const ids = {}, timers = [], calls = [], opened = [], listeners = {};
  class Node {
    constructor(tag) { this.tag = tag; this.kids = []; this.hidden = this.disabled = false; this.value = this.className = this.title = ""; }
    append(...k) { this.kids.push(...k); }
    replaceChildren(...k) { if (active && [...this.all("a"), ...this.all("button")].includes(active)) active = null; this.kids = k; }
    set textContent(t) { this.kids = [String(t)]; }
    get textContent() { return this.kids.map(k => k instanceof Node ? k.textContent : String(k)).join(""); }
    all(tag) { return this.kids.filter(k => k instanceof Node).flatMap(k => [...(k.tag === tag ? [k] : []), ...k.all(tag)]); }
    focus() { active = this; }
  }
  for (const m of fs.readFileSync(path.join(BOARD, "index.html"), "utf8").matchAll(/<(\w+)[^>]* id="([\w-]+)"/g)) ids[m[2]] = new Node(m[1]);
  const body = new Node("body"), store = kept;
  class Clock extends Date { constructor(...a) { a.length ? super(...a) : super(now); } static now() { return now; } }
  const context = vm.createContext({
    Date: Clock, JSON, URL, AbortSignal, console, encodeURIComponent, setTimeout: f => { f(); }, setInterval: (f, every) => { timers.push({ f, every, at: now + every }); },
    window: { open: (...a) => opened.push(a) }, localStorage: kept.blocked ? { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } } : { getItem: k => store[k] ?? null, setItem: (k, v) => { if (store.full) throw new Error("full"); store[k] = String(v); } },
    document: { title: "", body, visibilityState: "visible", get activeElement() { return active || body; }, getElementById: i => { if (!ids[i]) throw new Error("no element " + i); return ids[i]; }, createElement: t => new Node(t),
      querySelectorAll: () => Object.values(ids).flatMap(n => [...n.all("a"), ...n.all("button")]), addEventListener: (k, f) => { listeners[k] = f; } },
    fetch: async (url, options = {}) => {
      calls.push({ at: now, url, method: options.method || "GET", headers: Object.keys(options.headers || {}), credentials: options.credentials, ends: options.signal instanceof AbortSignal });
      const a = github(url, now);
      if (a === "down") throw new TypeError("network");
      return { ok: a.status === undefined || a.status < 300, status: a.status || 200, headers: { get: k => (a.headers || {})[k] ?? null }, json: async () => { if (a.text) throw new SyntaxError("not JSON"); return JSON.parse(JSON.stringify(a.body)); } };
    } });
  vm.runInContext("Math.random = () => 0", context);
  for (const f of ["model.js", "page.js"]) vm.runInContext(fs.readFileSync(path.join(BOARD, f), "utf8"), context);
  const settle = async () => { for (let i = 0; i < 60; i++) await null; };
  return { focus: () => active, ids, calls, opened, store, settle, listeners, text: i => ids[i].textContent, state: () => ids.banner.className, now: () => now,
    due: end => Math.min(...timers.map(x => x.at).filter(at => at <= end)), set: t => { now = t; },
    async run() { for (const x of timers.filter(x => x.at <= now)) { x.at = now + x.every; x.f(); await settle(); } },
    async pass(minutes, each) { await module.exports.together([this], minutes, each); },
    async sleep(minutes) { now += minutes * 60000; for (const t of timers) t.at = now + t.every; } };
};

// Several pages of one browser, with one clock. `each` is called every minute.
module.exports.together = async (pages, minutes, each) => {
  for (let m = 0; m < minutes; m++) {
    const end = pages[0].now() + 60000;
    for (let t; Number.isFinite(t = Math.min(...pages.map(p => p.due(end))));) { pages.forEach(p => p.set(t)); for (const p of pages) await p.run(); }
    pages.forEach(p => p.set(end));
    if (each) await each(m);
  }
};
