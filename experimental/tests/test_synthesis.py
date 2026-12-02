"""Synthesis validator + official_sources tool + (offline) comparison harness. No model is called; the llm is a test double."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import stakeholders as SH, synthesis as SY
LAB = L.Lab(); T = L.T
B = SH.build(LAB.ctx, "Palm Beach", None, "pad", None)
def a_real_quote():
    for r in B["matrix"]:
        for e in r["captured_evidence"]:
            txt = " ".join(LAB.state.page[(e["doc_id"], e["page"])].split()); w = txt.split()
            if len(w) > 30: return e["doc_id"], e["page"], " ".join(w[10:18])
class Syn(unittest.TestCase):
    def test_prompt_is_bounded_and_forbids_determinations(self):
        p = SY.prompt(B, LAB.ctx); self.assertLess(len(p), 12500); self.assertIn("never say whether any site", p)
    def test_valid_and_invalid_points(self):
        d, pg, q = a_real_quote()
        good = dict(stakeholder="local", text="Retrieved local pages mention heliport provisions; the cited targets are not captured.", cites=[dict(kind="page", doc_id=d, page=pg, quote=q)])
        src = dict(stakeholder="faa", text="FAA lists a Part 77 notice form that a planner should read.", cites=[dict(kind="source", id="faa-7460")])
        bad = [dict(stakeholder="faa", text="This site is approved under FAA rules.", cites=[dict(kind="source", id="faa-7460")]),
               dict(stakeholder="fdot", text="Statute says something useful here.", cites=[dict(kind="source", id="made-up")]),
               dict(stakeholder="local", text="A claim with a fabricated quotation here.", cites=[dict(kind="page", doc_id=d, page=pg, quote="this exact sentence is not on the page at all")]),
               dict(stakeholder="local", text="A claim with no cites at all, written plainly.", cites=[]), dict(stakeholder="nobody", text="Wrong stakeholder label used.", cites=[dict(kind="source", id="faa-7460")]),
               dict(stakeholder="suntrax", text="FDOT is in partnership with the project.", cites=[dict(kind="source", id="suntrax-fdot")])]
        r = SY.validate([good, src] + bad, LAB.ctx); self.assertEqual(len(r["valid_points"]), 2); self.assertEqual(len(r["dropped"]), 6); self.assertEqual(r["semantic_entailment"], "not_checked")
    def test_synthesize_uses_injected_llm_and_reports_cost(self):
        calls = []
        def llm(prompt): calls.append(prompt); return json.dumps(dict(points=[dict(stakeholder="faa", text="Form 7460-1 is the Part 77 notice form.", cites=[dict(kind="source", id="faa-7460")])])), 0.0123
        r = SY.synthesize(B, LAB.ctx, llm); self.assertEqual(len(calls), 1); self.assertEqual(r["cost_usd"], 0.0123); self.assertEqual(len(r["valid_points"]), 1)
    def test_garbage_output_is_contained(self):
        r = SY.synthesize(B, LAB.ctx, lambda p: ("I think the site is great", 0.001)); self.assertEqual(r["valid_points"], []); self.assertTrue(r["dropped"])
    def test_official_sources_tool(self):
        r = T.run_tool(LAB.ctx, "official_sources", dict(stakeholder="faa", query="vertiport design notice")); self.assertTrue(r["results"]); self.assertFalse(r["ingested"])
        for x in r["results"]: self.assertEqual(x["stakeholder"], "faa")
        with self.assertRaises(T.ToolError): T.run_tool(LAB.ctx, "official_sources", dict(stakeholder="epa", query="x"))
if __name__ == "__main__": unittest.main()


class ToolCites(unittest.TestCase):
    """The model may cite a deterministic tool result, but only with a value that really appears in that result."""
    def test_tool_cite_must_match_real_output(self):
        from lab import synthesis as SY, tools as T
        import json
        out = T.run_tool(LAB.ctx, "energy_estimate", dict(chargers=8, charger_kw=350)); F = SY.findings_map([dict(tool="energy_estimate", result=out)])
        good = dict(stakeholder="local", text="Eight 350 kW chargers charging together are estimated at about 2,800 kW; the utility has not confirmed capacity.", cites=[dict(kind="tool", tool="energy_estimate", value=2800)])
        bad = dict(good, cites=[dict(kind="tool", tool="energy_estimate", value=2500)])
        ghost = dict(good, cites=[dict(kind="tool", tool="regulatory_status", value=1)])
        r = SY.validate([good, bad, ghost], LAB.ctx, F)
        self.assertEqual(len(r["valid_points"]), 1); self.assertEqual(len(r["dropped"]), 2)
        self.assertIn("tool", SY.prompt(B, LAB.ctx, findings=F)); self.assertIn("2800", SY.prompt(B, LAB.ctx, findings=F))
