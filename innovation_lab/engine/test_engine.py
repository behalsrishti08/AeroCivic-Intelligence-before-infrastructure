"""Deterministic tests for the innovation-lab simulation engine. Offline, standard library only. Run:  python3 -m unittest discover -s innovation_lab/engine -p "test_engine.py"
The original-script agreement test needs innovation_lab/rounds1_5/ (the preserved originals); the full 216,000-run agreement was run separately (audit/audit_results.json)."""
import itertools, sys, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "rounds1_5"))
import sim_engine as E
import aerocivic_round5 as R5

D = E.Design
def sc(arr, en=None, **kw): return E.Scenario(arrivals=tuple(arr), energy_kwh=tuple(en or [250.0] * len(arr)), **kw)

class Physics(unittest.TestCase):
    def test_zero_demand(self):
        r = E.run(D(4, 4, 2, 1), sc([], []))
        self.assertEqual((r.done, r.n, r.unmet_kwh, r.delivered_kwh), (0, 0, 0.0, 0.0))
    def test_single_aircraft_exact_time_and_energy(self):
        r = E.run(D(1, 1, 0, 0), sc([0.0], [250.0], disruption_enabled=False)); self.assertEqual((r.done, r.finish, r.max_initial_wait), (1, 30.0, 0.0)); self.assertAlmostEqual(r.delivered_kwh, 250.0)
    def test_energy_conservation_all_sources(self):
        r = E.run(D(8, 4, 2, 2), E.round35_scenario(4, .25, 120, 1, 3)); self.assertAlmostEqual(r.grid_kwh + r.battery_kwh_used, r.delivered_kwh, places=6); self.assertAlmostEqual(r.delivered_kwh, 24 * 250.0, places=6); self.assertLess(r.conservation_error_kwh, 1e-6)
    def test_zero_power_nothing_completes(self):
        r = E.run(D(4, 0, 0, 0), sc([0.0, 5.0]), ); self.assertEqual(r.done, 0); self.assertEqual(r.delivered_kwh, 0.0); self.assertFalse(r.pass_original()); self.assertEqual(r.unmet_kwh, 500.0)
    def test_no_chargers_nothing_completes(self): self.assertEqual(E.run(D(0, 4, 2, 2), sc([0.0])).done, 0)
    def test_depleted_storage_cannot_help_during_disruption(self):
        d_ = E.Scenario(arrivals=tuple(float(i * 5) for i in range(12)), energy_kwh=tuple([250.0] * 12), disruption_start=0.0, duration=2000.0, remaining=0.0, soc0=0.0)
        r = E.run(D(8, 4, 2, 2), d_); self.assertEqual(r.done, 0); self.assertEqual(r.battery_kwh_used, 0.0)
    def test_battery_never_below_reserve_or_zero_and_respects_discharge_limit(self):
        for s in range(10):
            r = E.run(D(8, 4, 1, 1), E.round35_scenario(4, .25, 120, 0, s, soc_min=0.2)); self.assertFalse(r.soc_violation); self.assertGreaterEqual(r.min_soc_kwh, 200.0 - 1e-6)
        r = E.run(D(10, 4, 3, 1), E.round35_scenario(3, 0.0, 120, 0, 1)); self.assertLessEqual(r.battery_kwh_used, 2 * 1000.0 + 1e-6)   # 1 MW x 2 h at most
    def test_efficiency_drains_storage_faster(self):
        a = E.run(D(8, 4, 3, 2), E.round35_scenario(4, .25, 120, 0, 1)); b = E.run(D(8, 4, 3, 2), E.round35_scenario(4, .25, 120, 0, 1, efficiency=0.8))
        self.assertAlmostEqual((3000 - a.min_soc_kwh), a.battery_kwh_used, places=4); self.assertGreaterEqual(b.battery_kwh_used, 0.0)
        self.assertAlmostEqual((3000 - b.min_soc_kwh) * 0.8, b.battery_kwh_used, places=4)
    def test_equal_split_of_a_known_example(self):
        # 2 chargers, grid 0.5 MW only (1 charger worth), battery 1 MW for the whole day: two aircraft at t=0 are both served at once from grid+battery
        r = E.run(D(2, 0.5, 1, 1), E.Scenario(arrivals=(0.0, 0.0), energy_kwh=(250.0, 250.0), disruption_start=0.0, duration=600.0, remaining=1.0)); self.assertEqual((r.done, r.max_initial_wait, r.finish), (2, 0.0, 30.0)); self.assertAlmostEqual(r.battery_kwh_used, 250.0)

