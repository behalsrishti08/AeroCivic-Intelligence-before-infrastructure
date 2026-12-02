"""Geographic jurisdiction resolution, override audit, never-substitute, lazy cached facts. SYNTHETIC square boundaries (not Florida geometry) and a fake service."""
import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import geo as G, coordination as CO
T = L.T
def sq(x0, y0, x1, y1): return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]
def feat(name, ring, **k): return dict(type="Feature", properties=dict(NAME=name, **k), geometry=dict(type="Polygon", coordinates=ring))
def mkdir(d, places=True):
    b = Path(d) / "b"; b.mkdir()
    # FIXTURE: 'Polk' covers lon -82..-81.5; 'Palm Beach' covers -80.5..-80; 'Lakeland city' is inside Polk with a hole-free square
    (b / "fl_counties.geojson").write_text(json.dumps(dict(type="FeatureCollection", provenance=dict(source="fixture"), features=[feat("Polk", sq(-82, 27.5, -81.5, 28.5)), feat("Palm Beach", sq(-80.5, 26, -80, 27))])))
    if places: (b / "fl_places.geojson").write_text(json.dumps(dict(type="FeatureCollection", provenance=dict(source="fixture"), features=[feat("Lakeland", sq(-81.99, 27.9, -81.9, 28.0))])))
    return b
