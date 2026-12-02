"""Corpus ingestion pipeline on FIXTURES (synthetic text written for the test, not official content). No network."""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import corpus_ingest as CI, tools as T
HTML = "<html><nav>MENU SKIP</nav><body><h1>Vertiport design fixture</h1>" + "".join(f"<p>Paragraph {i} discusses fixturealpha surfaces and clearances number {i} for the synthetic test.</p>" for i in range(120)) + "<script>evil()</script></body></html>"
def pdf_bytes(pages):
    objs = []; kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objs.append("<< /Type /Catalog /Pages 2 0 R >>"); objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>")
    for i, t in enumerate(pages):
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>")
        st = f"BT /F1 12 Tf 72 700 Td ({t}) Tj ET"; objs.append(f"<< /Length {len(st)} >>\nstream\n{st}\nendstream")
    out = "%PDF-1.4\n"; 
    for n, o in enumerate(objs, 1): out += f"{n} 0 obj\n{o}\nendobj\n"
    return (out + "trailer\n<< /Root 1 0 R /Size %d >>\n%%%%EOF" % (len(objs) + 1)).encode()
def fresh_state(corpus):
    st = L.PROD.State(ROOT, ROOT / "aerocivic/data/bundle.json"); CI.load(st, corpus); return st
class Ingest(unittest.TestCase):
    def test_html_chunks_skip_nav_and_scripts(self):
        pages, basis = CI.html_to_pages(HTML); self.assertEqual(basis, "html_chunk"); self.assertGreater(len(pages), 2)
        j = " ".join(pages); self.assertNotIn("MENU SKIP", j); self.assertNotIn("evil()", j); self.assertIn("fixturealpha", j)
    def test_pdf_pages_in_order(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.pdf"; f.write_bytes(pdf_bytes(["alpha page one", "bravo page two"])); pages, basis = CI.pdf_to_pages(f)
        self.assertEqual(basis, "pdf_page"); self.assertEqual(len(pages), 2); self.assertIn("bravo", pages[1])
    def test_end_to_end_official_and_local_scopes(self):
        with tempfile.TemporaryDirectory() as d:
            m1 = CI.ingest_bytes("fixture_fed", "faa-eb105a", HTML.encode(), "html", dict(scope="federal", jurisdiction=None, url="https://x", version="fixture"), corpus=d)
            m2 = CI.ingest_bytes("fixture_local", "lakeland-ldc", pdf_bytes(["heliport setback fixturebravo one", "second page fixturebravo clearance"]), "pdf", dict(scope="local", jurisdiction="Lakeland", url="https://y", version="fixture"), corpus=d)
            self.assertEqual(m2["pages"], 2); self.assertEqual(len(m1["raw_sha256"]), 64)
            st = fresh_state(d); st._manifests = CI.load(st, d) or []
            self.assertEqual(CI.load(st, d), [])   # idempotent
            self.assertIn("fixture_fed", st.juris["__official__"]["documents"]); self.assertNotIn("__official__", st.known_j)
            self.assertIn("fixture_local", st.juris["Lakeland"]["documents"])
            self.assertEqual(st.search("heliport setback fixturebravo", "Lakeland")["results"][0]["doc_id"], "fixture_local")
            self.assertEqual(st.search("fixturebravo", "Orlando")["state"], "no_documents_captured")   # other jurisdictions stay a gap
            self.assertEqual(st.search("fixturebravo", "Palm Beach")["results"], [])   # a local doc never answers for another jurisdiction
            self.assertTrue(all(r["doc_id"] != "fixture_fed" for r in st.search("fixturealpha", "Palm Beach")["results"]), "federal text must not leak into a local search")
            ctx = T.Ctx(st, {}, matrix={}); r = T.run_tool(ctx, "search_official", dict(query="fixturealpha clearances"))
            self.assertEqual(r["state"], "ok"); self.assertEqual(r["results"][0]["doc_id"], "fixture_fed"); self.assertEqual(r["results"][0]["page_basis"], "html_chunk")
            st._manifests = [m1, m2]; chk = CI.retrieval_check(st, "fixture_fed", n=3); self.assertEqual(chk["passed"], chk["checked"]); self.assertGreater(chk["checked"], 0)
    def test_official_search_empty_is_honest(self):
        with tempfile.TemporaryDirectory() as d:
            r = T.run_tool(T.Ctx(fresh_state(d), {}, matrix={}), "search_official", dict(query="vertiport")); self.assertEqual(r["state"], "no_official_documents_ingested")
    def test_validation(self):
        with tempfile.TemporaryDirectory() as d:
            for bad in (dict(scope="x"), dict(scope="local")): self.assertRaises(ValueError, CI.write_doc, "abc", "s", ["t"], "text", bad, "h", d)
            self.assertRaises(ValueError, CI.write_doc, "../x", "s", ["t"], "text", dict(scope="state"), "h", d)
            self.assertRaises(ValueError, CI.write_doc, "abc", "s", ["  ", ""], "text", dict(scope="state"), "h", d)
    def test_default_lab_has_no_ingested_docs_and_sources_stay_identified(self):
        lab = L.Lab(); 
        if not lab.corpus: self.assertTrue(all(not s["ingested"] for s in L.SH.SOURCES) and lab.status()["official_documents_ingested"] == [])
class ReuseGate(unittest.TestCase):
    def test_unreviewed_source_is_never_fetched(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("fo", ROOT / "experimental/scripts/fetch_official.py"); fo = importlib.util.module_from_spec(spec); spec.loader.exec_module(fo)
        def boom(u): raise AssertionError("network fetch attempted for a source whose reuse terms are unreviewed")
        fo.fetch = boom; fo.reviewed_ids = lambda: set()
        self.assertEqual(fo.main(["--only", "faa-7460"]), 0)
        fo.reviewed_ids = lambda: {"faa-7460"}
        with self.assertRaises(AssertionError): fo.fetch("x"); 
if __name__ == "__main__": unittest.main()
