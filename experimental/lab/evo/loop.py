"""Evolution Engine closed loop:  Generate -> Simulate -> Challenge -> Diagnose -> Modify -> Retest -> Verify -> Explain.

Deterministic: every number comes from sim.py or from the closed-form energy bound below. No model call. Gemini may only phrase the explanation of a finished report; it never supplies a number.
Bounded: a Budget (runs and wall-clock) stops the computation with BudgetExceeded rather than running away. Diagnoses are traceable: each EvidenceRef names the computation that produced it.
Units: ResourceSpec and results are in the USER's units. The engine models 500 kW chargers; a user charger rating P and energy per aircraft E are run EXACTLY by scaling every power and energy by
k = 500/P (time = energy/power is unchanged), and results are scaled back. test_evo.py checks this invariance against a direct run.
"""
from __future__ import annotations
import hashlib, platform, time
from dataclasses import replace
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from . import sim as E
from .contracts import *

from . import policies_ext as PX
POLICY_FACTORY = {"shortest_remaining": PX.ShortestRemaining, "hybrid": PX.Hybrid, "fcfs": E.FCFS, "least_laxity": E.LeastLaxity, "earliest_deadline": E.EarliestDeadline, "adaptive_share": E.AdaptiveShare, "edf_fractional": E.EDFFractional, "just_in_time": E.JustInTime}
STRESSORS = {   # pre-declared challenge perturbations, fixed before any result is seen
    "soc50": dict(extra=dict(soc0=0.5)), "eff90": dict(extra=dict(efficiency=0.9)), "reserve20": dict(extra=dict(soc_min=0.2)),
    "lost3_more": dict(extra_lost=3), "surge": dict(interval_scale=0.6), "severe_grid": dict(remaining_scale=0.0),
}
STRESSOR_TEXT = {"soc50": "storage starts half full", "eff90": "storage discharge efficiency 90%", "reserve20": "20% of storage held in reserve", "lost3_more": "three more chargers unavailable during the outage",
                 "surge": "aircraft arrive 40% closer together", "severe_grid": "grid supply lost completely during the outage"}
MAX_STEP_VALUES = 12

class LedgerError(RuntimeError): pass
class BudgetExceeded(RuntimeError): pass

class Budget:
    """Hard limits on one investigation. `runs` counts simulation runs; `seconds` is wall clock. check() is called between runs, so a limit stops work promptly."""
    def __init__(self, max_runs: int = 40000, max_seconds: float = 20.0, cancel: Optional[Callable[[], bool]] = None, progress: Optional[Callable[[str, int], None]] = None):
        self.max_runs, self.max_seconds, self.cancel, self.progress = max_runs, max_seconds, cancel, progress; self.runs = 0; self.t0 = time.time(); self.stage = "start"
    def tick(self, n=1):
        self.runs += n
        if self.runs > self.max_runs: raise BudgetExceeded(f"run limit {self.max_runs} reached")
        if time.time() - self.t0 > self.max_seconds: raise BudgetExceeded(f"time limit {self.max_seconds:g} s reached")
        if self.cancel and self.cancel(): raise BudgetExceeded("cancelled")
    def enter(self, stage):
        self.stage = stage
        if self.progress: self.progress(stage, self.runs)

def engine_digest() -> str: return hashlib.sha256((Path(__file__).resolve().parent / "sim.py").read_bytes()).hexdigest()

def k_of(spec: ScenarioSpec) -> float: return E.CHARGER_KW / spec.charger_kw
def to_design(spec: ScenarioSpec, r: ResourceSpec) -> E.Design:
    k = k_of(spec); return E.Design(r.chargers, r.grid_mw * k, r.battery_mwh * k, r.discharge_mw * k, r.pads)

# ------------------------------------------------------------------ Generate / Simulate
def make_scenario(spec: ScenarioSpec, c: Condition, seed: int, stress: Optional[str] = None) -> E.Scenario:
    extra = dict(turnaround_min=spec.turnaround_min); interval = c.interval_min; remaining = c.remaining; lost = c.lost_chargers
    if stress:
        s = STRESSORS[stress]; extra.update(s.get("extra", {})); interval *= s.get("interval_scale", 1.0); lost += s.get("extra_lost", 0); remaining *= s.get("remaining_scale", 1.0)
    sc = E.round35_scenario(interval, remaining, c.duration_min, lost, seed, n_arrivals=spec.aircraft, energy_kwh=spec.energy_kwh * k_of(spec), **extra)
    if getattr(spec, "demand_mix", "uniform") == "mixed":     # mixed fleet: 80/100/120% of the stated energy, drawn per aircraft with the engine's own seeded helper
        e = spec.energy_kwh * k_of(spec); sc = E.varied_energy(sc, seed, (0.8 * e, e, 1.2 * e))
    return sc

