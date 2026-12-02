"""Evolution Engine typed data contracts (SYNTHETIC research; no regulatory, safety, cost or engineering authority).

Every contract is a frozen dataclass with validate(), to_dict() and from_dict() so a whole investigation round-trips through JSON and can be hashed. Nothing here calls a model.
`REGISTRY` lists the ONLY design variables and mechanisms the engine may change; a candidate outside it is rejected by validate().
"""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass, field, asdict, fields
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_VERSION = "evolution-1"
HYPOTHETICAL_UNITS = "hypothetical-cost-units (NOT currency; coefficients are placeholders, not real prices)"

class ContractError(ValueError):
    pass

# ---- registry of what the engine is allowed to touch
REGISTRY = {
    "design_variables": {            # name: (min, max, step)
        "chargers": (1, 40, 1), "grid_mw": (0.5, 20.0, 0.5), "battery_mwh": (0.0, 8.0, 0.5), "discharge_mw": (0.0, 6.0, 0.5), "pads": (1, 60, 1)},
    "causal_policies": ("fcfs", "least_laxity", "earliest_deadline", "adaptive_share", "edf_fractional", "just_in_time"),
    "bound_only_policies": ("oracle_battery_upper_bound",),      # perfect information: may be REPORTED, never proposed as a candidate
    "metrics": ("pass_rate", "worst_completion_delay_min", "worst_initial_wait_min", "max_unmet_kwh", "interrupted_runs", "deadline_misses_mean", "cost_hypothetical"),
    "diagnosis_kinds": ("energy_infeasible_in_window", "incomplete_energy", "pad_bound", "policy_limited", "resource_limited", "passes"),
}
REQUIRED_EXTERNAL_VERIFICATION = (
    "Aircraft charging profile, charger power and connector standard from the actual operator/OEM.",
    "Utility interconnection capacity, demand charges and outage statistics from the serving utility.",
    "Battery storage power/energy rating, efficiency, degradation and safety approval from the manufacturer and the authority having jurisdiction.",
    "Arrival demand and turnaround times from operator data.",
    "Local zoning, FAA and Florida/FDOT requirements: this tool makes no compliance determination.",
)

def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()

class _Base:
    def to_dict(self) -> dict: return asdict(self)
    def digest(self) -> str: return _sha(self.to_dict())

