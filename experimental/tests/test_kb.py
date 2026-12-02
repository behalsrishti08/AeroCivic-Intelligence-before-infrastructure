import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import kb as K
class KB(unittest.TestCase):
    def test_projects_have_provenance_and_explicit_gaps(self):
        for e in K.projects()["entries"]:
            self.assertTrue(e["sources"], e["id"]); self.assertIsInstance(e["missing"], list); self.assertTrue(e["missing"], e["id"] + " must list what is missing")
            for s in e["sources"]: self.assertTrue(s["url"].startswith("https://") and s["title"] and "date" in s and isinstance(s["primary"], bool))
            self.assertEqual(e["lessons_documented"], [] if not e["lessons_documented"] else e["lessons_documented"])
    def test_no_inferred_causes_language(self):
        blob = json.dumps(K.projects()).lower()
        for bad in ("because of", "failed due to", "was rejected because", "caused by"): self.assertNotIn(bad, blob)
    def test_aircraft_values_sourced_or_explicitly_missing(self):
        for a in K.aircraft()["aircraft"]:
            self.assertTrue(a["missing_reason"], a["id"])
            for k, v in a["fields"].items():
                if v is not None: self.assertTrue(v["source"].startswith("https://") and "primary" in v, f"{a['id']}.{k}")
        ids = {a["id"]: a for a in K.aircraft()["aircraft"]}; self.assertEqual(ids["wisk"]["fields"], {})
        self.assertIn("350 kw", ids["beta"]["fields"]["charger_continuous_power_kw"]["note"].lower()); self.assertEqual(ids["beta"]["fields"]["charger_continuous_power_kw"]["resolution"].split(";")[0], "spec_table_320kw")
        self.assertTrue(all(v is None or v["primary"] or "ainonline" in v["source"] for a in K.aircraft()["aircraft"] for v in a["fields"].values()))
    def test_inventory_complete_and_honest(self):
        need = {"publisher", "url", "method", "licence_reuse", "coverage", "limitations", "verification_status", "missing", "stakeholders", "user_problem"}
        for d in K.datasets()["datasets"]:
            self.assertTrue(need <= set(d), d["id"])
            if d["verification_status"] == "not_researched": self.assertTrue(d["missing"])
        by = {d["id"]: d for d in K.datasets()["datasets"]}; self.assertEqual(by["polk_zoning_flu"]["verification_status"], "not_found")
        self.assertIn("not a utility rate", by["eia_retail"]["limitations"]); self.assertIn("secondary", by["fl_hb1093"]["verification_status"])
    def test_planning_questions_are_marked_unverified_against_pdf(self):
        q = K.planning_questions(); self.assertEqual(q["status"], "paraphrased_unverified_against_pdf"); self.assertGreaterEqual(len(q["questions"]), 18)
    def test_nasa_not_ingested_until_reuse_reviewed(self):
        n = K.load("nasa_vertiport_considerations"); self.assertEqual(n["individual_considerations_ingested"], 0); self.assertIn("NOT reviewed", n["reuse"])
    def test_comparables_deterministic(self):
        a = K.comparable_projects("Lakeland"); self.assertEqual(a, K.comparable_projects("Lakeland")); self.assertTrue(all("Florida" in p["location"] for p in a[:3]))
if __name__ == "__main__": unittest.main()
