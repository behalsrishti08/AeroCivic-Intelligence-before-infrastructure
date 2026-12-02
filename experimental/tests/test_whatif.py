import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
import server
from experimental.lab import tools as T, whatif as W, inventory, provenance as PV, agent as A, planner as P
ST = server.State(ROOT, ROOT / "aerocivic/data/bundle.json"); INV = dict(features=inventory.reference_markers(ST.bundle)); M = json.loads((ROOT / "experimental/data/coverage.json").read_text())
CTX = T.Ctx(ST, INV, matrix=M)
class WI(unittest.TestCase):
    def test_compare_two_jurisdictions(self):
        r = W.run(CTX, 28.12, -81.83, ["Palm Beach", "Orlando"], ["Definitions", "Noise"]); self.assertEqual(len(r["comparison"]), 4)
        pb = [x for x in r["comparison"] if x["jurisdiction"] == "Palm Beach" and x["topic"] == "Definitions"][0]; orl = [x for x in r["comparison"] if x["jurisdiction"] == "Orlando"][0]
        self.assertEqual(pb["search_state"], "ok"); self.assertEqual(orl["coverage_state"], "not_captured"); self.assertEqual(orl["search_state"], "no_documents_captured"); self.assertEqual(orl["pages"], [])
    def test_marker_and_measurements_validate(self):
        r = W.run(CTX, 28.12, -81.83, ["Palm Beach"], ["Definitions"]); self.assertEqual(PV.validate_feature(r["marker"]), []); self.assertIn("Not a real, proposed or approved site", r["marker"]["properties"]["display_label"])
        for f in r["measurement_features"]: self.assertEqual(PV.validate_feature(f), [])
        self.assertEqual(r["measurements"][0]["ident"], "67FA"); self.assertLess(r["measurements"][0]["distance_km"], 1)
    def test_no_determination_fields_or_words(self):
        blob = json.dumps(W.run(CTX, 28.12, -81.83, ["Palm Beach"], ["Noise"])).lower()
        for bad in ("suitable", "approved site", "complies", "score", "rank", "allowed"): self.assertNotIn(bad, blob.replace("not a real, proposed or approved site", "").replace("no suitability, approval, compliance or ranking", ""))
    def test_bounds(self):
        for a in (("x", -81, ["Palm Beach"], ["Noise"]), (28, -81, [], ["Noise"]), (28, -81, ["Palm Beach"] * 4, ["Noise"]), (28, -81, ["Atlantis"], ["Noise"]), (28, -81, ["Palm Beach"], ["Noise"] * 5), (95, -81, ["Palm Beach"], ["Noise"])):
            with self.assertRaises(T.ToolError): W.run(CTX, *a)
class Heur(unittest.TestCase):
    def test_heuristic_widens_when_thin(self):
        a = A.Investigator(CTX, P.HeuristicPlanner()); r = a.run("zzzqqq", "Palm Beach"); tools = [e["tool"] for e in a.trace.events if e["node"] == "act"]
        self.assertEqual(tools[:3], ["search_pages", "topic_terms", "search_pages"]); self.assertEqual(r["status"], "evidence_found"); self.assertFalse(r["llm_calls"])
    def test_heuristic_gap_for_uncaptured(self):
        a = A.Investigator(CTX, P.HeuristicPlanner()); r = a.run("heliport definition", "Lakeland"); self.assertEqual(r["status"], "evidence_gap"); self.assertTrue({"no_documents_captured", "coverage_not_captured"} <= {g["code"] for g in r["gaps"]})
    def test_heuristic_inspects_xrefs_when_found(self):
        a = A.Investigator(CTX, P.HeuristicPlanner()); r = a.run("heliport vertiport definition", "Palm Beach"); self.assertIn("list_xrefs", [e["tool"] for e in a.trace.events if e["node"] == "act"])
if __name__ == "__main__": unittest.main()
