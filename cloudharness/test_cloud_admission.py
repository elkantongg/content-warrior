"""Authored synthetic tests for the cloud admission contract (CW-CLOUD-INTEGRATION-HARNESS-01, criteria C3-C6). AUTHORED, NOT EXECUTED.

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
BAD_NUMBERS = (None, math.nan, math.inf, -math.inf, -1, True, "5", [])


class Synthetic(unittest.TestCase):
    """Builds a fully valid synthetic record in fresh temp dirs; each test breaks exactly one thing."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cw-cloudharness-")
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.checkout = base / "checkout"
        for d in ("evidence", "tests", "cw", "autoeval", "experiments"):
            (self.checkout / d).mkdir(parents=True)
        self.roots = {}
        for r in A.ROOTS:
            (base / "run" / r).mkdir(parents=True)
            self.roots[r] = str(base / "run" / r)
        self.bin = base / "trusted" / "chromium"
        self.bin.parent.mkdir()
        self.bin.write_bytes(b"\x7fELF" + b"synthetic stand-in, never executed")
        os.chmod(self.bin, 0o700)
        self.fixtures = base / "fixtures"
        self.fixtures.mkdir()
        (self.fixtures / "a.bin").write_bytes(b"fixture-a")
        self.record = {
            "approved_by_founder": True, "approval_ref": "synthetic-approval",
            "platform": "linux", "has_proc_stat": True, "has_pidfd": True,
            "entitlement": {"verified_by": "founder", "verified_at": "2026-12-21T00:00Z", "source": "synthetic",
                            "overage_possible": False, "incremental_cost": 0, "included_allowance": 100},
            "budget": 10,
            "caps": {"cpu_cores": 1, "memory_bytes": 1 << 30, "storage_bytes": 64 << 20, "wall_seconds": 300},
            "ceilings": {"cpu_cores": {"mechanism": "cgroup-cpu.max", "enforced": True, "limit": 1},
                         "memory_bytes": {"mechanism": "cgroup-memory.max", "enforced": True, "limit": 1 << 30},
                         "storage_bytes": {"mechanism": "size-bounded-tmpfs", "enforced": True, "limit": 64 << 20,
                                           "covers": list(A.ROOTS)},
                         "wall_seconds": {"mechanism": "watchdog-sigkill", "enforced": True, "limit": 300}},
            "readings": {"memory_psi_avg10": 0.0, "thermal": "unavailable"},
            "metric_maxima": {"memory_psi_avg10": 10.0},
            "roots": dict(self.roots),
            "browser_path": str(self.bin),
            "browser_trust": {"sha256": hashlib.sha256(self.bin.read_bytes()).hexdigest(), "version": "synthetic 1.0"},
            "browser_version": "synthetic 1.0",
            "fixtures": [{"path": "a.bin", "sha256": hashlib.sha256(b"fixture-a").hexdigest(), "generator": "synthetic",
                          "generator_version": "1", "ground_truth_sha256": "0" * 64}],
            "fixture_root": str(self.fixtures),
        }

    def admit(self, rec=None):
        return A.admit(self.record if rec is None else rec, self.checkout)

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
    def test_valid_synthetic_record_admits(self):
        self.assertEqual(self.admit(), [])

    def test_missing_record_or_approval_refuses(self):
        self.assertEqual(A.admit(None, self.checkout), ["record:missing"])
        self.assertRefused(self.broken(("approved_by_founder",), "yes"), "record:no_founder_approval")


