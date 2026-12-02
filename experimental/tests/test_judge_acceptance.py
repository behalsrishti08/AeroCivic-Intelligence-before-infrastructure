"""Judge-style acceptance: unscripted questions and follow-ups from four professional perspectives, run offline through the one-flow answer (no model). Checks workflow properties
(right documents reached, honest gaps, calculations tied to the scenario, next actions that name who to ask), not wording. Failures here mean the answer would be generic or wrong for that role."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import answer as AN
LAB = L.Lab(); SCN = dict(pads=4, charging_units=8, terminal=True)
def ask(q, **kw): return AN.build(LAB, dict(question=q, assumptions=kw.pop("assumptions", SCN), **kw))
docs = lambda r, k="evidence_pages": {e["doc_id"] for e in r["investigation"][k]}
sect = lambda r, n: next(s["items"] for s in r["passport"]["sections"] if s["name"] == n)
class Judges(unittest.TestCase):
    def common(self, r):
        self.assertTrue(r["determination"].startswith("none")); self.assertFalse(r["human_reviewed"]); self.assertEqual(r["synthesis"]["status"], "disabled"); self.assertEqual(len(r["passport"]["sections"]), 8); self.assertEqual(r["passport"]["sections"][-1]["name"], "Source versions used"); self.assertTrue(r["passport"]["not_an_approval"]); self.assertRegex(r["passport"]["generated_at"], r"^\d{4}-\d\d-\d\dT"); self.assertEqual(len(r["passport"]["scenario_id"]), 12); self.assertTrue(sect(r, "External verification required"))
    def test_faa(self):
        r = ask("What does EB 105A say about touchdown and liftoff area dimensions?", jurisdiction="Palm Beach"); self.common(r); self.assertIn("faa_eb105a", docs(r, "official_pages"))
        r = ask("Does an FAA notice have to be filed before construction of a heliport, and which form?", jurisdiction="Palm Beach"); self.common(r); self.assertEqual(r["status"], "evidence_found")
        self.assertTrue(any("FAA" in (a.get("action") or "") or "federal aviation authority" in (a.get("suggested_categories") or []) for a in r["decision"]["coordination"]["next_actions"]))
        r = ask("How does Part 77 airspace review apply to a 4-pad vertiport?", jurisdiction="Lakeland"); self.assertIn("lakeland_ch14_aviation", docs(r))
    def test_fdot(self):
        r = ask("What is FDOT's planning baseline for vertiport charging power?", jurisdiction="Palm Beach"); self.common(r); self.assertTrue(docs(r, "official_pages") & {"fdot_business_plan", "fdot_landuse_guidebook"})
        self.assertEqual(r["engineering"]["energy"]["fdot_planning_baseline"]["exceeds"], True); self.assertTrue(any("FDOT planning figure" in i["text"] or "kW" in i["text"] for i in sect(r, "Calculated findings")))
        r = ask("Which state agency reviews site approval for a vertiport in Florida?", jurisdiction="Orlando"); self.assertEqual(r["status"], "evidence_gap"); self.assertTrue(docs(r, "official_pages")); self.assertTrue(sect(r, "Missing evidence"))
    def test_suntrax_researchers(self):
        r = ask("Are there FAA-recorded obstacles near SunTrax?"); self.common(r); self.assertEqual(r["status"], "evidence_gap"); self.assertIn("obstacles_near", r["investigation"]["tools_run"]); self.assertTrue(any("No LOCAL code" in i["text"] for i in sect(r, "Missing evidence")))
        r = ask("What should researchers measure before relying on a charging estimate at SunTrax?"); self.assertIn("energy_estimate", r["investigation"]["tools_run"]); self.assertTrue(any("daily energy" in i["text"] for i in sect(r, "Missing evidence"))); self.assertTrue(r["decision"]["coordination"]["next_actions"])
    def test_local_government_and_industry(self):
        r = ask("What zoning approval is needed for a heliport accessory to a public park?", jurisdiction="Palm Beach"); self.common(r); self.assertIn(("pbc_article4", 135), [(e["doc_id"], e["page"]) for e in r["investigation"]["evidence_pages"]])
        r = ask("Can a vertiport go in Orlando?", jurisdiction="Orlando"); self.assertEqual(r["status"], "evidence_gap"); self.assertEqual(r["investigation"]["evidence_pages"], [])
        r = ask("How much grid power would 8 chargers need and who do I ask?", jurisdiction="Palm Beach"); self.assertEqual(r["engineering"]["energy"]["peak"]["total_peak_kw"], 2800.0); self.assertTrue(any("utility" in (i.get("who") or "").lower() for i in sect(r, "Stakeholder dependencies")))
        r = ask("What fire safety rules cover lithium battery charging at a vertiport?", jurisdiction="Palm Beach"); self.assertTrue(any("ire" in (i.get("who") or "") for i in sect(r, "Stakeholder dependencies")))
    def test_followup_changes_propagate(self):
        a = ask("How much grid power would the charging need?", jurisdiction="Palm Beach", before=dict(pads=2, charging_units=4, terminal=True))
        b = ask("How much grid power would the charging need?", jurisdiction="Palm Beach", assumptions=dict(pads=4, charging_units=2, terminal=True), before=dict(pads=4, charging_units=8, terminal=True))
        self.assertEqual((a["engineering"]["energy"]["peak"]["total_peak_kw"], b["engineering"]["energy"]["peak"]["total_peak_kw"]), (2800.0, 700.0))
        self.assertIn("power-charging", {f["issue_id"] for f in a["decision"]["impact"]["findings"]}); self.assertIn("power-charging", {f["issue_id"] for f in b["decision"]["impact"]["findings"]})
        self.assertNotEqual(a["passport"]["markdown"], b["passport"]["markdown"])
    def test_unfamiliar_questions_are_handled_without_invention(self):
        for q in ("Who pays for noise mitigation near homes?", "What about drones over the lake?", "zzzz qqqq", "Is a heliport legal here?"):
            r = ask(q, jurisdiction="Palm Beach"); self.common(r); self.assertIn(r["status"], ("evidence_found", "evidence_gap"))
            for i in sect(r, "Regulatory evidence"): self.assertIn(i["basis"], ("retrieved", "model_synthesized"))
if __name__ == "__main__": unittest.main()
