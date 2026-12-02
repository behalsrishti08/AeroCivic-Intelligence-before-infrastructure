"""Page/server contract. Regression for 'The investigation could not be completed: not found': a page newer than the running server process called /api/lab/answer, which that process did not have (HTTP 404)."""
import json, re, sys, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; EX = ROOT / "experimental"
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", EX): sys.path.insert(0, str(p))
import lab_server as L
from http.server import ThreadingHTTPServer
LAB = L.Lab(); SRV = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1"})); PORT = SRV.server_address[1]
threading.Thread(target=SRV.serve_forever, daemon=True).start()
def call(path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
class Contract(unittest.TestCase):
    def test_every_path_the_page_calls_is_a_server_route(self):
        used = set()
        for f in (EX / "web").glob("*.js"): used |= set(re.findall(r'["\'`](/api/lab/[a-z_/]+?)(?:["\'`?]|$)', f.read_text()))
        known = {"/api/lab/" + r for r in L.API_ROUTES} | {"/api/lab/status", "/api/lab/legend", "/api/lab/overlay", "/api/lab/basemap", "/api/lab/sources", "/api/lab/page", "/api/lab/investigations/"}
        self.assertEqual(sorted(u for u in used if u not in known and u.rstrip("/") not in known), [])
    def test_every_advertised_route_exists_on_a_running_server(self):
        c, s = call("/api/lab/status"); self.assertEqual(c, 200); self.assertEqual(s["api"]["version"], L.API_VERSION)
        for r in s["api"]["routes"]:
            code, _ = call("/api/lab/" + r, {}); self.assertNotEqual(code, 404, r)
    def test_answer_and_stress_exist(self):
        for r in ("answer", "stress"): self.assertIn(r, call("/api/lab/status")[1]["api"]["routes"])
    def test_status_flags_code_changed_after_start(self):
        self.assertFalse(call("/api/lab/status")[1]["api"]["code_changed_since_start"])
        old = L._CODE_AT_START
        try: L._CODE_AT_START = old ^ 1; self.assertTrue(call("/api/lab/status")[1]["api"]["code_changed_since_start"])
        finally: L._CODE_AT_START = old
    def test_page_translates_404_into_restart_instruction(self):
        js = (EX / "web/workbench.js").read_text(); self.assertIn("older than this page", js); self.assertIn("restart_lab.command", js)
if __name__ == "__main__": unittest.main()