class Metrics(Synthetic):  # H3
    def test_invalid_readings_refuse(self):
        for v in BAD_NUMBERS:
            with self.subTest(v=v):
                self.assertRefused(self.broken(("readings", "memory_psi_avg10"), v), "metric:memory_psi_avg10:invalid")

    def test_unset_reading_refuses(self):
        self.assertRefused(self.broken(("readings", "memory_psi_avg10"), KeyError), "metric:memory_psi_avg10:invalid")

    def test_over_limit_refuses(self):
        self.assertRefused(self.broken(("readings", "memory_psi_avg10"), 10.5), "metric:memory_psi_avg10:over_limit")

    def test_fake_thermal_refuses(self):
        for v in (0, 0.0, None, "0", "nominal"):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("readings", "thermal"), v), "metric:thermal:not_marked_unavailable")

    def test_empty_maxima_refuses(self):
        self.assertRefused(self.broken(("metric_maxima",), {}), "metric:missing")


class Entitlement(Synthetic):  # H4
    def test_missing_entitlement_refuses(self):
        self.assertRefused(self.broken(("entitlement",), KeyError), "entitlement:missing")

    def test_overage_not_excluded_refuses(self):
        for v in (True, None, "false", 0):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "overage_possible"), v), "entitlement:overage_not_excluded")

    def test_nonzero_or_unknown_cost_refuses(self):
        for v in (0.01, None, False, "0"):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "incremental_cost"), v), "entitlement:incremental_cost_not_zero")

    def test_missing_quota_or_below_budget_refuses(self):
        for v in BAD_NUMBERS + (0,):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("entitlement", "included_allowance"), v), "entitlement:allowance_invalid")
        self.assertRefused(self.broken(("entitlement", "included_allowance"), 5), "entitlement:allowance_below_budget")

    def test_unverified_source_refuses(self):
        self.assertRefused(self.broken(("entitlement", "verified_by"), " "), "entitlement:verified_by_missing")


class Ceilings(Synthetic):  # H5
    def test_each_ceiling_missing_refuses(self):
        for name in A.CEILINGS:
            with self.subTest(name=name):
                self.assertRefused(self.broken(("ceilings", name), KeyError), f"ceiling:{name}:missing")

    def test_sampled_or_df_not_enforcement(self):
        self.assertRefused(self.broken(("ceilings", "storage_bytes", "enforced"), False), "ceiling:storage_bytes:not_enforced")
        for mech in ("df", "statvfs", "sampled", "host"):
            with self.subTest(mech=mech):
                self.assertRefused(self.broken(("ceilings", "storage_bytes", "mechanism"), mech),
                                   "ceiling:storage_bytes:not_enforcing_source")

    def test_limit_invalid_or_above_cap(self):
        for v in BAD_NUMBERS + (0,):
            with self.subTest(v=v):
                self.assertRefused(self.broken(("ceilings", "memory_bytes", "limit"), v), "ceiling:memory_bytes:limit_invalid")
        self.assertRefused(self.broken(("ceilings", "cpu_cores", "limit"), 4), "ceiling:cpu_cores:above_cap")

    def test_storage_must_cover_all_write_roots(self):
        self.assertRefused(self.broken(("ceilings", "storage_bytes", "covers"), ["evidence"]),
                           "ceiling:storage_bytes:not_all_write_roots")


class Browser(Synthetic):  # H6
    def test_missing_or_relative_browser(self):
        self.assertRefused(self.broken(("browser_path",), None), "browser:missing")
        self.assertRefused(self.broken(("browser_path",), str(self.bin) + "-absent"), "browser:missing")
        self.assertRefused(self.broken(("browser_path",), "chromium"), "browser:not_absolute")

    def test_mac_path_refused_no_fallback(self):
        self.assertRefused(self.broken(("browser_path",), A.MAC_CHROME), "browser:mac_path_refused")

    def test_symlink_refused(self):
        link = Path(self.tmp.name) / "trusted" / "link"
        os.symlink(self.bin, link)
        self.assertRefused(self.broken(("browser_path",), str(link)), "browser:symlink")

    def test_non_elf_refused(self):
        self.bin.write_bytes(b"#!/bin/sh\n")
        rec = self.broken(("browser_trust", "sha256"), hashlib.sha256(b"#!/bin/sh\n").hexdigest())
        self.assertRefused(rec, "browser:not_elf")

    def test_not_executable_refused(self):
        os.chmod(self.bin, 0o600)
        self.assertRefused(self.record, "browser:not_executable")

    def test_hash_and_version_mismatch(self):
        self.assertRefused(self.broken(("browser_trust", "sha256"), "0" * 64), "browser:hash_mismatch")
        self.assertRefused(self.broken(("browser_version",), "other"), "browser:version_mismatch")
        self.assertRefused(self.broken(("browser_version",), None), "browser:version_mismatch")

    def test_no_trust_record(self):
        self.assertRefused(self.broken(("browser_trust",), None), "browser:no_trust_record")

    def test_browser_inside_write_root_refused(self):
        inside = Path(self.roots["scratch"]) / "chromium"
        inside.write_bytes(self.bin.read_bytes())
        os.chmod(inside, 0o700)
        r = A.browser_refusals(str(inside), self.record["browser_trust"], list(self.roots.values()), "synthetic 1.0")
        self.assertEqual(r, ["browser:inside_write_root"])


