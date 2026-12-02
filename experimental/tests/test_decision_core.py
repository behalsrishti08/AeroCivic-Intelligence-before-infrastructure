"""Checkpoint B: matched identities, minimum viable infrastructure, operations vs equipment, decision reversal, robustness, operational what-if, fragility.
Expected values are computed independently here (hand arithmetic or brute force), not by the code under test."""
import json, sys, unittest
from dataclasses import replace
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import decision_bridge as B
from lab.decision import economics as ECO
from experimental.lab.evo import adapter as AD, loop as L, robustness as RB, whatif_ops as WO, view as V
S1 = dict(assumptions=dict(pads=3, charging_units=4), energy=dict(kwh_per_charge=80, charger_kw=500, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=1.5, arrival_interval_min=6))
_C = {}
def run(p=S1):
    k = json.dumps(p, sort_keys=True)
    if k not in _C:
        spec, i = AD.build_spec(json.loads(k)); led = {}; bud = L.Budget(12000, 60); rep = L.run_loop(spec, ledger=led, budget=bud); n = len(led); rob = RB.run(spec, rep, bud)
        _C[k] = (spec, rep, rob, led, n, B.decision_view(spec, rep, rob), V.summarize(rep, i))
    return _C[k]

class Identity(unittest.TestCase):
    def test_counts_are_not_enough(self):
        a, _ = AD.build_spec(S1); b = replace(a, seeds=(10, 11, 12, 13, 14))
        self.assertEqual(len(a.seeds), len(b.seeds))
        ECO.comparable([ECO.Alternative("x", "same", 1, 5, 20, True), ECO.Alternative("y", "same", 1, 5, 20, True)])   # the package accepts equal counts (weakness)
        with self.assertRaises(ValueError): B.require_matched([B.identity(a), B.identity(b)])
        B.require_matched([B.identity(a), B.identity(AD.build_spec(S1)[0])])

class MVI(unittest.TestCase):
    def test_operational_choice_and_independent_cost(self):
        spec, rep, rob, *_, dv, _ = run(); m = dv["mvi"]
        self.assertEqual(4 * 1 + 1.5 * 10 + 1.5 * 6 + 1.0 * 2 + 3 * 0.5, next(a for a in m["alternatives"] if a["id"] == "baseline")["cost"])   # 31.5 by hand from the cost model
        self.assertEqual(m["operational"]["description"], "4 landing pads"); self.assertEqual(m["operational"]["cost"], 4 * 1 + 15 + 9 + 2 + 4 * 0.5); self.assertEqual(m["operational"]["held_out"], (20, 20))
        self.assertEqual(m["strict"]["status"], "no_eligible_tested_candidate"); self.assertIn("not established", m["operational"]["pending"])
    def test_strict_needs_every_gate(self):
        spec, rep, *_ = run(); op = B.decision_view(spec, rep, None)["mvi"]["operational"]["id"]
        self.assertEqual(B.mvi(spec, rep, gates={op: dict(engineering=True, evidence=True)})["strict"]["winners"], [op])
        self.assertEqual(B.mvi(spec, rep, gates={op: dict(engineering=True, evidence=None)})["strict"]["winners"], [])
    def test_rejection_reasons_are_the_real_ones(self):   # audit weakness: a failed gate was reported as 'operational sufficiency not established'
        spec, rep, *_ = run(); m = B.mvi(spec, rep, gates={"C01": dict(engineering=False, evidence=True)})
        self.assertEqual(m["rejected"]["C01"], ["engineering screen found a gap"]); self.assertIn("met the rule in 10 of 20 held-out runs (all required)", m["rejected"]["baseline"])
        self.assertNotIn("operational sufficiency", json.dumps(m))
    def test_units_never_mix(self):   # audit weakness: hypothetical units vs USD
        spec, rep, *_ = run(); m = B.mvi(spec, rep); self.assertIn("hypothetical", m["units"]); self.assertEqual(m["cost_basis"]["input_class"], "synthetic")
        with self.assertRaises(ValueError): B.mvi(spec, rep, capital_budget=dict(units="USD", value=100))
        with self.assertRaises(ValueError): B.mvi(spec, rep, cost=dict(units="USD", per_charger=1))
        with self.assertRaises(ValueError): B.mvi(spec, rep, cost=dict(per_charger=1, per_grid_mw=1, per_battery_mwh=1, per_discharge_mw=1, per_pad=1))
        u = B.mvi(spec, rep, cost=dict(units="USD", per_charger=100, per_grid_mw=0, per_battery_mwh=0, per_discharge_mw=0, per_pad=1000), capital_budget=dict(units="USD", value=10 ** 6))
        self.assertEqual((u["units"], u["cost_basis"]["input_class"]), ("USD", "user_assumption")); self.assertEqual(u["operational"]["cost"], 4 * 100 + 4 * 1000)
    def test_no_roi_or_savings_language(self):   # audit weakness: 'roi'
        *_, dv, _ = run(); t = json.dumps(dv).lower()
        for bad in ('"roi"', "return on investment", "saving", "guarantee", "approved", "certif"): self.assertNotIn(bad, t.replace("not a realised saving", ""))
    def test_held_out_ledger_untouched_and_sufficiency_unchanged(self):
        spec, rep, rob, led, n, dv, sm = run(); self.assertEqual(len(led), n)
        self.assertEqual(V.summarize(rep, AD.build_spec(S1)[1])["sufficiency"], sm["sufficiency"])

