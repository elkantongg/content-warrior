// Draft for office assignment 4, made before the build. Constructed records only; not used by the page.
// Point 3 of assignment 4. Pure. Input as Board.model's: d = Board.slim(...), plus cfg, now, readAt, sure, trouble.
// Needs two fields slim does not keep yet on each issue: lead and checkers (see roles).
"use strict";
const NAME = { "project-lead": "ACE", developer: "NEO", "qa-engineer": "ECHO", "systems-architect": "ORION", "ui-ux-designer": "LUNA", "product-strategist": "NOVA", "security-cost-auditor": "GHOST", operations: "PULSE" };
const KEY = Object.fromEntries(Object.entries(NAME).map(([k, v]) => [v, k]));
const CHECKERS = ["qa-engineer", "security-cost-auditor"], STAGE = { testing: "testing", checking: "reviewing" };

// Who a task's text names: the Lead line, and the "... pass the exact commit" line.
function roles(body) {
  const lead = /^(?:\*\*Lead:?\*\*|Lead:) *([A-Z]+)/m.exec(body || ""), line = /^.*pass the exact commit.*$/m.exec(body || "");
  return { lead: (lead && KEY[lead[1]]) || "", checkers: line ? (line[0].match(/[A-Z]{3,}/g) || []).map(w => KEY[w]).filter(Boolean) : [] };
}

