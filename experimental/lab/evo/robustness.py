"""Bounded decision robustness: do the alternatives that were checked on held-out conditions keep meeting the rule under the PRE-DECLARED tougher tests (loop.STRESSORS)?
Uses the existing engine and stressors on the TRAINING conditions only: held-out conditions are never reused (run-once ledger untouched). Baseline figures come from the report's own challenge stage."""
from __future__ import annotations
from . import loop as L

MAX_CANDS = 4

def run(spec, rep, budget=None) -> dict:
    val = {v.candidate_id for v in rep.validation}; cands = [c for c in rep.candidates if c.id in val][:MAX_CANDS]
    rows = [dict(id="baseline", stressors={s: [m.passed, m.runs, round(m.worst_completion_delay_min, 1)] for s, m in rep.challenge.items()})]
    try:
        for c in cands:
            res, pol = L._apply(spec, c); per = {}
            for s in spec.stress:
                m = L.metrics(spec, [r for v in L.evaluate(spec, res, pol, spec.conditions, spec.seeds, s, budget).values() for r in v]); per[s] = [m.passed, m.runs, round(m.worst_completion_delay_min, 1)]
            rows.append(dict(id=c.id, stressors=per))
    except L.BudgetExceeded as e:
        return dict(status="stopped_by_limit", reason=str(e), cell=["passed", "runs", "worst_delay_min"], rows=rows, stressors=list(spec.stress), basis="training conditions only")
    return dict(status="ok", cell=["passed", "runs", "worst_delay_min"], rows=rows, stressors=list(spec.stress),
                basis="training conditions with each pre-declared tougher test; held-out conditions are never reused", runs_per_cell=len(spec.conditions) * len(spec.seeds))
