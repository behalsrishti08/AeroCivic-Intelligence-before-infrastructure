"""Judge demo library acceptance: every EXECUTABLE mission is loaded from examples/judge_demo, run through the ACTUAL engine (offline, deterministic, no model, no spend), compared with
INDEPENDENT expected formulas (expected_outcomes.json), re-run with a changed parameter, and reset. Proposed missions must carry no result. Adversarial cases pass by correct rejection / infeasibility.
Passing means the software behaves as specified; it does not mean any SunTrax or Florida Poly infrastructure is feasible."""
import json, math, shutil, subprocess, sys, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; EXP = ROOT / "experimental"; DD = EXP / "examples" / "judge_demo"
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", EXP): sys.path.insert(0, str(p))
import lab_server as L
from lab.evo import adapter as AD, loop as EL, view as EV
from lab import counterfactual as CF, decision_bridge as DB, suntrax as STX, afford as AF
LAB = L.Lab()
J = lambda n: json.loads((DD / n).read_text())
SXM = {m["id"]: m for m in J("suntrax_missions.json")["missions"]}; FPM = {m["id"]: m for m in J("florida_poly_missions.json")["missions"]}; ALL = {**SXM, **FPM}
EXPECT = J("expected_outcomes.json")["expected"]; ADV = J("adversarial_cases.json")["cases"]
RESULTS = []   # (id, ms, summary) for the readiness matrix

def defaults(m): return {i["key"]: i["default"] for i in m["inputs"]}
def sx_body(p, extra_energy=None):
    en = dict(charger_kw=p["charger_kw"], kwh_per_charge=p["kwh_per_charge"], turnaround_min=p["turnaround_min"]); en.update(extra_energy or {})
    return dict(assumptions=dict(pads=int(p["pads"]), charging_units=int(p["charging_units"])), energy=en, stress=dict(grid_mw=p["grid_mw"], arrival_interval_min=p["arrival_interval_min"], max_delay_min=45))
def stress(p, extra_energy=None):
    spec, interp = AD.build_spec(sx_body(p, extra_energy)); rep = EL.run_loop(spec, ledger={}, budget=EL.Budget(max_runs=12000, max_seconds=60))
    sm = EV.summarize(rep, interp); sm["capacity"] = CF.throughput_bounds(interp, search_bounds=spec.bounds); return sm
def limit(sm): return min(sm["capacity"]["capacity_per_hour"].values())
def journeys(p):
    sh = lambda **k: dict(dict(access=0, wait=0, ride=0, transfer=0, egress=0, connection_cost=0, available=True), **k)
    return [dict(name="Shuttle", kind="ground", **sh(ride=p["shuttle_minutes"], fare=p["shuttle_fare"])), dict(name="Air taxi", kind="air", **sh(fare=p["air_fare"], access=15, wait=10, ride=15, egress=10)), dict(name="Cab", kind="ground", **sh(fare=p["cab_fare"], wait=8, ride=40))]
def mob(p): return DB.mobility(dict(input_class="synthetic", budget_usd=p["budget_usd"], value_of_time_usd_per_h=p["value_of_time"], journeys=journeys(p)))
def rev(p):
    j = journeys(p); g = dict(j[0], mode="ground", od_id="od1", scenario_id="s"); a = dict(j[1], mode="air", od_id="od1", scenario_id="s")
    for d in (g, a): d.pop("name"); d.pop("kind")
    return DB.journey_reversal(ground=g, air=a, value_of_time=p["value_of_time"])
def row(m, n): return next(r for r in m["rows"] if r["name"] == n)

