import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
import server
from experimental.lab import tools as T, planner as P, agent as A, engine as E, inventory, trace as TR
STATE = server.State(ROOT, ROOT / "aerocivic/data/bundle.json")
INV = dict(features=inventory.reference_markers(STATE.bundle))
def S(q, j="Palm Beach", k=5): return dict(tool="search_pages", args=dict(jurisdiction=j, query=q, k=k), rationale="search")
def FIN(r="done"): return dict(tool="finish", args=dict(reason=r), rationale="stop")
def run(script, **kw):
    ctx = T.Ctx(STATE, INV); inv = A.Investigator(ctx, P.MockPlanner(script), **kw); return inv, inv.run("heliport vertiport definition", "Palm Beach")

class Flow(unittest.TestCase):
    def test_happy_path(self):
        inv, r = run([S("heliport vertiport definition"), FIN()]); self.assertEqual(r["status"], "evidence_found"); self.assertEqual(r["stop_reason"], "planner_finished")
        self.assertIn(135, [e["page"] for e in r["evidence_pages"]]); self.assertEqual(r["llm_calls"], 0); self.assertEqual(r["cost_usd_settled"], 0)
    def test_gap_when_no_documents(self):
        inv, r = run([S("vertiport definition", j="Lakeland"), FIN()]); self.assertEqual(r["status"], "evidence_gap"); self.assertEqual(r["evidence_pages"], []); self.assertEqual(r["gaps"][0]["code"], "no_documents_captured")
    def test_conditional_retrieval_after_empty_search(self):
        inv, r = run([S("zzzqqq"), dict(tool="topic_terms", args=dict(topic="definitions"), rationale="widen"), S("definition heliport vertiport"), FIN()])
        self.assertEqual(r["status"], "evidence_found"); self.assertEqual([g["code"] for g in r["gaps"]], ["no_matching_pages"])
        self.assertEqual([e["tool"] for e in inv.trace.events if e["node"] == "act"], ["search_pages", "topic_terms", "search_pages"])
    def test_unknown_tool_invalid_then_abstain(self):
        inv, r = run([dict(tool="delete_everything", args={}, rationale="x"), "not json"]); self.assertEqual(r["status"], "planner_invalid"); self.assertEqual(r["stop_reason"], "planner_invalid")
        self.assertEqual(sum(1 for e in inv.trace.events if e["error"] and "invalid_decision" in e["error"]), 2)
    def test_step_budget_enforced(self):
        inv, r = run([S("heliport")] * 20, max_steps=3); self.assertEqual(r["steps_used"], 3); self.assertEqual(r["stop_reason"], "step_budget_exhausted")
    def test_bad_args_rejected_not_crash(self):
        # genuinely invalid arguments (k out of range, missing query) are still rejected. Before bug e6/e8 an UNKNOWN JURISDICTION was also rejected here;
        # that is missing document coverage, not invalid arguments, and is now tested separately below.
        for bad in (dict(jurisdiction="Palm Beach", query="heliport", k=99), dict(jurisdiction="Palm Beach"), dict(jurisdiction="x" * 200, query="heliport")):
            inv, r = run([dict(tool="search_pages", args=bad, rationale="x"), FIN()]); obs = [e for e in inv.trace.events if e["node"] == "act"]
            self.assertIn("rejected_args", obs[0]["error"]); self.assertEqual(r["evidence_pages"], [])
    def test_unknown_jurisdiction_is_a_coverage_gap_not_rejected_args(self):
        inv, r = run([dict(tool="search_pages", args=dict(jurisdiction="Atlantis", query="heliport"), rationale="x"), FIN()]); obs = [e for e in inv.trace.events if e["node"] == "act"]
        self.assertIsNone(obs[0]["error"]); self.assertEqual(r["evidence_pages"], []); self.assertEqual([g["code"] for g in r["gaps"]], ["jurisdiction_not_covered"])
    def test_heuristic_planner_does_not_retry_an_uncovered_jurisdiction(self):
        ctx = T.Ctx(STATE, INV); inv = A.Investigator(ctx, P.HeuristicPlanner()); r = inv.run("What setback applies to a heliport?", "Atlantis")
        acts = [e["tool"] for e in inv.trace.events if e["node"] == "act"]
        self.assertEqual(acts.count("search_pages"), 1, acts); self.assertFalse(any(e["error"] for e in inv.trace.events if e["node"] == "act"))
        self.assertEqual([g["code"] for g in r["gaps"]], ["jurisdiction_not_covered"]); self.assertEqual(r["stop_reason"], "planner_finished")
    def test_heuristic_planner_never_repeats_rejected_search_args(self):
        p = P.HeuristicPlanner(); view = dict(question="heliport rules", jurisdiction="Palm Beach", step=2, max_steps=8, gaps=[], context={},
            observations=[dict(tool="search_pages", args=dict(jurisdiction="Palm Beach", query="x"), error="rejected_args: k must be an integer 1..8")])
        self.assertEqual(p(view)["tool"], "finish")
    def test_oversized_and_control_chars_rejected(self):
        for q in ("x" * 400, "a\x00b"):
            inv, r = run([S(q), FIN()]); self.assertTrue(any(e["error"] for e in inv.trace.events if e["node"] == "act"))
    def test_read_page_and_xrefs(self):
        inv, r = run([dict(tool="read_page", args=dict(doc_id="pbc_article4", page=135), rationale="r"), dict(tool="list_xrefs", args=dict(doc_id="pbc_article4", page=135), rationale="x"), FIN()])
        self.assertTrue(any(g["code"] == "unresolved_cross_reference" for g in r["gaps"])); self.assertEqual(inv.trace.events[1]["tool"], "read_page")
    def test_coverage_gap_for_uncaptured(self):
        m = json.loads((ROOT / "experimental/data/coverage.json").read_text()); ctx = T.Ctx(STATE, INV, matrix=m)
        a = A.Investigator(ctx, P.MockPlanner([dict(tool="check_coverage", args=dict(jurisdiction="Orlando", topic="Noise"), rationale="c"), FIN()])); r = a.run("noise rules", "Orlando")
        self.assertEqual(r["gaps"][0]["code"], "coverage_not_captured"); self.assertEqual(r["status"], "evidence_gap")
    def test_nearest_facilities_geometry_only(self):
        inv, r = run([dict(tool="nearest_facilities", args=dict(lat=28.11, lon=-81.83, k=2), rationale="g"), FIN()]); o = [e for e in inv.trace.events if e["node"] == "act"][0]; self.assertIsNone(o["error"])
        res = T.run_tool(T.Ctx(STATE, INV), "nearest_facilities", dict(lat=28.11, lon=-81.83)); self.assertIn("not a standard", res["measurement"]); self.assertEqual(res["results"][0]["ident"], "67FA")
    def test_verify_quote_real_vs_fake(self):
        ctx = T.Ctx(STATE, INV); page = STATE.page[("pbc_article4", 135)]; words = " ".join(page.split()[40:50])
        ok = T.run_tool(ctx, "verify_quote", dict(doc_id="pbc_article4", page=135, quote=words)); bad = T.run_tool(ctx, "verify_quote", dict(doc_id="pbc_article4", page=135, quote="vertiports are always permitted everywhere"))
        self.assertEqual(ok["status"], "valid"); self.assertEqual(bad["status"], "rejected"); self.assertIn("not_checked", ok["note"])

