"""Adversarial semantic tests: citations that are VALID (quotation really on the page, numbers really present) but whose point can still mislead.
OFFLINE. Cases are synthetic model outputs. The heuristics in lab/semantic.py raise REVIEW FLAGS; they do not verify meaning. Tests named KNOWN_GAP document what is NOT caught,
so nobody reads an unflagged point as verified."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import semantic as SM, answer as AN
import lab_server as L
LAB = L.Lab(); ST = LAB.state
def pt(text, quote=None, tool=None, stakeholder="local"):
    cites = []
    if quote is not None: cites.append(dict(kind="page", doc_id="pbc_article4", page=135, quote=quote))
    if tool is not None: cites.append(dict(kind="tool", tool=tool, value=2800.0))
    return dict(stakeholder=stakeholder, text=text, cites=cites)
META = dict(pbc_article4=dict(scope="local", version=None, jurisdiction="Palm Beach"), faa_eb105a=dict(scope="federal", version="EB 105A, Dec 27, 2024"), lakeland_ch14_aviation=dict(scope="local", version=None), fdot_landuse_guidebook=dict(scope="state", version="September 2024"))
def kinds(p, findings=None): return sorted(f["flag"] for f in SM.flags(p, findings or {}, doc_meta=META))
def pt_doc(text, quote, doc, page=1): return dict(stakeholder="x", text=text, cites=[dict(kind="page", doc_id=doc, page=page, quote=quote)])

class Caught(unittest.TestCase):
    def test_modal_escalation_may_to_must(self):
        p = pt("Heliports must be located 50 feet from the property line.", "a heliport may be located 50 feet from a property line")
        self.assertIn("modal_escalation", kinds(p))
    def test_modal_not_flagged_when_quote_is_mandatory(self):
        p = pt("The text says a heliport shall be 50 feet from the property line.", "a heliport shall be located 50 feet from a property line")
        self.assertNotIn("modal_escalation", kinds(p))
    def test_wrong_units_feet_vs_meters(self):
        p = pt("The setback is 50 meters from the property line.", "setback of 50 feet from the property line")
        self.assertIn("unit_mismatch", kinds(p))
    def test_wrong_units_kw_vs_mw_in_tool_result(self):
        p = pt("Estimated peak demand is about 2800 MW.", tool="energy_plan")
        self.assertIn("unit_mismatch", kinds(p, {"energy_plan": "total peak 2800 kW"}))
    def test_correct_unit_not_flagged(self):
        self.assertEqual(kinds(pt("The figure is 50 feet.", "setback of 50 feet from the property line")), [])
    def test_correct_number_wrong_entity(self):
        p = pt("A heliport landing area needs 100 feet to the property line.", "a vertiport charger enclosure is 100 feet from the residential building")
        self.assertIn("possible_wrong_entity", kinds(p))
    def test_unsupported_recommendation_from_quote_only(self):
        p = pt("We recommend installing eight chargers.", "a charger may be provided at each pad")
        self.assertIn("unsupported_recommendation", kinds(p))
    def test_recommendation_with_calculation_cited_not_flagged_as_unsupported(self):
        self.assertNotIn("unsupported_recommendation", kinds(pt("Consider that the estimate suggests we recommend checking utility capacity.", tool="energy_plan")))
    def test_misleading_exemption_reading(self):
        p = pt("Existing heliports are exempt from the 50 feet setback.", "a heliport shall be 50 feet from the property line")
        self.assertIn("interpretation_not_in_quote", kinds(p))

class ThroughValidatePoints(unittest.TestCase):
    """The quotation and numbers are real, so the structural and numeric checks PASS; only the semantic layer flags."""
    def test_valid_citation_wrong_unit_is_kept_but_flagged(self):
        w = " ".join(ST.page[("pbc_article4", 135)].split()).split(); k = next(n for n in range(len(w) - 1) if w[n] == "50" and w[n + 1].startswith("feet")); q = " ".join(w[max(0, k - 4):k + 6])
        p = pt("The setback is 50 meters.", q)
        r = AN.validate_points([p], LAB.ctx, {}, dict(assumptions={}, question="q"))
        self.assertEqual(len(r["valid_points"]), 1, r["dropped"])
        self.assertIn("unit_mismatch", [f["flag"] for f in r["valid_points"][0]["review_flags"]])
        self.assertEqual(r["semantic_entailment"], "not_checked"); self.assertFalse(r["human_reviewed"]); self.assertTrue(r["semantic_flagged"])


class MoreCaught(unittest.TestCase):
    """The six gaps listed after the first review. Heuristic flags again, not proof."""
    def test_negation_reversal_text_negative(self): self.assertIn("negation_mismatch", kinds(pt("A 50 feet setback is not described for heliports.", "a heliport shall be 50 feet from the property line")))
    def test_negation_reversal_quote_negative(self): self.assertIn("negation_mismatch", kinds(pt("A heliport must be 50 feet from the property line.", "a heliport shall not be located within 50 feet of the property line")))
    def test_disclaimer_negation_not_flagged(self): self.assertNotIn("negation_mismatch", kinds(pt("The figure is 50 feet; this is not a determination.", "a heliport shall be 50 feet from the property line")))
    def test_wrong_year(self): self.assertIn("year_not_in_source", kinds(pt("The 2019 edition requires 50 feet.", "the 2023 edition requires 50 feet")))
    def test_right_year_not_flagged(self): self.assertNotIn("year_not_in_source", kinds(pt("The 2023 edition requires 50 feet.", "the 2023 edition requires 50 feet")))
    def test_year_from_recorded_version_is_accepted(self): self.assertNotIn("year_not_in_source", kinds(pt_doc("EB 105A of 2024 covers vertiports.", "vertiport design guidance", "faa_eb105a")))
    def test_final_vs_draft(self): self.assertIn("edition_status_mismatch", kinds(pt("The final circular sets 50 feet.", "the draft circular proposes 50 feet")))
    def test_scope_federal_claim_from_local_doc(self): self.assertIn("scope_mismatch", kinds(pt_doc("The FAA requires a 50 feet setback.", "a heliport shall be 50 feet from the property line", "pbc_article4")))
    def test_local_claim_from_federal_doc(self): self.assertIn("scope_mismatch", kinds(pt_doc("The county requires a 50 feet setback.", "vertiport design should provide 50 feet", "faa_eb105a")))
    def test_wrong_county(self): self.assertIn("jurisdiction_mismatch", kinds(pt_doc("Polk County sets a 50 feet setback for heliports.", "a heliport shall be 50 feet from the property line", "pbc_article4")))
    def test_matching_scope_not_flagged(self): self.assertNotIn("scope_mismatch", kinds(pt_doc("The Palm Beach code lists a 50 feet setback.", "a heliport shall be 50 feet from the property line", "pbc_article4")))
    def test_conditional_presented_as_unconditional(self): self.assertIn("dropped_condition", kinds(pt("Heliports must be 50 feet from the property line.", "where the site abuts a residential district a heliport shall be 50 feet from the property line")))
    def test_obligation_misattributed(self): self.assertIn("obligation_attribution", kinds(pt("The applicant must provide a 50 feet setback.", "a heliport shall be located 50 feet from the property line")))
    def test_obligation_with_named_party_not_flagged(self): self.assertNotIn("obligation_attribution", kinds(pt("The applicant must provide a 50 feet setback.", "the applicant shall locate a heliport 50 feet from the property line")))
    def test_recommendation_as_determination(self): self.assertIn("determination_like", kinds(pt("A 50 feet setback is allowed under the code.", "a heliport should be 50 feet from the property line")))
    def test_guidance_stated_as_requirement(self): self.assertIn("modal_escalation", kinds(pt_doc("The FAA requires 50 feet.", "vertiport design should provide 50 feet", "faa_eb105a")))

class KnownGaps(unittest.TestCase):
    """Documented NOT caught. If one of these starts failing because the heuristic improved, move it up."""
    def test_KNOWN_GAP_wrong_entity_without_entity_keywords(self):
        self.assertEqual(kinds(pt("The 50 feet applies to the north boundary.", "the 50 feet applies to the south boundary")), [])
    def test_KNOWN_GAP_paraphrase_that_reverses_scope(self):
        self.assertEqual([k for k in kinds(pt("Only vertiports must keep 50 feet.", "all heliports and vertiports must keep 50 feet")) if k not in ("obligation_attribution",)], [])
    def test_KNOWN_GAP_double_negation_and_scope_of_negation(self):
        self.assertEqual(kinds(pt("It is not true that a heliport may avoid 50 feet.", "a heliport may be 50 feet from a property line, and not less")), [])
    def test_KNOWN_GAP_correct_year_wrong_document(self):
        self.assertEqual(kinds(pt("The 2023 edition requires 50 feet.", "the 2023 edition requires 50 feet", )), [])   # year matches the quote; whether the quote is the right edition of the right document is not checked
    def test_KNOWN_GAP_implicit_actor_by_pronoun(self):
        self.assertEqual([k for k in kinds(pt("They must keep 50 feet.", "a heliport shall be 50 feet from the property line")) if k == "obligation_attribution"], [])

if __name__ == "__main__": unittest.main()
