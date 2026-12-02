"""Evolution Engine (lab/evo) tests: contracts, closed loop, scale invariance, adapter validation, budget, view traceability. Offline, deterministic, stdlib only (about 5 s).
Run:  python3 -m unittest experimental.tests.test_evo      (from the repo root)"""
import json, sys, unittest
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab.evo import sim as E, loop as L, adapter as AD, view as V
from lab.evo.contracts import *

ALL54 = tuple(Condition(i, r, d, l) for i in (4, 5, 6) for r in (.25, .5, .75) for d in (60, 120) for l in (0, 1, 2))
HELD = (Condition(3, .4, 90, 0), Condition(5, .4, 90, 1), Condition(4, .15, 90, 0))
def spec(res, pol="fcfs", conds=ALL54, seeds=tuple(range(5)), **kw):
    return ScenarioSpec("t", res, pol, kw.pop("objective", Objective(max_finish_min=240.0)), conds, seeds, kw.pop("held", HELD), kw.pop("hseeds", tuple(range(100, 103))), **kw)
PAYLOAD = dict(assumptions=dict(pads=4, charging_units=4), energy=dict(charger_kw=350, kwh_per_charge=175, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))

class Contracts(unittest.TestCase):
    def test_resource_range_in_user_units(self):
        with self.assertRaises(ContractError): ResourceSpec(0, 4, 2, 2).validate()
        with self.assertRaises(ContractError): ResourceSpec(8, 99, 2, 2).validate()
        ResourceSpec(8, 0.8, 0.25, 0.5, pads=6).validate()
    def test_oracle_is_not_a_candidate_or_baseline(self):
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), "oracle_battery_upper_bound").validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "policy", {"policy": "oracle_battery_upper_bound"}, ("D01",), "x", 0).validate()
    def test_candidate_must_trace_and_stay_in_registry(self):
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"chargers": 9}, (), "x", 0).validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"voltage": 9}, ("D01",), "x", 0).validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"grid_mw": 3.0}, ("D01",), "x", 0).validate(spec(ResourceSpec(8, 4, 2, 2), bounds={"grid_mw": (4.0, 6.0)}))
    def test_diagnosis_rules(self):
        with self.assertRaises(ContractError): FailureDiagnosis("D1", "c", "policy_limited", "x", "m", False, ()).validate()
        with self.assertRaises(ContractError): FailureDiagnosis("D1", "c", "policy_limited", "x", "m", True, (EvidenceRef("a", "c", "m", 1),)).validate()
    def test_heldout_must_be_new(self):
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), held=(ALL54[0],)).validate()
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), hseeds=(0, 1)).validate()
    def test_json_roundtrip(self):
        s = spec(ResourceSpec(8, 4, 2, 2, pads=6), stress=("soc50",), charger_kw=350.0, energy_kwh=175.0); s.validate(); s2 = ScenarioSpec.from_dict(json.loads(json.dumps(s.to_dict()))); self.assertEqual(s2, s); self.assertEqual(s2.digest(), s.digest())
    def test_cost_model_is_hypothetical(self):
        self.assertIn("hypothetical", CostModel().units.lower())
        with self.assertRaises(ContractError): CostModel(per_charger=-1).validate()

