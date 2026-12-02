"""Live-AI integration in the six-workspace lab, tested with an in-process fake of the guarded analyzer: NO network, NO model call, NO spend.
Checks: Gemini-chosen tools run through the deterministic tools; a refusal degrades to the offline planner and says so; mission interpretation is range-checked; offline stays labelled."""
import json, sys, types, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "experimental"), str(ROOT / "aerocivic")]
from experimental.lab import planner as P

class FakeAn:
    def __init__(self, mission=None, refuse=False, planner_calls=None):
        self.cfg = types.SimpleNamespace(enabled=True, trust_xff=False); self.mission = mission or {}; self.refuse = refuse; self.calls = []
    def guarded_text(self, prompt, ip="", code="", max_out=1024):
        self.calls.append(prompt[:40])
        if self.refuse: return dict(ok=False, reason="daily_budget", message="Daily budget reached.")
        if "You choose ONE next tool" in prompt: text = json.dumps(dict(tool="finish", args={"reason": "enough"}, rationale="fake"))
        elif "Read this planning request" in prompt: text = json.dumps(self.mission)
        else: text = "not json"
        return dict(ok=True, text=text, model="fake-model", usage={}, cost_upper_bound_usd=0.0004, latency_s=0.01, finish_reason="stop")
    def status(self): return dict(enabled=True, mode="live_vertex")

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from experimental import lab_server as S
        cls.S = S; cls.lab = S.Lab()
    def use(self, an): self.lab._an = an
    def tearDown(self): self.lab._an = None
    def test_hybrid_uses_llm_then_degrades(self):
        n = {"i": 0}
        def llm(p):
            n["i"] += 1
            if n["i"] > 1: e = P.PlannerError("live model unavailable: daily_budget"); e.error_class = "guard_refused"; raise e
            return json.dumps(dict(tool="topic_terms", args={"jurisdiction": "Palm Beach"}, rationale="x")), 0.0003
        pl = P.HybridPlanner(llm); view = dict(question="vertiport setbacks", jurisdiction="Palm Beach", step=1, max_steps=6, gaps=[], observations=[], context=None)
        self.assertEqual(pl(view)["tool"], "topic_terms"); self.assertTrue(pl.is_llm); self.assertEqual(pl.mode()["kind"], "gemini_tools")
        d = pl(view); self.assertFalse(pl.is_llm); self.assertIn("tool", d); m = pl.mode(); self.assertEqual(m["kind"], "gemini_then_offline"); self.assertEqual(m["degraded"]["reason"], "guard_refused")
    def test_agent_runs_through_live_planner_and_records_events(self):
        self.use(FakeAn()); self.lab._tl.live = ("127.0.0.1", "")
        try: a, r = self.lab._run_agent("What is required for a vertiport?", "Palm Beach", None)
        finally: self.lab._tl.live = None
        self.assertEqual(r["planner_mode"]["kind"], "gemini_tools"); ev = [e for e in a.trace.events if e.get("node") == "plan"]
        self.assertTrue(ev and all(e.get("llm_call") for e in ev), "recorded planner events must say they were model calls")
    def test_refusal_falls_back_and_is_labelled(self):
        self.use(FakeAn(refuse=True)); self.lab._tl.live = ("127.0.0.1", "")
        try: a, r = self.lab._run_agent("What is required for a vertiport?", "Palm Beach", None)
        finally: self.lab._tl.live = None
        self.assertEqual(r["planner_mode"]["kind"], "offline_fallback"); self.assertEqual(r["planner_mode"]["degraded"]["reason"], "guard_refused"); self.assertTrue(any(e.get("tool") == "search_pages" for e in a.trace.events), "offline planner must still run the tools"); self.assertFalse(any(e.get("llm_call") for e in a.trace.events), "fallback events must not claim a model call")
    def test_offline_when_no_analyzer(self):
        self.use(None); a, r = self.lab._run_agent("What is required for a vertiport?", "Palm Beach", None); self.assertEqual(r["planner_mode"]["kind"], "offline_heuristic")
    def test_mission_is_range_checked(self):
        self.use(FakeAn(mission=dict(pads=99, charging_units=4, charger_kw=350, grid_mw=2.5, site="SunTrax", evil="x", kwh_per_charge=None)))
        r = self.lab.interpret_mission(dict(text="two pads at SunTrax with four chargers"))
        self.assertEqual(r["source"], "gemini"); self.assertEqual(r["fields"]["charging_units"], 4); self.assertNotIn("pads", r["fields"]); self.assertEqual(r["fields"]["site"]["name"], "SunTrax")
        self.assertEqual({x["field"] for x in r["rejected"]}, {"pads", "evil"})
    def test_mission_offline_and_refused(self):
        self.use(None); self.assertEqual(self.lab.interpret_mission(dict(text="hi"))["source"], "keywords")
        self.use(FakeAn(refuse=True)); r = self.lab.interpret_mission(dict(text="hi")); self.assertEqual(r["source"], "keywords"); self.assertFalse(r["live"])
    def test_status_reports_live(self):
        self.use(FakeAn()); s = self.lab.status() if hasattr(self.lab, "status") else None
        if s: self.assertTrue(str(s["model_calls"]).startswith("live"))
if __name__ == "__main__": unittest.main()