def run_one(spec, res, policy, c, seed, stress=None, budget: Optional[Budget] = None):
    if budget: budget.tick()
    sc = make_scenario(spec, c, seed, stress); r = E.run(to_design(spec, res), sc, POLICY_FACTORY[policy](), deadline_slack_min=spec.objective.max_completion_delay_min or 45.0)
    if getattr(spec, "protocol", "v1") == "v2": r = replace(r, finish=r.finish - span_credit(spec, c, stress))
    return sc, r

def span_credit(spec: ScenarioSpec, c: Condition, stress: Optional[str] = None) -> float:
    """Protocol v2: minutes by which this condition's arrival schedule is longer than the nominal design-day schedule (never negative).
    The v1 finish limit is an absolute clock time sized for the nominal schedule, (aircraft-1) x nominal interval + service allowance, so a lighter-demand schedule
    (longer interval) is penalised for arriving later. v2 measures finish as time beyond the schedule span; it can only relax v1, never tighten it. See docs/PROTOCOL_V2.md."""
    nominal = max(x.interval_min for x in spec.conditions); iv = c.interval_min * (STRESSORS[stress].get("interval_scale", 1.0) if stress else 1.0)
    return max(0.0, (spec.aircraft - 1) * (iv - nominal))

def passes(obj: Objective, r) -> bool:
    ok = (r.done == r.n or not obj.require_all_complete) and r.max_initial_wait <= obj.max_initial_wait_min and r.finish <= obj.max_finish_min
    if obj.max_completion_delay_min is not None: ok = ok and r.max_delay <= obj.max_completion_delay_min
    return ok

def metrics(spec: ScenarioSpec, rs: list) -> MetricSet:
    n = len(rs); p = sum(passes(spec.objective, r) for r in rs); wo = replace(spec.objective, max_completion_delay_min=None)
    return MetricSet(runs=n, passed=p, pass_rate=round(p / n, 6), worst_completion_delay_min=round(max(r.max_delay for r in rs), 3), worst_initial_wait_min=round(max(r.max_initial_wait for r in rs), 3),
                     max_unmet_kwh=round(max(r.unmet_kwh for r in rs) / k_of(spec), 3), interrupted_runs=sum(1 for r in rs if r.interrupted_jobs > 0), max_interrupted_aircraft=max(r.interrupted_jobs for r in rs),
                     deadline_misses_mean=round(sum(r.deadline_misses for r in rs) / n, 4), worst_finish_min=round(max(r.finish for r in rs), 3),
                     pass_rate_initial_wait_only=round(sum(passes(wo, r) for r in rs) / n, 6), conservation_max_err_kwh=max(r.conservation_error_kwh for r in rs) / k_of(spec),
                     soc_violations=sum(r.soc_violation for r in rs), power_violations=sum(r.power_violation for r in rs)).validate()

def evaluate(spec, res, policy, conditions, seeds, stress=None, budget=None) -> Dict[str, list]:
    return {c.key(): [run_one(spec, res, policy, c, s, stress, budget)[1] for s in seeds] for c in conditions}

# ------------------------------------------------------------------ closed-form necessary condition (proof of infeasibility)
def split_metrics(spec, runs_by_cond: dict) -> dict:
    """passed / runs / worst completion delay for outage-free ('normal') and outage ('disrupted') conditions, from the same runs the aggregate uses."""
    out = {}
    for name, sel in (("normal", lambda k: k.split("|")[1] == "r1"), ("disrupted", lambda k: k.split("|")[1] != "r1")):
        rs = [r for k, v in runs_by_cond.items() if sel(k) for r in v]
        if rs: m = metrics(spec, rs); out[name] = [m.passed, m.runs, m.worst_completion_delay_min]
    return out