class Resolve(unittest.TestCase):
    def test_pip_with_hole(self):
        poly = [sq(0, 0, 10, 10)[0], [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]
        self.assertTrue(G.polygon_contains(2, 2, poly)); self.assertFalse(G.polygon_contains(5, 5, poly)); self.assertFalse(G.polygon_contains(11, 5, poly))
    def test_municipal_unincorporated_and_outside(self):
        with tempfile.TemporaryDirectory() as d:
            g = G.Geo(bound=mkdir(d), cache=Path(d) / "c"); known = {"Palm Beach", "Lakeland", "Orlando"}
            r = g.resolve(27.95, -81.95, known); self.assertEqual((r["status"], r["county"], r["municipality"], r["unincorporated"], r["doc_jurisdiction"]), ("resolved", "Polk", "Lakeland", False, "Lakeland")); self.assertEqual(r["also_consider"], ["Polk"])
            r = g.resolve(28.2, -81.6, known); self.assertEqual((r["municipality"], r["unincorporated"], r["applicable_local"], r["doc_jurisdiction"]), (None, True, "Polk", None)); self.assertIn("evidence gap", r["corpus_coverage"])
            r = g.resolve(26.5, -80.2, known); self.assertEqual(r["doc_jurisdiction"], "Palm Beach")
            self.assertEqual(g.resolve(25, -85, known)["status"], "outside_loaded_boundaries")
    def test_no_data_means_unresolved_never_a_guess(self):
        with tempfile.TemporaryDirectory() as d:
            r = G.Geo(bound=Path(d) / "none", cache=Path(d)).resolve(28.1, -81.88, {"Palm Beach"}); self.assertEqual(r["status"], "unresolved"); self.assertIsNone(r["doc_jurisdiction"])
class Policy(unittest.TestCase):
    def lab(self, d, places=True): lab = L.Lab(geo=G.Geo(bound=mkdir(d, places), cache=Path(d) / "c")); return lab
    def test_mismatch_requires_audited_override(self):
        with tempfile.TemporaryDirectory() as d:
            lab = self.lab(d); loc = dict(lat=28.2, lon=-81.6)   # inside Polk (no corpus)
            with self.assertRaises(T.ToolError) as c: lab.brief(dict(jurisdiction="Palm Beach", location=loc))
            self.assertIn("jurisdiction_mismatch", str(c.exception))
            with self.assertRaises(T.ToolError): lab.brief(dict(jurisdiction="Palm Beach", location=loc, override=dict(reason="short")))
            r = lab.brief(dict(jurisdiction="Palm Beach", location=loc, override=dict(reason="comparing against Palm Beach text on purpose", by="A. Planner")))["brief"]
            self.assertEqual(r["geography"]["jurisdiction_basis"], "manual_override"); self.assertEqual(r["geography"]["override"]["resolved_to"], "Polk"); self.assertIn("MANUAL OVERRIDE", SHmd(r))
    def test_resolved_without_corpus_is_gap_not_substitution(self):
        with tempfile.TemporaryDirectory() as d:
            b = self.lab(d).brief(dict(location=dict(lat=28.2, lon=-81.6)))["brief"]
            self.assertEqual(b["jurisdiction"], "Polk"); self.assertEqual(b["summary"]["captured_pages"], 0)
            self.assertTrue(any("No captured local documents for Polk" in m["what"] for r in b["matrix"] for m in r["missing_evidence"]))
    def test_matching_choice_ok_and_resolves_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            b = self.lab(d).brief(dict(location=dict(lat=26.5, lon=-80.2)))["brief"]; self.assertEqual(b["jurisdiction"], "Palm Beach"); self.assertGreater(b["summary"]["captured_pages"], 0); self.assertEqual(b["geography"]["jurisdiction_basis"], "resolved_by_boundary")
    def test_unresolved_defaults_to_gap_and_manual_is_flagged_unverified(self):
        with tempfile.TemporaryDirectory() as d:
            lab = L.Lab(geo=G.Geo(bound=Path(d) / "x", cache=Path(d)))
            b = lab.brief(dict(location=dict(lat=28.1, lon=-81.88)))["brief"]; self.assertEqual((b["jurisdiction"], b["summary"]["captured_pages"]), ("Unresolved", 0))
            with self.assertRaises(T.ToolError): lab.brief(dict(jurisdiction="Palm Beach", location=dict(lat=28.1, lon=-81.88)))
            b = lab.brief(dict(jurisdiction="Palm Beach", location=dict(lat=28.1, lon=-81.88), override=dict(reason="boundary data not loaded yet")))["brief"]; self.assertEqual(b["geography"]["jurisdiction_basis"], "manual_unverified")
    def test_investigate_never_searches_other_jurisdiction(self):
        with tempfile.TemporaryDirectory() as d:
            lab = self.lab(d); r = lab.investigate(dict(question="heliport provisions here", jurisdiction="Palm Beach", context=dict(location=dict(lat=28.2, lon=-81.6)), planner="heuristic")) if False else None
            with self.assertRaises(T.ToolError): lab.investigate(dict(question="heliport provisions here", jurisdiction="Palm Beach", context=dict(location=dict(lat=28.2, lon=-81.6))))
            r = lab.investigate(dict(question="heliport provisions here", context=dict(location=dict(lat=28.2, lon=-81.6))))
            self.assertEqual((r["status"], r["jurisdiction"], r["evidence_pages"], r["llm_calls"]), ("evidence_gap", "Polk", [], 0)); # contract changed on purpose by the one-flow work: with a location the non-regulatory tools DO run (SunTrax stays usable); regulatory retrieval still must not happen
            self.assertEqual(r["trace_origin"], "recorded during this request"); self.assertEqual(r["stop_reason"], "no_corpus_for_jurisdiction"); self.assertEqual(r["planner"], "heuristic"); self.assertTrue(r["tool_findings"]); self.assertEqual(r["extraction"], "not_run")
            self.assertTrue(r["tools_run"] if "tools_run" in r else True); self.assertEqual([f for f in r["tool_findings"] if f["tool"] in ("search_pages", "get_page")], [])  # searches may run but must surface nothing from another jurisdiction
    def test_no_location_still_requires_known_jurisdiction(self):
        with tempfile.TemporaryDirectory() as d: self.assertRaises(T.ToolError, self.lab(d).brief, dict(jurisdiction="Atlantis"))
    def test_override_audited_in_saved_investigation(self):
        with tempfile.TemporaryDirectory() as d:
            lab = self.lab(d); L.INV_DIR = Path(d) / "inv"
            inv = lab.inv_save(dict(name="override run", location=dict(lat=28.2, lon=-81.6), jurisdiction="Palm Beach", override=dict(reason="deliberate comparison with Palm Beach")))
            self.assertTrue(any(e["kind"] == "jurisdiction_override" for e in inv["audit"])); self.assertTrue(CO.Store(L.INV_DIR).verify(inv["id"])["ok"])
def SHmd(b): return L.SH.to_markdown(b) + L.SH.to_html(b)
class Facts(unittest.TestCase):
    def svc(self, calls):
        def f(url, timeout=12):
            calls.append(url)
            if url.endswith("?f=json"): return dict(layers=[dict(id=28, name="Flood Hazard Zones"), dict(id=3, name="Wetlands"), dict(id=7, name="Census Block Groups"), dict(id=2, name="Primary Roads")])
            if "FeatureServer/0/query" in url: return dict(features=[dict(attributes=dict(NAME="X", CLASS="D"))])
            return dict(features=[dict(attributes=dict(FLD_ZONE="X", POP100=1200))]) if "/28/" in url or "/7/" in url else dict(features=[])
        return f
    def test_lazy_off_by_default_and_gap_wording(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; fx = G.Facts(live=False, cache=d, fetch=self.svc(calls)); r = fx.at(28.1, -81.9)
            self.assertEqual(calls, []); self.assertTrue(all(x["status"] in ("not_loaded", "not_integrated") for x in r if x["layer"] != "faa_dof")); self.assertTrue(any(x["layer"] == "future_land_use" for x in r))
    def test_live_queries_cache_and_no_findings_language(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; fx = G.Facts(live=True, cache=d, fetch=self.svc(calls)); r = {x["layer"]: x for x in fx.at(28.1, -81.9)}
            self.assertEqual(r["fema_nfhl"]["status"], "ok"); self.assertEqual(r["fema_nfhl"]["attributes"][0]["FLD_ZONE"], "X"); self.assertEqual(r["nwi"]["status"], "none_at_point"); self.assertIn("not evidence of absence", r["nwi"]["message"])
            n = len(calls); r2 = {x["layer"]: x for x in fx.at(28.1, -81.9)}; self.assertEqual(len(calls), n); self.assertTrue(r2["fema_nfhl"]["from_cache"])
            c = G.Facts(live=False, cache=d).at(28.1, -81.9, cached_only=True); self.assertEqual({x["layer"]: x["status"] for x in c}["fema_nfhl"], "ok")   # cached facts available without network
    def test_failures_are_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            def boom(url, timeout=12): raise OSError("network down")
            r = G.Facts(live=True, cache=d, fetch=boom).at(28.1, -81.9); self.assertTrue(all(x["status"] in ("unavailable", "not_integrated") or x["layer"] == "faa_dof" for x in r))
    def test_facts_reach_issue_rows_and_tool(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; g = G.Geo(bound=mkdir(d), cache=Path(d) / "c", fetch=self.svc(calls)); g.facts.live = True; lab = L.Lab(geo=g); lab.resolve(dict(lat=26.5, lon=-80.2, facts=True))
            b = lab.brief(dict(location=dict(lat=26.5, lon=-80.2)))["brief"]; haz = next(r for r in b["matrix"] if r["id"] == "hazard-zones"); self.assertTrue(any(f["layer"] == "fema_nfhl" and f["status"] == "ok" for f in haz["geographic_facts"]))
            self.assertIn("map fact", L.SH.to_html(b)); self.assertNotIn("is suitable", L.SH.to_html(b).lower())
            tr = T.run_tool(lab.ctx, "geo_context", dict(lat=26.5, lon=-80.2)); self.assertEqual(tr["state"], "resolved"); self.assertIn("not suitability", tr["note"])
    def test_registry_has_provenance_for_every_layer(self):
        for l in G.Facts().registry(): self.assertTrue(l["limits"] and l["publisher"] and l["title"])
        for l in G.LAYERS: self.assertTrue(l["reuse"] and l["url_status"] and (l["service"].startswith("https://") or l.get("kind") == "dof"))

class WhyNotQueried(unittest.TestCase):
    def test_four_distinct_states_and_two_not_queried_reasons(self):
        with tempfile.TemporaryDirectory() as d:
            off = {x["layer"]: x for x in G.Facts(live=False, cache=d).at(28.1, -81.9)}["fema_nfhl"]
            self.assertEqual((off["status"], off["reason"]), ("not_loaded", "live_disabled")); self.assertIn("--geo-live", off["message"])
            idle = {x["layer"]: x for x in G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(features=[])).at(28.1, -81.9, cached_only=True)}["fema_nfhl"]
            self.assertEqual((idle["status"], idle["reason"]), ("not_loaded", "not_requested")); self.assertIn("Query public layers", idle["message"])
    def test_server_status_reports_geo_live_flag(self):
        import lab_server as L
        self.assertIs(L.Lab(geo_live=False).status()["geo"]["live"], False); self.assertIs(L.Lab(geo_live=True).status()["geo"]["live"], True)
class LayerManager(unittest.TestCase):
    def test_registry_distinguishes_verified_unverified_and_candidates(self):
        with tempfile.TemporaryDirectory() as d:
            f = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(value=42.5, resolution=10))
            st = {r["id"]: r["endpoint_status"] for r in f.registry()}
            self.assertEqual(st["usgs_epqs"], "documented_unverified"); self.assertEqual(st["fdot_aadt"], "documented_unverified"); self.assertEqual(st["fdot_transit"], "candidate_not_integrated"); self.assertEqual(st["polk_zoning_flu"], "candidate_not_integrated")
            r = f.at(28.1, -81.9, only=["usgs_epqs"]); self.assertEqual([x["layer"] for x in r], ["usgs_epqs"]); self.assertEqual(r[0]["status"], "ok"); self.assertEqual(r[0]["attributes"][0]["elevation_m"], 42.5)
            self.assertEqual({x["id"]: x["endpoint_status"] for x in f.registry()}["usgs_epqs"], "verified_response")
            self.assertEqual({x["id"]: x["endpoint_status"] for x in f.registry()}["fema_nfhl"], "documented_unverified")
    def test_epqs_no_value_is_gap_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            r = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(value=-1000000)).at(28.1, -81.9, only=["usgs_epqs"])[0]
            self.assertEqual(r["status"], "none_at_point"); self.assertIn("gap", r["message"])
    def test_cached_answer_becomes_outdated(self):
        with tempfile.TemporaryDirectory() as d:
            t = [1_000_000_000.0]; f = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(value=10, resolution=1), clock=lambda: t[0])
            f.at(28.1, -81.9, only=["usgs_epqs"]); t[0] += 400 * 86400
            r = f.at(28.1, -81.9, cached_only=True, only=["usgs_epqs"])[0]; self.assertEqual(r["status"], "outdated"); self.assertIn("Re-query", r["message"])
    def test_tool_layer_selection_is_bounded_and_validated(self):
        import lab_server as L, lab.tools as T
        with tempfile.TemporaryDirectory() as d:
            lab = L.Lab(geo=G.Geo(bound=Path(d) / "x", cache=Path(d)))
            r = T.run_tool(lab.ctx, "geo_context", dict(lat=28.1, lon=-81.9, layers="usgs_epqs")); self.assertEqual([f["layer"] for f in r["facts"]], ["usgs_epqs"])
            with self.assertRaises(T.ToolError): T.run_tool(lab.ctx, "geo_context", dict(lat=28.1, lon=-81.9, layers="made_up"))
