// Runs the real office/board/page.js without a browser, for test_office.py: a small document, a clock that the test moves, and a GitHub that answers what the test says.
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path");
const BOARD = path.join(__dirname, "board"), HTML = fs.readFileSync(path.join(BOARD, "index.html"), "utf8");
const CODE = ["model.js", "scene.js", "page.js"].map(f => new vm.Script(fs.readFileSync(path.join(BOARD, f), "utf8"), { filename: f }));
// One signal for each time limit, never fired: a real one would keep each closed page in memory until its time is over. An answer that takes longer than the limit fails, as with the real one.
const LIMITS = new Map(), MS = new WeakMap();
const limit = ms => { if (!LIMITS.has(ms)) { const s = new AbortController().signal; LIMITS.set(ms, s); MS.set(s, ms); } return LIMITS.get(ms); };

module.exports = function open(start, github, kept = {}) {
  let now = start, active = null;
  const ids = {}, waits = [], frames = [], watched = [], timers = [], calls = [], opened = [], scrolled = [], listeners = {};
  class Node {
    constructor(tag) { this.tag = tag; this.kids = []; this.hidden = this.disabled = false; this.value = this.className = this.title = ""; }
    append(...k) { this.kids.push(...k); }
    replaceChildren(...k) { if (active && ["a", "button", "summary"].some(k => this.all(k).includes(active))) active = null; this.kids = k; }
    set textContent(t) { this.kids = [String(t)]; }
    get textContent() { return this.kids.map(k => k instanceof Node ? k.textContent : String(k)).join(""); }
    all(tag) { return this.kids.filter(k => k instanceof Node).flatMap(k => [...(k.tag === tag ? [k] : []), ...k.all(tag)]); }
    focus() { active = this; }
    setAttribute(k, v) { (this.attrs ||= {})[k] = String(v); if (k === "class") this.className = String(v); }
    getAttribute(k) { return (this.attrs || {})[k] ?? null; }
    insertBefore(k, next) { this.kids = this.kids.filter(x => x !== k); const i = this.kids.indexOf(next); this.kids.splice(i < 0 ? this.kids.length : i, 0, k); }
    addEventListener(k, f) { this["on" + k] = f; }
    querySelector(tag) { return this.all(tag)[0] || null; }
    scrollIntoView() { scrolled.push(this); }
    get style() { return this.look ||= {}; }
  }
  for (const m of HTML.matchAll(/<(\w+)[^>]* id="([\w-]+)"/g)) ids[m[2]] = new Node(m[1]);
  const body = new Node("body"), store = kept, bus = kept.bus ||= [];  // bus: what the tabs of one browser tell each other; kept.tab: a tab whose history entry outlives a reload
  // kept.lag: a message arrives this many milliseconds later, as between real tabs, not in the sender's own step
  class Channel { constructor() { if (kept.mute) throw new Error("blocked"); bus.push(this); } postMessage(m) { const data = JSON.stringify(m), to = bus.filter(c => c !== this); for (const c of to) { const give = () => c.onmessage && c.onmessage({ data: JSON.parse(data) }); if (kept.lag) c.later(give, kept.lag); else give(); } } }
  class Clock extends Date { constructor(...a) { a.length ? super(...a) : super(now); } static now() { return now; } }
  const context = vm.createContext({
    Date: Clock, JSON, URL, TextEncoder, AbortSignal: { timeout: limit }, console, crypto: { randomUUID: () => "tab" + String(kept.tabs = (kept.tabs || 0) + 1).padStart(5, "0") }, encodeURIComponent, setTimeout: (f, ms) => { waits.push({ f, at: now + (ms || 0) }); return waits[waits.length - 1]; }, clearTimeout: w => { const i = waits.indexOf(w); if (i >= 0) waits.splice(i, 1); }, performance: { now: () => now }, requestAnimationFrame: f => { frames.push(f); return frames.length; }, setInterval: (f, every) => { timers.push({ f, every, at: now + every }); },
    navigator: kept.locks ? { locks: { request: async (name, o, f) => { if (kept.locks.held) return f(null); kept.locks.held = true; try { return await f({ name }); } finally { kept.locks.held = false; } } } } : {},
    BroadcastChannel: Channel, history: { state: kept.tab ? kept.tab.state || null : null, replaceState(s) { this.state = JSON.parse(JSON.stringify(s)); } }, window: { open: (...a) => opened.push(a), matchMedia: q => ({ matches: q.includes("max-width") ? !!kept.narrow : !!kept.calm }), IntersectionObserver: 1 }, IntersectionObserver: class { constructor(f) { watched.push(f); } observe() {} }, localStorage: kept.blocked ? { getItem() { throw new Error("blocked"); }, setItem() { throw new Error("blocked"); } } : { getItem: k => store[k] ?? null, removeItem: k => { delete store[k]; }, setItem: (k, v) => { if (store.full || kept.room !== undefined && Object.entries(store).reduce((n, [x, y]) => n + (x !== k && typeof y === "string" ? x.length + y.length : 0), k.length + String(v).length) > kept.room) throw new Error("full"); store[k] = String(v); } },
    document: { title: "", body, visibilityState: "visible", get activeElement() { return active || body; }, getElementById: i => { if (!ids[i]) throw new Error("no element " + i); return ids[i]; }, createElement: t => new Node(t), createElementNS: (_, t) => new Node(t),
      querySelectorAll: q => q.startsWith("main ") || q.includes("details") ? Object.values(ids).flatMap(n => (q.includes("details") ? ["details"] : ["a", "button", "summary"]).flatMap(k => n.all(k))) : q.split(", ").flatMap(x => { const [id, tag] = x.slice(1).split(" "); return ids[id].all(tag); }), addEventListener: (k, f) => { listeners[k] = f; } },
    fetch: async (url, options = {}) => {
      const file = { "ledger.json": "ledger", "ledger-older.json": "older" }[url], there = kept[file];  // beside the page: no call to GitHub
      if (file) return { ok: !!there, status: there ? 200 : 404, headers: { get: () => null }, json: async () => JSON.parse(JSON.stringify(there)) };
      calls.push({ at: now, url, method: options.method || "GET", headers: Object.keys(options.headers || {}), credentials: options.credentials, ends: options.signal instanceof AbortSignal });
      const a = github(url, now);
      if (a.slow) {  // a.slow: the answer takes so many milliseconds of page time; `pass` and `seconds` move it on
        const most = MS.get(options.signal) ?? Infinity;
        await new Promise(done => waits.push({ f: done, at: now + Math.min(a.slow, most) }));
        if (a.slow > most) throw new TypeError("timed out");
      }
      if (a === "down") throw new TypeError("network");
      return { ok: a.status === undefined || a.status < 300, status: a.status || 200, headers: { get: k => (a.headers || {})[k] ?? null }, json: async () => { if (a.text) throw new SyntaxError("not JSON"); return JSON.parse(JSON.stringify(a.body)); } };
    } });
  Channel.prototype.later = (f, ms) => waits.push({ f, at: now + ms });
  vm.runInContext("Math.random = () => 0", context);
  for (const c of CODE) c.runInContext(context);
  const chan = () => vm.runInContext("line", context);
  const settle = async () => { for (let i = 0; i < 60; i++) await null; };
  return { frames, waits, watched, document: context.document, scene: () => vm.runInContext("scene", context), where: () => Object.fromEntries(Object.values(vm.runInContext("scene", context).person).map(p => [p.key, [+p.x.toFixed(2), +p.y.toFixed(2), p.node.className, p.tag.textContent]])),
    async seconds(n) { for (let t = 0; t < n * 20; t++) { now += 50; for (const f of frames.splice(0)) f(now); for (const w of waits.filter(w => w.at <= now)) { waits.splice(waits.indexOf(w), 1); w.f(); } await settle(); } },
    focus: () => active, close: () => { bus.splice(0, bus.length, ...bus.filter(c => c !== chan())); if (kept.tab) kept.tab.state = context.history.state; }, kept: () => JSON.stringify(context.history.state), ids, calls, opened, scrolled, store, settle, listeners, text: i => ids[i].textContent, state: () => ids.banner.className, now: () => now,
    due: end => Math.min(...timers.map(x => x.at).concat(waits.map(w => w.at)).filter(at => at <= end)), set: t => { now = t; },
    async run() { for (const x of timers.filter(x => x.at <= now)) { x.at = now + x.every; x.f(); await settle(); } for (const w of waits.filter(w => w.at <= now)) if (waits.includes(w)) { waits.splice(waits.indexOf(w), 1); w.f(); await settle(); } },
    async pass(minutes, each) { await module.exports.together([this], minutes, each); },
    async sleep(minutes) { now += minutes * 60000; for (const t of timers) t.at = now + t.every; waits.length = 0; } };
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
