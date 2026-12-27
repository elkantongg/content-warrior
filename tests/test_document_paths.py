"""Issue #205: the office's and the backlog's documents must not point to files that do not exist.

The rule. A repository path is the first word of an inline backtick span that begins with one of PREFIXES
and ends in a file name with an extension; a `:line`, `::test` or `#section` behind it is cut off. So
folders, and commands that only mention a path further on, are not read. Left out as well:
  placeholders      the word holds `<`, `>`, `...` or the one-character ellipsis
  wildcards         the word holds `*`, `?`, `[` or `{`
  shortened lists   a folder after the first is a code in capitals and digits, as in `docs/A1/B/C_X.md`

KNOWN_MISSING names what is missing today, by document, with the reason. The reasons for pull requests
were checked against GitHub on 2026-12-27. An entry that exists again, or that its document no longer
names, fails the test until it is taken out.
"""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCUMENTS = ("docs/office/*.md", "docs/backlog/*.md", "docs/DOCS_MAP.md", "AGENTS.md", "CLAUDE.md")
PREFIXES = ("docs/", "cw/", "tests/", "office/", "autoeval/", "evidence/", ".claude/", ".github/")

KNOWN_MISSING = {
    "docs/backlog/INVENTORY.md": {
        "only on the branch of open pull request #1": (
            "docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md",
            "evidence/cloud_supplement/run0_no_time_binary.txt",
            "evidence/cloud_supplement/run1_unit.txt",
            "evidence/cloud_supplement/run2_supervised_a.txt",
            "evidence/cloud_supplement/run3_supervised_b.txt",
            "evidence/cloud_supplement/run4_smoke_unit.txt",
        ),
        "only on the branch of open pull request #3": (
            "docs/REGRESSION_EVIDENCE_MAP.md",
        ),
        "only on the branch of open pull request #5": (
            "docs/REGRESSION_EVIDENCE_MAP_02.md",
        ),
        "only on the branches of open pull requests #14, #16": (
            "docs/PARALLEL_OVERVIEW_DECISION_TRIAGE.md",
        ),
        "only on the branches of open pull requests #14, #16, #56, #58, #60": (
            "tests/test_parallel_overview_triage_browser.py",
        ),
        "only on the branches of open pull requests #18, #20": (
            "docs/PARALLEL_PRODUCTION_COVERAGE_TRACE.md",
        ),
        "only on the branches of open pull requests #18, #20, #56, #58, #60": (
            "tests/test_parallel_production_trace_browser.py",
        ),
        "only on the branches of open pull requests #22, #24": (
            "docs/PARALLEL_TIMELINE_CHECK_TRACE.md",
        ),
        "only on the branches of open pull requests #22, #24, #56, #58, #60": (
            "tests/test_parallel_timeline_check_browser.py",
        ),
        "only on the branches of open pull requests #26, #28": (
            "docs/PARALLEL_STUDIO_OPERATION_LINEAGE.md",
            "tests/test_parallel_studio_lineage_browser.py",
        ),
        "only on the branches of open pull requests #30, #32": (
            "docs/PARALLEL_DIRECTION_LINK_HISTORY.md",
        ),
        "only on the branches of open pull requests #30, #32, #56, #58, #60": (
            "tests/test_parallel_direction_link_history_browser.py",
        ),
        "only on the branches of open pull requests #34, #36": (
            "docs/PARALLEL_REFERENCE_MEASUREMENT_PROVENANCE.md",
        ),
        "only on the branches of open pull requests #34, #36, #56, #58, #60": (
            "tests/test_parallel_reference_measurement_provenance_browser.py",
        ),
        "only on the branches of open pull requests #38, #40": (
            "docs/PARALLEL_BRAND_KNOWLEDGE_LINEAGE.md",
        ),
        "only on the branches of open pull requests #38, #40, #56, #58, #60": (
            "tests/test_parallel_brand_knowledge_lineage_browser.py",
        ),
        "only on the branches of open pull requests #47, #49": (
            "docs/PARALLEL_UPLOAD_RECEIPTS.md",
        ),
        "only on the branches of open pull requests #47, #49, #56, #58, #60": (
            "tests/test_parallel_upload_receipts_browser.py",
        ),
        "only on the branch of open pull request #54": (
            "docs/PARALLEL_INTEGRATION_READINESS.md",
        ),
        "only on the branches of open pull requests #58, #60": (
            "docs/CLOUD_INTEGRATION_HARNESS_ACCEPTANCE.md",
        ),
        "only on the branches of open pull requests #62, #64": (
            "docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md",
            "tests/test_runs_continuity_browser.py",
        ),
        "only on the branches of open pull requests #66, #68": (
            "docs/AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md",
            "tests/test_agency_routing_continuity_browser.py",
        ),
        "only on the branches of open pull requests #70, #72": (
            "docs/OFFICE_TASK_CONTINUITY_ACCEPTANCE.md",
            "tests/test_office_task_continuity_browser.py",
        ),
        "only on the branches of open pull requests #78, #80": (
            "docs/OFFER_CONTINUITY_ACCEPTANCE.md",
            "tests/test_offer_continuity_browser.py",
        ),
        "only on the branches of open pull requests #86, #88": (
            "docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md",
            "tests/test_unreadable_reply_recovery_browser.py",
        ),
        "only on the branches of open pull requests #90, #92": (
            "docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md",
            "tests/test_premise_resolution_continuity_browser.py",
        ),
        "only on the branches of open pull requests #94, #96": (
            "docs/F3I_DELIVERABLE_EVIDENCE_ACCEPTANCE.md",
            "tests/test_f3i_deliverable_evidence_browser.py",
        ),
        "only on the branches of open pull requests #98, #100": (
            "docs/F2C_CONTRACT_DECISION_ACCEPTANCE.md",
            "tests/test_f2c_contract_decision_browser.py",
        ),
        "only on the branches of open pull requests #102, #104": (
            "docs/F3I_CURRENT_AUTHORITY_ACCEPTANCE.md",
            "tests/test_f3i_authority_browser.py",
        ),
        "only on the branches of open pull requests #106, #108": (
            "docs/F2B_GROUNDING_TRACE_ACCEPTANCE.md",
            "tests/test_f2b_trace_browser.py",
        ),
        "only on the branches of open pull requests #114, #116": (
            "docs/BRAND_PROFILE_ACCEPTANCE.md",
            "tests/test_brand_profile_browser.py",
        ),
        "only on the branches of open pull requests #118, #120": (
            "docs/PEC01_ACCEPTANCE.md",
            "tests/test_pec01_browser.py",
        ),
        "only on the branch of open pull request #120": (
            "tests/test_pec02_browser.py",
        ),
        "only on the branches of open pull requests #122, #124": (
            "docs/WIC01_ACCEPTANCE.md",
            "tests/test_wic01_browser.py",
        ),
        "only on the branch of open pull request #124": (
            "tests/test_wic02_browser.py",
        ),
        "only on the branches of open pull requests #126, #128": (
            "docs/GNC01_ACCEPTANCE.md",
            "tests/test_gnc01_browser.py",
        ),
        "only on the branch of open pull request #128": (
            "tests/test_gnc02_browser.py",
        ),
        "only on the branches of open pull requests #130, #132": (
            "docs/RLC01_ACCEPTANCE.md",
            "tests/test_rlc01_browser.py",
        ),
        "only on the branches of open pull requests #134, #136": (
            "docs/PCS01_ACCEPTANCE.md",
            "tests/test_pcs01_browser.py",
        ),
        "only on the branch of open pull request #138": (
            "docs/MBP01_ACCEPTANCE.md",
            "tests/test_mbp01_browser.py",
        ),
    },
    "docs/backlog/NON_PRODUCT.md": {
        "only on the branch of open pull request #1": (
            "docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md",
        ),
        "only on the branch of open pull request #3": (
            "docs/REGRESSION_EVIDENCE_MAP.md",
        ),
        "only on the branch of open pull request #54": (
            "docs/PARALLEL_INTEGRATION_READINESS.md",
        ),
    },
    "docs/backlog/PR_138.md": {
        "only on the branch of open pull request #138": (
            "docs/MBP01_ACCEPTANCE.md",
            "tests/test_mbp01_browser.py",
        ),
    },
    "docs/office/GUARD_PROPOSAL.md": {
        "added and removed again on the branch of merged pull request #189; never on main": (
            "docs/office/cloud_guard.proposed.py",
        ),
    },
}