class Scale(unittest.TestCase):
    def test_engine_is_scale_invariant(self):
        """350 kW chargers, 175 kWh aircraft, 1.5 MW grid, 0.75 MWh/0.5 MW storage must behave exactly like 500 kW / 250 kWh / 2.142857 MW / 1.07 MWh / 0.714 MW (times are unchanged)."""
        k = 500 / 350; res = ResourceSpec(4, 1.5, 0.75, 0.5, 6); s = spec(res, charger_kw=350.0, energy_kwh=175.0, turnaround_min=10.0); c = Condition(6, .5, 120, 1)
        for seed in range(4):
            sc, r = L.run_one(s, res, "least_laxity", c, seed)
            d2 = E.Design(4, 1.5 * k, 0.75 * k, 0.5 * k, 6); sc2 = E.round35_scenario(6, .5, 120, 1, seed, energy_kwh=250.0, turnaround_min=10.0); r2 = E.run(d2, sc2, E.LeastLaxity())
            self.assertEqual((r.done, r.max_delay, r.finish, r.interrupted_jobs, r.deadline_misses), (r2.done, r2.max_delay, r2.finish, r2.interrupted_jobs, r2.deadline_misses))
    def test_bound_reports_user_kwh(self):
        res = ResourceSpec(24, 4.0, 2.0, 2.0); s = spec(res); sc = E.round35_scenario(4, .25, 120, 0, 0, **{}); b = L.energy_bound(s, res, sc); self.assertAlmostEqual(b["required_kwh"], 6000.0)
        s2 = spec(ResourceSpec(24, 4.0 * .7, 2.0 * .7, 2.0 * .7), charger_kw=350.0, energy_kwh=175.0); sc2 = L.make_scenario(s2, Condition(4, .25, 120, 0), 0); b2 = L.energy_bound(s2, s2.baseline, sc2)
        self.assertAlmostEqual(b2["required_kwh"], 24 * 175.0); self.assertAlmostEqual(b2["shortfall_kwh"] / b2["required_kwh"], b["shortfall_kwh"] / b["required_kwh"], places=6)
    def test_hand_checkable_bound(self):
        """Jitter-free arrivals, interval 4, grid 4 MW -> 1 MW for 120 min from t=30, 2 MWh storage at 2 MW, 24 x 250 kWh: deliverable <= 5441.67 kWh (docs/ROUND6_VALIDATION.md section 7)."""
        res = ResourceSpec(24, 4.0, 2.0, 2.0); s = spec(res); sc = E.Scenario(arrivals=tuple(4.0 * i for i in range(24)), energy_kwh=(250.0,) * 24, disruption_start=30.0, duration=120.0, remaining=.25)
        b = L.energy_bound(s, res, sc); self.assertAlmostEqual(b["deliverable_upper_bound_kwh"], 5441.667, places=2); self.assertTrue(b["infeasible"])

class Bound(unittest.TestCase):
    def test_bound_never_contradicts_a_passing_run(self):
        res = ResourceSpec(8, 4.0, 3.0, 2.0); s = spec(res)
        for c in ALL54[::6]:
            for seed in range(3):
                sc = L.make_scenario(s, c, seed); run = E.run(L.to_design(s, res), sc, E.FCFS())
                if L.passes(s.objective, run): self.assertFalse(L.energy_bound(s, res, sc)["infeasible"], f"{c.key()} seed {seed}")
    def test_no_registered_policy_passes_a_proven_infeasible_condition(self):
        res = ResourceSpec(8, 4.0, 2.0, 2.0); s = spec(res); c = Condition(4, .25, 120, 0)
        for p in REGISTRY["causal_policies"]:
            for seed in range(5): self.assertFalse(L.passes(s.objective, L.run_one(s, res, p, c, seed)[1]), f"{p} seed {seed}")
    def test_finish_limit_tightens_bound(self):
        res = ResourceSpec(24, 4.0, 2.0, 2.0); sc = E.round35_scenario(30, .5, 120, 0, 0)
        self.assertFalse(L.energy_bound(spec(res, objective=Objective(max_finish_min=1e6)), res, sc)["infeasible"]); self.assertTrue(L.energy_bound(spec(res), res, sc)["infeasible"])

