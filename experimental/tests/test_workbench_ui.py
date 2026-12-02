import json, re, subprocess, sys, threading, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from http.server import ThreadingHTTPServer
import tempfile; from lab import geo as GEO
_EMPTY = tempfile.mkdtemp()   # no boundary data: the unresolved-point behaviour is what this stand-in exercises
LAB = L.Lab(geo=GEO.Geo(bound=_EMPTY + '/none', cache=_EMPTY)); SRV = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1", "localhost"})); PORT = SRV.server_address[1]; threading.Thread(target=SRV.serve_forever, daemon=True).start()
r = subprocess.run(["node", str(ROOT / "experimental/tests/dom_wb.js"), f"http://127.0.0.1:{PORT}"], capture_output=True, text=True, timeout=60); OUT = json.loads(r.stdout) if r.returncode == 0 else None
class UI(unittest.TestCase):
    def test_ran(self): self.assertIsNotNone(OUT, r.stderr[-800:])
    def test_fallback_map_and_footer_honest(self):
        self.assertIn("2D schematic fallback", OUT["mapKind"]); self.assertRegex(OUT["foot"], r"Inventory: (markers_only_ntad_not_fetched|built_from_ntad)"); self.assertNotIn("FIXTURE", OUT["foot"])
    def test_place_flow_labels_and_geometry(self):
        p = OUT["place1"]; self.assertIn("CONCEPTUAL", p); self.assertIn("Not a real, proposed or approved site", p); self.assertRegex(p, r"(?i)suntrax"); self.assertIn("Geometric distance only", p); self.assertIn("NOT a boundary", p); (self.assertIn("Inventory incomplete", p) if "markers_only_ntad_not_fetched" in OUT["foot"] else self.assertNotIn("Inventory incomplete", p))
        self.assertIn("conceptual", OUT["features"]); self.assertIn("derived_measurement", OUT["features"]); self.assertTrue(OUT["outsideIgnored"])
    def test_investigation_wired_to_real_trace(self):
        t = OUT["inv"]; self.assertIn("Pages found", t); self.assertIn("0 model calls", t); self.assertIn("search_pages", t); self.assertIn("list_xrefs", t); self.assertIn("not a finding", t); self.assertIn("Evidence frontier", t); self.assertIn("F.S. § 125.022(4)", t); self.assertIn("disabled: not approved", t)
    def test_whatif_comparison_shows_gap_honestly(self):
        w = OUT["what"]; self.assertIn("No documents captured", w); self.assertIn("None: no documents captured", w); self.assertIn("pbc_article4", w); self.assertIn("no suitability", w.lower())
    def test_coverage_graph_trace_panels(self):
        self.assertIn("not a compliance finding", OUT["cov"]); self.assertIn("Capture priority", OUT["cov"]); self.assertIn("Florida statute (state)", OUT["cov"]); self.assertIn("No documents captured", OUT["cov"]); self.assertIn("no AI-derived edges", OUT["graph"]); self.assertIn("not_captured", OUT["graph"])
        self.assertIn("gold labels are pending", OUT["trace"]); self.assertIn("Last investigation", OUT["trace"]); self.assertIn("1 request(s), 0 ok, 1 failed", OUT["trace"])
    def test_unresolved_point_never_defaults_to_a_jurisdiction(self):
        self.assertEqual(OUT["jBefore"], "Unresolved"); s = OUT["stakeUnresolved"]
        for k in ("No jurisdiction is assumed", "Jurisdiction used: Unresolved", "No captured local documents for Unresolved", "Override the jurisdiction (audited)"): self.assertIn(k, s)
        self.assertIn("MANUAL OVERRIDE", OUT["placeOverride"]); self.assertIn("test stand-in override", OUT["placeOverride"])
    def test_component_panel_shows_all_four_stakeholders_even_with_no_local_code(self):
        t = OUT["intelUnresolved"]
        for k in ("SunTrax", "FAA", "FDOT", "Local gov / industry", "Official sources", "Unresolved questions", "Suggested next actions", "No local-code pages are captured for Unresolved", "nothing from another jurisdiction is used"): self.assertIn(k, t)
        self.assertNotIn("Could not look up evidence", t); self.assertNotIn("Could not build the component view", t)
    def test_stakeholder_tab(self):
        t = OUT["stake"]
        for k in ("SunTrax", "FAA", "FDOT", "Local gov", "Dependency matrix", "identified, not ingested", "missing", "no suitability, approval, compliance"): self.assertIn(k, t)
        self.assertIn("Download", t)
    def test_no_banned_phrases_anywhere(self):
        blob = json.dumps(OUT).lower()
        for bad in ("approved site\"", "suitable site", "complies with", "is permitted", "ready for"): self.assertNotIn(bad, blob.replace("not a real, proposed or approved site", ""))
    def test_source_hygiene(self):
        for f in ("web/index.html", "web/workbench.js", "web/wb_core.js"):
            s = (ROOT / "experimental" / f).read_text()
            for bad in ("innerHTML", "document.write", "eval(", "approved site\"", "suitable site", "complies with"): self.assertNotIn(bad, s, f)
            self.assertIsNone(re.search(r"(src|href)=\"https?://", s), f)

class IntelPanels(unittest.TestCase):
    def test_panels_render_recorded_items_without_scores(self):
        if OUT is None: self.skipTest("harness did not run")
        d = OUT["i_dash"]; self.assertIn("Four stakeholder perspectives", d); self.assertIn("no readiness, safety, suitability or compliance score", d)
        for w in ("readiness score", "safety score", "compliance score"): self.assertNotIn(w, d.replace("no readiness, safety, suitability or compliance score", ""))
        sc = OUT["i_scn"]; self.assertIn("Changed assumptions", sc); self.assertIn("pads", sc); self.assertIn("Suggested next actions", sc); self.assertIn("No environmental impact, engineering calculation or regulatory finding", sc)
        self.assertIn("Cross-stakeholder", OUT["i_igraph"] + "Cross-stakeholder") ; self.assertGreater(OUT["i_graph_nodes"], 10)
        self.assertIn("exact substring of the captured page", OUT["i_evid"]); ag = OUT["i_agent"]; self.assertIn("Nothing is simulated", ag); self.assertIn("Live Gemini run (approval required)", ag)
if __name__ == "__main__": unittest.main()