function status(key, d, cfg, now, readAt, sure = false, trouble = "") {
  const age = t => (now - Date.parse(t)) / 60000, ahead = t => age(t) < -2;  // 2 min clock skew, as SKEW in model.js
  const say = (state, why, x = {}) => ({ state, why, ...x });
  const s = d.lock[0] || {};

  // a. sources and claim (told with the own last record's time, so kept until the records are read)
  const bad = trouble || ((now - readAt) / 60000 > 7 && "read more than 7 minutes ago") || ((d.broken || !d.lock[0]) && "the claim cannot be read") || (ahead(s.at) && "the claim is dated in the future") || (sure && s.state === "held" && "the claim is held for a task that is closed or not active");
  const held = s.state === "held", task = n => { const p = d.pulls.find(p => p.n === n && p.ref.startsWith("claude/cw-task-")); return p ? +p.ref.split("-").pop() : n; };
  const since = n => ((s.assigned || {})[n] || {}).since, start = held && (since(s.issue) || (s.claims || []).slice(-1)[0]);
  const after = (a, b) => !b || Date.parse(a) >= Date.parse(b);

  // own evidence: claim records (present: held task, this assignment) and work records
  const claims = d.lock.filter(r => r.state === "held").map(r => ({ agent: r.agent, n: r.issue, at: r.at, url: r.url, note: r.note, state: STAGE[r.stage] || "working", past: !(held && r.issue === s.issue && after(r.at, start)) }));
  const records = [...claims, ...d.work.map(w => ({ ...w, past: !after(w.at, since(w.n)) }))].sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  const newest = (k, n) => records.find(r => r.agent === k && !r.past && (n === undefined || r.n === n));
  const own = newest(key), last = records.find(r => r.agent === key);
  const x = r => r ? { n: r.n, at: r.at, url: r.url, task: r.note } : {};
  if (bad) return say("unknown", bad, x(last));
  if (own && ahead(own.at)) return say("unknown", "own record is dated in the future", x(own));

  // deliveries
  const made = [];
  for (const c of d.comments.filter(c => !c.bot)) {
    const r = /^CW-REPORT ([A-Z]+)\b/.exec(c.body), v = /^(CW-QA|GHOST) (PASS|FAIL) ([0-9a-f]{10,40})\b/.exec(c.body);  // slim must keep "GHOST ..." too
    if (r && KEY[r[1]]) made.push({ by: KEY[r[1]], n: task(c.n), at: c.at, url: c.url });
    if (v) made.push({ by: v[1] === "GHOST" ? "security-cost-auditor" : "qa-engineer", n: task(c.n), at: c.at, url: c.url, fail: v[2] === "FAIL", sha: v[3] });
  }
  for (const r of d.lock) if (r.completion) made.push({ by: r.completion.by, n: r.completion.task, at: r.at, url: r.completion.link });
  const linked = p => d.lock.some(r => r.completion && r.completion.link === p.url);
  for (const p of d.pulls) {
    if (!p.ref.startsWith("claude/cw-task-") || !(p.merged || linked(p))) continue;
    const n = task(p.n), i = d.issues.find(i => i.n === n);
    if (i && i.lead) made.push({ by: i.lead, n, at: p.merged || p.at, url: p.url });
  }
  const part = held && d.issues.some(i => i.n === s.issue && (i.lead === key || (i.checkers || []).includes(key)));
  const mine = made.filter(m => m.by === key && after(m.at, since(m.n)) && !(part && m.n !== s.issue)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
  if (mine && ahead(mine.at)) return say("unknown", "own delivery is dated in the future", { n: mine.n, at: mine.at });

  if (key === "project-lead" && held && s.agent !== key && !(own && after(own.at, s.at)) && !(mine && after(mine.at, s.at)))
    return say("waiting", "for " + NAME[s.agent] + " on #" + s.issue, { n: s.issue });

  // b. delivery newer than own last record
  if (mine && (!last || Date.parse(mine.at) > Date.parse(last.at))) {
    const maker = mine.fail && records.find(r => r.n === mine.n && !r.past && !CHECKERS.includes(r.agent) && r.agent !== "project-lead" && Date.parse(r.at) > Date.parse(mine.at));
    if (!maker && age(mine.at) < 60) return say("completed", "delivered on #" + mine.n, { n: mine.n, at: mine.at, url: mine.url });
  }
  if (CHECKERS.includes(key)) {
    const f = made.filter(m => m.by === key && m.fail && after(m.at, since(m.n)))[0];
    const i = f && d.issues.find(i => i.n === f.n), maker = i && i.lead && newest(i.lead, f.n);
    if (maker && Date.parse(maker.at) > Date.parse(f.at) && !(own && own.n === f.n && Date.parse(own.at) > Date.parse(maker.at)))
      return say("waiting", "for " + NAME[i.lead] + " to repair #" + f.n, { n: f.n });
  }

  const fresh = own && own.state !== "done" && age(own.at) < 30;

  // c. Lead of a blocked task
  const block = d.issues.find(i => i.open && i.labels.includes("cw:blocked") && (i.lead || "project-lead") === key);
  if (block && !(fresh && own.n !== block.n)) return say("blocked", "#" + block.n + " is blocked: you (the founder) decide", { n: block.n });

  // e before d for a bare "claimed" note, else e can never hold for ACE
  const k = d.lock.findIndex(r => r.state === "free" && /^restart #/.test(r.note || ""));
  const recovering = k >= 0 && !d.lock.slice(0, k).some(r => r.state === "held" && r.note !== "claimed")
    && (key === "project-lead" || key === (d.lock.slice(k).find(r => r.state === "held") || {}).agent);

  // d. fresh own record
  if (fresh && !(recovering && own.note === "claimed")) {
    const check = !CHECKERS.includes(key) && key !== "project-lead" && records.find(r => !r.past && r.n === own.n && CHECKERS.includes(r.agent) && Date.parse(r.at) > Date.parse(own.at));
    if (check) return say("waiting", "for " + NAME[check.agent] + " on #" + own.n, x(own));
    return say(own.state, "#" + own.n + ": " + own.note, x(own));
  }
  if (recovering) { const n = +/#(\d+)/.exec(d.lock[k].note)[1]; return say("recovering", "#" + n + " is restarted", { n }); }

  // f. silent
  if (held && s.agent === key && age(s.at) >= 60) return say("stalled", "no sign of life on #" + s.issue, { n: s.issue, at: s.at, url: s.url });
  if (own && own.state !== "done" && age(own.at) >= 30 && age(own.at) <= 60) return say("unknown", "last record on #" + own.n + " is old", x(own));

  // the office's own limit of runs (the text names no employee: ACE here)
  const labelled = l => d.issues.filter(i => i.open && i.labels.includes(l));
  if (key === "project-lead" && !held && (labelled("cw:go").length || labelled("cw:queued").length) && cfg.limits.runs.some(([h, n]) => (s.claims || []).filter(t => age(t) < h * 60).length >= n))
    return say("quota", "the office's limit of runs is used");

  // g. planned part
  for (const i of ["cw:active", "cw:go", "cw:review"].flatMap(labelled)) {
    const lead = i.lead === key;
    if (!lead && !(i.checkers || []).includes(key)) continue;
    const p = d.pulls.find(p => p.ref === "claude/cw-task-" + i.n && (p.open || p.merged));
    if (made.some(m => m.by === key && m.n === i.n && after(m.at, since(i.n)) && (!m.sha || (p && p.sha.startsWith(m.sha))))) continue;
    const who = held && s.agent !== key ? s.agent : lead ? "project-lead" : i.lead || "project-lead";
    return say("waiting", "for " + NAME[who] + " on #" + i.n + "; next: " + (lead ? "build" : "check") + " (planned)", { n: i.n, planned: true });
  }

  // h, i
  const ended = last && !made.some(m => m.by === key && m.n === last.n) ? "; #" + last.n + " ended without proof" : "";
  if (d.since && age(d.since) < 24 * 60) return say("unknown", "comments do not reach back 24 hours");
  return say("available", "no assignment recorded" + ended, ended ? x(last) : {});
}
if (typeof module !== "undefined") module.exports = { status, roles };
