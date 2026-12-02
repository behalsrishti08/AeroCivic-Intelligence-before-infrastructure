"""Stage S2 gate: offline. The model call is a scripted fake; approval files are temp files written by this test (the real experimental/APPROVAL.json is never read or written)."""
import io, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental", ROOT / "experimental/scripts"): sys.path.insert(0, str(p))
import lab_server as L
import live_one_flow_s2 as SC
from lab import evalgate as G
LAB = L.Lab()
def approval(stage="S2", max_usd=0.02):
    f = Path(tempfile.mkdtemp()) / "APPROVAL.json"; f.write_text(json.dumps(dict(approved_by="test", stage=stage, max_usd=max_usd, date="2026-11-29"))); return f
class Fake:
    def __init__(self, resp=None): self.calls = []; self.resp = resp
    def __call__(self, url, body, token):
        self.calls.append(body)
        pts = [dict(stakeholder="local", text="Article 4 sets a 50 feet setback item for aviation uses; read the full provision.", cites=[dict(kind="page", doc_id="pbc_article4", page=135, quote="within 50 feet of any property line")])]
        return self.resp or dict(choices=[dict(message=dict(content=json.dumps(dict(points=pts))), finish_reason="stop")], usage=dict(prompt_tokens=4800, completion_tokens=300), model="google/gemini-3.5-flash-lite")
ENV = {"VERTEX_PROJECT": "demo", "VERTEX_ACCESS_TOKEN": "ya29.FAKE_FOR_TEST_ONLY"}
class S2(unittest.TestCase):
    def test_dry_run_calls_nothing_and_stays_inside_the_combined_ceiling(self):
        d = SC.dry(LAB); self.assertTrue(d["nothing_was_called"]); self.assertTrue(d["within_ceiling"]); self.assertLessEqual(d["combined_worst_case_usd"], 0.05); self.assertEqual(d["stage_s2"]["max_requests"], 1); self.assertEqual(d["stage_s"]["max_calls"], 4)
        self.assertAlmostEqual(d["combined_worst_case_usd"], d["stage_s"]["worst_usd_with_one_transient_retry_each"] + d["stage_s2"]["worst_usd_with_one_transient_retry"], places=4)
    def test_s2_question_is_not_a_stage_f_question(self):
        qs = json.loads((ROOT / "experimental/data/eval/questions_v3.json").read_text()); txt = json.dumps(qs).lower(); self.assertNotIn(SC.BODY["question"].lower()[:60], txt)
    def test_blocked_without_approval_and_with_wrong_stage_or_too_small_budget(self):
        f = Fake()
        with self.assertRaises(G.GateError): SC.run(LAB, approval=Path(tempfile.mkdtemp()) / "none.json", env=ENV, post=f)
        with self.assertRaises(G.GateError): SC.run(LAB, approval=approval("S"), env=ENV, post=f)
        with self.assertRaises(G.GateError): SC.run(LAB, approval=approval(max_usd=0.005), env=ENV, post=f)
        with self.assertRaises(G.GateError): SC.run(LAB, approval=approval(), env={}, post=f) if not __import__("os").environ.get("VERTEX_PROJECT") else self.skipTest("VERTEX_PROJECT set in this shell")
        self.assertEqual(f.calls, [])
    def test_approved_run_makes_exactly_one_call_and_validates_the_points(self):
        f = Fake(); out = Path(tempfile.mkdtemp()) / "r.json"; r = SC.run(L.Lab(), approval=approval(), env=ENV, post=f, out=out)
        self.assertEqual(len(f.calls), 1); self.assertNotIn("response_format", f.calls[0]); self.assertEqual(r["synthesis_status"], "live_generated"); self.assertEqual(len(r["valid_points"]), 1); self.assertEqual(r["ledger"]["requests"], 1); self.assertLess(r["cost_upper_bound_usd"], 0.02)
        self.assertTrue(out.exists()); self.assertNotIn("FAKE_FOR_TEST_ONLY", out.read_text()); self.assertIn(("pbc_article4", 135), [tuple(x) for x in r["evidence_pages"]])
    def test_provider_403_is_recorded_without_charge_and_without_retry_storm(self):
        import urllib.error
        def deny(url, body, token): deny.n += 1; raise urllib.error.HTTPError(url, 403, "m", {}, io.BytesIO(b'{"error":{"status":"PERMISSION_DENIED"}}'))
        deny.n = 0; r = SC.run(L.Lab(), approval=approval(), env=ENV, post=deny)
        self.assertEqual(r["synthesis_status"], "unavailable"); self.assertEqual(r["ledger"]["spent_upper_usd"], 0.0); self.assertLessEqual(deny.n, 2); self.assertEqual(r["status"], "evidence_found")
if __name__ == "__main__": unittest.main()
