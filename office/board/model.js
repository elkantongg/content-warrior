// What the dashboard says, worked out from GitHub's records only. Pure: no network, no page. Tested in office/test_office.py with node.
"use strict";
const Board = (() => {
  const TEAM = [
    ["project-lead", "ACE", "Project Lead & Chief of Staff"], ["developer", "NEO", "Lead Developer"], ["qa-engineer", "ECHO", "Quality Assurance Engineer"],
    ["systems-architect", "ORION", "Systems Architect"], ["ui-ux-designer", "LUNA", "UI/UX & Design Director"], ["product-strategist", "NOVA", "Product Strategist"],
    ["security-cost-auditor", "GHOST", "Security & Cost Auditor"], ["operations", "PULSE", "Operations Manager"]];
  const STATES = {
    working: "Recorded a sign of life in the last 30 minutes.",
    testing: "The same, and the agent recorded that it is running tests or checks.",
    waiting: "Its next step depends on someone else: another agent, a cloud run starting, or you.",
    idle: "Has no work now. Nothing is wrong.",
    blocked: "Its last task cannot continue without a decision.",
    quota: "Quota-limited: the office has used its own share of runs. The real allowance of your plan cannot be read here.",
    unverified: "There is a claim of work but no recent proof: silent for over 30 minutes, a start that nobody took up, or GitHub could not be read.",
    stalled: "Silent for so long that recovery will restart or block the task."};
  const DUTY = {
    "project-lead": "Takes up each task, briefs the others, checks what they deliver and hands over the result. The only one who gives out work.", "developer": "Writes one task's change with its tests and opens the pull request.",
    "qa-engineer": "Checks each change independently against criteria fixed beforehand. Never repairs, only passes or fails.", "systems-architect": "Rules on architecture, scale and the order in which parts fit together, when a task depends on it.",
    "ui-ux-designer": "Owns the look and interaction of this office and checks how usable the product's pages are.", "product-strategist": "Keeps the work in line with your vision and requirements, and says what comes first.",
    "security-cost-auditor": "Watches security, exposure, spending and use of resources.", "operations": "Watches queue, runs, recovery and notices, and reports the facts."};
  const FRESH = 30, RECENT = 24 * 60, OLD_PAGE = 15, SKEW = 2, LONGEST = 4000, BOT = "github-actions[bot]";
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

  // Only what the page needs (it is also kept in the browser), and only from accounts that count: the founder's account (agents write through it) and GitHub's own.
  function slim(raw, cfg) {
    const mine = x => x.user && x.user.login === cfg.founder;
    const lock = raw.lock.map(record);
    return {
      lock: lock.filter(Boolean), broken: lock.length > 0 && !lock[0],
      issues: raw.issues.filter(i => mine(i) && !i.pull_request).map(i => ({ n: i.number, title: i.title, url: i.html_url, open: i.state === "open", closed: i.closed_at, labels: i.labels.map(l => l.name) }))
        .filter(i => i.labels.includes("cw:task")),
      pulls: raw.pulls.filter(p => mine(p) && /^(claude\/cw-task-|office\/)/.test(p.head.ref)).map(p => ({ n: p.number, title: p.title, url: p.html_url, ref: p.head.ref, open: p.state === "open", draft: p.draft, at: p.created_at, merged: p.merged_at })),
      comments: raw.comments.filter(c => mine(c) || (c.user && c.user.login === BOT)).filter(c => /^CW-[A-Z]+\b/.test(c.body) || (c.user.login === BOT && /^@\S+ (recovery|this task is blocked)/.test(c.body)))
        .map(c => ({ at: c.created_at, url: c.html_url, n: +c.issue_url.split("/").pop(), bot: c.user.login === BOT, body: line(c.body, 400) })),
      runs: raw.runs.map(r => ({ event: r.event, conclusion: r.conclusion, at: r.updated_at }))};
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
    if (full && (go.length || queued.length)) return say("quota", "Quota-limited", full[2] + " runs in " + full[1] + " hours are used. Next start from " + new Date(full[0]).toLocaleString() + ".");
    if (go.length) {
      const k = (s.kicks || {})[go[0].n];
      return k && k.n > 0 ? say("unverified", "Start not taken up", "Task #" + go[0].n + " was called " + (k.n + 1) + " times without an answer. Your plan's allowance may be used up; that cannot be read here. It is tried again by itself.")
        : say("waiting", "Starting", "Task #" + go[0].n + " waits for a cloud run to take it up.");
    }
    if (review.length >= L.open_reviews) return say("waiting", "Waiting for you", review.length + " tasks wait for your decision, so no new one starts.");
    if (queued.length) return say("waiting", "About to start", "Task #" + queued[0].n + " is next. Recovery starts it at its next check.");
    if (blocked.length) return say("blocked", "Blocked", "Nothing is queued and " + blocked.length + " task(s) need a decision.");
    return say("idle", "Idle", review.length ? "Nothing is queued. " + review.length + " task(s) wait for your decision." : "Nothing is queued.");
  }

  // What does not fit together in one reading, or null. Labels and claim change seconds apart, so only the same misfit in two readings in a row is reported (`sure`).
  function misfit(d) {
    const s = d.lock[0], on = s && d.issues.find(i => s.state === "held" ? i.n === s.issue : has(i, "cw:active"));
    if (!on || d.broken || (s.state === "held" && has(on, "cw:active"))) return null;
    return [s.state, s.run || s.at, on.n, on.open, ...on.labels].join(" ");
  }

  function team(d, o) {
    const s = d.lock[0], held = s && s.state === "held", evidence = (find, text) => { const x = find[0]; return x ? { at: x.at, url: x.url, text: text(x) } : null; };
    const by = re => d.comments.filter(c => !c.bot && re.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
    const proof = {
      "project-lead": evidence(by(/^CW-RESULT /), c => "Result on #" + c.n + ": " + c.body.split(" ")[1]),
      "developer": evidence(d.pulls.filter(p => p.ref.startsWith("claude/")).sort((a, b) => Date.parse(b.at) - Date.parse(a.at)), p => "Pull request #" + p.n),
      "qa-engineer": evidence(by(/^CW-QA (PASS|FAIL) /), c => "Verdict on #" + c.n + ": " + c.body.split(" ")[1])};
    return TEAM.map(([key, call, role]) => {
      const last = d.lock.find(x => x.agent === key), now_ = held && s.agent === key;
      let state = "idle", doing = "No assignment", stage = "–";
      if (now_) {
        state = o.state === "working" ? (s.stage === "testing" || s.stage === "checking" ? "testing" : "working") : o.state;
        doing = "Task #" + s.issue; stage = (s.stage ? s.stage + ": " : "") + line(s.note || "not reported");
      } else if (held && key === "project-lead") {
        state = o.state === "working" ? "waiting" : "unverified"; doing = "Task #" + s.issue; stage = "Waiting for " + name(s.agent);
      } else if (!held && key === "project-lead") {
        state = o.state === "stalled" ? "unverified" : o.state; doing = o.go.length ? "Task #" + o.go[0].n : "No assignment"; stage = o.title;
      } else if (last && last.issue && o.blocked.some(i => i.n === last.issue)) {
        state = "blocked"; doing = "Task #" + last.issue;
      }
      if (o.title === "Not up to date" || o.title === "Reading failed") state = "unverified";
      const tasks = [...new Set(d.lock.filter(x => x.agent === key && x.issue).map(x => x.issue))].filter(n => !(held && n === s.issue)).map(n => d.issues.find(i => i.n === n)).filter(i => i && result(i, d) !== "unfinished");
      return { key, call, role, duty: DUTY[key], recent: !!last && mins(o.now, last.at) < RECENT, state, doing, stage, last: last ? { at: last.at, url: last.url, text: line(last.note || "") } : null, proof: proof[key] || null, tasks };
    });
  }

  const pull = (i, d) => { const all = d.pulls.filter(p => p.ref === "claude/cw-task-" + i.n); return all.find(p => p.merged) || all[0] || null; };
  function result(i, d) {
    const p = pull(i, d);
    if (p && p.merged) return "merged";
    if (i.open) return i.labels.includes("cw:review") ? "waits for you" : i.labels.includes("cw:blocked") ? "blocked" : "unfinished";
    return "closed, no merged pull request found";
  }

  function timeline(d) {
    const out = [];
    d.lock.forEach((s, k) => {
      const older = d.lock[k + 1];
      if (s.state === "held") out.push({ at: s.at, kind: "Recorded", url: s.url, text: s.note === "claimed" ? "ACE took up task #" + s.issue : name(s.agent) + " on #" + s.issue + (s.stage ? " (" + s.stage + ")" : "") + ": " + line(s.note) });
      else if (s.note && !(older && older.state === "free" && older.note === s.note)) out.push({ at: s.at, kind: "Recorded", url: s.url, text: /^#\d/.test(s.note) ? "ACE handed over " + line(s.note) : (s.note.startsWith("start ") ? "Queue: " : "Recovery: ") + line(s.note) });
    });
    d.comments.forEach(c => out.push({ at: c.at, kind: "GitHub", url: c.url, text: "#" + c.n + ": " + line(c.body) }));
    d.pulls.forEach(p => { out.push({ at: p.at, kind: "GitHub", url: p.url, text: "Pull request #" + p.n + " opened: " + line(p.title) }); if (p.merged) out.push({ at: p.merged, kind: "GitHub", url: p.url, text: "Pull request #" + p.n + " merged: " + line(p.title) }); });
    return out.sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  }

  function attention(d, o) {
    const s = d.lock[0], item = (key, text, url) => ({ key, text, url }), again = i => { const c = d.comments.find(c => c.n === i.n && /^CW-RESULT/.test(c.body)); return c ? c.at : ""; };
    return [
      ...(o.state === "stalled" ? [item("stalled:" + s.run + s.at, "Task #" + s.issue + " has stalled. Recovery handles it; nothing to do unless this stays.", s.url)] : []),
      ...(o.title === "Start not taken up" || o.title === "Interrupted" ? [item(o.title + (o.go[0] || o.active[0]).n, o.text, (o.go[0] || o.active[0]).url)] : []),
      ...o.blocked.map(i => item("blocked:" + i.n + again(i), "Task #" + i.n + " is blocked: " + i.title, i.url)),
      ...o.review.map(i => { const p = pull(i, d); return item("review:" + i.n + again(i), "Task #" + i.n + " waits for your decision: " + i.title + (p ? " (pull request #" + p.n + ")" : ""), p ? p.url : i.url); }),
      ...d.pulls.filter(p => p.open && !p.draft && p.ref.startsWith("office/")).map(p => item("pull:" + p.n, "Office pull request #" + p.n + " is open: " + p.title, p.url)),
      ...(o.off ? [item("off", "The office is switched off.", null)] : [])];
  }

  // After a failed reading the older one may still be read, but it proves nothing about now.
  function failed(o, readAt, trouble) {
    const old = o.title === "Not up to date";
    return { ...o, state: "unverified", title: old ? o.title : "Reading failed", text: "The last reading failed: " + trouble + ". " + (old ? o.text : "What is shown below was read " + span(mins(o.now, readAt)) + " ago and may have changed.") };
  }

  // readAt: when GitHub was read; sure: the reading before showed the same misfit; trouble: why the last reading failed.
  function model(d, cfg, now, readAt, sure = false, trouble = "") {
    const read = office(d, cfg, now, readAt, sure), o = trouble ? failed(read, readAt, trouble) : read;
    return { office: o, team: team(d, o), attention: attention(d, read), queue: [...o.go, ...o.queued], timeline: timeline(d).slice(0, 80),
      resumed: d.comments.filter(c => c.bot && /^CW-RESUME/.test(c.body)).map(c => ({ key: "resume:" + c.url, text: "The office works again on task #" + c.n + ".", url: c.url })),
      done: d.issues.filter(i => !["unfinished", "blocked"].includes(result(i, d))).sort((a, b) => b.n - a.n).slice(0, 25).map(i => ({ ...i, result: result(i, d), pull: pull(i, d) })) };
  }

  // Who passed work on to whom: two records in a row of one run that name different agents. Oldest first; `since` leaves out what was already shown.
  function handovers(d, since = 0) {
    return d.lock.map((s, k) => [d.lock[k + 1], s]).filter(([a, b]) => a && a.state === "held" && b.state === "held" && a.run === b.run && a.agent !== b.agent && Date.parse(b.at) > since)
      .map(([a, b]) => ({ from: a.agent, to: b.agent, issue: b.issue, at: b.at, url: b.url })).reverse();
  }

  // The office at an earlier record, for looking back. Labels of that time are not known, so tasks and decisions stay out and only the records of the claim speak.
  function past(d, k, cfg) {
    const s = d.lock[k], now = Date.parse(s.at), then = { ...d, lock: d.lock.slice(k), broken: false, issues: [], pulls: [], comments: [], runs: [] }, o = office(then, cfg, now, now, false);
    if (s.state !== "held") Object.assign(o, { state: "idle", title: "Between tasks" });
    const own = timeline({ lock: d.lock.slice(k, k + 2), comments: [], pulls: [] }).filter(t => t.at === s.at)[0], before = d.lock[k + 1];
    const pass = before && before.state === "held" && s.state === "held" && before.run === s.run && before.agent !== s.agent ? [before.agent, s.agent] : null;
    return { office: o, team: team(then, o), attention: null, queue: [], at: s.at, text: own ? own.text : s.state === "held" ? "Task #" + s.issue : "Between tasks", handover: pass };
  }

  function chat(key, words, repo) {
    const call = name(key), text = String(words || "").trim() || "How is the work going, and what do you need from me?";
    if (text.length > LONGEST) return null;  // never cut silently
    const p = call + ", " + text + "\n\n(The founder is speaking to " + call + " of the Claude Project Office. Follow .claude/skills/office/SKILL.md and answer as " + call + ". This chat is the front desk: do not claim or carry out office tasks here.)";
    return "https://claude.ai/code?prompt=" + encodeURIComponent(p) + "&repositories=" + encodeURIComponent(repo);
  }
  const kept = u => { try { const x = new URL(u); return x.origin === "https://claude.ai" && /^\/(code|chat)\/[\w-]+$/.test(x.pathname) ? x.origin + x.pathname : null; } catch { return null; } };
  return { TEAM, STATES, LONGEST, slim, misfit, model, handovers, past, chat, kept, ago };
})();
if (typeof module !== "undefined") module.exports = Board;