@dataclass(frozen=True)
class ResourceSpec(_Base):
    chargers: int
    grid_mw: float
    battery_mwh: float
    discharge_mw: float
    pads: Optional[int] = None            # None = unlimited
    def validate(self):
        for k, (lo, hi, _) in REGISTRY["design_variables"].items():
            v = getattr(self, k)
            if v is None and k == "pads": continue
            if v is None or not (lo <= v <= hi): raise ContractError(f"{k}={v} outside registry range [{lo}, {hi}]")
        return self
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class Condition(_Base):
    interval_min: float; remaining: float; duration_min: float; lost_chargers: int
    def validate(self):
        if self.interval_min <= 0 or not (0 <= self.remaining <= 1) or self.duration_min <= 0 or self.lost_chargers < 0: raise ContractError(f"bad condition {self}")
        return self
    def key(self): return f"i{self.interval_min:g}|r{self.remaining:g}|d{self.duration_min:g}|l{self.lost_chargers}"
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class Objective(_Base):
    """The acceptance rule. All thresholds are part of the record: a result is only meaningful with the rule that produced it."""
    name: str = "strict"
    max_initial_wait_min: float = 45.0
    max_completion_delay_min: Optional[float] = 45.0     # None = original initial-wait-only rule (kept for comparison)
    max_finish_min: float = 240.0
    require_all_complete: bool = True
    def validate(self):
        if self.max_initial_wait_min < 0 or self.max_finish_min <= 0: raise ContractError("bad objective")
        return self
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class CostModel(_Base):
    """Transparent, parameterised, HYPOTHETICAL. Coefficients are placeholders so alternatives can be compared on one axis; they are not prices."""
    per_charger: float = 1.0
    per_grid_mw: float = 10.0
    per_battery_mwh: float = 6.0
    per_discharge_mw: float = 2.0
    per_pad: float = 0.5
    units: str = HYPOTHETICAL_UNITS
    def validate(self):
        if any(getattr(self, f.name) < 0 for f in fields(self) if f.name != "units"): raise ContractError("negative coefficient")
        return self
    def capital(self, r: ResourceSpec) -> float:
        return self.per_charger * r.chargers + self.per_grid_mw * r.grid_mw + self.per_battery_mwh * r.battery_mwh + self.per_discharge_mw * r.discharge_mw + self.per_pad * (r.pads or 0)
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class ScenarioSpec(_Base):
    """The shared scenario: objectives, constraints, physical resources, policy, conditions, seeds, assumptions."""
    name: str
    baseline: ResourceSpec
    baseline_policy: str
    objective: Objective
    conditions: Tuple[Condition, ...]
    seeds: Tuple[int, ...]
    heldout_conditions: Tuple[Condition, ...]          # genuinely different conditions, not just new seeds
    heldout_seeds: Tuple[int, ...]
    stress: Tuple[str, ...] = ()                         # names of pre-declared challenge perturbations (see loop.STRESSORS)
    bounds: Dict[str, Tuple[float, float]] = field(default_factory=dict)   # optional per-variable limits the candidate search must respect
    cost_model: CostModel = CostModel()
    turnaround_min: float = 0.0
    assumptions: Tuple[str, ...] = ("Synthetic scenario generator; one aircraft class (250 kWh, 500 kW); one disruption per scenario.",)
    def validate(self):
        self.baseline.validate(); self.objective.validate(); self.cost_model.validate()
        if self.baseline_policy not in REGISTRY["causal_policies"]: raise ContractError(f"baseline policy {self.baseline_policy!r} is not a registered causal policy")
        if not self.conditions or not self.seeds: raise ContractError("need conditions and seeds")
        for c in self.conditions + self.heldout_conditions: c.validate()
        if set(c.key() for c in self.conditions) & set(c.key() for c in self.heldout_conditions): raise ContractError("held-out conditions overlap training conditions")
        if set(self.seeds) & set(self.heldout_seeds): raise ContractError("held-out seeds overlap training seeds")
        if not self.heldout_conditions or not self.heldout_seeds: raise ContractError("a held-out set is required")
        for k in self.bounds:
            if k not in REGISTRY["design_variables"]: raise ContractError(f"unknown bound variable {k}")
        return self
    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        d["baseline"] = ResourceSpec.from_dict(d["baseline"]); d["objective"] = Objective.from_dict(d["objective"]); d["cost_model"] = CostModel.from_dict(d["cost_model"])
        d["conditions"] = tuple(Condition.from_dict(c) for c in d["conditions"]); d["heldout_conditions"] = tuple(Condition.from_dict(c) for c in d["heldout_conditions"])
        d["seeds"] = tuple(d["seeds"]); d["heldout_seeds"] = tuple(d["heldout_seeds"]); d["stress"] = tuple(d.get("stress", ())); d["assumptions"] = tuple(d["assumptions"])
        d["bounds"] = {k: tuple(v) for k, v in d.get("bounds", {}).items()}
        return cls(**d)

@dataclass(frozen=True)
class MetricSet(_Base):
    runs: int; passed: int; pass_rate: float
    worst_completion_delay_min: float; worst_initial_wait_min: float; max_unmet_kwh: float
    interrupted_runs: int; max_interrupted_aircraft: int; deadline_misses_mean: float; worst_finish_min: float
    pass_rate_initial_wait_only: float                   # the ORIGINAL metric, preserved for comparison
    conservation_max_err_kwh: float; soc_violations: int; power_violations: int
    def validate(self):
        if not (0 <= self.pass_rate <= 1) or self.passed > self.runs: raise ContractError("bad metric set")
        return self

