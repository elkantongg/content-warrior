"""Issue #266: the public list of records, docs/office/RECORDS.md, cannot point to something missing.

Every address in it is read and must be one of the kinds below. A file on `main`, a workflow, the page and a file of the page must be in the
repository, or be written by office/ledger.js, which makes the page's data before it is published. A branch must be `main` or the office's own
`lock_branch` of office/office.json. An address of any other kind fails: add the kind here together with the address. Nothing is asked of the network.
"""
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = "docs/office/RECORDS.md"
PAGE_DIR = "office/board"  # what cw-board publishes

with open(os.path.join(ROOT, "office/office.json"), encoding="utf-8") as f:
    OFFICE = json.load(f)
OWNER, NAME = OFFICE["repo"].split("/")
BRANCHES = ("main", OFFICE["lock_branch"])


def exists(path):
    return os.path.isfile(os.path.join(ROOT, path))


def written():
    """The files office/ledger.js writes into the page's folder: the names its own split() gives."""
    code = "console.log(JSON.stringify(Object.keys(require(process.argv[1]).split({made:'',work:[],entries:[]}))))"
    r = subprocess.run(["node", "-e", code, os.path.join(ROOT, "office/ledger.js")], capture_output=True, text=True, check=True, timeout=60)
    return set(json.loads(r.stdout))


def fault(address, made):
    """Why the address is wrong, or None."""
    def file(path):
        return None if exists(path) else "no file %s" % path

    def branch(name):
        return None if name in BRANCHES else "branch %s is not one of %s" % (name, ", ".join(BRANCHES))

    web = "https://github.com/%s/" % re.escape(OFFICE["repo"])
    m = re.fullmatch(web + r"(?:issues(?:\?q=[^#]*)?|issues/\d+|pull/\d+)", address)
    if m:
        return None  # tasks and pull requests are GitHub's records, not files
    m = re.fullmatch(web + r"commits/(.+)\.atom", address)
    if m:
        return branch(m[1])
    m = re.fullmatch(web + r"actions/workflows/([^/?#]+)", address)
    if m:
        return file(".github/workflows/" + m[1])
    m = re.fullmatch(r"https://raw\.githubusercontent\.com/%s/main/(.+)" % re.escape(OFFICE["repo"]), address)
    if m:
        return file(m[1])
    m = re.fullmatch(r"https://%s\.github\.io/%s/(.*)" % (re.escape(OWNER), re.escape(NAME)), address)
    if m:
        name = m[1] or "index.html"
        return None if name in made else file("%s/%s" % (PAGE_DIR, name))
    return "unknown kind of address"


def addresses(text):
    return [a.rstrip(".,;:") for a in re.findall(r"https?://[^\s|<>()\[\]\"'`]+", text)]


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Records(unittest.TestCase):
    def test_every_address_points_to_something(self):
        with open(os.path.join(ROOT, RECORDS), encoding="utf-8") as f:
            found = addresses(f.read())
        self.assertTrue(found, "no address read in " + RECORDS)
        made = written()
        self.assertEqual([], ["%s: %s" % (a, why) for a in found for why in [fault(a, made)] if why])

    def test_wrong_addresses_are_refused(self):
        web, made = "https://github.com/%s/" % OFFICE["repo"], written()
        for address in (
            "https://raw.githubusercontent.com/%s/main/docs/office/CHARTERS.md" % OFFICE["repo"],
            web + "actions/workflows/cw-test.yml",
            web + "commits/claude/cw-locks.atom",
            "https://%s.github.io/%s/ledgers.json" % (OWNER, NAME),
            web + "wiki",
            "https://example.com/",
        ):
            with self.subTest(address=address):
                self.assertIsNotNone(fault(address, made))


if __name__ == "__main__":
    unittest.main()