def paths_in(text):
    """The repository files that a document names, under the rule above."""
    found = set()
    for span in re.findall(r"`([^`\n]+)`", text):
        if not span.startswith(PREFIXES):
            continue
        word = re.split(r":|#", span.split()[0])[0]
        if any(mark in word for mark in ("<", ">", "...", "\u2026", "*", "?", "[", "{")):
            continue
        *folders, name = word.split("/")
        if any(re.fullmatch(r"[A-Z0-9_]*[A-Z][A-Z0-9_]*", folder) for folder in folders[1:]):
            continue
        if re.search(r"\.[A-Za-z0-9]+$", name):
            found.add(word)
    return found


def problems(documents, known, exists):
    """documents: {name: text}; known: {name: {reason: paths}}; exists: path -> bool."""
    named = {(doc, path) for doc, text in documents.items() for path in paths_in(text)}
    listed = {(doc, path) for doc, groups in known.items() for paths in groups.values() for path in paths}
    missing = {(doc, path) for doc, path in named if not exists(path)}
    return {
        "missing and not listed": sorted(missing - listed),
        "listed but exists": sorted((doc, path) for doc, path in listed if exists(path)),
        "listed but no longer named": sorted(listed - named),
    }


def in_repository(path):
    return os.path.isfile(os.path.join(ROOT, path))


