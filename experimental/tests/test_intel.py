import sys, unittest, pathlib, json
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "experimental"), str(R), str(R / "aam_baseline"), str(R / "aerocivic")]
import lab_server as L
class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.lab = L.Lab(); c.pb = c.lab.intel(dict(jurisdiction="Palm Beach", before=dict(pads=1), after=dict(pads=4)))
        c.polk = c.lab.intel(dict(location=dict(lat=28.10376, lon=-81.88522), before=dict(pads=1), after=dict(pads=4)))
    def test_graph_chain_and_affected(s):
        g = s.pb["graph"]; kinds = {n["kind"] for n in g["nodes"]}; s.assertTrue({"location", "issue", "evidence", "component", "stakeholder", "action"} <= kinds)
        ids = {n["id"] for n in g["nodes"]}; s.assertTrue(all(e["source"] in ids and e["target"] in ids for e in g["edges"])); s.assertTrue(any(n["affected"] for n in g["nodes"] if n["kind"] == "issue"))
        s.assertEqual(len({n["id"] for n in g["nodes"]}), len(g["nodes"]))
    def test_compare_1_vs_4(s):
        c = s.pb["compare"]; s.assertEqual([(x["key"], x["before"], x["after"]) for x in c["changed"]], [("pads", 1, 4)]); s.assertEqual((c["before"]["pads"], c["after"]["pads"]), (1, 4))
        s.assertTrue(c["affected_issues"] and c["next_actions"]); s.assertIn("No impact magnitude", c["note"])
    def test_quotes_are_exact_page_substrings(s):
        rows = [e for e in s.pb["evidence"] if e["kind"] == "local_code_page"]; s.assertTrue(rows)
        for e in rows: s.assertTrue(e["quote"]["verified_in_page"]); s.assertEqual(e["review"], "not reviewed by a human")
    def test_draft_distinct_and_gap_for_polk(s):
        s.assertTrue(any(e["status"] == "draft" for e in s.pb["evidence"])); s.assertEqual(s.polk["jurisdiction"], "Polk County")
        s.assertEqual(s.polk["dashboard"]["evidence"]["captured_pages"], 0); s.assertTrue(any(n["kind"] == "evidence" and n["detail"]["gap"] for n in s.polk["graph"]["nodes"]))
    def test_dashboard_has_no_scores(s):
        d = json.dumps(s.pb["dashboard"]).lower(); s.assertEqual(len(s.pb["dashboard"]["perspectives"]), 4)
        for w in ("score", "readiness", "compliant"):
            s.assertNotIn(w, d.replace("there is no readiness, safety, suitability or compliance score", ""))
class Accuracy(unittest.TestCase):
    def test_palm_beach_excerpts_authority_and_versions(s):
        lab = L.Lab(); d = lab.intel(dict(location=dict(lat=26.62, lon=-80.40), before=dict(pads=1), after=dict(pads=4)))
        pages = [e for e in d["evidence"] if e["kind"] == "local_code_page"]; s.assertTrue(pages)
        for e in pages:
            t = " ".join(lab.ctx.state.page[(e["doc_id"], e["page"])].split()); s.assertIn(e["quote"]["text"], t); s.assertEqual(e["jurisdiction"], "Palm Beach")
            if e["quote"]["matched_term"]: s.assertIn(e["quote"]["matched_term"].lower(), e["quote"]["text"].lower())
        drafts = [e for e in d["evidence"] if e["status"] == "draft"]; s.assertTrue(drafts and all("draft" in (e["version"] or "") for e in drafts))
        cur = [e for e in d["evidence"] if e["kind"] == "official_source" and e["status"] != "draft"]; s.assertTrue(all(e["authority"] and e["version"] is not None for e in cur))
        s.assertTrue(all(e["review"] == "not reviewed by a human" for e in d["evidence"]))
if __name__ == "__main__": unittest.main()
