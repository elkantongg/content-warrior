// Runs the real private page (office/talk) without a browser, for test_office.py: a small document, a store that several pages share, and a Claude that answers what the test says. No answer here is a genuine one.
"use strict";
const fs = require("fs"), vm = require("vm"), path = require("path"), DIR = path.join(__dirname, "talk"), HTML = fs.readFileSync(path.join(DIR, "index.html"), "utf8");
const CODE = ["talk.js", "app.js"].map(f => new vm.Script(fs.readFileSync(path.join(DIR, f), "utf8"), { filename: f }));
const copy = x => JSON.parse(JSON.stringify(x));

// world: what outlives a page. docs: the store; leases; browser: local storage; say(prompt): Claude's answer or an error thrown; fail(path): the store refuses a write
module.exports.world = () => ({ docs: {}, leases: {}, browser: {}, pages: [], prompts: [], now: Date.parse("2026-12-27T02:00:00Z"), say: () => "words", fail: () => false, db: true, sample: true });
module.exports.open = (world, hash = "", tab = {}) => {
  const ids = {}, subs = [];
  class Node {
    constructor(tag) { this.tag = tag; this.kids = []; this.attrs = {}; this.hidden = this.disabled = false; this.value = this.className = ""; }
    append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; }
    set textContent(t) { this.kids = [String(t)]; } get textContent() { return this.kids.map(k => k instanceof Node ? k.textContent : String(k)).join(""); }
    set innerHTML(_) { throw new Error("no markup"); }
    all(tag) { return this.kids.filter(k => k instanceof Node).flatMap(k => [...(k.tag === tag ? [k] : []), ...k.all(tag)]); }
    setAttribute(k, v) { this.attrs[k] = String(v); } focus() {} setSelectionRange(a) { this.selectionStart = a; }
  }
  for (const m of HTML.matchAll(/<(\w+)[^>]* id="([\w-]+)"/g)) ids[m[2]] = new Node(m[1]);
  const snap = (id, d) => ({ id, exists: d !== undefined, data: () => d && Object.freeze(copy(d)), metadata: { fromCache: false } });
  const inside = p => Object.entries(world.docs).filter(([k]) => k.startsWith(p + "/") && !k.slice(p.length + 1).includes("/")).map(([k, v]) => snap(k.split("/").pop(), v)).sort((a, b) => a.data().at - b.data().at);
  const fire = () => { for (const p of world.pages) for (const s of p.subs) s.f({ docs: inside(s.p), metadata: { fromCache: false } }); };
  const good = p => { if (!p.split("/").every(x => /^[\w.~:@+-]{1,200}$/.test(x))) throw new TypeError("bad path " + p); return p; };
  const db = {
    doc: p => (good(p), { get: async () => snap(p, world.docs[p]), set: async d => { if (world.fail(p)) throw { code: "unavailable" }; world.docs[p] = copy(d); fire(); }, acquire: async ({ holder, ttlMs }) => { const l = world.leases[p]; if (l && l.holder !== holder && l.until > world.now) return { acquired: false }; world.leases[p] = { holder, until: world.now + ttlMs }; world.docs[p] ||= {}; return { acquired: true }; } }),
    collection: p => (good(p), { orderBy() { return this; }, onSnapshot(f) { const s = { p, f }; subs.push(s); Promise.resolve().then(() => subs.includes(s) && f({ docs: inside(p), metadata: { fromCache: false } })); return () => subs.splice(subs.indexOf(s), 1); } }) };
  const ask = async (prompt, o) => { world.prompts.push(prompt); const a = await world.say(prompt, world.prompts.length); if (o.signal && o.signal.aborted) throw { code: "cancelled" }; return a; };
  const sample = async (prompt, o) => { const a = await ask(prompt, o); if (o.onText) o.onText({ text: "Thinking...", delta: "" }), o.onText({ text: a, delta: a }); return { text: a, truncated: false }; };
  sample.json = ask;
  class Clock extends Date { constructor(...a) { a.length ? super(...a) : super(world.now); } static now() { return world.now++; } }
  const storage = box => new Proxy(box, { get: (_, k) => k === "getItem" ? x => box[x] ?? null : k === "setItem" ? (x, v) => { box[x] = String(v); } : k === "removeItem" ? x => { delete box[x]; } : box[k], set: (_, k, v) => { box[k] = String(v); return true; } });
  const context = vm.createContext({ Date: Clock, Intl, JSON, console, AbortController, TextDecoder, encodeURIComponent, setTimeout: () => 0, clearTimeout: () => {}, location: { hash }, innerHeight: 900, scrollY: 0, scrollTo() {}, localStorage: storage(world.browser), sessionStorage: storage(tab), self: { claude: { use: async n => world[n] ? { db, sample }[n] : null } },
    document: { documentElement: { scrollHeight: 900 }, getElementById: i => { if (!ids[i]) throw new Error("no element " + i); return ids[i]; }, createElement: t => new Node(t), createElementNS: (_, t) => new Node(t) } });
  const page = { ids, subs, text: i => ids[i].textContent, settle: async () => { for (let i = 0; i < 400; i++) await null; },
    type(t) { ids.say.value = t; ids.say.selectionStart = t.length; ids.say.oninput(); }, key(k) { ids.say.onkeydown({ key: k, preventDefault() {} }); },
    async send(t) { if (t) this.type(t); ids.send.disabled || ids.compose.onsubmit({ preventDefault() {} }); await this.settle(); }, close() { world.pages.splice(world.pages.indexOf(page), 1); },
    press: (where, words) => { const b = ids[where].all("button").find(x => x.textContent.startsWith(words)); if (!b || b.disabled) throw new Error("no button " + words); return b.onclick(); } };
  world.pages.push(page);
  for (const c of CODE) c.runInContext(context);
  return page;
};
