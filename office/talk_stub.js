// Runs the real private page (office/talk) without a browser, for test_office.py: a small document, a store that several pages share, and a Claude that answers what the test says. No answer here is a genuine one.
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path"), DIR = path.join(__dirname, "talk"), HTML = fs.readFileSync(path.join(DIR, "index.html"), "utf8");
const CODE = ["talk.js", "app.js"].map(f => new vm.Script(fs.readFileSync(path.join(DIR, f), "utf8"), { filename: f }));
const copy = x => JSON.parse(JSON.stringify(x));

// world: what outlives a page. docs: the store; leases; locks: names held by open pages; browser: local storage; say(prompt): Claude's answer or an error thrown; fail(path): the store refuses a write
// lag: how many steps the store takes for each call; an own write is seen at once as pending and confirmed, or taken back, only afterwards, as the platform does it
module.exports.world = () => ({ docs: {}, leases: {}, locks: {}, browser: {}, pages: [], prompts: [], now: Date.parse("2026-12-27T02:00:00Z"), lag: 6, say: () => "words", fail: () => false, db: true, sample: true });
module.exports.open = (world, hash = "", tab = {}) => {
  const ids = {}, subs = [], waiting = {}, held = []; let focused = null;
  class Node {
    constructor(tag) { this.tag = tag; this.kids = []; this.attrs = {}; this.hidden = this.disabled = false; this.value = this.className = ""; }
    append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; }
    set textContent(t) { this.kids = [String(t)]; } get textContent() { return this.kids.map(k => k instanceof Node ? k.textContent : String(k)).join(""); }
    set innerHTML(_) { throw new Error("no markup"); }
    all(tag) { return this.kids.filter(k => k instanceof Node).flatMap(k => [...(k.tag === tag ? [k] : []), ...k.all(tag)]); }
    setAttribute(k, v) { this.attrs[k] = String(v); } focus() { focused = this; } setSelectionRange(a) { this.selectionStart = a; }
  }
  for (const m of HTML.matchAll(/<(\w+)[^>]* id="([\w-]+)"/g)) ids[m[2]] = new Node(m[1]);
  const made = i => { const look = n => n.kids.filter(k => k instanceof Node).reduce((f, k) => f || (k.id === i ? k : look(k)), null); return Object.values(ids).reduce((f, n) => f || look(n), null); };
  const step = async () => { for (let i = 0; i < world.lag; i++) await null; };
  const seen = p => p in waiting ? waiting[p] : world.docs[p];
  const snap = (id, d, p) => ({ id, exists: d !== undefined, data: () => d && Object.freeze(copy(d)), metadata: { fromCache: false, hasPendingWrites: p in waiting } });
  const inside = (p, by, down) => [...new Set([...Object.keys(world.docs), ...Object.keys(waiting)])].filter(k => k.startsWith(p + "/") && !k.slice(p.length + 1).includes("/")).map(k => snap(k.split("/").pop(), seen(k), k)).sort((a, b) => by ? (a.data()[by] - b.data()[by]) * (down ? -1 : 1) : a.id < b.id ? -1 : 1);
  const tell = page => { for (const s of [...page.subs]) s.f({ docs: s.read(), metadata: { fromCache: false, hasPendingWrites: Object.keys(page.waiting).length > 0 } }); };
  const good = p => { if (!p.split("/").every(x => /^[\w.~:@+-]{1,200}$/.test(x))) throw new TypeError("bad path " + p); return p; };
  const write = async (p, d) => {
    if (JSON.stringify(d).length > 262144) throw { code: "invalid_argument" };
    waiting[p] = copy(d); tell(page); await step();
    const bad = world.fail(p, d); delete waiting[p];
    if (!bad) world.docs[p] = copy(d);
    for (const x of world.pages) if (!x.deaf || x === page) tell(x);  // deaf: the news of other pages come late
    if (bad) throw { code: "unavailable" };
  };
  const query = (p, by, down) => ({ orderBy: (f, dir) => query(p, f, dir === "desc"), limit: () => query(p, by, down), onSnapshot(f) { const s = { read: () => inside(p, by, down), f }; step().then(() => { if (world.pages.includes(page) && !s.off) { subs.push(s); f({ docs: s.read(), metadata: { fromCache: false, hasPendingWrites: false } }); } }); return () => { s.off = true; if (subs.includes(s)) subs.splice(subs.indexOf(s), 1); }; } });
  const db = { collection: p => query(good(p)), doc: p => (good(p), { get: async () => { await step(); return snap(p, seen(p), p); }, set: d => write(p, d), update: async d => { if (seen(p) === undefined) { await step(); throw { code: "invalid_argument" }; } await write(p, { ...seen(p), ...d }); },
    acquire: async ({ holder, ttlMs }) => { await step(); const l = world.leases[p]; if (l && l.holder !== holder && l.until > world.now) return { acquired: false }; world.leases[p] = { holder, until: world.now + ttlMs }; world.docs[p] ||= {}; return { acquired: true }; } }) };
  const locks = { request: (n, o, f) => new Promise((yes, no) => { const take = () => { world.locks[n] = page; held.push(n); yes(f({})); }; if (!world.locks[n]) return take(); if (o.signal) step().then(() => world.locks[n] ? no({ name: "AbortError" }) : take()); }) };
  const ask = async (prompt, o) => { world.prompts.push(prompt); const a = await world.say(prompt, world.prompts.length); if (o.signal && o.signal.aborted) throw { code: "cancelled" }; return a; };
  const sample = async (prompt, o) => { const a = await ask(prompt, o); if (o.onText) o.onText({ text: "Thinking...", delta: "" }), o.onText({ text: a, delta: a }); return { text: a, truncated: false }; };
  sample.json = ask;
  class Clock extends Date { constructor(...a) { a.length ? super(...a) : super(world.now); } static now() { return world.now++; } }
  const storage = box => new Proxy(box, { get: (_, k) => k === "getItem" ? x => box[x] ?? null : k === "setItem" ? (x, v) => { box[x] = String(v); } : k === "removeItem" ? x => { delete box[x]; } : box[k], set: (_, k, v) => { box[k] = String(v); return true; } });
  const context = vm.createContext({ Date: Clock, Intl, JSON, console, AbortController, TextDecoder, encodeURIComponent, navigator: { locks }, AbortSignal: { timeout: () => ({}) }, setTimeout: () => 0, clearTimeout: () => {}, location: { hash }, innerHeight: 900, scrollY: 0, scrollTo() {}, localStorage: storage(world.browser), sessionStorage: storage(tab), self: { claude: { use: async n => world[n] ? { db, sample }[n] : null } },
    document: { documentElement: { scrollHeight: 900 }, get activeElement() { return focused; }, getElementById: i => ids[i] || made(i), createElement: t => new Node(t), createElementNS: (_, t) => new Node(t) } });
  const page = { ids, subs, waiting, focus: () => focused, hear() { page.deaf = false; tell(page); }, text: i => ids[i].textContent, settle: async () => { for (let i = 0; i < 1500; i++) await null; },
    type(t) { ids.say.value = t; ids.say.selectionStart = t.length; ids.say.oninput(); }, key(k) { ids.say.onkeydown({ key: k, preventDefault() {} }); },
    async send(t) { if (t) this.type(t); ids.send.disabled || ids.compose.onsubmit({ preventDefault() {} }); await this.settle(); }, close() { world.pages.splice(world.pages.indexOf(page), 1); subs.length = 0; for (const n of held) delete world.locks[n]; },
    press: (where, words) => { const b = ids[where].all("button").find(x => x.textContent.startsWith(words)); if (!b || b.disabled) throw new Error("no button " + words); return b.onclick(); } };
  world.pages.push(page);
  for (const c of CODE) c.runInContext(context);
  return page;
};
