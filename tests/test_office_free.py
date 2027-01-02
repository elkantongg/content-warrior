"""Issue #279, acceptance #199 F9, G13 and G14: a workflow that could cost money or need the founder's computer fails here, by the name of what it lost.

Criteria, fixed before the run, for every .yml and .yaml file in .github/workflows:
[runner]     every job runs on one of GitHub's free standard Linux runners, named in plain words. No larger, self-hosted, Mac or Windows machine, no
             expression, list or group, and no call of another workflow, which chooses its own machine.
[time limit] every job has `timeout-minutes`, a plain number below GitHub's own 360.
[secret]     no secret but GitHub's own token, and none handed on.
[charged]    no service, container, cache or Git LFS, and only the actions in ACTIONS. Judgement: GitHub's cache is free up to a size and artifacts are
             stored against a quota, so neither comes in without a decision. The one upload today, of the dashboard for GitHub Pages, is needed to publish
             it, is kept a day (the action's own default; another
             `retention-days` fails) and is free for a public repository.
[private]    every job stops if the repository turns private: its own `if` demands it, or it needs a job that does and does not run regardless.
A file written in a way the small reader here does not know fails as [unreadable]: PyYAML is not on the test machines.
Not shown here: what a script of a `run:` step does, what GitHub's settings allow, and whether GitHub names the repository in the event of a scheduled
run (without it, `private != true` and `private == false` both hold). GitHub's prices are as last read, not asked for here. No network.
"""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
RUNNERS = {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04"}
ACTIONS = {"actions/checkout", "actions/setup-python", "actions/upload-pages-artifact", "actions/deploy-pages"}
LACKING = {}  # (file, property): why it lacks it today. None does.
STOPS = {"github.event.repository.private == false", "github.event.repository.private != true"}


# ---------- a reader for the part of YAML that workflows here use; anything else is refused ----------
class Unreadable(Exception):
    pass


KEY = re.compile(r"([A-Za-z0-9_.-]+):(?: +(.*))?$")
BLOCK = re.compile(r"([|>])[+-]?(?: +#.*)?$")


def quoted(s, i):
    m = (re.compile(r'"([^"\\]*)"') if s[i] == '"' else re.compile(r"'((?:[^']|'')*)'")).match(s, i)  # no escapes: they can spell any word
    if not m:
        raise Unreadable("quoted text: " + s)
    return (m[1] if s[i] == '"' else m[1].replace("''", "'")), m.end()


def flow(s, i):
    """A value inside {...} or [...] on one line, or a quoted one."""
    while s[i:i + 1] == " ":
        i += 1
    if s[i:i + 1] in ('"', "'"):
        return quoted(s, i)
    if s[i:i + 1] in ("{", "["):
        end, out = ("}", {}) if s[i] == "{" else ("]", [])
        i += 1
        while True:
            while s[i:i + 1] == " ":
                i += 1
            if s[i:i + 1] == end:
                return out, i + 1
            if end == "}":
                m = re.compile(r"([A-Za-z0-9_.-]+): +").match(s, i)
                if not m or m[1] in out:
                    raise Unreadable("mapping in braces: " + s)
                out[m[1]], i = flow(s, m.end())
            else:
                item, i = flow(s, i)
                out.append(item)
            while s[i:i + 1] == " ":
                i += 1
            if s[i:i + 1] == ",":
                i += 1
            elif s[i:i + 1] != end:
                raise Unreadable("braces not closed on their line: " + s)
    m = re.compile(r"[^,\[\]{}#]*").match(s, i)
    return plain(m[0].strip()), m.end()


def plain(v):
    if not v or v[0] in "&*!%@`|>,]}#?" or v.startswith("- ") or ": " in v or v.endswith(":"):
        raise Unreadable("value: " + v)
    return v


def inline(v):
    if v[0] in "\"'{[":
        out, i = flow(v, 0)
        if not re.fullmatch(r"(?: +#.*)? *", v[i:]):
            raise Unreadable("text after a value: " + v)
        return out
    return plain(v.split(" #")[0].strip())


def read_yaml(text):
    if "\t" in text:
        raise Unreadable("a tab")
    lines = text.split("\n")
    if lines != text.splitlines() and lines[:-1] != text.splitlines():
        raise Unreadable("an unusual line break")

    def indent(i):
        return len(lines[i]) - len(lines[i].lstrip(" "))

    def skip(i):
        while i < len(lines) and (not lines[i].strip() or lines[i].lstrip().startswith("#")):
            i += 1
        return i

    def item(i):
        return lines[i].lstrip() == "-" or lines[i].lstrip().startswith("- ")

    def node(i):
        return (sequence if item(i) else mapping)(i, indent(i))

    def mapping(i, n):
        out = {}
        while i < len(lines) and indent(i) == n and not item(i):
            m = KEY.match(lines[i][n:].rstrip())
            if not m or m[1] in out:
                raise Unreadable("line %d: %s" % (i + 1, lines[i].strip()))
            key, v = m[1], (m[2] or "").strip()
            i += 1
            block = BLOCK.match(v)
            if block:
                part = []
                while i < len(lines) and (not lines[i].strip() or indent(i) > n):
                    part.append(lines[i].lstrip(" "))  # spaces at the end are part of the value
                    i += 1
                while part and not part[-1].strip():
                    part.pop()
                if part and not part[0]:
                    raise Unreadable("line %d: a block that begins empty" % i)
                kept = "" if block[0].split("#")[0].strip().endswith("-") else "\n"  # without `-` the value ends in a line break
                out[key] = ("\n" if block[1] == "|" else " ").join(part) + kept
                i = skip(i)
            elif v and not v.startswith("#"):
                out[key] = inline(v)
                i = skip(i)
            else:
                i = skip(i)
                inner = i < len(lines) and (indent(i) > n or indent(i) == n and item(i))
                out[key], i = node(i) if inner else (None, i)
            if i < len(lines) and indent(i) > n:
                raise Unreadable("line %d goes on from the one before" % (i + 1))
        return out, i

    def sequence(i, n):
        out = []
        while i < len(lines) and indent(i) == n and item(i):
            rest = lines[i][n + 1:].strip()
            if KEY.match(rest):
                lines[i] = " " * (len(lines[i]) - len(lines[i][n + 1:].lstrip(" "))) + rest
                value, i = mapping(i, indent(i))
            else:
                if not rest:
                    raise Unreadable("line %d: an item on its own line" % (i + 1))
                value, i = inline(rest), skip(i + 1)
            out.append(value)
            if i < len(lines) and indent(i) > n:
                raise Unreadable("line %d goes on from the one before" % (i + 1))
        return out, i

    start = skip(0)
    if start == len(lines) or indent(start) or item(start):
        raise Unreadable("no mapping at the top")
    out, end = mapping(start, 0)
    if end != len(lines):
        raise Unreadable("line %d" % (end + 1))
    return out


# ---------- the five properties ----------
def strings(x, key=""):
    """(key, text) for everything written in the file, comments apart."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield "", k
            yield from strings(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v, key)
    elif x is not None:
        yield key, x


def conjuncts(expr):
    """The parts of an expression that must all hold; none if an `||` can go round them, or if GitHub would read it as text, which always holds:
    `${{ }}` counts only as the one thing that is the whole value, not even a space or a line break beside it."""
    if "${{" in expr:
        whole = re.fullmatch(r"\$\{\{(.*)\}\}", expr, re.S)
        if not whole or re.search(r"\$\{\{|\}\}", re.sub(r"'[^']*'", "", whole[1])):
            return []
        expr = whole[1]
    parts, depth, last = [], 0, 0
    for m in re.finditer(r"'[^']*'|\(|\)|&&|\|\|", expr):
        if m[0] in "()":
            depth += 1 if m[0] == "(" else -1
        elif not depth and m[0] == "||":
            return []
        elif not depth and m[0] == "&&":
            parts.append(expr[last:m.start()])
            last = m.end()
    return [p.strip() for p in parts + [expr[last:]]]


def stops(jobs, name, seen=()):
    job = jobs.get(name)
    if name in seen or not isinstance(job, dict):
        return False
    cond = job.get("if") or ""
    if not isinstance(cond, str):
        return False
    if STOPS & set(conjuncts(cond)):
        return True
    needs = job.get("needs") or []
    if "${{" in cond and not conjuncts(cond):
        return False
    return not re.search(r"(?i)\b(success|always|failure|cancelled)\s*\(", cond) and any(stops(jobs, n, seen + (name,)) for n in ([needs] if isinstance(needs, str) else needs))


def faults(text):
    """[(property, what is wrong)] of one workflow file."""
    try:
        flowdoc = read_yaml(text)
        jobs = flowdoc.get("jobs")
        if not isinstance(jobs, dict) or not jobs or not all(isinstance(j, dict) for j in jobs.values()):
            raise Unreadable("no jobs that can be read")
    except (Unreadable, IndexError, RecursionError) as e:
        return [("unreadable", str(e))]
    out = []
    for key, s in strings(flowdoc):
        if s.lower() == "secrets" or (key == "if" or "${{" in s) and re.search(r"(?i)(?<![\w.-])secrets\b(?!\.GITHUB_TOKEN\b)", s):
            out.append(("secret", "a secret other than GitHub's own token: " + s))
    for name, job in jobs.items():
        def bad(prop, what):
            out.append((prop, "job %s: %s" % (name, what)))
        if "uses" in job:
            bad("runner", "calls another workflow, which chooses its own machine: %s" % job["uses"])
        elif not isinstance(job.get("runs-on"), str) or job["runs-on"] not in RUNNERS:
            bad("runner", "runs on %r, not on a free standard Linux runner named in plain words" % (job.get("runs-on"),))
        limit = job.get("timeout-minutes")
        if not (isinstance(limit, str) and re.fullmatch(r"[1-9]\d*", limit) and int(limit) < 360):
            bad("time limit", "timeout-minutes is %r" % (limit,))
        for k in ("services", "container"):
            if k in job:
                bad("charged", "has `%s`" % k)
        steps = job.get("steps") or []
        if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
            bad("unreadable", "steps that cannot be read")
            steps = []
        for step in steps:
            if "uses" in step and str(step["uses"]).split("@")[0] not in ACTIONS:
                bad("charged", "uses %s, which is not among the actions known to cost nothing" % step["uses"])
            given = step.get("with") or {}
            if not isinstance(given, dict):
                bad("unreadable", "`with` that cannot be read")
                continue
            for k, v in given.items():
                if ("cache" in k.lower() or k.lower() == "lfs") and v != "false":
                    bad("charged", "asks for `%s: %s`" % (k, v))
                if k.lower() == "retention-days" and v != "1":
                    bad("charged", "keeps an upload for %s days, more than one" % v)
        if not stops(jobs, name):
            bad("private", "does not stop when the repository turns private")
    return out


def check(folder):
    """One line for every fault of every workflow in the folder."""
    files = sorted(p for p in folder.iterdir() if p.suffix in (".yml", ".yaml"))
    return ["[%s] %s: %s" % (prop, f.name, what) for f in files for prop, what in faults(f.read_text(encoding="utf-8")) if (f.name, prop) not in LACKING]


def named(found):
    return {line[1:line.index("]")] for line in found}


# Property: (file, what is there, what a broken copy has instead).
BROKEN = {
    "runner": ("cw-tests.yml", "runs-on: ubuntu-24.04", "runs-on: macos-latest"),
    "time limit": ("cw-watch.yml", "    timeout-minutes: 5\n", ""),
    "secret": ("cw-gate.yml", "GH_TOKEN: ${{ github.token }}", "GH_TOKEN: ${{ secrets.PAID_KEY }}"),
    "charged": ("cw-tests.yml", 'with: {python-version: "3.13"}', 'with: {python-version: "3.13", cache: pip}'),
    "private": ("cw-timer.yml", " && github.event.repository.private != true", ""),
}
# Other ways round each property: they must not pass either.
ROUND = {
    "runner": [("cw-tests.yml", "runs-on: ubuntu-24.04", "runs-on: " + x) for x in (
        "self-hosted", "windows-latest", "ubuntu-latest-16-cores", "[self-hosted, linux]", "${{ matrix.os }}", "{group: big}",
        "\n      - ubuntu-latest")] + [("cw-watch.yml", "    runs-on: ubuntu-latest\n", "    uses: a/b/.github/workflows/c.yml@main\n")],
    "time limit": [("cw-watch.yml", "    timeout-minutes: 5\n", "    timeout-minutes: %s\n" % x) for x in ("360", "${{ vars.T }}", "0")],
    "secret": [("cw-gate.yml", "GH_TOKEN: ${{ github.token }}", "GH_TOKEN: " + x) for x in (
        "${{ secrets['PAID_KEY'] }}", "${{ toJSON(secrets) }}", "${{ Secrets.PAID_KEY }}", "\"${{ secrets [ 'GITHUB_TOKEN' ] }}\"")]
        + [("cw-gate.yml", "    runs-on:", "    secrets: inherit\n    runs-on:"), ("cw-watch.yml", "vars.CW_OFFICE == 'on' &&", "secrets.PAID_KEY != '' &&")],
    "charged": [("cw-timer.yml", "    runs-on: ubuntu-latest\n", "    runs-on: ubuntu-latest\n    %s\n" % x) for x in ("services: {db: {image: postgres}}", "container: node:22")]
        + [("cw-timer.yml", "    steps:\n", "    steps:\n      - uses: %s\n" % x) for x in (
            "actions/cache@v4", "actions/cache/save@v4", "actions/upload-artifact@v4", "actions/setup-go@v5", "docker://alpine")]
        + [("cw-tests.yml", "{fetch-depth: 0,", "{lfs: true, fetch-depth: 0,"), ("cw-board.yml", "{path: office/board}", "{path: office/board, retention-days: 90}")],
    "private": [("cw-timer.yml", "github.event.repository.private != true &&", x) for x in (
        "github.event.repository.private != true ||", "(github.event.repository.private != true || true) &&", "github.event_name != 'x' &&")]
        + [("cw-board.yml", "    needs: build\n", "")]
        + [("cw-board.yml", "    needs: build\n", "    needs: build\n    if: %s\n" % x) for x in (
            "always()", "${{ !success() }}", "success() || true", "success() && github.ref != 'x'", "${{ false }} || true")]
        + [("cw-board.yml", "if: github.event.repository.private == false && github.ref == 'refs/heads/main'", "if: " + x) for x in (
            "${{ github.event.repository.private == false }} && github.ref == 'x'",
            "${{ github.ref }} && github.event.repository.private == false && ${{ github.ref }}",
            "\"${{ github.event.repository.private == false }} \"",
            "|\n      ${{ github.event.repository.private == false }}",
            ">\n      ${{ github.event.repository.private == false }}",
            "|+\n      ${{ github.event.repository.private == false }}",
            ">+\n      ${{ github.event.repository.private == false }}",
            "|-\n      ${{ github.event.repository.private == false }}  ")],
    "unreadable": [("cw-timer.yml", "    runs-on: ubuntu-latest\n", x) for x in (
        '    "runs-on": ubuntu-latest\n', "    runs-on: &m ubuntu-latest\n", "    runs-on: *m\n", "    <<: *job\n    runs-on: ubuntu-latest\n",
        "    runs-on: ubuntu-latest\n      -large\n", "    runs-on: ubuntu-latest\n    runs-on: macos-latest\n", "    runs-on:\tubuntu-latest\n",
        "    runs-on: !!str ubuntu-latest\n", "    env: {A: 1,\n      B: 2}\n")]
        + [("cw-timer.yml", "jobs:\n", "jobs: {}\n---\njobs:\n")],
}


class Free(unittest.TestCase):
    def broken(self, file, old, new, suffix=".yml"):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "w"
            shutil.copytree(WORKFLOWS, copy)
            text = (copy / file).read_text(encoding="utf-8")
            self.assertIn(old, text, "%s no longer holds what this copy breaks" % file)
            (copy / file).unlink()
            (copy / file).with_suffix(suffix).write_text(text.replace(old, new, 1), encoding="utf-8")
            return check(copy)

    def test_no_workflow_can_cost_money_or_need_the_founders_computer(self):
        self.assertTrue(list(WORKFLOWS.glob("*.yml")))
        self.assertEqual(check(WORKFLOWS), [])

    def test_every_excuse_is_still_needed(self):
        for file, prop in LACKING:
            self.assertIn(prop, [p for p, _ in faults((WORKFLOWS / file).read_text(encoding="utf-8"))], file)

    def test_each_property_fails_on_its_own_by_name(self):
        for prop, change in BROKEN.items():
            for suffix in (".yml", ".yaml"):
                with self.subTest(prop, suffix=suffix):
                    found = self.broken(*change, suffix=suffix)
                    self.assertEqual(named(found), {prop}, found)

    def test_there_is_no_way_round(self):
        for prop, changes in ROUND.items():
            for change in changes:
                with self.subTest(prop, change=change[2]):
                    self.assertIn(prop, named(self.broken(*change)))


if __name__ == "__main__":
    unittest.main()
