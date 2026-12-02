"""Offline baseline-vs-agentic comparison (no model call). Writes experimental/data/compare_offline.json."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import compare as C, planner as P
lab = L.Lab(); res = {}
for j in ("Palm Beach", "Orlando", "Lakeland"):
    res[j] = C.run(lab.ctx, j, {"baseline_rag_single_search": lambda who: P.RulePlanner(), "agentic_offline_standin": lambda who: C.StakeholderPlanner(who)})
(ROOT / "experimental/data/compare_offline.json").write_text(json.dumps(res, indent=1))
for j, r in res.items():
    for n, v in r["results"].items(): print(f"{j:11s} {n:28s}", v["totals"])
