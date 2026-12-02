import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import energy as E
class T(unittest.TestCase):
    def test_two_and_eight(self):
        self.assertEqual(E.peak_kw(2, 350)["total_peak_kw"], 700); self.assertEqual(E.peak_kw(8, 350)["total_peak_mw"], 2.8)
    def test_fdot_reference(self):
        r = E.fdot_reference(); self.assertEqual(r["aircraft_charging_kw"], 700); self.assertEqual(r["total_peak_kw"], E.FDOT_REFERENCE_TOTAL_KW)
    def test_compare(self):
        c = E.compare(E.peak_kw(2, 350), E.peak_kw(8, 350)); self.assertEqual((c["delta_kw"], c["percent"]), (2100, 300.0))
    def test_simultaneous_cap(self): self.assertEqual(E.peak_kw(8, 350, simultaneous=4)["total_peak_kw"], 1400)
    def test_energy_not_power(self):
        e = E.daily_energy_kwh(10, 100, 0.9); self.assertEqual(e["delivered_kwh"], 1000); self.assertAlmostEqual(e["grid_kwh"], 1111.11, 2)
    def test_invalid(self):
        for f in (lambda: E.peak_kw(-1, 350), lambda: E.daily_energy_kwh(1, 1, 0), lambda: E.daily_energy_kwh(1, 1, 1.5)):
            with self.assertRaises(ValueError): f()
if __name__ == "__main__": unittest.main()

class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tempfile; sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[2] / "aerocivic"), str(Path(__file__).resolve().parents[2] / "aam_baseline")]
        import lab_server as L; from lab import geo as GEO
        e = tempfile.mkdtemp(); cls.lab = L.Lab(geo=GEO.Geo(bound=e + "/n", cache=e))
    def test_reference_matches_fdot_table(self):
        r = E.plan(dict(chargers=2, charger_kw=350, reference_ancillary=True, ev_l2_kw=165, ev_dcfc_kw=330)); self.assertEqual(r["peak"]["total_peak_kw"], 1223)
        self.assertIn("Assumed Power Requirements for 2-Charger Vertiport", r["source"]["table"]); self.assertIn("no per-charger rating", r["source"]["verified"])
    def test_energy_endpoint_compare(self):
        d = self.lab.energy(dict(energy=dict(chargers=8, charger_kw=350), before=dict(chargers=2, charger_kw=350))); self.assertEqual(d["compare"]["percent"], 300.0)
        self.assertIn("not verified capacity", d["markdown"].lower()); self.assertIn("utility determines capacity", d["energy"]["grid"]["statement"])
    def test_brief_carries_same_numbers(self):
        b = self.lab.brief(dict(jurisdiction="Lakeland", assumptions=dict(pads=4, charging_units=8), energy=dict(chargers=8, charger_kw=350)))
        self.assertEqual(b["energy"]["peak"]["total_peak_kw"], 2800); self.assertIn("2,800 kW", b["markdown"]); self.assertIn("2,800 kW", b["html"])
        self.assertIn("not verified capacity", b["markdown"].lower()); self.assertNotIn("sufficient capacity.", b["markdown"].lower().replace("does not show sufficient capacity.", ""))
    def test_impact_energy_and_validation(self):
        i = self.lab.impact(dict(jurisdiction="Lakeland", before=dict(pads=1, charging_units=2), after=dict(pads=4, charging_units=8), energy_before=dict(chargers=2), energy_after=dict(chargers=8)))
        self.assertEqual(i["energy"]["compare"]["delta_kw"], 2100); self.assertIn("+2,100 kW", i["markdown"])
        from experimental.lab import tools as T
        with self.assertRaises(T.ToolError): self.lab.energy(dict(energy=dict(chargers=99)))
        with self.assertRaises(T.ToolError): self.lab.energy(dict(energy=dict(bogus=1)))
    def test_missing_values_explicit(self):
        r = E.plan(dict(chargers=2)); self.assertIsNone(r["daily_energy"]); self.assertIsNone(r["solar"]); self.assertGreaterEqual(len(r["missing"]), 4)

class AgentTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls): Server.setUpClass.__func__(cls)
    def test_charging_question_uses_deterministic_tool_and_no_model(self):
        r = self.lab.investigate(dict(jurisdiction="Palm Beach", question="What electric power do 8 chargers need and who must be consulted?", context=dict(energy=dict(chargers=8, charger_kw=350))))
        tools = [e.get("tool") for e in r.get("trace", []) if e.get("tool")]; self.assertIn("energy_estimate", tools); self.assertEqual(r["llm_calls"], 0)
        obs = next(e for e in r["trace"] if e.get("tool") == "energy_estimate"); self.assertIn("2800", json.dumps(obs))
    def test_project_and_regulatory_tools_registered(self):
        from experimental.lab import tools as T
        for n in ("energy_estimate", "comparable_projects", "planning_questions", "regulatory_status"): self.assertIn(n, T.TOOLS)
import json


class AgentToolFindings(unittest.TestCase):
    def test_findings_expose_deterministic_tool_outputs(self):
        from experimental import lab_server as L
        import tempfile
        from experimental.lab import geo as GEO
        e = tempfile.mkdtemp(); lab = L.Lab(geo=GEO.Geo(bound=e + "/n", cache=e))
        r = lab.investigate(dict(question="How do charging power and draft FAA guidance affect a 4-pad vertiport, and what comparable projects exist?", jurisdiction="Lakeland", context=dict(energy=dict(chargers=8, charger_kw=350))))
        tools = {x["tool"]: x for x in r["tool_findings"]}
        self.assertEqual({"energy_estimate", "regulatory_status", "comparable_projects"} <= set(tools), True)
        self.assertEqual(tools["energy_estimate"]["result"]["peak_kw"], 2800)
        self.assertEqual(r["llm_calls"], 0)


