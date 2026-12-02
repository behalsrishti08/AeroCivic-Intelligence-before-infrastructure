"""Snapshot of the default-path Evolution result for the illustrative 250 kWh example, used to show that Batch A leaves the default path unchanged."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from experimental.lab.evo import adapter as AD, loop as L
P = dict(assumptions=dict(pads=4, charging_units=2), energy=dict(kwh_per_charge=250, charger_kw=350, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))
P2 = dict(assumptions=dict(pads=2, charging_units=2), energy=dict(kwh_per_charge=100, charger_kw=350), stress=dict(grid_mw=1, arrival_interval_min=15))
P3 = dict(assumptions=dict(pads=3, charging_units=3), energy=dict(kwh_per_charge=200, charger_kw=500, bess_kw=500, bess_kwh=1000), stress=dict(grid_mw=1.5, arrival_interval_min=8))
def snap(P=P):
    spec, _ = AD.build_spec(P); t = time.time(); r = L.run_loop(spec)
    return dict(spec_digest=spec.digest(), seconds=round(time.time() - t, 2), runs=r.reproducibility.total_runs, baseline=r.baseline.to_dict(),
                by_condition={k: v.to_dict() for k, v in sorted(r.baseline_by_condition.items())}, diagnoses=[(d.condition, d.kind) for d in r.diagnoses],
                retest={c.id: [c.kind, c.changes, r.retest[c.id].passed] for c in r.candidates}, validation={v.candidate_id: [v.metrics.passed, v.metrics.runs] for v in r.validation})
if __name__ == "__main__":
    out = Path(sys.argv[1]); out.write_text(json.dumps(dict(p250=snap(P), p100=snap(P2), p200=snap(P3)), indent=1, sort_keys=True)); print("written")
