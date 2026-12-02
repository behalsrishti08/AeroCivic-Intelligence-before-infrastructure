import sys, unittest, pathlib
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "experimental"), str(R), str(R / "aam_baseline"), str(R / "aerocivic")]
import lab_server as L
from lab import decision_impact as DI
class T(unittest.TestCase):
    @classmethod
    def setUpClass(c): c.lab = L.Lab()
    def test_palm_beach_change(s):
        r = s.lab.impact(dict(jurisdiction="Palm Beach", before=dict(pads=1, charging_units=2, terminal=False), after=dict(pads=3, charging_units=6, terminal=True)))["impact"]
        s.assertEqual({c["key"] for c in r["changed"]}, {"pads", "charging_units", "terminal"}); s.assertTrue(r["findings"])
        for f in r["findings"]: s.assertIn("requires human review", f["review_flags"]); s.assertIn(f["basis"], ("documented", "derived", "hypothesis")); s.assertTrue(f["why_it_matters"])
        s.assertTrue(all(a["assigned_to"] is None for a in r["action_register"])); s.assertFalse(r["human_reviewed"])
        for w in ("compliant", "suitable", "approved", "safe "): s.assertNotIn(w, DI.to_markdown(r).replace("No suitability, compliance, safety, feasibility or approval finding", "").lower().replace("not safe", ""))
    def test_no_change(s):
        r = s.lab.impact(dict(jurisdiction="Palm Beach", before=dict(pads=1), after=dict(pads=1)))["impact"]; s.assertEqual(r["changed"], []); s.assertEqual(r["findings"], [])
    def test_polk_gap_never_substitutes(s):
        r = s.lab.impact(dict(location=dict(lat=28.10376, lon=-81.88522), before=dict(pads=1), after=dict(pads=2)))["impact"]
        s.assertEqual(r["jurisdiction"], "Polk County"); s.assertEqual(r["reinvestigation"]["pads"]["status"], "evidence_gap"); s.assertEqual(r["reinvestigation"]["pads"]["pages"], [])
        s.assertTrue(any("no local-code pages" in fl for f in r["findings"] for fl in f["review_flags"]))
    def test_exports_and_determinism(s):
        p = dict(jurisdiction="Palm Beach", before=dict(pads=1), after=dict(pads=2)); a = s.lab.impact(p); b = s.lab.impact(p)
        s.assertEqual(a["impact"]["sha256"], b["impact"]["sha256"]); s.assertIn("Decision Impact Brief", a["html"]); s.assertIn("origin", a["csv"])
    def test_bad_body(s):
        with s.assertRaises(Exception): s.lab.impact(dict(evil=1))

class Reg(unittest.TestCase):
    def test_current_vs_draft_separated_no_provision_claims(self):
        lab = L.Lab(); r = lab.regulatory(dict(jurisdiction="Palm Beach"))["regulatory"]
        self.assertEqual(r["current_vs_draft"][0]["draft_status"], "draft"); self.assertEqual(r["current_vs_draft"][0]["current_status"], "current")
        f = next(x for x in r["findings"] if x["issue_id"] == "design-criteria"); self.assertEqual(f["evidence"]["draft"]["status"], "draft (not a requirement)")
        self.assertTrue(f["investigate"] and f["next_actions"] and f["unresolved_dependencies"]); self.assertIn("ONLY upon final publication", f["what_changed"]); self.assertIn("draft guidance is not a requirement", f["human_review"])
        self.assertFalse(r["human_reviewed"]); self.assertTrue(any("unverified" in u for u in f["unresolved_dependencies"]))
    def test_unlisted_jurisdiction_searches_nothing(self):
        r = L.Lab().regulatory(dict(location=dict(lat=28.10376, lon=-81.88522)))["regulatory"]; f = next(x for x in r["findings"] if x["issue_id"] == "design-criteria")
        self.assertEqual(f["evidence"]["local_pages_mentioning_faa_guidance"], []); self.assertIn("no local-code pages captured", f["evidence"]["local_state"])
if __name__ == "__main__": unittest.main()