def read_documents():
    documents = {}
    for pattern in DOCUMENTS:
        files = glob.glob(os.path.join(ROOT, pattern))
        if not files:
            raise AssertionError("no document matches " + pattern)
        for file in sorted(files):
            with open(file, encoding="utf-8") as handle:
                documents[os.path.relpath(file, ROOT).replace(os.sep, "/")] = handle.read()
    return documents


class DocumentPaths(unittest.TestCase):
    def test_documents_name_only_files_that_exist(self):
        found = problems(read_documents(), KNOWN_MISSING, in_repository)
        self.assertEqual(found, {kind: [] for kind in found})


class TheRuleOnMadeUpCases(unittest.TestCase):
    NONE = {"missing and not listed": [], "listed but exists": [], "listed but no longer named": []}

    def check(self, text, known=None):
        return problems({"made-up.md": text}, known or {}, {"docs/there.md"}.__contains__)

    def expect(self, kind, path):
        return dict(self.NONE, **{kind: [("made-up.md", path)]})

    def test_a_missing_path_is_found_under_every_prefix(self):
        for prefix in PREFIXES:
            path = prefix + "made_up/gone.txt"
            self.assertEqual(self.check("See `%s`." % path), self.expect("missing and not listed", path))

    def test_line_section_and_argument_are_cut_off(self):
        for span in ("docs/gone.md:12", "docs/gone.md#part", "docs/gone.md::Case.test", "docs/gone.md claim"):
            self.assertEqual(paths_in("`%s`" % span), {"docs/gone.md"}, span)

    def test_an_existing_path_is_not_reported(self):
        self.assertEqual(self.check("See `docs/there.md` and `docs/there.md:3`."), self.NONE)
        self.assertTrue(in_repository("docs/DOCS_MAP.md"))
        self.assertFalse(in_repository("docs/office"))

    def test_each_left_out_form_is_left_out(self):
        for span in (
            "docs/<name>.md",
            "docs/W<n>_X.md",
            "docs/a name <n>.md",
            "docs/....md",
            "docs/\u2026/gone.md",
            "cw/web/*.js",
            "docs/*_ACCEPTANCE.md",
            "docs/gone?.md",
            "docs/gone[12].md",
            "docs/{a,b}.md",
            "docs/W1B/C/D_ACCEPTANCE.md",
            "docs/W2A/W2B_ACCEPTANCE.md",
            "docs/office/",
            "office/board",
            "python3 office/gone.py",
            "made_up/gone.md",
        ):
            self.assertEqual(self.check("See `%s`." % span), self.NONE, span)
        self.assertEqual(self.check("See docs/gone.md without backticks."), self.NONE)

    def test_a_listed_path_is_accepted_only_for_its_document(self):
        known = {"made-up.md": {"made up": ("docs/gone.md",)}}
        self.assertEqual(self.check("`docs/gone.md`", known), self.NONE)
        other = {"other.md": known["made-up.md"]}
        self.assertEqual(self.check("`docs/gone.md`", other)["missing and not listed"],
                         [("made-up.md", "docs/gone.md")])

    def test_the_list_cannot_rot(self):
        exists_again = {"made-up.md": {"made up": ("docs/there.md",)}}
        self.assertEqual(self.check("`docs/there.md`", exists_again),
                         self.expect("listed but exists", "docs/there.md"))
        unnamed = {"made-up.md": {"made up": ("docs/gone.md",)}}
        self.assertEqual(self.check("Nothing is named.", unnamed),
                         self.expect("listed but no longer named", "docs/gone.md"))


if __name__ == "__main__":
    unittest.main()
