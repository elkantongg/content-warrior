"""PreToolUse guard for cloud runs only. It stops ordinary mistakes; branch rules and the merge gate on GitHub are the real barrier."""
import json
import os
import re
import sys

if os.environ.get("CLAUDE_CODE_REMOTE") != "true":
    sys.exit(0)
d = json.load(sys.stdin)
i = d.get("tool_input", {})
BAD = [
    (r"git\s+push\b[^|;&]*(\s--force|\s-f\b|\s--delete|\s-d\b|\s--mirror|\s\+\S|\s:\S)", "no forced or deleting pushes"),
    (r"git\s+push\b[^|;&]*[\s:/]main(\s|$|[;&|])", "main changes only through a pull request"),
    (r"gh\s+pr\s+merge|pulls/\d+/merge", "merging is done by the gate or the founder"),
    (r"rulesets|branches/[^\s]*/protection|interaction-limits|actions/(permissions|variables|secrets)|gh\s+(variable|secret|ruleset)\b", "repository controls belong to the founder"),
    (r"gh\s+repo\s+(edit|delete|rename|archive)", "repository settings belong to the founder"),
    (r"(?is)git\s.*co-authored-by", "commits carry no co-author line (founder's rule)"),
    (r"CW-APPROVE", "only the founder approves"),
]
why = None
if d.get("tool_name") == "Bash":
    why = next((w for p, w in BAD if re.search(p, i.get("command", ""))), None)
elif re.search(r"(^|/)(\.github|\.claude|office|docs/archive|docs/office)/|(^|/)(CLAUDE|AGENTS)\.md$", i.get("file_path", "")):
    why = "office rules change only with the founder"
if why:
    print("Refused: %s. Report it as blocked instead of working around it." % why, file=sys.stderr)
    sys.exit(2)