class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s_pol = spec(ResourceSpec(7, 4.0, 2.0, 2.0), stress=("soc50", "surge")); cls.r_pol = L.run_loop(cls.s_pol)
        cls.s_pad = spec(ResourceSpec(8, 7.0, 2.0, 2.0, pads=5)); cls.r_pad = L.run_loop(cls.s_pad)
        cls.s_ok = spec(ResourceSpec(8, 4.0, 3.0, 2.0)); cls.r_ok = L.run_loop(cls.s_ok)
    def test_deterministic_digest(self): self.assertEqual(L.run_loop(self.s_pol).result_digest(), self.r_pol.result_digest())
    def test_policy_limited_and_infeasible_kept_apart(self):
        kinds = [d.kind for d in self.r_pol.diagnoses]; self.assertEqual(kinds.count("energy_infeasible_in_window"), 3); self.assertEqual(kinds.count("policy_limited"), 5)
        for d in self.r_pol.diagnoses: d.validate(); self.assertEqual(d.proven_infeasible, d.kind == "energy_infeasible_in_window")
    def test_every_evidence_ref_is_recomputable(self):
        s = self.s_pol; n = 0
        for d in self.r_pol.diagnoses:
            c = next(x for x in s.conditions if x.key() == d.condition)
            for e in d.evidence:
                if e.source == "baseline.metrics": self.assertEqual(getattr(L.metrics(s, [L.run_one(s, s.baseline, s.baseline_policy, c, sd)[1] for sd in s.seeds]), e.metric), e.value)
                elif e.source == "bound.closed_form":
                    b = [L.energy_bound(s, s.baseline, L.make_scenario(s, c, sd)) for sd in s.seeds]
                    self.assertEqual({"shortfall_kwh_min": min(x["shortfall_kwh"] for x in b), "shortfall_kwh_max": max(x["shortfall_kwh"] for x in b), "required_kwh": b[0]["required_kwh"], "battery_pool_kwh": b[0]["pool_kwh"]}[e.metric], e.value)
                elif e.source.startswith("probe.policy:"): self.assertEqual(L.metrics(s, [L.run_one(s, s.baseline, e.source.split(":", 1)[1], c, sd)[1] for sd in s.seeds]).pass_rate, e.value)
                else: self.fail(e.source)
                n += 1
        self.assertGreater(n, 40)
    def test_pad_bound_found_by_counterfactual(self):
        d = next(x for x in self.r_pad.diagnoses if x.kind == "pad_bound"); self.assertTrue(any(e.source == "probe.pads_unlimited" and e.value == 1.0 for e in d.evidence))
        self.assertTrue(any("pads" in c.changes and c.changes["pads"] > 5 for c in self.r_pad.candidates)); self.assertEqual(max(m.pass_rate for m in self.r_pad.retest.values()), 1.0)
    def test_bottlenecks_are_recomputable_and_name_pads(self):
        b = self.r_pad.bottlenecks; self.assertIn("landing pads", b); s = self.s_pad
        rr = L.evaluate(s, replace(s.baseline, pads=b["landing pads"]["relaxed_design"]["pads"]), s.baseline_policy, s.conditions, s.seeds); self.assertEqual(L.metrics(s, [x for v in rr.values() for x in v]).pass_rate, b["landing pads"]["pass_rate"])
        self.assertEqual(max((k for k in b if k != "everything at once"), key=lambda k: b[k]["gain"]), "landing pads")
    def test_necessary_condition_candidate_is_not_assumed_sufficient(self):
        """Both relaxations satisfy the closed-form necessary condition (the energy bound no longer proves the condition infeasible), but the test's own point is that
        this does not entail the heuristic policy can realize it: the single proven-infeasible condition (i4|r0.25|d120|l0, 0/5 under the baseline) must still show every
        aircraft completing (energy is no longer the obstacle) while still breaching the completion-delay objective on at least one seed (so the candidate still fails it) --
        i.e. the failure mode changes from energy-bound to policy-limited, it does not disappear."""
        conds = tuple(Condition(i, r, d, 0) for i in (4, 6) for r in (.25, .5) for d in (60, 120)); r = L.run_loop(spec(ResourceSpec(8, 4.0, 2.0, 2.0), conds=conds))
        once_infeasible = next(d.condition for d in r.diagnoses if d.kind == "energy_infeasible_in_window"); self.assertEqual(once_infeasible, "i4|r0.25|d120|l0")
        g = [c for c in r.candidates if "grid_mw" in c.changes and len(c.changes) == 1]; self.assertEqual(len(g), 1); self.assertLess(r.retest[g[0].id].pass_rate, 1.0)
        bt = [c for c in r.candidates if "battery_mwh" in c.changes][0]
        res, pol = L._apply(s := r.scenario, bt); rr = L.evaluate(s, res, pol, s.conditions, s.seeds, None, None)[once_infeasible]
        self.assertTrue(all(run.done == 24 for run in rr), "the necessary battery increase should remove the energy shortfall (every aircraft finishes charging)")
        self.assertTrue(any(run.max_delay > s.objective.max_completion_delay_min for run in rr), "but the heuristic policy still breaches the delay rule on this condition: necessary is not sufficient")
        self.assertLess(r.retest[bt.id].pass_rate, 1.0, "so the candidate must still fail retest overall -- a candidate must never be reported as passing on the strength of the bound alone")
        self.assertIn("discharge_mw increase", r.pruned_candidates)
    def test_conservation_and_limits(self):
        for r in (self.r_pol, self.r_pad, self.r_ok):
            for m in list(r.retest.values()) + [v.metrics for v in r.validation] + list(r.challenge.values()): self.assertLess(m.conservation_max_err_kwh, 1e-6); self.assertEqual((m.soc_violations, m.power_violations), (0, 0))
    def test_retest_baseline_equals_baseline(self): self.assertEqual(self.r_pol.retest["baseline"], self.r_pol.baseline)
    def test_all_pass_scenario_has_no_candidates(self): self.assertEqual(self.r_ok.candidates, ()); self.assertTrue(all(d.kind == "passes" for d in self.r_ok.diagnoses)); self.assertEqual(self.r_ok.bottlenecks, {})
    def test_heldout_ledger(self):
        led = {}; s = spec(ResourceSpec(8, 4.0, 3.0, 2.0), conds=ALL54[:6]); L.run_loop(s, ledger=led)
        with self.assertRaises(L.LedgerError): L.run_loop(s, ledger=led)
    def test_candidates_registry_only(self):
        for r in (self.r_pol, self.r_pad):
            ids = {d.id for d in r.diagnoses}
            for c in r.candidates: c.validate(r.scenario); self.assertTrue(set(c.from_diagnoses) <= ids)
    def test_challenge_cannot_improve(self):
        for n, m in self.r_pol.challenge.items(): self.assertLessEqual(m.pass_rate, self.r_pol.baseline.pass_rate + 1e-9, n)
    def test_events_are_real_and_ordered(self):
        ev = [e["stage"] for e in self.r_pol.events]; self.assertEqual(ev, ["simulate", "challenge", "compare", "diagnose", "modify", "retest", "verify", "explain"])   # compare: every causal policy on the baseline (Batch A)
        runs = [e["runs"] for e in self.r_pol.events]; self.assertEqual(runs, sorted(runs)); self.assertEqual(self.r_pol.reproducibility.total_runs, L.Budget().runs + self.r_pol.reproducibility.total_runs)
    def test_json_serialisable(self): json.dumps(self.r_pol.to_dict(), default=str)

