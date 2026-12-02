"""Deterministic tests for the Evolution Engine contracts and closed loop. No network, no model, no randomness beyond seeded generators.
Run from innovation_lab/:  python3 -m unittest discover -s evolution -p "test_evolution.py"
"""
import json, sys, unittest, itertools
from dataclasses import replace
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "audit"))
from loop import *

ALL54 = tuple(Condition(i, r, d, l) for i in (4, 5, 6) for r in (.25, .5, .75) for d in (60, 120) for l in (0, 1, 2))
HELD = (Condition(3, .4, 90, 0), Condition(5, .4, 90, 1), Condition(4, .15, 90, 0))
def spec(res, pol="fcfs", conds=ALL54, seeds=tuple(range(5)), **kw):
    return ScenarioSpec("t", res, pol, kw.pop("objective", Objective()), conds, seeds, kw.pop("held", HELD), kw.pop("hseeds", tuple(range(100, 103))), **kw)

def _lp(tc):
    try: import prove_infeasibility as P
    except ImportError as e: tc.skipTest(f"LP cross-check skipped: {e} (install numpy and scipy to enable)"); 
    return P

class Contracts(unittest.TestCase):
    def test_resource_range(self):
        with self.assertRaises(ContractError): ResourceSpec(0, 4, 2, 2).validate()
        with self.assertRaises(ContractError): ResourceSpec(8, 99, 2, 2).validate()
        ResourceSpec(8, 4.0, 2.0, 2, pads=6).validate()
    def test_oracle_is_not_a_candidate_or_baseline(self):
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), "oracle_battery_upper_bound").validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "policy", {"policy": "oracle_battery_upper_bound"}, ("D01",), "x", 0).validate()
    def test_candidate_must_trace_and_stay_in_registry(self):
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"chargers": 9}, (), "x", 0).validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"voltage": 9}, ("D01",), "x", 0).validate()
        with self.assertRaises(ContractError): CandidateModification("C1", "resource", {"grid_mw": 3.0}, ("D01",), "x", 0).validate(spec(ResourceSpec(8, 4, 2, 2), bounds={"grid_mw": (4.0, 6.0)}))
    def test_diagnosis_needs_evidence_and_only_bound_may_prove_infeasibility(self):
        with self.assertRaises(ContractError): FailureDiagnosis("D1", "c", "policy_limited", "x", "m", False, ()).validate()
        with self.assertRaises(ContractError): FailureDiagnosis("D1", "c", "policy_limited", "x", "m", True, (EvidenceRef("a", "c", "m", 1),)).validate()
        with self.assertRaises(ContractError): FailureDiagnosis("D1", "c", "made_up", "x", "m", False, (EvidenceRef("a", "c", "m", 1),)).validate()
    def test_heldout_must_be_new_conditions_and_new_seeds(self):
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), held=(ALL54[0],)).validate()
        with self.assertRaises(ContractError): spec(ResourceSpec(8, 4, 2, 2), hseeds=(0, 1)).validate()
    def test_json_roundtrip_and_digest_stable(self):
        s = spec(ResourceSpec(8, 4, 2, 2, pads=6), stress=("soc50",)); s.validate()
        s2 = ScenarioSpec.from_dict(json.loads(json.dumps(s.to_dict()))); self.assertEqual(s2.digest(), s.digest()); self.assertEqual(s2, s)
    def test_cost_model_is_labelled_hypothetical_and_rejects_negative(self):
        self.assertIn("hypothetical", CostModel().units.lower())
        with self.assertRaises(ContractError): CostModel(per_charger=-1).validate()
    def test_original_metric_is_preserved(self):
        s = spec(ResourceSpec(8, 4.0, 3.0, 2), conds=ALL54[:12]); rs = [r for v in evaluate(s, s.baseline, "fcfs", s.conditions, s.seeds).values() for r in v]; m = metrics(s, rs)
        self.assertGreaterEqual(m.pass_rate_initial_wait_only, m.pass_rate)