def energy_bound(spec: ScenarioSpec, res: ResourceSpec, sc: E.Scenario) -> dict:
    """Upper bound on energy ANY policy (perfect foresight, divisible power, free preemption, unlimited chargers and pads) can deliver within every aircraft's deadline.
    Valid only for the stated objective: deadline_i = arrival_i + ideal charge time + max_completion_delay (or the finish limit if the rule has no delay limit). Reported in the user's kWh."""
    obj = spec.objective; k = k_of(spec); KW = E.CHARGER_KW; arr = list(sc.arrivals); en = list(sc.energy_kwh)
    dl = [min(a + e / KW * 60.0 + (obj.max_completion_delay_min if obj.max_completion_delay_min is not None else 1e9), obj.max_finish_min) for a, e in zip(arr, en)]
    pool = res.battery_mwh * k * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency; end = sc.disruption_start + sc.duration; grid_part = batt_room = 0.0
    for m in range(int(max(dl)) + 2):
        n_open = sum(1 for a, d in zip(arr, dl) if a < m + 1 and d > m); cap = KW * n_open; mid = m + .5
        disr = sc.disruption_enabled and sc.disruption_start <= mid < end
        grid = res.grid_mw * k * 1000 * (sc.remaining if disr else 1.0); g = min(grid, cap); grid_part += g / 60.0
        if disr: batt_room += min(res.discharge_mw * k * 1000, cap - g) / 60.0
    required = sum(en); deliverable = min(required, grid_part + min(pool, batt_room)); u = lambda x: round(x / k, 3)
    return dict(required_kwh=u(required), deliverable_upper_bound_kwh=u(deliverable), grid_part_kwh=u(grid_part), battery_room_kwh=u(batt_room), pool_kwh=u(pool), shortfall_kwh=u(max(0.0, required - deliverable)), infeasible=required - deliverable > 1e-6 * max(1.0, required))

# ------------------------------------------------------------------ Diagnose
def _ev(src, cond, metric, value): return EvidenceRef(src, cond, metric, value)

def diagnose(spec, baseline_runs, budget=None, policy_runs=None) -> Tuple[FailureDiagnosis, ...]:
    out = []; base = spec.baseline
    for i, c in enumerate(spec.conditions):
        key = c.key(); rs = baseline_runs[key]; m = metrics(spec, rs); did = f"D{i + 1:02d}"
        if m.pass_rate == 1.0:
            out.append(FailureDiagnosis(did, key, "passes", "none", "All runs meet the objective.", False, (_ev("baseline.metrics", key, "pass_rate", m.pass_rate),)).validate()); continue
        b = [energy_bound(spec, base, make_scenario(spec, c, s)) for s in spec.seeds]
        if all(x["infeasible"] for x in b):
            sf = [x["shortfall_kwh"] for x in b]
            ev = (_ev("bound.closed_form", key, "shortfall_kwh_min", min(sf)), _ev("bound.closed_form", key, "shortfall_kwh_max", max(sf)), _ev("bound.closed_form", key, "required_kwh", b[0]["required_kwh"]),
                  _ev("bound.closed_form", key, "battery_pool_kwh", b[0]["pool_kwh"]), _ev("baseline.metrics", key, "pass_rate", m.pass_rate))
            out.append(FailureDiagnosis(did, key, "energy_infeasible_in_window", "energy available inside the deadlines (grid during the outage + storage)",
                       f"No schedule can meet the objective: even with perfect foresight the site can deliver at most {round(b[0]['required_kwh'] - max(sf), 1)} to {round(b[0]['required_kwh'] - min(sf), 1)} kWh (depending on the run) of the {b[0]['required_kwh']} kWh needed by the deadlines.", True, ev).validate()); continue
        if base.pads is not None:
            rp = [run_one(spec, replace(base, pads=None), spec.baseline_policy, c, s, None, budget)[1] for s in spec.seeds]; mp = metrics(spec, rp)
            if mp.pass_rate == 1.0:
                out.append(FailureDiagnosis(did, key, "pad_bound", f"landing pads ({base.pads})", "Same design with unlimited pads passes every run; with the pad limit it does not.", False,
                           (_ev("baseline.metrics", key, "pass_rate", m.pass_rate), _ev("probe.pads_unlimited", key, "pass_rate", mp.pass_rate), _ev("baseline.metrics", key, "worst_completion_delay_min", m.worst_completion_delay_min))).validate()); continue
        probes = {}
        for p in REGISTRY["causal_policies"]:
            if p == spec.baseline_policy: continue
            probes[p] = metrics(spec, policy_runs[p][key] if policy_runs and p in policy_runs else [run_one(spec, base, p, c, s, None, budget)[1] for s in spec.seeds]).pass_rate   # same runs as the comparison: deterministic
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

