import sys, unittest, pathlib
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "experimental"), str(R), str(R / "aam_baseline"), str(R / "aerocivic")]
import lab_server as L
from lab import diffbench as D
class T(unittest.TestCase):
    @classmethod
    def setUpClass(c): c.rep = D.run_all(L.Lab())
    def rows(s, part): return {(r["task"], r["arm"]): r for r in s.rep[part]["rows"]}
    def test_separation_and_gating(s):
        s.assertEqual(s.rep["model_arms"]["gemini_alone"], "pending_approval"); s.assertEqual(s.rep["human_review"]["status"], "pending")
        for part in ("controlled", "stress"): s.assertTrue(all(r["cost_usd"] == 0 and r["model_calls"] == 0 for r in s.rep[part]["rows"]))
        s.assertFalse({t["id"] for t in D.CONTROLLED} & {t["id"] for t in D.STRESS})
    def test_controlled_gives_same_correct_jurisdiction(s):
        for r in s.rep["controlled"]["rows"]: s.assertEqual(r["wrong_jurisdiction_pages"], 0, r["task"] + r["arm"])
    def test_stress_geo_safeguard_and_ablation(s):
        r = s.rows("stress"); s.assertGreater(r[("S1", "conventional_rag")]["wrong_jurisdiction_pages"], 0); s.assertGreater(r[("S1", "ablate_no_geo")]["wrong_jurisdiction_pages"], 0)
        s.assertEqual(r[("S1", "aerocivic_full")]["wrong_jurisdiction_pages"], 0); s.assertEqual(r[("S1", "aerocivic_full")]["jurisdiction_used"], "Polk County"); s.assertTrue(r[("S1", "aerocivic_full")]["evidence_gap_correct"])
    def test_dependency_ablation(s):
        r = s.rows("controlled"); s.assertEqual(r[("C2", "ablate_no_dependencies")]["conflicts_reported"], 0); s.assertGreater(r[("C2", "aerocivic_full")]["conflicts_reported"], 0)
        s.assertGreaterEqual(r[("C2", "aerocivic_full")]["documented_edges_reported"], r[("C2", "ablate_no_dependencies")]["documented_edges_reported"])
    def test_categories_cover_requirements(s):
        cats = {t["cat"] for t in D.CONTROLLED + D.STRESS}
        for c in ("municipal_missing_evidence", "unincorporated_missing_evidence", "infrastructure_expansion", "jurisdiction_mismatch", "unsupported_conclusion", "municipal_unlisted", "unincorporated_with_corpus"): s.assertIn(c, cats)
if __name__ == "__main__": unittest.main()