class LLMPlannerTests(unittest.TestCase):
    def fake(self, outs):
        it = iter(outs); self.prompts = []
        def llm(p): self.prompts.append(p); return next(it), 0.002
        return llm
    def test_model_driven_selection_and_accounting(self):
        llm = self.fake([json.dumps(S("heliport vertiport definition")), json.dumps(FIN("enough"))]); ctx = T.Ctx(STATE, INV); a = A.Investigator(ctx, P.LLMPlanner(llm)); r = a.run("def", "Palm Beach")
        self.assertEqual(r["llm_calls"], 2); self.assertAlmostEqual(r["cost_usd_settled"], 0.004, places=6); self.assertTrue(all(e["llm_call"] for e in a.trace.events if e["node"] == "plan"))
        self.assertEqual(r["status"], "evidence_found")
    def test_prompt_forbids_determinations_and_lists_only_allowlisted_tools(self):
        llm = self.fake([json.dumps(FIN())]); A.Investigator(T.Ctx(STATE, INV), P.LLMPlanner(llm)).run("q", "Palm Beach"); p = self.prompts[0]
        self.assertIn("never decide whether any site", p); [self.assertIn(t, p) for t in T.TOOLS]
    def test_extra_keys_and_garbage_rejected(self):
        for bad in ('{"tool":"finish","args":{},"rationale":"x","exec":"rm -rf"}', "I think we should search", '{"tool":"bash","args":{}}'):
            with self.assertRaises(P.PlannerError): P.parse_decision(bad)
    def test_llm_budget_stops_loop(self):
        llm = self.fake([json.dumps(S("heliport"))] * 10); a = A.Investigator(T.Ctx(STATE, INV), P.LLMPlanner(llm), max_llm_calls=3, max_steps=9); r = a.run("q", "Palm Beach")
        self.assertEqual(r["stop_reason"], "llm_budget_exhausted"); self.assertEqual(r["llm_calls"], 3)
    def test_llm_exception_is_recorded_not_fatal(self):
        def boom(p): raise RuntimeError("provider down")
        r = A.Investigator(T.Ctx(STATE, INV), P.LLMPlanner(boom)).run("q", "Palm Beach"); self.assertEqual(r["status"], "planner_invalid")

class Integrity(unittest.TestCase):
    def test_trace_seq_hashes_and_no_fake_llm(self):
        inv, r = run([S("heliport"), FIN()]); ev = inv.trace.events; self.assertEqual([e["seq"] for e in ev], list(range(1, len(ev) + 1)))
        self.assertFalse(any(e["llm_call"] for e in ev)); act = [e for e in ev if e["node"] == "act"][0]; self.assertEqual(act["input_sha256"], TR.h(dict(jurisdiction="Palm Beach", query="heliport", k=5)))
        self.assertEqual(len(inv.trace.jsonl().strip().splitlines()), len(ev)); self.assertEqual(r["trace_events"], len(ev))
    def test_result_makes_no_determination(self):
        inv, r = run([S("heliport"), FIN()]); blob = json.dumps(r).lower()
        for bad in ("approved site", "suitable site", "complies with", "is permitted"): self.assertNotIn(bad, blob)
        self.assertIn("no suitability", r["determination"]); self.assertEqual(r["extraction"], "not_run"); self.assertFalse(r["human_reviewed"])
    def test_engine_reported(self): inv, r = run([FIN()]); self.assertIn(r["engine"], ("langgraph", "local-shim"))
    def test_deterministic_rerun_same_hashes(self):
        h = lambda: [(e["node"], e["input_sha256"], e["output_sha256"]) for e in run([S("heliport"), FIN()])[0].trace.events if e["node"] == "act"]; self.assertEqual(h(), h())
    def test_baseline_rule_planner(self):
        a = A.Investigator(T.Ctx(STATE, INV), P.RulePlanner()); r = a.run("heliport vertiport definition", "Palm Beach"); self.assertEqual(r["status"], "evidence_found"); self.assertEqual(r["steps_used"], 1)
if __name__ == "__main__": unittest.main()