class OpsVsEquipment(unittest.TestCase):
    def test_relative_difference_named_honestly(self):
        m = dict(identity="i", units="hypothetical units (not currency)", alternatives=[dict(id="P", kind="policy", held_out=(20, 20), cost=10.0), dict(id="E", kind="resource", held_out=(20, 20), cost=15.0)])
        r = B.operations_vs_equipment(m); self.assertEqual(r["cost_difference"], 5.0); self.assertEqual(r["relative_cost_difference"], 0.5); self.assertNotIn("roi", r); self.assertIn("not a realised saving", r["detail"])
        m["alternatives"][0]["held_out"] = (19, 20); self.assertEqual(B.operations_vs_equipment(m)["status"], "insufficient_test_evidence")

class Reversal(unittest.TestCase):
    def _m(self, qa, qb):
        coef = dict(per_charger=1.0, per_grid_mw=10.0, per_battery_mwh=6.0, per_discharge_mw=2.0, per_pad=0.5); cap = lambda q: sum(coef[c] * q[k] for c, k in B.QTY)
        return dict(units="u", cost_basis=dict(coefficients=coef, basis="test"), alternatives=[dict(id="A", held_out=(20, 20), cost=cap(qa), quantities=qa), dict(id="B", held_out=(20, 20), cost=cap(qb), quantities=qb)]), coef
    def test_closed_form_matches_brute_force(self):
        qa = dict(chargers=4, grid_mw=1.5, battery_mwh=0.5, discharge_mw=0.5, pads=4); qb = dict(chargers=6, grid_mw=1.5, battery_mwh=0.0, discharge_mw=0.0, pads=3)
        m, coef = self._m(qa, qb); r = B.cost_reversal(m); self.assertTrue(r["thresholds"]); self.assertEqual(r["current"], "A" if m["alternatives"][0]["cost"] < m["alternatives"][1]["cost"] else "B")
        for t in r["thresholds"]:
            k = next(q for c, q in B.QTY if c == t["coefficient"]); f = t["factor"]
            cost = lambda q, x: sum((coef[c] * (x if c == t["coefficient"] else 1)) * q[kk] for c, kk in B.QTY)
            cur, ch = (qa, qb) if r["current"] == "A" else (qb, qa)
            self.assertAlmostEqual(cost(cur, f), cost(ch, f), places=3)
            past = f * (1.01 if f > 1 else 0.99); self.assertGreater(cost(cur, past), cost(ch, past))   # just past the threshold the challenger is cheaper
            before = 1 + (f - 1) * 0.5; self.assertLess(cost(cur, before), cost(ch, before))          # before it, the current choice is still cheaper
    def test_tie_and_single(self):
        q = dict(chargers=4, grid_mw=1.5, battery_mwh=0.5, discharge_mw=0.5, pads=4); m, _ = self._m(q, dict(q)); self.assertEqual(B.cost_reversal(m)["status"], "tie")
        m["alternatives"].pop(); self.assertEqual(B.cost_reversal(m)["status"], "not_applicable")
    def test_journey_roles_are_explicit(self):   # audit weakness: positional ground/air
        J = lambda ride, fare, av=True: dict(od_id="od", scenario_id="s", access=0, wait=0, ride=ride, transfer=0, egress=0, fare=fare, connection_cost=0, available=av)
        r = B.journey_reversal(ground=J(77.5, 15), air=J(52.5, 72), value_of_time=20); self.assertAlmostEqual(r["equal_cost_value_of_time"], 57 / (25 / 60)); self.assertEqual(r["roles"], dict(first="ground", second="air"))
        with self.assertRaises(TypeError): B.journey_reversal(J(77.5, 15), J(52.5, 72), 20)
        with self.assertRaises(ValueError): B.journey_reversal(ground=dict(J(77.5, 15), mode="air"), air=J(52.5, 72), value_of_time=20)
        self.assertIsNone(B.journey_reversal(ground=J(77.5, 15), air=J(52.5, 72, None), value_of_time=20)["preference"])
        n = B.journey_reversal(ground=J(30, 5), air=J(40, 50), value_of_time=60); self.assertFalse(n["equal_cost_air_journey_feasible"]); self.assertIn("negative", n["note"])

