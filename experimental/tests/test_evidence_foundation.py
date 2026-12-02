"""Real-evidence regression: ingested primary documents, DOF parsing, NASA considerations, FDOT energy table. Skips cleanly where a private input file is absent."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
EXP = ROOT / "experimental"
import lab_server as L
from lab import dof as DOF, tools as T, energy as EN
LAB = L.Lab(); S = LAB.state
have = lambda d: (d, 1) in S.page
class Corpus(unittest.TestCase):
    def test_primary_documents_and_page_counts(self):
        for d, n in (("faa_eb105a", 67), ("fdot_landuse_guidebook", 39), ("fdot_business_plan", 25), ("nasa_vertiport_considerations", 26)):
            if not have(d): self.skipTest("not ingested"); 
            self.assertEqual(sum(1 for k in S.page if k[0] == d), n)
    def test_official_scope_never_makes_a_locality_look_covered(self):
        if not have("faa_eb105a"): self.skipTest("not ingested")
        self.assertNotIn("faa_eb105a", S.juris.get("Palm Beach", {}).get("documents", [])); self.assertIn("faa_eb105a", S.juris["__official__"]["documents"])
        self.assertNotIn("Polk County", S.juris); self.assertNotIn("Orlando", S.juris)
    def test_pdf_and_printed_pages_kept_separately(self):
        f = EXP / "corpus/faa_eb105a/pages.jsonl"
        if not f.exists(): self.skipTest("not ingested")
        r = [json.loads(l) for l in f.read_text().splitlines()]; self.assertEqual(r[4]["page"], 5); self.assertEqual(r[4]["printed_page"], "5"); self.assertEqual(r[4]["labels"], "heuristic")
    def test_eb105a_is_voluntary_guidance(self):
        if not have("faa_eb105a"): self.skipTest("not ingested")
        self.assertIn("voluntary only", " ".join(S.page[("faa_eb105a", 4)].split()))
    def test_lakeland_chapter14_is_airport_ordinance_not_land_use_code(self):
        if not have("lakeland_ch14_aviation"): self.skipTest("not ingested")
        t = " ".join(S.page[k] for k in S.page if k[0] == "lakeland_ch14_aviation").lower()
        for w in ("vertiport", "heliport", "landing pad", "helipad"): self.assertNotIn(w, t)
class Energy(unittest.TestCase):
    def test_fdot_table_primary_page(self):
        if not have("fdot_business_plan"): self.skipTest("not ingested")
        t = " ".join(S.page[("fdot_business_plan", 12)].split()); self.assertIn("Total Peak Power 1,223 kw", t); self.assertIn("eVTOL Chargers (2 Simultaneous) 700 kw", t)
        self.assertEqual(sum(EN.FDOT_REFERENCE.values()) + 700, 1223); self.assertEqual(sum(EN.FDOT_REFERENCE.values()), 523)
class Dof(unittest.TestCase):
    F = EXP / "cache/dof/12-FL.dat"
    def test_all_real_records_parse(self):
        if not self.F.exists(): self.skipTest("no DOF file")
        n = bad = 0
        for i, ln in enumerate(open(self.F, encoding="latin-1")):
            if i < 4 or ln[2:3] != "-": continue
            r = DOF.parse_line(ln); n += 1; bad += r is None
            if r: self.assertTrue(24 <= r["lat"] <= 31.1 and -87.7 <= r["lon"] <= -79.9 and r["state"] == "FL")
        self.assertEqual(bad, 0); self.assertGreater(n, 40000)
    def test_tool_reports_vintage_and_caveat(self):
        if not self.F.exists(): self.skipTest("no DOF file")
        r = T.run_tool(LAB.ctx, "obstacles_near", dict(lat=28.10376, lon=-81.88522, radius_m=3000)); self.assertIn("09/27/26", r["vintage"]["data_currency"]); self.assertIn("not a clearance", r["caveat"])
class Nasa(unittest.TestCase):
    def test_18_groupings_and_over_450_items(self):
        k = json.loads((EXP / "data/kb/nasa_considerations.json").read_text()); self.assertEqual(len(k["categories"]), 18); self.assertGreaterEqual(k["ocr_item_total"], 450); self.assertIn("NOT regulations", k["status"])
class Layers(unittest.TestCase):
    def test_energy_layers_are_separated(self):
        l = EN.fdot_reference()["layers"]; self.assertEqual((l["charging_demand_kw"], l["other_loads_kw"], l["illustrative_facility_demand_kw"]), (700.0, 523.0, 1223.0)); self.assertIsNone(l["utility_capacity_kw"])
if __name__ == "__main__": unittest.main()
