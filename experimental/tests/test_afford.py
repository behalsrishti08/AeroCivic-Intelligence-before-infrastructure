import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "aerocivic"), str(ROOT / "aam_baseline"), str(ROOT / "experimental")]
import lab_server  # noqa: F401  (sets up import paths)
from experimental.lab import afford as A
Q = "students take air taxi. buses none. one way air taxi if it cost 30$ it is cheaper than cabs which cost 100-150$ to go to and fro?"
class T(unittest.TestCase):
    def test_reads_fares_from_the_question_only(self):
        r = A.from_question(Q); self.assertEqual(r["status"], "calculated")
        self.assertEqual(r["air_round_trip"], (60.0, 60.0)); self.assertEqual(r["cab_round_trip"], (100.0, 150.0)); self.assertEqual(r["savings_round_trip_usd"], [40.0, 90.0])
        self.assertTrue(any("ASSUMED" in x for x in r["assumed"])); self.assertIn("Not a fare recommendation", r["determination"])
    def test_missing_fare_is_not_invented(self):
        r = A.from_question("can students afford an air taxi instead of a cab?"); self.assertEqual(r["status"], "needs_inputs"); self.assertNotIn("savings_round_trip_usd", r)
    def test_unrelated_questions_unaffected(self):
        self.assertIsNone(A.from_question("What could delay a 1 pad vertiport near SunTrax?"))
    def test_unstated_basis_is_labelled(self):
        r = A.from_question("air taxi $30 vs cab $100"); self.assertTrue(any("did not say" in x for x in r["assumed"]))
if __name__ == "__main__": unittest.main()
