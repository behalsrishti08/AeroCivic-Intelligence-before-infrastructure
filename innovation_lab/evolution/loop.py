"""Evolution Engine closed loop:  Generate -> Simulate -> Challenge -> Diagnose -> Modify -> Retest -> Verify -> Explain.

Deterministic: every number comes from engine/sim_engine.py or from the closed-form energy bound below. No model call, no randomness except seeded generators.
Gemini (or any LLM) may later be used ONLY to phrase `report.explanation` from this structured report; it never supplies a number.
Diagnoses are traceable: each EvidenceRef names the computation that produced it, and test_evolution.py recomputes every one.
"""
from __future__ import annotations
import hashlib, itertools, platform, sys, time
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional, Tuple
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine")); sys.path.insert(0, str(HERE))
import sim_engine as E
from contracts import *

KW = E.CHARGER_KW
POLICY_FACTORY = {"fcfs": E.FCFS, "least_laxity": E.LeastLaxity, "earliest_deadline": E.EarliestDeadline, "adaptive_share": E.AdaptiveShare,
                  "edf_fractional": E.EDFFractional, "just_in_time": E.JustInTime}
# pre-declared challenge perturbations: name -> kwargs for the scenario generator (and an interval multiplier). Fixed here, before any result is seen.
STRESSORS = {
    "soc50": dict(extra=dict(soc0=0.5)), "eff90": dict(extra=dict(efficiency=0.9)), "reserve20": dict(extra=dict(soc_min=0.2)),
    "lost3_more": dict(extra_lost=3), "surge": dict(interval_scale=0.6), "severe_grid": dict(remaining_scale=0.0),
}

class LedgerError(RuntimeError): pass

def engine_digest() -> str: return hashlib.sha256((HERE.parent / "engine" / "sim_engine.py").read_bytes()).hexdigest()

def to_design(r: ResourceSpec) -> E.Design:
    return E.Design(r.chargers, r.grid_mw, r.battery_mwh, r.discharge_mw, r.pads)

# ------------------------------------------------------------------ Generate / Simulate
def make_scenario(spec: ScenarioSpec, c: Condition, seed: int, stress: Optional[str] = None) -> E.Scenario:
    extra = dict(turnaround_min=spec.turnaround_min); interval = c.interval_min; remaining = c.remaining; lost = c.lost_chargers
    if stress:
        s = STRESSORS[stress]; extra.update(s.get("extra", {})); interval *= s.get("interval_scale", 1.0); lost += s.get("extra_lost", 0); remaining *= s.get("remaining_scale", 1.0)
    return E.round35_scenario(interval, remaining, c.duration_min, lost, seed, **extra)

def run_one(spec: ScenarioSpec, res: ResourceSpec, policy: str, c: Condition, seed: int, stress: Optional[str] = None):
    sc = make_scenario(spec, c, seed, stress); r = E.run(to_design(res), sc, POLICY_FACTORY[policy](), deadline_slack_min=spec.objective.max_completion_delay_min or 45.0)
    return sc, r

def passes(obj: Objective, r) -> bool:
    ok = (r.done == r.n or not obj.require_all_complete) and r.max_initial_wait <= obj.max_initial_wait_min and r.finish <= obj.max_finish_min
    if obj.max_completion_delay_min is not None: ok = ok and r.max_delay <= obj.max_completion_delay_min
    return ok

def metrics(spec: ScenarioSpec, rs: list) -> MetricSet:
    n = len(rs); p = sum(passes(spec.objective, r) for r in rs); wo = replace(spec.objective, max_completion_delay_min=None)
    return MetricSet(runs=n, passed=p, pass_rate=round(p / n, 6), worst_completion_delay_min=round(max(r.max_delay for r in rs), 3), worst_initial_wait_min=round(max(r.max_initial_wait for r in rs), 3),
                     max_unmet_kwh=round(max(r.unmet_kwh for r in rs), 3), interrupted_runs=sum(1 for r in rs if r.interrupted_jobs > 0), max_interrupted_aircraft=max(r.interrupted_jobs for r in rs),
                     deadline_misses_mean=round(sum(r.deadline_misses for r in rs) / n, 4), worst_finish_min=round(max(r.finish for r in rs), 3),
                     pass_rate_initial_wait_only=round(sum(passes(wo, r) for r in rs) / n, 6), conservation_max_err_kwh=max(r.conservation_error_kwh for r in rs),
                     soc_violations=sum(r.soc_violation for r in rs), power_violations=sum(r.power_violation for r in rs)).validate()

