"""PreToolUse guard for cloud runs only. It stops ordinary mistakes; branch rules and the merge gate on GitHub are the real barrier.

Office files are closed. The founder opens single files for one task in office/grants.json on main; a run may then change exactly those, on that task's branch.
What it cannot read or decide, it refuses."""
import json
import os
import re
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
NEVER = r"^(\.github|\.claude|office/ci|docs/archive)/|^office/(office|ruleset|grants)\.json$|^docs/office/FOUNDER\.md$|(^|/)(CLAUDE|AGENTS)\.md$"  # no grant opens these
RULES = "office rules change only with the founder"


def git(where, *a):
    return subprocess.run(["git", "-C", where, *a], check=True, capture_output=True, text=True, timeout=4).stdout


def granted(root, name):
    """Is this file open for the task whose branch is checked out? Only main counts, never the branch's own copy of the grants."""
    branch = re.fullmatch(r"claude/cw-task-([1-9][0-9]*)", git(root, "symbolic-ref", "--short", "HEAD").strip())
    if not branch or re.search(NEVER, name):
        return False
    return name in json.loads(git(root, "show", "refs/remotes/origin/main:office/grants.json")).get(branch[1], [])


def edit(path, cwd):
    path = os.path.join(cwd, path)
    real = os.path.realpath(path)
    if not re.search(CLOSED, path) and not re.search(CLOSED, real):
        return None
    where = os.path.dirname(real)
    while not os.path.isdir(where):
        where = os.path.dirname(where)
    root = os.path.realpath(git(where, "rev-parse", "--show-toplevel").strip())
    return None if granted(root, os.path.relpath(real, root)) else RULES


def push(cwd):
    """However a file was changed, by the editor or by a command: a closed one is not pushed."""
    root = git(cwd, "rev-parse", "--show-toplevel").strip()
    base = git(root, "merge-base", "refs/remotes/origin/main", "HEAD").strip()
    names = git(root, "diff", "--name-only", "--no-renames", "-z", base) + git(root, "diff", "--name-only", "--no-renames", "-z", base, "HEAD") + git(root, "ls-files", "-o", "-z", "--exclude-standard")
    shut = sorted({n for n in names.split("\0") if n and re.search(CLOSED, n) and not granted(root, n)})
    return "%s (%s)" % (RULES, ", ".join(shut[:3])) if shut else None


def judge(d):
    i, cwd = d.get("tool_input", {}), d.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if d.get("tool_name") != "Bash":
        return edit(i.get("file_path") or i["notebook_path"], cwd)
    why = next((w for p, w in BAD if re.search(p, i["command"])), None)
    return why or (push(cwd) if re.search(r"\bgit\b[^|;&]*\spush\b", i["command"]) else None)


if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
    try:
        why = judge(json.load(sys.stdin))
    except Exception as e:  # an error would let the call through
        why = "the guard could not decide (%s)" % type(e).__name__
    if why:
        print("Refused: %s. Report it as blocked instead of working around it." % why, file=sys.stderr)
        sys.exit(2)
