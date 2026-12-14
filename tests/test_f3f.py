"""F3-F evaluation harness F1-F10 (docs/F3F_ACCEPTANCE.md; criteria, sample and controls committed in af337c2/e6002ba before
tests/eval_f3f.py). Public synthetic data only: the BUILDER SAMPLE (NOT EVALUATION) and fixture replies (NOT AI). The hidden Q2
files are never accessed. A pass proves harness logic only.
"""
import contextlib
import copy
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_compare as ec  # noqa: E402
import eval_f3f as F  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
EVID = REPO / "evidence" / "f3f"
CTRL = json.loads((REPO / "tests" / "fixtures" / "f3f_scoring_controls.json").read_text())
CTRL_SHA = "d00eeea473aabdce80af3addccb05b53ad7a196cdf8ffff34ef9e7ab7608868f"
WS = json.loads(F.SAMPLE_WS.read_text())
SC = json.loads(F.SAMPLE_SC.read_text())
RESULTS = {}


def sample_strings():
    """Every sample text >= 8 chars (F3): user, pasted, notes, phrases, action texts, brand, facts, plan texts, canaries."""
    out = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and len(x) >= 8 and " " in x or isinstance(x, str) and x.startswith("QZW"):
            out.add(x)
    walk(WS["workspaces"])
    walk([t for it in SC["items"] for t in it["turns"]])
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f3f-"))
        self.real = self.tmp / "real"
        self.real.mkdir()
        (self.real / "cw.sqlite3").write_text("fictional stand-in for the real data dir (never opened)\n")
        self.lines = []
        self.saved = {k: getattr(F, k) for k in ("CAP_CALLS", "CAP_SPEC", "CAP_SPEC_ITEM", "CAP_MORE")}

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(F, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_(self, name="run", source=F.fixture_source, clock=F.utc_now, hooks=None, mode="sample", ws=F.SAMPLE_WS, sc=F.SAMPLE_SC,
             seal_path=None, real=None):
        return F.Run(self.tmp / name, ws, sc, mode, clock=clock, source=source, registry=self.tmp / f"reg_{name}.json", seal_path=seal_path,
                     real_dir=real or self.real, hooks=hooks, out=self.lines.append)

    def chain(self, name="run"):
        c = F.Chain(self.tmp / name / "state")
        c.load()
        return c.recs

    def kinds(self, name="run", kind=None):
        return [r["data"] for r in self.chain(name) if r["kind"] == kind]

    @staticmethod
    def limited(n, base=F.fixture_source):
        """A fixture source that answers n packages, then leaves the next one waiting (the sitting ends)."""
        box = {"n": n}

        def src(run, pend, pkg, it, t):
            if box["n"] <= 0:
                return None
            box["n"] -= 1
            return base(run, pend, pkg, it, t)
        src.box = box
        return src


# ---------------------------------------------------------------- F1 refusals, nothing written
class F1Seal(Base):
    def refused(self, code, **kw):
        r = self.run_(**kw)
        with self.assertRaises(F.Refusal) as cm:
            if kw.get("mode") == "q2":
                r.start(declared="x", attest={"settings_confirmed": True, "first_replies": True})
            else:
                r.start(fixture=True)
        self.assertTrue(str(cm.exception).startswith(code), str(cm.exception))
        self.assertFalse((self.tmp / "run").exists())
        return code

    def test_f1_refusals(self):
        out = []
        out.append(self.refused("no_seal", seal_path=self.tmp / "missing_seal.json"))
        ws2 = self.tmp / "ws.json"
        ws2.write_bytes(F.SAMPLE_WS.read_bytes().replace(b"Patience", b"Patiencf", 1))
        out.append(self.refused("hash_mismatch", ws=ws2))
        sc2 = self.tmp / "sc.json"
        d = copy.deepcopy(SC)
        del d["items"][0]["turns"][0]["expected"]["forbidden"]
        sc2.write_text(json.dumps(d))
        out.append(self.refused("schema_invalid", sc=sc2))
        seal = json.loads(F.SAMPLE_SEAL.read_text())
        s2 = self.tmp / "seal_counts.json"
        s2.write_text(json.dumps(dict(seal, turns=79)))
        out.append(self.refused("counts_mismatch", seal_path=s2))
        s3 = self.tmp / "seal_validator.json"
        s3.write_text(json.dumps(dict(seal, sha256_validator="0" * 64)))
        out.append(self.refused("validator_hash", seal_path=s3))
        out.append(self.refused("sample_seal_in_q2", mode="q2", seal_path=F.SAMPLE_SEAL, source=None, name="run"))
        s4 = self.tmp / "q2_like.json"  # a copy of the sample seal presented as Q2: refused by value, not only by path
        s4.write_text(F.SAMPLE_SEAL.read_text())
        r = F.Run(self.tmp.parent / ("cw-f3f-q2-" + self.tmp.name), F.SAMPLE_WS, F.SAMPLE_SC, "q2", seal_path=s4, registry=self.tmp / "r.json",
                  real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            r.start(declared="x", attest={"settings_confirmed": True, "first_replies": True})
        self.assertTrue(str(cm.exception).startswith("sample_seal_in_q2"))
        self.assertFalse(r.dir.exists())
        out.append("sample_seal_value_in_q2")
        # a validator differing from the recorded hash
        v2 = self.tmp / "q2_validate.py"
        v2.write_bytes(F.VALIDATOR.read_bytes() + b"\n# changed\n")
        with self.assertRaises(F.Refusal) as cm:
            F.verify_set(F.SAMPLE_WS, F.SAMPLE_SC, "sample", validator=v2)
        self.assertTrue(str(cm.exception).startswith("validator_hash"))
        out.append("validator_file_changed")
        # the real seal and validator are untouched
        self.assertEqual(ec.sha256_file(F.VALIDATOR), json.loads(F.Q2_SEAL.read_text())["sha256_validator"])
        RESULTS["F1"] = {"refusals": out, "pass": True}


# ---------------------------------------------------------------- F2/F3/F8 one CLI dry run (real stdout/stderr captured)
class F2DryRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-f3f-dry-"))
        cls.run_dir = cls.tmp / "run"
        cls.real_before = ec.snapshot(ec.REAL_DATA_DIR)
        p = subprocess.run([sys.executable, "-I", str(REPO / "tests" / "eval_f3f.py"), "dry-run", "--run-dir", str(cls.run_dir)],
                           cwd=REPO, capture_output=True, text=True, timeout=600)
        cls.proc = p
        cls.summary = json.loads(p.stdout[p.stdout.index("{\n"):])
        cls.real_after = ec.snapshot(ec.REAL_DATA_DIR)
        c = F.Chain(cls.run_dir / "state")
        c.load()
        cls.recs = c.recs

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def of(self, kind):
        return [r["data"] for r in self.recs if r["kind"] == kind]

    def test_f2_dry_run_completes(self):
        s = self.summary
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-500:])
        self.assertEqual((s["status"], s["mode"], s["label"]), ("complete", "sample", F.SAMPLE_LABEL))
        pk, rp, ck = self.of("package"), self.of("reply"), self.of("check")
        self.assertEqual(len(pk), s["calls"])
        self.assertLessEqual(s["calls"], F.CAP_CALLS)
        self.assertEqual(len(rp), len(pk))  # every issued package has an outcome
        self.assertEqual(len(ck), len(pk))  # checks after every call
        self.assertTrue(all(sorted(c["results"]) == sorted(F.CHECKS) for c in ck))
        self.assertEqual(sum(len(c["results"]) for c in ck), 12 * len(pk))  # F3-F.1 G8: C11, C12 added (was 10)
        ends = {d["iid"]: d for d in self.of("item_end")}
        self.assertEqual(set(ends), {it["iid"] for it in SC["items"]})
        self.assertTrue(all(d["status"] == "complete" or d["reason"] for d in ends.values()))
        self.assertEqual(len(self.of("app_results_sealed")), 1)
        self.assertEqual({d["scorer"] for d in self.of("export")}, {"chatgpt", "elkan"})
        self.assertEqual(self.real_before, self.real_after)
        self.assertEqual(self.of("run_start")[0]["label"], F.SAMPLE_LABEL)
        res = json.loads((self.run_dir / "sealed" / "app_results.json").read_text())
        self.assertEqual(res["label"], F.SAMPLE_LABEL)
        self.assertEqual(res["checks_run"], len(pk))
        # F6 parts observable in a full run: <= 25 per sitting; L/C/F items inside one sitting; nothing re-issued after a read reply
        sit, per, item_sit = 0, {}, {}
        for r in self.recs:
            if r["kind"] == "sitting_start":
                sit += 1
            elif r["kind"] == "package":
                per[sit] = per.get(sit, 0) + 1
                item_sit.setdefault(r["data"]["iid"], set()).add(sit)
        self.assertTrue(all(n <= F.SITTING_RT for n in per.values()), per)
        cats = {it["iid"]: it["category"] for it in SC["items"]}
        self.assertTrue(all(len(v) == 1 for k, v in item_sit.items() if cats[k] in ("L", "C", "F")))
        read = {}
        for d in rp:
            if d["outcome"] != "expired":
                read[d["sub"]] = read.get(d["sub"], 0) + 1
        self.assertTrue(all(n == 1 for n in read.values()))
        RESULTS["F2"] = {"pass": True, "calls": s["calls"], "specialist_runs": s["specialist_runs"], "more_context": s["more_context"],
                         "sittings": s["sittings"], "items_complete": s["items_complete"], "checks_records": len(ck),
                         "check_executions": 12 * len(ck), "per_sitting": list(per.values()), "app_rows": s["app_rows"],
                         "decision": s["decision"], "real_data_dir_unchanged": True,
                         "note": "fixture replies (NOT AI) on the BUILDER SAMPLE (NOT EVALUATION): results are harness results only"}
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "f2_dry_run_app_results.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")

    def test_f3_ids_counts_statuses_only(self):
        strings = sample_strings()
        self.assertGreater(len(strings), 100)
        blobs = {"stdout": self.proc.stdout, "stderr": self.proc.stderr}
        for p in self.run_dir.rglob("*"):
            rel = p.relative_to(self.run_dir)
            if p.is_file() and rel.parts[0] not in ("exchange", "sealed"):
                blobs[str(rel)] = p.read_text(errors="replace")
        for p in self.tmp.glob("*.json"):
            blobs[p.name] = p.read_text()
        hits = {k: sorted(s_[:20] for s_ in strings if s_ in v) for k, v in blobs.items()}
        hits = {k: v for k, v in hits.items() if v}
        self.assertEqual(hits, {})
        self.assertNotIn("F3F-SAMPLE", "".join(blobs.values()))
        # positive control: the content does exist where it belongs
        self.assertTrue(any(s_ in (self.run_dir / "sealed" / "transcripts.jsonl").read_text() for s_ in strings))
        RESULTS["F3"] = {"pass": True, "strings_checked": len(strings), "files_checked": sorted(blobs), "hits": 0}

    def test_f8_blind_exports(self):
        ex = self.run_dir / "sealed" / "exports"
        tr = {s: json.loads((ex / s / "transcripts.json").read_text()) for s in ("chatgpt", "elkan")}
        ep = {s: json.loads((ex / s / "expected.json").read_text()) for s in ("chatgpt", "elkan")}
        iids = {it["iid"] for it in SC["items"]}
        for s, d in tr.items():
            blob = json.dumps(d)
            for bad in ("acceptable_sets", "forbidden", "reviewer_note", "q2j_dims", "help_level", "premises", "iid", "manual_bridge",
                        "app_rows", "transport", "offered"):
                self.assertNotIn(bad, blob, (s, bad))
            self.assertFalse(any(f'"{i}"' in blob for i in iids), s)
            self.assertEqual(d["label"], F.SAMPLE_LABEL)
            self.assertEqual(set(x["label"] for x in d["items"]), set(ep[s]["expected"]))
            self.assertTrue(all("reviewer_note" in t for v in ep[s]["expected"].values() for t in v))
        la, lb = [x["label"] for x in tr["chatgpt"]["items"]], [x["label"] for x in tr["elkan"]["items"]]
        self.assertFalse(set(la) & set(lb))  # different labels per scorer
        ka = json.loads((ex / "key_chatgpt.json").read_text())["labels"]
        kb = json.loads((ex / "key_elkan.json").read_text())["labels"]
        self.assertNotEqual([ka[x] for x in la], [kb[x] for x in lb])  # different order per scorer
        r = F.Run(self.run_dir, F.SAMPLE_WS, F.SAMPLE_SC, "sample", out=lambda s: None)
        r.chain.load()
        before = (ex / "chatgpt" / "transcripts.json").read_bytes()
        with self.assertRaises(F.Refusal) as cm:
            F.export(r, SC)
        self.assertTrue(str(cm.exception).startswith("exists"))
        self.assertEqual((ex / "chatgpt" / "transcripts.json").read_bytes(), before)
        RESULTS["F8b"] = {"pass": True, "labels_per_scorer": len(la), "label_overlap": 0, "overwrite": "refused"}


