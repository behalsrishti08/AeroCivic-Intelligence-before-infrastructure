"""The LangGraph investigator can SELECT and EXECUTE the obstacles_near tool (scripted model; no network, no spend). Runs on whichever graph engine this process has (real LangGraph on your Mac, shim here) and reports it."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import agent as A, planner as P, engine as E, synthesis as SY
LAB = L.Lab()
def scripted(steps):
    seen = []
    def llm(prompt): seen.append(prompt); return (json.dumps(steps[min(len(seen) - 1, len(steps) - 1)]), 0.0)
    return llm, seen
class Obstacles(unittest.TestCase):
    def test_prompt_offers_the_tool_and_agent_executes_it(self):
        llm, seen = scripted([dict(tool="obstacles_near", args=dict(lat=28.10376, lon=-81.88522, radius_m=3000), rationale="check known obstacles"), dict(tool="finish", args=dict(reason="done"))])
        planner = P.LLMPlanner(llm); inv = A.Investigator(LAB.ctx, planner, max_steps=4, max_llm_calls=4, run_id="t-obstacles")
        r = inv.run("What known obstacles are near the SunTrax point?", "Palm Beach")
        self.assertIn("obstacles_near", seen[0]); self.assertIn("vintage reported", seen[0])
        f = [x for x in r["tool_findings"] if x["tool"] == "obstacles_near"]; self.assertEqual(len(f), 1); self.assertEqual(f[0]["result"]["count"], 5); self.assertIn("09/27/26", f[0]["result"]["vintage"]["data_currency"])
        self.assertTrue(any(e["tool"] == "obstacles_near" and not e["error"] and not e["llm_call"] for e in inv.trace.events)); self.assertTrue(any(e["node"] == "plan" and e["llm_call"] for e in inv.trace.events)); self.assertIn("engine", E.info())
    def test_synthesis_can_cite_the_obstacle_tool_value_and_rejects_a_made_up_one(self):
        llm, _ = scripted([dict(tool="obstacles_near", args=dict(lat=28.10376, lon=-81.88522, radius_m=3000), rationale="x"), dict(tool="finish", args=dict(reason="d"))])
        r = A.Investigator(LAB.ctx, P.LLMPlanner(llm), max_steps=3, max_llm_calls=3, run_id="t2").run("obstacles near SunTrax", "Palm Beach"); fm = SY.findings_map(r["tool_findings"])
        self.assertTrue(SY._tool_cite_ok(dict(tool="obstacles_near", value=5), fm)); self.assertFalse(SY._tool_cite_ok(dict(tool="obstacles_near", value=999), fm))
    def test_bad_arguments_are_refused_and_run_continues(self):
        llm, _ = scripted([dict(tool="obstacles_near", args=dict(lat=999, lon=0), rationale="bad"), dict(tool="finish", args=dict(reason="stop"))])
        inv = A.Investigator(LAB.ctx, P.LLMPlanner(llm), max_steps=4, max_llm_calls=4, run_id="t3"); r = inv.run("obstacles", "Palm Beach")
        self.assertTrue(any(e["tool"] == "obstacles_near" and e["error"] for e in inv.trace.events)); self.assertEqual([x for x in r["tool_findings"] if x["tool"] == "obstacles_near"], [])
if __name__ == "__main__": unittest.main()
