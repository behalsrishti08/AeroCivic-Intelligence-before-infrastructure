"""Coordination engine: graph, impact, conflicts, action register, persistence + audit chain. Offline."""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import stakeholders as SH, coordination as CO
T = CO.T; LAB = L.Lab()
def B(j="Palm Beach", a=None): return SH.build(LAB.ctx, j, a or dict(pads=2), "pad", None)
class Coord(unittest.TestCase):
    def test_graph_has_documented_sequence(self):
        g = CO.graph(B()); ids = {n["id"] for n in g["nodes"]}
        for e in g["edges"]: self.assertIn(e["source"], ids); self.assertIn(e["target"], ids); self.assertIn(e["basis"], ("documented", "derived", "hypothesis"))
        seq = [e for e in g["edges"] if e["source"] == "land-use" and e["target"] == "state-site-approval"]
        self.assertTrue(seq and seq[0]["basis"] == "documented" and seq[0]["sources"])
        self.assertTrue(all(e["sources"] for e in g["edges"] if e["basis"] == "documented"))
        self.assertTrue(all(not e.get("sources") for e in g["edges"] if e["basis"] == "hypothesis"))
    def test_conflicts_labelled_and_sourced(self):
        cs = CO.conflicts(B()); self.assertTrue(any(c["id"] == "fed-state-traffic-pattern" for c in cs))
        for c in cs: self.assertIn("not a finding", c["status"]) ; self.assertTrue(c["limits"] or c["basis"] == "derived")
        for c in cs:
            if c["basis"] == "documented": self.assertTrue(c["sources"])
    def test_impact_pads_touches_issues_and_stakeholders(self):
        r = CO.impact(LAB.ctx, "Palm Beach", dict(pads=1), dict(pads=4), "pad", "pad")
        self.assertEqual(r["changed"], ["pads"]); self.assertTrue(r["issues_touched"]); self.assertEqual(r["determination"], "none")
        self.assertGreaterEqual(sum(1 for v in r["stakeholders_affected"].values() if v), 2)
    def test_impact_no_change_is_empty(self):
        r = CO.impact(LAB.ctx, "Palm Beach", dict(pads=2), dict(pads=2), "pad", "pad"); self.assertEqual(r["issues_touched"], [])
    def test_impact_jurisdiction_change(self):
        r = CO.impact(LAB.ctx, "Orlando", dict(pads=2), dict(pads=2), "pad", "pad", "Palm Beach"); self.assertIn("jurisdiction", r["changed"]); self.assertTrue(any(i["issue_id"] == "land-use" for i in r["issues_touched"]))
    def test_register_never_assigns(self):
        a = CO.register(B()); self.assertTrue(a)
        for x in a: self.assertIsNone(x["assigned_to"]); self.assertEqual(x["status"], "open"); self.assertEqual(x["review"], "unreviewed"); self.assertIn("Suggested", x["assignment_note"])
    def test_persistence_audit_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            st = CO.Store(d, clock=iter(range(1000, 2000)).__next__); b = B(); sc = dict(jurisdiction="Palm Beach", assumptions=dict(pads=2), component="pad", location=None)
            inv = st.save("Test run", sc, b["sha256"], CO.register(b)); self.assertTrue(st.verify(inv["id"])["ok"]); self.assertEqual(inv["human_review"], "unreviewed")
            aid = inv["actions"][0]["id"]; r = st.review(inv["id"], aid, status="in_discussion", review="reviewed", note="checked", reviewer="A. Planner")
            self.assertEqual(r["human_review"], "partially reviewed"); self.assertEqual(len(r["audit"]), 2); self.assertTrue(st.verify(inv["id"])["ok"])
            self.assertEqual(st.list()[0]["actions"], len(inv["actions"]))
            raw = json.loads((Path(d) / f"{inv['id']}.json").read_text()); raw["audit"][1]["detail"]["note"] = "edited"; (Path(d) / f"{inv['id']}.json").write_text(json.dumps(raw))
            self.assertFalse(st.verify(inv["id"])["ok"])
    def test_validation_and_path_safety(self):
        with tempfile.TemporaryDirectory() as d:
            st = CO.Store(d)
            for bad in ("../x", "a/b", "", None, 5, "x" * 50): self.assertRaises(T.ToolError, st.load, bad)
            self.assertRaises(T.ToolError, st.save, "", {}, "h", [])
            inv = st.save("n", dict(jurisdiction="Palm Beach", assumptions=None, component=None, location=None), "h", CO.register(B()))
            self.assertRaises(T.ToolError, st.review, inv["id"], "nope")
            self.assertRaises(T.ToolError, st.review, inv["id"], inv["actions"][0]["id"], status="bogus")
    def test_compare_detects_changes(self):
        with tempfile.TemporaryDirectory() as d:
            st = CO.Store(d); mk = lambda n, j, a: st.save(n, dict(jurisdiction=j, assumptions=a, component="pad", location=None), "h", [])
            a = mk("A", "Palm Beach", dict(pads=2)); b = mk("B", "Orlando", dict(pads=2))
            c = CO.compare(LAB.ctx, a, b); self.assertIn("jurisdiction", c["scenario_changes"]); self.assertEqual(c["determination"], "none"); self.assertFalse(c["same_brief"])
    def test_server_methods(self):
        r = LAB.coordination(dict(jurisdiction="Palm Beach", assumptions=dict(pads=3), component="pad", before=dict(pads=1)))
        self.assertTrue(r["graph"]["edges"] and r["actions"] and "impact" in r)
        self.assertRaises(L.T.ToolError, LAB.coordination, dict(jurisdiction="Atlantis"))