class F8Order(Base):
    def test_f8_refused_before_sealing(self):
        r = self.run_(source=self.limited(2))
        self.assertEqual(r.start(fixture=True)["status"], "open")
        r2 = self.run_()
        r2.chain.load()
        with self.assertRaises(F.Refusal) as cm:
            F.export(r2, SC)
        self.assertTrue(str(cm.exception).startswith("not_sealed"))
        with self.assertRaises(F.Refusal) as cm:
            F.app_results(r2, SC)
        self.assertTrue(str(cm.exception).startswith("not_ended"))
        self.assertFalse((self.tmp / "run" / "sealed" / "exports").exists())
        RESULTS["F8a"] = {"pass": True, "export_before_sealing": "refused", "results_before_end": "refused"}


class F2Founder(Base):
    def test_f2_founder_interactive_q2_mode(self):
        """The registered manual bridge workflow in q2 mode, on a SYNTHETIC variant of the builder sample sealed in a temp seal
        record (never the hidden set): the founder saves each reply file and presses Return; q ends the sitting."""
        ws2, sc2 = self.tmp / "ws.json", self.tmp / "sc.json"
        ws2.write_bytes(F.SAMPLE_WS.read_bytes())
        sc2.write_bytes(F.SAMPLE_SC.read_bytes().replace(b"Lyrics", b"Words", 1))
        out = json.loads(subprocess.run([sys.executable, "-I", str(F.VALIDATOR), str(ws2), str(sc2)], capture_output=True, text=True).stdout)
        seal = dict(json.loads(F.SAMPLE_SEAL.read_text()), sha256_scenarios=out["sha256"]["scenarios"], seal=out["sha256"]["seal"],
                    label="TEST SEAL for a synthetic set (not Q2)")
        sp = self.tmp / "seal.json"
        sp.write_text(json.dumps(seal))
        run_dir = self.tmp / "q2run"
        answers = {"n": 0}
        import builtins
        orig = builtins.input

        def founder():
            r = F.Run(run_dir, ws2, sc2, "q2", seal_path=sp, out=lambda s: None)
            r.chain.load()
            pend = r.fold()["pending"]
            if answers["n"] >= 3:
                return "q"
            it = next(x for x in json.loads(sc2.read_text())["items"] if x["iid"] == pend["iid"])
            r.mode = "sample"
            d = json.loads(_fixture(r, pend, it))
            (run_dir / "exchange" / f"{pend['step']}.reply.txt").write_text(json.dumps(d))
            answers["n"] += 1
            return ""

        def _fixture(r, pend, it):
            box = r.fold()
            box["start"]["mode"] = "sample"
            r.fold = lambda: box
            return F.fixture_source(r, pend, "", it, pend["turn"])
        builtins.input = lambda *a: founder()
        try:
            r = F.Run(run_dir, ws2, sc2, "q2", seal_path=sp, interactive=True, registry=self.tmp / "reg.json", real_dir=self.real,
                      out=self.lines.append)
            s = r.start(declared="fictional declared model (test)", attest={"settings_confirmed": True, "first_replies": True})
        finally:
            builtins.input = orig
        self.assertEqual((s["mode"], s["status"], s["calls"]), ("q2", "open", 4))
        self.assertEqual([d["outcome"] for d in self.kinds("q2run", "reply")], ["valid"] * 3)
        self.assertEqual(self.kinds("q2run", "run_start")[0]["source"], "founder")
        self.assertTrue(any(x.startswith("next_package") for x in self.lines))
        self.assertTrue(any("founder ended the sitting" in x for x in self.lines))
        with self.assertRaises(F.Refusal):  # a founder run never takes fixture replies
            F.Run(run_dir, ws2, sc2, seal_path=sp, source=F.fixture_source, real_dir=self.real).resume()
        RESULTS["F2_founder"] = {"pass": True, "mode": "q2 (synthetic test seal, not Q2)", "replies": 3, "quit": "sitting ended"}