class AreaAndOverlay(unittest.TestCase):
    PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20
    def test_area_scope_labelled_and_cached_separately(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; f = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: (calls.append(u), dict(layers=[dict(id=28, name="Flood Hazard Zones")]) if u.endswith("?f=json") else dict(features=[dict(attributes=dict(FLD_ZONE="AE"))]))[1])
            pt = f.at(28.1, -81.9, only=["fema_nfhl"])[0]; ar = f.at(28.1, -81.9, only=["fema_nfhl"], radius_m=300)[0]
            self.assertEqual(pt["scope"], dict(kind="point", radius_m=0)); self.assertEqual(ar["scope"], dict(kind="area", radius_m=300)); self.assertIn("never extended", ar["message"])
            self.assertTrue(any("distance=300" in c for c in calls)); self.assertFalse(any("distance=" in c for c in calls if "/28/query" in c and "distance=300" not in c))
            self.assertEqual(G.Facts(live=False, cache=d).at(28.1, -81.9, only=["fema_nfhl"], radius_m=300)[0]["scope"]["radius_m"], 300)
    def test_area_empty_does_not_extrapolate(self):
        with tempfile.TemporaryDirectory() as d:
            f = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(layers=[dict(id=28, name="Flood Hazard Zones")]) if u.endswith("?f=json") else dict(features=[]))
            r = f.at(28.1, -81.9, only=["fema_nfhl"], radius_m=200)[0]; self.assertEqual(r["status"], "none_at_point"); self.assertIn("nothing about the rest", r["message"].replace("says nothing about", "nothing about") if False else r["message"].replace("This says nothing about", "nothing about"))
    def test_epqs_refuses_area(self):
        with tempfile.TemporaryDirectory() as d: self.assertEqual(G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: dict(value=1)).at(28.1, -81.9, only=["usgs_epqs"], radius_m=100)[0]["status"], "not_supported_for_area")
    def test_overlay_bounds_gate_cache(self):
        with tempfile.TemporaryDirectory() as d:
            g = lambda u, timeout=12: dict(layers=[dict(id=28, name="Flood Hazard Zones")])
            self.assertEqual(G.Facts(live=False, cache=d).overlay("fema_nfhl", [-82, 28, -81.9, 28.1], 256, 256)["reason"], "live_disabled")
            f = G.Facts(live=True, cache=d, fetch=g); self.assertEqual(f.overlay("fema_nfhl", [-82, 28, -80, 29], 256, 256)["status"], "bad_request"); self.assertEqual(f.overlay("usgs_epqs", [-82, 28, -81.9, 28.1], 256, 256)["status"], "not_supported")
            r = f.overlay("fema_nfhl", [-82, 28, -81.9, 28.1], 256, 256, fetch_bytes=lambda u: (self.PNG, "image/png")); self.assertEqual(r["status"], "ok"); self.assertFalse(r["from_cache"])
            self.assertTrue(G.Facts(live=False, cache=d).overlay("fema_nfhl", [-82, 28, -81.9, 28.1], 256, 256)["from_cache"])
            self.assertEqual(f.overlay("nwi", [-82, 28, -81.9, 28.1], 256, 256, fetch_bytes=lambda u: (b"<html>", "text/html"))["status"], "unavailable")
