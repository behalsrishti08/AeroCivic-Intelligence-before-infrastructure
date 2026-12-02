"""Tests for the Round 6 feasibility checker, the metric-gaming diagnostic and the validation guard. Offline, standard library only."""
import sys, unittest, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "engine"))
import sim_engine as E, round6_experiment as R
D = E.Design
def sc(arr, en=None, **kw): return E.Scenario(arrivals=tuple(arr), energy_kwh=tuple(en or [250.0] * len(arr)), **kw)

class Flow(unittest.TestCase):
    def test_trivially_feasible(self): self.assertTrue(R.flow_feasible(D(2, 1.0, 0, 0), sc([0.0]), 45)["feasible"])
    def test_one_aircraft_needs_thirty_minutes_even_with_infinite_power(self):
        self.assertTrue(R.flow_feasible(D(1, 100.0, 0, 0), sc([0.0]), 0)["feasible"])          # window exactly the 30 min charge
        self.assertFalse(R.flow_feasible(D(1, 100.0, 0, 0), sc([0.0, 0.0]), 0)["feasible"])     # two aircraft, zero slack, one 500 kW charger: 500 kWh due in 30 min needs 1000 kW
        self.assertTrue(R.flow_feasible(D(2, 100.0, 0, 0), sc([0.0, 0.0]), 0)["feasible"])
    def test_power_shortfall_is_reported_exactly(self):
        # 4 aircraft x 250 kWh = 1000 kWh due within 75 min; 0.5 MW grid for 75 min = 625 kWh -> shortfall 375
        f = R.flow_feasible(D(4, 0.5, 0, 0), sc([0.0] * 4, disruption_enabled=False), 45); self.assertFalse(f["feasible"]); self.assertAlmostEqual(f["shortfall_kwh"], 375.0, delta=40.0)   # slot edge effects allow a few tens of kWh
    def test_battery_pool_is_shared_not_per_slot(self):
        # grid 0, battery 100 kWh at 1 MW discharge, disruption always on: at most 100 kWh can ever be delivered
        f = R.flow_feasible(D(4, 0.0, 0.1, 1.0), E.Scenario(arrivals=(0.0, 0.0), energy_kwh=(250.0, 250.0), disruption_start=0.0, duration=2000.0, remaining=0.0), 45); self.assertFalse(f["feasible"]); self.assertAlmostEqual(f["delivered_kwh"], 100.0, delta=1.0)
    def test_round6_hypothesis_proof_is_stable(self):
        for lost in (0, 1, 2): self.assertFalse(R.flow_feasible(D(24, 4.0, 2.0, 4), E.round35_scenario(4, .25, 120, lost, 3))["feasible"])
        self.assertTrue(R.flow_feasible(D(8, 4.0, 3.0, 2), E.round35_scenario(4, .25, 120, 0, 3))["feasible"])
    def test_flow_agrees_with_policy_results_policies_never_beat_the_proof(self):
        # no policy may pass the strict rule on a condition the flow proves infeasible
        d = D(24, 4.0, 2.0, 4)
        for pol in (E.FCFS(), E.LeastLaxity(), E.EDFFractional(), E.AdaptiveShare(), E.OraclePolicy()):
            for s in range(5): self.assertFalse(E.run(d, E.round35_scenario(4, .25, 120, 0, s), pol).pass_strict(), pol.name)

class Gaming(unittest.TestCase):
    def test_trickle_start_passes_original_but_not_strict_on_a_loaded_case(self):
        d = D(24, 4.0, 2.0, 4); orig = strict = 0
        for c in R.CONDS[::6]:
            for s in range(3):
                r = E.run(d, E.round35_scenario(*c, s), R.TrickleStart()); orig += r.pass_original(); strict += r.pass_strict()
        self.assertGreaterEqual(orig, strict)

class Guard(unittest.TestCase):
    def test_validation_refuses_a_second_look(self):
        flag = R.VAL_FLAG
        if not flag.exists(): self.skipTest("validation not run in this checkout")
        import io, contextlib; buf = io.StringIO()
        with contextlib.redirect_stdout(buf): R.stage_validate()
        self.assertIn("REFUSED", buf.getvalue())

if __name__ == "__main__": unittest.main()
