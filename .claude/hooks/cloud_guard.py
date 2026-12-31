"""PreToolUse guard for cloud runs only. It stops ordinary mistakes; branch rules and the merge gate on GitHub are the real barrier.

Office files are closed. The founder opens single files for one task in office/grants.json on main; a run may then change exactly those, on that task's branch,
while the task is being worked on. GitHub is asked for both, because names such as origin/main can be moved here. What it cannot read or decide in time, it refuses."""
import datetime as dt
import json
import os
import re
import shlex
import signal
import subprocess
import sys

BAD = [
    (r"git\s+push\b[^|;&]*(\s--force|\s-f\b|\s--delete|\s-d\b|\s--mirror|\s\+\S|\s:\S)", "no forced or deleting pushes"),
    (r"git\s+push\b[^|;&]*[\s:/]main(\s|$|[;&|])", "main changes only through a pull request"),
    (r"gh\s+pr\s+merge|pulls/\d+/merge", "merging is done by the gate or the founder"),
    (r"rulesets|branches/[^\s]*/protection|interaction-limits|actions/(permissions|variables|secrets)|gh\s+(variable|secret|ruleset)\b", "repository controls belong to the founder"),
    (r"gh\s+repo\s+(edit|delete|rename|archive)", "repository settings belong to the founder"),
    (r"(?is)git\s.*co-authored-by", "commits carry no co-author line (founder's rule)"),
    (r"CW-APPROVE", "only the founder approves"),
]
CLOSED = r"(^|/)(\.github|\.claude|office|docs/archive|docs/office)/|(^|/)(CLAUDE|AGENTS)\.md$"
NEVER = r"(^|/)(\.github|\.claude|office/ci|docs/archive)/|(^|/)office/((office|ruleset|grants)\.json|FOUNDER\.md)$|(^|/)(CLAUDE|AGENTS)\.md$"  # no grant opens these
STANDING = r"office/(board/((model|page|scene)\.js|board\.css|index\.html)|(ledger|page_stub)\.js|test_office\.py)|docs/office/(DESIGN|ACCEPTANCE|CONTEXT|RECORDS|TALK|PILOT)\.md"  # the policy can open no other
FIELDS = {"id", "stream", "routine", "approved", "max_files", "max_lines", "max_added", "max_merges_24h", "until"}
RULES = "office rules change only with the founder"
REPO = "elkantongg/content-warrior"
SECONDS = 7  # .claude/settings.json allows 10, and a call that is cut off there would go through
PUSH = r"\bgit(?:\s+(?:-[Cc]\s*\S+|--?[\w-]+(?:=\S+)?))*\s+push\b([^\n;|&)]*)"

OUTPUT = r"""(?:(?<!\S)\d)?>&\d|(?:&|(?<!\S)\d)?>>?[ \t]*[^\s;|&'"$()\\`]+"""  # where output goes says nothing about what is pushed


def run(*a, where=None):
    return subprocess.run(a, cwd=where, check=True, capture_output=True, text=True, env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}).stdout


def project():
    """The one folder this run works in, and its branch."""
    root = os.path.realpath(os.environ["CLAUDE_PROJECT_DIR"])
    if os.path.realpath(run("git", "rev-parse", "--show-toplevel", where=root).strip()) != root:
        raise ValueError("not the repository's own folder")
    return root, run("git", "symbolic-ref", "--short", "HEAD", where=root).strip()


def standing(policy, body):
    """The files of the founder's standing policy that this task names. A policy that is missing, malformed or out of its 14 days opens nothing."""
    if not isinstance(policy, dict) or set(policy) != FIELDS or policy["stream"] != "office":
        return []
    if not isinstance(policy["id"], str) or any(type(policy[k]) is not int or policy[k] < 1 for k in ("max_files", "max_lines", "max_added", "max_merges_24h")):
        return []
    if not all(isinstance(policy[k], list) for k in ("routine", "approved")):
        return []
    try:
        left = (dt.date.fromisoformat(policy["until"]) - dt.datetime.now(dt.timezone.utc).date()).days
    except (TypeError, ValueError):
        return []
    named = re.findall(r"^Files: (.+)$", body.replace("\r\n", "\n"), re.M)
    if not 0 <= left <= 14 or len(named) != 1:
        return []
    listed = policy["routine"] + policy["approved"]
    return [f for f in (x.strip(" `") for x in named[0].split(",")) if f in listed and re.fullmatch(STANDING, f)]


