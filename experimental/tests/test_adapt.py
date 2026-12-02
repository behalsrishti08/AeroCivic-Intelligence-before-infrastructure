"""Batch A: Adapt (policy comparison, new causal policies, mixed fleet), joint candidates and held-out sufficiency classification."""
import json, re, sys, unittest
from dataclasses import replace
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from experimental.lab.evo import adapter as AD, loop as L, view as V, sim as E, sufficiency as SUF, policies_ext as PX
from experimental.lab.evo.contracts import REGISTRY, CandidateModification, ContractError
EXP = ROOT / "experimental"
P100 = dict(assumptions=dict(pads=2, charging_units=2), energy=dict(kwh_per_charge=100, charger_kw=350), stress=dict(grid_mw=1, arrival_interval_min=15))
GRID = dict(assumptions=dict(pads=6, charging_units=4), energy=dict(kwh_per_charge=150, charger_kw=500, bess_kw=500, bess_kwh=800), stress=dict(grid_mw=1.5, arrival_interval_min=6, demand_mix="mixed"))
def spec(p): return AD.build_spec(json.loads(json.dumps(p)))[0]
_RUNS = {}
def run(p):
    k = json.dumps(p, sort_keys=True)
    if k not in _RUNS: s = spec(p); r = L.run_loop(s); _RUNS[k] = (s, r, V.summarize(r, AD.build_spec(json.loads(k))[1]))
    return _RUNS[k]

class Sufficiency(unittest.TestCase):
    R = "test rule"
    def v(self, i, kind, ho, tr=(10, 90)): return dict(id=i, kind=kind, description=f"{kind} {i}", ho=ho, train=tr)
    def test_all_six_codes_and_precedence(self):
        c = lambda *a: SUF.classify(*a, self.R)["code"]
        self.assertEqual(c((90, 90), (20, 20), [], 0), "baseline_meets")
        self.assertEqual(c((90, 90), (15, 20), [], 0), "not_enough_evidence")              # passes training, fails held-out, nothing generated
        self.assertEqual(c((10, 90), None, [], 3), "not_enough_evidence")                  # never checked on new conditions
        self.assertEqual(c((10, 90), (5, 20), [self.v("C1", "policy", (20, 20)), self.v("C2", "resource", (20, 20))], 4), "policy_meets")   # policy wins over equipment
        self.assertEqual(c((10, 90), (5, 20), [self.v("C1", "policy", (9, 20)), self.v("C2", "joint", (20, 20))], 4), "equipment_or_joint_meets")
        self.assertEqual(c((10, 90), (5, 20), [self.v("C1", "policy", (9, 20)), self.v("C2", "resource", (12, 20))], 4), "policy_improves_not_enough")
        self.assertEqual(c((10, 90), (5, 20), [self.v("C1", "policy", (5, 20)), self.v("C2", "resource", (12, 20))], 4), "none_tested_meets")
        self.assertEqual(c((10, 90), (5, 20), [], 6), "none_tested_meets")                  # tested, none good enough to check on new conditions
        self.assertEqual(set(SUF.CODES), set(SUF.TITLE) | set()); self.assertEqual(len(SUF.CODES), 6)
    def test_wording_is_scoped_to_what_was_tested(self):
        cases = [((90, 90), (20, 20), [], 0), ((10, 90), (5, 20), [self.v("C1", "policy", (20, 20))], 1), ((10, 90), (5, 20), [self.v("C1", "joint", (20, 20))], 1),
                 ((10, 90), (5, 20), [self.v("C1", "policy", (9, 20))], 1), ((10, 90), (5, 20), [], 2), ((10, 90), None, [], 0)]
        for a in cases:
            o = SUF.classify(*a, self.R); txt = " ".join([o["title"], o["detail"], o["next_step"], o["scope"]]).lower()
            self.assertNotRegex(txt, r"no (possible )?(policy|design|schedule) (can|could|will)|cannot be (met|fixed) by any|guarantee|approved|compliant")
            self.assertIn(self.R, o["detail"]); self.assertIn("tested", o["scope"])
    def test_policy_meets_only_with_every_held_out_run(self):
        o = SUF.classify((10, 90), (5, 20), [self.v("C1", "policy", (19, 20))], 1, self.R); self.assertNotEqual(o["code"], "policy_meets")
    def test_real_run_produces_a_code_with_denominators(self):
        _, r, s = run(P100); o = s["sufficiency"]; self.assertIn(o["code"], SUF.CODES); self.assertRegex(o["detail"], r"\d+ of \d+")
        val = {v.candidate_id: v for v in r.validation}
        if o["code"] == "policy_meets": self.assertTrue(any(c.kind == "policy" and c.id in val and val[c.id].metrics.passed == val[c.id].metrics.runs for c in r.candidates))