class Platform(Synthetic):  # H7
    def test_unsupported_platform(self):
        for p in ("darwin", "win32", None, "Linux"):
            with self.subTest(p=p):
                self.assertRefused(self.broken(("platform",), p), "platform:unsupported")

    def test_missing_identity_primitives(self):
        self.assertRefused(self.broken(("has_pidfd",), None), "platform:no_pidfd")
        self.assertRefused(self.broken(("has_proc_stat",), 1), "platform:no_proc_start_ticks")


class Roots(Synthetic):  # H8
    def test_missing_root(self):
        self.assertRefused(self.broken(("roots", "temp"), KeyError), "roots:temp:missing")

    def test_overlapping_roots(self):
        nested = Path(self.roots["evidence"]) / "scratch"
        rec = self.broken(("roots", "scratch"), str(nested))
        nested.mkdir()
        self.assertRefused(rec, "roots:")  # evidence is then non-fresh and overlaps scratch
        self.assertTrue(any(x.startswith("roots:overlap:") for x in self.admit(rec)))

    def test_symlink_root(self):
        link = Path(self.tmp.name) / "linkroot"
        os.symlink(self.roots["temp"], link)
        self.assertRefused(self.broken(("roots", "temp"), str(link)), "roots:temp:symlink")

    def test_dotdot_and_relative(self):
        self.assertRefused(self.broken(("roots", "temp"), self.roots["temp"] + "/../temp"), "roots:temp:dotdot")
        self.assertRefused(self.broken(("roots", "temp"), "run/temp"), "roots:temp:not_absolute")

    def test_non_fresh_root(self):
        (Path(self.roots["evidence"]) / "old.json").write_text("{}")
        self.assertRefused(self.record, "roots:evidence:not_fresh")

    def test_root_inside_checkout_evidence_refused(self):  # Q12 lesson
        target = self.checkout / "evidence" / "cloud"
        target.mkdir()
        r = self.admit(self.broken(("roots", "evidence"), str(target)))
        self.assertIn("roots:evidence:overlaps_checkout", r)
        self.assertIn("roots:evidence:inside_protected_evidence", r)

    def test_write_target_escape(self):
        root = self.roots["evidence"]
        self.assertTrue(A.write_target_ok(root, "s1/result.json"))
        for bad in ("../x", "/etc/passwd", "a/../../x", "", None):
            with self.subTest(bad=bad):
                self.assertFalse(A.write_target_ok(root, bad))
        os.symlink(self.tmp.name, Path(root) / "out")
        self.assertFalse(A.write_target_ok(root, "out/x"))


class Fixtures(Synthetic):  # H9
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
        self.assertRefused(self.broken(("fixtures", 0, "path"), "../a.bin"), "fixtures:../a.bin:escape")
        self.assertRefused(self.broken(("fixture_root",), "fixtures"), "fixtures:root_not_absolute")


class Identity(unittest.TestCase):  # H10 (synthetic tuples; no real pid is read or signalled)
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


