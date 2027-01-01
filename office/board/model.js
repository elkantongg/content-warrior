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
  const WORDS = { quota: "quota-limited", unverified: "unknown" }, word = s => WORDS[s] || s;
  const DUTY = {
    "project-lead": "Takes up each task, briefs the others, checks what they deliver and hands over the result. The only one who gives out work.", "developer": "Writes one task's change with its tests and opens the pull request.",
    "qa-engineer": "Checks each change independently against criteria fixed beforehand. Never repairs, only passes or fails.", "systems-architect": "Rules on architecture, scale and the order in which parts fit together, when a task depends on it.",
    "ui-ux-designer": "Owns the look and interaction of this office and checks how usable the product's pages are.", "product-strategist": "Keeps the work in line with your vision and requirements, and says what comes first.",
    "security-cost-auditor": "Watches security, exposure, spending and use of resources.", "operations": "Watches queue, runs, recovery and notices, and reports the facts."};
  const DOING = ["working", "testing", "reviewing", "waiting", "blocked", "done"], LAST = 60;
  const FRESH = 30, RECENT = 24 * 60, OLD_PAGE = 7, SKEW = 2, LONGEST = 4000, BOT = "github-actions[bot]";
  const CHECKERS = ["qa-engineer", "security-cost-auditor"], LEAD = "project-lead", STAGES = { testing: "testing", checking: "reviewing" };
  const name = k => (TEAM.find(t => t[0] === k) || [])[1] || "Unknown agent";
  const mins = (now, t) => (now - new Date(t).getTime()) / 60000;
  const parsed = t => typeof t === "string" && Number.isFinite(Date.parse(t));
  const span = m => { m = Math.max(0, Math.floor(m)); return m < 60 ? m + " min" : m < 2880 ? Math.floor(m / 60) + " h " + m % 60 + " min" : Math.floor(m / 1440) + " days"; };
  const ago = (now, t) => { const m = mins(now, t); return !Number.isFinite(m) ? "at an unknown time" : m < -SKEW ? "dated in the future" : span(m) + " ago"; };
  const line = (s, n = 180) => { s = String(s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1) + "…" : s; };

  // One claim state, or null if not as office/control.py writes it.
  function record(c) {
    try {
      const s = JSON.parse(c.commit.message), list = x => x === undefined || (Array.isArray(x) && x.every(parsed));
      const ok = parsed(s.at) && list(s.claims) && (s.note === undefined || typeof s.note === "string") && (s.stage === undefined || typeof s.stage === "string")
        && (s.state === "free" || (s.state === "held" && Number.isInteger(s.issue) && typeof s.agent === "string"));
      return ok ? { ...s, url: c.html_url } : null;
    } catch { return null; }
  }

  // A record of office/control.py `work` (first line only; GitHub's time), else null.
  function work(c) {
    try {
      const w = JSON.parse(c.body.split("\n")[0].slice("OFFICE-WORK ".length));
      return TEAM.some(t => t[0] === w.agent) && DOING.includes(w.state) && typeof w.note === "string" && parsed(c.updated_at) ? { agent: w.agent, state: w.state, note: line(w.note), n: +c.issue_url.split("/").pop(), at: c.updated_at, since: c.created_at, url: c.html_url } : null;
    } catch { return null; }
  }

  const part = (body, words) => { const m = new RegExp("^(?:\\*\\*(?:" + words + ")\\.?\\*\\*[ .:]*|(?:" + words + "): +)(\\S.*)$", "m").exec(String(body || "").replace(/\r/g, "")); return m ? plain(m[1]) : ""; };
  const plain = s => line(String(s).replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[`*]/g, ""), 260);
  const call = w => (TEAM.find(t => t[1] === w) || [])[0];
  function named(body) {
    const b = String(body || "").replace(/\r/g, ""), lead = /^(?:\*\*Lead:?\*\*|Lead:) *([A-Z]+)/m.exec(b), pass = /([^.\n]*)\bpass(?:es)? the exact commit/.exec(b);
    return { lead: (lead && call(lead[1])) || "", checkers: pass ? (pass[1].match(/\b[A-Z]{3,}\b/g) || []).map(call).filter(Boolean) : [] };
  }
  const opening = body => plain(String(body || "").split(/\r?\n/).find(x => x.length > 30 && /^[A-Za-z*`]/.test(x) && !/^(Objective: #|Stream: |Files: |Details: )/.test(x)) || "");

  // Dependency and Files lines, as office/control.py reads them. null: unreadable.
  function begins(text) {
    text = text.normalize("NFKC").toLowerCase();
    const k = /^(?:\[[x ]\]|[^\p{L}])*/u.exec(text)[0].length, key = (text.slice(0, k).split("[x]").join("").split("[ ]").join("") + text.slice(k)).replace(/[^a-z0-9#]+/g, "").replace(/^\d+/, "");
    return key.startsWith("depend") || key.includes("dependson#");
  }
  function depends(body) {
    const lines = String(body || "").split(/\r\n|\n|\r/).filter(x => { const bare = x.replace(/&(?:[A-Za-z][A-Za-z0-9]*|#\d+);/g, "").replace(/<\/?\p{L}[^>]*(>?)/gu, (m, end) => end ? "" : m); return begins(x) || (bare !== x && begins(bare)); });
    if (lines.length !== 1 || !/^Depends on: (?:none|#[1-9]\d{0,8})(?:, (?:none|#[1-9]\d{0,8}))* *$/.test(lines[0])) return null;
    const items = lines[0].replace(/ +$/, "").slice(12).split(", "), named = items.filter(x => x !== "none").map(x => +x.slice(1));
    return (items.length > 1 && named.length !== items.length) || new Set(named).size !== named.length || named.length > 20 ? null : named;
  }
  function files(body) {
    const all = String(body || "").replace(/\r\n/g, "\n").match(/^Files: .+$/gm) || [], some = all.length === 1 ? all[0].slice(7).split(",").map(x => x.replace(/^[ `]+|[ `]+$/g, "")) : null;
    return some && some.length === 1 && some[0] === "none" ? [] : some;
  }
  const CLOSED = /(^|\/)(\.github|\.claude|office|docs\/archive|docs\/office)\/|(^|\/)(CLAUDE|AGENTS)\.md$/;

  // Only what the page needs (also stored), from the founder's account and GitHub's.
  function slim(raw, cfg) {
    const mine = x => x.user && x.user.login === cfg.founder;
    const lock = raw.lock.map(record);
    return {
      lock: lock.filter(Boolean), broken: lock.length > 0 && !lock[0],
      issues: raw.issues.filter(i => mine(i) && !i.pull_request).map(i => ({ n: i.number, title: i.title, url: i.html_url, open: i.state === "open", closed: i.closed_at, labels: i.labels.map(l => l.name), about: part(i.body, "Goal|Scope|The defect"), why: part(i.body, "For|Why"), ...named(i.body), depends: depends(i.body), files: files(i.body), old: !/^Files: /m.test(String(i.body || "")), updated: i.updated_at || "" }))
        .filter(i => i.labels.includes("cw:task")),
      pulls: raw.pulls.filter(p => mine(p) && /^(claude\/cw-task-|office\/)/.test(p.head.ref)).map(p => ({ n: p.number, title: p.title, url: p.html_url, ref: p.head.ref, base: (p.base && p.base.ref) || "main", open: p.state === "open", draft: p.draft, at: p.created_at, merged: p.merged_at, sha: p.head.sha || "", about: opening(p.body), why: part(p.body, "For|Why|Goal"), goal: +(/^Objective: #(\d+)\s*$/m.exec(String(p.body || "").replace(/\r/g, "")) || [0, 0])[1] })),
      work: raw.comments.filter(c => mine(c) && c.body.startsWith("OFFICE-WORK ")).map(work).filter(Boolean),
      over: raw.pulls.filter(p => p.state === "closed").map(p => p.number),  // closed, whatever the branch
      more: { issues: raw.issues.length >= 100, pulls: raw.pulls.length >= 50 },
      since: raw.comments.length < 100 ? "" : raw.comments[raw.comments.length - 1].updated_at,
      comments: raw.comments.filter(c => mine(c) || (c.user && c.user.login === BOT)).filter(c => /^(CW-[A-Z]+|GHOST (PASS|FAIL))\b|^GHOST verdict: (pass|fail)\r?\ncommit: [0-9a-f]{10,40}\r?(\n|$)/.test(c.body) || (c.user.login === BOT && /^@\S+ (recovery|this task is blocked)/.test(c.body)))
        .map(c => ({ at: c.created_at, url: c.html_url, n: +c.issue_url.split("/").pop(), bot: c.user.login === BOT, edited: !!c.updated_at && c.updated_at !== c.created_at, body: line(c.body, 400) })),
      runs: raw.runs.map(r => ({ event: r.event, conclusion: r.conclusion, at: r.updated_at }))};
  }

  // The ledger's open records (`given.work`) say that their item was open at the last publication; what the page reads itself goes first.
  // Known boundary: a record made after it that leaves the newest 100 comments before the next one, and the end of an unlisted item since it, are seen only at the next publication.
  // So a record made after it on an item that the page does not list reads as open until then, even if that item had already ended.
  const since = (d, n) => !!d.given && (d.work || []).some(w => w.n === n && Date.parse(w.at) > Date.parse(d.given.made));
  const carried = d => (d.given && d.given.work) || [];
  const shut = (d, n) => (d.over || []).includes(n) || d.pulls.some(p => p.n === n && !p.open) || d.issues.some(i => i.n === n && !i.open);
  const still = (d, n) => d.pulls.some(p => p.n === n && p.open) || d.issues.some(i => i.n === n && i.open) || (!shut(d, n) && (carried(d).some(w => w.n === n) || since(d, n)));

  // Each person's last record per item outside the queue. Closed: done. Old: kept while listed open.
  function direct(d, now) {
    const last = {};
    for (const w of [...(d.work || [])].sort((a, b) => Date.parse(a.at) - Date.parse(b.at))) last[w.agent + w.n] = w;
    return Object.values(last).filter(w => shut(d, w.n) || w.state === "done" || mins(now, w.at) < RECENT || still(d, w.n)).map(w => shut(d, w.n) ? { ...w, state: "done" } : w).sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
  }
  const fresh = (w, now) => w.state !== "done" && mins(now, w.at) < FRESH && mins(now, w.at) >= -SKEW;

  // The founder's turn: ECHO passed the present commit, never failed it, nobody at work.
  function ready(p, d, now) {
    const said = d.comments.filter(c => !c.bot && !c.edited && c.n === p.n && /^CW-QA (PASS|FAIL)\b/.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    const failed = d.comments.some(c => { const f = /^CW-QA FAIL ([0-9a-f]{10,40})\b/.exec(c.body); return !c.bot && c.n === p.n && f && p.sha.startsWith(f[1]); });
    const own = /^CW-QA PASS ([0-9a-f]{10,40})\b/.exec(said ? said.body : "");
    return !!own && !failed && !!p.sha && p.sha.startsWith(own[1]) && !direct(d, now).some(w => w.n === p.n && fresh(w, now));
  }
  function asked(i, d, now) {
    const own = d.comments.filter(c => c.n === i.n), result = own.filter(c => !c.bot && /^CW-RESULT review\b/.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    return !result || mins(now, result.at) >= LAST || own.some(c => c.bot && /^CW-NOTICE\b/.test(c.body) && Date.parse(c.at) >= Date.parse(result.at));
  }

  const has = (i, label) => i.open && i.labels.includes(label);
  const order = (a, b) => b.labels.includes("cw:first") - a.labels.includes("cw:first") || a.n - b.n;

  const several = list => list.length < 2 ? list.join("") : list.slice(0, -1).join(", ") + " and " + list[list.length - 1];
  // GitHub's newest refusal, until a record shows a later start.
  function refusal(i, d) {
    const own = d.comments.filter(c => c.n === i.n), c = own.filter(c => c.bot && /^CW-REFUSED /.test(c.body)).sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    if (!c) return null;
    const later = t => Date.parse(t) > Date.parse(c.at), ended = new RegExp("^(#" + i.n + " |(block|restart|refused|free) #" + i.n + ":)");
    const started = d.lock.some((r, k) => later(((r.assigned || {})[i.n] || {}).since)
      || later(r.at) && (r.state === "held" ? r.issue === i.n : ended.test(r.note) && (d.lock[k + 1] || {}).note !== r.note))  // a rewritten note proves nothing
      || own.some(x => later(x.at) && (x.bot ? /^(CW-(RESUME|NOTICE|DONE|MERGED)\b|@\S+ (this task is blocked|recovery: .*The task was started again))/ : /^CW-RESULT /).test(x.body))
      || d.pulls.some(p => p.ref === "claude/cw-task-" + i.n && later(p.at));
    const codes = c.body.split("@")[0].trim().split(" ").slice(1), asks = codes.includes("grant"), lifted = asks && granted(i, d.given, c.at);
    return started ? null : { ...c, codes, grant: asks && !lifted, lifted };
  }
  // Does main open exactly this task's closed files? Only a ledger made after the refusal can say so.
  function granted(i, g, refused) {
    if (!g || !g.grants || !i.files || !(Date.parse(g.made) > Date.parse(refused))) return false;
    const open = g.grants[i.n] === undefined ? [] : g.grants[i.n], need = new Set(i.files.filter(f => CLOSED.test(f)));  // no entry opens nothing
    return Array.isArray(open) && new Set(open).size === need.size && open.every(f => need.has(f));
  }
  // Why #n is unfinished (control.py `waits_for`, merger not read), or "".
  function unfinished(n, d) {
    const i = d.issues.find(i => i.n === n), unknown = "waits for #" + n + ", and whether that one is finished is not known: not all of its records were read.";
    if (!i) return d.more && d.more.issues ? unknown : "waits for #" + n + ", which is not finished: it is not a task of the office.";
    const own = d.pulls.filter(p => p.ref === "claude/cw-task-" + n && p.base === "main"), latest = [...own].sort((a, b) => b.n - a.n)[0], merged = !!(latest && latest.merged);
    const states = i.labels.filter(l => /^cw:(queued|go|active|review|blocked|done|held)$/.test(l)), done = i.labels.includes("cw:done"), accepted = states.length === 1 && states[0] === "cw:review";
    if (!i.open && !own.some(p => p.open)) {
      if ((accepted && merged) || (done && (merged || (i.files && !i.files.length) || (i.old && !own.length && !(d.more && d.more.pulls))))) return "";
      if ((done || accepted) && !own.length && d.more && d.more.pulls) return unknown;
    }
    return "waits for #" + n + ", which " + (has(i, "cw:blocked") ? "is blocked." : has(i, "cw:review") || has(i, "cw:held") ? "waits for you (the founder)." : "is not finished.");
  }
  function holdback(i, d) {
    const no = refusal(i, d), waited = no && no.codes.length > 0 && no.codes.every(c => /^(chain$|(dep|gone|circle|unready):)/.test(c));  // only for dependencies (control.py `refused_for`)
    if (no && !no.lifted && !waited) return "was refused at the last check" + (no.grant ? ": it needs your permission for files." : ".");
    // Only dependencies, or the permission was given since: the other reason counts, and dependencies as they stand now.
    if (no && no.codes.some(c => !/^(grant|unread$|chain$|(dep|gone|circle|unready|depends):)/.test(c))) return "was refused at the last check: its text does not pass the rules.";
    if (!no && d.since && Date.parse(i.updated) < Date.parse(d.since)) return "may have been refused at a check: that is not known, comments that old were not read.";
    if (!i.depends) return "has no single readable `Depends on:` line.";
    for (const n of i.depends) { const why = unfinished(n, d); if (why) return why; }
    return "";
  }

  function office(d, cfg, now, readAt, sure) {
    const L = cfg.limits, s = d.lock[0], of = x => d.issues.filter(i => has(i, x) && (x === "cw:held" || !has(i, "cw:held"))).sort(order);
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
      if (idle >= FRESH) return say("unverified", "Working, not confirmed lately", t);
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
    const asks = review.filter(i => asked(i, d, now)), yours = asks.length;
    const nothing = () => {
      const held = of("cw:held").length, waits = [...blocked, ...asks].map(i => "task #" + i.n).concat(d.pulls.filter(p => p.open && !p.draft && p.ref.startsWith("office/") && ready(p, d, now)).map(p => "office pull request #" + p.n));
      return "Nothing is queued. " + (held ? held + (held === 1 ? " task is" : " tasks are") + " on hold until you release " + (held === 1 ? "it" : "them") + ". " : "No task is on hold. ")
        + (waits.length ? "Waiting for your decision: " + several(waits) + "." : "No decision waits for you.");
    };
    if (review.length >= L.open_reviews) return { ...(yours ? say("waiting", "Waiting for you", queued.length ? yours + " tasks wait for your decision, so no new one starts." : nothing())
      : say("waiting", "Finished work is being merged", (queued.length ? "" : nothing() + " ") + review.length + " finished tasks are with the merge gate.")), empty: !queued.length };
    if (queued.length) {
      const next = queued.find(i => !holdback(i, d));
      return next ? say("waiting", "About to start", "Task #" + next.n + " is next. Recovery starts it at its next check.")
        : say("waiting", "Queued task waits", "No queued task can start. Task #" + queued[0].n + ", the first, " + holdback(queued[0], d));
    }
    if (blocked.length) return say("blocked", "Blocked", nothing());
    return say("idle", "Idle", nothing() + (review.length > yours ? " " + (review.length - yours) + " finished task(s) are with the merge gate." : ""));
  }

  // Beside the queue, only if it is idle or blocked. No fresh record: unknown, not idle.
  const EMPTY = ["Idle", "Blocked"], QUEUE = [...EMPTY, "About to start", "Queued task waits"];
  const lone = (d, now, open) => d.pulls.find(p => p.open && p.ref.startsWith("office/") && !ready(p, d, now) && !open.some(w => w.n === p.n));
  const noted = p => p ? "Office pull request #" + p.n + " is open and not ready, and nobody is recorded at work on it." : "";
  function beside(o, d, people, stale) {
    const kept = direct(d, o.now), open = kept.filter(w => w.state !== "done"), live = open.filter(w => mins(o.now, w.at) <= stale);  // older: lapsed, as in status()
    if (o.empty) {
      const note = noted(lone(d, o.now, live));
      return note ? { ...o, queue: { state: o.state, title: o.title, text: o.text }, state: "unverified", text: o.text + " " + note, note } : o;
    }
    if (!QUEUE.includes(o.title)) return o;
    const empty = EMPTY.includes(o.title);
    o = { ...o, queue: { state: o.state, title: o.title, text: o.text } };
    const now = open.filter(w => fresh(w, o.now)), busy = now.filter(w => !["waiting", "blocked"].includes(w.state));
    const say = w => name(w.agent) + " " + w.state + " on #" + w.n;
    if (busy.length) return { ...o, state: "working", title: "Office work", text: "Outside the queue: " + busy.map(say).join(", ") + "." };
    if (now.length) return { ...o, state: "waiting", title: "Office work waits", text: "Outside the queue: " + now.map(say).join(", ") + "." };
    if (!empty) return o;
    // What the people read, the office says: unknown for a record only while its owner is shown as unknown.
    // Latest work first.
    const doubts = open.filter(w => people.some(a => a.key === w.agent && a.n === w.n && a.state === "unverified")), doubt = doubts.find(w => kept.find(x => x.agent === w.agent) === w) || doubts[0];
    if (doubt) return { ...o, state: "unverified", title: "Unknown", text: say(doubt) + ", last recorded " + ago(o.now, doubt.at) + ". Nobody can say whether it goes on." + (live.includes(doubt) ? "" : " It ended without proof."), stale: doubt };
    const lost = lone(d, o.now, live), note = noted(lost);
    if (lost) return { ...o, state: "unverified", title: "Unknown", text: o.text + " " + note, note };
    return o;
  }

  // A claim and label misfit, or null. Reported only if two readings show it (`sure`).
  function misfit(d) {
    const s = d.lock[0], on = s && d.issues.find(i => s.state === "held" ? i.n === s.issue : has(i, "cw:active"));
    if (!on || d.broken || (s.state === "held" && has(on, "cw:active"))) return null;
    return [s.state, s.run || s.at, on.n, on.open, ...on.labels].join(" ");
  }

  function facts(d, cfg, now, readAt, sure, trouble, partial) {
    const s = d.lock[0] || {}, held = s.state === "held", at = t => Date.parse(t);
    const task = n => { const p = d.pulls.find(p => p.n === n && p.ref.startsWith("claude/cw-task-")); return p ? +p.ref.slice(15) || n : n; };
    const since = n => { const a = (s.assigned || {})[n]; return a && parsed(a.since) ? a.since : ""; };
    const claimed = (s.claims || []).slice(-1)[0] || "";
    // Start of the present assignment (after a restart: latest claim).
    const start = n => !held || s.issue !== n ? since(n) : (s.attempts || {})[n] > 1 ? claimed : since(n) || claimed;
    const after = (a, b) => !b || at(a) >= at(b);
    const records = [
      ...d.lock.filter(r => r.state === "held").map(r => ({ agent: r.agent, n: r.issue, tn: r.issue, at: r.at, url: r.url, note: line(r.note), state: STAGES[r.stage] || "working", queue: true, past: !(held && r.issue === s.issue && r.run === s.run) })),
      ...(d.work || []).map(w => { const tn = w.tn || task(w.n); return { ...w, tn, state: shut(d, w.n) ? "done" : w.state, past: !after(w.at, start(tn)), begun: after(w.since, start(tn)) }; })].sort((a, b) => at(b.at) - at(a.at));
    const made = [], ever = [], add = (by, n, when, url, more) => { if (TEAM.some(t => t[0] === by) && parsed(when)) { const m = { by, n, tn: n, at: when, url, ...more }; ever.push(m); if (after(when, since(n))) made.push(m); } };
    for (const c of d.comments.filter(c => !c.bot)) {
      const report = /^CW-REPORT ([A-Z]+)\b/.exec(c.body), verdict = /^(CW-QA|GHOST) (PASS|FAIL) ([0-9a-f]{10,40})\b/.exec(c.body.replace(/^GHOST verdict: (pass|fail) commit: /, (m, v) => "GHOST " + v.toUpperCase() + " "));
      if (report) add(call(report[1]), task(c.n), c.at, c.url);
      if (verdict) add(verdict[1] === "GHOST" ? "security-cost-auditor" : "qa-engineer", task(c.n), c.at, c.url, { verdict: true, fail: verdict[2] === "FAIL", sha: verdict[3] });
    }
    for (const r of d.lock) if (r.completion && Number.isInteger(r.completion.task)) add(r.completion.by, r.completion.task, r.at, r.completion.link);
    for (const p of d.pulls) {
      if (!p.ref.startsWith("claude/cw-task-") || !(p.merged || d.lock.some(r => r.completion && r.completion.link === p.url))) continue;
      const i = d.issues.find(i => i.n === +p.ref.slice(15));
      if (i && i.lead) add(i.lead, i.n, p.merged || p.at, p.url);
    }
    made.sort((a, b) => at(b.at) - at(a.at));
    // A checker's beat after their own verdict, before the claim passed on, belongs to the check that verdict ended. Not so while they hold the claim,
    // nor if the pull request has a newer commit and nobody who builds held the claim since: then the beat may be a new check.
    for (let k = 0, end; k < d.lock.length; k = end + 1) {
      const x = d.lock[k];
      for (end = k; x.state === "held" && d.lock[end + 1] && ["state", "run", "agent", "issue"].every(f => d.lock[end + 1][f] === x[f]);) end++;
      if (!k || x.state !== "held" || !CHECKERS.includes(x.agent)) continue;
      const before = d.lock[end + 1], v = made.find(m => m.verdict && m.by === x.agent && m.tn === x.issue && (!before || at(m.at) > at(before.at)));
      if (!v) continue;
      const p = pull({ n: x.issue }, d), built = d.lock.slice(0, k).some(l => l.state === "held" && l.issue === x.issue && l.agent !== LEAD && !CHECKERS.includes(l.agent));
      if (p && !p.sha.startsWith(v.sha) && !built) continue;
      const tail = new Set(d.lock.slice(k, end + 1).filter(l => at(l.at) >= at(v.at)).map(l => l.url));
      for (const r of records) if (r.queue && tail.has(r.url)) r.state = "done";
    }
    const r = d.lock.findIndex(x => x.state === "free" && /^restart #\d+/.test(x.note || ""));
    const over = r < 0 || d.lock.slice(0, r).some(x => x.state === "held" ? x.note !== "claimed" : /^(#\d|block |free |refused )/.test(x.note || ""));
    const recovery = over ? null : { n: +/#(\d+)/.exec(d.lock[r].note)[1], holder: (d.lock.slice(r).find(x => x.state === "held") || {}).agent };
    const age = t => mins(now, t), ahead = t => age(t) < -SKEW;
    const bad = trouble ? "the last reading failed: " + trouble : (now - readAt) / 60000 > OLD_PAGE ? "GitHub was last read more than " + OLD_PAGE + " minutes ago" : d.broken || !d.lock[0] ? "the claim cannot be read"
      : ahead(s.at) ? "the claim is dated in the future" : sure && held ? "the claim is held for a task that is closed or not active" : "";
    return { d, cfg, now, s, held, records, made, ever, recovery, bad, partial, age, ahead, after, task };
  }

  // For the ledger: each person's last record per item that nothing closed: a later record, a delivery, a merge of its task, or the end of the item.
  // `open`: the numbers of every open issue and pull request. Work that the claim holds is left to the claim.
  function unclosed(d, cfg, open) {
    const { s, held, ever, task } = facts(d, cfg, 0, 0, false, "", false), at = t => Date.parse(t), last = {};
    for (const w of [...d.work].sort((a, b) => at(a.at) - at(b.at))) last[w.agent + w.n] = w;
    return Object.values(last).map(w => ({ ...w, tn: task(w.n) })).filter(w => w.state !== "done" && open.includes(w.n) && open.includes(w.tn) && !(held && s.agent === w.agent && s.issue === w.tn)
      && !ever.some(m => m.by === w.agent && m.tn === w.tn && at(m.at) >= at(w.at)) && !d.pulls.some(p => p.ref === "claude/cw-task-" + w.tn && p.merged && at(p.merged) >= at(w.at)))
      .sort((a, b) => at(b.at) - at(a.at));
  }

  function status(key, c) {
    const { d, cfg, s, held, records, made, age, ahead } = c, at = t => Date.parse(t), later = (a, b) => !b || at(a) > at(b.at);
    // Beside a holder and ACE, a record closing other or earlier work counts for nothing.
    const all = records.filter(r => r.agent === key), closed = r => held && (s.agent === key || key === LEAD) && !r.queue && r.state === "done" && !(r.tn === s.issue && r.begun);
    const theirs = all.filter(r => !closed(r) && (r.queue || !all.some(o => closed(o) && o.tn === r.tn && at(o.at) > at(r.at)))), last = theirs[0];
    // A finished record ends only its own work: a fresh open one decides first.
    const open = theirs.find(r => !r.past && r.state !== "done" && age(r.at) < FRESH && !theirs.some(o => !o.past && o.state === "done" && o.tn === r.tn && at(o.at) > at(r.at)));
    const own = open || theirs.find(r => !r.past);
    const issue = n => d.issues.find(i => i.n === n), say = (state, why, more = {}) => ({ state, why, next: "", n: 0, at: "", url: "", planned: false, ...more });
    const from = r => r ? { n: r.n, at: r.at, url: r.url } : {};
    const names = i => !!i && (i.lead === key || (i.checkers || []).includes(key)), part = held && names(issue(s.issue));
    const counting = made.filter(m => m.by === key && !(part && m.tn !== s.issue)), mine = counting[0];
    if (c.bad) return say("unverified", c.bad, from(last));
    if (last && ahead(last.at)) return say("unverified", "own record is dated in the future", from(last));
    if (mine && ahead(mine.at)) return say("unverified", "own delivery is dated in the future", from(mine));
    const recovering = !!c.recovery && (key === LEAD || key === c.recovery.holder);
    // Open and silent too long; any later delivery closes it.
    const silent = r => !r.queue && r.state !== "done" && age(r.at) > cfg.limits.stale_min && !c.ever.some(m => m.by === key && m.tn === r.tn && at(m.at) >= at(r.at));
    // Age ends none of an open, unmerged task.
    const lasting = r => still(d, r.n) && !shut(d, r.tn) && !d.pulls.some(p => p.ref === "claude/cw-task-" + r.tn && p.merged && at(p.merged) >= at(r.at));
    const newest = all[0], gone = !!newest && silent(newest) && (age(newest.at) < RECENT || lasting(newest)) && !(held && s.agent === key) && !recovering;
    const lapsed = r => say("unverified", "no news for over " + cfg.limits.stale_min + " minutes; ended without proof", { ...from(r), ended: true });
    if (key === LEAD && held && s.agent !== key && !recovering && !gone && !(own && at(own.at) > at(s.at)) && !(mine && at(mine.at) > at(s.at))) return say("waiting", "Waiting for " + name(s.agent), { n: s.issue, at: s.at, url: s.url });
    const makes = (who, n) => { const i = issue(n); return i && i.lead ? who === i.lead : !CHECKERS.includes(who) && who !== LEAD; };
    if (mine && later(mine.at, theirs.find(r => r.state !== "done" || r.tn !== mine.tn)) && age(mine.at) < LAST && !(mine.fail && records.some(r => r.tn === mine.tn && makes(r.agent, mine.tn) && at(r.at) > at(mine.at))))
      return say("completed", "delivered", from(mine));
    if (gone) return lapsed(newest);
    const verdict = counting.find(m => m.verdict);
    if (verdict && verdict.fail) {
      const maker = records.find(r => !r.past && r.tn === verdict.tn && makes(r.agent, verdict.tn) && at(r.at) > at(verdict.at));
      if (maker && !(last && at(last.at) > at(maker.at))) return say("waiting", "Waiting for " + name(maker.agent), { next: "check the repair", ...from(maker) });
    }
    const fresh = own && own.state !== "done" && age(own.at) < FRESH;
    const block = d.issues.find(i => i.open && i.labels.includes("cw:blocked") && (i.lead || LEAD) === key);
    if (block && !(fresh && own.tn !== block.n)) return say("blocked", "waits for a decision", { next: "you (the founder) decide", n: block.n, url: block.url });
    if (fresh && !(recovering && own.note === "claimed")) {
      const check = !CHECKERS.includes(key) && key !== LEAD && records.find(r => !r.past && r.tn === own.tn && CHECKERS.includes(r.agent) && !["done", "waiting", "blocked"].includes(r.state) && at(r.at) > at(own.at));
      return check ? say("waiting", "Waiting for " + name(check.agent), from(own)) : say(own.state, own.note, from(own));
    }
    if (recovering) return say("recovering", "the run is restarted", { next: "a new run takes it up", n: c.recovery.n, at: s.at, url: s.url });
    if (held && s.agent === key && age(s.at) >= cfg.limits.stale_min) return say("stalled", "no sign of life", { next: "recovery restarts it once, then blocks it", n: s.issue, at: s.at, url: s.url });
    if (own && own.state !== "done" && age(own.at) >= FRESH && age(own.at) <= cfg.limits.stale_min) return say("unverified", "the last record is over " + FRESH + " minutes old", from(own));
    const labelled = l => d.issues.filter(i => i.open && i.labels.includes(l));
    if (key === LEAD && !held && (labelled("cw:go").length || labelled("cw:queued").length)) {
      const full = cfg.limits.runs.map(([h, n]) => [h, n, (s.claims || []).filter(t => age(t) < h * 60).sort()]).filter(([, n, x]) => x.length >= n).map(([h, n, x]) => [at(x[x.length - n]) + h * 3600000, h, n]).sort((a, b) => b[0] - a[0])[0];
      if (full) return say("quota", "the office's limit of " + full[2] + " runs in " + full[1] + " hours is used", { next: "next start from " + new Date(full[0]).toLocaleString("en-GB", { timeZone: "Asia/Singapore", dateStyle: "medium", timeStyle: "short" }) + " Singapore time" });
    }
    // Behind records of other tasks too.
    const left = all.find((r, k) => silent(r) && lasting(r) && all.findIndex(o => o.tn === r.tn) === k);
    if (left) return lapsed(left);
    const todo = ["cw:active", "cw:go", "cw:review"].flatMap(labelled).filter(names).sort((a, b) => (held && b.n === s.issue) - (held && a.n === s.issue));
    for (const i of todo) {
      const p = d.pulls.find(p => p.ref === "claude/cw-task-" + i.n && (p.open || p.merged)), leads = i.lead === key, review = i.labels.includes("cw:review");
      if (made.some(m => m.by === key && m.tn === i.n && (leads || !p || (!!m.sha && p.sha.startsWith(m.sha))))) continue;
      const whom = held && s.issue === i.n && s.agent !== key ? name(s.agent) : !leads ? name(i.lead || LEAD) : review ? "you (the founder)" : key === LEAD ? "a run to start" : name(LEAD);
      return say("waiting", "Waiting for " + whom, { next: leads ? (review ? "your decision" : "build") : "check the pull request", n: i.n, url: i.url, planned: true });
    }
    // A replay lacks records: it denies no proof.
    const unproved = last && (last.state === "done" || last.past) && !made.some(m => m.by === key && m.tn === last.tn);
    const ended = !unproved ? "" : c.partial ? "; proof is not known" : "; ended without proof";
    const more = ended ? from(last) : {};
    if (c.partial) return say("unverified", "only the claim's records are known for that moment" + ended, more);
    if (d.since && age(d.since) < RECENT) return say("unverified", "comments do not reach back 24 hours" + ended, more);
    return say("available", "no assignment recorded" + ended, { ...more, ended: !!ended });
  }

  function team(c) {
    const { d } = c;
    return TEAM.map(([key, who, role]) => {
      const x = status(key, c), records = c.records.filter(r => r.agent === key), last = records[0], proof = c.made.find(m => m.by === key);
      const at = proof && (!last || Date.parse(proof.at) > Date.parse(last.at)) ? proof : last;
      const also = c.bad ? [] : records.filter((r, k) => !r.queue && !r.past && r.state !== "done" && r.n !== x.n && c.age(r.at) < FRESH && c.age(r.at) >= -SKEW && records.findIndex(o => o.n === r.n) === k)
        .map(r => ({ n: r.n, state: r.state, why: r.note, at: r.at, url: r.url }));
      const shown = records.find(r => r.n === x.n && !r.queue), doing = !x.n ? "No assignment" : (d.issues.some(i => i.n === x.n) ? "Task #" : "Office work on #") + x.n;
      return { key, call: who, role, duty: DUTY[key], recent: !!at && mins(c.now, at.at) < RECENT, ...x, doing, stage: shown && x.state === shown.state ? shown.state + ": " + shown.note : x.why, also,
        last: at ? { at: at.at, url: at.url, text: line(at.note || "") } : null };
    });
  }

  const pull = (i, d) => { const all = d.pulls.filter(p => p.ref === "claude/cw-task-" + i.n); return all.find(p => p.merged) || all[0] || null; };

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

  const unended = w => w && TEAM.some(t => t[0] === w.agent) && DOING.includes(w.state) && w.state !== "done" && typeof w.note === "string" && Number.isInteger(w.n) && Number.isInteger(w.tn) && parsed(w.at) && parsed(w.since) && typeof w.url === "string" && w.url.startsWith("https://github.com/");
  // grants: office/grants.json when the ledger was made. work: its open records; left: how many of them did not fit.
  const given = x => x && parsed(x.made) ? { made: x.made, grants: x.grants && typeof x.grants === "object" && !Array.isArray(x.grants) ? x.grants : null, ...(Array.isArray(x.work) && x.work.length ? { work: x.work.filter(unended).map(w => ({ ...w, note: line(w.note) })) } : {}), ...(Number.isInteger(x.left) && x.left > 0 ? { left: x.left } : {}) } : null;
  const ledger = x => (x && Array.isArray(x.entries) ? x.entries : []).filter(e => e && Number.isInteger(e.n) && typeof e.what === "string" && typeof e.why === "string" && parsed(e.at) && Array.isArray(e.who) && e.who.every(w => TEAM.some(t => t[1] === w)) && Array.isArray(e.pulls) && e.pulls.every(p => p && Number.isInteger(p.n) && typeof p.sha === "string"));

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

  const CAUSE = { "Quota-limited": "The office's share of runs is used", "Start not taken up": "The plan's allowance is probably used up", "Stalled": "Recovery is under way", "Interrupted": "Recovery is under way", "Waiting for you": "Awaiting your decision", "Blocked": "Awaiting your decision",
    "Queued task waits": "The next task waits", "Starting": "The next assignment is starting", "About to start": "The next assignment is starting", "Between two tasks": "One assignment ends, the next begins", "Finished work is being merged": "Waiting for finished work to be merged", "Switched off": "The office is switched off" };
  function brief(d, o, people, wants, past) {
    const s = d.lock[0], find = n => { const p = d.pulls.find(p => p.n === n), i = d.issues.find(i => i.n === (p && p.goal ? p.goal : n)); return i || p || null; };
    const held_ = !!s && s.state === "held", on = held_ && d.issues.find(i => i.n === s.issue), open = direct(d, o.now).filter(w => w.state !== "done");
    const works = held_ ? [] : open.filter(w => fresh(w, o.now)), read_ = works.find(w => find(w.n));
    const outside = read_ ? find(read_.n) : works[0] ? { n: works[0].n, title: "Office work on #" + works[0].n, url: works[0].url, about: "" } : null;
    const old = o.stale || (held_ && [...open].sort((a, b) => fresh(b, o.now) - fresh(a, o.now))[0]);
    const now = on || outside || (old && find(old.n)) || (o.go[0] || o.active[0]) || null;
    const mine = ({ n, state }) => n ? !!now && (n === now.n || d.pulls.some(p => p.n === n && (p.goal === now.n || p.ref === "claude/cw-task-" + now.n))) : !now || state === "unverified";
    const url = n => ([...d.pulls, ...d.issues].find(x => x.n === n) || {}).url, free = a => a.state === "available" && !a.ended;
    const rows = people.flatMap(a => free(a) && !a.also.length ? [] : [a, ...a.also].map(x => ({ call: a.call, state: x.state, part: x.why, n: x.n, url: url(x.n) || (x.n ? x.url : undefined), at: x.at, proof: x.url, next: x.next || "", planned: !!x.planned })));
    const word = o.note ? o.queue.title : o.title, cause = now ? "" : word === "Idle" ? (wants.length ? "Awaiting your decision" : "No eligible assignment is queued") : CAUSE[word] || word;
    const reason = o.empty || QUEUE.includes(word) ? (o.queue || o).text : "";
    return { title: now ? now.title.replace(/^Office: (.)/, (_, c) => c.toUpperCase()) : cause, url: now ? now.url : null, n: now ? now.n : 0, about: now ? now.about : "", why: now ? now.why || "" : reason, none: !now,
      then: [works.length ? (o.queue || o).text : "", o.note].filter(Boolean).join(" "),
      people: rows.filter(mine), others: rows.filter(r => !mine(r)),
      free: people.filter(a => free(a) && !a.also.length).map(a => a.call), last: past[0] || null };
  }

  function between(d, since) {
    const out = [], same = (a, b) => !!a && !!b && a.state === "held" && b.state === "held" && a.run === b.run && a.agent === b.agent && a.issue === b.issue;
    for (let k = 1; k < d.lock.length; k++) {
      if (d.lock[k].state !== "held" || same(d.lock[k - 1], d.lock[k])) continue;
      let first = k;
      while (same(d.lock[first + 1], d.lock[k])) first++;
      const from = d.lock[first].at;
      const goes = d.lock[0].state === "held" && d.lock[k].run === d.lock[0].run;
      if (!goes && Date.parse(from) > since) out.push({ call: name(d.lock[k].agent), n: d.lock[k].issue, from, to: d.lock[k - 1].at, url: d.lock[k].url });
      k = first;
    }
    return out;
  }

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

  function attention(d, o) {
    const item = (key, text, url, more) => ({ key, text, url, more: more.filter(Boolean) }), told = i => d.comments.find(c => c.n === i.n && /^CW-RESULT/.test(c.body)), again = i => (told(i) || { at: "" }).at, said = i => told(i) ? line(told(i).body.replace(/^CW-RESULT \w+\s*/, ""), 400) : "";
    // control.py `tell_gate`
    const steps = p => "Read it, then comment on the pull request: CW-APPROVE " + p.sha + (/\(tier B:/.test((d.comments.find(c => c.bot && c.body.startsWith("CW-GATE " + p.sha)) || {}).body) ? ". GitHub then merges it." : ". When cw-gate is green, choose Squash and merge.");
    const grants = [...o.go, ...o.queued].map(i => [i, refusal(i, d)]).filter(([, no]) => no && no.grant);
    return [
      ...grants.map(([i, no]) => item("grant:" + i.n + no.at, "Task #" + i.n + " cannot start without your permission for files: " + i.title, i.url,
        ["Files to open in office/grants.json on main: " + ((i.files || []).filter(f => CLOSED.test(f)).join(", ") || "not known, the task's Files line could not be read") + "."])),
      ...o.blocked.map(i => item("blocked:" + i.n + again(i), "Task #" + i.n + " is blocked: " + i.title, i.url, [said(i), "To go on: answer on the task; ACE then replaces it. To end it: close the task."])),
      ...o.review.filter(i => asked(i, d, o.now)).map(i => { const p = pull(i, d), open = p && p.open; return item("review:" + i.n + again(i), "Task #" + i.n + " waits for your decision: " + i.title + (p ? " (pull request #" + p.n + ")" : ""), p ? p.url : i.url, [said(i), open ? steps(p) : "Close the task to accept the result, or put cw:queued in place of cw:review to have it done again."]); }),
      ...d.pulls.filter(p => p.open && !p.draft && p.ref.startsWith("office/") && ready(p, d, o.now)).map(p => item("pull:" + p.n + p.sha, "Office pull request #" + p.n + " passed ECHO's check and waits for your decision: " + p.title, p.url, [p.about, steps(p)])),
      ...(o.off ? [item("off", "The office is switched off.", null, ["Nothing starts until CW_OFFICE is on again (GitHub, Settings, Variables)."])] : [])];
  }

  function failed(o, readAt, trouble) {
    const old = o.title === "Not up to date";
    return { ...o, state: "unverified", title: old ? o.title : "Reading failed", text: "The last reading failed: " + trouble + ". " + (old ? o.text : "What is shown below was read " + span(mins(o.now, readAt)) + " ago and may have changed.") };
  }

  // sure: the misfit was seen twice; trouble: why reading failed.
  function model(data, cfg, now, readAt, sure = false, trouble = "", older = [], grants = null) {
    const read_ = data.work || [], work = [...read_, ...carried({ given: grants }).filter(w => !read_.some(r => r.agent === w.agent && r.n === w.n))];
    const d = { ...data, work, given: grants }, sound = team(facts(d, cfg, now, readAt, sure, "", false)), read = beside(office(d, cfg, now, readAt, sure), d, sound, cfg.limits.stale_min), o = trouble ? failed(read, readAt, trouble) : read, people = team(facts(d, cfg, now, readAt, sure, trouble, false)), wants = attention(d, read), done = history(d, older), present = brief(d, o, people, wants, done);
    return { office: o, team: people, attention: wants, queue: [...o.go, ...o.queued], brief: present, history: done, roadmap: roadmap(d, o, present),
      resumed: d.comments.filter(c => c.bot && /^CW-RESUME/.test(c.body)).map(c => ({ key: "resume:" + c.url, text: "The office works again on task #" + c.n + ".", url: c.url })) };
  }

  function handovers(d, since = 0) {
    return d.lock.map((s, k) => [d.lock[k + 1], s]).filter(([a, b]) => a && a.state === "held" && b.state === "held" && a.run === b.run && a.agent !== b.agent && Date.parse(b.at) > since)
      .map(([a, b]) => ({ from: a.agent, to: b.agent, issue: b.issue, at: b.at, url: b.url })).reverse();
  }

  function past(d, k, cfg) {
    const s = d.lock[k], now = Date.parse(s.at), then = { ...d, lock: d.lock.slice(k), broken: false, issues: [], pulls: [], comments: [], runs: [], work: [] }, o = office(then, cfg, now, now, false);
    if (s.state !== "held") Object.assign(o, { state: "idle", title: "Between tasks" });
    const own = timeline({ lock: d.lock.slice(k, k + 2), comments: [], pulls: [] }).filter(t => t.at === s.at)[0], before = d.lock[k + 1];
    const pass = before && before.state === "held" && s.state === "held" && before.run === s.run && before.agent !== s.agent ? [before.agent, s.agent] : null;
    return { office: o, team: team(facts(then, cfg, now, now, false, "", true)), attention: null, queue: [], at: s.at, text: own ? own.text : s.state === "held" ? "Task #" + s.issue : "Between tasks", handover: pass };
  }

  function chat(key, words, repo) {
    const call = name(key), text = String(words || "").trim() || "How is the work going, and what do you need from me?";
    if (text.length > LONGEST) return null;
    const p = call + ", " + text + "\n\n(The founder is speaking to " + call + " of the Claude Project Office. Follow .claude/skills/office/SKILL.md and answer as " + call + ". This chat is the front desk: do not claim or carry out office tasks here.)";
    return "https://claude.ai/code?prompt=" + encodeURIComponent(p) + "&repositories=" + encodeURIComponent(repo);
  }
  return { TEAM, STATES, LONGEST, word, slim, unclosed, misfit, model, between, handovers, past, history, ledger, given, periods, SPANS, timeline, chat, ago };
})();
if (typeof module !== "undefined") module.exports = Board;
