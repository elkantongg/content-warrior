"""Issue #280: each question in the table of docs/office/RECORDS.md is answered by its own kind of record.

tests/test_office_records.py (#266) proves that every address points to something. This one proves that it points to the right thing: "who works
now" is the history of the office's own `lock_branch` of office/office.json and no other branch, and so on for every row. A row that is missing,
added or repeated fails too: change ROWS together with the table. The order of the rows is free. Nothing is asked of the network.
"""
import json
import os
import re
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = os.path.join(ROOT, "docs/office/RECORDS.md")

with open(os.path.join(ROOT, "office/office.json"), encoding="utf-8") as f:
    OFFICE = json.load(f)
WEB = re.escape("https://github.com/%s/" % OFFICE["repo"])
RAW = re.escape("https://raw.githubusercontent.com/%s/main/" % OFFICE["repo"])


def history(branch):
    return WEB + re.escape("commits/%s.atom" % branch)


def workflow(name):
    return WEB + re.escape("actions/workflows/" + name)


def own(path):
    return RAW + re.escape(path)


# question -> the one address its row may give, as a pattern of the whole address
ROWS = {
    "Which tasks exist and in which state": WEB + re.escape("issues?q=label%3Acw%3Atask"),
    "What happened in one task": WEB + r"issues/\d+",
    "What was changed and checked": WEB + r"pull/\d+",
    "Who works now": history(OFFICE["lock_branch"]),
    "All merges": history("main"),
    "Test runs": workflow("cw-tests.yml"),
    "Merge gate": workflow("cw-gate.yml"),
    "Is the office accepted, and on what evidence": own("docs/office/ACCEPTANCE.md"),
    "What comes next": own("docs/backlog/PRODUCT.md"),
    "Rules": own("docs/office/CHARTER.md"),
}


def rows(text):
    """(question, addresses of the address cell) for every row of the table."""
    found = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if cells[0] == "Question" or not cells[0].strip("-: "):
            continue  # the head and the line under it
        found.append((cells[0], re.findall(r"https?://[^\s<>()\[\]\"'`]+", cells[1] if len(cells) > 1 else "")))
    return found


def faults(path):
    """Everything wrong with the table of the document at this path."""
    with open(path, encoding="utf-8") as f:
        table = rows(f.read())
    questions = [q for q, _ in table]
    wrong = ["no row: %s" % q for q in ROWS if q not in questions]
    wrong += ["row repeated: %s" % q for q in ROWS if questions.count(q) > 1]
    for question, addresses in table:
        if question not in ROWS:
            wrong.append("unknown question: %s" % question)
        elif len(addresses) != 1 or not re.fullmatch(ROWS[question], addresses[0]):
            wrong.append("wrong address for %s: %s" % (question, " ".join(addresses) or "none"))
    return wrong


class Rows(unittest.TestCase):
    def setUp(self):
        with open(RECORDS, encoding="utf-8") as f:
            self.text = f.read()
        self.line = {line.split("|")[1].strip(): line for line in self.text.splitlines() if line.startswith("|")}
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def copy(self, text):
        """The faults of a changed copy of the document, in a temporary folder."""
        self.assertNotEqual(self.text, text, "the copy was not changed")
        path = os.path.join(self.tmp.name, "RECORDS.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return faults(path)

    def address(self, question):
        return dict(rows(self.text))[question][0]

    def test_every_question_has_its_own_record(self):
        self.assertEqual([], faults(RECORDS))

    def test_swapped_rows_are_refused(self):
        for one, two in (("Who works now", "All merges"), ("Test runs", "Merge gate"), ("What comes next", "Rules")):
            with self.subTest(one=one, two=two):
                a, b = self.address(one), self.address(two)
                wrong = self.copy(self.text.replace(a, "\0").replace(b, a).replace("\0", b))
                self.assertEqual(["wrong address for %s: %s" % (one, b), "wrong address for %s: %s" % (two, a)], wrong)

    def test_wrong_branch_is_refused(self):
        lock = "commits/%s.atom" % OFFICE["lock_branch"]
        for question, old, new in (
            ("Who works now", lock, "commits/main.atom"),
            ("Who works now", lock, "commits/claude/cw-task-1.atom"),
            ("All merges", "commits/main.atom", lock),
            ("Rules", "/main/", "/%s/" % OFFICE["lock_branch"]),
        ):
            with self.subTest(question=question, new=new):
                line = self.line[question]
                wrong = self.copy(self.text.replace(line, line.replace(old, new)))
                self.assertEqual(["wrong address for %s: %s" % (question, self.address(question).replace(old, new))], wrong)

    def test_missing_row_is_refused(self):
        for question in ROWS:
            with self.subTest(question=question):
                self.assertEqual(["no row: %s" % question], self.copy(self.text.replace(self.line[question] + "\n", "")))


if __name__ == "__main__":
    unittest.main()
