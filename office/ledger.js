// Makes the ledger of finished work and of work never closed for the office page from GitHub's records: every task, office change, comment and state of the claim, not only the newest that the page can read.
// Runs in cw-board before the page is published. Plain code, no model. Node only. The entries come from Board.history, the same code that the page uses.
"use strict";
const fs = require("fs"), path = require("path"), Board = require("./board/model.js"), cfg = JSON.parse(fs.readFileSync(path.join(__dirname, "office.json"), "utf8"));

async function all(get, address) {  // every page of a list; a page that cannot be read stops everything: half a ledger would be a wrong one
  const out = [];
  for (let n = 1; ; n++) { const part = await get(address + (address.includes("?") ? "&" : "?") + "per_page=100&page=" + n); out.push(...part); if (part.length < 100) return out; }
}

async function make(get, now) {
  const [lock, issues, pulls, comments] = [await all(get, "commits?sha=" + encodeURIComponent(cfg.lock_branch)), await all(get, "issues?state=all"), await all(get, "pulls?state=all"), await all(get, "issues/comments?sort=created&direction=desc")];
  const data = Board.slim({ lock, issues, pulls, comments, runs: [] }, cfg), open = issues.filter(i => i.state === "open").map(i => i.number);  // GitHub lists pull requests among the issues
  return { made: new Date(now).toISOString(), work: Board.unclosed(data, cfg, open), entries: Board.history(data) };
}

// The page's first load stays small however long the history is: ledger.json takes the newest entries up to CAP bytes, the older file the rest.
// grants: office/grants.json as checked out from main; unread, it is left out, and the page asks for the permission as before.
const CAP = 11000, bytes = x => Buffer.byteLength(JSON.stringify(x));
function split({ made, work, entries }, grants) {
  const first = { made, grants, more: entries.length, left: work.length, work: [], entries: [] };
  if (bytes(first) > CAP) delete first.grants;
  let size = bytes(first);
  const fill = (to, from) => { for (const x of from) { if (size + bytes(x) + 1 > CAP) break; size += bytes(x) + 1; to.push(x); } };
  fill(first.work, work);  // first: older entries have a second file, these records have none
  fill(first.entries, entries);
  first.more -= first.entries.length;
  first.left -= first.work.length;
  return { "ledger.json": first, "ledger-older.json": { entries: entries.slice(first.entries.length) } };
}

module.exports = make;
make.split = split;
if (require.main === module) (async () => {
  const get = async address => {
    const r = await fetch("https://api.github.com/repos/" + cfg.repo + "/" + address, { headers: { Accept: "application/vnd.github+json", ...(process.env.GH_TOKEN ? { Authorization: "Bearer " + process.env.GH_TOKEN } : {}) } });
    if (!r.ok) throw new Error("GitHub answered " + r.status + " for " + address);
    return r.json();
  };
  const ledger = await make(get, Date.now());
  let grants;
  try { grants = JSON.parse(fs.readFileSync(path.join(__dirname, "grants.json"), "utf8")); } catch { console.log("grants.json not read"); }
  for (const [file, x] of Object.entries(split(ledger, grants))) fs.writeFileSync(path.join(__dirname, "board", file), JSON.stringify(x));
  console.log(ledger.entries.length + " entries, " + ledger.work.length + " open records");
})().catch(e => { console.error(e.message); process.exit(1); });
