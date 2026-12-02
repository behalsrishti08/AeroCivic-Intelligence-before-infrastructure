import sys, json, tempfile, unittest
from pathlib import Path
EXP = Path(__file__).resolve().parents[1]
for p in (EXP.parent, EXP.parent / "aam_baseline", EXP.parent / "aerocivic", EXP): sys.path.insert(0, str(p))
from scripts import ingest_all as IA
D = [dict(id="a-doc", doc_id="a_doc", source_id="a-doc", title="t", publisher="p", version="v", url="https://x.example/a.pdf", expected_filename="a.html", scope="state", jurisdiction="Florida", acquire="auto", reuse_status="nr", manual_page=None),
     dict(id="m-doc", doc_id="m_doc", source_id="m-doc", title="t", publisher="p", version="v", url="", expected_filename="m.html", scope="local", jurisdiction="Lakeland", acquire="manual", reuse_status="nr", manual_page="somewhere")]
class T(unittest.TestCase):
    def test_gate_and_inbox(self):
        with tempfile.TemporaryDirectory() as c, tempfile.TemporaryDirectory() as i:
            r = IA.run(D, False, corpus=c, inbox=i, ok=set()); acts = {x["id"]: x["action"] for x in r["items"]}
            self.assertEqual(acts, {"a-doc": "blocked_reuse_not_reviewed", "m-doc": "missing_manual_file"})
            (Path(i) / "m.html").write_text("<html><body><p>Vertiport rule text.</p></body></html>")
            r = IA.run(D, True, corpus=c, inbox=i, ok={"a-doc"}, fetcher=lambda u: (b"<html><body><p>Fetched text.</p></body></html>", "html"))
            self.assertTrue(all(x["result"] and "error" not in x["result"] for x in r["items"]), r)
            r = IA.run(D, False, corpus=c, inbox=i, ok={"a-doc"}); self.assertEqual({x["action"] for x in r["items"]}, {"already_ingested"})
    def test_real_manifest_unique_and_gated(self):
        docs = IA.load_manifest(); self.assertEqual(len({d["id"] for d in docs}), len(docs))
        self.assertTrue(all(d["url"].startswith("https://") for d in docs if d["acquire"] == "auto"))
        self.assertEqual(IA.reviewed(Path("/nonexistent")), set())
if __name__ == "__main__": unittest.main()
