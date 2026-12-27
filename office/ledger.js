// Makes the ledger of finished work for the office page from GitHub's records: every task, office change, comment and state of the claim, not only the newest that the page can read.
// Runs in cw-board before the page is published. Plain code, no model. Node only. The entries come from Board.history, the same code that the page uses.
"use strict";
const fs = require("fs"), path = require("path"), Board = require("./board/model.js"), cfg = JSON.parse(fs.readFileSync(path.join(__dirname, "office.json"), "utf8"));

async function all(get, address) {  // every page of a list; a page that cannot be read stops everything: half a ledger would be a wrong one
  const out = [];
  for (let n = 1; ; n++) { const part = await get(address + (address.includes("?") ? "&" : "?") + "per_page=100&page=" + n); out.push(...part); if (part.length < 100) return out; }
}

async function make(get, now) {
  const [lock, issues, pulls, comments] = [await all(get, "commits?sha=" + encodeURIComponent(cfg.lock_branch)), await all(get, "issues?state=all&labels=cw:task&creator=" + cfg.founder), await all(get, "pulls?state=closed"), await all(get, "issues/comments?sort=created&direction=desc")];
  return { made: new Date(now).toISOString(), entries: Board.history(Board.slim({ lock, issues, pulls, comments, runs: [] }, cfg)) };
}

module.exports = make;
if (require.main === module) (async () => {
  const get = async address => {
    const r = await fetch("https://api.github.com/repos/" + cfg.repo + "/" + address, { headers: { Accept: "application/vnd.github+json", ...(process.env.GH_TOKEN ? { Authorization: "Bearer " + process.env.GH_TOKEN } : {}) } });
    if (!r.ok) throw new Error("GitHub answered " + r.status + " for " + address);
    return r.json();
  };
  const ledger = await make(get, Date.now());
  fs.writeFileSync(path.join(__dirname, "board", "ledger.json"), JSON.stringify(ledger));
  console.log(ledger.entries.length + " entries");
})().catch(e => { console.error(e.message); process.exit(1); });