def relaxations(spec) -> Dict[str, ResourceSpec]:
    """One resource at a time pushed well past the baseline (the counterfactual used to name the limiting resource). The relaxed values are recorded in the report."""
    b = spec.baseline; out = {}
    if b.pads is not None: out["landing pads"] = replace(b, pads=min(60, max(b.pads * 2, b.pads + 4)))
    out["chargers"] = replace(b, chargers=min(40, max(b.chargers * 2, b.chargers + 2)))
    out["grid supply"] = replace(b, grid_mw=min(50.0, round(b.grid_mw * 2, 3)))
    sm = round(max(b.battery_mwh * 2, spec.energy_kwh * spec.aircraft / 1000 * 0.5), 3); out["storage"] = replace(b, battery_mwh=min(40.0, sm), discharge_mw=min(20.0, round(max(b.discharge_mw * 2, b.chargers * spec.charger_kw / 1000 * 0.5), 3)))
    allr = b
    for v in out.values(): allr = replace(allr, **{f: getattr(v, f) for f in ("pads", "chargers", "grid_mw", "battery_mwh", "discharge_mw") if getattr(v, f) != getattr(b, f)})
    out["everything at once"] = allr
    return {k: v for k, v in out.items() if v != b}

def _split(spec, rr):
    """Pass rates on normal-day conditions (no outage) and outage conditions separately; the limiting resource differs between them."""
    n = [x for k, v in rr.items() if k.split("|")[1] == "r1" for x in v]; o = [x for k, v in rr.items() if k.split("|")[1] != "r1" for x in v]
    f = lambda xs: (round(sum(passes(spec.objective, r) for r in xs) / len(xs), 6) if xs else None)
    return f(n), f(o)

def bottleneck_probe(spec, baseline: MetricSet, base_runs, budget=None) -> Dict[str, dict]:
    bn, bo = _split(spec, base_runs); res = {}
    for name, r in relaxations(spec).items():
        rr = evaluate(spec, r, spec.baseline_policy, spec.conditions, spec.seeds, None, budget); m = metrics(spec, [x for v in rr.values() for x in v]); n, o = _split(spec, rr)
        res[name] = dict(relaxed_design=r.to_dict(), pass_rate=m.pass_rate, baseline_pass_rate=baseline.pass_rate, gain=round(m.pass_rate - baseline.pass_rate, 6),
                         normal_day=dict(pass_rate=n, baseline=bn, gain=None if n is None else round(n - bn, 6)), outage=dict(pass_rate=o, baseline=bo, gain=None if o is None else round(o - bo, 6)))
    return res

# ------------------------------------------------------------------ Modify
def _step_values(var, start, hi_override=None):
    lo, hi, st = REGISTRY["design_variables"][var]; hi = min(hi, hi_override) if hi_override is not None else hi; v = start; n = 0
    while v + st <= hi + 1e-9 and n < MAX_STEP_VALUES * 4:
        v = round(v + st, 6); n += 1; yield v

def propose(spec, diagnoses) -> Tuple[List[CandidateModification], Dict[str, str]]:
    base = spec.baseline; cands: List[CandidateModification] = []; pruned: Dict[str, str] = {}; seen = set()
    def add(kind, changes, ids, why):
        k = (kind, tuple(sorted(changes.items())))
        if k in seen: return
        seen.add(k); res = replace(base, **changes) if kind == "resource" else base
        c = CandidateModification(f"C{len(cands) + 1:02d}", kind, dict(changes), tuple(ids), why, round(spec.cost_model.capital(res) - spec.cost_model.capital(base), 6)); c.validate(spec); cands.append(c)
    by = lambda kind: [d for d in diagnoses if d.kind == kind]; hi_of = lambda var: spec.bounds.get(var, (None, None))[1]
    for d in by("policy_limited"):
        for e in d.evidence:
            if e.source.startswith("probe.policy:") and e.value == 1.0: add("policy", {"policy": e.source.split(":", 1)[1]}, [d.id], f"A probe showed this policy passes every run of {d.condition} on the baseline resources.")
    for d in by("pad_bound"):
        n = 0
        for v in _step_values("pads", base.pads or 1, hi_of("pads")):
            add("resource", {"pads": v}, [d.id], "Pad count was the identified limit; this is a step toward removing it (the retest decides whether it is enough)."); n += 1
            if n >= 3: break
    inf = by("energy_infeasible_in_window")
    if inf:
        conds = [c for c in spec.conditions if c.key() in {d.condition for d in inf}]
        for var in ("battery_mwh", "grid_mw", "discharge_mw"):
            found = None; start = getattr(base, var); n = 0
            for v in _step_values(var, start, hi_of(var)):
                n += 1
                if n > MAX_STEP_VALUES: break
                res = replace(base, **{var: v})
                if all(not energy_bound(spec, res, make_scenario(spec, c, s))["infeasible"] for c in conds for s in spec.seeds): found = v; break
            if found is None: pruned[f"{var} increase"] = f"No value within the allowed range ({MAX_STEP_VALUES} steps) removes the energy-bound proof of infeasibility for the infeasible conditions (necessary condition)."
            else: add("resource", {var: found}, [d.id for d in inf], f"Smallest {var} for which the energy bound no longer rules out the infeasible conditions (necessary, not sufficient).")
    for d in by("resource_limited") + by("incomplete_energy"):
        for var, delta in (("chargers", 1), ("chargers", 2), ("grid_mw", max(0.25, round(base.grid_mw * 0.25, 2))), ("battery_mwh", max(0.25, round(max(base.battery_mwh, spec.energy_kwh / 1000 * 2) * 0.5, 2)))):
            v = round(getattr(base, var) + delta, 6); hi = spec.bounds.get(var, (None, REGISTRY["design_variables"][var][1]))[1]
            if v <= hi: add("resource", {var: v}, [d.id], "Exploratory single-variable step; nothing proves it helps.")
            else: pruned[f"{var}+{delta}"] = "exceeds allowed maximum"
    return cands, pruned