@dataclass(frozen=True)
class EvidenceRef(_Base):
    """Points at one computed number. `source` names the computation; `value` is what it returned. A test recomputes every ref."""
    source: str            # e.g. "baseline.metrics", "bound.closed_form", "probe.policy:least_laxity", "retest.metrics"
    condition: str
    metric: str
    value: Any
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class FailureDiagnosis(_Base):
    id: str
    condition: str
    kind: str
    binding_constraint: str
    mechanism: str                       # human-readable, but only restates what the evidence shows
    proven_infeasible: bool
    evidence: Tuple[EvidenceRef, ...]
    def validate(self):
        if self.kind not in REGISTRY["diagnosis_kinds"]: raise ContractError(f"unknown diagnosis kind {self.kind}")
        if self.kind != "passes" and not self.evidence: raise ContractError("a diagnosis without evidence is not allowed")
        if self.proven_infeasible and self.kind != "energy_infeasible_in_window": raise ContractError("only the energy bound may claim infeasibility")
        return self
    @classmethod
    def from_dict(cls, d):
        d = dict(d); d["evidence"] = tuple(EvidenceRef.from_dict(e) for e in d["evidence"]); return cls(**d)

@dataclass(frozen=True)
class CandidateModification(_Base):
    id: str
    kind: str                            # "policy" | "resource"
    changes: Dict[str, Any]              # variable -> new value (resource) or {"policy": name}
    from_diagnoses: Tuple[str, ...]
    rationale: str
    hypothetical_capital_delta: float
    def validate(self, scenario: Optional[ScenarioSpec] = None):
        if self.kind == "policy":
            if set(self.changes) != {"policy"} or self.changes["policy"] not in REGISTRY["causal_policies"]: raise ContractError("policy candidate must name a registered CAUSAL policy (the oracle is a bound, not a candidate)")
        elif self.kind == "resource":
            for k, v in self.changes.items():
                if k not in REGISTRY["design_variables"]: raise ContractError(f"{k} is not a permitted design variable")
                lo, hi, _ = REGISTRY["design_variables"][k]
                if not (lo <= v <= hi): raise ContractError(f"{k}={v} outside registry range")
                if scenario and k in scenario.bounds and not (scenario.bounds[k][0] <= v <= scenario.bounds[k][1]): raise ContractError(f"{k}={v} outside scenario bounds")
        else: raise ContractError("kind must be policy or resource")
        if not self.from_diagnoses: raise ContractError("a candidate must trace to at least one diagnosis")
        return self
    @classmethod
    def from_dict(cls, d):
        d = dict(d); d["from_diagnoses"] = tuple(d["from_diagnoses"]); return cls(**d)

@dataclass(frozen=True)
class ParetoPoint(_Base):
    candidate_id: str; pass_rate: float; capital_hypothetical: float; worst_completion_delay_min: float; dominated: bool
    @classmethod
    def from_dict(cls, d): return cls(**d)

@dataclass(frozen=True)
class ValidationResult(_Base):
    candidate_id: str; metrics: MetricSet; conditions: int; seeds: int; run_once_token: str
    @classmethod
    def from_dict(cls, d):
        d = dict(d); d["metrics"] = MetricSet(**d["metrics"]); return cls(**d)

@dataclass(frozen=True)
class Reproducibility(_Base):
    schema_version: str; spec_digest: str; engine_digest: str; python: str; seeds: Tuple[int, ...]; heldout_seeds: Tuple[int, ...]; total_runs: int
    wall_seconds: float                 # excluded from the result digest (varies run to run)
    @classmethod
    def from_dict(cls, d):
        d = dict(d); d["seeds"] = tuple(d["seeds"]); d["heldout_seeds"] = tuple(d["heldout_seeds"]); return cls(**d)

@dataclass(frozen=True)
class EvolutionReport(_Base):
    scenario: ScenarioSpec
    baseline: MetricSet
    baseline_by_condition: Dict[str, MetricSet]
    challenge: Dict[str, MetricSet]                      # stressor name -> metrics of the baseline under it
    diagnoses: Tuple[FailureDiagnosis, ...]
    candidates: Tuple[CandidateModification, ...]
    pruned_candidates: Dict[str, str]                    # candidate description -> reason it was not simulated
    retest: Dict[str, MetricSet]                         # candidate id -> metrics on the training conditions
    pareto: Tuple[ParetoPoint, ...]
    validation: Tuple[ValidationResult, ...]
    assumptions: Tuple[str, ...]
    limitations: Tuple[str, ...]
    external_verification_required: Tuple[str, ...]
    explanation: str
    reproducibility: Reproducibility
    def result_digest(self) -> str:
        d = self.to_dict(); d["reproducibility"] = dict(d["reproducibility"]); d["reproducibility"].pop("wall_seconds", None); return _sha(d)