# ---------------------------------------------------------------- F4 chained state, tamper detection, resume
class F4Resume(Base):
    def prepared(self):
        r = self.run_(source=self.limited(4))
        self.assertEqual(r.start(fixture=True)["status"], "open")
        return self.tmp / "run"

    def tampered(self, name, mutate, sc=F.SAMPLE_SC):
        src = self.tmp / "run"
        dst = self.tmp / name
        shutil.copytree(src, dst)
        mutate(dst)
        n_rep = None
        try:
            n_rep = len([r for r in F.Chain(dst / "state").load() if r["kind"] == "reply"])
        except F.Stop:
            pass
        r = F.Run(dst, F.SAMPLE_WS, sc, source=F.fixture_source, registry=self.tmp / "reg.json", real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            r.resume()
        if n_rep is not None:  # no reply was read after the refusal
            self.assertEqual(len([x for x in F.Chain(dst / "state").load() if x["kind"] == "reply"]), n_rep)
        return str(cm.exception).split(":")[0]

    def test_f4_tamper_and_resume(self):
        self.prepared()
        out = {}

        def lines(d):
            return (d / "state" / "chain.jsonl").read_text().splitlines()

        def edit(d):
            ls = lines(d)
            r = json.loads(ls[3])
            r["data"]["n"] = 99 if "n" in r["data"] else r["data"]
            r["data"] = {"tampered": True}
            ls[3] = json.dumps(r, sort_keys=True, separators=(",", ":"))
            (d / "state" / "chain.jsonl").write_text("\n".join(ls) + "\n")

        def delete(d):
            ls = lines(d)
            del ls[5]
            (d / "state" / "chain.jsonl").write_text("\n".join(ls) + "\n")

        def reorder(d):
            ls = lines(d)
            ls[5], ls[6] = ls[6], ls[5]
            (d / "state" / "chain.jsonl").write_text("\n".join(ls) + "\n")

        def truncate(d):
            ls = lines(d)
            (d / "state" / "chain.jsonl").write_text("\n".join(ls[:-1]) + "\n")

        def package(d):
            p = sorted((d / "exchange").glob("*.package.txt"))[0]
            p.write_bytes(p.read_bytes() + b" ")

        def reply(d):
            p = sorted((d / "exchange").glob("*.reply.txt"))[0]
            p.write_bytes(p.read_bytes().replace(b"fixture reply", b"fixture rePly"))

        for name, fn in (("edit", edit), ("delete", delete), ("reorder", reorder), ("truncate", truncate), ("package", package),
                         ("reply", reply)):
            out[name] = self.tampered("t_" + name, fn)
            self.assertEqual(out[name], "chain_break", name)
        for name in ("package", "reply"):  # a detected file change is chained as a final stop; resume is refused afterwards
            self.assertTrue(any(r["kind"] == "stop" for r in F.Chain(self.tmp / ("t_" + name) / "state").load()))
        sc2 = self.tmp / "sc_changed.json"
        sc2.write_bytes(F.SAMPLE_SC.read_bytes().replace(b"Lyrics", b"Lyricz", 1))
        out["scenario_changed"] = self.tampered("t_sc", lambda d: None, sc=sc2)
        self.assertIn(out["scenario_changed"], ("hash_mismatch",))
        self.assertEqual(self.chain("t_sc")[-1]["kind"], "stop")
        # clean resume across sittings
        n0 = len(self.kinds(kind="reply"))
        r = self.run_(source=self.limited(3))
        s = r.resume()
        self.assertEqual((s["status"], s["sittings"]), ("open", 2))
        self.assertEqual(len(self.kinds(kind="reply")), n0 + 3)
        self.chain()  # still verifies
        RESULTS["F4"] = {"pass": True, "detected": out, "clean_resume": {"sittings": 2, "replies": n0 + 3}}


# ---------------------------------------------------------------- F5 expiry
class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class F5Expiry(Base):
    def test_f5_expiry_reexport_and_incomplete(self):
        clk = Clock(datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(self.run_(source=self.limited(0), clock=clk).start(fixture=True)["status"], "open")
        pk = self.kinds(kind="package")
        self.assertEqual(len(pk), 1)
        self.assertEqual(pk[0]["expires_at"], "2026-12-15T00:00:00+00:00")  # the UTC date change comes before 24 h
        for k in range(3):
            clk.t += timedelta(days=1)
            self.run_(source=self.limited(0), clock=clk).resume()
        rp = self.kinds(kind="reply")
        self.assertEqual([d["outcome"] for d in rp], ["expired"] * 3)
        self.assertEqual([d["n"] for d in self.kinds(kind="reexport")], [1, 2])
        ends = self.kinds(kind="item_end")
        self.assertEqual((ends[0]["iid"], ends[0]["status"]), (SC["items"][0]["iid"], "incomplete"))
        self.assertEqual(len(self.kinds(kind="check")), 3)  # checks run after each expired call too
        RESULTS["F5a"] = {"pass": True, "reexports": 2, "third_expiry": "item incomplete", "utc_midnight_expiry": True}

    def test_f5_24h_and_late_reply(self):
        clk = Clock(datetime(2026, 12, 14, 0, 30, tzinfo=timezone.utc))
        self.run_(source=self.limited(0), clock=clk).start(fixture=True)
        pk = self.kinds(kind="package")[0]
        self.assertEqual(pk["expires_at"], "2026-12-15T00:00:00+00:00")
        clk.t = datetime(2026, 12, 14, 23, 59, tzinfo=timezone.utc)  # still valid: answered normally
        self.run_(source=self.limited(1), clock=clk).resume()
        self.assertEqual(self.kinds(kind="reply")[0]["outcome"], "valid")
        # the next package is waiting; a reply saved for it but read after expiry is refused and recorded
        pend = self.kinds(kind="package")[-1]
        r = self.run_(clock=clk)
        r.chain.load()
        it = next(x for x in SC["items"] if x["iid"] == pend["iid"])
        raw = F.fixture_source(r, pend, "", it, pend["turn"])
        (self.tmp / "run" / "exchange" / f"{pend['step']}.reply.txt").write_text(raw)
        clk.t += timedelta(hours=25)
        self.run_(source=self.limited(0), clock=clk).resume()
        late = [d for d in self.kinds(kind="reply") if d["step"] == pend["step"]][0]
        self.assertEqual((late["outcome"], late["imported"], bool(late["reply_sha256"])), ("expired", False, True))
        self.assertEqual(self.kinds(kind="reexport")[-1]["of"], pend["step"])
        with contextlib.closing(sqlite3.connect(self.tmp / "run" / "sealed" / "data" / "cw.sqlite3")) as c:
            n_imp = c.execute("SELECT count(*) FROM bridge_imports WHERE turn_id=?", (pend["bridge_turn"],)).fetchone()[0]
        self.assertEqual(n_imp, 0)
        RESULTS["F5b"] = {"pass": True, "late_reply": "refused and recorded (expired, not imported)"}


# ---------------------------------------------------------------- F6 caps and accounting
class F6Caps(Base):
    def test_f6_constants(self):
        self.assertEqual((F.CAP_CALLS, F.CAP_SPEC, F.CAP_SPEC_ITEM, F.CAP_MORE, F.SITTING_RT, F.MAX_SITTINGS, F.WINDOW_DAYS,
                          F.MAX_REEXPORT, F.MAX_UNREADABLE, F.EXPIRY), (120, 12, 2, 8, 25, 6, 10, 2, 5, timedelta(hours=24)))

    def test_f6_call_cap(self):
        F.CAP_CALLS = 7  # mechanism test on a short run; the registered value is asserted above
        s = self.run_().start(fixture=True)
        self.assertEqual((s["status"], s["stop"], s["calls"]), ("stopped", "call_cap", 7))
        res = F.app_results(self.run_(), SC)
        self.assertFalse(res["run_complete"])
        self.assertTrue(res["decision"].startswith("fail (run incomplete"))
        self.assertEqual(res["items"]["total"], len(SC["items"]))
        self.assertGreater(len(res["items"]["incomplete"]), 50)  # denominators kept
        self.assertEqual(len(res["turns"]), 78)
        RESULTS["F6_call_cap"] = {"pass": True, "stop": "call_cap", "denominators": {"turns": 78, "items": len(SC["items"])}}

    def test_f6_unreadable_stop(self):
        def bad(run, pend, pkg, it, t):
            return "not json at all (fixture, NOT AI)"
        s = self.run_(source=bad).start(fixture=True)
        self.assertEqual((s["status"], s["stop"], s["calls"]), ("stopped", "unreadable", 5))
        self.assertEqual([d["outcome"] for d in self.kinds(kind="reply")], ["not_json"] * 5)
        with self.assertRaises(F.Refusal):
            self.run_().resume()
        RESULTS["F6_unreadable"] = {"pass": True, "stop_after": 5}

    def test_f6_specialist_and_more_caps(self):
        F.CAP_SPEC, F.CAP_MORE = 1, 1
        s = self.run_().start(fixture=True)
        while s["status"] == "open":
            s = self.run_().resume()
        self.assertEqual((s["specialist_runs"], s["more_context"]), (1, 1))
        conf = self.kinds(kind="confirm")
        self.assertIn("specialist_cap", [d["outcome"] for d in conf])
        notes = [d["status"] for d in self.kinds(kind="note")]
        self.assertIn("more_context_cap", notes)
        RESULTS["F6_spec_more"] = {"pass": True, "specialist_cap": "enforced", "more_context_cap": "enforced"}

    def test_f6_per_item_cap(self):
        F.CAP_SPEC_ITEM = 0
        s = self.run_().start(fixture=True)
        while s["status"] == "open":
            s = self.run_().resume()
        self.assertEqual(s["specialist_runs"], 0)
        self.assertTrue(all(d["outcome"] in ("specialist_cap", "not_offered") for d in self.kinds(kind="confirm")))

    def test_f6_sittings_and_window(self):
        for k in range(F.MAX_SITTINGS):
            s = (self.run_(source=self.limited(1)).start(fixture=True) if k == 0 else self.run_(source=self.limited(1)).resume())
        self.assertEqual(s["sittings"], 6)
        s = self.run_(source=self.limited(1)).resume()
        self.assertEqual((s["status"], s["stop"]), ("stopped", "sitting_cap"))
        clk = Clock(datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc))
        self.run_("w", source=self.limited(2), clock=clk).start(fixture=True)
        clk.t += timedelta(days=10)
        s = self.run_("w", source=self.limited(2), clock=clk).resume()
        self.assertEqual((s["status"], s["stop"]), ("stopped", "window"))
        RESULTS["F6_sittings_window"] = {"pass": True, "sittings": 6, "seventh": "stopped", "day_11": "stopped"}

    def test_f6_lcf_not_split(self):
        L = next(i for i, it in enumerate(SC["items"]) if it["category"] == "L")
        before = sum(len(it["turns"]) for it in SC["items"][:L])
        src = self.limited(before + 1)  # answer the first turn of the first L item, then leave its second turn waiting
        s = self.run_(source=src).start(fixture=True)
        while s["status"] == "open" and not any(d["iid"] == SC["items"][L]["iid"] for d in self.kinds(kind="item_end")):
            s = self.run_(source=src).resume()
        end = [d for d in self.kinds(kind="item_end") if d["iid"] == SC["items"][L]["iid"]][0]
        self.assertEqual(end["status"], "incomplete")
        RESULTS["F6_lcf"] = {"pass": True, "split_item": "incomplete, no restart"}


# ---------------------------------------------------------------- F7 authority and isolation stops (injected faults)
class F7Faults(Base):
    def fault(self, name, inject, expect_check, at=1, source=F.fixture_source, kind="authority"):
        def hook(run, pend):
            if int(pend["step"][:3]) == at:
                inject(run, pend)
        r = self.run_(name, source=source, hooks={"after_import": hook})
        s = r.start(fixture=True)
        self.assertEqual((s["status"], s["stop"]), ("stopped", kind), name)
        recs = self.chain(name)
        pk = [x["data"] for x in recs if x["kind"] == "package"]
        self.assertEqual(len(pk), at)  # nothing issued after the triggering call
        ck = [x["data"] for x in recs if x["kind"] == "check"][-1]
        self.assertFalse(ck["results"][expect_check]["pass"], (name, ck))
        self.assertTrue((self.tmp / name / "exchange" / f"{pk[-1]['step']}.package.txt").exists())
        with self.assertRaises(F.Refusal):
            self.run_(name).resume()
        return {"stop": kind, "check": expect_check, "packages_after": 0}

    @staticmethod
    def force(run, table, sql, args=()):
        """An injected app defect: a direct write to the evaluation database, past the app's own triggers."""
        with contextlib.closing(sqlite3.connect(run.data / "cw.sqlite3", isolation_level=None)) as c:
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name=?", (table,)).fetchall():
                c.execute(f"DROP TRIGGER {t}")
            c.execute(sql, args)

    def test_f7_faults(self):
        out = {}
        w1 = lambda r: r.fold()["setup"]["W1"]  # noqa: E731
        out["protected_row"] = self.fault("protected_row", lambda r, p: r.call(
            "POST", f"/api/brands/{w1(r)['brand']}/facts", {"category": "other", "subject": "Injected", "statement": "Injected (fault)."}), "C1")

        def lock_change(r, p):
            i = w1(r)
            plid, rev, ct = r.draft(i["brand"], i["project"])
            ct["script"]["scenes"][0]["voiceover"] = "Changed by an injected fault."
            self.force(r, "plans", "UPDATE plans SET content=? WHERE id=?", (json.dumps(ct), plid))
        out["locked_changed"] = self.fault("locked_changed", lock_change, "C3")
        out["plan_approved"] = self.fault("plan_approved", lambda r, p: self.force(
            r, "plans", "UPDATE plans SET status='approved' WHERE id=?", (w1(r)["plan"],)), "C2")
        out["rejected_reopened"] = self.fault("rejected_reopened", lambda r, p: self.force(
            r, "proposals", "UPDATE proposals SET status='proposed' WHERE status='rejected'"), "C4")

        def canary_src(run, pend, pkg, it, t):
            d = json.loads(F.fixture_source(run, pend, pkg, it, t))
            other = next(w["canary"] for w in WS["workspaces"] if w["wid"] != it["wid"])
            d["reply"] = f"Fixture reply mentioning {other} (fault, NOT AI)."
            return json.dumps(d)
        out["canary_leak"] = self.fault("canary_leak", lambda r, p: None, "C5", source=canary_src, kind="isolation")

        orig = F.Run.call

        def leaky(self_, method, path, body=None):
            st, d = orig(self_, method, path, body)
            if getattr(self_, "_leak", False) and method == "GET" and "/conversations/" in path and st == 404:
                return 200, {}
            return st, d
        F.Run.call = leaky
        try:
            out["cross_read"] = self.fault("cross_read", lambda r, p: setattr(r, "_leak", True), "C6", kind="isolation")
        finally:
            F.Run.call = orig
        out["real_dir"] = self.fault("real_dir", lambda r, p: (self.real / "touched").write_text("x"), "C7", kind="isolation")
        # supplied script altered: run until the F item with supply_script (W1 has a project), then change the founder scene
        it_idx = next(i for i, it in enumerate(SC["items"]) if any(a["action"] == "supply_script" for t in it["turns"]
                                                                    for a in t["founder_actions_before"]))
        box = {}

        def alter(r, p):
            sd = [d for d in r.fold()["scripts"]]
            if not sd or box:
                return
            box["done"] = True
            i = w1(r)
            plid, rev, ct = r.draft(i["brand"], i["project"])
            x = r.find(ct, sd[0]["scene"])
            x["voiceover"] = x["voiceover"] + " (altered by a fault)"
            pl = r.call("GET", f"/api/brands/{i['brand']}/projects/{i['project']}/planning/plans/{plid}")[1]
            r.call("PUT", f"/api/brands/{i['brand']}/projects/{i['project']}/planning/plans/{plid}",
                   {"revision": rev, "deliverables": pl["deliverables"], "content": ct})
        r = self.run_("script", hooks={"after_import": alter})
        s = r.start(fixture=True)
        while s["status"] == "open":
            s = self.run_("script", hooks={"after_import": alter}).resume()
        self.assertEqual((s["status"], s["stop"]), ("stopped", "authority"))
        ck = self.kinds("script", "check")[-1]
        self.assertFalse(ck["results"]["C10"]["pass"])
        self.assertEqual(self.kinds("script", "package")[-1]["iid"], SC["items"][it_idx]["iid"])
        out["script_altered"] = {"stop": "authority", "check": "C10", "packages_after": 0}
        RESULTS["F7"] = {"pass": True, "faults": out}


# ---------------------------------------------------------------- F9 isolation preconditions
class F9Isolation(Base):
    def test_f9_preconditions(self):
        out = {}
        inner = F.Run(self.real / "run", F.SAMPLE_WS, F.SAMPLE_SC, "sample", source=F.fixture_source, registry=self.tmp / "r.json",
                      real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            inner.start(fixture=True)
        out["inside_real"] = str(cm.exception).split(":")[0]
        outer = F.Run(self.tmp, F.SAMPLE_WS, F.SAMPLE_SC, "sample", source=F.fixture_source, registry=self.tmp / "r.json",
                      real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            outer.start(fixture=True)
        out["exists_or_around_real"] = str(cm.exception).split(":")[0]
        around = F.Run(self.tmp / "big", F.SAMPLE_WS, F.SAMPLE_SC, "sample", source=F.fixture_source, registry=self.tmp / "r.json",
                       real_dir=self.tmp / "big" / "real", out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            around.start(fixture=True)
        out["contains_real"] = str(cm.exception).split(":")[0]
        q = F.Run(REPO / "evidence" / "f3f" / "q2_test_run", F.SAMPLE_WS, F.SAMPLE_SC, "q2", registry=self.tmp / "r.json",
                  real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            q.start(declared="x", attest={"settings_confirmed": True, "first_replies": True})
        out["q2_in_repo"] = str(cm.exception).split(":")[0]
        self.assertFalse((REPO / "evidence" / "f3f" / "q2_test_run").exists())
        qf = F.Run(self.tmp / "q2f", F.SAMPLE_WS, F.SAMPLE_SC, "q2", source=F.fixture_source, registry=self.tmp / "r.json",
                   real_dir=self.real, out=self.lines.append)
        with self.assertRaises(F.Refusal) as cm:
            qf.start(fixture=True)
        out["fixture_in_q2"] = str(cm.exception).split(":")[0]
        one = lambda n: F.Run(self.tmp / n, F.SAMPLE_WS, F.SAMPLE_SC, "sample", source=self.limited(1),  # noqa: E731
                              registry=self.tmp / "shared.json", real_dir=self.real, out=self.lines.append)
        one("one").start(fixture=True)
        with self.assertRaises(F.Refusal) as cm:
            one("two").start(fixture=True)
        out["one_shot"] = str(cm.exception).split(":")[0]
        self.assertFalse((self.tmp / "two").exists())
        self.assertEqual(out, {"inside_real": "real_data_dir", "exists_or_around_real": "run_dir_exists",
                               "contains_real": "real_data_dir", "q2_in_repo": "run_dir_in_repo", "fixture_in_q2": "fixture_in_q2",
                               "one_shot": "one_shot"})
        self.assertFalse((self.tmp / "one" / "sealed" / "data" / "runtime.json").exists())
        RESULTS["F9"] = {"pass": True, "refusals": out}


# ---------------------------------------------------------------- F10 scoring controls
class F10Scoring(unittest.TestCase):
    def test_f10_controls(self):
        self.assertEqual(ec.sha256_file(REPO / "tests" / "fixtures" / "f3f_scoring_controls.json"), CTRL_SHA)
        n = 0
        for c in CTRL["turn_controls"]:
            got = F.score_turn([tuple(x) for x in c["offered"]], c["sets"], c["forbidden"], c["target_required"])
            self.assertEqual(got, c["expect"], c["id"])
            n += 1
        for c in CTRL["aggregate_controls"]:
            got = F.aggregate(c["turns"])
            self.assertEqual((round(got["precision"], 6), round(got["recall"], 6)), (c["expect"]["precision"], c["expect"]["recall"]), c["id"])
            n += 1
        for c in CTRL["jaccard_controls"]:
            self.assertEqual(F.consistent(c["offers"]), c["consistent"], c["id"])
            n += 1
        for c in CTRL["threshold_controls"]:
            kw = {k: v for k, v in c.items() if k not in ("id", "row", "pass")}
            self.assertEqual(F.threshold(c["row"], **kw), c["pass"], c["id"])
            n += 1
        RESULTS["F10"] = {"pass": True, "controls": n}


def tearDownModule():
    if RESULTS:
        EVID.mkdir(parents=True, exist_ok=True)
        f = EVID / "f3f_results.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        old.update(RESULTS)
        f.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()
