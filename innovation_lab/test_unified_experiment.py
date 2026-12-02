import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import unified_experiment as U
class T(unittest.TestCase):
    def test_reproduces_round1_queue_numbers(self):
        for c, avg, mx, last in ((2, 110, 220, 365), (4, 25, 50, 195), (6, 0, 0, 145), (8, 0, 0, 145)):
            w, s, e = U.simulate(24, c, U.arrivals_det())
            self.assertAlmostEqual(sum(w) / len(w), avg); self.assertAlmostEqual(max(w), mx); self.assertAlmostEqual(max(e), last)
    def test_grid_cap_limits_concurrency(self):
        w1, _, _ = U.simulate(24, 8, U.arrivals_det(), cap_kw=2000); w2, _, _ = U.simulate(24, 4, U.arrivals_det())
        self.assertEqual(w1, w2)
    def test_pads_limit_throughput(self):
        w, _, _ = U.simulate(2, 8, U.arrivals_det()); w8, _, _ = U.simulate(8, 8, U.arrivals_det()); self.assertGreater(max(w), max(w8))
    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError): U.simulate(0, 4, [0]); 
        with self.assertRaises(ValueError): U.simulate(4, 4, [0], cap_kw=100)
    def test_outage_balance_arithmetic(self):
        # one charger active for the whole 2 h window: 1000 kWh demand, supply 1000*2+2000 -> uncovered 0; supply removed -> 1000
        unc, dem = U.outage_uncovered_kwh([60], [180], dict(start_min=60, hours=2.0, external_kw=0, battery_kwh=0)); self.assertEqual((unc, dem), (1000.0, 1000.0))
        unc, _ = U.outage_uncovered_kwh([60], [180], dict(start_min=60, hours=2.0, external_kw=500, battery_kwh=0)); self.assertEqual(unc, 0.0)
    def test_random_arrivals_are_seeded_and_deterministic(self): self.assertEqual(U.arrivals_random(7), U.arrivals_random(7)); self.assertNotEqual(U.arrivals_random(7), U.arrivals_random(8))
    def test_pareto_members_are_feasible_and_non_dominated(self):
        r = U.run(); keys = ["installed_kw", "grid_cap_kw", "pads", "random_p95_wait_min_mean", "outage_uncovered_kwh"]
        self.assertTrue(r["pareto"])
        for x in r["pareto"]:
            self.assertGreaterEqual(x["pads"], U.MIN_PADS); self.assertLessEqual(x["max_wait_min"], U.MAX_WAIT_MIN)
            self.assertFalse(any(U.dominates(y, x, keys) for y in r["pareto"] if y is not x))
    def test_round1_insight_does_not_survive_random_arrivals(self):
        r = U.run()["charger_sweep_8_pads"]; self.assertEqual(r[6]["avg_wait_min"], r[8]["avg_wait_min"]); self.assertGreater(r[6]["random_p95_wait_min_mean"], r[8]["random_p95_wait_min_mean"])
if __name__ == "__main__": unittest.main()
