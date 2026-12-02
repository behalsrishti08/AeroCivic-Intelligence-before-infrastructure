import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
import server
from experimental.lab import tools as T, offline_eval as O, inventory
ST = server.State(ROOT, ROOT / "aerocivic/data/bundle.json"); CTX = T.Ctx(ST, dict(features=inventory.reference_markers(ST.bundle)), matrix=json.loads((ROOT / "experimental/data/coverage.json").read_text()))
R = O.run(CTX)
class Ev(unittest.TestCase):
    def test_counts_and_no_claims(self):
        s = R["summary"]; self.assertEqual((s["questions"], s["captured"], s["uncaptured"]), (30, 10, 20)); self.assertEqual(R["models_called"], 0); self.assertEqual(R["cost_usd"], 0.0); self.assertIn("pending", R["accuracy"]); self.assertEqual(R["human_evaluation"], "none")
    def test_uncaptured_always_gap(self):
        for n, v in R["summary"]["uncaptured_reported_as_gap"].items(): self.assertEqual(v, 20, n)
    def test_captured_get_pages(self):
        for n, v in R["summary"]["captured_with_pages"].items(): self.assertGreaterEqual(v, 8, n)
    def test_no_accuracy_words(self):
        blob = json.dumps(R).lower(); [self.assertNotIn(b, blob) for b in ("precision", "recall@", "f1", "% accurate")]
if __name__ == "__main__": unittest.main()