class RobustnessAndWhatIf(unittest.TestCase):
    def test_robustness_training_only_bounded(self):
        spec, rep, rob, *_ = run(); seen = []
        orig = L.evaluate
        def spy(sp, res, pol, conds, seeds, stress=None, budget=None): seen.append((tuple(c.key() for c in conds), tuple(seeds))); return orig(sp, res, pol, conds, seeds, stress, budget)
        L.evaluate = spy
        try: r = RB.run(spec, rep)
        finally: L.evaluate = orig
        self.assertTrue(seen); self.assertTrue(all(c == tuple(x.key() for x in spec.conditions) and s == tuple(spec.seeds) for c, s in seen))
        self.assertLessEqual(len(r["rows"]) - 1, RB.MAX_CANDS); self.assertEqual(r["runs_per_cell"], len(spec.conditions) * len(spec.seeds))
        self.assertEqual(r["rows"][0]["stressors"]["surge"][:2], [rep.challenge["surge"].passed, rep.challenge["surge"].runs]); self.assertEqual(r["cell"][:2], ["passed", "runs"])
    def test_whatif_paired_not_applied_not_held_out(self):
        body = dict(S1, changes=dict(pads=4)); spec0 = AD.build_spec(S1)[0]; seen = []; orig = L.evaluate
        def spy(sp, res, pol, conds, seeds, stress=None, budget=None): seen.append(tuple(seeds)); return orig(sp, res, pol, conds, seeds, stress, budget)
        L.evaluate = spy
        try: w = WO.run(json.loads(json.dumps(body)))
        finally: L.evaluate = orig
        self.assertFalse(w["applied"]); self.assertEqual(w["spec_digest"], spec0.digest()); self.assertTrue(all(s == tuple(spec0.seeds) for s in seen))
        self.assertEqual(sum(w["paired"].values()), w["yours"]["runs"]); self.assertEqual(w["paired"]["both"] + w["paired"]["only_change"], w["with_change"]["passed"])
        same = WO.run(dict(S1, changes=dict(policy="fcfs"))); self.assertEqual((same["paired"]["only_change"], same["paired"]["only_yours"]), (0, 0))
        for bad in (dict(pads=9), dict(policy="oracle_battery_upper_bound"), {}, dict(colour=1)):
            with self.assertRaises(AD.InputError, msg=bad): WO.run(dict(S1, changes=bad))
    def test_fragility_bands(self):
        m = dict(operational=dict(id="X")); rob = dict(rows=[dict(id="X", stressors=dict(a=[90, 90, 10.0], b=[90, 90, 10.0]))])
        self.assertEqual(B.fragility(m, rob, dict(thresholds=[dict(factor=3.0)]))["band"], "stable_in_tested_range")
        self.assertEqual(B.fragility(m, rob, dict(thresholds=[dict(factor=1.5)]))["band"], "moderate")
        self.assertEqual(B.fragility(m, rob, dict(thresholds=[dict(factor=0.9)]))["band"], "fragile")
        rob["rows"][0]["stressors"]["b"][0] = 89; self.assertEqual(B.fragility(m, rob, dict(thresholds=[]))["band"], "fragile")
        self.assertEqual(B.fragility(dict(operational=None), rob, {})["status"], "no_choice")

class Server(unittest.TestCase):
    def test_stress_carries_decision_and_claim_level_passport(self):
        import lab_server as LS
        lab = LS.Lab(); r = lab.stress(json.loads(json.dumps(S1))); s = r["summary"]
        self.assertEqual(s["decision"]["tag"], B.DECISION_TAG); self.assertLess(len(json.dumps(r)), 60000)
        self.assertFalse([i for i in s["passport_items"] if i.get("tool") == "decision"])   # not stored twice in the size-limited result
        from lab import answer as AN
        pp = AN.passport(dict(question="q", scenario={}, investigation={}, engineering=dict(stress=r), decision={}, synthesis={}))
        items = [i for sec in pp["sections"] for i in sec["items"] if i.get("tool") == "decision"] if isinstance(pp, dict) and "sections" in pp else [i for i in B.passport_items(s["decision"])]
        self.assertTrue(items); self.assertIn("Not chosen", pp["markdown"] if isinstance(pp, dict) and "markdown" in pp else json.dumps(pp)); self.assertTrue(all("computation" in i for i in items))
        self.assertTrue(any(i["text"].startswith("Not chosen:") for i in items))
        w = lab.whatif_ops(dict(S1, changes=dict(pads=4))); self.assertFalse(w["applied"])
        with self.assertRaises(LS.T.ToolError): lab.journey_reversal(dict(ground={}, air={}, value_of_time=10, extra=1))
if __name__ == "__main__": unittest.main()

class PassportMarkdown(unittest.TestCase):
    def test_claims_carry_computation_inputs_and_limits(self):
        import lab_server as LS
        from lab import answer as AN
        r = LS.Lab().stress(json.loads(json.dumps(S1))); pp = AN.passport(dict(question="q", scenario={}, investigation={}, engineering=dict(stress=r), decision={}, synthesis={}))
        line = next(l for l in pp["markdown"].splitlines() if "Lowest-cost option" in l)
        self.assertIn("computed: computed by decision_bridge.mvi", line); self.assertIn("inputs: held_out_counts synthetic", line); self.assertIn("limits:", line)
        self.assertIn("NOT an approval", pp["markdown"])