class WhereDoesThisComeFrom(unittest.TestCase):
    def test_brief_carries_classified_provenance_into_exports(self):
        import tempfile
        from experimental import lab_server as L
        from experimental.lab import geo as GEO, where as WH
        e = tempfile.mkdtemp(); lab = L.Lab(geo=GEO.Geo(bound=e + "/n", cache=e))
        r = lab.brief(dict(jurisdiction="Palm Beach", assumptions=dict(pads=4, charging_units=8), energy=dict(chargers=8, charger_kw=350), questions=True))
        pv = r["provenance"]
        self.assertTrue({"energy_inputs", "energy_peak", "fdot_reference", "grid", "faa_guidance", "matrix", "local_evidence", "ai"} <= set(pv))
        self.assertTrue(all(v["kind"] in WH.KINDS for v in pv.values()))
        self.assertEqual(pv["energy_inputs"]["kind"], "user_assumption"); self.assertEqual(pv["energy_peak"]["kind"], "deterministic_calculation")
        self.assertEqual(pv["grid"]["kind"], "unavailable"); self.assertEqual(pv["ai"]["kind"], "ai_interpretation")
        self.assertIn("Business Plan", pv["fdot_reference"]["source"]); self.assertNotIn("Guidebook\"", pv["fdot_reference"]["source"].split("NOT")[0])
        for k in ("markdown", "html"): self.assertIn("Where does this come from?", r[k]); self.assertIn("1,223", r[k])
        self.assertIn("2,800", r["markdown"].replace(",", ",") if False else r["markdown"])

    def test_beta_conflict_is_resolved_with_sources(self):
        from experimental.lab import kb as KB
        beta = [a for a in KB.aircraft()["aircraft"] if a["id"] == "beta"][0]["fields"]["charger_continuous_power_kw"]
        self.assertEqual(beta["value"], 320); self.assertIn("350 A", beta["note"]); self.assertGreaterEqual(len(beta["sources_checked"]), 4)


class Excerpts(unittest.TestCase):
    def test_palm_beach_exports_cite_real_captured_pages_with_excerpts(self):
        import tempfile
        from experimental import lab_server as L
        from experimental.lab import geo as GEO
        e = tempfile.mkdtemp(); lab = L.Lab(geo=GEO.Geo(bound=e + "/n", cache=e))
        r = lab.brief(dict(jurisdiction="Palm Beach", assumptions=dict(pads=1)))
        X = r["evidence_excerpts"]; self.assertTrue(X)
        for x in X: self.assertIn(x["doc_id"] + " p." + str(x["page"]), r["markdown"]); self.assertLessEqual(len(x["text"]), 270)
        self.assertIn("Supporting excerpts", r["html"])
        lk = lab.brief(dict(jurisdiction="Orlando", assumptions=dict(pads=1)))
        self.assertEqual([x for x in lk["evidence_excerpts"] if x["scope"] == "local code"], []); self.assertTrue(all("not local code" in x["scope"] for x in lk["evidence_excerpts"])); self.assertEqual(lk["provenance"]["local_evidence"]["kind"], "unavailable")


class EnergyBalanceFixture(unittest.TestCase):
    """Master-prompt acceptance fixture: 900 kW of charging demand against 600 kW of supply is delivered as 600 kW."""
    def test_900_to_600(self):
        from experimental.lab import energy as EN
        b = EN.balance(2, 450, 600, kwh_per_charge=250)
        self.assertEqual((b["demand_kw"], b["delivered_kw"], b["shortfall_kw"], b["per_charger_kw"]), (900, 600, 300, 300.0)); self.assertEqual(b["shortfall_percent"], 33.3)
        self.assertEqual((b["charge_minutes_rated"], b["charge_minutes_limited"]), (33.3, 50.0)); self.assertEqual(b["limited_by"], "supply")
    def test_supply_not_limiting_and_storage(self):
        from experimental.lab import energy as EN
        self.assertEqual(EN.balance(2, 350, 2500)["limited_by"], "chargers"); self.assertEqual(EN.balance(2, 450, 400, bess_kw=200)["delivered_kw"], 600)
    def test_plan_includes_balance_only_when_grid_given(self):
        from experimental.lab import energy as EN
        self.assertNotIn("balance", EN.plan(dict(chargers=2, charger_kw=450))); self.assertEqual(EN.plan(dict(chargers=2, charger_kw=450, grid_mw=0.6))["balance"]["delivered_kw"], 600)


class ThroughputFixture(unittest.TestCase):
    """Phase C fixture: 12 flights/h x 60 kWh / 0.80 = 900 kW required. 900 kW -> 12/h; 600 kW -> 8/h and 300 kW short."""
    def test_900_and_600(self):
        from experimental.lab import energy as EN
        a = EN.throughput_fixture(900); self.assertEqual((a["required_kw"], a["shortfall_kw"], a["throughput_flights_per_hour"], a["meets_demand"]), (900.0, 0.0, 12.0, True))
        b = EN.throughput_fixture(600); self.assertEqual((b["required_kw"], b["shortfall_kw"], b["throughput_flights_per_hour"], b["meets_demand"]), (900.0, 300.0, 8.0, False))
        self.assertIn("HYPOTHETICAL", b["label"])
    def test_rejects_bad_inputs(self):
        from experimental.lab import energy as EN
        for kw in (dict(utilization=0), dict(utilization=1.5), dict(kwh_per_flight=0)):
            with self.assertRaises(ValueError): EN.throughput_fixture(600, **kw)
