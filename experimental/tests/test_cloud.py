"""Cloud-mode behaviour on loopback: health, host allowlist, per-visitor investigation namespaces, rate limit, JSON logs. No network, no model."""
import io, json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error, contextlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
os.environ.update(LAB_PUBLIC="1", LAB_STORE="file:" + tempfile.mkdtemp(), LAB_GEO_PER_MIN="3", LAB_MAX_INV_PER_VISITOR="2", LAB_LOG="json")
import lab_server as L
from http.server import ThreadingHTTPServer
LAB = L.Lab(); SRV = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1", ".run.app"})); PORT = SRV.server_address[1]
threading.Thread(target=SRV.serve_forever, daemon=True).start()
def req(path, body=None, cookie=None, host=None, xff=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"} if body is not None else {})
    if cookie: r.add_header("Cookie", cookie)
    if host: r.add_header("Host", host)
    if xff: r.add_header("X-Forwarded-For", xff)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read() or b"{}"), dict(x.headers)
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}"), dict(e.headers)
SAVE = lambda n: dict(name=n, location=dict(lat=28.10376, lon=-81.88522))
class Cloud(unittest.TestCase):
    def test_health_works_on_any_host_and_leaks_no_bucket(self):
        c, b, h = req("/healthz", host="10.1.2.3:8080"); self.assertEqual(c, 200); self.assertTrue(b["ok"] and b["public"]); self.assertEqual(b["store"], "file"); self.assertIn("files_hash", b["build"])
    def test_host_allowlist(self):
        self.assertEqual(req("/api/lab/status", host="evil.example.com")[0], 403); self.assertEqual(req("/api/lab/status", host="aerocivic-lab-abc.a.run.app")[0], 200); self.assertEqual(req("/api/lab/status", host="notrun.app.evil.com")[0], 403)
    def test_visitors_are_isolated_and_capped(self):
        c, b, h = req("/api/lab/investigations/save", SAVE("one")); self.assertEqual(c, 200); ck = h["Set-Cookie"]; self.assertIn("HttpOnly", ck); self.assertIn("SameSite=Strict", ck); mine = ck.split(";")[0]
        c, b2, _ = req("/api/lab/investigations/list", {}, cookie=mine); self.assertEqual([x["name"] for x in b2["investigations"]], ["one"])
        c, b3, h3 = req("/api/lab/investigations/list", {}); self.assertEqual(b3["investigations"], [])                       # another visitor (no cookie) sees nothing
        c, b4, _ = req("/api/lab/investigations/open", {"id": b["id"]}, cookie="lab_owner=" + "x" * 30); self.assertNotEqual(c, 200)   # and cannot open mine by id
        self.assertEqual(req("/api/lab/investigations/save", SAVE("two"), cookie=mine)[0], 200); self.assertEqual(req("/api/lab/investigations/save", SAVE("three"), cookie=mine)[0], 400)
        c, b5, _ = req("/api/lab/investigations/open", {"id": b["id"]}, cookie=mine); self.assertTrue(b5["audit_verified"]["ok"])
    def test_geo_rate_limit(self):
        codes = [req("/api/lab/legend?layer=nwi", host="127.0.0.1")[0] for _ in range(6)]; self.assertIn(429, codes)
    def test_rate_limit_ignores_client_supplied_forwarded_for(self):
        codes = [req("/api/lab/legend?layer=nwi", xff=f"10.9.8.{i}, 203.0.113.7")[0] for i in range(8)]; self.assertIn(429, codes)      # varying the first (client-supplied) entry does not evade the limit
    def test_stress_has_its_own_tighter_limit(self):
        os.environ["LAB_STRESS_PER_MIN"] = "2"
        try:
            codes = [req("/api/lab/stress", {}, xff="198.51.100.9")[0] for _ in range(4)]
            self.assertNotEqual(codes[0], 429); self.assertNotEqual(codes[1], 429); self.assertEqual(codes[2], 429)
            self.assertNotEqual(req("/api/lab/stress", {}, xff="198.51.100.10")[0], 429)       # another client is unaffected
        finally: os.environ.pop("LAB_STRESS_PER_MIN", None)
    def test_json_logs_have_no_query_or_cookie(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): req("/api/lab/status?secret=zzz", cookie="lab_owner=" + "y" * 30)
        line = [l for l in buf.getvalue().splitlines() if l.startswith("{")][-1]; j = json.loads(line); self.assertEqual(j["path"], "/api/lab/status"); self.assertNotIn("zzz", line); self.assertNotIn("yyy", line)
if __name__ == "__main__": unittest.main()
