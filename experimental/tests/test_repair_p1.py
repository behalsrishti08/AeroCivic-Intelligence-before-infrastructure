"""Regression tests for the December 2026 end-to-end repair (docs/BUG_REGISTER.md). Offline: no network, no model, no spend.
e5-e9: Ask routing for "install N chargers", baseline-versus-proposed answer, separate states, coverage gap vs invalid args, form values not reported missing.
e5: Class A airspace interpretation. e1/e2: reversed shortfall range, closed-form bottleneck and alternatives."""
import json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import answer as AN, counterfactual as CF, airspace as AS, energy as EN, planner as PL
from experimental.lab.evo import adapter as AD, loop as EL
LAB = L.Lab()
SUN = dict(lat=28.10376, lon=-81.88522)
SIM = dict(assumptions=dict(pads=1, charging_units=2), energy=dict(charger_kw=350, kwh_per_charge=250), stress=dict(grid_mw=1))
Q8 = "What changes if we install 8 chargers?"
CACHED_FAA = [  # attribute lists as returned by the FAA Class_Airspace layer (cache/geo), Lakeland area and Orlando
    [{"NAME": "CONTIGUOUS UNITED STATES CLASS A", "CLASS": "A", "LOWER_VAL": 18000, "UPPER_VAL": 600, "LOWER_UOM": "FT", "UPPER_UOM": "FL"}, {"NAME": "FLORIDA CLASS E5", "CLASS": "E", "LOWER_VAL": 1200, "UPPER_VAL": -9998, "LOWER_UOM": "FT", "UPPER_UOM": None}],
    [{"NAME": "ORLANDO CLASS B", "CLASS": "B", "LOWER_VAL": 1600, "UPPER_VAL": 10000, "LOWER_UOM": "FT", "UPPER_UOM": "FT"}, {"NAME": "ORLANDO CLASS D", "CLASS": "D", "LOWER_VAL": 0, "UPPER_VAL": 1600, "LOWER_UOM": "FT", "UPPER_UOM": "FT"},
     {"NAME": "CONTIGUOUS UNITED STATES CLASS A", "CLASS": "A", "LOWER_VAL": 18000, "UPPER_VAL": 600, "LOWER_UOM": "FT", "UPPER_UOM": "FL"}]]

class AskRouting(unittest.TestCase):
    def test_count_parsing(self):
        self.assertEqual(PL.proposed_count(Q8, "chargers", 2), 8); self.assertEqual(PL.proposed_count("add 2 more chargers", "chargers", 2), 4)
        self.assertEqual(PL.proposed_count("with six charging units", "chargers"), 6); self.assertIsNone(PL.proposed_count("what about 30 chargers", "chargers"))
        self.assertIsNone(PL.proposed_count("what are the charging rules", "chargers")); self.assertEqual(PL.proposed_count("3 pads and 4 chargers", "pads"), 3)
    def test_planner_computes_proposed_then_baseline_energy(self):
        p = PL.HeuristicPlanner(); obs = []; ctx = dict(assumptions=dict(pads=1, charging_units=2), energy=dict(charger_kw=350))
        d1 = p(dict(question=Q8, jurisdiction="Palm Beach", step=1, max_steps=8, gaps=[], observations=obs, context=ctx)); self.assertEqual((d1["tool"], d1["args"]["chargers"]), ("energy_estimate", 8))
        obs.append(dict(tool="energy_estimate", args=d1["args"], result={}))
        d2 = p(dict(question=Q8, jurisdiction="Palm Beach", step=2, max_steps=8, gaps=[], observations=obs, context=ctx)); self.assertEqual((d2["tool"], d2["args"]["chargers"]), ("energy_estimate", 2))
    def test_answer_is_baseline_versus_proposed_with_simulation(self):
        a = AN.build(LAB, dict(question=Q8, location=SUN, assumptions=dict(pads=1, charging_units=2, terminal=True), energy=dict(kwh_per_charge=250, charger_kw=350), simulation_inputs=SIM), synth=None)
        x = a["answer"]; self.assertEqual(x["kind"], "counterfactual"); rows = {r["metric"].strip(): r for r in x["comparison"]}
        pk = rows["Installed charger capacity = hypothetical load if every charger ran at rated power at once"]; self.assertEqual((pk["current"], pk["proposed"]), ("700", "2,800"))
        self.assertEqual(a["counterfactual"]["simulation"]["status"], "ok"); self.assertIn("Simulation runs meeting your delay rule", rows)
        self.assertEqual(a["counterfactual"]["simulation"]["bounds"]["proposed"]["binding"], "pads"); self.assertTrue(any("Pads, not chargers" in t for t in x["implications"]))
        pd = a["counterfactual"]["simulation"]["peak_draw"]; self.assertEqual(pd["proposed"]["max_charging_at_once"], 1); self.assertLess(pd["proposed"]["peak_kw"], 2800)   # 1 pad: installed 2,800 kW, simulated draw is one aircraft
        self.assertTrue(any(k.startswith("Actual simulated peak") for k in rows))
        self.assertFalse(a["counterfactual"]["applied"]); self.assertNotIn("Evidence gap", x["headline"])
        for k in ("regulatory", "provider"): self.assertIn("state", x[k])
        self.assertEqual(x["provider"]["state"], "off"); self.assertFalse(any("kWh per charge" in m for m in x["missing_inputs"]), x["missing_inputs"])   # 250 kWh was entered
        self.assertFalse(any(e.get("error") for e in a["investigation"]["trace"]), "no rejected tool calls")
    def test_missing_simulation_input_is_named_not_guessed(self):
        a = AN.build(LAB, dict(question=Q8, location=SUN, assumptions=dict(pads=1, charging_units=2), energy=dict(kwh_per_charge=250)), synth=None)
        sim = a["counterfactual"]["simulation"]; self.assertEqual(sim["status"], "needs_input"); self.assertIn("grid_mw", sim["missing"])
        self.assertIn("simulation: assumed available grid capacity (MW)", a["answer"]["missing_inputs"]); self.assertNotIn("Simulation runs meeting your delay rule", [r["metric"] for r in a["answer"]["comparison"]])
    def test_unknown_jurisdiction_without_location_still_computes(self):
        a = AN.build(LAB, dict(question=Q8, jurisdiction="Atlantis", assumptions=dict(pads=1, charging_units=2), energy=dict(kwh_per_charge=250)), synth=None)
        self.assertEqual(a["status"], "evidence_gap"); self.assertEqual(a["answer"]["kind"], "counterfactual"); self.assertEqual(a["answer"]["regulatory"]["state"], "not_covered")
    def test_non_counterfactual_question_unchanged(self):
        self.assertIsNone(CF.parse("What setback applies to a heliport?", dict(pads=1, charging_units=2)))
        a = AN.build(LAB, dict(question="What setback applies to a heliport?", jurisdiction="Palm Beach", assumptions=dict(pads=1, charging_units=2)), synth=None)
        self.assertIsNone(a["counterfactual"]); self.assertEqual(a["answer"]["kind"], "evidence")

