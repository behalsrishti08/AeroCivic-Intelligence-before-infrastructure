"""Free, offline check that the REAL LangGraph engine runs the investigator and yields the same trace as the local shim. Run on a machine that has langgraph installed:
    pip install langgraph      (needs network; not done by Claude)  then:  python3 experimental/scripts/langgraph_check.py
It makes no model call. It prints the engine in use, per-question trace hashes, and whether they match the stored shim hashes (data/langgraph_reference.json, written on first run)."""
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import agent as A, planner as P, compare as C, engine as E
lab = L.Lab(); out = {}
for qid, q, who in C.questions():
    inv = A.Investigator(lab.ctx, C.StakeholderPlanner(who), max_steps=6, run_id="check"); r = inv.run(q, "Palm Beach")
    out[qid] = hashlib.sha256(json.dumps([(e["node"], e["tool"], e["input_sha256"], e["output_sha256"], e["error"]) for e in inv.trace.events]).encode()).hexdigest()[:16]
ref = ROOT / "experimental/data/langgraph_reference.json"
print("engine:", E.ENGINE)
if E.ENGINE == "local-shim":
    ref.write_text(json.dumps(dict(engine="local-shim", hashes=out), indent=1)); print("langgraph is NOT installed: wrote shim reference hashes to", ref.name)
else:
    r0 = json.loads(ref.read_text()) if ref.exists() else None
    if not r0: print("no shim reference yet: run once without langgraph first")
    else:
        same = r0["hashes"] == out; print("trace hashes identical to shim:", same)
        if not same: print({k: (r0["hashes"].get(k), v) for k, v in out.items() if r0["hashes"].get(k) != v}); sys.exit(1)