class Budget(unittest.TestCase):
    def test_run_limit_stops_the_loop(self):
        with self.assertRaises(L.BudgetExceeded): L.run_loop(spec(ResourceSpec(8, 4.0, 2.0, 2.0)), budget=L.Budget(max_runs=50))
    def test_time_limit(self):
        with self.assertRaises(L.BudgetExceeded): L.run_loop(spec(ResourceSpec(8, 4.0, 2.0, 2.0)), budget=L.Budget(max_seconds=0.0))
    def test_cancel(self):
        n = [0]
        def cancel(): n[0] += 1; return n[0] > 30
        with self.assertRaises(L.BudgetExceeded) as cm: L.run_loop(spec(ResourceSpec(8, 4.0, 2.0, 2.0)), budget=L.Budget(cancel=cancel))
        self.assertIn("cancelled", str(cm.exception))
    def test_failed_run_does_not_burn_the_heldout_ledger(self):
        led = {}
        try: L.run_loop(spec(ResourceSpec(8, 4.0, 3.0, 2.0), conds=ALL54[:6]), ledger=led, budget=L.Budget(max_runs=35))
        except L.BudgetExceeded: pass
        self.assertEqual(led, {})
    def test_default_investigation_is_small(self):
        s, _ = AD.build_spec(PAYLOAD); r = L.run_loop(s); self.assertLess(r.reproducibility.total_runs, 5000)