class Policies(unittest.TestCase):
    def test_registered_everywhere_and_ui_list_matches(self):
        for p in ("shortest_remaining", "hybrid"): self.assertIn(p, REGISTRY["causal_policies"]); self.assertIn(p, L.POLICY_FACTORY)
        self.assertEqual(set(REGISTRY["causal_policies"]), set(L.POLICY_FACTORY))
        js = (EXP / "web" / "invest_ui.js").read_text(); ui = re.findall(r'\["([a-z_]+)", "[^"]+"\]', js[js.index("const POLICIES"):js.index("\n", js.index("const POLICIES"))])
        self.assertEqual(ui, list(REGISTRY["causal_policies"]), "the Charging order select must offer exactly the registered policies (it once offered an unregistered one)")
    def test_invariants_across_conditions(self):
        s = spec(GRID); n = 0
        for pol in ("shortest_remaining", "hybrid"):
            for c in s.conditions[:8]:
                for seed in s.seeds[:3]:
                    sc = L.make_scenario(s, c, seed); d = L.to_design(s, s.baseline); rec = []
                    class Rec(E.Policy):
                        name = pol
                        def __init__(self): self.inner = L.POLICY_FACTORY[pol]()
                        def decide(self, st):
                            a = self.inner.decide(st); rec.append((len(a), E._slots(st, st.battery_max_kw), set(a) <= {j.idx for j in st.jobs})); return a
                    r = E.run(d, sc, Rec())
                    self.assertFalse(r.soc_violation); self.assertFalse(r.power_violation); self.assertLess(r.conservation_error_kwh, 1e-6)
                    self.assertTrue(all(k <= sl and ok for k, sl, ok in rec), "never more chargers than the engine's slot rule, never an aircraft that is not on a pad")
                    r2 = E.run(d, sc, L.POLICY_FACTORY[pol]()); self.assertEqual((r.done, r.max_delay, r.delivered_kwh), (r2.done, r2.max_delay, r2.delivered_kwh)); n += 1
        self.assertEqual(n, 48)
    def test_causal_no_oracle(self):
        import inspect
        code = "".join(inspect.getsource(c.decide) for c in (PX.ShortestRemaining, PX.Hybrid)) + inspect.getsource(PX._laxity)
        for bad in ("oracle", "arrivals", "disruption_start", "duration", "Scenario"): self.assertNotIn(bad, code)   # only the State every causal policy sees

class MixedDemand(unittest.TestCase):
    def test_default_fingerprint_unchanged_and_mixed_differs(self):
        a = spec(P100); b = spec(dict(P100, stress=dict(P100["stress"], demand_mix="uniform"))); m = spec(dict(P100, stress=dict(P100["stress"], demand_mix="mixed")))
        self.assertEqual(a.digest(), b.digest()); self.assertNotEqual(a.digest(), m.digest()); self.assertNotIn("demand_mix", a.to_dict()); self.assertEqual(m.to_dict()["demand_mix"], "mixed")
    def test_energies_and_determinism(self):
        m = spec(dict(P100, stress=dict(P100["stress"], demand_mix="mixed"))); c = m.conditions[0]; e = m.energy_kwh * L.k_of(m)
        x = L.make_scenario(m, c, 1); y = L.make_scenario(m, c, 1); z = L.make_scenario(m, c, 2)
        self.assertEqual(x.energy_kwh, y.energy_kwh); self.assertNotEqual(x.energy_kwh, z.energy_kwh); self.assertTrue(set(round(v / e, 6) for v in x.energy_kwh) <= {0.8, 1.0, 1.2}); self.assertGreater(len(set(x.energy_kwh)), 1)
        self.assertTrue(any("Mixed fleet" in t for t in m.assumptions))
    def test_invalid_rejected(self):
        with self.assertRaises(AD.InputError): spec(dict(P100, stress=dict(P100["stress"], demand_mix="random")))