class Bound(unittest.TestCase):
    def test_bound_matches_independent_LP(self):
        P = _lp(self); d = E.Design(24, 4.0, 2.0, 2); res = ResourceSpec(24, 4.0, 2.0, 2); s = spec(res)
        for seed in (0, 3, 5):
            sc = E.round35_scenario(4, .25, 120, 0, seed); lp, st = P.bound_B(d, sc); b = energy_bound(s, res, sc)
            self.assertEqual(st, 0); self.assertAlmostEqual(b["deliverable_upper_bound_kwh"], lp, places=3); self.assertTrue(b["infeasible"])
    def test_bound_matches_saved_proof_values(self):          # needs no scipy: compares with audit/infeasibility_proof.json written by the independent audit
        res = ResourceSpec(24, 4.0, 2.0, 2); s = spec(res); saved = json.loads((HERE.parent / "audit" / "infeasibility_proof.json").read_text())["rows"]
        for r in saved: self.assertAlmostEqual(energy_bound(s, res, E.round35_scenario(4, .25, 120, 0, r["seed"]))["deliverable_upper_bound_kwh"], r["closed_form_bound_kwh"], places=1)
    def test_bound_matches_LP_when_battery_power_or_grid_binds(self):
        P = _lp(self)
        for (ch, g, mwh, dis, rem, dur, interval) in [(24, 4.0, 4.0, 0.5, .25, 120, 4), (24, 4.0, 4.0, 1.0, .25, 120, 4), (24, 6.0, 2.0, 2, .5, 60, 4), (6, 4.0, 2.0, 2, .5, 120, 4), (24, 2.0, 1.0, 1, .25, 60, 4), (24, 4.0, 4.0, 3, .25, 120, 12), (24, 4.0, 4.0, 3, .0, 120, 15), (24, 4.0, 2.0, 2, .5, 120, 25), (24, 4.0, 2.0, 2, .5, 120, 30), (24, 6.0, 8.0, 4, .75, 120, 20)]:
            res = ResourceSpec(ch, g, mwh, dis); s = spec(res, objective=Objective(max_finish_min=1e6)); d = E.Design(ch, g, mwh, dis)   # LP has no finish limit, so compare like with like
            for seed in (0, 4):
                sc = E.round35_scenario(interval, rem, dur, 0, seed); lp, _ = P.bound_B(d, sc); b = energy_bound(s, res, sc)
                self.assertAlmostEqual(min(b["required_kwh"], lp), b["deliverable_upper_bound_kwh"], places=2, msg=str((ch, g, mwh, dis, rem, dur, interval, seed)))
    def test_finish_limit_is_part_of_the_objective_and_tightens_the_bound(self):
        res = ResourceSpec(24, 4.0, 2.0, 2); sc = E.round35_scenario(30, .5, 120, 0, 0)
        loose = energy_bound(spec(res, objective=Objective(max_finish_min=1e6)), res, sc); tight = energy_bound(spec(res), res, sc)
        self.assertFalse(loose["infeasible"]); self.assertTrue(tight["infeasible"])       # aircraft arriving after ~min 210 cannot finish by the 240-min limit
    def test_bound_never_below_what_a_real_run_delivers_within_deadlines(self):
        res = ResourceSpec(8, 4.0, 3.0, 2); s = spec(res)
        for c in ALL54[::6]:
            for seed in range(3):
                sc = make_scenario(s, c, seed); run = E.run(to_design(res), sc, E.FCFS()); b = energy_bound(s, res, sc)
                if passes(s.objective, run): self.assertFalse(b["infeasible"], f"{c.key()} seed {seed}: bound says infeasible but a policy passed")
    def test_no_registered_policy_passes_a_proven_infeasible_condition(self):
        res = ResourceSpec(8, 4.0, 2.0, 2); s = spec(res); c = Condition(4, .25, 120, 0)
        for p in REGISTRY["causal_policies"]:
            for seed in range(5): self.assertFalse(passes(s.objective, run_one(s, res, p, c, seed)[1]), f"{p} seed {seed} passed a condition proven infeasible - bound or objective is wrong")