class Intel(unittest.TestCase):
    def test_sections_independent_when_local_code_missing(self):
        b = SH.build(LAB.ctx, "Polk County", dict(pads=2), "pad", None, geo=dict(resolution=dict(status="resolved", applicable_local="Polk County", county="Polk County"), basis="resolved_by_boundary", override=None, facts=[]))
        r = CO.component_intel(b, "pad"); S = r["sections"]; self.assertEqual(set(S), {"suntrax", "faa", "fdot", "local"})
        self.assertEqual(S["local"]["local_code_evidence"], []); self.assertTrue(any("Polk County" in g for g in S["local"]["evidence_gaps"]))
        for k in ("suntrax", "faa", "fdot"):
            self.assertTrue(S[k]["official_sources"], k); self.assertTrue(S[k]["unresolved_questions"], k); self.assertTrue(S[k]["next_actions"], k)
            self.assertFalse(any("Polk County" in g for g in S[k]["evidence_gaps"]), k); self.assertTrue(all(m["what"] and "captured local" not in m["what"].lower() for m in S[k]["missing"]))
        self.assertEqual(S["local"]["state"], "identified_sources_only"); self.assertEqual(r["determination"][:5], "none:")
    def test_every_component_has_all_four_sections(self):
        for c in CO.I.COMPONENTS:
            r = CO.component_intel(B(a=dict(pads=1)), c) if False else CO.component_intel(SH.build(LAB.ctx, "Palm Beach", None, c, None), c); self.assertEqual(len(r["sections"]), 4, c)
    def test_server_endpoint_and_impact(self):
        r = LAB.component_intel(dict(component="terminal", jurisdiction="Palm Beach", assumptions=dict(terminal=True), before=dict(terminal=False)))
        self.assertEqual(r["impact"]["changed"], ["terminal"]); self.assertRaises(L.T.ToolError, LAB.component_intel, dict(component="nope", jurisdiction="Palm Beach"))

class AcceptanceDefects(unittest.TestCase):
    """Regressions for defects found in real-browser acceptance."""
    @classmethod
    def setUpClass(c):
        import tempfile
        c.tmp = tempfile.mkdtemp(); c.old = L.INV_DIR; L.INV_DIR = Path(c.tmp); c.lab = L.Lab()
    @classmethod
    def tearDownClass(c): L.INV_DIR = c.old
    def test_1_saved_investigation_lists_resolved_jurisdiction(self):
        d = self.lab.inv_save(dict(name="t", location=dict(lat=28.10376, lon=-81.88522), assumptions=dict(pads=2)))
        self.assertEqual(d["scenario"]["resolved_jurisdiction"], "Polk County")
        self.assertEqual(self.lab.inv_op("list", {})["investigations"][0]["jurisdiction"], "Polk County")
    def test_2_review_returns_fresh_audit_count(self):
        d = self.lab.inv_save(dict(name="t2", location=dict(lat=28.10376, lon=-81.88522))); a = d["actions"][0]["id"]
        r = self.lab.inv_op("review", dict(id=d["id"], action_id=a, status="in_discussion", review="reviewed", reviewer=""))
        self.assertEqual(r["audit_verified"], dict(events=2, ok=True)); self.assertEqual(r["investigation"]["actions"][0]["status"], "in_discussion")
    def test_3_schematic_message_guarded_in_ui_source(self):
        src = (Path(__file__).resolve().parents[1] / "web" / "workbench.js").read_text()
        i = src.index("Nearest schematic jurisdiction centre"); self.assertIn('S.geo.status === "resolved"', src[i - 160:i])
        self.assertIn("auditline-", src)   # source-level check only; the real-browser recheck is listed in the ledger
    def test_4_zero_pages_yield_acquisition_actions(self):
        b = SH.build(self.lab.ctx, "Polk County", None, None, dict(lat=28.10376, lon=-81.88522), self.lab.policy(None, dict(lat=28.10376, lon=-81.88522), None)[1])
        for r in b["matrix"]:
            if not r["captured_evidence"]: self.assertFalse(any(a.startswith("Read the retrieved") for a in r["next_actions"]), r["id"])
        self.assertTrue(any(a.startswith("Obtain the current Polk County code text") for r in b["matrix"] for a in r["next_actions"]))
        pb = SH.build(self.lab.ctx, "Palm Beach", None)
        self.assertTrue(any(a.startswith("Read the retrieved") for r in pb["matrix"] if r["captured_evidence"] for a in r["next_actions"]))
if __name__ == "__main__": unittest.main()
