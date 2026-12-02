"""Evidence integrity: keyword matches are never promoted to supporting evidence; every public surface stays within the excerpt policy; bottleneck scopes reconcile."""
import json, sys, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import stakeholders as SH, findings as F
from experimental.tests.test_rights import leaks
LAB = L.Lab()
LOC = dict(lat=28.0395, lon=-81.9498); ASM = dict(pads=2, charging_units=2, terminal=True)
class Relevance(unittest.TestCase):
    def test_insurance_cancellation_page_is_not_evidence_for_site_approval_sequence(self):
        row = {r["id"]: r for r in SH.build(LAB.ctx, "Lakeland")["matrix"]}["state-site-approval"]
        self.assertNotIn(("lakeland_ch14_aviation", 164), [(e["doc_id"], e["page"]) for e in row["captured_evidence"]])
        self.assertIn(("lakeland_ch14_aviation", 164), [(e["doc_id"], e["page"]) for e in row["keyword_matches"]])
        self.assertTrue(all(e["relevance"] == "keyword_match" for e in row["keyword_matches"]))
    def test_nothing_is_supporting_without_a_reviewed_link_and_two_generic_words_are_never_contextual(self):
        for j in ("Lakeland", "Palm Beach"):
            for r in SH.build(LAB.ctx, j)["matrix"]:
                for e in r["captured_evidence"]:
                    self.assertIn(e["relevance"], ("supporting", "contextual")); self.assertGreaterEqual(len(e["matched_terms"]) if e["relevance"] == "contextual" else 3, 3 if e["relevance"] == "contextual" else 3)
                    if e["relevance"] == "supporting": self.assertTrue(any(l["doc_id"] == e["doc_id"] and l["page"] == e["page"] and r["id"] in l["issues"] for l in SH._links()))
    def test_supporting_link_is_demoted_when_its_anchor_is_not_on_the_page(self):
        real = SH._links; SH._links = lambda: [dict(l, anchor="zzz-not-on-page-zzz") for l in real()]
        try:
            for r in SH.build(LAB.ctx, "Palm Beach")["matrix"]: self.assertFalse([e for e in r["captured_evidence"] if e["relevance"] == "supporting"])
        finally: SH._links = real
    def test_table_of_contents_pages_are_keyword_only(self):
        for r in SH.build(LAB.ctx, "Palm Beach")["matrix"]: self.assertNotIn(5, [e["page"] for e in r["captured_evidence"]])
    def test_summary_counts_add_up(self):
        for j in ("Lakeland", "Palm Beach"):
            s = SH.build(LAB.ctx, j)["summary"]; self.assertEqual(s["captured_pages"], s["supporting_pages"] + s["contextual_pages"])
    def test_bottleneck_scope_reconciles_two_sources_with_findings_linked(self):
        pk = LAB.planning(dict(location=LOC, assumptions=ASM))["packet"]; out = F.build(pk); sc = out["bottleneck_scope"]
        self.assertEqual(len(sc["documented_bottleneck_sources"]), len(pk["delays"]["documented_bottlenecks"]))
        self.assertEqual(sc["findings_linked"], sum(1 for f in out["findings"] if f["priority_inputs"]["bottleneck"])); self.assertEqual(sc["findings_total"], 11)
        self.assertIn("not that the finding is itself a separate bottleneck", sc["text"])
    def test_every_corpus_backed_finding_citation_points_at_an_existing_page(self):
        sys.path.insert(0, str(ROOT / "experimental/scripts")); import audit_findings_evidence as A
        self.assertEqual(A.main(True), 0)
class Surfaces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1"})); cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()
    def call(self, path, body=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=60) as x: return x.status, x.read().decode()
        except urllib.error.HTTPError as e: return e.code, e.read().decode()
    def test_no_exported_or_drawer_surface_reproduces_long_corpus_text(self):
        bodies = []
        for j in ("Lakeland", "Palm Beach"):
            b = dict(jurisdiction=j, assumptions=ASM)
            for ep in ("brief", "coordination", "impact", "planning", "intel", "resolve"): bodies.append(self.call("/api/lab/" + ep, b)[1])
            bodies.append(self.call("/api/lab/investigate", dict(question="heliport setback and zoning approval", jurisdiction=j))[1])
        for loc_b in (dict(location=LOC, assumptions=ASM),): 
            for ep in ("planning", "coordination", "impact", "brief"): bodies.append(self.call("/api/lab/" + ep, loc_b)[1])
        bad = [b[:50] for b in bodies if leaks(json.dumps(json.loads(b)) if b.startswith("{") else b)]; self.assertEqual(bad, [])
    def test_corpus_and_source_files_are_not_served(self):
        for p in ("/corpus/pbc_article4/pages.jsonl", "/../corpus/faa_eb105a/pages.jsonl", "/%2e%2e/corpus/x", "/data/../corpus/x", "/web/../lab/rights.json", "/experimental/lab/rights.json", "/lab/stakeholders.py"):
            self.assertIn(self.call(p)[0], (400, 403, 404), p)
if __name__ == "__main__": unittest.main()
