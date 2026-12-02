"""Vertex lab adapter + live smoke script with a FAKE transport. No network, no credentials, no spend."""
import json, sys, tempfile, unittest, urllib.error, io
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import vertex as V, evalgate as G
from aerocivic import live as LV
sys.path.insert(0, str(ROOT / "experimental/scripts")); import live_smoke as SM
ENV = dict(VERTEX_PROJECT="p", VERTEX_MODEL="gemini-3.5-flash-lite", VERTEX_ACCESS_TOKEN="ya29.SECRETTOKEN")
LAB = L.Lab()
def resp(text, pt=1000, ct=60): return dict(choices=[dict(message=dict(content=text), finish_reason="stop")], usage=dict(prompt_tokens=pt, completion_tokens=ct))
def mk(post, **k): return V.VertexLab(LV.Config(ENV), LV.TokenProvider(env=ENV), post, **k)
def approval(d, stage="S", usd=0.05): p = Path(d) / "APPROVAL.json"; p.write_text(json.dumps(dict(approved_by="test fixture", stage=stage, max_usd=usd, date="2026-11-27"))); return p
class Adapter(unittest.TestCase):
    def test_cost_from_usage(self):
        v = mk(lambda u, b, t: resp("{}", 1000, 100)); txt, c = v("hi"); cfg = LV.Config(ENV)
        self.assertAlmostEqual(c, (1000 * cfg.price_in + 100 * cfg.price_out) / 1e6 * cfg.margin, places=9); self.assertEqual(v.events[0]["input_tokens"], 1000)
    def test_missing_usage_charges_worst_case(self):
        v = mk(lambda u, b, t: dict(choices=[dict(message=dict(content="{}"))])); _, c = v("x" * 300); self.assertEqual(c, v._worst("x" * 300)); self.assertFalse(v.events[0]["usage_reported"])
    def test_per_call_limit_blocks_before_sending(self):
        sent = []; v = mk(lambda u, b, t: sent.append(1) or resp("{}"), max_call_usd=0.0001)
        with self.assertRaises(V.VertexError): v("y" * 5000)
        self.assertEqual(sent, [])
    def test_auth_error_halts_and_token_not_leaked(self):
        def post(u, b, t): raise urllib.error.HTTPError(u, 403, "denied ya29.SECRETTOKEN", {}, io.BytesIO(b"Bearer ya29.SECRETTOKEN"))
        v = mk(post)
        with self.assertRaises(V.VertexError) as c: v("hi")
        self.assertNotIn("SECRETTOKEN", str(c.exception)); self.assertNotIn("SECRETTOKEN", json.dumps(v.events))
        with self.assertRaises(V.VertexError): v("again")   # halted
    def test_request_shape(self):
        seen = {}; v = mk(lambda u, b, t: seen.update(u=u, b=b, t=t) or resp("{}")); v("hello")
        self.assertIn("/projects/p/", seen["u"]); self.assertEqual(seen["b"]["model"], "google/gemini-3.5-flash-lite"); self.assertEqual(seen["b"]["temperature"], 0); self.assertNotIn("response_format", seen["b"])
class Gate(unittest.TestCase):
    def test_factory_refuses_without_approval(self):
        self.assertFalse(G.APPROVAL.exists(), "Claude must never create APPROVAL.json")
        with self.assertRaises(G.GateError): G.vertex_llm_factory("S")
    def test_smoke_end_to_end_with_fake_model(self):
        script = iter([json.dumps(dict(tool="search_pages", args=dict(jurisdiction="Palm Beach", query="heliport", k=5), rationale="search")), json.dumps(dict(tool="finish", args=dict(reason="enough"), rationale="done"))])
        with tempfile.TemporaryDirectory() as d:
            ap = approval(d); v = mk(lambda u, b, t: resp(next(script), 1500, 80))
            r = SM.run(lab=LAB, llm_factory=lambda: v, approval=ap, out=Path(d) / "o.json")
            self.assertEqual(r["status"], "evidence_found"); self.assertEqual(r["llm_calls"], 2); self.assertEqual(len(r["model_events"]), 2); self.assertGreater(r["cost_usd_settled"], 0); self.assertLess(r["cost_usd_settled"], 0.05)
            self.assertTrue(any(e["tool"] == "search_pages" for e in r["trace"])); self.assertTrue((Path(d) / "o.json").exists()); self.assertEqual(r["determination"], "none")
    def test_smoke_wrong_stage_or_budget_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            v = mk(lambda u, b, t: resp("{}"))
            with self.assertRaises(G.GateError): SM.run(lab=LAB, llm_factory=lambda: v, approval=approval(d, "A", 0.1))
            with self.assertRaises(G.GateError): SM.run(lab=LAB, llm_factory=lambda: v, approval=approval(d, "S", 5))
if __name__ == "__main__": unittest.main()