def evaluate(spec, res, policy, conditions, seeds, stress=None) -> Dict[str, list]:
    return {c.key(): [run_one(spec, res, policy, c, s, stress)[1] for s in seeds] for c in conditions}

# ------------------------------------------------------------------ closed-form necessary condition (proof of infeasibility)
def energy_bound(spec: ScenarioSpec, res: ResourceSpec, sc: E.Scenario) -> dict:
    """Upper bound on energy ANY policy (perfect foresight, divisible power, free preemption, unlimited chargers) can deliver within every aircraft's deadline.
    Valid only for the stated objective: deadline_i = arrival_i + ideal charge time + max_completion_delay (or the finish limit if the rule has no delay limit)."""
    obj = spec.objective; arr = list(sc.arrivals); en = list(sc.energy_kwh)
    dl = [min(a + e / KW * 60.0 + (obj.max_completion_delay_min if obj.max_completion_delay_min is not None else 1e9), obj.max_finish_min) for a, e in zip(arr, en)]
    pool = res.battery_mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency; end = sc.disruption_start + sc.duration; grid_part = batt_room = 0.0
    for m in range(int(max(dl)) + 2):
        n_open = sum(1 for a, d in zip(arr, dl) if a < m + 1 and d > m); cap = KW * n_open; mid = m + .5
        disr = sc.disruption_enabled and sc.disruption_start <= mid < end
        grid = res.grid_mw * 1000 * (sc.remaining if disr else 1.0); g = min(grid, cap); grid_part += g / 60.0
        if disr: batt_room += min(res.discharge_mw * 1000, cap - g) / 60.0
    required = sum(en); deliverable = min(required, grid_part + min(pool, batt_room))
    return dict(required_kwh=round(required, 3), deliverable_upper_bound_kwh=round(deliverable, 3), grid_part_kwh=round(grid_part, 3), battery_room_kwh=round(batt_room, 3), pool_kwh=round(pool, 3),
                shortfall_kwh=round(max(0.0, required - deliverable), 3), infeasible=required - deliverable > 1e-6)

# ------------------------------------------------------------------ Diagnose
def _ev(src, cond, metric, value): return EvidenceRef(src, cond, metric, value)