def actuals(mid, p):
    """Run the actual workflow for a mission and return {check name: actual value}."""
    if mid == "ST01":
        s = stress(p); c = s["capacity"]; cp = c["capacity_per_hour"]; n = c["needed_for_demand"]
        return dict(demand_per_hour=c["demand_per_hour"], cap_pads=cp["pads"], cap_chargers=cp["chargers"], cap_grid=cp["grid"], binding=c["binding"], keeps_up=c["keeps_up"], need_pads=n["pads"], need_chargers=n["chargers"], need_grid_mw=n["grid_mw"])
    if mid == "ST02":
        d = stress(p); b = stress(dict(p, grid_mw=p["baseline_grid_mw"])); return dict(cap_grid_disrupted=d["capacity"]["capacity_per_hour"]["grid"], cap_grid_baseline=b["capacity"]["capacity_per_hour"]["grid"], cap_pads_disrupted=d["capacity"]["capacity_per_hour"]["pads"], binding_disrupted=d["capacity"]["binding"], limiting_unchanged_by_power=limit(d) - limit(b))
    if mid == "ST03":
        b = stress(p); a = stress(dict(p, pads=p["pads"] + p["extra_pads"])); c = stress(dict(p, charging_units=p["charging_units"] + p["extra_chargers"])); g = stress(dict(p, grid_mw=p["grid_mw"] + p["extra_grid_mw"]))
        lb, la, lc, lg = limit(b), limit(a), limit(c), limit(g)
        return dict(limit_baseline=lb, limit_add_pads=la, limit_add_chargers=lc, limit_add_grid=lg, best_first="pads" if la > max(lc, lg) + 1e-9 else "none_improves_limit")
    if mid == "ST05":
        s = stress(p); r = s["policy_comparison"]["rows"][0]; c = s["capacity"]
        return dict(runs_total=r["runs"], runs_passed=r["passed"], search_insufficient="pads" in c["beyond_search"], need_pads=c["needed_for_demand"]["pads"], search_limit_pads=c["search_limits"]["pads"])
    if mid == "ST08":
        s = stress(p); (EXP / "tmp").mkdir(exist_ok=True); f = EXP / "tmp" / "jd_sm.json"; f.write_text(json.dumps(s, default=str))
        out = subprocess.run(["node", "-e", f"const X=require({json.dumps(str(EXP / 'web' / 'experiment.js'))});process.stdout.write(JSON.stringify(X.build(JSON.parse(require('fs').readFileSync({json.dumps(str(f))},'utf8')),{{}})))"], capture_output=True, text=True, timeout=60)
        ex = json.loads(out.stdout); ex = ex if isinstance(ex, list) else list(ex.values()); txt = json.dumps(ex)
        return dict(observed_digest=txt, has_experiments=len(ex) >= 1, pad_occupancy_hypothesis_is_labelled_untested=("untested" in txt and "separate stand" in txt))
    if mid == "ST09":
        a = LAB.answer(dict(question=ALL["ST09"]["inputs"][0]["default"], assumptions=dict(pads=1, charging_units=2))); sx = a.get("suntrax") or {}
        return dict(verified_public_facts=len(sx.get("verified", [])), not_stated_includes_grid_power=any("grid capacity" in t for t in sx.get("not_stated", [])))
    if mid in ("FP01", "FP02", "FP06"):
        m = mob(p); sh, ai, cb = row(m, "Shuttle"), row(m, "Air taxi"), row(m, "Cab")
        if mid == "FP01": return dict(shuttle_out_of_pocket=sh["cost_usd"], shuttle_generalized=sh["generalized_cost_usd"], air_generalized=ai["generalized_cost_usd"], cab_generalized=cb["generalized_cost_usd"], shuttle_eligible=sh["status"] == "eligible", air_eligible=ai["status"] == "eligible", cab_eligible=cb["status"] == "eligible", best_eligible=m["best_eligible"])
        if mid == "FP02": return dict(shuttle_generalized=sh["generalized_cost_usd"], air_generalized=ai["generalized_cost_usd"], generalized_difference_air_minus_shuttle=ai["generalized_cost_usd"] - sh["generalized_cost_usd"], shuttle_better=sh["generalized_cost_usd"] < ai["generalized_cost_usd"])
        r = rev(p); return dict(equal_cost_air_fare=r["equal_cost_air_journey_usd"], preference=r["preference"], equal_cost_air_feasible=r["equal_cost_air_journey_feasible"])
    raise KeyError(mid)

