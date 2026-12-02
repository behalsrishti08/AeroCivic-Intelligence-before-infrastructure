"""Operational What-If Laboratory: your design against ONE proposed change, on identical training conditions and seeds, paired run by run. Nothing is applied to the scenario
(the person applies a change explicitly elsewhere), held-out conditions are never used, and the engine is the existing one. Synthetic simulation only."""
from __future__ import annotations
import dataclasses
from . import adapter as AD, loop as L, view as V
from .contracts import CandidateModification, ContractError

def run(body: dict, budget=None) -> dict:
    if not isinstance(body, dict): raise AD.InputError("body must be an object")
    extra = set(body) - {"assumptions", "energy", "stress", "changes"}
    if extra: raise AD.InputError("unknown field: " + ", ".join(sorted(extra)))
    spec, interp = AD.build_spec({k: body.get(k) for k in ("assumptions", "energy", "stress") if body.get(k) is not None}); ch = body.get("changes")
    if not isinstance(ch, dict) or not ch: raise AD.InputError("changes must name at least one of: " + ", ".join(sorted(set(spec.bounds) | {"policy"})))
    kind = "policy" if set(ch) == {"policy"} else "joint" if "policy" in ch else "resource"
    try: cand = CandidateModification("WHATIF", kind, dict(ch), ("user",), "user what-if", 0.0); cand.validate(spec)
    except (ContractError, TypeError) as e: raise AD.InputError("change not allowed: " + str(e) + ". Allowed range for this scenario: " + "; ".join(f"{k} {lo:g} to {hi:g}" for k, (lo, hi) in sorted(spec.bounds.items())))
    res, pol = L._apply(spec, cand); obj = spec.objective
    a = L.evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds, None, budget); b = L.evaluate(spec, res, pol, spec.conditions, spec.seeds, None, budget)
    pair = dict(both=0, only_change=0, only_yours=0, neither=0); rows = []
    for c in spec.conditions:
        k = c.key(); ra, rb = a[k], b[k]
        for x, y in zip(ra, rb):
            px, py = L.passes(obj, x), L.passes(obj, y); pair["both" if px and py else "only_change" if py else "only_yours" if px else "neither"] += 1
        ma, mb = L.metrics(spec, ra), L.metrics(spec, rb)
        rows.append(dict(condition=k, label=V._cond_text(V._cond(k)), yours=[ma.passed, ma.runs], change=[mb.passed, mb.runs], worst_delay_yours=ma.worst_completion_delay_min, worst_delay_change=mb.worst_completion_delay_min))
    A = L.metrics(spec, [r for v in a.values() for r in v]); B = L.metrics(spec, [r for v in b.values() for r in v])
    return dict(status="ok", kind="operational_whatif", applied=False, change=dict(ch), description=V._fmt(ch), change_kind=kind,
                yours=dict(passed=A.passed, runs=A.runs, worst_delay_min=A.worst_completion_delay_min), with_change=dict(passed=B.passed, runs=B.runs, worst_delay_min=B.worst_completion_delay_min), paired=pair,
                conditions=rows, hypothetical_capital_delta=round(spec.cost_model.capital(res) - spec.cost_model.capital(spec.baseline), 6), cost_units="hypothetical (not currency)",
                basis="training conditions and seeds only; held-out conditions are never used for interactive exploration", spec_digest=spec.digest(), input_class="synthetic",
                note="Nothing was changed in your scenario. To use this change, apply it explicitly; it is then checked again, including on new conditions, by Investigate.")
