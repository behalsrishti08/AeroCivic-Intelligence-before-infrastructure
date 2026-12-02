import json, sys, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from http.server import ThreadingHTTPServer
LAB = L.Lab(); SRV = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1", "localhost"})); PORT = SRV.server_address[1]
threading.Thread(target=SRV.serve_forever, daemon=True).start()
def req(path, body=None, ctype="application/json", host=None, raw=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=(raw if raw is not None else (json.dumps(body).encode() if body is not None else None)), headers={"Content-Type": ctype} if body is not None or raw else {})
    if host: r.add_header("Host", host)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, x.read(), dict(x.headers)
    except urllib.error.HTTPError as e: return e.code, e.read(), dict(e.headers)
class CoverageWording(unittest.TestCase):
    def test_known_jurisdiction_without_documents_is_reported_as_a_gap(self):
        a = LAB.resolve(dict(lat=28.5383, lon=-81.3792))["resolution"]; b = LAB.resolve(dict(lat=26.62, lon=-80.40))["resolution"]
        if a.get("status") != "resolved" or b.get("status") != "resolved": self.skipTest("boundary data not loaded")
        self.assertFalse(a["documents_captured"]); self.assertTrue(a["corpus_coverage"].startswith("No local code documents")); self.assertTrue(b["documents_captured"]); self.assertNotIn("No local", b["corpus_coverage"])
class Srv(unittest.TestCase):
    def test_index_and_headers(self):
        c, b, h = req("/"); self.assertEqual(c, 200); csp = h["Content-Security-Policy"]; self.assertIn("default-src 'self'", csp); self.assertNotIn("http://", csp); self.assertNotIn("https://", csp)
    def test_status_offline_no_model(self):
        c, b, h = req("/api/lab/status"); s = json.loads(b); self.assertEqual(s["model_calls"].split(":")[0], "none"); self.assertIn("disabled", s["planners"]["model_driven"])
    def test_data_whitelist(self):
        self.assertEqual(req("/data/graph.json")[0], 200); self.assertEqual(req("/data/../../results/run_A.json")[0], 404); self.assertEqual(req("/data/bundle.json")[0], 404)
    def test_traversal_blocked(self):
        for p in ("/../lab_server.py", "/%2e%2e/lab_server.py", "/..%2f..%2faerocivic/live.py"): self.assertEqual(req(p)[0], 404, p)
    def test_investigate_returns_real_trace(self):
        c, b, h = req("/api/lab/investigate", dict(question="heliport vertiport definition", jurisdiction="Palm Beach")); r = json.loads(b); self.assertEqual(c, 200); self.assertEqual(r["status"], "evidence_found")
        self.assertEqual(r["trace_origin"], "recorded during this request"); self.assertEqual(len(r["trace"]), r["trace_events"]); self.assertEqual(r["llm_calls"], 0); self.assertEqual(r["planner"], "HeuristicPlanner")
    def test_investigate_gap(self):
        r = json.loads(req("/api/lab/investigate", dict(question="vertiport definition", jurisdiction="Orlando"))[1]); self.assertEqual(r["status"], "evidence_gap")
    def test_model_planner_refused(self): self.assertEqual(req("/api/lab/investigate", dict(question="heliport definition", jurisdiction="Palm Beach", planner="model"))[0], 400)
    def test_input_validation(self):
        for body in (dict(question="x" * 801, jurisdiction="Palm Beach"), dict(question="heliport", jurisdiction="Atlantis"), dict(question="heliport", jurisdiction="Palm Beach", extra=1), []):
            self.assertEqual(req("/api/lab/investigate", body)[0], 400)
        self.assertEqual(req("/api/lab/investigate", raw=b"x" * 3000, body=None, ctype="application/json")[0] in (413, 400), True)
        self.assertEqual(req("/api/lab/investigate", body={"a": 1}, ctype="text/plain")[0], 415)
    def test_whatif_endpoint(self):
        r = json.loads(req("/api/lab/whatif", dict(lat=28.12, lon=-81.83, jurisdictions=["Palm Beach", "Orlando"], topics=["Definitions"]))[1]); self.assertEqual(len(r["comparison"]), 2); self.assertIn("none:", r["determination"])
    def test_page_endpoint(self):
        c, b, h = req("/api/lab/page?doc=pbc_article4&page=135"); self.assertEqual(c, 200); self.assertIn("Heliport", json.loads(b)["text"]); self.assertEqual(req("/api/lab/page?doc=nope&page=1")[0], 400)
    def test_host_check(self): self.assertEqual(req("/api/lab/status", host="evil.example")[0], 403)
    def test_loopback_bind_refusal(self):
        with self.assertRaises(SystemExit): L.main(["--host", "0.0.0.0"])
if __name__ == "__main__": unittest.main()


class CspAndVendor(unittest.TestCase):
    def test_csp_has_no_unsafe_eval_and_no_blob_script(self):
        c = L.CSP; self.assertNotIn("'unsafe-eval'", c); self.assertNotRegex(c, r"script-src[^;]*blob:")
    def test_vendored_cesium_has_no_eval_this(self):
        v = Path(L.__file__).parent / "web/vendor/cesium"
        if not (v / "index.js").exists(): self.skipTest("vendor tree absent (run scripts/vendor_cesium.sh)")
        for n in ("Cesium.js", "index.js"): self.assertNotIn(b'(0,eval)("this")', (v / n).read_bytes(), n)
        self.assertTrue((v / "LICENSE.md").exists())