class Watchdog(unittest.TestCase):  # H11
    def test_watchdog_death_or_missing_ack_fails_closed_even_on_exit_zero(self):
        self.assertEqual(A.run_outcome(0, False, True, True), "failed_closed")
        self.assertEqual(A.run_outcome(0, True, False, True), "failed_closed")
        self.assertEqual(A.run_outcome(0, True, True, False), "failed_closed")
        self.assertEqual(A.run_outcome(0, None, None, None), "failed_closed")

    def test_exit_codes(self):
        self.assertEqual(A.run_outcome(1, True, True, True), "failed")
        self.assertEqual(A.run_outcome(False, True, True, True), "failed")
        self.assertEqual(A.run_outcome(0, True, True, True), "passed")


class Summary(unittest.TestCase):  # H12
    CLEAN = {"inventory_digest": "d", "discovered": 5, "run": 5, "failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0,
             "unexpected_successes": 0, "load_errors": 0, "exit": 0, "ending_verified": True}

    def test_clean_passes(self):
        self.assertEqual(A.summary_refusals(dict(self.CLEAN), 5, "d"), [])

    def test_each_defect_refuses(self):
        cases = {"skipped": 1, "expected_failures": 1, "failures": 1, "errors": 1, "unexpected_successes": 1, "load_errors": 1,
                 "discovered": 4, "run": 4, "exit": 1, "ending_verified": False, "inventory_digest": "other"}
        for k, v in cases.items():
            with self.subTest(k=k):
                s = dict(self.CLEAN, **{k: v})
                self.assertNotEqual(A.summary_refusals(s, 5, "d"), [])

    def test_malformed_and_missing_do_not_raise(self):
        for k in self.CLEAN:
            with self.subTest(k=k):
                s = dict(self.CLEAN)
                s.pop(k)
                self.assertNotEqual(A.summary_refusals(s, 5, "d"), [])
        self.assertEqual(A.summary_refusals(None, 5, "d"), ["summary:missing"])
        self.assertNotEqual(A.summary_refusals(dict(self.CLEAN, run="5"), 5, "d"), [])
        self.assertIn("summary:expected_invalid", A.summary_refusals(dict(self.CLEAN), 0, "d"))

    def test_nonclean_first_suite_stops_later(self):
        plan = [("tests", 5, "d"), ("autoeval", 5, "d")]
        r = A.suites_outcome([dict(self.CLEAN, exit=1), dict(self.CLEAN)], plan)
        self.assertEqual([x[1] for x in r], ["refused", "not_started"])
        r = A.suites_outcome([dict(self.CLEAN)], plan)
        self.assertEqual([x[1] for x in r], ["clean", "refused"])


class EntryAndPreservation(Synthetic):  # H1, H2, H13, H14
    def write_record(self):
        p = Path(self.tmp.name) / "record.json"
        p.write_text(json.dumps(self.record))
        return str(p)

    def test_shipped_disabled(self):
        self.assertIs(run_cloud.EXECUTION_AUTHORISED, False)

    def test_refusal_without_opt_in_record_or_authorisation(self):
        path = self.write_record()
        ok, r = run_cloud.decide({}, path, self.checkout)
        self.assertFalse(ok)
        self.assertIn("entry:not_opted_in", r)
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, None, self.checkout)
        self.assertFalse(ok)
        self.assertIn("entry:no_admission_record", r)
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, path, self.checkout)
        self.assertEqual((ok, r), (False, ["entry:execution_not_authorised"]))

    def test_unreadable_record(self):
        bad = Path(self.tmp.name) / "bad.json"
        bad.write_text("{not json")
        ok, r = run_cloud.decide({"CW_CLOUD_HARNESS": "1"}, str(bad), self.checkout, authorised=True)
        self.assertFalse(ok)
        self.assertIn("entry:admission_record_unreadable", r)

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
        self.assertFalse(ok)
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
