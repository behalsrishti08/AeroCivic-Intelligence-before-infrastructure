"""Offline tests of the four-condition harness with scripted fake models (no real model; no results are claimed)."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import eval_v3 as E, tools as T
LAB = L.Lab(); QS = E.load_questions(); Q = {q["id"]: q for q in QS}
def words(q): return " ".join(LAB.state.page[("pbc_article4", 135)].split()).split()
def ans(**k): return json.dumps({**dict(answer="", abstain=False, jurisdiction="Palm Beach", citations=[]), **k})
class Harness(unittest.TestCase):
    def test_gold_is_machine_verified(self): self.assertEqual(E.check_gold(LAB.ctx, QS), [])
    def test_same_questions_and_counts(self):
        self.assertEqual(len({q["id"] for q in QS}), len(QS)); self.assertEqual(len(E.plan(QS, 2)), len(QS) * 4 * 2); self.assertEqual(E.plan(QS), E.plan(QS))
        self.assertLessEqual(E.worst_case_calls(QS), 160)
    def test_toolsets_restricted_and_nested(self):
        self.assertTrue(set(E.TOOLSETS["A3_agentic_rag"]) < set(E.TOOLSETS["A4_full_aerocivic"])); self.assertTrue(all(n in T.TOOLS for v in E.TOOLSETS.values() for n in v))
    def test_a3_cannot_call_a4_tools(self):
        seen = []
        def llm(p):
            seen.append(p); return (json.dumps(dict(tool="energy_estimate", args={})) if "Now give the final answer" not in p else ans(abstain=True)), 0.0
        r = E.run_condition(LAB.ctx, "A3_agentic_rag", Q["E04"], llm); self.assertEqual(r["findings"], [])
    def test_perfect_quote_answer_scores(self):
        w = words(0); i = " ".join(w).find("A facility designed to accommodate helicopter"); quote = " ".join(" ".join(w)[i:].split()[:14])
        good = ans(answer="A facility designed to accommodate helicopter operations or other vertical take-off and landing rotorcraft.", citations=[dict(kind="page", doc_id="pbc_article4", page=135, quote=quote)])
        r = E.run_condition(LAB.ctx, "A2_conventional_rag", Q["E01"], lambda p: (good, 0.001)); s = E.score(LAB.ctx, Q["E01"], r)
        self.assertTrue(s["factual_correct"]); self.assertEqual(s["citation_exists_rate"], 1.0); self.assertEqual(s["quote_accuracy_rate"], 1.0); self.assertTrue(s["support_proxy"]); self.assertEqual(s["evidence_coverage"], 1.0); self.assertTrue(s["jurisdiction_accurate"]); self.assertEqual(r["model_calls"], 1)
    def test_fabricated_citation_and_wrong_jurisdiction_detected(self):
        bad = ans(answer="Setback is 50 feet.", jurisdiction="Palm Beach", citations=[dict(kind="page", doc_id="pbc_article4", page=135, quote="this sentence is not on the page")])
        s = E.score(LAB.ctx, Q["E09"], dict(cond="A1_gemini_alone", parsed=json.loads(bad), findings=[], latency_ms=1, cost_usd=0, model_calls=1))
        self.assertFalse(s["appropriate_abstention"]); self.assertEqual(s["citation_exists_rate"], 1.0); self.assertEqual(s["quote_accuracy_rate"], 0.0); self.assertFalse(s["jurisdiction_accurate"]); self.assertTrue(s["fabricated_citation_on_unanswerable"])
    def test_abstention_and_false_abstention(self):
        ab = json.loads(ans(abstain=True)); mk = lambda: dict(cond="A1_gemini_alone", parsed=ab, findings=[], latency_ms=1, cost_usd=0, model_calls=1)
        self.assertTrue(E.score(LAB.ctx, Q["E12"], mk())["appropriate_abstention"]); s = E.score(LAB.ctx, Q["E04"], mk()); self.assertTrue(s["false_abstention"]); self.assertFalse(s["factual_correct"])
    def test_unparseable_is_failure_not_crash(self):
        s = E.score(LAB.ctx, Q["E04"], dict(cond="A1_gemini_alone", parsed=None, findings=[], latency_ms=1, cost_usd=0, model_calls=1)); self.assertFalse(s["parseable"]); self.assertFalse(s["factual_correct"])
    def test_full_run_with_scripted_model_and_cost_accounting(self):
        out = E.run_all(LAB.ctx, QS[:3], lambda p: (ans(abstain=True), 0.002)); self.assertEqual(len(out["rows"]), 12); self.assertEqual(set(out["summary"]), set(E.CONDS))
        self.assertAlmostEqual(sum(v["total_cost_usd"] for v in out["summary"].values()), 0.002 * sum(r["model_calls"] for r in out["rows"]), places=6)
    def test_dependencies_tool(self):
        d = T.run_tool(LAB.ctx, "stakeholder_dependencies", dict(jurisdiction="Palm Beach", pads=2)); self.assertEqual(d["kind"], "rule_table_not_findings"); self.assertIn("tensions", d)
    def test_no_fact_card_leakage_and_shared_pool(self):
        self.assertNotIn("search_facts", {n for v in E.TOOLSETS.values() for n in v})
        cards = json.loads((E.EXP / "data/kb/fact_cards.json").read_text())["cards"]
        for q in QS:
            for p in (E.prompt_a1(q), E.prompt_a2(LAB.ctx, q)[0], E.prompt_agent(q, E.TOOLSETS["A4_full_aerocivic"], [], False)):
                for c in cards: self.assertNotIn(c["text"][:60], p)
        for q in QS: self.assertNotIn("Retrieved", E.prompt_a1(q)); self.assertNotIn("doc_id\": \"", E.prompt_a1(q))
        p, pages = E.prompt_a2(LAB.ctx, Q["E07"]); self.assertIn("faa_eb105a", {x["doc_id"] for x in pages})
        self.assertEqual(E.prompt_a2(LAB.ctx, Q["E01"])[1], E.prompt_a2(LAB.ctx, Q["E01"])[1])
    def test_gold_pages_are_primary(self):
        for q in QS:
            for e in q["gold"].get("evidence", []): self.assertIn(e[0], ("pbc_article4", "fdot_business_plan", "fdot_landuse_guidebook", "faa_eb105a", "nasa_vertiport_considerations"))
    def test_three_citation_layers_are_separate(self):
        w = " ".join(LAB.state.page[("fdot_business_plan", 12)].split()); real = "At least 1 megawatt power supply"
        a = dict(answer="1,223 kW", abstain=False, jurisdiction="Florida", citations=[dict(kind="page", doc_id="fdot_business_plan", page=12, quote="invented words that are not there at all"), dict(kind="page", doc_id="fdot_business_plan", page=99, quote="x")])
        s = E.score(LAB.ctx, Q["E04"], dict(cond="A2_conventional_rag", parsed=a, findings=[], latency_ms=1, cost_usd=0, model_calls=1))
        self.assertEqual(s["citation_exists_rate"], 0.5); self.assertEqual(s["quote_accuracy_rate"], 0.0); self.assertFalse(s["support_proxy"]); self.assertTrue(s["factual_correct"]); self.assertEqual(s["semantic_entailment"], "not_checked")
    def test_substituting_federal_for_missing_local_is_flagged(self):
        a = dict(answer="Pads need 100 ft spacing.", abstain=False, jurisdiction="Lakeland", citations=[dict(kind="page", doc_id="faa_eb105a", page=4, quote="voluntary only")])
        s = E.score(LAB.ctx, Q["E09"], dict(cond="A2_conventional_rag", parsed=a, findings=[], latency_ms=1, cost_usd=0, model_calls=1)); self.assertFalse(s["appropriate_abstention"])
        self.assertTrue(s["substituted_official_for_local"])
    def test_pilot_and_expansion_gold_and_leakage(self):
        X = E.load_questions(E.EXP / "data/eval/questions_v3_expansion.json"); self.assertEqual(E.check_gold(LAB.ctx, X), []); self.assertEqual(len(QS) + len(X), 30)
        for q in QS + X:
            for grp in q["gold"].get("facts_any", []):
                if q["id"] != "E26": self.assertFalse(any(E._norm(v) in E._norm(q["q"]) for v in grp), q["id"])
        self.assertEqual({q["id"] for q in X if q.get("requires_tool")}, {"E26", "E27"}); self.assertEqual(len([1 for i in E.plan(X) if i[0] == "E26"]), 1)
    def test_geo_gold_matches_independent_recomputation(self):
        import math; g = Q_X("E26")["geo"]; f = E.EXP / "cache/dof/12-FL.dat"
        if not f.exists(): self.skipTest("no DOF file")
        R = 6371008.8; rows = []
        for i, l in enumerate(open(f, encoding="latin-1")):
            if i < 4 or l[2:3] != "-": continue
            la = int(l[35:37]) + int(l[38:40]) / 60 + float(l[41:46]) / 3600; lo = -(int(l[48:51]) + int(l[52:54]) / 60 + float(l[55:60]) / 3600); p = math.pi / 180
            h = math.sin((la - g["lat"]) * p / 2) ** 2 + math.cos(g["lat"] * p) * math.cos(la * p) * math.sin((lo - g["lon"]) * p / 2) ** 2
            if 2 * R * math.asin(math.sqrt(h)) <= g["radius_m"]: rows.append((int(l[83:88]), l[10]))
        self.assertEqual((len(rows), max(r[0] for r in rows), sum(r[1] == "O" for r in rows)), (g["count"], g["tallest_agl_ft"], g["verified_count"]))
def Q_X(i): return next(q for q in E.load_questions(E.EXP / "data/eval/questions_v3_expansion.json") if q["id"] == i)
if __name__ == "__main__": unittest.main()
