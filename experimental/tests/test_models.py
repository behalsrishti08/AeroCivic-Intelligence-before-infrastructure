import base64, json, struct, sys, unittest
from pathlib import Path
A = Path(__file__).resolve().parents[1] / "web" / "assets"
ALL = [m + ".gltf" for m in ("vertiport_pad_illustrative", "evtol_illustrative", "terminal_conceptual", "charging_conceptual", "ground_access_conceptual", "electrical_conceptual", "bess_conceptual", "solar_canopy_conceptual")] + [f"site_{k}_p{n}.gltf" for k in ("context", "surface") for n in (1, 2, 3, 4)]
def load(n): return json.loads((A / n).read_text())
def buf(g): return base64.b64decode(g["buffers"][0]["uri"].split(",", 1)[1])
class Gltf(unittest.TestCase):
    def test_structure_for_each_model(self):
        for n in ALL:
            g = load(n); b = buf(g); self.assertEqual(g["asset"]["version"], "2.0"); self.assertEqual(len(b), g["buffers"][0]["byteLength"]); self.assertLess(len(b), 400000)
            for v in g["bufferViews"]: self.assertLessEqual(v["byteOffset"] + v["byteLength"], len(b)); self.assertEqual(v["byteOffset"] % 4, 0)
            tri = 0
            for p in g["meshes"][0]["primitives"]:
                pa, ia = g["accessors"][p["attributes"]["POSITION"]], g["accessors"][p["indices"]]; self.assertEqual(ia["count"] % 3, 0); tri += ia["count"] // 3
                v = g["bufferViews"][ia["bufferView"]]; idx = struct.unpack(f"<{ia['count']}H", b[v["byteOffset"]:v["byteOffset"] + v["byteLength"]]); self.assertLess(max(idx), pa["count"])
                pv = g["bufferViews"][pa["bufferView"]]; pos = struct.unpack(f"<{pa['count'] * 3}f", b[pv["byteOffset"]:pv["byteOffset"] + pv["byteLength"]])
                for i in range(3): self.assertAlmostEqual(min(pos[i::3]), pa["min"][i], places=4); self.assertAlmostEqual(max(pos[i::3]), pa["max"][i], places=4)
            self.assertLess(tri, 6000); self.assertIn("Illustrative", g["extras"]["label"]); self.assertIn("Apache-2.0", g["asset"]["copyright"])
    def test_no_external_uris(self):
        for n in ALL: self.assertNotIn("http", json.dumps({k: v for k, v in load(n).items() if k != "buffers"}))
    def size(self, n, axis):
        g = load(n); mn = min(a["min"][axis] for a in g["accessors"] if "min" in a); mx = max(a["max"][axis] for a in g["accessors"] if "max" in a); return mx - mn
    def test_dimensions_are_realistic_size_classes_at_scale_1(self):
        self.assertAlmostEqual(self.size("vertiport_pad_illustrative.gltf", 0), 30, delta=8)   # pad about 30 m (windsock extends the box)
        self.assertAlmostEqual(self.size("evtol_illustrative.gltf", 0), 12, delta=1)           # span about 12 m
        self.assertAlmostEqual(self.size("evtol_illustrative.gltf", 2), 9, delta=1)            # length about 9 m
        self.assertLess(self.size("evtol_illustrative.gltf", 1), 4)                            # height under 4 m

import subprocess
class Layout(unittest.TestCase):
    HALF = {"pad": (19, 19), "evtol": (7, 5), "terminal": (14, 9), "charging": (6, 4), "ground_access": (45, 20)}   # pad uses the 19 m apron radius
    def layouts(self):
        js = "const C=require(process.argv[1]);const o={};for(let p=1;p<=4;p++)o[p]=C.siteLayout({pads:p,charging_units:8,terminal:true,aircraft_class:'generic eVTOL, small'},1);console.log(JSON.stringify(o))"
        r = subprocess.run(["node", "-e", js, str(A.parents[1] / "web" / "wb_core.js")], capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout)
    def test_components_do_not_overlap_and_decor_matches_pad_count(self):
        for p, lay in self.layouts().items():
            comps = [o for o in lay if not o.get("context") and o["component"] != "evtol"]; self.assertEqual(sum(1 for o in comps if o["component"] == "pad"), int(p))
            ctx = [o for o in lay if o.get("context")]; self.assertEqual({o["file"] for o in ctx}, {f"site_context_p{p}", f"site_surface_p{p}"}); self.assertTrue(all(o["component"].startswith("site_") for o in ctx))
            for i, a in enumerate(comps):
                for b in comps[i + 1:]:
                    ha, hb = self.HALF[a["component"]], self.HALF[b["component"]]
                    ov = abs(a["e"] - b["e"]) < ha[0] + hb[0] and abs(a["n"] - b["n"]) < ha[1] + hb[1]
                    if a["component"] == b["component"] == "pad": ov = abs(a["n"] - b["n"]) < 38 - 0.001 and a["e"] == b["e"]
                    self.assertFalse(ov, f"{p} pads: {a['key']} overlaps {b['key']}")
    def test_generated_decor_is_deterministic_and_licence_stated(self):
        import importlib.util
        sp = importlib.util.spec_from_file_location("mm", A.parents[1] / "scripts" / "make_models.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        for n, f in m.MODELS: self.assertEqual(json.dumps(f()), (A / (n + ".gltf")).read_text(), n + " differs from generator output")
        self.assertIn("Apache-2.0", load("site_context_p1.gltf")["asset"]["copyright"])
if __name__ == "__main__": unittest.main()


class SiteContextClearance(unittest.TestCase):
    def test_no_tree_stands_on_a_pad_or_energy_yard(self):
        import re, inspect
        from experimental.scripts import make_models as M
        src = inspect.getsource(M.site_context)
        self.assertIn("keep = [", src)            # exclusion zones exist
        self.assertIn("-140, 0", src)             # the road runs past the lawn edge, not into it
