"""FAA-recorded obstacles on the map: bounded query, the record's own fields, provenance, and 'nothing shown is not clearance'."""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import dof as DOF, tools as T
LAB = L.Lab(); WEB = ROOT / "experimental" / "web"
class Obstacles(unittest.TestCase):
    def test_bounds_and_unknown_fields_rejected(self):
        for bad in (dict(lat=28, lon=-81.9, radius_m=99999), dict(lat=28, lon=-81.9, limit=0), dict(lat=28, lon=-81.9, limit=10 ** 6), dict(lat=28, lon=-81.9, extra=1), dict(lat=500, lon=0), []):
            with self.assertRaises(Exception, msg=str(bad)) as cm: LAB.obstacles(bad)
            self.assertEqual(type(cm.exception).__name__, "ToolError")   # rejected by validation, not by a crash
    def test_not_loaded_says_nothing_about_clearance(self):
        old = DOF.DOF_DIR
        with tempfile.TemporaryDirectory() as d:
            DOF.DOF_DIR = Path(d); DOF._QC.clear()
            try: r = LAB.obstacles(dict(lat=28.04, lon=-81.95))
            finally: DOF.DOF_DIR = old; DOF._QC.clear()
        self.assertEqual(r["status"], "not_loaded"); self.assertEqual(r["records"], []); self.assertIn("Nothing here means anything about clearance", r["message"])
    def test_records_carry_the_files_own_fields_and_provenance(self):
        if DOF.latest_file() is None: self.skipTest("no DOF file")
        r = LAB.obstacles(dict(lat=28.04, lon=-81.95, radius_m=3000, limit=3)); self.assertEqual(r["status"], "ok"); self.assertLessEqual(len(r["records"]), 3); self.assertEqual(r["shown"], len(r["records"]))
        self.assertEqual(r["truncated"], r["count"] > r["shown"]); self.assertTrue(r["file_sha256"]); self.assertIn("data_currency", r["vintage"]); self.assertIn("not a Part 77 evaluation", r["caveat"])
        for x in r["records"]:
            for k in ("oas", "number", "lat", "lon", "agl_ft", "status", "distance_m", "vertical_accuracy", "horizontal_accuracy"): self.assertIn(k, x)
            self.assertLessEqual(x["distance_m"], 3000); self.assertIn(x["status"], ("verified", "unverified"))
        self.assertEqual([x["distance_m"] for x in r["records"]], sorted(x["distance_m"] for x in r["records"]))
        self.assertNotIn("clearance_ok", json.dumps(r)); self.assertNotIn("approved", json.dumps(r).lower().replace("not an approval", ""))
    def test_ui_never_draws_a_clearance_surface(self):
        js = (WEB / "obstacles_ui.js").read_text(); wb = (WEB / "workbench.js").read_text()
        self.assertIn("/api/lab/obstacles", js); self.assertIn("not clearance", js); self.assertIn("setObstacles", wb)
        seg = wb[wb.index("setObstacles(recs"):wb.index("highlight(key)")]; self.assertNotIn("surface", seg.replace("clearance surface", "")); self.assertIn("agl_ft", seg)
if __name__ == "__main__": unittest.main()
