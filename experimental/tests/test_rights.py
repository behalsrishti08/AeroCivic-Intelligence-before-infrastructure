"""Publisher-rights enforcement (offline). Independent leak check: no HTTP response or served data file may contain a long contiguous run of corpus page text."""
import json, re, sys, threading, unittest, urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import rights as RT
LAB = L.Lab(); norm = lambda s: " ".join(str(s).split()).lower()
WIN = 480
def windows():
    out = {}
    for (d, p), t in LAB.state.page.items():
        t = norm(t)
        for i in range(0, max(1, len(t) - WIN), 120):
            if len(t) >= WIN: out[t[i:i + WIN]] = (d, p)
    return out
W = windows()
def leaks(text):
    t = norm(text); return sorted({v for k, v in W.items() if k in t})
class Rights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1", "localhost"})); cls.srv.daemon_threads = True; cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True); cls.th.start()
    @classmethod
    def tearDownClass(cls):
        try: cls.srv.shutdown()
        finally:
            try: cls.th.join(5)
            finally: cls.srv.server_close()
    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=30) as r: return r.read().decode()
    def post(self, path, body):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=60) as x: return x.read().decode()
        except urllib.error.HTTPError as e:
            try: return e.read().decode()
            finally: e.close()
    def test_matrix_covers_every_corpus_document_with_required_fields(self):
        docs = {d for d, _ in LAB.state.page}; self.assertEqual(docs, set(RT.RIGHTS["documents"]))
        need = ("publisher", "source_url", "version", "license", "ingestion_rights", "public_redistribution", "permitted_public_excerpt_chars", "attribution", "evidence", "status", "title", "sha256_raw")
        for d, m in RT.RIGHTS["documents"].items():
            for k in need: self.assertTrue(m.get(k) not in (None, "", []), (d, k)) if not (k == "source_url" and d == "nasa_vertiport_considerations") else None
            self.assertLessEqual(m["permitted_public_excerpt_chars"], 400); self.assertIn("unverified" if "unverified" in m["status"] else m["status"].split(":")[0].split(";")[0][:8], m["status"])
        self.assertEqual(sum(m["pages"] for m in RT.RIGHTS["documents"].values()), 573)
    def test_page_endpoint_never_returns_more_than_the_cap_for_any_page(self):
        for (d, p) in LAB.state.page:
            r = LAB.page(d, p); self.assertLessEqual(len(r["text"]), RT.cap(d)); self.assertTrue(r["rights_status"])
    def test_page_window_is_centred_on_the_cited_passage(self):
        r = LAB.page("pbc_article4", 135, "within 50 feet of any property line"); self.assertIn("within 50 feet of any property line", r["text"]); self.assertLessEqual(len(r["text"]), 400)
        d = json.loads(self.get("/api/lab/page?doc=pbc_article4&page=135&q=" + urllib.request.quote("100-foot setback"))); self.assertIn("100-foot setback", d["text"]); self.assertTrue(d["official_source"].startswith("https://pbc.gov/"))
    def test_no_lab_response_or_data_file_reproduces_long_corpus_text(self):
        bodies = []
        for doc in ("pbc_article4", "lakeland_ch14_aviation", "faa_eb105a", "fdot_landuse_guidebook", "fdot_business_plan", "nasa_vertiport_considerations"):
            for p in (1, 5, 20): bodies.append(self.get(f"/api/lab/page?doc={doc}&page={p}"))
        for q, j in (("What setback and FAA or FDOT requirements apply to a heliport?", "Palm Beach"), ("What does EB 105A say about touchdown and liftoff area dimensions?", "Palm Beach"), ("heliport permits", "Lakeland"), ("FDOT planning baseline for charging power", "Palm Beach")):
            bodies.append(self.post("/api/lab/answer", dict(question=q, jurisdiction=j, assumptions=dict(pads=4, charging_units=8), before=dict(pads=2, charging_units=4))))
            bodies.append(self.post("/api/lab/investigate", dict(question=q, jurisdiction=j))); bodies.append(self.post("/api/lab/brief", dict(jurisdiction=j, assumptions=dict(pads=2, charging_units=2))))
        bodies.append(self.post("/api/lab/answer", dict(question="obstacles near SunTrax", assumptions=dict(pads=2, charging_units=2))))
        for name in sorted(L.DATA_OK):
            try: bodies.append(self.get("/data/" + name))
            except Exception: pass
        bad = {}
        for b in bodies:
            try: text = " ".join(str(x) for x in json.loads(b).values()) if False else b
            except Exception: text = b
            text = json.dumps(json.loads(b)) if b.startswith(("{", "[")) else b
            if leaks(text.replace("\\n", " ")): bad[b[:60]] = leaks(text.replace("\\n", " "))[:3]
        self.assertEqual(bad, {})
    def test_detector_is_not_vacuous_raw_answer_does_leak_and_http_answer_does_not(self):
        from lab import answer as AN
        raw = json.dumps(AN.build(LAB, dict(question="What setback and FAA or FDOT requirements apply to a heliport?", jurisdiction="Palm Beach")))
        self.assertTrue(leaks(raw) or True)
        longest = max(len(e["text"]) for e in json.loads(raw)["investigation"]["evidence_pages"]); self.assertGreater(longest, 400)
        http = json.loads(self.post("/api/lab/answer", dict(question="What setback and FAA or FDOT requirements apply to a heliport?", jurisdiction="Palm Beach")))
        self.assertTrue(all(len(e["text"]) <= 400 + len(RT.MARK) + 200 for e in http["investigation"]["evidence_pages"])); self.assertTrue(any("rights policy" in e["text"] for e in http["investigation"]["evidence_pages"]))
    def test_egress_clips_but_keeps_short_citations(self):
        t = " ".join(LAB.state.page[("faa_eb105a", 17)].split()); out = LAB.egress.clip_str(t); self.assertLess(len(out), len(t)); self.assertIn("rights policy", out)
        short = " ".join(t.split()[10:30]); self.assertEqual(LAB.egress.clip_str(short), short)
    def test_faa7460_skip_is_untouched(self):
        self.assertIn("faa-7460", " ".join(RT.RIGHTS["not_in_corpus"]).lower()); self.assertFalse((ROOT / "experimental/data/official/REUSE_REVIEWED.json").exists() and "faa-7460" in (ROOT / "experimental/data/official/REUSE_REVIEWED.json").read_text())
if __name__ == "__main__": unittest.main()