MAX_PAIRS = 6; MAX_PAIR_SOURCES = 4

def propose_pairs(spec, cands, retest, start_id: int) -> List[CandidateModification]:
    """Bounded combined-resource candidates. Members are single-resource candidates that changed the pass rate or the worst delay on their own, one per design variable (no policy members).
    The combination is TESTED, never assumed: complementary effects can appear (relieving one resource moves the limit to another, Rounds 6-7) and so can none."""
    base = spec.baseline; b = retest["baseline"]
    src = [c for c in cands if c.kind == "resource" and len(c.changes) == 1 and c.id in retest
           and (retest[c.id].pass_rate > b.pass_rate + 1e-9 or retest[c.id].worst_completion_delay_min < b.worst_completion_delay_min - 1e-9)]
    src.sort(key=lambda c: (-retest[c.id].pass_rate, retest[c.id].worst_completion_delay_min, c.hypothetical_capital_delta, c.id))
    best = {}
    for c in src:                                  # the best candidate per design variable, so pairs combine different resources
        var = next(iter(c.changes)); best.setdefault(var, c)
    pool = list(best.values())[:MAX_PAIR_SOURCES]; out = []
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            if len(out) >= MAX_PAIRS: return out
            a, c2 = pool[i], pool[j]; ch = {**a.changes, **c2.changes}; res = replace(base, **ch)
            pc = CandidateModification(f"C{start_id + len(out):02d}", "resource", ch, tuple(sorted(set(a.from_diagnoses) | set(c2.from_diagnoses))),
                  f"Combines {a.id} and {c2.id}, which each changed the result alone. Whether they help together is what the retest decides; nothing assumes it.",
                  round(spec.cost_model.capital(res) - spec.cost_model.capital(base), 6)); pc.validate(spec); out.append(pc)
    return out

MAX_COMPLEMENTS = 2
COMPLEMENTS = (("battery_mwh", "discharge_mw", "stored energy can only be used as fast as it can be discharged"), ("grid_mw", "battery_mwh", "more grid power and more stored energy can each be useless while the other still limits"),
               ("chargers", "grid_mw", "more chargers need more power to run at the same time"))

def propose_complements(spec, cands, retest, start_id: int, existing: List[CandidateModification], diagnoses=()) -> List[CandidateModification]:
    """Bounded complementary pairs: two resources that depend on each other, tested together even if NEITHER changed the result alone (relieving one limit can only expose the next, Rounds 6-7).
    Each member is the smallest single step in that variable (taken from the single candidates when present, else the first allowed step). The combination is tested, never assumed to help."""
    dids = tuple(d.id for d in diagnoses if d.kind in ("resource_limited", "incomplete_energy", "energy_infeasible_in_window"))[:3]
    if not dids: return []                        # a candidate must trace to a diagnosed limit
    base = spec.baseline; hi_of = lambda var: spec.bounds.get(var, (None, None))[1]; have = {tuple(sorted(c.changes.items())) for c in cands + existing}; out = []
    def step(var):
        singles = [c for c in cands if c.kind == "resource" and set(c.changes) == {var}]
        if singles: return min(singles, key=lambda c: (c.changes[var], c.id)).changes[var]
        return next(iter(_step_values(var, getattr(base, var), hi_of(var))), None)
    for va, vb, why in COMPLEMENTS:
        if len(out) >= MAX_COMPLEMENTS: break
        x, y = step(va), step(vb)
        if x is None or y is None: continue
        ch = {va: x, vb: y}; key = tuple(sorted(ch.items()))
        if key in have: continue
        res = replace(base, **ch)
        try: pc = CandidateModification(f"C{start_id + len(out):02d}", "resource", ch, dids, f"Complementary pair ({va} and {vb}): {why}. Tested together because one may only help once the other no longer limits it; nothing assumes it helps.",
                                        round(spec.cost_model.capital(res) - spec.cost_model.capital(base), 6)); pc.validate(spec)
        except Exception: continue
        have.add(key); out.append(pc)
    return out

