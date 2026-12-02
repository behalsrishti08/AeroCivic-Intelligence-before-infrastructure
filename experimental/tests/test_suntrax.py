import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "aerocivic"), str(ROOT / "aam_baseline"), str(ROOT / "experimental")]
import lab_server  # noqa: F401
from experimental.lab import suntrax as S
Q = "We are planning an advanced air mobility research campaign at SunTrax. We want to support 12 flights per hour, with 60 kWh of energy replenishment per flight, 80% effective charging utilization and 900 kW of available power. What happens if power falls to 600 kW? Should we add landing pads?"
class T(unittest.TestCase):
    def test_numbers_from_question(self):
        r = S.from_question(Q); self.assertEqual(r["energy_balance"]["at_available"]["shortfall_kw"], 0); self.assertEqual(r["energy_balance"]["at_reduced"]["shortfall_kw"], 300); self.assertEqual(r["energy_balance"]["at_reduced"]["throughput_flights_per_hour"], 8)
        self.assertIn("hypothetical", r["scenario"]["input_class"]); self.assertTrue(r["not_stated"]); self.assertTrue(r["verified"])
    def test_no_invented_inputs(self):
        self.assertEqual(S.from_question("SunTrax plan for 12 flights")["status"], "needs_inputs"); self.assertIsNone(S.from_question("a vertiport in Tampa"))
    def test_no_functionality_overclaim(self):
        txt = " ".join(S.from_question(Q)["not_modelled"]).lower()
        for k in ("air traffic control", "cyber", "battery storage", "air-ground"): self.assertIn(k, txt)
if __name__ == "__main__": unittest.main()