class Comparison(unittest.TestCase):
    def test_table_is_complete_paired_and_reuses_runs(self):
        s, r, sm = run(P100); pc = r.policy_comparison; n = len(s.conditions) * len(s.seeds)
        self.assertEqual([x["policy"] for x in pc["rows"]], list(REGISTRY["causal_policies"]))
        for x in pc["rows"]:
            self.assertEqual(x["runs"], n); self.assertEqual(sum(x["paired"].values()), n); self.assertEqual(x["violations"], 0)
            self.assertEqual(x["paired"]["both_pass"] + x["paired"]["only_this"], x["passed"])
        b = next(x for x in pc["rows"] if x["is_baseline"]); self.assertEqual((b["paired"]["only_this"], b["paired"]["only_baseline"]), (0, 0)); self.assertEqual(b["passed"], r.baseline.passed)
        base_runs = L.evaluate(s, s.baseline, s.baseline_policy, s.conditions, s.seeds); _, pr = L.compare_policies(s, base_runs)
        self.assertEqual([(d.condition, d.kind, d.evidence) for d in L.diagnose(s, base_runs)], [(d.condition, d.kind, d.evidence) for d in L.diagnose(s, base_runs, None, pr)])
        self.assertIn("not a statistical sample", sm["policy_comparison"]["note"]); self.assertNotIn("confidence interval of", json.dumps(sm["policy_comparison"]))
    def test_policies_separate_when_order_matters(self):
        _, r, _ = run(GRID); pr = {x["policy"]: x["passed"] for x in r.policy_comparison["rows"]}; self.assertGreater(len(set(pr.values())), 2, pr)

class Joint(unittest.TestCase):
    def test_contract(self):
        ok = CandidateModification("C1", "joint", {"policy": "hybrid", "chargers": 3}, ("D01",), "x", 1.0); ok.validate()
        for kind, ch in (("joint", {"chargers": 3}), ("joint", {"policy": "hybrid"}), ("joint", {"policy": "oracle_battery_upper_bound", "chargers": 3}), ("resource", {"policy": "fcfs", "chargers": 3})):
            with self.assertRaises(ContractError): CandidateModification("C1", kind, ch, ("D01",), "x", 0.0).validate()
    def test_generated_tested_applied_and_reversible(self):
        s, r, sm = run(P100); js = [c for c in r.candidates if c.kind == "joint"]; self.assertTrue(js); self.assertLessEqual(len(js), L.MAX_JOINT)
        for c in js:
            self.assertIn(c.id, r.retest); res, pol = L._apply(s, c); self.assertEqual(pol, c.changes["policy"])
            direct = L.metrics(s, [x for v in L.evaluate(s, res, pol, s.conditions, s.seeds).values() for x in v]); self.assertEqual(direct.passed, r.retest[c.id].passed)
            self.assertEqual(c.hypothetical_capital_delta, round(s.cost_model.capital(res) - s.cost_model.capital(s.baseline), 6))
            sc = AD.scenario_changes(dict(changes=c.changes)); self.assertEqual(sc["stress"]["policy"], c.changes["policy"])
        a = next(x for x in sm["alternatives"] if x["kind"] == "joint"); self.assertIn("tested together", a["origin"]["source"])
        self.assertFalse(set(s.seeds) & set(s.heldout_seeds)); self.assertFalse({c.key() for c in s.conditions} & {c.key() for c in s.heldout_conditions})
    def test_best_policy_and_joint_reach_held_out_when_they_improved(self):
        s, r, _ = run(GRID); val = {v.candidate_id for v in r.validation}
        for kind in ("policy", "joint"):
            imp = [c for c in r.candidates if c.kind == kind and r.retest[c.id].pass_rate > r.baseline.pass_rate]
            if imp: self.assertTrue(any(c.id in val for c in imp), kind)

class DefaultPath(unittest.TestCase):
    def test_baseline_and_earlier_candidates_unchanged(self):
        before = json.loads((EXP / "data" / "batch_a" / "before.json").read_text())["p100"]; s, r, _ = run(P100)
        self.assertEqual(r.baseline.to_dict(), before["baseline"]); self.assertEqual({k: v.to_dict() for k, v in r.baseline_by_condition.items()}, before["by_condition"])
        now = {json.dumps(c.changes, sort_keys=True): r.retest[c.id].passed for c in r.candidates}
        b = s.bounds; fits = lambda ch: all(b[k][0] <= v <= b[k][1] for k, v in ch.items() if k in b)
        for kind, ch, passed in before["retest"].values():
            if fits(ch): self.assertEqual(now[json.dumps(ch, sort_keys=True)], passed)   # candidates beyond what the shared scenario can represent (pads > 4) are no longer proposed: they could not be applied
    def test_every_alternative_can_be_applied_to_the_shared_scenario(self):
        from experimental.lab import infra as I
        self.assertEqual((AD.SHARED_MAX["pads"], AD.SHARED_MAX["chargers"]), (I.ASSUME["pads"][1], I.ASSUME["charging_units"][1]))
        for p in (P100, GRID):
            _, r, sm = run(p)
            for a in sm["alternatives"]:
                sa = a["scenario_changes"]["assumptions"]; self.assertLessEqual(sa.get("pads", 1), 4, a["description"]); self.assertLessEqual(sa.get("charging_units", 1), 8, a["description"])
    def test_engine_untouched(self):
        self.assertNotIn("policies_ext", (EXP / "lab" / "evo" / "sim.py").read_text())

if __name__ == "__main__": unittest.main()
