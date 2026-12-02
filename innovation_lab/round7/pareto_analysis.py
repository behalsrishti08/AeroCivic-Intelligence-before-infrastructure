"""Round 7 economic trade-offs (HYPOTHETICAL cost units). Pareto front over (cost, feasible pass rate, worst completion delay) from the TRAINING table; three cost weightings.
Reads nothing but the engine runs already defined in round7_experiment.py; writes round7_pareto.json. Not a recommendation: coefficients are placeholders."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import round7_experiment as R
T = R.table(); out = {}
for p in R.POLICIES:
    for wn, cm in R.COSTS.items():
        pts = [(d, R.cost(d, cm), T[(d, p)]["pass_rate_feasible"], T[(d, p)]["worst_delay"]) for d in R.DESIGNS]
        front = [x for x in pts if not any((y[1] <= x[1] and y[2] >= x[2] and y[3] <= x[3]) and (y[1] < x[1] or y[2] > x[2] or y[3] < x[3]) for y in pts)]
        front.sort(key=lambda x: x[1]); out[f"{p}|{wn}"] = [dict(design=list(d), cost=c, pass_rate_feasible=pr, worst_delay=wd) for d, c, pr, wd in front]
base = {wn: R.cost(R.MAXD, cm) for wn, cm in R.COSTS.items()}
out["_note"] = "HYPOTHETICAL cost units; selection of the 'knee' is a stakeholder choice, not computed. Front computed on training conditions only."
(Path(__file__).resolve().parent / "round7_pareto.json").write_text(json.dumps(out, indent=1))
for k, v in out.items():
    if k.startswith("_"): continue
    print(k, len(v), [(x["cost"], x["pass_rate_feasible"]) for x in v][:8])