class Adapter(unittest.TestCase):
    def test_builds_and_reports_interpretation(self):
        s, i = AD.build_spec(PAYLOAD); s.validate(); self.assertEqual((i["landing_pads"], i["chargers"], i["assumed_grid_mw"]), (4, 4, 2.5)); self.assertEqual(i["arrival_interval_min"]["source"], "default")
        self.assertEqual(len(s.conditions), 18); self.assertTrue(set(c.key() for c in s.conditions).isdisjoint(c.key() for c in s.heldout_conditions))
    def test_missing_inputs_are_asked_for_not_guessed(self):
        for p, key in ((dict(assumptions=dict(pads=2), energy=dict(kwh_per_charge=100)), "grid_mw"), (dict(stress=dict(grid_mw=1.0)), "kwh_per_charge")):
            with self.assertRaises(AD.InputError) as cm: AD.build_spec(p)
            self.assertIn(key, cm.exception.missing)
    def test_rejects_unknown_and_out_of_range(self):
        bad = [dict(PAYLOAD, extra=1), dict(PAYLOAD, stress=dict(grid_mw=1e9)), dict(PAYLOAD, stress=dict(grid_mw=1.0, policy="oracle_battery_upper_bound")), dict(PAYLOAD, energy=dict(kwh_per_charge=175, bess_kw=100)),
               dict(PAYLOAD, assumptions=dict(pads=999)), dict(PAYLOAD, energy=dict(kwh_per_charge="x")), dict(PAYLOAD, energy=dict(kwh_per_charge=True)), dict(PAYLOAD, assumptions="no"), [1]]
        for p in bad:
            with self.assertRaises(AD.InputError): AD.build_spec(p)
    def test_interval_from_flights(self):
        p = json.loads(json.dumps(PAYLOAD)); p["energy"].update(flights_per_day=40, operating_hours=10); s, i = AD.build_spec(p); self.assertEqual(i["arrival_interval_min"], dict(value=15.0, source="from flights per day and operating hours"))
    def test_no_storage_skips_storage_stressors(self):
        p = json.loads(json.dumps(PAYLOAD)); p["energy"].pop("bess_kw"); p["energy"].pop("bess_kwh"); s, _ = AD.build_spec(p); self.assertNotIn("soc50", s.stress); self.assertIn("surge", s.stress)
    def test_single_charger_never_loses_all_chargers(self):
        p = json.loads(json.dumps(PAYLOAD)); p["assumptions"]["charging_units"] = 1; s, _ = AD.build_spec(p); self.assertTrue(all(c.lost_chargers == 0 for c in s.conditions + s.heldout_conditions))
    def test_scenario_changes_round_trip(self):
        self.assertEqual(AD.scenario_changes(dict(changes=dict(pads=6, grid_mw=3.0, battery_mwh=2.5, discharge_mw=1.5, chargers=5, policy="least_laxity"))),
                         dict(assumptions=dict(pads=6, charging_units=5), energy=dict(bess_kwh=2500.0, bess_kw=1500.0), stress=dict(grid_mw=3.0, policy="least_laxity")))

