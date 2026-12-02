import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
import server, xref_index as X
from experimental.lab import frontier as FR, tools as T, agent as A, planner as P, inventory
ST = server.State(ROOT, ROOT / "aerocivic/data/bundle.json"); CTX = T.Ctx(ST, dict(features=inventory.reference_markers(ST.bundle)), matrix=json.loads((ROOT / "experimental/data/coverage.json").read_text())); XI = CTX.xidx()
class F(unittest.TestCase):
    def test_page_135_depends_on_state_statute(self):
        r = FR.for_pages(XI, [("pbc_article4", 135)]); targets = {x["target"]: x for x in r["read_next"]}
        self.assertIn("F.S. § 125.022(4)", targets); self.assertEqual(targets["F.S. § 125.022(4)"]["tier"], "Florida statute (state)"); self.assertEqual(targets["F.S. § 125.022(4)"]["availability"], "external_not_captured")
        self.assertIn("not a finding", r["meaning"]); self.assertIn("not claimed", r["completeness"])
    def test_only_unresolved_listed(self):
        for x in FR.corpus(XI, top=100)["capture_next"]: self.assertIn(x["availability"], FR.UNRES)
    def test_corpus_ranking_sorted_and_matches_index(self):
        c = FR.corpus(XI, top=200); d = [x["depends_pages"] for x in c["capture_next"]]; self.assertEqual(d, sorted(d, reverse=True))
        self.assertEqual(c["unresolved_targets"], len({(r["target"], r["kind"]) for r in XI["refs"] if r["availability"] in FR.UNRES}))
    def test_tool_validates_args(self):
        for bad in ([], [1], [dict(doc_id="pbc_article4", page=99999)], [dict(doc_id="x", page=1)] * 9):
            with self.assertRaises(T.ToolError): T.run_tool(CTX, "evidence_frontier", dict(pages=bad))
        self.assertTrue(T.run_tool(CTX, "evidence_frontier", dict(pages=[dict(doc_id="pbc_article4", page=135)]))["read_next"])
    def test_agent_result_includes_frontier_with_real_event(self):
        a = A.Investigator(CTX, P.HeuristicPlanner()); r = a.run("heliport vertiport definition", "Palm Beach"); self.assertTrue(r["frontier"]["read_next"]); self.assertTrue(any(e["tool"] == "evidence_frontier" for e in a.trace.events))
        g = A.Investigator(CTX, P.HeuristicPlanner()).run("heliport definition", "Lakeland"); self.assertIsNone(g["frontier"])
    def test_replay_determinism(self):
        a = A.Investigator(CTX, P.HeuristicPlanner()); a.run("heliport vertiport definition", "Palm Beach")
        ok = A.replay_check(CTX, P.HeuristicPlanner, "heliport vertiport definition", "Palm Beach", a.trace.events); self.assertTrue(ok["identical"], ok)
        bad = A.replay_check(CTX, P.HeuristicPlanner, "noise standards", "Palm Beach", a.trace.events); self.assertFalse(bad["identical"]); self.assertIsNotNone(bad["first_difference"])
    def test_no_requirement_claims(self):
        blob = json.dumps(FR.corpus(XI)).lower()
        for b in ("requires", "must comply", "is required"): self.assertNotIn(b, blob)
if __name__ == "__main__": unittest.main()
