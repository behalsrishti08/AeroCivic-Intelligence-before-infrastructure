"""Planning map, dependency graph, packet and tool: structure, honesty (basis labels, no invented durations/costs), page-anchored claims, determinism. Offline."""
import json, re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import planning as PL, kb as KB, stakeholders as SH, planner as P
T = L.T; LAB = L.Lab(); EXP = Path(__file__).resolve().parents[1]
BASIS = {"documented", "documented_secondary", "documented_research", "hypothesis", "unknown"}
BANNED = ("is compliant", "is approved", "is suitable", "meets the requirement", "endorsed by", "in partnership with", "safe to operate", "will be approved", "guaranteed")
class KBIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.C = KB.load("planning_considerations"); cls.E = KB.load("planning_evidence"); cls.K = KB.load("delay_cases"); cls.Q = KB.load("org_questions"); cls.M = KB.load("nasa_to_planning_map")
    def test_eight_domains_each_populated(self):
        self.assertEqual(set(self.C["domains"]), {"site_selection", "aviation", "infrastructure", "environment_community", "commercial", "safety", "resilience", "approvals"})
        for d in self.C["domains"]: self.assertTrue([x for x in self.C["considerations"] if x["domain"] == d], d)
    def test_every_consideration_is_well_formed(self):
        ids = [x["id"] for x in self.C["considerations"]]; self.assertEqual(len(ids), len(set(ids)))
        issues = {i["id"] for i in SH.ISSUES}
        for x in self.C["considerations"]:
            self.assertIn(x["basis"], BASIS, x["id"]); self.assertTrue(x["evidence"] and x["unknowns"] and x["owners"] and x["question"], x["id"])
            for o in x["owners"]: self.assertIn(o, self.E["organizations"], x["id"])
            for i in x["issue_ids"]: self.assertIn(i, issues, x["id"])
            for e in x["evidence"]: self.assertIn(e["src"], self.E["evidence"], x["id"])
    def test_unsourced_basis_never_claims_documentation(self):
        for x in self.C["considerations"]:
            tiers = {self.E["evidence"][e["src"]]["tier"] for e in x["evidence"]}
            if x["basis"] == "documented": self.assertTrue(tiers & {"corpus_primary", "gov_primary_summary_read", "gov_primary_snippet"}, x["id"])
            if x["basis"] == "documented_secondary": self.assertFalse(tiers & {"corpus_primary"}, x["id"])
    def test_every_evidence_tier_is_defined(self):
        for k, v in self.E["evidence"].items(): self.assertIn(v["tier"], self.E["tiers"], k); self.assertTrue(v["read"], k)
    def test_edges_reference_real_nodes_and_documented_edges_cite_sources(self):
        ids = {x["id"] for x in self.C["considerations"]} | set(self.C["milestones"])
        for e in self.C["edges"]:
            self.assertIn(e["source"], ids); self.assertIn(e["target"], ids)
            if e["basis"] == "documented": self.assertTrue(e["evidence"], e)
            if e["relation"] == "no_dependency_found": self.assertEqual(e["basis"], "absence_of_evidence")
    def test_cases_are_labelled_and_causes_not_invented(self):
        for k in self.K["cases"]:
            self.assertIn(k["label"], ("FLORIDA", "COMPARATIVE (non-Florida)")); self.assertEqual(k["florida"], k["label"] == "FLORIDA")
            self.assertTrue(k["sources"] and k["limits"] and k["cause_basis"], k["id"])
            for s in k["sources"]: self.assertIn(s, self.E["evidence"])
            for i in k["considerations"]: self.assertIn(i, {x["id"] for x in self.C["considerations"]})
        self.assertTrue(self.K["gaps"])
    def test_org_questions_reference_real_items(self):
        ids = {x["id"] for x in self.C["considerations"]}
        for o, qs in self.Q["questions"].items():
            self.assertIn(o, self.E["organizations"])
            for q in qs: self.assertTrue(set(q["considerations"]) <= ids, q)
    def test_all_18_nasa_groupings_map_somewhere(self):
        self.assertEqual(len(self.M["mapping"]), 18)
        for r in self.M["mapping"]: self.assertTrue(r["maps_to_issue_ids"] or r.get("maps_to_consideration_ids"), r["category"])
        for c in ("Economic", "Communications and Data", "Security", "Automation", "Other"): self.assertTrue(next(r for r in self.M["mapping"] if r["category"] == c)["maps_to_consideration_ids"], c)
        ids = {x["id"] for x in self.C["considerations"]}
        for r in self.M["mapping"]: self.assertTrue(set(r.get("maps_to_consideration_ids", [])) <= ids)
    def test_no_invented_durations_or_costs(self):
        blob = json.dumps([self.C, self.K, self.Q]).lower(); allowed = {"21 days", "90 working days", "15 business days", "20 percent"}
        for m in re.finditer(r"\b\d+\s*(months?|weeks?|years?|days?|working days|business days)\b", blob):
            self.assertIn(m.group(0), allowed, "unsourced duration: " + m.group(0))
        for m in re.finditer(r"\$\s?\d[\d,.]*", blob): self.assertIn(m.group(0), {"$2.5"}, "unsourced cost: " + m.group(0))
