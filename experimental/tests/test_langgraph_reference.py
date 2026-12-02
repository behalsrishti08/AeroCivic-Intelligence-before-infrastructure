"""The stored shim trace hashes must describe the CURRENT planner and tools. When they drift (a legitimate change to routing or tool output), regenerate with scripts/langgraph_check.py on a machine WITHOUT langgraph, keep the old file as *.stale_*, then run the same script WITH langgraph: it must report identical hashes."""
import hashlib, json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import agent as A, compare as C, engine as E
class Ref(unittest.TestCase):
    def test_stored_hashes_match_current_traces_on_whichever_engine_runs(self):
        lab = L.Lab(); ref = json.loads((ROOT / "experimental/data/langgraph_reference.json").read_text())["hashes"]; got = {}
        for qid, q, who in C.questions():
            inv = A.Investigator(lab.ctx, C.StakeholderPlanner(who), max_steps=6, run_id="check"); inv.run(q, "Palm Beach")
            got[qid] = hashlib.sha256(json.dumps([(e["node"], e["tool"], e["input_sha256"], e["output_sha256"], e["error"]) for e in inv.trace.events]).encode()).hexdigest()[:16]
        self.assertEqual(got, ref, "stored trace hashes are stale: see this file's docstring")
if __name__ == "__main__": unittest.main()