class Invalid(unittest.TestCase):
    def test_bad_inputs_raise(self):
        for bad in (lambda: E.run(D(-1, 1, 1, 1), sc([0.0])), lambda: E.run(D(1, 1, 1, 1), sc([0.0], efficiency=0.0)), lambda: E.run(D(1, 1, 1, 1), sc([0.0], soc0=1.5)), lambda: E.run(D(1, 1, 1, 1), sc([-5.0])),
                    lambda: E.run(D(1, 1, 1, 1), sc([0.0], [0.0])), lambda: E.run(D(1, 1, 1, 1), E.Scenario(arrivals=(0.0,), energy_kwh=())), lambda: E.run(D(1, 1, 1, 1), sc([0.0], dt_min=0)), lambda: E.run(D(1, 1, 1, 1), sc([0.0], remaining=2.0))):
            with self.assertRaises(E.EngineError): bad()
    def test_policy_cannot_exceed_physics(self):
        class Greedy(E.Policy):
            name = "greedy"
            def decide(self, s): return {j.idx: 500.0 for j in s.jobs}
        with self.assertRaises(E.EngineError): E.run(D(1, 0.5, 0, 0), sc([0.0, 0.0]), Greedy())      # 2 aircraft, 1 charger
        class Over(E.Policy):
            name = "over"
            def decide(self, s): return {j.idx: 600.0 for j in s.jobs}
        with self.assertRaises(E.EngineError): E.run(D(2, 4, 0, 0), sc([0.0]), Over())
        class Ghost(E.Policy):
            name = "ghost"
            def decide(self, s): return {99: 500.0}
        with self.assertRaises(E.EngineError): E.run(D(2, 4, 0, 0), sc([0.0]), Ghost())

class Infeasibility(unittest.TestCase):
    def test_impossible_deadline_reported_not_hidden(self):
        r = E.run(D(1, 0.5, 0, 0), sc([0.0] * 10, disruption_enabled=False)); self.assertFalse(r.pass_original()); self.assertGreater(r.max_initial_wait, 45)
    def test_strict_rule_catches_start_then_pause(self):
        # 4 aircraft, enough chargers to START all, but the grid collapses: the aircraft start (initial wait 0) then are paused
        s = E.Scenario(arrivals=(0.0, 0.0, 0.0, 0.0), energy_kwh=(250.0,) * 4, disruption_start=5.0, duration=240.0, remaining=0.0, soc0=0.0)
        r = E.run(D(4, 2, 0, 0), s); self.assertEqual(r.max_initial_wait, 0.0); self.assertGreater(r.interrupted_jobs, 0); self.assertFalse(r.pass_strict())

class Causality(unittest.TestCase):
    def test_policy_state_has_no_future_information(self):
        seen = []
        class Spy(E.FCFS):
            name = "spy"
            def decide(self, s): seen.append(s); return super().decide(s)
        E.run(D(8, 4, 2, 2), E.round35_scenario(5, .5, 120, 0, 1), Spy())
        for s in seen:
            self.assertIsNone(s.oracle_disruption_remaining); self.assertTrue(all(j.arrival <= s.t + 1e-9 for j in s.jobs))
            if not s.disruption_active: self.assertEqual(s.disruption_elapsed, 0.0)
    def test_only_the_oracle_receives_the_true_remaining_time(self):
        got = []
        class Probe(E.OraclePolicy):
            def decide(self, s): got.append(s.oracle_disruption_remaining); return super().decide(s)
        E.run(D(8, 4, 2, 2), E.round35_scenario(5, .5, 120, 0, 1), Probe()); self.assertTrue(any(g is not None for g in got))
    def test_predictive_policy_is_not_given_the_true_duration(self):
        seen = []
        class Spy(E.PredictiveBattery):
            def decide(self, s): seen.append(s.oracle_disruption_remaining); return super().decide(s)
        for dur in (60, 240): E.run(D(8, 4, 2, 2), E.round35_scenario(5, .25, dur, 0, 1), Spy(120))
        self.assertTrue(seen and all(x is None for x in seen))

class Policies(unittest.TestCase):
    def test_all_policies_conserve_energy_and_respect_limits(self):
        for pol in (E.FCFS(), E.LeastLaxity(), E.EarliestDeadline(), E.AdaptiveShare(), E.PredictiveBattery(120), E.OraclePolicy(), E.EDFFractional(), E.JustInTime(), E.JustInTime(100.0)):
            for c in ((4, .25, 120, 2), (6, .5, 60, 0), (5, .75, 120, 1)):
                r = E.run(D(8, 4, 2, 2), E.round35_scenario(*c, 7), pol)
                self.assertFalse(r.soc_violation, pol.name); self.assertFalse(r.power_violation, pol.name)
                if r.done == r.n: self.assertAlmostEqual(r.delivered_kwh, r.n * 250.0, places=5, msg=pol.name)

