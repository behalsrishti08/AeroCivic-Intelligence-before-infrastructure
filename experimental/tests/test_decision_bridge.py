"""The decision bridge closes every weakness the 2026-11-30 audit found in direct use of the decision package. Checkpoint A: provenance and evidence gates."""
import copy, json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import decision_bridge as B, provenance as PV
from lab.decision import engineering as ENG
GB = "fdot_landuse_guidebook"; MAN = json.loads((ROOT / "experimental/corpus" / GB / "manifest.json").read_text())
PG5 = B._page(GB, 5)
# TEST FIXTURE ONLY: the passage is real (PDF page 5), the criterion value is NOT a real rule from this document. It exists to prove the gate can pass when everything matches.
FIX = dict(id="fixture", doc_id=GB, document_version=MAN["version"], text_sha256=MAN["text_sha256"], pdf_page=5, printed_page=PG5["printed_page"],
           passage="the guidebook's applicability is limited to piloted AAM aircraft operations and does not address autonomous flight", criterion=dict(kind="dimension_factor", value=1.5),
           units="multiple_of_aircraft_dimension", applicability="test fixture", reviewed_by="test", reviewed_on="2026-11-30")
def mod(**kw): r = copy.deepcopy(FIX); r.update(kw); return [r]

class Provenance(unittest.TestCase):
    def test_five_classes_and_no_guessing(self):
        self.assertEqual(set(PV.INPUT_CLASS), {"observed", "estimated", "synthetic", "user_assumption", "unknown"})
        self.assertEqual(PV.tag(3, "observed")["input_class"], "observed")
        with self.assertRaises(ValueError): PV.tag(3, "verified")
    def test_regulatory_metadata_is_separate(self):
        self.assertFalse(set(PV.REG_REF_FIELDS) & set(PV.INPUT_CLASS))

class RuleGate(unittest.TestCase):
    def test_positive_control_passes_only_when_everything_matches(self):
        self.assertEqual(B.rule_gate("fixture", [FIX])["status"], "reviewed", B.rule_gate("fixture", [FIX])["reasons"])
    def test_registry_ships_empty(self):
        self.assertEqual(json.loads((ROOT / "experimental/lab/reviewed_rules.json").read_text())["rules"], [])
    def test_doc_id_and_page_alone_do_not_validate(self):   # amendment 5
        g = B.rule_gate("fixture", [dict(id="fixture", doc_id=GB, pdf_page=5)]); self.assertEqual(g["status"], "unknown"); self.assertIn("missing fields", g["reasons"][0])
    def test_each_mismatch_returns_unknown(self):
        for bad, frag in ((dict(document_version="September 2023"), "version"), (dict(text_sha256="0" * 64), "fingerprint"), (dict(printed_page="9"), "printed page"),
                          (dict(passage="vertiports must be 500 feet from any school"), "passage"), (dict(units="feet"), "units"), (dict(criterion=dict(kind="dimension_factor", value=-1)), "criterion"),
                          (dict(pdf_page=999), "PDF page"), (dict(doc_id="not_a_doc"), "corpus"), (dict(applicability=""), "missing")):
            g = B.rule_gate("fixture", mod(**bad)); self.assertEqual(g["status"], "unknown", bad); self.assertTrue(any(frag in x for x in g["reasons"]), (bad, g["reasons"]))

class Geometry(unittest.TestCase):
    def test_invented_rule_source_is_unknown(self):   # audit weakness: the package accepts any rule_source string
        self.assertEqual(ENG.compatibility(15, 30, 30, 1.5, "made up").status, "meets_screen")          # the weakness, demonstrated
        g = B.geometry_screen(15, 30, 30, "made up"); self.assertEqual(g["status"], "unknown"); self.assertFalse(g["approval"])
    def test_reviewed_rule_screens_with_provenance(self):
        ok = B.geometry_screen(15, 30, 30, "fixture", [FIX]); gap = B.geometry_screen(15, 20, 30, "fixture", [FIX])
        self.assertEqual((ok["status"], gap["status"]), ("meets_screen", "gap")); self.assertIn("printed page", ok["source"]); self.assertIn("not an approval", ok["detail"])
        self.assertEqual(ok["inputs"]["width_m"]["input_class"], "user_assumption")

class EvidenceValidity(unittest.TestCase):
    def test_presence_is_not_validity(self):   # audit weakness: a reference string counted as evidence
        self.assertEqual(ENG.readiness(ENG.evidence_gaps({k: "see FDOT guidebook" for k in ENG.PLANNING_FIELDS})), "preliminary_review_only")   # the weakness, demonstrated
        v = B.evidence_validity({k: "see FDOT guidebook" for k in ENG.PLANNING_FIELDS}); self.assertTrue(all(x["status"] == "unknown" for x in v.values()))
        self.assertEqual(B.readiness(v), "insufficient_evidence")
        self.assertEqual(B.evidence_validity({"land_use": dict(doc_id="pbc_article4", page=999, issue="land-use")})["land_use"]["status"], "unknown")
    def test_reviewed_link_with_anchor_is_supported_and_a_missing_anchor_is_not(self):
        ref = {"land_use": dict(doc_id="pbc_article4", page=133, issue="land-use")}
        self.assertEqual(B.evidence_validity(ref, page_text=lambda d, p: "... Heliport or Vertiport ...")["land_use"]["status"], "supported")
        self.assertEqual(B.evidence_validity(ref, page_text=lambda d, p: "page text changed")["land_use"]["status"], "unknown")
        self.assertEqual(B.evidence_validity({"land_use": dict(doc_id="pbc_article4", page=133, issue="noise")})["land_use"]["status"], "unknown")
if __name__ == "__main__": unittest.main()