def check(tc, mid, p, act):
    for c in EXPECT[mid]:
        exp = eval(c["formula"], {"__builtins__": __builtins__, "math": math, "p": p}); a = act[c["name"]]
        if c["kind"] == "numeric": tc.assertAlmostEqual(float(a), float(exp), delta=max(c["tolerance"], 1e-9), msg=f"{mid}.{c['name']}: actual {a} vs expected {exp}")
        else: tc.assertEqual(a, exp, f"{mid}.{c['name']}: actual {a!r} vs expected {exp!r}")

CHANGE = dict(ST01=dict(pads=12, charging_units=10), ST02=dict(grid_mw=0.3), ST03=dict(extra_pads=3), ST05=dict(arrival_interval_min=10), ST08=dict(turnaround_min=20), ST09=None, FP01=dict(budget_usd=10), FP02=dict(shuttle_fare=20), FP06=dict(shuttle_minutes=70))

class T(unittest.TestCase):
    def test_dataset_shape(self):
        self.assertEqual(sorted(SXM), [f"ST{i:02d}" for i in range(1, 13)]); self.assertEqual(sorted(FPM), [f"FP{i:02d}" for i in range(1, 13)])
        sch = J("scenario_schema.json")["required"]
        for m in ALL.values():
            for k in sch: self.assertIn(k, m, f"{m['id']} lacks {k}")
            self.assertTrue(m["synthetic_data"]); self.assertEqual(m["reset_configuration"], defaults(m))
            if m["implementation_status"] == "proposed": self.assertEqual(m["runner"], "none"); self.assertEqual(m["inputs"], []); self.assertIn("Proposed research question", m["known_limitations"][0])
        self.assertEqual({k for k, m in ALL.items() if m["implementation_status"] == "executable"}, set(CHANGE))
        web = EXP / "web" / "assets" / "judge_demo"
        for n in ("suntrax_missions.json", "florida_poly_missions.json"): self.assertEqual((web / n).read_text(), (DD / n).read_text(), f"{n}: run scripts/sync_judge_demo.sh")
        self.assertEqual(sorted(EXPECT), sorted(CHANGE))
    def test_executable_missions(self):
        for mid, ch in CHANGE.items():
            m = ALL[mid]; p = defaults(m); t = time.time()
            act = actuals(mid, p); check(self, mid, p, act); ms = int((time.time() - t) * 1000)
            if ch:   # one parameter change must change the actual result and still match the independent formulas
                p2 = dict(p, **ch); act2 = actuals(mid, p2); check(self, mid, p2, act2); self.assertNotEqual(act, act2, f"{mid}: changing {ch} changed nothing")
            self.assertEqual(m["reset_configuration"], defaults(m)); check(self, mid, defaults(m), actuals(mid, defaults(m)))   # reset returns the same verified result
            RESULTS.append((mid, ms))
    def test_flagship_reported_numbers(self):
        s = stress(defaults(SXM["ST01"])); c = s["capacity"]; cp = c["capacity_per_hour"]
        self.assertAlmostEqual(c["demand_per_hour"], 13.33, places=2); self.assertAlmostEqual(cp["grid"], 3.6, places=2); self.assertAlmostEqual(cp["pads"], 1.14, places=2)
        self.assertAlmostEqual(stress(dict(defaults(SXM["ST01"]), grid_mw=0.6))["capacity"]["capacity_per_hour"]["grid"], 2.4, places=2)
        r = s["policy_comparison"]["rows"][0]; self.assertEqual((r["passed"], r["runs"]), (0, 90)); self.assertEqual(s["policy_comparison"]["conditions"] * s["policy_comparison"]["seeds"], 90)
        self.assertEqual(c["binding"], "pads"); self.assertTrue({"pads", "chargers", "grid_mw"} <= set(c["beyond_search"]))
    def test_fp_budget_rule_uses_out_of_pocket_fare(self):
        p = defaults(FPM["FP01"]); self.assertAlmostEqual(row(mob(dict(p, budget_usd=10)), "Shuttle")["generalized_cost_usd"], 24.67, places=2)
        self.assertEqual(row(mob(dict(p, budget_usd=10)), "Shuttle")["status"], "eligible")      # generalized 24.67 > 10, still eligible: the rule is out-of-pocket fare
        self.assertEqual(row(mob(dict(p, budget_usd=7)), "Shuttle")["status"], "ineligible")
    def test_fp_alternative_minutes_match_afford_fixture(self):
        a = AF.from_question("Students at Florida Poly in Lakeland have no buses and cabs cost $100-150 round trip. If an air taxi costs $30 one way, is it cheaper than a cab, and can students afford it?")
        rows = {r["name"]: r for r in a["comparison"]["rows"]}; m = mob(defaults(FPM["FP01"]))
        self.assertEqual(rows["Air taxi"]["minutes"], row(m, "Air taxi")["minutes"]); self.assertEqual(rows["Cab"]["minutes"], row(m, "Cab")["minutes"]); self.assertEqual(rows["Air taxi"]["cost_usd"], 30); self.assertEqual(rows["Cab"]["cost_usd"], 62.5)
    def test_adversarial(self):
        for c in ADV:
            r, p = c["runner"], None
            if r in ("sx", "fp_best"):
                p = defaults(SXM["ST01"] if r == "sx" else FPM["FP01"]); p.update(c.get("params_override", {}))
                for k in c.get("params_remove", []): p.pop(k, None)
            e = c["expect"]
            if r == "sx":
                if e.get("rejected"):
                    with self.assertRaises(Exception) as cx: stress(p, c.get("extra_energy")) if "grid_mw" in p else AD.build_spec(dict(sx_body(dict(p, grid_mw=1)), stress=dict(arrival_interval_min=4.5)))
                    if e.get("missing"): self.assertEqual(cx.exception.missing, e["missing"], c["id"])
                else:
                    s = stress(p); self.assertFalse(s["capacity"]["keeps_up"], c["id"]); self.assertTrue(s["capacity"]["beyond_search"], c["id"]); self.assertEqual(s["policy_comparison"]["rows"][0]["passed"], 0, c["id"])
            elif r == "fp_best":
                if e.get("status_unknown"):
                    j = journeys(dict(p, shuttle_fare=0)); j[0]["fare"] = None; m = DB.mobility(dict(input_class="synthetic", budget_usd=30, value_of_time_usd_per_h=20, journeys=j))
                    sh = row(m, "Shuttle"); self.assertEqual(sh["status"], "unknown"); self.assertNotIn("cost_usd", sh); self.assertNotEqual(m["best_eligible"], "Shuttle")
                else: self.assertIsNone(mob(p)["best_eligible"], c["id"])
            elif r == "ask":
                a = LAB.answer(dict(question=ALL["ST09"]["inputs"][0]["default"], assumptions=dict(pads=1, charging_units=2))); sx = a.get("suntrax") or {}
                if c["id"] == "ADV06": self.assertTrue(sx.get("not_stated")); self.assertNotIn("energy_balance", sx)
                else: self.assertFalse(isinstance((a.get("synthesis") or {}).get("valid_points"), list), "offline answer must not claim model synthesis")
    def test_zero_power_and_bad_fixture_inputs_rejected_in_simple_fixture(self):
        z = STX.EN.throughput_fixture(0, 12, 60, 0.8); self.assertEqual(z["throughput_flights_per_hour"], 0); self.assertFalse(z["meets_demand"]); self.assertEqual(z["shortfall_kw"], z["required_kw"])   # zero power: reported as total shortfall, not a crash
        with self.assertRaises(ValueError): DB.mobility(dict(input_class="synthetic", budget_usd=-1, value_of_time_usd_per_h=20, journeys=journeys(defaults(FPM["FP01"]))))
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(EXP / "tmp", ignore_errors=True); (DD / ".last_run.json").write_text(json.dumps(dict(runtime_ms=dict(RESULTS)), indent=1))
if __name__ == "__main__": unittest.main(verbosity=2)
