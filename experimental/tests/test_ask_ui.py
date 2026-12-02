"""Ask AeroCivic panel: Node DOM stand-in (NOT a real browser) against a real lab server. All offline; no model; synthesis fields in two cases are SYNTHETIC test data injected into the panel."""
import json, subprocess, sys, threading, unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
OUT = None; ERR = ""
def setUpModule():
    global OUT, ERR
    srv = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(L.Lab(), {"127.0.0.1", "localhost"})); srv.daemon_threads = True
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    try:
        r = subprocess.run(["node", str(ROOT / "experimental/tests/dom_ask.js"), f"http://127.0.0.1:{srv.server_address[1]}"], capture_output=True, text=True, timeout=120); ERR = r.stderr[-800:]
        OUT = json.loads(r.stdout) if r.returncode == 0 else None
    finally:
        try: srv.shutdown()
        finally:
            th.join(5); srv.server_close()
class Ask(unittest.TestCase):
    def test_ran(self): self.assertIsNotNone(OUT, ERR)
    def test_panel_uses_current_shared_scenario_and_labels_provenance(self):
        t = OUT["pb"]; self.assertIn("4 pad(s), 8 charging unit(s), Palm Beach", t); self.assertIn("baseline: 2 pad(s), 4 unit(s)", t); self.assertIn("2800 kW", t)
        for chip in ("CALCULATED", "RETRIEVED", "MISSING", "VERIFY EXTERNALLY", "SUGGESTED"): self.assertIn(chip, OUT["pbChips"])
        self.assertIn("model calls in the investigation: 0", t); self.assertIn("Model synthesis is off", t); self.assertNotIn("MODEL-WRITTEN", OUT["pbChips"]); self.assertIn("Nothing here says a project is allowed", t)
    def test_citation_opens_the_real_source_page(self):
        self.assertTrue(OUT["hasP135"]); self.assertIn("within 50 feet of any property line", OUT["pg"]); self.assertIn("100-foot setback", OUT["pg"])
    def test_model_points_are_labelled_and_quote_is_highlighted_on_the_source_page(self):
        t = OUT["syn"]; self.assertIn("MODEL-WRITTEN", t); self.assertIn("1 model point(s) were removed", t); self.assertIn("(meaning) is not checked", t); self.assertIn("no person has reviewed them", t); self.assertEqual(OUT["markText"].strip(), "within 50 feet of any property line")
    def test_scenario_change_marks_the_answer_stale_and_blocks_export(self):
        self.assertIn("Out of date", OUT["stale"]); self.assertIn("The figures below do not describe the current scenario", OUT["stale"]); self.assertIn("4 pad(s), 2 charging unit(s)", OUT["stale"]); self.assertEqual(OUT["staleBtns"], ["", ""]); self.assertTrue(OUT["staleHidden"] > 0)
        self.assertEqual(OUT["pbPassBtn"], [None, None])
    def test_reask_propagates_the_new_scenario_to_calculations(self):
        self.assertFalse(OUT["freshStale"]); self.assertIn("700 kW", OUT["fresh"]); self.assertIn("2 chargers", OUT["fresh"]); self.assertIn("is below it", OUT["fresh"]); self.assertNotIn("2800 kW", OUT["fresh"])
    def test_suntrax_abstains_honestly_but_still_shows_calculations(self):
        t = OUT["sun"]; self.assertIn("evidence gap (abstaining)", t); self.assertIn("No local code text was captured", t); self.assertIn("Federal and state guidance", t); self.assertIn("not the local requirement", t); self.assertIn("nearest_facilities", t); self.assertIn("700 kW", t)
    def test_failure_states(self):
        self.assertIn("paused", OUT["unavail"]); self.assertIn("usage or availability limit", OUT["unavail"])
        self.assertTrue("Offline" in OUT["offline"] or "Error" in OUT["offline"]); self.assertIn("Cannot reach the AeroCivic server", OUT["offline"]); self.assertIn("Offline", OUT["offline"])
        self.assertIn("Evidence gap", OUT["unknownJ"]); self.assertIn("Lakeland", OUT["unknownJ"]); self.assertIn("Palm Beach", OUT["unknownJ"])
if __name__ == "__main__": unittest.main()