def diagnose(spec, baseline_runs, ctx=None) -> Tuple[FailureDiagnosis, ...]:
    out = []; base = spec.baseline; obj = spec.objective
    for i, c in enumerate(spec.conditions):
        key = c.key(); rs = baseline_runs[key]; m = metrics(spec, rs); did = f"D{i + 1:02d}"
        if m.pass_rate == 1.0:
            out.append(FailureDiagnosis(did, key, "passes", "none", "All runs meet the objective.", False, (_ev("baseline.metrics", key, "pass_rate", m.pass_rate),)).validate()); continue
        b = [energy_bound(spec, base, make_scenario(spec, c, s)) for s in spec.seeds]
        infeas = [x["infeasible"] for x in b]
        if all(infeas):
            sf = [x["shortfall_kwh"] for x in b]
            ev = (_ev("bound.closed_form", key, "shortfall_kwh_min", min(sf)), _ev("bound.closed_form", key, "shortfall_kwh_max", max(sf)), _ev("bound.closed_form", key, "required_kwh", b[0]["required_kwh"]),
                  _ev("bound.closed_form", key, "battery_pool_kwh", b[0]["pool_kwh"]), _ev("baseline.metrics", key, "pass_rate", m.pass_rate))
            out.append(FailureDiagnosis(did, key, "energy_infeasible_in_window", "energy available inside the deadlines (grid during the disruption + battery pool)",
                       f"No schedule can meet the objective: even with perfect foresight the site can deliver at most {round(b[0]['required_kwh'] - min(sf), 1)} to {round(b[0]['required_kwh'] - max(sf), 1)} kWh of {b[0]['required_kwh']} kWh by the deadlines.", True, ev).validate()); continue
        if base.pads is not None:
            rp = [run_one(spec, replace(base, pads=None), spec.baseline_policy, c, s)[1] for s in spec.seeds]; mp = metrics(spec, rp)
            if mp.pass_rate == 1.0:
                out.append(FailureDiagnosis(did, key, "pad_bound", f"landing pads ({base.pads})", "Same design with unlimited pads passes every run; with the pad limit it does not.", False,
                           (_ev("baseline.metrics", key, "pass_rate", m.pass_rate), _ev("probe.pads_unlimited", key, "pass_rate", mp.pass_rate), _ev("baseline.metrics", key, "worst_completion_delay_min", m.worst_completion_delay_min))).validate()); continue
        probes = {}
        for p in REGISTRY["causal_policies"]:
            if p == spec.baseline_policy: continue
            probes[p] = metrics(spec, [run_one(spec, base, p, c, s)[1] for s in spec.seeds]).pass_rate
        good = sorted(p for p, v in probes.items() if v == 1.0)
        if good:
            ev = tuple([_ev("baseline.metrics", key, "pass_rate", m.pass_rate)] + [_ev(f"probe.policy:{p}", key, "pass_rate", probes[p]) for p in sorted(probes)])
            out.append(FailureDiagnosis(did, key, "policy_limited", f"scheduling policy ({spec.baseline_policy})", "The same resources pass every run under: " + ", ".join(good) + ". Not proven for other conditions.", False, ev).validate()); continue
        if m.max_unmet_kwh > 0:
            out.append(FailureDiagnosis(did, key, "incomplete_energy", "energy not delivered by the horizon", "Some aircraft are not fully charged. This is a failure to find a solution, NOT a proof of infeasibility.", False,
                       (_ev("baseline.metrics", key, "max_unmet_kwh", m.max_unmet_kwh), _ev("baseline.metrics", key, "pass_rate", m.pass_rate))).validate()); continue
        out.append(FailureDiagnosis(did, key, "resource_limited", "not identified", "No registered policy and no pad change fixes it, and the energy bound does not prove infeasibility: more or different resources may help (not proven).", False,
                   tuple([_ev("baseline.metrics", key, "pass_rate", m.pass_rate), _ev("baseline.metrics", key, "worst_completion_delay_min", m.worst_completion_delay_min)] + [_ev(f"probe.policy:{p}", key, "pass_rate", probes[p]) for p in sorted(probes)])).validate())
    return tuple(out)

# ------------------------------------------------------------------ Modify
def _step_values(var, start):
    lo, hi, st = REGISTRY["design_variables"][var]; v = start
    while v + st <= hi + 1e-9:
        v = round(v + st, 6); yield v

