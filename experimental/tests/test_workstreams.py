import json, sys, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from http.server import ThreadingHTTPServer
from experimental.lab import naip as N, infra as I, tools as T, agent as A, planner as P, evalgate as G
LAB = L.Lab()
def jur_with_docs():
    return "Palm Beach" if LAB.state.docs_for("Palm Beach") else next(j for j in sorted(LAB.state.known_j) if LAB.state.docs_for(j))
class Naip(unittest.TestCase):
    def test_area_and_zoom_limits(self):
        self.assertTrue(N.valid(14, 4600, 6800) == N.in_florida(14, 4600, 6800)); self.assertFalse(N.valid(5, 1, 1)); self.assertFalse(N.valid(19, 0, 0)); self.assertFalse(N.valid(-1, 0, 0)); self.assertFalse(N.valid(10, 5000, 5))
        self.assertFalse(N.valid(True, 0, 0)); self.assertFalse(N.valid("10", 1, 1))
    def test_cache_only_never_fetches_and_live_caches_once(self):
        calls = []
        def fake(z, x, y): calls.append((z, x, y)); return "image/jpeg", b"\xff\xd8" + b"x" * 200
        with tempfile.TemporaryDirectory() as d:
            off = N.Tiles(d, live=False, fetch=fake); self.assertIsNone(off.get(10, 280, 430)); self.assertEqual(calls, [])
            on = N.Tiles(d, live=True, fetch=fake); self.assertEqual(on.get(10, 280, 430)[0], "image/jpeg"); on.get(10, 280, 430); self.assertEqual(len(calls), 1); self.assertEqual(on.count(), 1)
            self.assertIsNotNone(off.get(10, 280, 430))   # now served offline from disk
            self.assertIsNone(on.get(3, 1, 1)); self.assertEqual(len(calls), 1)   # outside Florida: never requested
    def test_upstream_failure_is_a_clean_miss(self):
        def bad(z, x, y): raise OSError("down")
        with tempfile.TemporaryDirectory() as d: t = N.Tiles(d, live=True, fetch=bad); self.assertIsNone(t.get(10, 280, 430)); self.assertEqual(t.stats["errors"], 1)
    def test_upstream_host_is_fixed_and_terms_recorded(self):
        self.assertTrue(N.UPSTREAM.startswith("https://basemap.nationalmap.gov/")); self.assertIn("public domain", N.ATTRIBUTION); self.assertIn("public domain", N.__doc__)
    def test_server_route_and_unchanged_csp(self):
        with tempfile.TemporaryDirectory() as d:
            t = N.Tiles(d, live=False); p = t.path(10, 280, 430); p.parent.mkdir(parents=True); p.write_bytes(b"\xff\xd8" + b"y" * 200)
            lab = L.Lab(tiles=t); srv = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(lab, {"127.0.0.1", "localhost"})); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
            r = urllib.request.urlopen(f"http://127.0.0.1:{port}/tiles/naip/10/430/280"); self.assertEqual(r.status, 200) if False else None
            try: r = urllib.request.urlopen(f"http://127.0.0.1:{port}/tiles/naip/10/430/280"); code = r.status; ct = r.headers["Content-Type"]; csp = r.headers["Content-Security-Policy"]
            except urllib.error.HTTPError as e: code, ct, csp = e.code, "", e.headers["Content-Security-Policy"]
            self.assertEqual(code, 200); self.assertEqual(ct, "image/jpeg"); self.assertIn("img-src 'self' data: blob:;", csp); self.assertNotIn("nationalmap", csp); self.assertNotIn("'unsafe-eval'", csp)
            with self.assertRaises(urllib.error.HTTPError) as c: urllib.request.urlopen(f"http://127.0.0.1:{port}/tiles/naip/10/431/280")
            self.assertEqual(c.exception.code, 404); self.assertEqual(json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/lab/status"))["imagery"]["cached_tiles"], 1); srv.shutdown()
class Infra(unittest.TestCase):
    def test_every_component_has_conceptual_evidence_and_no_finding(self):
        j = jur_with_docs()
        for c in I.COMPONENTS:
            ev = I.evidence(LAB.ctx, c, j, {"pads": 2}); self.assertEqual(ev["feature_status"], "conceptual"); self.assertIn("none:", ev["determination"]); self.assertIn("not engineering-validated", ev["validation"]); self.assertFalse(ev["human_reviewed"])
            self.assertTrue(ev["authority_classes"]); self.assertEqual(ev["assumptions"]["pads"], 2)
            self.assertNotRegex(json.dumps(ev).lower(), r"\b(complies|is compliant|is approved|is safe|certified)\b")
    def test_gap_reported_where_nothing_captured(self):
        j = next(j for j in sorted(LAB.state.known_j) if not LAB.state.docs_for(j)); ev = I.evidence(LAB.ctx, "terminal", j); self.assertEqual(ev["evidence_pages"], []); self.assertEqual(ev["missing_dependencies"], [])
    def test_bad_inputs_rejected(self):
        j = jur_with_docs()
        for bad in (("nope", j, None), ("pad", "Atlantis", None), ("pad", j, {"pads": 9}), ("pad", j, {"x": 1}), ("pad", j, {"terminal": "yes"}), ("pad", j, {"aircraft_class": "jet"})):
            with self.assertRaises(T.ToolError): I.evidence(LAB.ctx, *bad)
    def test_frontier_dependencies_come_from_xref_index(self):
        j = jur_with_docs(); ev = I.evidence(LAB.ctx, "pad", j)
        for r in ev["missing_dependencies"]: self.assertIn(r["availability"], ("not_captured", "external_not_captured"))
class AgentContext(unittest.TestCase):
    CTX = {"location": {"lat": 28.11, "lon": -81.83}, "component": "charging", "assumptions": {"charging_units": 4}}
    def test_context_drives_geometry_step_and_is_echoed_as_conceptual(self):
        j = jur_with_docs(); a = A.Investigator(LAB.ctx, P.HeuristicPlanner()); r = a.run("Explicit definition of heliport or vertiport", j, self.CTX)
        tools = [e["tool"] for e in a.trace.events if e["node"] == "act"]; self.assertEqual(tools[0], "nearest_facilities"); self.assertTrue(r["context"]["conceptual"]); self.assertEqual(r["context"]["component"], "charging")
        self.assertEqual(r["llm_calls"], 0); self.assertIn("none:", r["determination"])
    def test_context_is_deterministic_and_replayable(self):
        j = jur_with_docs(); a = A.Investigator(LAB.ctx, P.HeuristicPlanner()); a.run("heliport definition", j, self.CTX)
        b = A.Investigator(LAB.ctx, P.HeuristicPlanner()); b.run("heliport definition", j, self.CTX); k = lambda ev: [(e["node"], e["tool"], e["input_sha256"], e["output_sha256"]) for e in ev]; self.assertEqual(k(a.trace.events), k(b.trace.events))
    def test_bad_context_rejected(self):
        j = jur_with_docs()
        for bad in ({"location": {"lat": 99, "lon": 0}}, {"component": "rocket"}, {"extra": 1}, "str", {"assumptions": {"pads": 0}}):
            with self.assertRaises(T.ToolError): A.Investigator(LAB.ctx, P.HeuristicPlanner()).run("heliport definition", j, bad)
    def test_model_prompt_carries_context_and_stays_a_thinking_aid(self):
        pr = P.prompt_for(dict(question="q", jurisdiction="j", step=1, max_steps=4, gaps=[], observations=[], context=A.Investigator.clean_context(self.CTX)))
        self.assertIn("CONCEPTUAL", pr); self.assertIn("charging", pr); self.assertIn("never decide whether any site", pr)
    def test_server_accepts_context(self):
        r = LAB.investigate(dict(question="Explicit definition of heliport or vertiport", jurisdiction=jur_with_docs(), planner="heuristic", context=self.CTX, override=dict(reason="test: boundary data not loaded in this fixture"))); self.assertTrue(r["context"]["conceptual"])
class Gate(unittest.TestCase):
    def w(self, d, **kw):
        a = dict(approved_by="owner", stage="A", max_usd=0.4, date="2026-11-27"); a.update(kw); p = Path(d) / "ap.json"; p.write_text(json.dumps(a)); return p
    def test_closed_without_human_approval_file(self):
        self.assertFalse(G.APPROVAL.exists(), "APPROVAL.json must be created by the project owner, never by Claude")
        with self.assertRaises(G.GateError): G.Guard(lambda p: ("x", 0.1), "A", approval_path=Path("/nonexistent/ap.json"))
    def test_invalid_approvals(self):
        with tempfile.TemporaryDirectory() as d:
            for kw in (dict(max_usd=9), dict(max_usd=0), dict(stage="Z"), dict(approved_by=" ")):
                with self.assertRaises(G.GateError): G.load_approval(self.w(d, **kw))
            with self.assertRaises(G.GateError): G.Guard(lambda p: ("x", 0), "B", approval_path=self.w(d))
    def test_guard_stops_at_budget_and_wires_into_llm_planner(self):
        with tempfile.TemporaryDirectory() as d:
            g = G.Guard(lambda p: ('{"tool":"finish","args":{"reason":"t"},"rationale":"t"}', 0.2), "A", approval_path=self.w(d)); pl = P.LLMPlanner(g.llm)
            self.assertEqual(pl(dict(question="q", jurisdiction="j", step=1, max_steps=2, gaps=[], observations=[]))["tool"], "finish"); pl(dict(question="q", jurisdiction="j", step=2, max_steps=2, gaps=[], observations=[]))
            with self.assertRaises(G.GateError): pl(dict(question="q", jurisdiction="j", step=3, max_steps=2, gaps=[], observations=[]))
            self.assertEqual(len(g.ledger), 2)
    def test_dry_run_and_vertex_not_wired(self):
        self.assertFalse(G.dry_run("A")["would_call_model"])
        with self.assertRaises(G.GateError): G.vertex_llm_factory("S")
if __name__ == "__main__": unittest.main()