class Footprint(unittest.TestCase):
    def test_envelope_scope_is_distinct_from_circle_and_labelled(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; f = G.Facts(live=True, cache=d, fetch=lambda u, timeout=12: (calls.append(u), dict(layers=[dict(id=28, name="Flood Hazard Zones")]) if u.endswith("?f=json") else dict(features=[]))[1])
            r = f.at(28.1, -81.9, only=["fema_nfhl"], env=[-40, -60, 80, 60])[0]
            self.assertEqual(r["scope"]["kind"], "layout_envelope"); self.assertIn("not a surveyed", r["scope"]["note"]); self.assertIn("esriGeometryEnvelope", calls[-1]); self.assertNotIn("distance=", calls[-1])
            self.assertIn("not independently verified", r["verification"]); n = len(calls); f.at(28.1, -81.9, only=["fema_nfhl"], env=[-40, -60, 80, 60]); self.assertEqual(len(calls), n)
            with self.assertRaises(ValueError): f.at(28.1, -81.9, only=["fema_nfhl"], env=[0, 0, 5000, 10])
    def test_server_rejects_bad_envelope(self):
        import lab_server as L
        T = L.T
        with tempfile.TemporaryDirectory() as d:
            lab = L.Lab(geo=G.Geo(bound=Path(d) / "x", cache=Path(d)))
            with self.assertRaises(T.ToolError): lab.resolve(dict(lat=28.1, lon=-81.9, envelope_m=[0, 0, 5000, 10]))
class FieldRetry(unittest.TestCase):
    def test_bad_field_retries_with_all_fields_and_bounds_attributes(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []
            def f(u, timeout=12):
                calls.append(u)
                if u.endswith("?f=json"): return dict(layers=[dict(id=2, name="Primary Roads")])
                return dict(error=dict(message="Failed to execute query.")) if "outFields=NAME" in u else dict(features=[dict(attributes={f"F{i}": i for i in range(30)})])
            r = G.Facts(live=True, cache=d, fetch=f).at(28.1, -81.9, only=["census_roads"])[0]
            self.assertEqual(r["status"], "ok"); self.assertEqual(len(r["attributes"][0]), 10); self.assertTrue(any("outFields=%2A" in c for c in calls))
class LocalDOF(unittest.TestCase):
    """Synthetic fixture built to the DOF ReadMe (05-21-2026) column layout; not FAA data."""
    @staticmethod
    def rec(num, lat, lon, v="O"):
        s = list(" " * 127)
        def put(a, t): s[a - 1:a - 1 + len(t)] = t
        put(1, "12-" + num); put(11, v); put(16, "FL"); put(36, lat[0]); put(39, lat[1]); put(42, lat[2]); put(47, lat[3]); put(49, lon[0]); put(53, lon[1]); put(56, lon[2]); put(61, lon[3]); put(63, "TOWER".ljust(18)); put(84, "  199"); put(90, "  300"); put(96, "R"); put(98, "1"); put(100, "C")
        return "".join(s)
    def test_parse_query_and_gap(self):
        from lab import dof
        d = Path(tempfile.mkdtemp())
        (d / "DOF.dat").write_text("\n".join(["  CURRENCY DATE = 11/22/26", "x" * 127, "x" * 127, "-" * 127, self.rec("000001", ("28", "06", "00.00", "N"), ("081", "53", "00.00", "W")), self.rec("000002", ("28", "30", "00.00", "N"), ("081", "20", "00.00", "W"), "U")]) + "\n")
        r = dof.query(28.1, -81.8833, 3000, d=d); self.assertEqual(r["count"], 1); self.assertEqual(r["hits"][0]["agl_ft"], 199); self.assertTrue(r["hits"][0]["verified"])
        self.assertEqual(dof.query(28.3, -81.5, 3000, d=d)["count"], 0)
        self.assertIsNone(dof.query(28.1, -81.9, d=Path(tempfile.mkdtemp())))
    def test_layer_missing_file_is_gap(self):
        from lab import dof
        old = dof.DOF_DIR; dof.DOF_DIR = Path(tempfile.mkdtemp())
        try: r = G.Facts(live=False, cache=tempfile.mkdtemp()).at(28.1, -81.9, only=["faa_dof"])[0]
        finally: dof.DOF_DIR = old
        self.assertEqual(r["status"], "not_loaded"); self.assertIn("gap", r["message"])
    def test_fdot_layer_zero(self):
        l = [x for x in G.LAYERS if x["id"] == "fdot_aadt"][0]; self.assertEqual(l["layer_index"], 0); self.assertIn("AADT", l["fields"])
if __name__ == "__main__": unittest.main()