def propose(spec, diagnoses) -> Tuple[List[CandidateModification], Dict[str, str]]:
    base = spec.baseline; cands: List[CandidateModification] = []; pruned: Dict[str, str] = {}; seen = set()
    def add(kind, changes, ids, why):
        k = (kind, tuple(sorted(changes.items())))
        if k in seen: return
        seen.add(k); res = replace(base, **changes) if kind == "resource" else base
        c = CandidateModification(f"C{len(cands) + 1:02d}", kind, dict(changes), tuple(ids), why, round(spec.cost_model.capital(res) - spec.cost_model.capital(base), 6)); c.validate(spec); cands.append(c)
    by = lambda kind: [d for d in diagnoses if d.kind == kind]
    for d in by("policy_limited"):
        for e in d.evidence:
            if e.source.startswith("probe.policy:") and e.value == 1.0: add("policy", {"policy": e.source.split(":", 1)[1]}, [d.id], f"Probe showed this policy passes every run of {d.condition} on the baseline resources.")
    for d in by("pad_bound"):
        for v in _step_values("pads", base.pads or 1):
            if spec.bounds.get("pads") and v > spec.bounds["pads"][1]: break
            add("resource", {"pads": v}, [d.id], "Pad count was the identified binding constraint; this is a step toward removing it (retest decides if it is enough)."); 
            if len([c for c in cands if "pads" in c.changes]) >= 3: break
    inf = by("energy_infeasible_in_window")
    if inf:
        conds = [c for c in spec.conditions if c.key() in {d.condition for d in inf}]
        for var in ("battery_mwh", "grid_mw", "discharge_mw"):
            lo_hi = spec.bounds.get(var); found = None
            for v in _step_values(var, getattr(base, var)):
                if lo_hi and v > lo_hi[1]: break
                res = replace(base, **{var: v})
                if all(not energy_bound(spec, res, make_scenario(spec, c, s))["infeasible"] for c in conds for s in spec.seeds): found = v; break
            if found is None: pruned[f"{var} increase"] = f"No value up to the allowed maximum removes the energy-bound proof of infeasibility for the infeasible conditions (necessary condition)."
            else: add("resource", {var: found}, [d.id for d in inf], f"Smallest {var} for which the energy bound no longer rules out the infeasible conditions (necessary, not sufficient).")
    for d in by("resource_limited") + by("incomplete_energy"):
        for var, delta in (("chargers", 1), ("chargers", 2), ("grid_mw", 1.0), ("battery_mwh", 1.0)):
            v = getattr(base, var) + delta; hi = spec.bounds.get(var, (None, REGISTRY["design_variables"][var][1]))[1]
            if v <= hi: add("resource", {var: v}, [d.id], "Exploratory single-variable step; nothing proves it helps.")
            else: pruned[f"{var}+{delta}"] = "exceeds allowed maximum"
    return cands, pruned

# ------------------------------------------------------------------ Retest / Pareto / Verify
def _apply(spec, c: Optional[CandidateModification]) -> Tuple[ResourceSpec, str]:
    if c is None: return spec.baseline, spec.baseline_policy
    if c.kind == "policy": return spec.baseline, c.changes["policy"]
    return replace(spec.baseline, **c.changes), spec.baseline_policy

def pareto(spec, retest: Dict[str, MetricSet], cands) -> Tuple[ParetoPoint, ...]:
    pts = []
    for cid, m in retest.items():
        c = next((x for x in cands if x.id == cid), None); res, _ = _apply(spec, c); pts.append((cid, m.pass_rate, spec.cost_model.capital(res), m.worst_completion_delay_min))
    out = []
    for cid, pr, cap, dl in pts:
        dom = any((p2 >= pr and c2 <= cap and d2 <= dl) and (p2 > pr or c2 < cap or d2 < dl) for i2, p2, c2, d2 in pts if i2 != cid)
        out.append(ParetoPoint(cid, pr, round(cap, 6), dl, dom))
    return tuple(out)

def verify(spec, chosen: List[Optional[CandidateModification]], ledger: dict) -> Tuple[ValidationResult, ...]:
    out = []
    for c in chosen:
        cid = c.id if c else "baseline"; token = hashlib.sha256(f"{spec.digest()}|{cid}|{c.digest() if c else ''}".encode()).hexdigest()[:16]
        if token in ledger: raise LedgerError(f"held-out set already used for {cid}; running it again would no longer be a held-out test")
        ledger[token] = cid; res, pol = _apply(spec, c)
        rs = [r for v in evaluate(spec, res, pol, spec.heldout_conditions, spec.heldout_seeds).values() for r in v]
        out.append(ValidationResult(cid, metrics(spec, rs), len(spec.heldout_conditions), len(spec.heldout_seeds), token))
    return tuple(out)

