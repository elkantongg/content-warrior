"""F3-H.2B candidate registration, offline (docs/F3H2B_ACCEPTANCE.md D3; criteria 13752d0). Loopback test double and fake
host samples only: no live inference.

  python3 -m unittest discover -s autoeval -v
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_f3h2b as C  # noqa: E402
import test_f3h as T1  # noqa: E402
import test_f3h11 as T11  # noqa: E402
import test_f3h2a as T2  # noqa: E402

A, B, H = C.A, C.B, C.H
READY = {"ready": True, "unmet": []}


class D3Candidate(T2.Base):
    def test_d3_configuration_and_protocol(self):
        self.assertEqual({**C.config(), "model": B.BASE_CONFIG["model"]}, B.config("s"))
        self.assertEqual(C.config()["format"], B.F31_SCHEMA)
        self.assertNotIn("think", C.config())
        self.assertEqual({**C.PROTOCOL, "name": B.PROTOCOLS["s"]["name"]}, B.PROTOCOLS["s"])
        self.assertEqual(H.check_protocol(C.PROTOCOL), C.PROTOCOL)
        self.assertEqual((C.PROTOCOL["attempt_caps"], len(C.PROTOCOL["select"])), ({"calls": 5}, 5))
        self.assertEqual(C.CANDIDATE_IDENTITY["version"], B.PILOT_IDENTITY["version"])

    def test_d3_identity_lock(self):
        real = B.PilotOllama.identity
        try:
            B.PilotOllama.identity = lambda self, refresh=False: dict(C.CANDIDATE_IDENTITY)
            self.assertEqual(C.provider().model, "qwen3-vl:4b-instruct")
            for k, v in (("digest", "0" * 64), ("version", "ollama 0.40.23"), ("model", "qwen3-vl:4b"), ("license_sha256", None)):
                B.PilotOllama.identity = lambda self, refresh=False, k=k, v=v: {**C.CANDIDATE_IDENTITY, k: v}
                with self.assertRaisesRegex(H.Refusal, "identity: " + k):
                    C.run(self.tmp / "r", ready=READY)
            self.assertFalse((self.tmp / "r").exists())
        finally:
            B.PilotOllama.identity = real

    def test_d3_readiness_and_requests(self):
        with self.assertRaisesRegex(H.Refusal, "readiness: RG2"):
            C.run(self.tmp / "r", pv=object(), ready={"ready": False, "unmet": ["RG2_swap_le_2GiB"]})
        self.assertFalse((self.tmp / "r").exists())
        fk = T1.FakeOllama()
        try:
            fk.state["chat"] = T11.chat_ok
            pv = B.PilotOllama({**C.config(), "base_url": f"http://127.0.0.1:{fk.port}", "model": "testmodel:7b"})
            s = H.run_suite(self.tmp / "stage-c", pv, registry=self.reg, real_dir=self.real, protocol=C.PROTOCOL,
                            out=lambda s: None, host=T2.FakeHost())
            self.assertEqual(s["items_complete"], 5)
            bodies = fk.chats()
            self.assertEqual(len(bodies), 5)
            for b in bodies:
                self.assertEqual((b["format"], b["options"]), (B.F31_SCHEMA, B.BASE_CONFIG["options"]))
                self.assertEqual([m["role"] for m in b["messages"]], ["user"])
                self.assertNotIn("think", b)
            scr = B.screen(self.tmp, C.PILOT)
            self.assertEqual(scr["conditions"]["S5_semantic_creative"], "pending_review")
            C.summary(self.tmp, self.tmp / "out")
            self.assertIn("F3-H.2B", (self.tmp / "out" / "measurements.json").read_text())
        finally:
            fk.close()


if __name__ == "__main__":
    unittest.main()
