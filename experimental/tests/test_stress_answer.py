"""Evolution Engine results inside /api/lab/answer. ALL OFFLINE: the model is a scripted fake (synthetic test data), no network, no spend."""
import json, os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import answer as AN
LAB = L.Lab()
ST = dict(assumptions=dict(pads=4, charging_units=4), energy=dict(charger_kw=350, kwh_per_charge=175, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))
REQ = dict(question="Does my 4-pad design hold up in a grid outage?", location=dict(lat=28.10376, lon=-81.88522), assumptions=dict(pads=4, charging_units=4), stress=ST)
def synth_with(points): return lambda prompt: dict(ok=True, text=json.dumps(dict(points=points)), model="fake", usage={}, cost_upper_bound_usd=0, latency_s=0, finish_reason="stop")
class T(unittest.TestCase):
    def setUp(self): L._STRESS_CACHE.clear()
    def test_deterministic_answer_without_model(self):
        r = LAB.answer(REQ); self.assertEqual(r["engineering"]["stress_state"]["status"], "completed"); self.assertEqual(r["synthesis"]["status"], "disabled")
        self.assertIn("simulated runs", r["engineering"]["stress"]["summary"]["direct_answer"]); self.assertTrue(any(i.get("tool") == "stress_test" for s in r["passport"]["sections"] for i in s["items"]))
    def test_prompt_contains_only_engine_fields_and_no_research_figures(self):
        seen = []
        AN.build(LAB, REQ, lambda prompt: (seen.append(prompt), dict(ok=False, reason="disabled"))[1]); pr = seen[0]
        self.assertIn('"stress_test"', pr); self.assertNotIn("92-93%", pr); self.assertNotIn("research_notes", pr)
    def test_model_numbers_must_trace_to_the_result(self):
        r0 = LAB.answer(REQ); sv = AN._stress_view(r0["engineering"]["stress"]); passed, runs = sv["alternatives"][0]["held_out_passed"], sv["alternatives"][0]["held_out_runs"]
        good = dict(stakeholder="suntrax", text=f"In the simulation the first alternative passed {passed} of {runs} held-out runs.", cites=[dict(kind="tool", tool="stress_test", value=passed)])
        bad = dict(stakeholder="suntrax", text="The design saves 37 percent energy.", cites=[dict(kind="tool", tool="stress_test", value=passed)])
        r = AN.build(LAB, REQ, synth_with([good, bad])); syn = r["synthesis"]
        self.assertEqual(syn["status"], "live_generated"); self.assertEqual(len(syn["valid_points"]), 1); self.assertTrue(any("not traceable" in d["reason"] for d in syn["dropped"]))
    def test_model_unavailable_keeps_the_deterministic_result(self):
        r = AN.build(LAB, REQ, lambda p: dict(ok=False, reason="quota", message="Model quota reached.")); self.assertEqual(r["synthesis"]["status"], "unavailable"); self.assertEqual(r["engineering"]["stress_state"]["status"], "completed"); self.assertTrue(r["engineering"]["stress"]["summary"]["alternatives"] is not None)
    def test_missing_parameters_are_listed_not_guessed(self):
        r = LAB.answer(dict(REQ, stress=dict(assumptions=dict(pads=4)))); s = r["engineering"]["stress_state"]; self.assertEqual(s["status"], "needs_input"); self.assertTrue(s["missing"]); self.assertIsNone(AN._stress_view(r["engineering"]["stress"]))
    def test_interrupted_run_reports_no_partial_numbers(self):
        os.environ["STRESS_MAX_RUNS"] = "50"
        try: r = LAB.answer(REQ)
        finally: del os.environ["STRESS_MAX_RUNS"]
        s = r["engineering"]["stress_state"]; self.assertEqual(s["status"], "interrupted"); self.assertIn("none reported", s["partial_results"]); self.assertIsNone(r["engineering"]["stress"])
    def test_works_without_a_covered_jurisdiction(self):
        r = LAB.answer(dict(question="grid outage?", jurisdiction="Polk County", stress=ST)); self.assertEqual(r["status"], "evidence_gap"); self.assertEqual(r["engineering"]["stress_state"]["status"], "completed")
    def test_no_stress_leaves_previous_behaviour(self):
        r = LAB.answer(dict(REQ, stress=None)); self.assertEqual(r["engineering"]["stress_state"]["status"], "not_requested")
    def test_determination_stays_none(self): self.assertTrue(LAB.answer(REQ)["determination"].startswith("none"))
if __name__ == "__main__": unittest.main()
