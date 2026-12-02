"""R9.8 independent acceptance fixtures (AT IDs). Every expected value is the LITERAL from REQUIREMENTS.md, written here by hand; nothing is derived from the production code.
Tolerance as proposed in R9.8: abs 1e-6 + rel 1e-9 * |expected|. Fixtures that need features not built yet are listed in NOT_YET with the reason (also in docs/CHECKPOINT.md)."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import formulas as FM, decision_bridge as B
from lab.decision import decision as DEC, economics as ECO
def close(t, got, exp): t.assertLessEqual(abs(got - exp), 1e-6 + 1e-9 * abs(exp), f"{got} != {exp}")
J = lambda n, k, ride, fare, av=True: dict(name=n, kind=k, access=0, wait=0, ride=ride, transfer=0, egress=0, fare=fare, connection_cost=0, available=av)
FLAG = dict(journeys=[J("Bus", "ground", 95, 2), J("Electric shuttle", "ground", 50, 8), J("Private ride", "ground", 35, 25), J("Air taxi + ground", "air", 30, 72)], budget_usd=30, value_of_time_usd_per_h=20, input_class="synthetic")
NOT_YET = {"AT17": "missing transit data source (covered for missing journey fields by test_at17_missing_is_unknown)", "AT20-21,43,45": "live path: covered by test_live_states / test_one_flow fakes; live smoke needs owner approval",
           "AT30-31": "spatial hazard overlap not built", "AT32": "adoption scenarios not built", "AT34": "exclusive resource scheduling conflict not built", "AT38": "accessibility eligibility not built", "AT39": "shared-failure dependency model not built",
           "AT40": "jurisdiction applicability covered by evidence tiers, no dedicated fixture yet", "AT42": "Mission Control event display not built", "AT44": "export fingerprint round trip: covered by test_cloud/test_planning saves"}

class Energy(unittest.TestCase):
    def test_at01(self): close(self, FM.grid_energy_kwh(120, 0.9), 133.333333)
    def test_at02(self): close(self, FM.charge_minutes(120, 0.9, 150), 53.333333)
    def test_at03_at04(self): r = FM.power_balance(4, 150, 500); close(self, r["overload_kw"], 100); close(self, r["equal_share_kw"], 125)
    def test_at05(self): close(self, FM.energy_per_passenger_km(100, 4, 50), 0.5)
    def test_at26(self): r = FM.storage_state(200, 80, 90, 50); close(self, r["energy_kwh"], 120); close(self, r["soc"], 0.60)
    def test_at27(self): close(self, FM.energy_shortfall_kwh(60, 60, 45), 15)
    def test_at28(self): close(self, FM.energy_per_passenger_km(100, 4, 50, reposition_kwh=20), 0.6)
    def test_at29(self): close(self, FM.emissions_kg(250, 0.4), 100)

class Mobility(unittest.TestCase):
    def test_at06_at07_flagship(self):
        r = B.mobility(json.loads(json.dumps(FLAG))); rows = {x["name"]: x for x in r["rows"]}
        close(self, rows["Electric shuttle"]["generalized_cost_usd"], 24.666667); self.assertEqual(rows["Air taxi + ground"]["status"], "ineligible")
        self.assertEqual(r["best_eligible"], "Electric shuttle"); self.assertTrue(r["no_build_option"]); self.assertEqual(r["input_class"], "synthetic")
        close(self, r["crossovers"][0]["equal_cost_value_of_time_usd_per_h"], 192)   # shuttle/air crossover before affordability
    def test_at17_missing_is_unknown(self):
        b = json.loads(json.dumps(FLAG)); b["journeys"][0]["wait"] = None; r = B.mobility(b); bus = next(x for x in r["rows"] if x["name"] == "Bus")
        self.assertEqual(bus["status"], "unknown"); self.assertIn("not zero", bus["reasons"][0]); self.assertNotIn("generalized_cost_usd", bus)
    def test_budget_recompute(self):
        b = json.loads(json.dumps(FLAG)); b["budget_usd"] = 80; r = B.mobility(b); self.assertEqual(next(x for x in r["rows"] if x["kind"] == "air")["status"], "eligible"); self.assertEqual(r["best_eligible"], "Electric shuttle")
    def test_availability_unknown_is_not_eligible(self):
        b = json.loads(json.dumps(FLAG)); b["journeys"][1]["available"] = None; r = B.mobility(b); self.assertEqual(next(x for x in r["rows"] if x["name"] == "Electric shuttle")["status"], "unknown"); self.assertEqual(r["best_eligible"], "Bus")

class Economics(unittest.TestCase):
    def test_at08(self): close(self, FM.break_even_units(100000, 50, 30), 5000)
    def test_at09(self): self.assertIsNone(FM.break_even_units(100000, 30, 30))
    def test_at10(self): close(self, FM.lifecycle_usd(100000, [10000], 0.1), 109090.909091)
    def test_at15(self): close(self, FM.linear_crossover(80, 3.2, 180, 0.8), 41.666667)
    def test_at13_at14(self):
        C = lambda n, cost, p: DEC.Candidate(ECO.Alternative(n, "same", cost, p, 20, True), True, True, cost)
        self.assertEqual(DEC.minimum_infrastructure([C("a", 650000, 20), C("b", 900000, 20)], 10 ** 7)["winners"], ["a"])
        self.assertEqual(DEC.minimum_infrastructure([C("a", 650000, 19), C("b", 900000, 3)], 10 ** 7)["status"], "no_eligible_tested_candidate")

class Fractions(unittest.TestCase):
    def test_at11_at12_at16(self): close(self, 100 * FM.pass_fraction(17, 90), 18.888889); close(self, 100 * FM.pass_fraction(2, 20), 10); close(self, 100 * FM.pass_fraction(3, 20), 15)

class OperationsAndNetwork(unittest.TestCase):
    def test_at33(self): self.assertEqual(FM.staffing_gap(3, 2), 1)
    def test_at35(self): close(self, FM.flow_imbalance(20, [12, 8]), 0)
    def test_at36(self): close(self, FM.bottleneck([20, 12, 8]), 8)
    def test_at37(self): self.assertFalse(FM.connection_made(10 * 60 + 10, 10 * 60 + 15, 10))
    def test_at18_unsupported_compatibility_restricted(self): self.assertEqual(B.geometry_screen(15, 30, 30, "any-unreviewed-rule")["status"], "unknown")

class Validation(unittest.TestCase):
    def test_bad_inputs_rejected(self):
        for f, a in ((FM.charge_minutes, (120, 0, 150)), (FM.charge_minutes, (120, 1.2, 150)), (FM.grid_energy_kwh, (-1, 0.9)), (FM.pass_fraction, (3, 2)), (FM.storage_state, (100, 90, 50, 0)), (FM.bottleneck, ([],))):
            with self.assertRaises(ValueError, msg=(f.__name__, a)): f(*a)
        for bad in (dict(FLAG, journeys=[]), dict(FLAG, input_class="observed"), dict(FLAG, extra=1), dict(FLAG, journeys=[dict(J("x", "boat", 1, 1))])):
            with self.assertRaises(ValueError): B.mobility(json.loads(json.dumps(bad)))
    def test_not_yet_list_is_explicit(self): self.assertTrue(NOT_YET)
if __name__ == "__main__": unittest.main()