MAX_POLICY_CANDS = 2; MAX_JOINT = 3

def compare_policies(spec, base_runs, budget=None) -> Tuple[dict, Dict[str, dict]]:
    """Every registered causal policy on the BASELINE equipment, the same training conditions and the same seeds. Paired against the baseline policy run by run (same condition, same seed).
    Paired counts, not confidence intervals: the conditions are a designed grid, not a random sample."""
    runs = {spec.baseline_policy: base_runs}
    for p in REGISTRY["causal_policies"]:
        if p != spec.baseline_policy: runs[p] = evaluate(spec, spec.baseline, p, spec.conditions, spec.seeds, None, budget)
    ok = lambda rr: {(k, i): passes(spec.objective, r) for k, v in rr.items() for i, r in enumerate(v)}; bp = ok(base_runs); rows = []
    for p in REGISTRY["causal_policies"]:
        rr = runs[p]; flat = [r for v in rr.values() for r in v]; m = metrics(spec, flat); pp = ok(rr)
        rows.append(dict(policy=p, is_baseline=p == spec.baseline_policy, runs=m.runs, passed=m.passed, pass_rate=m.pass_rate, worst_completion_delay_min=m.worst_completion_delay_min,
                         worst_initial_wait_min=m.worst_initial_wait_min, late_aircraft_mean=m.deadline_misses_mean, max_unfinished_aircraft=max(r.n - r.done for r in flat), interrupted_runs=m.interrupted_runs,
                         violations=m.soc_violations + m.power_violations,
                         paired=dict(both_pass=sum(pp[x] and bp[x] for x in bp), only_this=sum(pp[x] and not bp[x] for x in bp), only_baseline=sum(bp[x] and not pp[x] for x in bp), neither=sum(not pp[x] and not bp[x] for x in bp))))
    return dict(baseline_policy=spec.baseline_policy, conditions=len(spec.conditions), seeds=len(spec.seeds), rows=rows), runs

def propose_policies(spec, comparison, cands, diagnoses, start_id: int) -> List[CandidateModification]:
    """Policies that beat the baseline policy on total passes but did not fully pass any condition (those are already proposed from 'policy_limited'). Bounded to MAX_POLICY_CANDS."""
    dids = tuple(d.id for d in diagnoses if d.kind != "passes")[:3]
    if not dids: return []
    have = {c.changes.get("policy") for c in cands if c.kind == "policy"}; base = next(r for r in comparison["rows"] if r["is_baseline"])
    better = sorted((r for r in comparison["rows"] if not r["is_baseline"] and r["passed"] > base["passed"] and r["policy"] not in have), key=lambda r: (-r["passed"], r["worst_completion_delay_min"], r["policy"]))
    out = []
    for r in better[:MAX_POLICY_CANDS]:
        c = CandidateModification(f"C{start_id + len(out):02d}", "policy", {"policy": r["policy"]}, dids, f"Charging order '{r['policy']}' passed {r['passed']} of {r['runs']} runs on your equipment against {base['passed']} for '{base['policy']}' (same conditions and seeds). Retested and checked on new conditions like every candidate.", 0.0)
        c.validate(spec); out.append(c)
    return out

def propose_joint(spec, comparison, cands, retest, start_id: int) -> Tuple[List[CandidateModification], Optional[str]]:
    """Joint candidates: the best charging order that is not worse than the baseline policy, combined with each of the best single equipment changes. Tested together, never assumed to help."""
    base = next(r for r in comparison["rows"] if r["is_baseline"])
    pols = sorted((r for r in comparison["rows"] if not r["is_baseline"] and r["passed"] >= base["passed"]), key=lambda r: (-r["passed"], r["worst_completion_delay_min"], r["policy"]))
    if not pols: return [], "no other charging order did at least as well as the current one on your equipment"
    pol = pols[0]["policy"]; singles = [c for c in cands if c.kind == "resource" and len(c.changes) == 1 and c.id in retest]
    singles.sort(key=lambda c: (-retest[c.id].pass_rate, retest[c.id].worst_completion_delay_min, c.hypothetical_capital_delta, c.id))
    out = []
    for m in singles[:MAX_JOINT]:
        ch = dict(m.changes); ch["policy"] = pol; res = replace(spec.baseline, **m.changes)
        c = CandidateModification(f"C{start_id + len(out):02d}", "joint", ch, m.from_diagnoses, f"Joint change: charging order '{pol}' together with {next(iter(m.changes))}. Tested together because an equipment change and a charging order can help each other; nothing assumes it helps.",
                                  round(spec.cost_model.capital(res) - spec.cost_model.capital(spec.baseline), 6))
        c.validate(spec); out.append(c)
    return out, None if out else "no single equipment change was available to combine with"