class EnergyMissing(unittest.TestCase):
    def test_only_absent_inputs_are_named(self):
        r = EN.plan(dict(chargers=2, kwh_per_charge=250)); d = next(m for m in r["missing"] if m.startswith("daily energy"))
        self.assertIn("flights per day", d); self.assertNotIn("kWh per charge", d)
        r = EN.plan(dict(chargers=2)); d = next(m for m in r["missing"] if m.startswith("daily energy")); self.assertIn("flights per day", d); self.assertIn("kWh per charge", d)

class Airspace(unittest.TestCase):
    def test_class_a_is_never_the_surface_class(self):
        r = AS.interpret(CACHED_FAA[0]); self.assertIsNone(r["surface_class"]); self.assertEqual(r["lowest_class"], "E"); self.assertEqual(r["lowest_floor_ft"], 1200)
        r = AS.interpret(CACHED_FAA[1]); self.assertEqual(r["surface_class"], "D"); self.assertEqual([x["cls"] for x in r["layers"]], ["D", "B", "A"])
        self.assertTrue(AS.interpret(CACHED_FAA[0][:1])["high_only"])
    def test_js_mirror_agrees(self):
        js = "const A=require(process.argv[1]);const c=JSON.parse(process.argv[2]);console.log(JSON.stringify(c.map(x=>{const r=A.interpret(x);return [r.surface_class,r.lowest_class,r.lowest_floor_ft,r.high_only,r.summary]})))"
        out = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "experimental/web/airspace.js"), json.dumps(CACHED_FAA + [CACHED_FAA[0][:1]])], capture_output=True, text=True, check=True).stdout)
        for o, attrs in zip(out, CACHED_FAA + [CACHED_FAA[0][:1]]):
            p = AS.interpret(attrs); self.assertEqual(o[:4], [p["surface_class"], p["lowest_class"], p["lowest_floor_ft"], p["high_only"]])
            self.assertNotRegex(o[4], r"^At the surface: Class A"); self.assertIn("Class A (18,000 ft MSL and above)", o[4])

class Bottleneck(unittest.TestCase):
    def test_throughput_bounds_and_needs(self):
        spec, interp = AD.build_spec(SIM); b = CF.throughput_bounds(interp, search_bounds=spec.bounds)
        self.assertAlmostEqual(b["charge_min"], 42.9, places=1); self.assertEqual(b["binding"], "pads"); self.assertFalse(b["keeps_up"])
        self.assertAlmostEqual(b["capacity_per_hour"]["pads"], round(60 / (250 / 350 * 60 + 10), 2)); self.assertEqual(b["needed_for_demand"]["pads"], 9)
        self.assertIn("pads", b["beyond_search"]); self.assertEqual(b["search_limits"]["pads"], spec.bounds["pads"][1])
    def test_infeasibility_range_reads_low_to_high(self):
        spec, _ = AD.build_spec(dict(SIM, stress=dict(grid_mw=0.3))); runs = EL.evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds)
        txt = [d.mechanism for d in EL.diagnose(spec, runs) if "deliver at most" in d.mechanism]; self.assertTrue(txt)
        for t in txt:
            a, b = [float(x.replace(",", "")) for x in re.search(r"at most ([\d,.]+) to ([\d,.]+) kWh", t).groups()]; self.assertLessEqual(a, b, t)

if __name__ == "__main__": unittest.main()
