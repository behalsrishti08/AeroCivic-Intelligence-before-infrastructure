import dataclasses, unittest
from experimental.lab.evo import adapter as AD, loop as L
from experimental.lab.evo.contracts import Condition, ContractError

def spec(interval, proto=None):
    st = dict(grid_mw=8, arrival_interval_min=interval)
    if proto: st["protocol"] = proto
    return AD.build_spec(dict(assumptions=dict(pads=4, charging_units=4), energy=dict(kwh_per_charge=250), stress=st))[0]

class ProtocolV2(unittest.TestCase):
    def test_v1_digest_unchanged(self):
        s = spec(6); self.assertNotIn("protocol", s.to_dict()); self.assertEqual(s.digest(), spec(6, "v1").digest())
        self.assertIn("protocol", spec(6, "v2").to_dict())
    def test_invalid_protocol(self):
        with self.assertRaises(Exception): spec(6, "v3")
    def test_nominal_and_heavier_unchanged(self):
        s1, s2 = spec(18), spec(18, "v2")
        for m in (1.0, 0.75, 0.6):
            c = Condition(round(18 * m, 2), 0.4, 90.0, 0)
            for sd in (300, 301): self.assertEqual(L.run_one(s1, s1.baseline, "fcfs", c, sd)[1].finish, L.run_one(s2, s2.baseline, "fcfs", c, sd)[1].finish)
    def test_lighter_demand_v1_fails_v2_passes_and_never_stricter(self):
        s1, s2 = spec(18), spec(18, "v2"); c = Condition(round(18 * 1.3, 2), 0.15, 90.0, 0)
        a = [L.run_one(s1, s1.baseline, "fcfs", c, sd)[1] for sd in range(300, 303)]; b = [L.run_one(s2, s2.baseline, "fcfs", c, sd)[1] for sd in range(300, 303)]
        self.assertFalse(any(L.passes(s1.objective, r) for r in a)); self.assertTrue(all(L.passes(s2.objective, r) for r in b))
        self.assertTrue(all(r.max_delay <= s1.objective.max_completion_delay_min for r in a))   # failure was the finish clock only
        self.assertTrue(all(x.finish > y.finish for x, y in zip(a, b)))
    def test_credit_never_negative(self):
        s = spec(18, "v2"); self.assertEqual(L.span_credit(s, Condition(6, 1.0, 60.0, 0)), 0.0); self.assertGreater(L.span_credit(s, Condition(23.4, 1.0, 60.0, 0)), 0)
if __name__ == "__main__": unittest.main()