def granted(branch):
    """The files the founder has opened for the task of this branch, by name or by the standing policy: from main on GitHub, and only while the task is active."""
    n = re.fullmatch(r"claude/cw-task-([1-9][0-9]*)", branch)
    if not n:
        return []
    task = json.loads(run("gh", "api", "repos/%s/issues/%s" % (REPO, n[1])))
    body = task["body"] or "x"
    if task["state"] != "open" or task["user"]["login"] != REPO.split("/")[0] or "pull_request" in task or "cw:active" not in [x["name"] for x in task["labels"]] or body.splitlines()[0] != "Stream: office":
        return []
    grants = json.loads(run("gh", "api", "-H", "Accept: application/vnd.github.raw+json", "repos/%s/contents/office/grants.json?ref=main" % REPO))
    files = grants.get(n[1], [])
    return [f for f in (files if isinstance(files, list) else []) + standing(grants.get("standing"), body) if not re.search(NEVER, f)]


def edit(path, cwd):
    path = os.path.join(cwd, path)
    real = os.path.realpath(path)
    if not re.search(CLOSED, path) and not re.search(CLOSED, real):
        return None
    root, branch = project()
    name = os.path.relpath(real, root)
    return None if not re.search(NEVER, real) and name in granted(branch) else RULES


def push(command):
    """Only the branch that is checked out goes to GitHub, under its own name; and no closed file with it, however it was changed."""
    root, branch = project()
    if branch == "main":
        return "main changes only through a pull request"
    for rest in re.findall(PUSH, command):
        words = [w for w in shlex.split(rest) if w not in ("-u", "-q", "--set-upstream", "--quiet")]
        if words[:1] != ["origin"] or words[1:] not in (["HEAD"], [branch], ["HEAD:" + branch]):
            return "use `git push -u origin HEAD`; other forms are not checked"
    if len(re.findall(PUSH, command)) != len(re.findall(r"\bgit\s+push\b", command)):
        return "use `git push -u origin HEAD`, without options before `push`"
    main = json.loads(run("gh", "api", "repos/%s/git/ref/heads/main" % REPO))["object"]["sha"]
    try:
        base = run("git", "merge-base", main, "HEAD", where=root).strip()
    except subprocess.CalledProcessError:
        return "run `git fetch origin main` first, or `git fetch --unshallow origin main`"
    diff = ("git", "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z")
    names = [n for a in ((base,), ("--cached", base), (base, "HEAD")) for n in run(*diff, *a, where=root).split("\0")] + run("git", "ls-files", "-o", "-z", "--exclude-standard", where=root).split("\0")
    shut = {n for n in names if re.search(CLOSED, n)}
    shut = sorted(shut - set(granted(branch))) if shut else []
    return "%s (%s)" % (RULES, ", ".join(shut[:3])) if shut else None


def judge(d):
    i = d.get("tool_input", {})
    if d.get("tool_name") != "Bash":
        return edit(i.get("file_path") or i["notebook_path"], d.get("cwd") or os.getcwd())
    why = next((w for p, w in BAD if re.search(p, i["command"])), None)
    if why or not re.search(PUSH, i["command"]):
        return why
    said = re.sub(OUTPUT, " ", i["command"])
    return push(said) if len(re.findall(PUSH, said)) == len(re.findall(PUSH, i["command"])) else "use `git push -u origin HEAD`; this form was not understood"


def late(*_):
    raise TimeoutError


if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
    try:
        signal.signal(signal.SIGALRM, late)
        signal.alarm(SECONDS)
        why = judge(json.load(sys.stdin))
    except Exception as e:  # an error would let the call through
        why = "the guard could not decide (%s)" % type(e).__name__
    if why:
        print("Refused: %s.%s" % (why, "" if re.match("(use|run) `", why) else " Report it as blocked instead of working around it."), file=sys.stderr)
        sys.exit(2)