class View(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s, cls.i = AD.build_spec(PAYLOAD); cls.r = L.run_loop(cls.s); cls.v = V.summarize(cls.r, cls.i)
    def test_direct_answer_numbers_come_from_the_report(self):
        b = self.r.baseline; self.assertIn(f"{b.passed} of {b.runs}", self.v["direct_answer"])
    def test_every_number_in_limiting_resource_text_matches_bottlenecks(self):
        lim = self.v["limiting_resource"]; self.assertIsNotNone(lim)
        for part in ("normal_day", "outage"):
            if lim.get(part): self.assertEqual(lim[part]["pass_rate_if_relaxed"], self.r.bottlenecks[lim[part]["resource"]][part]["pass_rate"]); self.assertEqual(lim[part]["baseline_pass_rate"], self.r.bottlenecks[lim[part]["resource"]][part]["baseline"])
    def test_alternatives_trace_to_diagnoses_and_carry_scenario_changes(self):
        ids = {d["id"] for d in self.v["diagnoses"]}
        for a in self.v["alternatives"]: self.assertTrue(set(a["from_diagnoses"]) <= ids); self.assertTrue(any(a["scenario_changes"][k] for k in a["scenario_changes"]))
    def test_verdict_split_and_outcomes_are_consistent_with_measured_results(self):
        v, b = self.v, self.r.baseline
        self.assertEqual(v["split"]["normal"]["passed"] + v["split"]["outage"]["passed"], b.passed)
        self.assertEqual(v["split"]["normal"]["runs"] + v["split"]["outage"]["runs"], b.runs)
        self.assertEqual(v["verdict"]["alternatives_tried"], len(v["alternatives"]))
        for a in v["alternatives"]:
            self.assertIn(a["outcome"], ("meets_rule", "improved", "not_verified", "no_improvement"))
            if a["outcome"] in ("meets_rule", "improved"): self.assertIsNotNone(a["held_out"])
            if a["outcome"] == "meets_rule": self.assertEqual(a["held_out"]["pass_rate"], 1.0)
    def test_next_steps_only_when_grounded_and_failed_alternatives_not_recommended(self):
        s, i = AD.build_spec(dict(assumptions=dict(pads=4, charging_units=2), energy=dict(charger_kw=350, kwh_per_charge=250), stress=dict(grid_mw=2.5)))
        v = V.summarize(L.run_loop(s), i)
        self.assertTrue(v["next_steps"]); self.assertTrue(all(x["because"] for x in v["next_steps"]))
        if v["verdict"]["alternatives_better"] == 0:
            self.assertTrue(any("did not improve" in x["text"] or "improved on your design" in x["text"] for x in v["next_steps"]))
            self.assertTrue(all(a["outcome"] in ("no_improvement", "not_verified") for a in v["alternatives"]))
    def test_every_candidate_kind_can_be_described_and_summarised(self):
        self.assertIn("schedule by 'just_in_time'", V._fmt({"policy": "just_in_time"})); self.assertIn("grid capacity 3.12 MW", V._fmt({"grid_mw": 3.12}))
        s, i = AD.build_spec(dict(assumptions=dict(pads=4, charging_units=2), energy=dict(charger_kw=350, kwh_per_charge=120), stress=dict(grid_mw=2.5, arrival_interval_min=15)))
        v = V.summarize(L.run_loop(s), i); self.assertTrue(any("schedule by" in a["description"] for a in v["alternatives"]))
        self.assertTrue(all(a["outcome"] != "not_verified" or a["held_out"] is None for a in v["alternatives"]))
    def test_breaking_points_are_tested_conditions_only_and_add_up(self):
        b, r = self.v["breaking_points"], self.r
        self.assertEqual(b["tested"], len(r.scenario.conditions)); self.assertEqual({x["condition"] for x in b["rows"]}, {c.key() for c in r.scenario.conditions})
        self.assertEqual(sum(x["passed"] for x in b["rows"]), r.baseline.passed); self.assertEqual(sum(x["runs"] for x in b["rows"]), r.baseline.runs)
        tested = {ax: {x["axes"][ax] for x in b["rows"]} for ax in b["by_axis"]}
        for ax, a in b["by_axis"].items():
            self.assertEqual({v["value"] for v in a["values"]}, tested[ax])                       # no value that was not run
            self.assertEqual(sum(v["passed"] for v in a["values"]), r.baseline.passed)
        sev = [x["severity"] for x in b["rows"]]; self.assertEqual(sev, sorted(sev, key=["failed", "partly", "met"].index))
        for n in b["next"]: self.assertTrue(any(x["kind"] == n["kind"] for x in b["rows"])); self.assertEqual(n["count"], sum(1 for x in b["rows"] if x["kind"] == n["kind"]))
    def test_normal_and_disrupted_splits_add_up_to_the_reported_totals(self):
        sp = self.v["baseline_split"]["train"]; self.assertEqual(sum(x[0] for x in sp.values()), self.r.baseline.passed); self.assertEqual(sum(x[1] for x in sp.values()), self.r.baseline.runs)
        for a in self.v["alternatives"]:
            t = a["split"]["train"]; m = self.r.retest[a["id"]]; self.assertEqual(sum(x[0] for x in t.values()), m.passed); self.assertEqual(sum(x[1] for x in t.values()), m.runs)
            if a["held_out"]: h = a["split"]["held_out"]; self.assertEqual(sum(x[0] for x in h.values()), a["held_out"]["passed"]); self.assertEqual(sum(x[1] for x in h.values()), a["held_out"]["runs"])
            else: self.assertNotIn("held_out", a["split"])
    def test_combined_candidates_are_bounded_traceable_and_not_assumed_to_help(self):
        s, i = AD.build_spec(dict(assumptions=dict(pads=4, charging_units=2), energy=dict(charger_kw=350, kwh_per_charge=120), stress=dict(grid_mw=2.5, arrival_interval_min=15)))
        r = L.run_loop(s); pairs = [c for c in r.candidates if len(c.changes) > 1 and c.kind != "joint"]; self.assertTrue(pairs);   # joint (policy + equipment) candidates: tests/test_adapt.py
        self.assertLessEqual(len(pairs), L.MAX_PAIRS + L.MAX_COMPLEMENTS)
        ids = {d.id for d in r.diagnoses}; singles = {c.id: c for c in r.candidates if len(c.changes) == 1}
        for c in pairs:
            self.assertEqual(c.kind, "resource"); self.assertNotIn("policy", c.changes); self.assertTrue(set(c.from_diagnoses) <= ids and c.from_diagnoses)
            self.assertIn(c.id, r.retest); self.assertIn(c.id, r.splits)
            res = replace(s.baseline, **c.changes); self.assertAlmostEqual(c.hypothetical_capital_delta, s.cost_model.capital(res) - s.cost_model.capital(s.baseline), places=5)
        v = V.summarize(r, i)
        for a in v["alternatives"]:
            if a["outcome"] in ("meets_rule", "improved"): self.assertIsNotNone(a["held_out"])      # a pair is never "Improved" without a held-out test
        self.assertLessEqual(len(r.validation), 4)                                                 # verification cost does not grow with the number of candidates
    def test_no_pairs_when_nothing_failed_and_budget_is_respected(self):
        s, i = AD.build_spec(dict(assumptions=dict(pads=8, charging_units=8), energy=dict(charger_kw=500, kwh_per_charge=100), stress=dict(grid_mw=10, arrival_interval_min=20)))
        r = L.run_loop(s)
        if r.baseline.pass_rate == 1.0: self.assertFalse([c for c in r.candidates if len(c.changes) > 1])
        with self.assertRaises(L.BudgetExceeded): L.run_loop(s, budget=L.Budget(max_runs=5))
    def test_infeasibility_statement_when_present(self):
        s, i = AD.build_spec(dict(assumptions=dict(pads=8, charging_units=8), energy=dict(charger_kw=500, kwh_per_charge=250, bess_kw=2000, bess_kwh=2000, flights_per_day=360, operating_hours=6), stress=dict(grid_mw=4.0, arrival_interval_min=4)))
        v = V.summarize(L.run_loop(s), i); self.assertIsNotNone(v["infeasibility"]); self.assertIn("perfect foresight", v["infeasibility"]["statement"]); self.assertGreater(v["infeasibility"]["shortfall_kwh_min"], 0)
    def test_research_corrections_are_present_and_no_forbidden_claims(self):
        txt = " ".join(self.v["research_notes"] + self.v["limitations"] + [self.v["determination"]]).lower()
        for must in ("only the all-maximum design passed", "not 100%" if False else "92-93%", "synthetic", "waiting time to start charging", "not measured"): self.assertIn(must.split("[")[0], txt)
        for bad in ("guarantees", "is approved", "compliant with", "will save", "proven safe"): self.assertNotIn(bad, " ".join(self.v["research_notes"]).lower())
    def test_passport_items_have_known_bases_and_external_verification(self):
        items = V.passport_items(self.v); self.assertTrue({i["basis"] for i in items} <= {"calculated", "gap", "external_verification", "stated"}); self.assertTrue(any(i["basis"] == "external_verification" for i in items))
        md = V.passport_markdown(self.v); self.assertIn("simulation-based planning aid", md); self.assertIn("hypothetical", md)
    def test_reproducibility_metadata(self):
        r = self.v["reproducibility"]; self.assertEqual(len(r["spec_digest"]), 64); self.assertEqual(len(r["result_digest"]), 64); self.assertEqual(r["schema_version"], SCHEMA_VERSION)
    def test_engine_file_matches_validated_research_engine(self):
        # sim.py must stay byte-identical to the validated innovation_lab engine (26 tests there); the check is skipped where the research folder is not present
        ref = Path(__file__).resolve().parents[2] / "innovation_lab" / "engine" / "sim_engine.py"
        if not ref.exists(): self.skipTest("innovation_lab not present")
        self.assertEqual(ref.read_bytes(), (Path(__file__).resolve().parents[1] / "lab" / "evo" / "sim.py").read_bytes())

if __name__ == "__main__": unittest.main()


class TestComplements(unittest.TestCase):
    def test_complementary_pairs_are_bounded_traceable_and_tested(self):
        from experimental.lab.evo import adapter as AD, loop as L
        spec, _ = AD.build_spec(dict(assumptions=dict(pads=2, charging_units=3), energy=dict(kwh_per_charge=250, charger_kw=500, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5)))
        r = L.run_loop(spec); comp = [c for c in r.candidates if c.rationale.startswith("Complementary pair")]
        self.assertTrue(comp); self.assertLessEqual(len(comp), L.MAX_COMPLEMENTS)
        for c in comp: self.assertTrue(c.from_diagnoses); self.assertIn(c.id, r.retest); self.assertGreater(len(c.changes), 1)   # traced to a diagnosis, actually retested, never assumed
        ids = [c.id for c in r.candidates]; self.assertEqual(len(ids), len(set(ids)))

