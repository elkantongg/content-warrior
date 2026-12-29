// What the dashboard says, worked out from GitHub's records only. Pure: no network, no page. Tested in office/test_office.py with node.
"use strict";
const Board = (() => {
  const TEAM = [
    ["project-lead", "ACE", "Project Lead & Chief of Staff"], ["developer", "NEO", "Lead Developer"], ["qa-engineer", "ECHO", "Quality Assurance Engineer"],
    ["systems-architect", "ORION", "Systems Architect"], ["ui-ux-designer", "LUNA", "UI/UX & Design Director"], ["product-strategist", "NOVA", "Product Strategist"],
    ["security-cost-auditor", "GHOST", "Security & Cost Auditor"], ["operations", "PULSE", "Operations Manager"]];
  const STATES = {
    working: "Actively executing an assignment: a record from the last 30 minutes says so.",
    testing: "Running tests, by a record from the last 30 minutes.",
    reviewing: "Conducting independent verification.",
    waiting: "The next step depends on another agent, a cloud run starting, or you. Marked planned where only the task's text names the part.",
    completed: "Delivered proof of finished work within the last hour.",
    available: "Every record was read just now, and none gives an assignment.",
    recovering: "A run was restarted by recovery and has not reported yet.",
    blocked: "Unable to continue assigned work without a decision.",
    quota: "The office has used its own share of runs. The plan's real allowance cannot be read here.",
    unverified: "Current activity cannot be verified: silent for over 30 minutes, records not read in the last 7 minutes, or not enough of them.",
    stalled: "Silent for so long that recovery will restart or block the task."};
  const WORDS = { quota: "quota-limited", unverified: "unknown" }, word = s => WORDS[s] || s;  // one word for each state, in the room, the panel, the briefing and the legend
  const DUTY = {
    "project-lead": "Takes up each task, briefs the others, checks what they deliver and hands over the result. The only one who gives out work.", "developer": "Writes one task's change with its tests and opens the pull request.",
    "qa-engineer": "Checks each change independently against criteria fixed beforehand. Never repairs, only passes or fails.", "systems-architect": "Rules on architecture, scale and the order in which parts fit together, when a task depends on it.",
    "ui-ux-designer": "Owns the look and interaction of this office and checks how usable the product's pages are.", "product-strategist": "Keeps the work in line with your vision and requirements, and says what comes first.",
    "security-cost-auditor": "Watches security, exposure, spending and use of resources.", "operations": "Watches queue, runs, recovery and notices, and reports the facts."};
  const DOING = ["working", "testing", "reviewing", "waiting", "blocked", "done"], LAST = 60;  // what `control.py work` may record; how long a finished piece is shown as completed
  const FRESH = 30, RECENT = 24 * 60, OLD_PAGE = 7, SKEW = 2, LONGEST = 4000, BOT = "github-actions[bot]";
  const CHECKERS = ["qa-engineer", "security-cost-auditor"], LEAD = "project-lead", STAGES = { testing: "testing", checking: "reviewing" };
  const name = k => (TEAM.find(t => t[0] === k) || [])[1] || "Unknown agent";
  const mins = (now, t) => (now - new Date(t).getTime()) / 60000;
  const parsed = t => typeof t === "string" && Number.isFinite(Date.parse(t));
  const span = m => { m = Math.max(0, Math.floor(m)); return m < 60 ? m + " min" : m < 2880 ? Math.floor(m / 60) + " h " + m % 60 + " min" : Math.floor(m / 1440) + " days"; };
  const ago = (now, t) => { const m = mins(now, t); return !Number.isFinite(m) ? "at an unknown time" : m < -SKEW ? "dated in the future" : span(m) + " ago"; };
  const line = (s, n = 180) => { s = String(s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "…" : s; };

  // One state of the claim, or null when it does not have the shape that office/control.py writes.
  function record(c) {
    try {
      const s = JSON.parse(c.commit.message), list = x => x === undefined || (Array.isArray(x) && x.every(parsed));
      const ok = parsed(s.at) && list(s.claims) && (s.note === undefined || typeof s.note === "string") && (s.stage === undefined || typeof s.stage === "string")
        && (s.state === "free" || (s.state === "held" && Number.isInteger(s.issue) && typeof s.agent === "string"));
      return ok ? { ...s, url: c.html_url } : null;
    } catch { return null; }
  }

  // Work outside the queue: a comment that office/control.py `work` wrote and renews. Its time is GitHub's, not the writer's. Only the first line counts: a cloud session adds a footer. Anything of another shape is left out.
  function work(c) {
    try {
      const w = JSON.parse(c.body.split("\n")[0].slice("OFFICE-WORK ".length));
      return TEAM.some(t => t[0] === w.agent) && DOING.includes(w.state) && typeof w.note === "string" && parsed(c.updated_at) ? { agent: w.agent, state: w.state, note: line(w.note), n: +c.issue_url.split("/").pop(), at: c.updated_at, since: c.created_at, url: c.html_url } : null;
    } catch { return null; }
  }

  // What a task or pull request is about and what it is for, in the words of its own text. Only the founder's account writes these.
  const part = (body, words) => { const m = new RegExp("^(?:\\*\\*(?:" + words + ")\\.?\\*\\*[ .:]*|(?:" + words + "): +)(\\S.*)$", "m").exec(String(body || "").replace(/\r/g, "")); return m ? plain(m[1]) : ""; };
  const plain = s => line(String(s).replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[`*]/g, ""), 260);
  // Who a task's text names: its Lead line, and those in front of "pass the exact commit".
  const call = w => (TEAM.find(t => t[1] === w) || [])[0];
  function named(body) {
    const b = String(body || "").replace(/\r/g, ""), lead = /^(?:\*\*Lead:?\*\*|Lead:) *([A-Z]+)/m.exec(b), pass = /([^.\n]*)\bpass(?:es)? the exact commit/.exec(b);
    return { lead: (lead && call(lead[1])) || "", checkers: pass ? (pass[1].match(/\b[A-Z]{3,}\b/g) || []).map(call).filter(Boolean) : [] };
  }
  const opening = body => plain(String(body || "").split(/\r?\n/).find(x => x.length > 30 && /^[A-Za-z*`]/.test(x) && !/^(Objective: #|Stream: |Files: |Details: )/.test(x)) || "");

  // Only what the page needs (it is also kept in the browser), and only from accounts that count: the founder's account (agents write through it) and GitHub's own.
  function slim(raw, cfg) {
    const mine = x => x.user && x.user.login === cfg.founder;
    const lock = raw.lock.map(record);
    return {
      lock: lock.filter(Boolean), broken: lock.length > 0 && !lock[0],
      issues: raw.issues.filter(i => mine(i) && !i.pull_request).map(i => ({ n: i.number, title: i.title, url: i.html_url, open: i.state === "open", closed: i.closed_at, labels: i.labels.map(l => l.name), about: part(i.body, "Goal|Scope|The defect"), why: part(i.body, "For|Why"), ...named(i.body) }))
        .filter(i => i.labels.includes("cw:task")),
      pulls: raw.pulls.filter(p => mine(p) && /^(claude\/cw-task-|office\/)/.test(p.head.ref)).map(p => ({ n: p.number, title: p.title, url: p.html_url, ref: p.head.ref, open: p.state === "open", draft: p.draft, at: p.created_at, merged: p.merged_at, sha: p.head.sha || "", about: opening(p.body), why: part(p.body, "For|Why|Goal"), goal: +(/^Objective: #(\d+)\s*$/m.exec(String(p.body || "").replace(/\r/g, "")) || [0, 0])[1] })),
      work: raw.comments.filter(c => mine(c) && c.body.startsWith("OFFICE-WORK ")).map(work).filter(Boolean),
      since: raw.comments.length < 100 ? "" : raw.comments[raw.comments.length - 1].updated_at,  // the list is ordered by last change: what changed before this was not read
      comments: raw.comments.filter(c => mine(c) || (c.user && c.user.login === BOT)).filter(c => /^(CW-[A-Z]+|GHOST (PASS|FAIL))\b/.test(c.body) || (c.user.login === BOT && /^@\S+ (recovery|this task is blocked)/.test(c.body)))
        .map(c => ({ at: c.created_at, url: c.html_url, n: +c.issue_url.split("/").pop(), bot: c.user.login === BOT, edited: !!c.updated_at && c.updated_at !== c.created_at, body: line(c.body, 400) })),
      runs: raw.runs.map(r => ({ event: r.event, conclusion: r.conclusion, at: r.updated_at }))};
  }

  // The last record of each person on each task or pull request outside the queue. A closed one is over, whatever the record says; one that nobody renewed for a day was abandoned.
  function direct(d, now) {
    const last = {};
    for (const w of [...(d.work || [])].sort((a, b) => Date.parse(a.at) - Date.parse(b.at))) last[w.agent + w.n] = w;
    const shut = n => d.pulls.some(p => p.n === n && !p.open) || d.issues.some(i => i.n === n && !i.open);
    return Object.values(last).filter(w => shut(w.n) || w.state === "done" || mins(now, w.at) < RECENT).map(w => shut(w.n) ? { ...w, state: "done" } : w).sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  }
  const fresh = (w, now) => w.state !== "done" && mins(now, w.at) < FRESH && mins(now, w.at) >= -SKEW;

  // Is this the founder's turn? A pull request: ECHO passed its present commit, never failed it, and nobody is recorded at work on it.
  function ready(p, d, now) {
    const said = d.comments.filter(c => !c.bot && !c.edited && c.n === p.n && /^CW-QA (PASS|FAIL)\b/.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    const failed = d.comments.some(c => { const f = /^CW-QA FAIL ([0-9a-f]{10,40})\b/.exec(c.body); return !c.bot && c.n === p.n && f && p.sha.startsWith(f[1]); });  // the gate refuses such a commit too
    const own = /^CW-QA PASS ([0-9a-f]{10,40})\b/.exec(said ? said.body : "");
    return !!own && !failed && !!p.sha && p.sha.startsWith(own[1]) && !direct(d, now).some(w => w.n === p.n && fresh(w, now));
  }
  // A task in review: GitHub's account asked the founder, or an hour went by, or its result is older than what was read. Before that the gate may still merge it.
  function asked(i, d, now) {
    const own = d.comments.filter(c => c.n === i.n), result = own.filter(c => !c.bot && /^CW-RESULT review\b/.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    return !result || mins(now, result.at) >= LAST || own.some(c => c.bot && /^CW-NOTICE\b/.test(c.body) && Date.parse(c.at) >= Date.parse(result.at));
  }

  const has = (i, label) => i.open && i.labels.includes(label);
  const order = (a, b) => b.labels.includes("cw:first") - a.labels.includes("cw:first") || a.n - b.n;

  function office(d, cfg, now, readAt, sure) {
    const L = cfg.limits, s = d.lock[0], of = x => d.issues.filter(i => has(i, x)).sort(order);
    const go = of("cw:go"), active = of("cw:active"), queued = of("cw:queued"), review = of("cw:review"), blocked = of("cw:blocked");
    const seen = d.runs.find(r => ["schedule", "workflow_dispatch"].includes(r.event) && ["success", "skipped"].includes(r.conclusion));
    const off = !!seen && seen.conclusion === "skipped";
    const say = (state, title, text) => ({ now, state, title, text, go, active, queued, review, blocked, off });
    if (mins(now, readAt) > OLD_PAGE) return say("unverified", "Not up to date", "GitHub was last read " + span(mins(now, readAt)) + " ago. What is shown below may have changed.");
    if (d.broken) return say("unverified", "Unreadable record", "The newest entry of the office's record cannot be read. What is shown below is older.");
    if (!s) return say("unverified", "No record", "The office's record could not be found.");
    if (mins(now, s.at) < -SKEW) return say("unverified", "Wrong date", "The newest record is dated in the future, so it proves nothing. Check the clock of this device.");
    if (s.state === "held") {
      if (sure) return say("unverified", "Contradictory record", "A run holds task #" + s.issue + ", but GitHub has not listed that task as active for two readings.");
      const idle = mins(now, s.at), t = "Task #" + s.issue + ". Last sign of life " + span(idle) + " ago.";
      if (idle >= L.stale_min) return say("stalled", "Stalled", t + " Recovery restarts it once, then blocks it.");
      if (idle >= FRESH) return say("unverified", "Working, not confirmed lately", t + " This happens during long tests.");
      return say("working", "Working", t);
    }
    if (off) return say("idle", "Switched off", "The office's switch was off at the last recovery check.");
    if (active.length && !sure) return say("waiting", "Between two tasks", "A run has ended or is just beginning. The next reading shows which.");
    if (active.length) return say("unverified", "Interrupted", "Task #" + active[0].n + " is marked as active but no run holds it. Recovery restarts it.");
    const full = L.runs.map(([h, n]) => [h, n, (s.claims || []).filter(t => mins(now, t) < h * 60).sort()]).filter(([, n, c]) => c.length >= n)
      .map(([h, n, c]) => [Date.parse(c[c.length - n]) + h * 3600000, h, n]).sort((a, b) => b[0] - a[0])[0];
    if (full && (go.length || queued.length)) return say("quota", "Quota-limited", full[2] + " runs in " + full[1] + " hours are used. Next start from " + new Date(full[0]).toLocaleString("en-GB", { timeZone: "Asia/Singapore", dateStyle: "medium", timeStyle: "short" }) + " Singapore time.");
    if (go.length) {
      const k = (s.kicks || {})[go[0].n];
      return k && k.n > 0 ? say("unverified", "Start not taken up", "Task #" + go[0].n + " was called " + (k.n + 1) + " times without an answer. Your plan's allowance may be used up; that cannot be read here. It is tried again by itself.")
        : say("waiting", "Starting", "Task #" + go[0].n + " waits for a cloud run to take it up.");
    }
    const yours = review.filter(i => asked(i, d, now)).length;
    if (review.length >= L.open_reviews) return yours ? say("waiting", "Waiting for you", yours + " tasks wait for your decision, so no new one starts.") : say("waiting", "Finished work is being merged", review.length + " finished tasks are with the merge gate.");
    if (queued.length) return say("waiting", "About to start", "Task #" + queued[0].n + " is next. Recovery starts it at its next check.");
    if (blocked.length) return say("blocked", "Blocked", "Nothing is queued and " + blocked.length + " task(s) need a decision.");
    return say("idle", "Idle", yours ? "Nothing is queued. " + yours + " task(s) wait for your decision." : review.length ? "Nothing is queued. " + review.length + " finished task(s) are with the merge gate." : "Nothing is queued.");
  }

  // What goes on beside the queue. Only where the queue itself says nothing is under way; a sign of work without a fresh record is unknown, not idle.
  function beside(o, d) {
    if (!["Idle", "Blocked"].includes(o.title)) return o;
    o = { ...o, queue: { state: o.state, title: o.title, text: o.text } };  // ACE answers for the queue, not for what others do beside it
    const open = direct(d, o.now).filter(w => w.state !== "done"), now = open.filter(w => fresh(w, o.now)), busy = now.filter(w => !["waiting", "blocked"].includes(w.state));
    const say = w => name(w.agent) + " " + w.state + " on #" + w.n;
    if (busy.length) return { ...o, state: "working", title: "Office work", text: "Outside the queue: " + busy.map(say).join(", ") + "." };
    if (now.length) return { ...o, state: "waiting", title: "Office work waits", text: "Outside the queue: " + now.map(say).join(", ") + "." };
    const lost = d.pulls.find(p => p.open && p.ref.startsWith("office/") && !ready(p, d, o.now) && !open.some(w => w.n === p.n));
    if (open.length) return { ...o, state: "unverified", title: "Unknown", text: say(open[0]) + ", last recorded " + ago(o.now, open[0].at) + ". Nobody can say whether it goes on.", lost };
    if (lost) return { ...o, state: "unverified", title: "Unknown", text: "Office pull request #" + lost.n + " is open and not ready, and nobody is recorded at work on it.", lost };
    return o;
  }

  // What does not fit together in one reading, or null. Labels and claim change seconds apart, so only the same misfit in two readings in a row is reported (`sure`).
  function misfit(d) {
    const s = d.lock[0], on = s && d.issues.find(i => s.state === "held" ? i.n === s.issue : has(i, "cw:active"));
    if (!on || d.broken || (s.state === "held" && has(on, "cw:active"))) return null;
    return [s.state, s.run || s.at, on.n, on.open, ...on.labels].join(" ");
  }

  // The one rule for what an employee does (#221, point 3). Room, panel and briefing take nothing else. First match wins.
  // c: what the records say, made once for all eight by facts().
  function facts(d, cfg, now, readAt, sure, trouble, partial) {
    const s = d.lock[0] || {}, held = s.state === "held", at = t => Date.parse(t);
    const task = n => { const p = d.pulls.find(p => p.n === n && p.ref.startsWith("claude/cw-task-")); return p ? +p.ref.slice(15) || n : n; };
    const since = n => { const a = (s.assigned || {})[n]; return a && parsed(a.since) ? a.since : ""; };
    const claimed = (s.claims || []).slice(-1)[0] || "";
    // Where the present assignment of a task began: its record in the claim, else the claim; after a restart the latest claim.
    const start = n => !held || s.issue !== n ? since(n) : (s.attempts || {})[n] > 1 ? claimed : since(n) || claimed;
    const after = (a, b) => !b || at(a) >= at(b);
    const shut = n => d.pulls.some(p => p.n === n && !p.open) || d.issues.some(i => i.n === n && !i.open);
    const records = [
      ...d.lock.filter(r => r.state === "held").map(r => ({ agent: r.agent, n: r.issue, tn: r.issue, at: r.at, url: r.url, note: line(r.note), state: STAGES[r.stage] || "working", queue: true, past: !(held && r.issue === s.issue && r.run === s.run) })),
      ...(d.work || []).map(w => ({ ...w, tn: task(w.n), state: shut(w.n) ? "done" : w.state, past: !after(w.at, start(task(w.n))) }))].sort((a, b) => at(b.at) - at(a.at));
    const made = [], add = (by, n, when, url, more) => { if (TEAM.some(t => t[0] === by) && parsed(when) && after(when, since(n))) made.push({ by, n, tn: n, at: when, url, ...more }); };
    for (const c of d.comments.filter(c => !c.bot)) {
      const report = /^CW-REPORT ([A-Z]+)\b/.exec(c.body), verdict = /^(CW-QA|GHOST) (PASS|FAIL) ([0-9a-f]{10,40})\b/.exec(c.body);
      if (report) add(call(report[1]), task(c.n), c.at, c.url);
      if (verdict) add(verdict[1] === "GHOST" ? "security-cost-auditor" : "qa-engineer", task(c.n), c.at, c.url, { verdict: true, fail: verdict[2] === "FAIL", sha: verdict[3] });
    }
    for (const r of d.lock) if (r.completion && Number.isInteger(r.completion.task)) add(r.completion.by, r.completion.task, r.at, r.completion.link);
    for (const p of d.pulls) {  // the Lead's: the task's pull request, merged or named by the completion record; open alone it proves nothing
      if (!p.ref.startsWith("claude/cw-task-") || !(p.merged || d.lock.some(r => r.completion && r.completion.link === p.url))) continue;
      const i = d.issues.find(i => i.n === +p.ref.slice(15));
      if (i && i.lead) add(i.lead, i.n, p.merged || p.at, p.url);
    }
    made.sort((a, b) => at(b.at) - at(a.at));
    const r = d.lock.findIndex(x => x.state === "free" && /^restart #\d+/.test(x.note || ""));
    const over = r < 0 || d.lock.slice(0, r).some(x => x.state === "held" ? x.note !== "claimed" : /^(#\d|block |free |refused )/.test(x.note || ""));
    const recovery = over ? null : { n: +/#(\d+)/.exec(d.lock[r].note)[1], holder: (d.lock.slice(r).find(x => x.state === "held") || {}).agent };
    const age = t => mins(now, t), ahead = t => age(t) < -SKEW;
    const bad = trouble ? "the last reading failed: " + trouble : (now - readAt) / 60000 > OLD_PAGE ? "GitHub was last read more than " + OLD_PAGE + " minutes ago" : d.broken || !d.lock[0] ? "the claim cannot be read"
      : ahead(s.at) ? "the claim is dated in the future" : sure && held ? "the claim is held for a task that is closed or not active" : "";
    return { d, cfg, now, s, held, records, made, recovery, bad, partial, age, ahead, after, task };
  }

  function status(key, c) {
    const { d, cfg, s, held, records, made, age, ahead } = c, at = t => Date.parse(t), later = (a, b) => !b || at(a) > at(b.at);
    const last = records.find(r => r.agent === key), own = records.find(r => r.agent === key && !r.past);
    const issue = n => d.issues.find(i => i.n === n), say = (state, why, more = {}) => ({ state, why, next: "", n: 0, at: "", url: "", planned: false, ...more });
    const from = r => r ? { n: r.n, at: r.at, url: r.url } : {};
    const names = i => !!i && (i.lead === key || (i.checkers || []).includes(key)), part = held && names(issue(s.issue));
    const counting = made.filter(m => m.by === key && !(part && m.tn !== s.issue)), mine = counting[0];  // on a task that names them, a delivery elsewhere is past work
    // a. nothing can be said
    if (c.bad) return say("unverified", c.bad, from(last));
    if (last && ahead(last.at)) return say("unverified", "own record is dated in the future", from(last));
    if (mine && ahead(mine.at)) return say("unverified", "own delivery is dated in the future", from(mine));
    const recovering = !!c.recovery && (key === LEAD || key === c.recovery.holder);
    if (key === LEAD && held && s.agent !== key && !recovering && !(own && at(own.at) > at(s.at)) && !(mine && at(mine.at) > at(s.at))) return say("waiting", "Waiting for " + name(s.agent), { n: s.issue, at: s.at, url: s.url });
    // b. delivered
    const makes = (who, n) => { const i = issue(n); return i && i.lead ? who === i.lead : !CHECKERS.includes(who) && who !== LEAD; };
    if (mine && later(mine.at, last) && age(mine.at) < LAST && !(mine.fail && records.some(r => r.tn === mine.tn && makes(r.agent, mine.tn) && at(r.at) > at(mine.at))))
      return say("completed", "delivered on #" + mine.n, from(mine));
    const verdict = counting.find(m => m.verdict);
    if (verdict && verdict.fail) {
      const maker = records.find(r => !r.past && r.tn === verdict.tn && makes(r.agent, verdict.tn) && at(r.at) > at(verdict.at));
      if (maker && !(last && at(last.at) > at(maker.at))) return say("waiting", "Waiting for " + name(maker.agent), { next: "check the repair", ...from(maker) });
    }
    const fresh = own && own.state !== "done" && age(own.at) < FRESH;
    // c. only the Lead of a blocked task; ACE where none is named
    const block = d.issues.find(i => i.open && i.labels.includes("cw:blocked") && (i.lead || LEAD) === key);
    if (block && !(fresh && own.tn !== block.n)) return say("blocked", "#" + block.n + " is blocked", { next: "you (the founder) decide", n: block.n, url: block.url });
    // d. a fresh record of their own
    if (fresh && !(recovering && own.note === "claimed")) {
      const check = !CHECKERS.includes(key) && key !== LEAD && records.find(r => !r.past && r.tn === own.tn && CHECKERS.includes(r.agent) && !["done", "waiting", "blocked"].includes(r.state) && at(r.at) > at(own.at));
      return check ? say("waiting", "Waiting for " + name(check.agent), from(own)) : say(own.state, own.note, from(own));
    }
    // e. recovery
    if (recovering) return say("recovering", "#" + c.recovery.n + " is restarted", { next: "a new run takes it up", n: c.recovery.n, at: s.at, url: s.url });
    // f. silent
    if (held && s.agent === key && age(s.at) >= cfg.limits.stale_min) return say("stalled", "no sign of life on #" + s.issue, { next: "recovery restarts it once, then blocks it", n: s.issue, at: s.at, url: s.url });
    if (own && own.state !== "done" && age(own.at) >= FRESH && age(own.at) <= cfg.limits.stale_min) return say("unverified", "the last record is over " + FRESH + " minutes old", from(own));
    // the office's own limit of runs: no employee is named by it, so ACE answers for it
    const labelled = l => d.issues.filter(i => i.open && i.labels.includes(l));
    if (key === LEAD && !held && (labelled("cw:go").length || labelled("cw:queued").length)) {
      const full = cfg.limits.runs.map(([h, n]) => [h, n, (s.claims || []).filter(t => age(t) < h * 60).sort()]).filter(([, n, x]) => x.length >= n).map(([h, n, x]) => [at(x[x.length - n]) + h * 3600000, h, n]).sort((a, b) => b[0] - a[0])[0];
      if (full) return say("quota", "the office's limit of " + full[2] + " runs in " + full[1] + " hours is used", { next: "next start from " + new Date(full[0]).toLocaleString("en-GB", { timeZone: "Asia/Singapore", dateStyle: "medium", timeStyle: "short" }) + " Singapore time" });
    }
    // g. a part that the task's text plans
    const todo = ["cw:active", "cw:go", "cw:review"].flatMap(labelled).filter(names).sort((a, b) => (held && b.n === s.issue) - (held && a.n === s.issue));
    for (const i of todo) {
      const p = d.pulls.find(p => p.ref === "claude/cw-task-" + i.n && (p.open || p.merged)), leads = i.lead === key, review = i.labels.includes("cw:review");
      if (made.some(m => m.by === key && m.tn === i.n && (leads || !p || (!!m.sha && p.sha.startsWith(m.sha))))) continue;
      const whom = held && s.issue === i.n && s.agent !== key ? name(s.agent) : !leads ? name(i.lead || LEAD) : review ? "you (the founder)" : key === LEAD ? "a run to start" : name(LEAD);
      return say("waiting", "Waiting for " + whom, { next: leads ? (review ? "your decision" : "build") : "check the pull request", n: i.n, url: i.url, planned: true });
    }
    // h, i. nothing recorded
    const ended = last && (last.state === "done" || last.past) && !made.some(m => m.by === key && m.tn === last.tn) ? "; #" + last.n + " ended without proof" : "";
    const more = ended ? from(last) : {};
    if (c.partial) return say("unverified", "only the claim's records are known for that moment" + ended, more);
    if (d.since && age(d.since) < RECENT) return say("unverified", "comments do not reach back 24 hours" + ended, more);
    return say("available", "no assignment recorded" + ended, { ...more, ended: !!ended });
  }

  function team(c) {
    const { d } = c;
    return TEAM.map(([key, who, role]) => {
      const x = status(key, c), records = c.records.filter(r => r.agent === key), last = records[0], proof = c.made.find(m => m.by === key);
      const at = proof && (!last || Date.parse(proof.at) > Date.parse(last.at)) ? proof : last;  // last working time: a record or a delivery, whichever is newer
      // Further work of their own that a fresh record shows, beside what the rule named.
      const also = c.bad ? [] : records.filter((r, k) => !r.queue && !r.past && r.state !== "done" && r.n !== x.n && c.age(r.at) < FRESH && c.age(r.at) >= -SKEW && records.findIndex(o => o.n === r.n) === k)
        .map(r => ({ n: r.n, state: r.state, why: r.note, at: r.at, url: r.url }));
      const shown = records.find(r => r.n === x.n && !r.queue), doing = !x.n ? "No assignment" : (d.issues.some(i => i.n === x.n) ? "Task #" : "Office work on #") + x.n;
      return { key, call: who, role, duty: DUTY[key], recent: !!at && mins(c.now, at.at) < RECENT, ...x, doing, stage: shown && x.state === shown.state ? shown.state + ": " + shown.note : x.why, also,
        last: at ? { at: at.at, url: at.url, text: line(at.note || "") } : null };
    });
  }

  const pull = (i, d) => { const all = d.pulls.filter(p => p.ref === "claude/cw-task-" + i.n); return all.find(p => p.merged) || all[0] || null; };

  // What was accomplished: tasks that ended with a merge or as done, and merged office changes that belong to no task. A closed task without either was given up and is no accomplishment.
  // older: entries of the ledger, which was made from all records by the same code; the reading knows only the newest. Who took part is said only by records.
  function history(d, older = []) {
    const out = {}, who = (n, pulls) => {
      const on = x => x === n || pulls.some(p => p.n === x), seen = new Set([...d.lock.filter(s => s.issue === n).map(s => s.agent), ...(d.work || []).filter(w => on(w.n)).map(w => w.agent)]);
      for (const c of d.comments.filter(c => !c.bot && on(c.n))) { const r = /^CW-REPORT ([A-Z]+)\b/.exec(c.body), t = TEAM.find(t => r && t[1] === r[1]); if (t) seen.add(t[0]); if (/^CW-QA (PASS|FAIL)\b/.test(c.body)) seen.add("qa-engineer"); }
      return TEAM.filter(t => seen.has(t[0])).map(t => t[1]);
    };
    const enter = (x, at, pulls, why, about = "") => { out[x.n] = { n: x.n, what: x.title.replace(/^Office: (.)/, (_, c) => c.toUpperCase()), why, about, who: who(x.n, pulls), at, url: x.url, pulls: pulls.map(p => ({ n: p.n, url: p.url, sha: p.sha.slice(0, 10) })) }; };
    for (const i of d.issues) {
      const own = d.pulls.filter(p => p.merged && (p.ref === "claude/cw-task-" + i.n || p.goal === i.n)), last = own.map(p => p.merged).sort().pop();
      if (i.labels.includes("cw:direct") ? !i.open && (own.length || i.labels.includes("cw:done")) : own.length || (!i.open && i.labels.includes("cw:done"))) enter(i, i.closed || last, own, i.why || i.about);
    }
    for (const p of d.pulls) if (p.merged && p.ref.startsWith("office/") && !d.issues.some(i => i.n === p.goal)) enter(p, p.merged, [p], p.why, p.about);
    for (const e of older) { const x = out[e.n]; if (!x) out[e.n] = { ...e, about: String(e.about || "") }; else out[e.n] = { ...x, why: x.why || e.why, about: x.about || String(e.about || ""), who: TEAM.map(t => t[1]).filter(c => x.who.includes(c) || e.who.includes(c)), pulls: [...x.pulls, ...e.pulls.filter(p => !x.pulls.some(q => q.n === p.n))] }; }
    return Object.values(out).filter(e => parsed(e.at)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  }

  // The ledger is a file beside the page. What does not have its shape is left out.
  const ledger = x => (x && Array.isArray(x.entries) ? x.entries : []).filter(e => e && Number.isInteger(e.n) && typeof e.what === "string" && typeof e.why === "string" && parsed(e.at) && Array.isArray(e.who) && e.who.every(w => TEAM.some(t => t[1] === w)) && Array.isArray(e.pulls) && e.pulls.every(p => p && Number.isInteger(p.n) && typeof p.sha === "string"));

  // The history by day, week or month, always in Singapore time (UTC+8, no summer time). A week begins on Monday.
  const SGT = 8 * 3600000, DAY = 86400000, SPANS = ["day", "week", "month"];
  function periods(entries, span) {
    const out = [], date = (n, o) => new Date(n * DAY).toLocaleDateString("en-GB", { timeZone: "UTC", ...o }), full = { day: "numeric", month: "long", year: "numeric" };
    for (const e of entries) {
      const n = Math.floor((Date.parse(e.at) + SGT) / DAY), title = span === "day" ? date(n, full) : span === "week" ? "Week of " + date(n - (n + 3) % 7, full) : date(n, { month: "long", year: "numeric" });
      const last = out[out.length - 1];
      if (last && last.title === title) last.entries.push(e); else out.push({ title, entries: [e] });
    }
    return out;
  }

  // What the whole office is doing, and why nothing is done when that is so. Read from the same people as the room.
  const CAUSE = { "Quota-limited": "The office's share of runs is used", "Start not taken up": "The plan's allowance is probably used up", "Stalled": "Recovery is under way", "Interrupted": "Recovery is under way", "Waiting for you": "Awaiting your decision", "Blocked": "Awaiting your decision",
    "Starting": "The next assignment is starting", "About to start": "The next assignment is starting", "Between two tasks": "One assignment ends, the next begins", "Finished work is being merged": "Waiting for finished work to be merged", "Switched off": "The office is switched off" };
  function brief(d, o, people, wants, past) {
    const s = d.lock[0], find = n => { const p = d.pulls.find(p => p.n === n), i = d.issues.find(i => i.n === (p && p.goal ? p.goal : n)); return i || p || null; };
    const on = s && s.state === "held" && d.issues.find(i => i.n === s.issue), extra = direct(d, o.now).filter(w => w.state !== "done").sort((a, b) => fresh(b, o.now) - fresh(a, o.now))[0];
    const now = on || (extra && find(extra.n)) || (o.lost && find(o.lost.n)) || (o.go[0] || o.active[0]) || null;
    const mine = ({ n, state }) => n ? !!now && (n === now.n || d.pulls.some(p => p.n === n && (p.goal === now.n || p.ref === "claude/cw-task-" + now.n))) : !now || state === "unverified";
    const url = n => ([...d.pulls, ...d.issues].find(x => x.n === n) || {}).url, free = a => a.state === "available" && !a.ended;
    const rows = people.flatMap(a => free(a) && !a.also.length ? [] : [a, ...a.also].map(x => ({ call: a.call, state: x.state, part: x.why, n: x.n, url: url(x.n), at: x.at, proof: x.url, next: x.next || "", planned: !!x.planned })));
    const held = d.issues.filter(i => has(i, "cw:held")).length, idle = o.title === "Idle";
    const cause = now ? "" : idle ? (wants.length ? "Awaiting your decision" : "No eligible assignment is queued") : CAUSE[o.title] || o.title;
    return { title: now ? now.title.replace(/^Office: (.)/, (_, c) => c.toUpperCase()) : cause, url: now ? now.url : null, n: now ? now.n : 0, about: now ? now.about : "", why: now ? now.why || "" : idle && held ? held + (held === 1 ? " task is" : " tasks are") + " on hold until you release " + (held === 1 ? "it" : "them") + "." : "", none: !now,
      people: rows.filter(mine), others: rows.filter(r => !mine(r)),  // whoever is recorded on something else has no part in this objective
      free: people.filter(a => free(a) && !a.also.length).map(a => a.call), last: past[0] || null };
  }

  // Stretches of the claim that began and ended between two readings: past, never present. since: the reading before.
  function between(d, since) {
    const out = [], same = (a, b) => !!a && !!b && a.state === "held" && b.state === "held" && a.run === b.run && a.agent === b.agent && a.issue === b.issue;
    for (let k = 1; k < d.lock.length; k++) {
      if (d.lock[k].state !== "held" || same(d.lock[k - 1], d.lock[k])) continue;  // the newest of an ended stretch
      let first = k;
      while (same(d.lock[first + 1], d.lock[k])) first++;
      const from = d.lock[first].at;
      const goes = d.lock[0].state === "held" && d.lock[k].run === d.lock[0].run;  // of the run that holds the claim: still its present work
      if (!goes && Date.parse(from) > since) out.push({ call: name(d.lock[k].agent), n: d.lock[k].issue, from, to: d.lock[k - 1].at, url: d.lock[k].url });
      k = first;
    }
    return out;
  }

  // What comes next, in the queue's own order. Office packages worked on directly come before it.
  function roadmap(d, o, now) {
    const open = d.issues.filter(i => i.open && i.n !== now.n), of = (what, list) => ({ what, tasks: list.map(i => ({ n: i.n, title: i.title, url: i.url, about: i.why || i.about })) });
    return [of("Next", [...open.filter(i => i.labels.includes("cw:direct") && !i.labels.includes("cw:held")).sort(order), ...[...o.go, ...o.queued].filter(i => i.n !== now.n)]), of("On hold", open.filter(i => i.labels.includes("cw:held")).sort(order))].filter(x => x.tasks.length);
  }

  function timeline(d) {
    const out = [];
    d.lock.forEach((s, k) => {
      const older = d.lock[k + 1];
      if (s.state === "held") out.push({ at: s.at, kind: "Recorded", url: s.url, text: s.note === "claimed" ? "ACE took up task #" + s.issue : name(s.agent) + " on #" + s.issue + (s.stage ? " (" + s.stage + ")" : "") + ": " + line(s.note) });
      else if (s.note && !(older && older.state === "free" && older.note === s.note)) out.push({ at: s.at, kind: "Recorded", url: s.url, text: /^#\d/.test(s.note) ? "ACE handed over " + line(s.note) : (s.note.startsWith("start ") ? "Queue: " : "Recovery: ") + line(s.note) });
    });
    (d.work || []).forEach(w => out.push({ at: w.at, kind: "Recorded", url: w.url, text: name(w.agent) + " on #" + w.n + " (" + w.state + ", since " + new Date(w.since).toISOString().slice(11, 16) + " UTC): " + w.note }));
    d.comments.forEach(c => out.push({ at: c.at, kind: "GitHub", url: c.url, text: "#" + c.n + ": " + line(c.body) }));
    d.pulls.forEach(p => { out.push({ at: p.at, kind: "GitHub", url: p.url, text: "Pull request #" + p.n + " opened: " + line(p.title) }); if (p.merged) out.push({ at: p.merged, kind: "GitHub", url: p.url, text: "Pull request #" + p.n + " merged: " + line(p.title) }); });
    return out.sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  }

  // Only what is the founder's: a decision, a block, a switch. What the office repairs itself stands in the briefing.
  function attention(d, o) {
    const item = (key, text, url, more) => ({ key, text, url, more: more.filter(Boolean) }), told = i => d.comments.find(c => c.n === i.n && /^CW-RESULT/.test(c.body)), again = i => (told(i) || { at: "" }).at, said = i => told(i) ? line(told(i).body.replace(/^CW-RESULT \w+\s*/, ""), 400) : "";
    const steps = p => "Read it, then comment on the pull request: CW-APPROVE " + p.sha + ". When cw-gate is green, choose Squash and merge.";
    return [
      ...o.blocked.map(i => item("blocked:" + i.n + again(i), "Task #" + i.n + " is blocked: " + i.title, i.url, [said(i), "To go on: answer on the task, then take off cw:blocked and add cw:queued. To end it: close the task."])),
      ...o.review.filter(i => asked(i, d, o.now)).map(i => { const p = pull(i, d), open = p && p.open; return item("review:" + i.n + again(i), "Task #" + i.n + " waits for your decision: " + i.title + (p ? " (pull request #" + p.n + ")" : ""), p ? p.url : i.url, [said(i), open ? steps(p) : "Close the task to accept the result, or put cw:queued in place of cw:review to have it done again."]); }),
      ...d.pulls.filter(p => p.open && !p.draft && p.ref.startsWith("office/") && ready(p, d, o.now)).map(p => item("pull:" + p.n + p.sha, "Office pull request #" + p.n + " passed ECHO's check and waits for your decision: " + p.title, p.url, [p.about, steps(p)])),
      ...(o.off ? [item("off", "The office is switched off.", null, ["Nothing starts until CW_OFFICE is on again (GitHub, Settings, Variables)."])] : [])];
  }

  // After a failed reading the older one may still be read, but it proves nothing about now.
  function failed(o, readAt, trouble) {
    const old = o.title === "Not up to date";
    return { ...o, state: "unverified", title: old ? o.title : "Reading failed", text: "The last reading failed: " + trouble + ". " + (old ? o.text : "What is shown below was read " + span(mins(o.now, readAt)) + " ago and may have changed.") };
  }

  // readAt: when GitHub was read; sure: the reading before showed the same misfit; trouble: why the last reading failed.
  function model(d, cfg, now, readAt, sure = false, trouble = "", older = []) {
    const read = beside(office(d, cfg, now, readAt, sure), d), o = trouble ? failed(read, readAt, trouble) : read, people = team(facts(d, cfg, now, readAt, sure, trouble, false)), wants = attention(d, read), done = history(d, older), present = brief(d, o, people, wants, done);
    return { office: o, team: people, attention: wants, queue: [...o.go, ...o.queued], brief: present, history: done, roadmap: roadmap(d, o, present),
      resumed: d.comments.filter(c => c.bot && /^CW-RESUME/.test(c.body)).map(c => ({ key: "resume:" + c.url, text: "The office works again on task #" + c.n + ".", url: c.url })) };
  }

  // Who passed work on to whom: two records in a row of one run that name different agents. Oldest first; `since` leaves out what was already shown.
  function handovers(d, since = 0) {
    return d.lock.map((s, k) => [d.lock[k + 1], s]).filter(([a, b]) => a && a.state === "held" && b.state === "held" && a.run === b.run && a.agent !== b.agent && Date.parse(b.at) > since)
      .map(([a, b]) => ({ from: a.agent, to: b.agent, issue: b.issue, at: b.at, url: b.url })).reverse();
  }

  // The office at an earlier record, for looking back. Labels of that time are not known, so tasks and decisions stay out and only the records of the claim speak.
  function past(d, k, cfg) {
    const s = d.lock[k], now = Date.parse(s.at), then = { ...d, lock: d.lock.slice(k), broken: false, issues: [], pulls: [], comments: [], runs: [], work: [] }, o = office(then, cfg, now, now, false);
    if (s.state !== "held") Object.assign(o, { state: "idle", title: "Between tasks" });
    const own = timeline({ lock: d.lock.slice(k, k + 2), comments: [], pulls: [] }).filter(t => t.at === s.at)[0], before = d.lock[k + 1];
    const pass = before && before.state === "held" && s.state === "held" && before.run === s.run && before.agent !== s.agent ? [before.agent, s.agent] : null;
    return { office: o, team: team(facts(then, cfg, now, now, false, "", true)), attention: null, queue: [], at: s.at, text: own ? own.text : s.state === "held" ? "Task #" + s.issue : "Between tasks", handover: pass };
  }

  function chat(key, words, repo) {
    const call = name(key), text = String(words || "").trim() || "How is the work going, and what do you need from me?";
    if (text.length > LONGEST) return null;  // never cut silently
    const p = call + ", " + text + "\n\n(The founder is speaking to " + call + " of the Claude Project Office. Follow .claude/skills/office/SKILL.md and answer as " + call + ". This chat is the front desk: do not claim or carry out office tasks here.)";
    return "https://claude.ai/code?prompt=" + encodeURIComponent(p) + "&repositories=" + encodeURIComponent(repo);
  }
  return { TEAM, STATES, LONGEST, word, slim, misfit, model, between, handovers, past, history, ledger, periods, SPANS, timeline, chat, ago };
})();
if (typeof module !== "undefined") module.exports = Board;