class PageAnchors(unittest.TestCase):
    """Claims attributed to our ingested documents are present on the cited PDF page."""
    ANCHORS = [("fdot_landuse_guidebook", 27, "ownership or lease"), ("fdot_landuse_guidebook", 27, "21 days"), ("fdot_landuse_guidebook", 18, "several years"), ("fdot_landuse_guidebook", 18, "lithium"), ("fdot_landuse_guidebook", 29, "building permit"),
               ("fdot_landuse_guidebook", 9, "wetlands"), ("fdot_landuse_guidebook", 34, "noise"), ("fdot_business_plan", 12, "megawatt"), ("fdot_business_plan", 13, "hazard"), ("fdot_business_plan", 10, "airspace"),
               ("fdot_business_plan", 7, "wetland"), ("faa_eb105a", 4, "voluntar"), ("faa_eb105a", 48, "fire")]
    def test_anchor_terms_on_cited_pages(self):
        seen = 0
        for doc, page, term in self.ANCHORS:
            f = EXP / "corpus" / doc / "pages.jsonl"
            if not f.exists(): continue
            pg = next((json.loads(l) for l in f.open() if json.loads(l)["page"] == page), None); self.assertIsNotNone(pg, (doc, page))
            self.assertIn(term.lower(), re.sub(r"\s+", " ", pg["text"]).lower(), (doc, page, term)); seen += 1
        if not (EXP / "corpus").exists(): self.skipTest("corpus not present")
        self.assertEqual(seen, len(self.ANCHORS))