class FractionalPolicies(unittest.TestCase):
    def test_just_in_time_uses_battery_only_for_the_shortfall(self):
        # one aircraft, deadline slack large: JIT charges slowly from the grid and never touches the battery when the grid alone suffices
        s = E.Scenario(arrivals=(0.0,), energy_kwh=(250.0,), disruption_start=0.0, duration=600.0, remaining=0.5)
        r = E.run(D(2, 1.0, 1.0, 1.0), s, E.JustInTime()); self.assertEqual(r.battery_kwh_used, 0.0); self.assertEqual(r.done, 1)
    def test_edf_fractional_gives_the_remainder_to_the_last_aircraft(self):
        class Probe(E.EDFFractional):
            seen = []
            def decide(self, s): o = super().decide(s); Probe.seen.append(dict(o)); return o
        E.run(D(3, 1.25, 0, 0), E.Scenario(arrivals=(0.0, 0.0, 0.0), energy_kwh=(250.0,) * 3, disruption_enabled=False), Probe())
        self.assertEqual(sorted(Probe.seen[0].values()), [250.0, 500.0, 500.0])
    def test_no_energy_overshoot(self):
        for pol in (E.EDFFractional(), E.JustInTime()):
            r = E.run(D(8, 4, 2, 2), E.round35_scenario(5, .5, 120, 0, 2), pol); self.assertAlmostEqual(r.delivered_kwh, 24 * 250.0, places=5)

class AgreesWithOriginal(unittest.TestCase):
    def test_round5_sample_run_by_run(self):
        conds = list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [0, 1, 2]))
        for d in ((7, 4, 2, 1), (8, 8, 2, 1), (8, 4, 3, 2), (8, 7, 2, 2), (6, 4, 0, 1), (10, 5, 4, 4)):
            for c in conds[::5]:
                for s in (0, 3, 9, 105):
                    o = R5.simulate(d[0], d[1], d[2], *c, s, discharge_mw=d[3]); r = E.run(D(*d), E.round35_scenario(*c, s))
                    self.assertEqual((o["done"], o["wait"], o["finish"], o["pass"]), (r.done, r.max_initial_wait, r.finish, r.pass_original()), (d, c, s))
    def test_round5_frontier_designs_on_all_search_runs(self):
        conds = list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [0, 1, 2]))
        for d in ((8, 4, 3, 2), (8, 7, 2, 2)):
            self.assertTrue(all(E.run(D(*d), E.round35_scenario(*c, s)).pass_original() for c in conds for s in range(10)))

class AdmissionExtension(unittest.TestCase):
    def test_edf_pad_admission_changes_order_and_default_is_unchanged(self):
        sc = E.Scenario(arrivals=(0.0, 0.0, 0.0), energy_kwh=(300.0, 300.0, 100.0), disruption_enabled=False); d = E.Design(4, 10.0, 0.0, 0.0, pads=1)
        a = E.run(d, sc, E.LeastLaxity()); b = E.run(d, sc, E.JointLeastLaxityEDF())
        self.assertEqual(a.finish, b.finish)                            # same total work on one pad
        self.assertAlmostEqual(a.mean_initial_wait, 40.0); self.assertAlmostEqual(b.mean_initial_wait, 70.0 / 3)   # short job first lowers the mean wait
        self.assertEqual(E.LeastLaxity().__dict__.get("admission", getattr(E.LeastLaxity, "admission", "fcfs")), "fcfs")
    def test_joint_policy_is_causal_and_conserves_energy(self):
        sc = E.round35_scenario(4, .25, 120, 1, 3, turnaround_min=10.0); r = E.run(E.Design(8, 6.0, 2.0, 2, pads=6), sc, E.JointLeastLaxityEDF())
        self.assertLess(r.conservation_error_kwh, 1e-6); self.assertFalse(r.soc_violation); self.assertFalse(r.power_violation)

class NonMultipleEnergy(unittest.TestCase):
    def test_energy_not_a_multiple_of_a_step_is_not_over_delivered(self):
        # regression (found in Round 7): 200 and 300 kWh are not whole 5-minute steps at 500 kW; the last step used to count a full 500 kW
        for en in (200.0, 300.0, 233.0):
            sc = E.Scenario(arrivals=(0.0,), energy_kwh=(en,), disruption_enabled=False); r = E.run(E.Design(2, 10.0, 0.0, 0.0), sc, E.FCFS())
            self.assertAlmostEqual(r.delivered_kwh, en, places=6); self.assertLess(r.conservation_error_kwh, 1e-6)
    def test_varied_energy_runs_conserve_energy(self):
        for seed in range(5):
            sc = E.varied_energy(E.round35_scenario(4, .25, 120, 1, seed), seed); r = E.run(E.Design(8, 4.0, 2.0, 2), sc, E.LeastLaxity())
            if r.done == r.n: self.assertAlmostEqual(r.delivered_kwh, sum(sc.energy_kwh), places=5)
            self.assertLess(r.conservation_error_kwh, 1e-6)

if __name__ == "__main__": unittest.main()
