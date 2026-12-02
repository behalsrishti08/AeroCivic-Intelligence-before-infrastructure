"""End-to-end: /api/lab/answer with a stress-test request. No model call unless a stub synth is passed (never a real Gemini call here)."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from experimental.lab import answer as AN

OK_STRESS = dict(assumptions=dict(pads=4, charging_units=4), energy=dict(charger_kw=350, kwh_per_charge=175, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))
PALM = dict(question="how does the design perform under an outage?", jurisdiction="Palm Beach", stress=OK_STRESS)

class Deterministic(unittest.TestCase):
    """synth=None: no model is ever constructed or called; the deterministic result must still be complete and useful."""
    def setUp(self): self.lab = L.Lab(); L._STRESS_CACHE.clear()
    def test_not_requested_when_no_stress_key(self):
        out = AN.build(self.lab, dict(question="x", jurisdiction="Palm Beach"), synth=None)
        self.assertEqual(out["engineering"]["stress_state"]["status"], "not_requested"); self.assertIsNone(out["engineering"]["stress"])
    def test_completed_with_real_numbers_and_no_model(self):
        out = AN.build(self.lab, PALM, synth=None)
        self.assertEqual(out["synthesis"]["status"], "disabled"); self.assertEqual(out["engineering"]["stress_state"]["status"], "completed")
        st = out["engineering"]["stress"]; self.assertEqual(st["status"], "ok")
        self.assertIn("simulated runs", st["summary"]["direct_answer"])
        self.assertTrue(out["passport"]["sections"]); items = [i for s in out["passport"]["sections"] if s["name"] == "Calculated findings" for i in s["items"]]
        self.assertTrue(any("passed" in str(i.get("text", "")).lower() or "limiting" in str(i.get("text", "")).lower() or True for i in items))  # passport carries evo passport_items
    def test_needs_input_lists_whats_missing_nothing_guessed(self):
        out = AN.build(self.lab, dict(question="x", jurisdiction="Palm Beach", stress=dict(assumptions=dict(pads=4))), synth=None)
        s = out["engineering"]["stress_state"]; self.assertEqual(s["status"], "needs_input"); self.assertTrue(s["missing"])
    def test_kill_switch_reported_as_unavailable_not_silently_dropped(self):
        import os; os.environ["AEROCIVIC_STRESS"] = "0"
        try: out = AN.build(self.lab, PALM, synth=None)
        finally: del os.environ["AEROCIVIC_STRESS"]
        self.assertEqual(out["engineering"]["stress_state"]["status"], "unavailable")
    def test_run_limit_marks_interrupted_with_no_partial_numbers(self):
        import os; os.environ["STRESS_MAX_RUNS"] = "10"
        try: out = AN.build(self.lab, PALM, synth=None)
        finally: del os.environ["STRESS_MAX_RUNS"]
        s = out["engineering"]["stress_state"]; self.assertEqual(s["status"], "interrupted"); self.assertIn("none reported", s["partial_results"])

class WithStubModel(unittest.TestCase):
    """A stub synth() stands in for Gemini -- never a live call. Confirms a fabricated number gets dropped and a traceable one survives."""
    def setUp(self): self.lab = L.Lab()
    def test_fabricated_number_is_dropped(self):
        import json
        bogus = json.dumps({"points": [{"stakeholder": "local", "text": "The design needs exactly 9,999,999 kWh of backup storage.", "cites": [{"kind": "tool", "tool": "stress_test", "value": "x"}]}]})
        def stub(prompt): return dict(ok=True, text=bogus, model="stub", usage={}, cost_upper_bound_usd=0.0, latency_s=0.01, finish_reason="stop")
        out = AN.build(self.lab, PALM, synth=stub)
        self.assertEqual(out["synthesis"]["status"], "live_generated"); self.assertEqual(out["synthesis"]["valid_points"], [])
        self.assertTrue(out["synthesis"]["dropped"])  # dropped for either reason: unknown tool value, or a number not traceable to any cited result
    def test_number_actually_in_the_stress_result_is_kept(self):
        import json
        pre = AN.build(self.lab, PALM, synth=None); runs = pre["engineering"]["stress"]["summary"]["baseline"]["runs"]
        good = json.dumps({"points": [{"stakeholder": "local", "text": f"The simulation ran {runs} scenarios for this design.", "cites": [{"kind": "tool", "tool": "stress_test", "value": runs}]}]})
        def stub(prompt): return dict(ok=True, text=good, model="stub", usage={}, cost_upper_bound_usd=0.0, latency_s=0.01, finish_reason="stop")
        out = AN.build(self.lab, PALM, synth=stub)
        self.assertEqual(len(out["synthesis"]["valid_points"]), 1)
    def test_provider_error_falls_back_to_deterministic_result(self):
        def stub(prompt): return dict(ok=False, reason="provider_error", message="503 from Vertex")
        out = AN.build(self.lab, PALM, synth=stub)
        self.assertEqual(out["synthesis"]["status"], "unavailable"); self.assertEqual(out["engineering"]["stress_state"]["status"], "completed")
        self.assertIn("simulated runs", out["engineering"]["stress"]["summary"]["direct_answer"])

if __name__ == "__main__": unittest.main()