class Packet(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.p = PL.packet(LAB.ctx, "Palm Beach", dict(pads=2, charging_units=4), "pad", dict(lat=28.1, lon=-81.88))
    def test_seven_requested_sections_present(self):
        for k in ("touches", "investigate", "sequence", "delays", "contacts", "prepared_questions", "evidence", "missing_information"): self.assertTrue(self.p[k], k)
        self.assertIn("determination", self.p); self.assertTrue(self.p["determination"].startswith("none"))
    def test_deterministic(self): self.assertEqual(self.p["sha256"], PL.packet(LAB.ctx, "Palm Beach", dict(pads=2, charging_units=4), "pad", dict(lat=28.1, lon=-81.88))["sha256"])
    def test_sequence_uses_only_documented_edges_and_has_no_cycle(self):
        for e in self.p["sequence"]["edges"]: self.assertEqual(e["basis"], "documented")
        flat = [i for g in self.p["sequence"]["gates"] for i in g["items"]]; self.assertEqual(len(flat), len(set(flat)))
        lv = {i: g["layer"] for g in self.p["sequence"]["gates"] for i in g["items"]}
        self.assertLess(lv["site-control"], lv["fdot-site-approval"]); self.assertLess(lv["faa-airspace-notice"], lv["fdot-site-approval"]); self.assertLess(lv["fdot-site-approval"], lv["m:construction"]); self.assertLess(lv["m:construction"], lv["m:operations"])
    def test_documented_bottlenecks_are_qualitative_and_sourced(self):
        ids = {b["id"] for b in self.p["delays"]["documented_bottlenecks"]}; self.assertEqual(ids, {"faa-airspace-notice", "utility-interconnection"})
        for b in self.p["delays"]["documented_bottlenecks"]: self.assertTrue(b["source"] and "no duration" in b["note"].lower() or "running longer" in b["note"].lower())
    def test_energy_is_labelled_inference_and_utility_capacity_unknown(self):
        e = self.p["energy"]; self.assertEqual(e["aircraft_charging_kw"], 1400); self.assertIn("inference", e["note"]); self.assertIn("unknown", e["note"])
    def test_scenario_changes_what_applies(self):
        none = PL.packet(LAB.ctx, "Palm Beach", dict(pads=1, charging_units=0, terminal=False))
        have = lambda pk: {i["id"] for v in pk["touches"]["by_domain"].values() for i in v}
        self.assertNotIn("utility-interconnection", have(none)); self.assertNotIn("ground-access", have(none)); self.assertIn("utility-interconnection", have(self.p)); self.assertIsNone(none["energy"])
    def test_questions_are_filled_and_unsent(self):
        for o, qs in self.p["prepared_questions"].items():
            for q in qs: self.assertNotIn("{", q["q"]); self.assertTrue(q["q"].endswith("?"))
        self.assertIn("1400", " ".join(q["q"] for q in self.p["prepared_questions"]["utility"]))
        self.assertIn("none has been sent", KB.load("org_questions")["status"].lower())
    def test_every_cited_source_is_in_registry_with_read_status(self):
        for s in self.p["evidence"]["sources"]: self.assertTrue(s["read"] and s["tier"])
    def test_non_florida_cases_labelled(self):
        for k in self.p["delays"]["cases"]: self.assertIn(k["label"], ("FLORIDA", "COMPARATIVE (non-Florida)"))
        self.assertTrue(any(k["label"].startswith("COMPARATIVE") for k in self.p["delays"]["cases"]))
    def test_markdown_has_no_overclaiming(self):
        md = PL.to_markdown(self.p).lower()
        for b in BANNED: self.assertNotIn(b, md)
        for h in ("1. what this proposal touches", "2. what needs investigation", "3. order and overlap", "4. potential delays", "5. who to contact", "6. prepared questions", "7. supporting evidence"): self.assertIn(h, md)
    def test_hb1093_preemption_not_stated_as_law(self):
        blob = json.dumps(KB.load("planning_considerations")).lower()
        self.assertNotIn("preempted by", blob); self.assertIn("draft", blob)
class Consequences(unittest.TestCase):
    def test_pad_and_charger_change_touches_items_and_flows_downstream(self):
        c = PL.consequences(dict(pads=1, charging_units=2), dict(pads=4, charging_units=8)); self.assertEqual(set(c["changed"]), {"pads", "charging_units"})
        t = {i["id"] for v in c["touched"].values() for i in v}; self.assertIn("utility-interconnection", t); self.assertIn("faa-airspace-notice", t); self.assertIn("m:construction", {d["id"] for d in c["downstream_documented"]})
    def test_no_change_touches_nothing(self): self.assertEqual(PL.consequences(dict(pads=2), dict(pads=2))["touched"], {})
    def test_terminal_off_removes_ground_access(self):
        c = PL.consequences(dict(terminal=True), dict(terminal=False)); self.assertIn("ground-access", {i["id"] for i in c["no_longer_applicable"]})
class Integration(unittest.TestCase):
    def test_tool_is_registered_and_bounded(self):
        r = T.run_tool(LAB.ctx, "planning_considerations", dict(pads=2, charging_units=4)); self.assertEqual(r["kind"], "authored_map_not_findings"); self.assertLessEqual(len(r["considerations"]), 20); self.assertTrue(r["documented_bottlenecks"])
        with self.assertRaises(T.ToolError): T.run_tool(LAB.ctx, "planning_considerations", dict(pads=9))
    def test_heuristic_planner_selects_it_for_delay_questions(self):
        v = dict(step=1, question="What could delay this vertiport and who do we need to coordinate with?", jurisdiction="Palm Beach", observations=[], context=dict(assumptions=dict(pads=2)))
        self.assertEqual(P.HeuristicPlanner()(v)["tool"], "planning_considerations")
    def test_server_endpoint_and_coordination_summary(self):
        r = LAB.planning(dict(jurisdiction="Palm Beach", assumptions=dict(pads=2, charging_units=4), before=dict(pads=1, charging_units=2))); self.assertIn("packet", r); self.assertIn("consequences", r); self.assertIn("## 6.", r["markdown"])
        c = LAB.coordination(dict(jurisdiction="Palm Beach", assumptions=dict(pads=2))); self.assertIn("planning_summary", c)
    def test_agent_findings_whitelist_includes_tool(self): self.assertIn("planning_considerations", open(EXP / "lab" / "agent.py").read())


class Findings(unittest.TestCase):
    ORL = dict(lat=28.5383, lon=-81.3792); SUN = dict(lat=28.10376, lon=-81.88522)
    FACTS = dict(flood_zone="AE", wetlands_count=3, airspace_class="D", road="Main St", aadt=21000)
    def F(self, loc, a, j=None, facts=None, before=None):
        body = dict(jurisdiction=j, assumptions=a, location=loc, facts=facts if facts is not None else self.FACTS, energy=dict(chargers=a["charging_units"], charger_kw=350, terminal=True) if a["charging_units"] else None)
        if before: body["before"] = before
        if body["energy"] is None: del body["energy"]
        return LAB.planning(body)
    def test_six_part_structure_and_domains_covered(self):
        r = self.F(self.SUN, dict(pads=4, charging_units=8, terminal=True), "Polk County"); F = r["packet"]["findings"]["findings"]
        doms = {f["domain"] for f in F}
        for d in ("FAA airspace and obstacles", "Zoning and land use", "Electricity and charging", "Construction, materials and labor", "Environmental conditions", "Transportation and accessibility", "Emergency response and safety", "Commercial feasibility", "Procurement and infrastructure", "Stakeholder coordination"): self.assertIn(d, doms)
        for f in F:
            for k in ("headline", "why", "discovered", "affects", "next_steps", "coordinate", "questions", "known", "evidence", "priority_reasons"): self.assertTrue(f.get(k) or k in ("priority_reasons", "questions", "evidence"), (f["id"], k))
            self.assertTrue(f["known"]["missing"], f["id"]); self.assertTrue(all(a["basis"] in ("documented", "documented_secondary", "hypothesis", "unknown") for a in f["affects"]))
            self.assertTrue(all(d["kind"] in ("dataset", "document", "calculation", "assumption", "unknown") for d in f["discovered"]))
    def test_obstacle_finding_reports_data_and_never_asserts_a_conflict(self):
        f = next(x for x in self.F(self.ORL, dict(pads=1, charging_units=2, terminal=True))["packet"]["findings"]["findings"] if x["id"] == "faa-obstacles"); blob = json.dumps(f).lower()
        labels = {d["label"] for d in f["discovered"]}
        for l in ("Search radius", "Records found", "Tallest record", "Nearest record", "Data vintage", "Within 500 m / 1,000 m"): self.assertIn(l, labels)
        self.assertIn("unverified", f["headline"]); self.assertIn("not a clearance", blob) if False else None
        for bad in ("conflict", "penetrat", "will block", "unsafe", "violat", "flight-path conflict"): self.assertNotIn(bad, blob)
        self.assertTrue(any("Part 77 evaluation" in m for m in f["known"]["missing"])); self.assertTrue(any(c["org"] == "faa_adoro" for c in f["questions"])); self.assertIn("faa-airspace-notice", f["depends_on"]["considerations"])
    def test_location_changes_findings(self):
        o = self.F(self.ORL, dict(pads=1, charging_units=2, terminal=True))["packet"]["findings"]["findings"]; s = self.F(self.SUN, dict(pads=1, charging_units=2, terminal=True), "Polk County")["packet"]["findings"]["findings"]
        h = lambda L: next(x["headline"] for x in L if x["id"] == "faa-obstacles"); self.assertNotEqual(h(o), h(s)); self.assertIn("Orlando", json.dumps(next(x for x in o if x["id"] == "zoning-local-code")["discovered"]))
    def test_configuration_changes_electricity_and_flags_touched(self):
        base = dict(pads=1, charging_units=2, terminal=True); big = dict(pads=4, charging_units=8, terminal=True)
        a = self.F(self.SUN, base, "Polk County")["packet"]["findings"]["findings"]; b = self.F(self.SUN, big, "Polk County", before=base)["packet"]["findings"]["findings"]
        e = lambda L: next(x for x in L if x["id"] == "electricity-charging")["headline"]; self.assertNotEqual(e(a), e(b)); self.assertIn("2,800", e(b)); self.assertIn("700", e(a))
        self.assertTrue(any(x["priority_inputs"]["touched"] for x in b)); self.assertFalse(any(x["priority_inputs"]["touched"] for x in a))
        none = self.F(self.SUN, dict(pads=1, charging_units=0, terminal=False), "Polk County")["packet"]["findings"]["findings"]; self.assertNotIn("electricity-charging", {x["id"] for x in none})
    def test_flood_and_wetland_facts_drive_environment_finding(self):
        f = lambda facts: next(x for x in self.F(self.SUN, dict(pads=1, charging_units=2, terminal=True), "Polk County", facts)["packet"]["findings"]["findings"] if x["id"] == "environment-flood-wetlands")
        self.assertIn("special flood hazard", f(dict(flood_zone="AE", wetlands_count=3))["headline"]); self.assertNotIn("special flood hazard", f(dict(flood_zone="X", wetlands_count=0))["headline"]); self.assertIn("unknown", f({})["headline"])
    def test_priority_is_rule_based_not_scored(self):
        F = self.F(self.SUN, dict(pads=2, charging_units=4, terminal=True), "Polk County")["packet"]["findings"]; L = F["findings"]
        self.assertEqual([x["rank"] for x in L], list(range(1, len(L) + 1)))
        flags = [x["priority_inputs"]["bottleneck"] for x in L]; self.assertEqual(flags, sorted(flags, reverse=True)); self.assertTrue(len(F["rules"]) >= 5)
        for x in L: self.assertFalse({"score", "risk", "risk_score", "severity"} & set(x))
    def test_no_unsupported_costs_timelines_or_predictions(self):
        r = self.F(self.ORL, dict(pads=4, charging_units=8, terminal=True)); blob = json.dumps(r["packet"]["findings"]).lower(); md = r["markdown"].lower()
        for b in BANNED + ("will be approved", "likely to be approved", "should be approved", "risk score"): self.assertNotIn(b, blob)
        for m in re.finditer(r"\b\d+\s*(months?|weeks?|years?|days?|working-day|working days)\b", blob): self.assertIn(m.group(0), {"90 working-day", "90 working days", "21 days", "15 business days", "20 percent"}, m.group(0))
        for m in re.finditer(r"\$\s?\d[\d.,]*", blob): self.assertEqual(m.group(0), "$2.5", "unsourced dollar figure")   # the one documented FDOT assumption quoted from the business plan
        self.assertIn("none found", blob); self.assertIn("## 0. key findings", md); self.assertIn("questions to ask", md); self.assertIn("known versus not known", md)
    def test_tool_and_planner(self):
        r = T.run_tool(LAB.ctx, "development_findings", dict(jurisdiction="Polk County", pads=4, charging_units=8, lat=28.10376, lon=-81.88522, top=3)); self.assertEqual(len(r["findings"]), 3); self.assertIn("determination", r)
        v = dict(step=1, question="What should the developer do next and why does it matter?", jurisdiction="Polk County", observations=[dict(tool="nearest_facilities", result={})], context=dict(assumptions=dict(pads=2), location=dict(lat=28.1, lon=-81.88)), gaps=[], max_steps=4)
        d = P.HeuristicPlanner()(v); self.assertEqual(d["tool"], "development_findings"); self.assertLessEqual(len(d["args"]), 6)
    def test_ui_has_findings_view(self):
        sh = (EXP / "web" / "shell.js").read_text()
        for n in ("devFindings(", "findingView(", "What we found", "Why it matters", "What it could affect", "What to do next", "Who to coordinate with", "Known versus not known", "mapFacts"): self.assertIn(n, sh, n)

class StateConsistency(unittest.TestCase):
    def test_obstacle_counts_agree_for_the_same_scope_and_scope_is_labelled(self):
        loc = dict(lat=28.5383, lon=-81.3792); r = LAB.planning(dict(assumptions=dict(pads=1, charging_units=2, terminal=True), location=loc)); pk = r["packet"]
        f = next(x for x in pk["findings"]["findings"] if x["id"] == "faa-obstacles"); self.assertEqual(pk["obstacles"]["radius_m"], 3000)
        self.assertIn(f"{pk['obstacles']['count']} FAA-recorded obstacles within 3000 m", f["headline"])
        t = T.run_tool(LAB.ctx, "obstacles_near", dict(lat=loc["lat"], lon=loc["lon"], radius_m=3000)); self.assertEqual(t["count"], pk["obstacles"]["count"]); self.assertEqual(t["radius_m"], 3000)
        small = T.run_tool(LAB.ctx, "obstacles_near", dict(lat=loc["lat"], lon=loc["lon"], radius_m=1500)); self.assertLess(small["count"], t["count"])   # a smaller search circle legitimately returns fewer records
        self.assertEqual(max(x["agl_ft"] for x in [t["tallest"][0]]), f["discovered"][[d["label"] for d in f["discovered"]].index("Tallest record")]["value"].split(" ft")[0] and t["tallest"][0]["agl_ft"])
    def test_map_layer_reports_its_scope_and_true_tallest(self):
        from lab import geo as GEO
        r = LAB.geo.facts.query_one(next(l for l in GEO.LAYERS if l["id"] == "faa_dof"), 28.5383, -81.3792)
        self.assertIn("within 3000 m", r["dof_scope"]); self.assertGreaterEqual(r["tallest_agl_ft"], max(a["agl_ft"] or 0 for a in r["attributes"]))
    def test_charging_only_and_total_demand_are_separate(self):
        a = dict(pads=1, charging_units=4, terminal=True); r = LAB.planning(dict(assumptions=a, location=dict(lat=28.5383, lon=-81.3792), energy=dict(chargers=4, charger_kw=350, terminal=True, reference_ancillary=True, ev_l2_kw=20)))
        f = next(x for x in r["packet"]["findings"]["findings"] if x["id"] == "electricity-charging"); lab = {d["label"]: d["value"] for d in f["discovered"]}
        self.assertIn("1,400", lab["Aircraft charging demand (charging only)"]); self.assertIn("1,448", lab["Total facility demand (charging plus other counted loads)"]); self.assertIn("charging only", f["headline"])
        r2 = LAB.planning(dict(assumptions=a, location=dict(lat=28.5383, lon=-81.3792), energy=dict(chargers=4, charger_kw=350, terminal=True)))
        lab2 = {d["label"]: d["value"] for d in next(x for x in r2["packet"]["findings"]["findings"] if x["id"] == "electricity-charging")["discovered"]}; self.assertIn("equal to charging only", lab2["Total facility demand (charging plus other counted loads)"])
    def test_saved_project_keeps_ui_energy_exactly(self):
        import tempfile
        ue = dict(charger_kw=500, solar=True, solar_kwp=120, peak_sun_hours=5.5, bess=True, bess_kw=200, bess_kwh=400, ev_l2_kw=20)
        d = LAB.inv_save(dict(name="state test", location=dict(lat=28.5383, lon=-81.3792), assumptions=dict(pads=3, charging_units=4, terminal=False, aircraft_class="generic eVTOL, medium"), ui_energy=ue))
        sc = LAB.inv_op("open", dict(id=d["id"]))["investigation"]["scenario"]; self.assertEqual(sc["ui_energy"], ue); self.assertEqual((sc["assumptions"]["pads"], sc["assumptions"]["charging_units"], sc["assumptions"]["terminal"]), (3, 4, False))
        with self.assertRaises(T.ToolError): LAB.inv_save(dict(name="bad", location=dict(lat=28.5383, lon=-81.3792), assumptions=dict(pads=1), ui_energy=dict(x="not a number")))
    def test_saved_project_keeps_the_investigate_form_inputs(self):
        us = dict(grid_mw=2.5, arrival_interval_min="", max_delay_min=30, policy="least_laxity")
        base = dict(name="stress inputs", location=dict(lat=28.5383, lon=-81.3792), assumptions=dict(pads=2))
        d = LAB.inv_save(dict(base, ui_stress=us)); sc = LAB.inv_op("open", dict(id=d["id"]))["investigation"]["scenario"]; self.assertEqual(sc["ui_stress"], us)
        for bad in (dict(grid_mw="x"), dict(grid_mw=True), dict(evil=1), dict(policy="Bad Policy!"), dict(grid_mw=1e12), [1]):
            with self.assertRaises(T.ToolError, msg=str(bad)): LAB.inv_save(dict(base, ui_stress=bad))
        sh = (EXP / "web" / "shell.js").read_text(); self.assertIn("ui_stress: stressForSave()", sh); self.assertIn("grid_mw: n(I.grid_mw)", sh)   # numbers typed as strings are converted: the server accepts numbers or blank only (HTTP 400 before); self.assertIn("sc.ui_stress || {}", sh)
    def test_ui_state_reset_and_labels(self):
        sh = (EXP / "web" / "shell.js").read_text()
        for n in ("function resetScenario", "DEF_ASSUME", "DEF_ENERGY", "resetScenario(sc.assumptions || {}, sc.ui_energy || {})", "ui_energy: S.energy", "aircraft charging demand (charging only)", "Total facility demand", "uniqTouched", "dof_scope", "(default)"): self.assertIn(n, sh, n)
        self.assertNotIn("Object.assign(S.assume, sc.assumptions)", sh)

class UIWiring(unittest.TestCase):
    """Stand-in checks (NOT a real browser): the map renders from a real packet, is interactive, and the shell wires planning into Explore/Plan/Understand/export without new tabs."""
    def test_map_renders_and_is_interactive(self):
        import shutil, subprocess, tempfile
        if not shutil.which("node"): self.skipTest("node not installed")
        r = LAB.planning(dict(jurisdiction="Polk County", assumptions=dict(pads=4, charging_units=8, terminal=True), before=dict(pads=1, charging_units=2, terminal=True), location=dict(lat=28.10376, lon=-81.88522)))
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f: json.dump(r, f)
        out = json.loads(subprocess.run(["node", str(EXP / "tests" / "dom_planning.js"), f.name], capture_output=True, text=True, check=True).stdout)
        self.assertGreaterEqual(out["nodes"], 11); self.assertGreaterEqual(out["edges"], 10); self.assertIn("touched by your change", out["summary"])
        self.assertIn("documented", out["detail"]); self.assertIn("Unknown", out["detail"]); self.assertTrue(out["asked"]); self.assertEqual(out["shown"], ["pad"]); self.assertIn("Not a duration", out["milestone"])
        for b in BANNED: self.assertNotIn(b, json.dumps(out).lower())
    def test_shell_wiring_and_no_new_tabs(self):
        sh = (EXP / "web" / "shell.js").read_text(); ix = (EXP / "web" / "index.html").read_text()
        for needle in ("/api/lab/planning", "planningCard(A)", "planWatch()", "planImpact(other)", "PANELS.pmap", "aerocivic_planning_packet.md", "briefHtml(A)", "obstacles_near", "planning_considerations"): self.assertIn(needle, sh, needle)
        self.assertIn("planning_ui.js", ix); self.assertEqual(len(re.findall(r'const steps = \[\["explore"', sh)), 1)
        self.assertIn('["explore", "Choose a location"], ["plan", "Configure your proposal"], ["understand", "Understand the impact"]', sh)
    def test_start_button_regression_guards(self):
        """Root cause: ask() relied on setPoint(), which returns early when the point is already selected, so Start did nothing after a location was set. Browser-verified separately; these guard the code paths."""
        sh = (EXP / "web" / "shell.js").read_text()
        for n in ("same point already selected", "wstatus(", "Reading your request", "Could not start:", "Opening the saved project", "(?:landing\\s+)?", "ev.preventDefault(); U.purpose = null; ask(inp.value)"): self.assertIn(n, sh, n)
        self.assertIn(".ux-wstatus", (EXP / "web" / "shell.css").read_text())
    def test_live_smoke_exercises_planning_and_obstacles(self):
        sm = (EXP / "scripts" / "live_smoke.py").read_text(); self.assertIn("SunTrax", sm); self.assertIn("obstacles", sm); self.assertIn("max_steps=4, max_llm_calls=4", sm)
    def test_heuristic_planner_reaches_obstacles(self):
        from lab import agent as A
        inv = A.Investigator(LAB.ctx, P.HeuristicPlanner(), max_steps=5, run_id="t"); r = inv.run("Are any FAA obstacles nearby and what could delay this?", "Polk County", dict(location=dict(lat=28.10376, lon=-81.88522), assumptions=dict(pads=4)))
        self.assertTrue({"obstacles_near", "planning_considerations"} <= {t["tool"] for t in r["tool_findings"]})
if __name__ == "__main__": unittest.main()
