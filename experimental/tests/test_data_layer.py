import json, subprocess, sys, tempfile, unittest, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
from experimental.lab import inventory, provenance as PV, geometry as G, graphbuild, coverage
import xref_index as X
FX = ROOT / "experimental/tests/fixtures/ntad_fixture.geojson"
BUNDLE = json.loads((ROOT / "aerocivic/data/bundle.json").read_text())
PS = [json.loads(l) for l in (ROOT / "results/passages.jsonl").read_text().splitlines() if l.strip()]

class Prov(unittest.TestCase):
    def feat(self, st, **kw):
        pr = dict(name="x", feature_status=st, display_label=PV.LABELS[st], source=dict(id="s", dataset_version="v", retrieved_on="2026-11-27", licence="l", sha256="h"))
        pr.update(kw); return dict(type="Feature", geometry=dict(type="Point", coordinates=[-81, 28]), properties=pr)
    def test_valid_verified(self): self.assertEqual(PV.validate_feature(self.feat("verified_geographic")), [])
    def test_missing_source_field(self):
        f = self.feat("verified_geographic"); del f["properties"]["source"]["licence"]; self.assertTrue(any("licence" in m for m in PV.validate_feature(f)))
    def test_wrong_label_rejected(self): self.assertTrue(PV.validate_feature(self.feat("verified_geographic", display_label="Approved site")))
    def test_conceptual_needs_flag_and_label(self):
        f = self.feat("conceptual"); self.assertTrue(PV.validate_feature(f)); f["properties"]["is_real_site"] = False; self.assertEqual(PV.validate_feature(f), [])
        self.assertIn("Not a real, proposed or approved site", f["properties"]["display_label"])
    def test_derived_needs_method(self): self.assertTrue(PV.validate_feature(self.feat("derived_measurement")))
    def test_bad_coordinates(self):
        f = self.feat("verified_geographic"); f["geometry"]["coordinates"] = [-81, 128]; self.assertTrue(PV.validate_feature(f))
    def test_unknown_status(self): self.assertTrue(PV.validate_feature(dict(properties=dict(feature_status="approved"), geometry={})))

class Inv(unittest.TestCase):
    def test_fixture_refused_without_flag(self):
        with self.assertRaises(ValueError): inventory.build(FX)
    def test_fixture_builds_filtered_stamped(self):
        inv = inventory.build(FX, allow_fixture=True); self.assertTrue(inv["fixture"]); self.assertEqual(inv["florida_features"], 3)
        self.assertEqual({f["properties"]["facility_kind"] for f in inv["features"]}, {"airport", "heliport", "seaplane_base"})
        self.assertIn("NOT real", inv["notice"]); self.assertEqual(PV.validate_collection(inv), [])
    def test_missing_meta_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.geojson"; shutil.copy(FX, p)
            with self.assertRaises(ValueError): inventory.build(p, allow_fixture=True)
    def test_hash_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.geojson"; shutil.copy(FX, p); m = json.loads(FX.with_suffix(".meta.json").read_text()); m["sha256"] = "0" * 64; p.with_suffix(".meta.json").write_text(json.dumps(m))
            with self.assertRaises(ValueError): inventory.build(p, allow_fixture=True)
    def test_reference_markers_valid_and_not_verified(self):
        ms = inventory.reference_markers(BUNDLE); self.assertEqual(len(ms), 4)
        for f in ms: self.assertEqual(f["properties"]["feature_status"], "reference_marker"); self.assertEqual(PV.validate_feature(f), [])
        sun = next(f for f in ms if f["properties"]["ident"] == "67FA"); x, y = sun["geometry"]["coordinates"]; self.assertAlmostEqual(y, 28.1112, places=3); self.assertAlmostEqual(x, -81.8311, places=3)
    def test_committed_inventory_never_fixture(self):
        p = ROOT / "experimental/data/geo/inventory.geojson"
        if p.exists(): self.assertFalse(json.loads(p.read_text())["fixture"])

class Geo(unittest.TestCase):
    def test_haversine_known(self): self.assertAlmostEqual(G.haversine_km(25.7617, -80.1918, 28.5383, -81.3792), 328, delta=6)
    def test_nearest_sorted_and_labelled(self):
        inv = inventory.build(FX, allow_fixture=True); r = G.nearest(28.1, -81.9, inv["features"], k=3); self.assertEqual(r[0]["ident"], "TST1"); self.assertEqual(r, sorted(r, key=lambda x: x["distance_km"]))
    def test_jurisdiction_hint_is_not_boundary(self):
        r = G.nearest_jurisdiction(26.7, -80.05, [dict(name="Palm Beach", lat=26.71, lon=-80.05)]); self.assertEqual(r["jurisdiction"], "Palm Beach"); self.assertIn("NOT a boundary", r["method"])
    def test_far_point_has_no_jurisdiction(self): self.assertIsNone(G.nearest_jurisdiction(40, -100, [dict(name="Palm Beach", lat=26.71, lon=-80.05)])["jurisdiction"])

class GraphCov(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.g = graphbuild.build(BUNDLE, PS, X.build_index(PS)); cls.m = coverage.build(BUNDLE)
    def test_graph_consistent(self): v = graphbuild.validate(self.g); self.assertTrue(v["ok"], v); self.assertGreater(v["edges"], v["nodes"])
    def test_no_ai_edges(self): self.assertIn("no AI-derived edges", self.g["derived"]); self.assertEqual({e["kind"] for e in self.g["edges"]} - {"has_document", "references_uncaptured", "contains", "cross_references", "retrieved_for_topic"}, set())
    def test_page_nodes_carry_source_hash(self):
        pages = [n for n in self.g["nodes"] if n["kind"] == "page"]; self.assertEqual(len(pages), len(PS)); self.assertTrue(all(len(n["sha256"]) == 64 for n in pages))
    def test_planned_docs_marked_not_ingested(self): self.assertTrue(all(n["status"] == "not_ingested" for n in self.g["nodes"] if n["kind"] == "document" and n["id"] != "d:pbc_article4"))
    def test_uncaptured_jurisdictions(self):
        for j in ("Orlando", "Lakeland"): self.assertTrue(all(c["state"] == "not_captured" for c in self.m["cells"][j].values()))
    def test_matrix_states_and_caveat(self):
        for j, row in self.m["cells"].items():
            for t, c in row.items():
                self.assertIn(c["state"], self.m["states"])
                if c["state"] != "not_captured": self.assertIn("Not a measure", c["caveat"])
    def test_definitions_structurally_valid_matches_saved_run(self): self.assertEqual(self.m["cells"]["Palm Beach"]["Definitions"]["state"], "captured_ai_structurally_valid")
    def test_no_compliance_words(self):
        blob = json.dumps(self.m).lower() + json.dumps(self.g).lower()
        for bad in ("approved site", "suitable site", "complies with", "ready for"): self.assertNotIn(bad, blob)

class Frozen(unittest.TestCase):
    def test_frozen_hashes_unchanged(self):
        r = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(r.stdout.count(": OK"), 6)
if __name__ == "__main__": unittest.main()
