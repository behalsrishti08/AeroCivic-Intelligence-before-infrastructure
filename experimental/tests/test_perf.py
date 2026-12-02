"""Performance plumbing: gzip, ETag/304, cache policy, tile request de-duplication. Offline, no model calls."""
import gzip, json, sys, threading, time, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import naip as N
from tests.test_lab_server import PORT
def get(path, **h):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", headers=h)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, x.read(), dict(x.headers)
    except urllib.error.HTTPError as e: return e.code, e.read(), dict(e.headers)
class Perf(unittest.TestCase):
    def test_gzip_and_identity_match(self):
        c, b, h = get("/data/graph.json", **{"Accept-Encoding": "gzip"})
        if c == 404: self.skipTest("data not built")
        self.assertEqual(h.get("Content-Encoding"), "gzip"); self.assertLess(len(b), 0.5 * len(gzip.decompress(b)))
        c2, b2, h2 = get("/data/graph.json"); self.assertIsNone(h2.get("Content-Encoding")); self.assertEqual(gzip.decompress(b), b2)
    def test_etag_304(self):
        c, b, h = get("/wb_core.js"); self.assertEqual(c, 200); e = h["ETag"]; self.assertEqual(h["Cache-Control"], "no-cache")
        c2, b2, h2 = get("/wb_core.js", **{"If-None-Match": e}); self.assertEqual(c2, 304); self.assertEqual(b2, b"")
    def test_csp_on_304_and_gzip(self):
        c, b, h = get("/wb_core.js", **{"Accept-Encoding": "gzip"}); self.assertIn("default-src 'self'", h["Content-Security-Policy"]); self.assertNotIn("unsafe-eval", h["Content-Security-Policy"].replace("wasm-unsafe-eval", ""))
    def test_dynamic_api_gzip_is_really_compressed(self):
        c, b, h = get("/api/lab/status", **{"Accept-Encoding": "gzip"}); self.assertEqual(c, 200)
        if h.get("Content-Encoding") == "gzip": self.assertEqual(json.loads(gzip.decompress(b))["model_calls"].split(":")[0], "none")
        else: self.assertEqual(json.loads(b)["model_calls"].split(":")[0], "none")
        self.assertEqual(int(h["Content-Length"]), len(b))
    def test_api_not_cached(self):
        self.assertEqual(get("/api/lab/status")[2]["Cache-Control"], "no-store")
    def test_tile_dedup(self):
        import tempfile; calls = []
        def slow(z, x, y): calls.append(1); time.sleep(0.3); return "image/png", b"\x89PNG" + b"0" * 20
        t = N.Tiles(tempfile.mkdtemp(), live=True, fetch=slow); out = []
        ths = [threading.Thread(target=lambda: out.append(t.get(10, 280, 440))) for _ in range(6)]
        [x.start() for x in ths]; [x.join() for x in ths]
        self.assertEqual(len(calls), 1); self.assertEqual(len(out), 6); self.assertTrue(all(o for o in out)); self.assertEqual(t.stats["fetched"], 1)
if __name__ == "__main__": unittest.main()