# ------------------------------------------------------------------ Retest / Pareto / Verify
def _apply(spec, c: Optional[CandidateModification]) -> Tuple[ResourceSpec, str]:
    if c is None: return spec.baseline, spec.baseline_policy
    if c.kind == "policy": return spec.baseline, c.changes["policy"]
    if c.kind == "joint": return replace(spec.baseline, **{k: v for k, v in c.changes.items() if k != "policy"}), c.changes["policy"]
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

def verify(spec, chosen: List[Optional[CandidateModification]], ledger: dict, budget=None, split_out: Optional[dict] = None) -> Tuple[ValidationResult, ...]:
    out = []; pending = {}
    for c in chosen:
        cid = c.id if c else "baseline"; token = hashlib.sha256(f"{spec.digest()}|{cid}|{c.digest() if c else ''}".encode()).hexdigest()[:16]
        if token in ledger: raise LedgerError(f"held-out set already used for {cid}; running it again would no longer be a held-out test")
        res, pol = _apply(spec, c)
        hr = evaluate(spec, res, pol, spec.heldout_conditions, spec.heldout_seeds, None, budget); rs = [r for v in hr.values() for r in v]
        if split_out is not None: split_out[cid] = split_metrics(spec, hr)
        pending[token] = cid; out.append(ValidationResult(cid, metrics(spec, rs), len(spec.heldout_conditions), len(spec.heldout_seeds), token))
    ledger.update(pending)  # committed only when every held-out evaluation finished, so a cancelled run does not use up the held-out set
    return tuple(out)

# ------------------------------------------------------------------ Explain (templated from the report; no model)
def explain(rep_parts: dict) -> str:
    b = rep_parts["baseline"]; d = rep_parts["diagnoses"]; v = rep_parts["validation"]; kinds = {}
    for x in d: kinds[x.kind] = kinds.get(x.kind, 0) + 1
    lines = [f"Baseline passes {b.passed}/{b.runs} runs ({b.pass_rate:.1%}) under the stated objective; under the initial-wait-only rule it would show {b.pass_rate_initial_wait_only:.1%}.",
             "Diagnoses: " + (", ".join(f"{n} condition(s) {k}" for k, n in sorted(kinds.items())) or "none") + "."]
    inf = [x for x in d if x.proven_infeasible]
    if inf: lines.append(f"{len(inf)} condition(s) are PROVEN infeasible for any policy under this objective and these resources; changing the schedule cannot fix them, only resources or the objective can.")
    for x in v: lines.append(f"Held-out ({x.conditions} new conditions x {x.seeds} new seeds): {x.candidate_id} passes {x.metrics.passed}/{x.metrics.runs} ({x.metrics.pass_rate:.1%}), worst completion delay {x.metrics.worst_completion_delay_min} min.")
    lines.append("This is a computational investigation on synthetic inputs. It is not an engineering design, a compliance finding, or a cost estimate (cost units are hypothetical).")
    return " ".join(lines)

LIMITATIONS = ("Synthetic arrival wave, one aircraft class, one outage per scenario, whole-charger granularity, 5-minute time step; no measured operations.",
               "Pass counts without confidence intervals; held-out conditions are new but come from the same generator family, so passing them does not show resilience to everything.",
               "A candidate that passes retest and validation is evidence inside this model only; designs that were acceptable on training conditions have failed on new conditions in Round 7.",
               "The grid capacity is an assumption you supply; only the serving utility can state available capacity.",
               "Cost units are hypothetical placeholders, not prices.")