class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s_pol = spec(ResourceSpec(7, 4.0, 2.0, 2), stress=("soc50", "surge")); cls.r_pol = run_loop(cls.s_pol)
        cls.s_pad = spec(ResourceSpec(8, 7.0, 2.0, 2, pads=5)); cls.r_pad = run_loop(cls.s_pad)
        cls.s_ok = spec(ResourceSpec(8, 4.0, 3.0, 2)); cls.r_ok = run_loop(cls.s_ok)
    def test_deterministic_digest(self):
        again = run_loop(self.s_pol); self.assertEqual(again.result_digest(), self.r_pol.result_digest())
    def test_policy_limited_and_infeasible_both_found_and_kept_apart(self):
        kinds = [d.kind for d in self.r_pol.diagnoses]; self.assertEqual(kinds.count("energy_infeasible_in_window"), 3); self.assertEqual(kinds.count("policy_limited"), 5)
        for d in self.r_pol.diagnoses: d.validate(); self.assertEqual(d.proven_infeasible, d.kind == "energy_infeasible_in_window")
    def test_every_evidence_ref_is_recomputable(self):
        s = self.s_pol; checked = 0
        for d in self.r_pol.diagnoses:
            c = next(x for x in s.conditions if x.key() == d.condition)
            for e in d.evidence:
                if e.source == "baseline.metrics":
                    m = metrics(s, [run_one(s, s.baseline, s.baseline_policy, c, sd)[1] for sd in s.seeds]); self.assertEqual(getattr(m, e.metric), e.value)
                elif e.source == "bound.closed_form":
                    b = [energy_bound(s, s.baseline, make_scenario(s, c, sd)) for sd in s.seeds]
                    exp = {"shortfall_kwh_min": min(x["shortfall_kwh"] for x in b), "shortfall_kwh_max": max(x["shortfall_kwh"] for x in b), "required_kwh": b[0]["required_kwh"], "battery_pool_kwh": b[0]["pool_kwh"]}[e.metric]
                    self.assertEqual(exp, e.value)
                elif e.source.startswith("probe.policy:"):
                    p = e.source.split(":", 1)[1]; self.assertEqual(metrics(s, [run_one(s, s.baseline, p, c, sd)[1] for sd in s.seeds]).pass_rate, e.value)
                else: self.fail(e.source)
                checked += 1
        self.assertGreater(checked, 40)
    def test_pad_bound_found_by_counterfactual_and_candidate_raises_pads(self):
        kinds = {d.kind for d in self.r_pad.diagnoses}; self.assertIn("pad_bound", kinds)
        d = next(x for x in self.r_pad.diagnoses if x.kind == "pad_bound"); self.assertTrue(any(e.source == "probe.pads_unlimited" and e.value == 1.0 for e in d.evidence))
        self.assertTrue(any("pads" in c.changes and c.changes["pads"] > 5 for c in self.r_pad.candidates))
        best = max(self.r_pad.retest.values(), key=lambda m: m.pass_rate); self.assertEqual(best.pass_rate, 1.0)
    def test_necessary_condition_candidate_is_not_assumed_sufficient(self):
        # 8 chargers / 4 MW / 2 MWh: grid 5.5 MW removes the energy-bound proof for i4|r0.25|d120 but is NOT enough; the engine must retest and report that, not claim a fix
        conds = tuple(Condition(i, r, d, 0) for i in (4, 6) for r in (.25, .5) for d in (60, 120)); s = spec(ResourceSpec(8, 4.0, 2.0, 2), conds=conds, seeds=tuple(range(5))); r = run_loop(s)
        grid = [c for c in r.candidates if "grid_mw" in c.changes]; self.assertEqual(len(grid), 1); self.assertEqual(grid[0].changes["grid_mw"], 5.5)
        self.assertLess(r.retest[grid[0].id].pass_rate, 1.0); batt = [c for c in r.candidates if "battery_mwh" in c.changes][0]; self.assertEqual(r.retest[batt.id].pass_rate, 1.0)
        self.assertIn("discharge_mw increase", r.pruned_candidates)
    def test_all_runs_conserve_energy_and_respect_limits(self):
        for r in (self.r_pol, self.r_pad, self.r_ok):
            for m in list(r.retest.values()) + [v.metrics for v in r.validation] + list(r.challenge.values()):
                self.assertLess(m.conservation_max_err_kwh, 1e-6); self.assertEqual(m.soc_violations, 0); self.assertEqual(m.power_violations, 0)
    def test_retest_uses_identical_conditions_so_baseline_matches(self):
        self.assertEqual(self.r_pol.retest["baseline"], self.r_pol.baseline)
    def test_all_pass_scenario_yields_no_candidates(self):
        self.assertEqual(self.r_ok.candidates, ()); self.assertTrue(all(d.kind == "passes" for d in self.r_ok.diagnoses))
    def test_heldout_ledger_blocks_second_look(self):
        led = {}; s = spec(ResourceSpec(8, 4.0, 3.0, 2), conds=ALL54[:6]); run_loop(s, ledger=led)
        with self.assertRaises(LedgerError): run_loop(s, ledger=led)
    def test_candidates_come_from_registry_only_and_trace_to_real_diagnoses(self):
        for r in (self.r_pol, self.r_pad):
            ids = {d.id for d in r.diagnoses}
            for c in r.candidates:
                c.validate(r.scenario); self.assertTrue(set(c.from_diagnoses) <= ids)
                if c.kind == "policy": self.assertIn(c.changes["policy"], REGISTRY["causal_policies"])
    def test_pruned_candidates_explain_why(self):
        for r in (self.r_pol,): 
            for k, why in r.pruned_candidates.items(): self.assertTrue(why)
    def test_challenge_does_not_improve_over_baseline_by_construction(self):
        # a stressor can only add difficulty in this model; a rise would indicate a generator bug
        for name, m in self.r_pol.challenge.items(): self.assertLessEqual(m.pass_rate, self.r_pol.baseline.pass_rate + 1e-9, name)
    def test_explanation_states_proven_infeasibility_and_synthetic_limit(self):
        e = self.r_pol.explanation; self.assertIn("PROVEN infeasible", e); self.assertIn("synthetic", e.lower()); self.assertIn(f"{self.r_pol.baseline.passed}/{self.r_pol.baseline.runs}", e)
        self.assertEqual(self.r_pol.external_verification_required, REQUIRED_EXTERNAL_VERIFICATION)
    def test_report_is_json_serialisable(self):
        json.dumps(self.r_pol.to_dict(), default=str)

if __name__ == "__main__": unittest.main()