# ------------------------------------------------------------------ Explain (templated from the report; no model)
def explain(rep_parts: dict) -> str:
    b = rep_parts["baseline"]; d = rep_parts["diagnoses"]; v = rep_parts["validation"]; kinds = {}
    for x in d: kinds[x.kind] = kinds.get(x.kind, 0) + 1
    lines = [f"Baseline passes {b.passed}/{b.runs} runs ({b.pass_rate:.1%}) under the stated objective; under the initial-wait-only rule it would show {b.pass_rate_initial_wait_only:.1%}.",
             "Diagnoses: " + (", ".join(f"{n} condition(s) {k}" for k, n in sorted(kinds.items())) or "none") + "."]
    inf = [x for x in d if x.proven_infeasible]
    if inf: lines.append(f"{len(inf)} condition(s) are PROVEN infeasible for any policy under this objective and these resources; changing the schedule cannot fix them, only resources or the objective can.")
    vb = {x.candidate_id: x for x in v}
    for cid, x in vb.items(): lines.append(f"Held-out ({x.conditions} new conditions x {x.seeds} new seeds): {cid} passes {x.metrics.passed}/{x.metrics.runs} ({x.metrics.pass_rate:.1%}), worst completion delay {x.metrics.worst_completion_delay_min} min.")
    lines.append("This is a computational investigation on synthetic inputs. It is not an engineering design, a compliance finding, or a cost estimate (cost units are hypothetical).")
    return " ".join(lines)

LIMITATIONS = ("Synthetic arrivals, one aircraft class, one disruption per scenario, whole-charger granularity, 5-minute time step.",
               "Pass counts without confidence intervals; held-out conditions are new but come from the same generator family.",
               "A candidate that passes retest and validation is evidence inside this model only.",
               "Cost units are hypothetical placeholders.")

def run_loop(spec: ScenarioSpec, ledger: Optional[dict] = None, max_verify: int = 3) -> EvolutionReport:
    t0 = time.time(); spec.validate(); ledger = {} if ledger is None else ledger; runs = 0
    # Generate + Simulate
    base_runs = evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds); runs += sum(len(v) for v in base_runs.values())
    by_cond = {k: metrics(spec, v) for k, v in base_runs.items()}; baseline = metrics(spec, [r for v in base_runs.values() for r in v])
    # Challenge
    challenge = {}
    for s in spec.stress:
        cr = evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds, stress=s); runs += sum(len(v) for v in cr.values()); challenge[s] = metrics(spec, [r for v in cr.values() for r in v])
    # Diagnose -> Modify
    diagnoses = diagnose(spec, base_runs); cands, pruned = propose(spec, diagnoses)
    # Retest (identical conditions and seeds)
    retest = {"baseline": baseline}
    for c in cands:
        res, pol = _apply(spec, c); rr = evaluate(spec, res, pol, spec.conditions, spec.seeds); runs += sum(len(v) for v in rr.values()); retest[c.id] = metrics(spec, [r for v in rr.values() for r in v])
    par = pareto(spec, retest, cands)
    # Verify: baseline + the best non-dominated candidates (ranked by pass rate, then capital), once each
    front = sorted([p for p in par if not p.dominated and p.candidate_id != "baseline"], key=lambda p: (-p.pass_rate, p.capital_hypothetical))[:max_verify]
    chosen = [None] + [next(c for c in cands if c.id == p.candidate_id) for p in front]
    val = verify(spec, chosen, ledger); runs += sum(x.metrics.runs for x in val)
    parts = dict(baseline=baseline, diagnoses=diagnoses, validation=val)
    return EvolutionReport(spec, baseline, by_cond, challenge, diagnoses, tuple(cands), pruned, retest, par, val, spec.assumptions, LIMITATIONS, REQUIRED_EXTERNAL_VERIFICATION, explain(parts),
                           Reproducibility(SCHEMA_VERSION, spec.digest(), engine_digest(), platform.python_version(), spec.seeds, spec.heldout_seeds, runs, round(time.time() - t0, 3)))