def run_loop(spec: ScenarioSpec, ledger: Optional[dict] = None, max_verify: int = 3, budget: Optional[Budget] = None) -> EvolutionReport:
    t0 = time.time(); spec.validate(); ledger = {} if ledger is None else ledger; budget = budget or Budget(); events = []; secs = {}
    def stage(name):
        nonlocal t_stage
        now = time.time()
        if events: secs[events[-1]["stage"]] = round(now - t_stage, 4)
        events.append(dict(stage=name, runs=budget.runs)); t_stage = now; budget.enter(name)
    t_stage = t0
    stage("simulate")
    base_runs = evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds, None, budget)
    by_cond = {k: metrics(spec, v) for k, v in base_runs.items()}; baseline = metrics(spec, [r for v in base_runs.values() for r in v])
    stage("challenge"); challenge = {}
    for s in spec.stress:
        cr = evaluate(spec, spec.baseline, spec.baseline_policy, spec.conditions, spec.seeds, s, budget); challenge[s] = metrics(spec, [r for v in cr.values() for r in v])
    stage("compare"); comparison, pol_runs = compare_policies(spec, base_runs, budget)
    stage("diagnose"); diagnoses = diagnose(spec, base_runs, budget, pol_runs); bott = bottleneck_probe(spec, baseline, base_runs, budget) if baseline.pass_rate < 1.0 else {}
    stage("modify"); cands, pruned = propose(spec, diagnoses); cands = cands + propose_policies(spec, comparison, cands, diagnoses, len(cands) + 1)
    stage("retest"); retest = {"baseline": baseline}; splits = {"baseline": {"train": split_metrics(spec, base_runs)}}
    for c in cands:
        res, pol = _apply(spec, c); rr = pol_runs[pol] if c.kind == "policy" and pol in pol_runs else evaluate(spec, res, pol, spec.conditions, spec.seeds, None, budget); retest[c.id] = metrics(spec, [r for v in rr.values() for r in v]); splits[c.id] = {"train": split_metrics(spec, rr)}
    pairs = propose_pairs(spec, cands, retest, len(cands) + 1) if baseline.pass_rate < 1.0 else []
    for c in pairs:
        res, pol = _apply(spec, c); rr = evaluate(spec, res, pol, spec.conditions, spec.seeds, None, budget); retest[c.id] = metrics(spec, [r for v in rr.values() for r in v]); splits[c.id] = {"train": split_metrics(spec, rr)}
    comps = propose_complements(spec, cands, retest, len(cands) + len(pairs) + 1, pairs, diagnoses) if baseline.pass_rate < 1.0 else []
    for c in comps:
        res, pol = _apply(spec, c); rr = evaluate(spec, res, pol, spec.conditions, spec.seeds, None, budget); retest[c.id] = metrics(spec, [r for v in rr.values() for r in v]); splits[c.id] = {"train": split_metrics(spec, rr)}
    joint, why_not = propose_joint(spec, comparison, cands, retest, len(cands) + len(pairs) + len(comps) + 1) if baseline.pass_rate < 1.0 else ([], None)
    if why_not and baseline.pass_rate < 1.0: pruned["joint charging order + equipment"] = why_not
    for c in joint:
        res, pol = _apply(spec, c); rr = evaluate(spec, res, pol, spec.conditions, spec.seeds, None, budget); retest[c.id] = metrics(spec, [r for v in rr.values() for r in v]); splits[c.id] = {"train": split_metrics(spec, rr)}
    cands = cands + pairs + comps + joint
    par = pareto(spec, retest, cands)
    stage("verify")
    front = sorted([p for p in par if not p.dominated and p.candidate_id != "baseline"], key=lambda p: (-p.pass_rate, p.capital_hypothetical))[:max_verify]
    chosen = [None] + [next(c for c in cands if c.id == p.candidate_id) for p in front]
    for kind in ("policy", "joint"):   # the sufficiency question needs the best tested charging order and the best joint change checked on new conditions, if they improved on training
        best = sorted((c for c in cands if c.kind == kind and retest[c.id].pass_rate > baseline.pass_rate + 1e-9), key=lambda c: (-retest[c.id].pass_rate, retest[c.id].worst_completion_delay_min, c.hypothetical_capital_delta, c.id))
        if best and best[0] not in chosen: chosen.append(best[0])
    held_splits = {}; val = verify(spec, chosen, ledger, budget, held_splits)
    for cid, sp in held_splits.items(): splits.setdefault(cid, {})["held_out"] = sp
    stage("explain"); parts = dict(baseline=baseline, diagnoses=diagnoses, validation=val); expl = explain(parts)
    secs[events[-1]["stage"]] = round(time.time() - t_stage, 4)
    return EvolutionReport(spec, baseline, by_cond, challenge, diagnoses, tuple(cands), pruned, retest, par, val, spec.assumptions, LIMITATIONS, REQUIRED_EXTERNAL_VERIFICATION, expl,
                           Reproducibility(SCHEMA_VERSION, spec.digest(), engine_digest(), platform.python_version(), spec.seeds, spec.heldout_seeds, budget.runs, round(time.time() - t0, 3), secs), bott, tuple(events), splits, comparison)
