"""Authored synthetic tests for the cloud admission contract (CW-CLOUD-INTEGRATION-HARNESS-01 C3-C6; -02 R1-R12). AUTHORED, NOT EXECUTED.

Stdlib only. Synthetic temp inputs only: the "browser" is a few bytes with an ELF header that is never executed; no real browser, ffmpeg,
suite, network or signal. Outside `tests/` and `autoeval/`, so it is not part of either discovery root or the 1,012/66 pin.
Intended (only after separate approval): python3 -m unittest discover -s cloudharness -p 'test_*.py'
"""
import builtins
import copy
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import admission as A  # noqa: E402
import run_cloud  # noqa: E402

REPO = HERE.parent
BAD_NUMBERS = (None, math.nan, math.inf, -math.inf, -1, True, "5", [], 10 ** 400)
GENERATORS = {"synthetic": ("1",)}
D = "d" * 64


class Synthetic(unittest.TestCase):
    """Builds a fully schema-valid synthetic record in fresh canonical temp dirs; each test breaks exactly one thing."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cw-cloudharness-")
        self.addCleanup(self.tmp.cleanup)
        base = Path(os.path.realpath(self.tmp.name))  # canonical: no symlink component (e.g. macOS /tmp)
        self.base = base
        self.checkout = base / "checkout"
        for d in ("evidence", "tests", "cw", "autoeval", "experiments"):
            (self.checkout / d).mkdir(parents=True)
        self.roots = {}
        for r in A.ROOTS:
            (base / "run" / r).mkdir(parents=True)
            os.chmod(base / "run" / r, 0o700)
            self.roots[r] = str(base / "run" / r)
        self.bin = base / "trusted" / "chromium"
        self.bin.parent.mkdir()
        os.chmod(self.bin.parent, 0o700)
        self.bin.write_bytes(b"\x7fELF" + b"synthetic stand-in, never executed")
        os.chmod(self.bin, 0o700)
        self.fixtures = base / "fixtures"
        self.fixtures.mkdir()
        os.chmod(self.fixtures, 0o700)
        (self.fixtures / "a.bin").write_bytes(b"fixture-a")
        self.record = {
            "approved_by_founder": True, "approval_ref": "synthetic-approval",
            "platform": "linux", "has_proc_stat": True, "has_pidfd": True,
            "entitlement": {"verified_by": "founder", "verified_at": "2026-12-21T00:00Z", "source": "synthetic",
                            "overage_possible": False, "incremental_cost": 0, "included_allowance": 100},
            "budget": 10,
            "caps": {"cpu_cores": 1, "memory_bytes": 1 << 30, "storage_bytes": 64 << 20, "wall_seconds": 300},
            "ceilings": {"cpu_cores": {"mechanism": "cgroup-v2-cpu.max", "enforced": True, "limit": 1},
                         "memory_bytes": {"mechanism": "cgroup-v2-memory.max", "enforced": True, "limit": 1 << 30},
                         "storage_bytes": {"mechanism": "size-bounded-tmpfs", "enforced": True, "limit": 64 << 20,
                                           "covers": sorted(A.STORAGE_COVERAGE)},
                         "wall_seconds": {"mechanism": "pidfd-watchdog-sigkill", "enforced": True, "limit": 300}},
            "readings": {"memory_psi_avg10": 0.0, "cpu_psi_avg10": 0.0, "io_psi_avg10": 0.0, "thermal": "unavailable"},
            "metric_maxima": {"memory_psi_avg10": 10.0, "cpu_psi_avg10": 50.0, "io_psi_avg10": 50.0},
            "roots": dict(self.roots),
            "browser_path": str(self.bin),
            "browser_trust": {"sha256": hashlib.sha256(self.bin.read_bytes()).hexdigest(), "version": "synthetic 1.0"},
            "browser_version": "synthetic 1.0",
            "fixtures": [{"path": "a.bin", "sha256": hashlib.sha256(b"fixture-a").hexdigest(), "generator": "synthetic",
                          "generator_version": "1", "ground_truth_sha256": "0" * 64}],
            "fixture_root": str(self.fixtures),
        }

    def schema(self, rec=None):
        return A.schema_refusals(self.record if rec is None else rec, self.checkout, GENERATORS)

    def admit(self, rec=None):
        return A.admit(self.record if rec is None else rec, self.checkout, GENERATORS)

    def broken(self, path, value):
        rec = copy.deepcopy(self.record)
        node = rec
        for k in path[:-1]:
            node = node[k]
        if value is KeyError:
            node.pop(path[-1], None)
        else:
            node[path[-1]] = value
        return rec

    def assertRefused(self, rec, prefix):
        r = self.admit(rec)
        self.assertTrue(any(x.startswith(prefix) for x in r), r)


class Baseline(Synthetic):
    def test_schema_valid_record_is_not_admission(self):  # R5
        self.assertEqual(self.schema(), [])
        self.assertEqual(self.admit(), list(A.TRUST_UNVERIFIED))

    def test_missing_record_or_approval_refuses(self):  # R2, R3
        self.assertEqual(A.admit(None, self.checkout), ["record:missing"])
        for rec in (None, [], "x", 0):
            with self.subTest(rec=rec):
                self.assertNotEqual(A.admit(rec, self.checkout), [])
        self.assertRefused(self.broken(("approved_by_founder",), "yes"), "record:no_founder_approval")
        for ref in ("", "   ", None, 1):
            with self.subTest(ref=ref):
                self.assertRefused(self.broken(("approval_ref",), ref), "record:no_founder_approval")

    def test_check_exception_becomes_named_refusal(self):  # R2
        with mock.patch.object(A, "metric_refusals", side_effect=RuntimeError("boom")):
            r = self.admit()
        self.assertIn("metric:check_error", r)
        with mock.patch.object(A, "_schema", side_effect=RecursionError()):
            self.assertIn("record:check_error", self.admit())

    def test_default_generators_empty_refuse_provenance(self):  # R8 BLOCKED
        self.assertEqual(A.FIXTURE_GENERATORS, {})
        self.assertIn("fixtures:a.bin:unknown_provenance", A.admit(self.record, self.checkout))


class Metrics(Synthetic):  # H3, R3, R4
    def test_invalid_readings_refuse(self):
        for v in BAD_NUMBERS:
            with self.subTest(v=v):
                self.assertRefused(self.broken(("readings", "memory_psi_avg10"), v), "metric:memory_psi_avg10:invalid")

    def test_unset_reading_refuses(self):
        rec = self.broken(("readings", "memory_psi_avg10"), KeyError)
        self.assertRefused(rec, "metric:memory_psi_avg10:invalid")
        self.assertRefused(rec, "metric:readings_schema")

    def test_over_limit_refuses(self):
        self.assertRefused(self.broken(("readings", "memory_psi_avg10"), 10.5), "metric:memory_psi_avg10:over_limit")

    def test_fake_thermal_refuses(self):
        for v in (0, 0.0, None, "0", "nominal"):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("readings", "thermal"), v), "metric:thermal:not_marked_unavailable")

    def test_maxima_schema_fixed(self):
        self.assertRefused(self.broken(("metric_maxima",), {}), "metric:maxima_schema")
        self.assertRefused(self.broken(("metric_maxima", "extra"), 1.0), "metric:maxima_schema")
        self.assertRefused(self.broken(("readings", "extra"), 1.0), "metric:readings_schema")
        for v in (math.inf, 10 ** 400, 0, None):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("metric_maxima", "cpu_psi_avg10"), v), "metric:cpu_psi_avg10:maximum_invalid")


class Entitlement(Synthetic):  # H4, R3
    def test_missing_entitlement_refuses(self):
        self.assertRefused(self.broken(("entitlement",), KeyError), "entitlement:missing")

    def test_overage_not_excluded_refuses(self):
        for v in (True, None, "false", 0):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "overage_possible"), v), "entitlement:overage_not_excluded")

    def test_nonzero_or_unknown_cost_refuses(self):
        for v in (0.01, 0.0, None, False, "0", -0.0):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "incremental_cost"), v), "entitlement:incremental_cost_not_zero")

    def test_missing_quota_or_below_budget_refuses(self):
        for v in BAD_NUMBERS + (0,):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "included_allowance"), v), "entitlement:allowance_invalid")
        self.assertRefused(self.broken(("entitlement", "included_allowance"), 5), "entitlement:allowance_below_budget")
        self.assertRefused(self.broken(("budget",), 10 ** 400), "entitlement:allowance_below_budget")

    def test_unverified_source_refuses(self):
        self.assertRefused(self.broken(("entitlement", "verified_by"), " "), "entitlement:verified_by_missing")


class Ceilings(Synthetic):  # H5, R4
    def test_each_ceiling_missing_refuses(self):
        for name in A.CEILINGS:
            with self.subTest(name=name):
                rec = self.broken(("ceilings", name), KeyError)
                self.assertRefused(rec, f"ceiling:{name}:missing")
                self.assertRefused(rec, "ceiling:ceilings_schema")

    def test_extra_cap_or_ceiling_key_refuses(self):
        self.assertRefused(self.broken(("caps", "gpu"), 1), "ceiling:caps_schema")
        self.assertRefused(self.broken(("ceilings", "gpu"), {}), "ceiling:ceilings_schema")
        self.assertRefused(self.broken(("ceilings", "cpu_cores", "note"), "x"), "ceiling:cpu_cores:schema")

    def test_sampled_df_or_unknown_mechanism_not_enforcement(self):
        self.assertRefused(self.broken(("ceilings", "storage_bytes", "enforced"), False), "ceiling:storage_bytes:not_enforced")
        for mech in ("df", "statvfs", "sampled", "host", "anything", "cgroup-v2-memory.max"):
            with self.subTest(mech=mech):
                self.assertRefused(self.broken(("ceilings", "storage_bytes", "mechanism"), mech),
                                   "ceiling:storage_bytes:not_enforcing_source")
        rec = self.broken(("ceilings", "cpu_cores", "mechanism"), "  CGROUP-V2-CPU.MAX ")
        self.assertEqual(self.schema(rec), [])  # normalised; still only an assertion (trust refusals remain)

    def test_limit_invalid_or_above_cap(self):
        for v in BAD_NUMBERS + (0,):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("ceilings", "memory_bytes", "limit"), v), "ceiling:memory_bytes:limit_invalid")
        self.assertRefused(self.broken(("ceilings", "cpu_cores", "limit"), 4), "ceiling:cpu_cores:above_cap")
        self.assertRefused(self.broken(("caps", "cpu_cores"), 10 ** 400), "ceiling:cpu_cores:cap_invalid")

    def test_storage_must_cover_all_write_roots(self):
        for covers in (["evidence"], list(A.ROOTS), [["evidence"]], [{"a": 1}], "evidence", None,
                       sorted(A.STORAGE_COVERAGE) + ["evidence"], sorted(A.STORAGE_COVERAGE) + ["extra"]):
            with self.subTest(covers=covers):
                self.assertRefused(self.broken(("ceilings", "storage_bytes", "covers"), covers),
                                   "ceiling:storage_bytes:not_all_write_roots")


class Browser(Synthetic):  # H6, R6
    def test_missing_or_relative_browser(self):
        self.assertRefused(self.broken(("browser_path",), None), "browser:missing")
        self.assertRefused(self.broken(("browser_path",), str(self.bin) + "-absent"), "browser:missing")
        self.assertRefused(self.broken(("browser_path",), "chromium"), "browser:not_absolute")
        self.assertRefused(self.broken(("browser_path",), str(self.bin.parent) + "/../trusted/chromium"), "browser:dotdot")

    def test_mac_path_refused_no_fallback(self):
        self.assertRefused(self.broken(("browser_path",), A.MAC_CHROME), "browser:mac_path_refused")
        self.assertRefused(self.broken(("browser_path",), "/Applications//Google Chrome.app/Contents/MacOS/Google Chrome"),
                           "browser:mac_path_refused")

    def test_symlink_refused(self):
        link = self.base / "trusted" / "link"
        os.symlink(self.bin, link)
        self.assertRefused(self.broken(("browser_path",), str(link)), "browser:symlink")

    def test_symlink_parent_component_refused(self):
        alias = self.base / "alias"
        os.symlink(self.bin.parent, alias)
        self.assertRefused(self.broken(("browser_path",), str(alias / "chromium")), "browser:symlink")

    def test_non_elf_refused(self):
        self.bin.write_bytes(b"#!/bin/sh\n")
        rec = self.broken(("browser_trust", "sha256"), hashlib.sha256(b"#!/bin/sh\n").hexdigest())
        self.assertRefused(rec, "browser:not_elf")

    def test_not_executable_or_writable_by_others(self):
        os.chmod(self.bin, 0o600)
        self.assertRefused(self.record, "browser:not_executable")
        os.chmod(self.bin, 0o720)
        self.assertRefused(self.record, "browser:writable_by_others")
        os.chmod(self.bin, 0o700)
        os.chmod(self.bin.parent, 0o777)
        self.assertRefused(self.record, "browser:writable_by_others")

    def test_hash_and_version_mismatch(self):
        self.assertRefused(self.broken(("browser_trust", "sha256"), "0" * 64), "browser:hash_mismatch")
        self.assertRefused(self.broken(("browser_version",), "other"), "browser:version_mismatch")
        self.assertRefused(self.broken(("browser_version",), None), "browser:version_mismatch")

    def test_no_or_malformed_trust_record(self):
        good = self.record["browser_trust"]["sha256"]
        for trust in (None, {}, {"sha256": good}, {"sha256": good.upper(), "version": "synthetic 1.0"},
                      {"sha256": "", "version": "synthetic 1.0"}, {"sha256": good, "version": " "},
                      {"sha256": good, "version": "synthetic 1.0", "extra": 1}):
            with self.subTest(trust=trust):
                self.assertRefused(self.broken(("browser_trust",), trust), "browser:no_trust_record")

    def test_browser_inside_write_root_refused(self):
        inside = Path(self.roots["scratch"]) / "chromium"
        inside.write_bytes(self.bin.read_bytes())
        os.chmod(inside, 0o700)
        r = A.browser_refusals(str(inside), self.record["browser_trust"], list(self.roots.values()), "synthetic 1.0")
        self.assertEqual(r, ["browser:inside_write_root"])

    def test_read_error_is_refusal(self):
        with mock.patch.object(A.os, "open", side_effect=PermissionError()):
            self.assertRefused(self.record, "browser:unreadable")


class Platform(Synthetic):  # H7
    def test_unsupported_platform(self):
        for p in ("darwin", "win32", None, "Linux", ["linux"]):
            with self.subTest(p=p):
                self.assertRefused(self.broken(("platform",), p), "platform:unsupported")

    def test_missing_identity_primitives(self):
        self.assertRefused(self.broken(("has_pidfd",), None), "platform:no_pidfd")
        self.assertRefused(self.broken(("has_proc_stat",), 1), "platform:no_proc_start_ticks")


class Roots(Synthetic):  # H8, R7
    def test_missing_or_extra_root(self):
        rec = self.broken(("roots", "temp"), KeyError)
        self.assertRefused(rec, "roots:temp:missing")
        self.assertRefused(rec, "roots:schema")
        self.assertRefused(self.broken(("roots", "extra"), str(self.base)), "roots:schema")

    def test_overlapping_roots(self):
        nested = Path(self.roots["evidence"]) / "scratch"
        rec = self.broken(("roots", "scratch"), str(nested))
        nested.mkdir()
        self.assertRefused(rec, "roots:evidence:not_fresh")
        self.assertTrue(any(x.startswith("roots:overlap:") for x in self.admit(rec)))

    def test_symlink_root_or_component(self):
        link = self.base / "linkroot"
        os.symlink(self.roots["temp"], link)
        self.assertRefused(self.broken(("roots", "temp"), str(link)), "roots:temp:symlink")
        alias = self.base / "runalias"
        os.symlink(self.base / "run", alias)
        self.assertRefused(self.broken(("roots", "temp"), str(alias / "temp")), "roots:temp:symlink")

    def test_dotdot_relative_and_missing(self):
        self.assertRefused(self.broken(("roots", "temp"), self.roots["temp"] + "/../temp"), "roots:temp:dotdot")
        self.assertRefused(self.broken(("roots", "temp"), "run/temp"), "roots:temp:not_absolute")
        self.assertRefused(self.broken(("roots", "temp"), str(self.base / "absent" / "temp")), "roots:temp:missing")
        self.assertRefused(self.broken(("roots", "temp"), ["x"]), "roots:temp:missing")

    def test_non_fresh_root(self):
        (Path(self.roots["evidence"]) / "old.json").write_text("{}")
        self.assertRefused(self.record, "roots:evidence:not_fresh")

    def test_unreadable_root_is_refusal_not_crash(self):
        with mock.patch.object(A.os, "scandir", side_effect=PermissionError()):
            r = A.roots_refusals(self.record["roots"], self.checkout)
        for name in A.ROOTS:
            self.assertIn(f"roots:{name}:unreadable", r)
        with mock.patch.object(A.os, "lstat", side_effect=OSError("io")):
            r = A.roots_refusals(self.record["roots"], self.checkout)
        self.assertIn("roots:temp:unreadable", r)

    def test_root_inside_checkout_evidence_refused(self):  # Q12 lesson
        target = self.checkout / "evidence" / "cloud"
        target.mkdir()
        r = self.admit(self.broken(("roots", "evidence"), str(target)))
        self.assertIn("roots:evidence:overlaps_checkout", r)
        self.assertIn("roots:evidence:inside_protected_evidence", r)

    def test_write_target_escape(self):
        root = self.roots["evidence"]
        self.assertTrue(A.write_target_ok(root, "s1/result.json"))
        for bad in ("../x", "/etc/passwd", "a/../../x", "", None, "a\x00b", 5):
            with self.subTest(bad=bad):
                self.assertFalse(A.write_target_ok(root, bad))
        os.symlink(self.tmp.name, Path(root) / "out")
        self.assertFalse(A.write_target_ok(root, "out/x"))
        self.assertFalse(A.write_target_ok(None, "x"))
        with mock.patch.object(A.os, "lstat", side_effect=OSError("io")):
            self.assertFalse(A.write_target_ok(self.roots["temp"], "x"))


class Fixtures(Synthetic):  # H9, R8
    def test_missing_extra_and_mismatch(self):
        (self.fixtures / "a.bin").write_bytes(b"tampered")
        self.assertRefused(self.record, "fixtures:a.bin:hash_mismatch")
        (self.fixtures / "a.bin").unlink()
        self.assertRefused(self.record, "fixtures:a.bin:missing")
        (self.fixtures / "extra.bin").write_bytes(b"x")
        self.assertRefused(self.record, "fixtures:extra.bin:undeclared")

    def test_manifest_missing_or_malformed(self):
        self.assertRefused(self.broken(("fixtures",), []), "fixtures:manifest_missing")
        self.assertRefused(self.broken(("fixtures", 0, "ground_truth_sha256"), KeyError), "fixtures:entry_malformed")
        self.assertRefused(self.broken(("fixtures", 0, "extra"), "x"), "fixtures:entry_malformed")
        self.assertRefused(self.broken(("fixture_root",), "fixtures"), "fixtures:root_not_absolute")
        self.assertRefused(self.broken(("fixture_root",), None), "fixtures:root_missing")

    def test_non_canonical_paths(self):
        for p in ("../a.bin", "./a.bin", "a//b", "/a.bin", "a\\b", "", "a/", 3):
            with self.subTest(p=p):
                self.assertRefused(self.broken(("fixtures", 0, "path"), p), "fixtures:entry_path_not_canonical")

    def test_duplicate_entry(self):
        rec = copy.deepcopy(self.record)
        rec["fixtures"].append(dict(rec["fixtures"][0]))
        self.assertRefused(rec, "fixtures:a.bin:duplicate")

    def test_digest_fields_strict(self):
        for k in ("sha256", "ground_truth_sha256"):
            for v in ("x", "", "A" * 64, "0" * 63):
                with self.subTest(k=k, v=v):
                    self.assertRefused(self.broken(("fixtures", 0, k), v), "fixtures:a.bin:digest_malformed")

    def test_unknown_provenance(self):
        self.assertRefused(self.broken(("fixtures", 0, "generator"), "camera"), "fixtures:a.bin:unknown_provenance")
        self.assertRefused(self.broken(("fixtures", 0, "generator_version"), "2"), "fixtures:a.bin:unknown_provenance")

    def test_symlinks_inside_root(self):
        os.symlink(self.fixtures / "a.bin", self.fixtures / "b.bin")
        self.assertRefused(self.record, "fixtures:b.bin:not_regular_file")
        os.unlink(self.fixtures / "b.bin")
        os.symlink(self.base, self.fixtures / "dir")
        self.assertRefused(self.record, "fixtures:symlink_inside_root")

    def test_root_isolation(self):
        self.assertRefused(self.broken(("fixture_root",), self.roots["scratch"]), "fixtures:root_overlaps_write_root")
        self.assertRefused(self.broken(("fixture_root",), str(self.checkout / "cw")), "fixtures:root_overlaps_checkout")
        link = self.base / "fixlink"
        os.symlink(self.fixtures, link)
        self.assertRefused(self.broken(("fixture_root",), str(link)), "fixtures:root_symlink")
        os.chmod(self.fixtures, 0o777)
        self.assertRefused(self.record, "fixtures:root_writable_by_others")

    def test_io_error_is_refusal(self):
        with mock.patch.object(A.os, "open", side_effect=OSError("io")):
            self.assertRefused(self.record, "fixtures:unreadable")


class Identity(unittest.TestCase):  # H10, R9 (synthetic tuples; no real pid is read or signalled)
    def test_same_pid_different_tick_is_foreign(self):
        self.assertFalse(A.identity_matches((4242, 1000, "boot"), (4242, 1001, "boot")))

    def test_same_second_different_tick_is_foreign(self):
        # 100 ticks/s: 123400 and 123499 fall in the same second; identity still differs.
        self.assertFalse(A.identity_matches((4242, 123400, "boot"), (4242, 123499, "boot")))

    def test_boot_or_missing_fields(self):
        self.assertFalse(A.identity_matches((1, 2, "a"), (1, 2, "b")))
        self.assertFalse(A.identity_matches((1, None, "a"), (1, None, "a")))
        self.assertFalse(A.identity_matches((True, 2, "a"), (True, 2, "a")))
        self.assertTrue(A.identity_matches((1, 2, "a"), (1, 2, "a")))

    def test_symmetric_strict_types(self):
        self.assertFalse(A.identity_matches((1, 2, "a"), (1.0, 2, "a")))
        self.assertFalse(A.identity_matches((1, 2.0, "a"), (1, 2, "a")))
        self.assertFalse(A.identity_matches((1, 2, "a"), (True, 2, "a")))
        self.assertFalse(A.identity_matches((0, 2, "a"), (0, 2, "a")))
        self.assertFalse(A.identity_matches((1, -1, "a"), (1, -1, "a")))
        self.assertFalse(A.identity_matches((1, 2, ""), (1, 2, "")))
        self.assertFalse(A.identity_matches([1, 2, "a"], [1, 2, "a"]))


class Watchdog(unittest.TestCase):  # H11, R10
    def test_watchdog_death_or_missing_ack_fails_closed_even_on_exit_zero(self):
        self.assertEqual(A.run_outcome(0, False, True, True), "failed_closed")
        self.assertEqual(A.run_outcome(0, True, False, True), "failed_closed")
        self.assertEqual(A.run_outcome(0, True, True, False), "failed_closed")
        self.assertEqual(A.run_outcome(0, None, None, None), "failed_closed")

    def test_exit_codes(self):
        self.assertEqual(A.run_outcome(1, True, True, True), "failed")
        self.assertEqual(A.run_outcome(False, True, True, True), "failed")
        self.assertEqual(A.run_outcome(0.0, True, True, True), "failed")
        self.assertEqual(A.run_outcome("0", True, True, True), "failed")
        self.assertEqual(A.run_outcome(None, True, True, True), "failed")
        self.assertEqual(A.run_outcome(0, True, True, True), "passed")


class Summary(unittest.TestCase):  # H12, R11
    CLEAN = {"inventory_digest": D, "discovered": 5, "run": 5, "failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0,
             "unexpected_successes": 0, "load_errors": 0, "exit": 0, "ending_verified": True}
    PLAN = [("tests", 5, D), ("autoeval", 5, D)]

    def test_clean_passes(self):
        self.assertEqual(A.summary_refusals(dict(self.CLEAN), 5, D), [])

    def test_each_defect_refuses(self):
        cases = {"skipped": 1, "expected_failures": 1, "failures": 1, "errors": 1, "unexpected_successes": 1, "load_errors": 1,
                 "discovered": 4, "run": 4, "exit": 1, "ending_verified": False, "inventory_digest": "e" * 64}
        for k, v in cases.items():
            with self.subTest(k=k):
                s = dict(self.CLEAN, **{k: v})
                self.assertNotEqual(A.summary_refusals(s, 5, D), [])

    def test_strict_exit_digest_and_keys(self):
        self.assertIn("summary:exit_nonzero", A.summary_refusals(dict(self.CLEAN, exit=0.0), 5, D))
        self.assertIn("summary:exit_nonzero", A.summary_refusals(dict(self.CLEAN, exit=False), 5, D))
        self.assertIn("summary:expected_digest_invalid", A.summary_refusals(dict(self.CLEAN, inventory_digest=""), 5, ""))
        self.assertIn("summary:expected_digest_invalid", A.summary_refusals(dict(self.CLEAN, inventory_digest="d"), 5, "d"))
        self.assertIn("summary:unknown_key", A.summary_refusals(dict(self.CLEAN, note="x"), 5, D))
        self.assertIn("summary:run_malformed", A.summary_refusals(dict(self.CLEAN, run=5.0), 5, D))

    def test_malformed_and_missing_do_not_raise(self):
        for k in self.CLEAN:
            with self.subTest(k=k):
                s = dict(self.CLEAN)
                s.pop(k)
                self.assertNotEqual(A.summary_refusals(s, 5, D), [])
        self.assertEqual(A.summary_refusals(None, 5, D), ["summary:missing"])
        self.assertNotEqual(A.summary_refusals(dict(self.CLEAN, run="5"), 5, D), [])
        self.assertIn("summary:expected_invalid", A.summary_refusals(dict(self.CLEAN), 0, D))
        self.assertNotEqual(A.summary_refusals({1: 2, (3,): [4]}, [], {}), [])

    def test_nonclean_first_suite_stops_later(self):
        pd = A.plan_digest(self.PLAN)
        r = A.suites_outcome([dict(self.CLEAN, exit=1), dict(self.CLEAN)], self.PLAN, pd)
        self.assertEqual([x[1] for x in r], ["refused", "not_started"])
        r = A.suites_outcome([dict(self.CLEAN)], self.PLAN, pd)
        self.assertEqual([x[1] for x in r], ["clean", "refused"])
        r = A.suites_outcome([dict(self.CLEAN), dict(self.CLEAN)], self.PLAN, pd)
        self.assertEqual([x[1] for x in r], ["clean", "clean"])

    def test_unbound_or_mismatched_plan_starts_nothing(self):
        both = [dict(self.CLEAN), dict(self.CLEAN)]
        self.assertIsNone(A.EXPECTED_PLAN_DIGEST)
        r = A.suites_outcome(both, self.PLAN)
        self.assertEqual(r[0], ("plan", "refused", ["plan:unbound"]))
        self.assertEqual([x[1] for x in r[1:]], ["not_started", "not_started"])
        self.assertEqual(A.suites_outcome(both, self.PLAN, "e" * 64)[0][2], ["plan:digest_mismatch"])
        self.assertEqual(A.suites_outcome(both + [dict(self.CLEAN)], self.PLAN, A.plan_digest(self.PLAN))[0][2],
                         ["plan:extra_summaries"])

    def test_malformed_plan_never_raises(self):
        for plan in (None, [], [("tests", 5)], [("tests", 5.0, D)], [("tests", 5, "d")], [("", 5, D)], [["tests", 5, D]],
                     [("tests", 5, D), ("tests", 5, D)], [1], "plan"):
            with self.subTest(plan=plan):
                r = A.suites_outcome([dict(self.CLEAN)], plan, D)
                self.assertEqual(r[0][:2], ("plan", "refused"))
                self.assertTrue(all(x[1] == "not_started" for x in r[1:]))


class EntryAndPreservation(Synthetic):  # H1, H2, H13, H14, R1, R2
    def write_record(self, payload=None, raw=None):
        p = self.base / "record.json"
        if raw is not None:
            p.write_bytes(raw)
        else:
            p.write_text(json.dumps(self.record if payload is None else payload))
        return str(p)

    def test_shipped_disabled(self):
        self.assertIs(run_cloud.EXECUTION_AUTHORISED, False)

    def test_refusal_without_opt_in_record_or_authorisation(self):
        path = self.write_record()
        ok, r = run_cloud.decide({}, path, self.checkout)
        self.assertEqual((ok, r), (False, ["entry:not_opted_in", "entry:execution_not_authorised"]))
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, None, self.checkout)
        self.assertFalse(ok)
        self.assertIn("entry:no_admission_record", r)
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, path, self.checkout)
        self.assertEqual((ok, r), (False, ["entry:execution_not_authorised"]))

    def test_disabled_path_does_not_inspect_record(self):  # R1
        path = self.write_record()
        boom = mock.Mock(side_effect=AssertionError("record inspected"))
        with mock.patch.object(builtins, "open", boom), mock.patch.object(run_cloud.admission, "admit", boom), \
                mock.patch.object(os, "stat", boom), mock.patch.object(os, "lstat", boom):
            for env, auth in (({}, True), ({"CW_CLOUD_HARNESS": "1"}, None), ({"CW_CLOUD_HARNESS": "1"}, False), ({}, None)):
                with self.subTest(env=env, auth=auth):
                    ok, r = run_cloud.decide(env, path, self.checkout, authorised=auth)
                    self.assertFalse(ok)
        boom.assert_not_called()

    def test_unreadable_null_or_malformed_record(self):  # R2
        env = {"CW_CLOUD_HARNESS": "1"}
        cases = {b"{not json": "entry:admission_record_unreadable", b"\xff\xfe": "entry:admission_record_unreadable",
                 b"[" * 100000 + b"]" * 100000: None, b"x" * (run_cloud.MAX_RECORD_BYTES + 1): "entry:admission_record_oversize"}
        for raw, code in cases.items():
            with self.subTest(raw=raw[:8]):
                ok, r = run_cloud.decide(env, self.write_record(raw=raw), self.checkout, authorised=True)
                self.assertFalse(ok)
                if code:
                    self.assertIn(code, r)
        for payload in (None, [], 0, "x"):
            with self.subTest(payload=payload):
                ok, r = run_cloud.decide(env, self.write_record(payload=payload), self.checkout, authorised=True)
                self.assertFalse(ok)
                self.assertNotEqual(r, [])
        ok, r = run_cloud.decide(env, str(self.base / "absent.json"), self.checkout, authorised=True)
        self.assertEqual((ok, r), (False, ["entry:admission_record_unreadable"]))

    def test_authorised_valid_schema_still_refused_by_trust(self):  # R5
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, self.write_record(), self.checkout, authorised=True)
        self.assertFalse(ok)
        for code in A.TRUST_UNVERIFIED:
            self.assertIn(code, r)

    def test_admission_starts_no_process_and_writes_nothing(self):
        path = self.write_record()
        writes = []
        real_open = builtins.open

        def guarded_open(file, mode="r", *a, **k):
            if any(c in mode for c in "wax+"):
                writes.append(str(file))
            return real_open(file, mode, *a, **k)

        boom = mock.Mock(side_effect=AssertionError("process started"))
        with mock.patch.object(subprocess, "Popen", boom), mock.patch.object(subprocess, "run", boom), \
                mock.patch.object(os, "system", boom), mock.patch.object(os, "kill", boom), \
                mock.patch.object(builtins, "open", guarded_open):
            ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, path, self.checkout)
            run_cloud.main(["run_cloud.py", path], {"CW_CLOUD_HARNESS": "1"})
            ok2, r2 = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, path, self.checkout, authorised=True)
        self.assertFalse(ok)
        self.assertFalse(ok2)
        self.assertEqual(writes, [])
        boom.assert_not_called()

    def test_original_harness_untouched_and_no_fallback(self):
        src = (REPO / "tests" / "harness.py").read_text()
        self.assertIn('CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"', src)
        self.assertNotIn("cloudharness", src)
        self.assertNotIn("cloudharness", (REPO / "tests" / "cdp.py").read_text())
        self.assertIn('SUITES = (("tests", 1012), ("autoeval", 66))', (REPO / "tests" / "run_regression.py").read_text())
        self.assertNotIn("tests", Path(A.__file__).resolve().parent.parts[-1:])
        self.assertNotIn("harness", sys.modules.get("admission").__dict__)


if __name__ == "__main__":
    unittest.main()
