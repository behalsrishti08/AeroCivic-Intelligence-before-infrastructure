"""AeroCivic Innovation Lab: independent charging/battery/grid simulation engine with pluggable, CAUSAL scheduling policies.

Written from the model description in the Round 2-5 scripts (time-stepped FCFS charging, 500 kW chargers, grid cap that drops during a disruption, a battery that
discharges only during the disruption), NOT copied from them. `tests/test_engine.py` checks it against the original scripts run by run.

SYNTHETIC research engine. Not a validated aviation, electrical or regulatory model. Standard library only. Deterministic: all randomness comes from seeded generators passed in.
Causality: a policy only sees the state at the current step (jobs present, remaining energy, current grid cap, battery state, whether a disruption is currently active and how long it
has lasted). It never sees future arrivals or the true disruption end. `OraclePolicy` is the one explicit exception (perfect-information upper bound) and is labelled as such.
"""
from __future__ import annotations
import math, random, time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

CHARGER_KW = 500.0
EPS = 1e-9


class EngineError(ValueError):
    pass


@dataclass(frozen=True)
class Design:
    chargers: int
    grid_mw: float
    battery_mwh: float
    discharge_mw: float
    pads: Optional[int] = None            # None = unlimited (the Round 1-5 assumption)

    def validate(self):
        if self.chargers < 0 or self.grid_mw < 0 or self.battery_mwh < 0 or self.discharge_mw < 0: raise EngineError("negative resource")
        if self.pads is not None and self.pads < 0: raise EngineError("negative pads")


@dataclass(frozen=True)
class Scenario:
    arrivals: Tuple[float, ...]            # minutes, any order
    energy_kwh: Tuple[float, ...]          # energy each aircraft needs
    dt_min: int = 5
    disruption_start: float = 30.0
    duration: float = 120.0
    remaining: float = 0.5                 # fraction of grid capacity left during the disruption
    lost_chargers: int = 0                 # chargers unavailable during the disruption
    efficiency: float = 1.0                # battery discharge efficiency (energy drawn from storage = delivered / efficiency)
    soc0: float = 1.0                      # initial state of charge fraction
    soc_min: float = 0.0                   # reserve fraction that must not be used
    horizon_min: float = 1440.0
    turnaround_min: float = 0.0            # pad occupied this long after charging ends (only matters when pads are limited)
    disruption_enabled: bool = True

    def validate(self):
        if len(self.arrivals) != len(self.energy_kwh): raise EngineError("arrivals and energy_kwh differ in length")
        if self.dt_min <= 0 or self.horizon_min <= 0: raise EngineError("bad time step or horizon")
        if not (0 < self.efficiency <= 1): raise EngineError("efficiency must be in (0,1]")
        if not (0 <= self.soc_min <= self.soc0 <= 1): raise EngineError("need 0 <= soc_min <= soc0 <= 1")
        if not (0 <= self.remaining <= 1): raise EngineError("remaining must be in [0,1]")
        if any(a < 0 for a in self.arrivals) or any(e <= 0 for e in self.energy_kwh): raise EngineError("arrival < 0 or energy <= 0")


@dataclass
class Job:
    idx: int
    arrival: float
    energy: float
    remaining: float
    deadline: float = math.inf
    first_service: Optional[float] = None
    finish: Optional[float] = None
    started: bool = False
    paused_steps: int = 0
    served_steps: int = 0
    pad_in: Optional[float] = None


@dataclass
class State:
    """What a policy may see. Nothing here reveals future arrivals or the true end of the disruption."""
    t: float
    dt: float
    jobs: List[Job]                        # present on a pad, charge not finished, in admission order (started first is the policy's choice)
    chargers_available: int
    cap_kw: float                          # grid power available now
    nominal_cap_kw: float
    disruption_active: bool
    disruption_elapsed: float              # minutes since the disruption began (0 when not active)
    battery_kwh: float                     # usable energy above the reserve
    battery_max_kw: float                  # most the battery can deliver this step (discharge limit and energy limit, 0 outside a disruption)
    efficiency: float
    oracle_disruption_remaining: Optional[float] = None   # filled ONLY for OraclePolicy


@dataclass
class RunResult:
    done: int
    n: int
    max_initial_wait: float
    mean_initial_wait: float
    finish: float
    max_delay: float                       # per-aircraft completion minus arrival minus ideal charge time (captures interruptions)
    interrupted_jobs: int
    paused_job_steps: int
    unmet_kwh: float
    delivered_kwh: float
    grid_kwh: float
    battery_kwh_used: float
    min_soc_kwh: float
    charger_utilization: float             # delivered / (available charger-minutes at full power) over the busy window
    deadline_misses: int                   # jobs with completion delay above the policy deadline slack
    policy_seconds: float
    steps: int
    conservation_error_kwh: float
    soc_violation: bool
    power_violation: bool

    def pass_original(self, wait_limit=45.0, finish_limit=240.0):
        """The Round 3-5 pass rule: everything completes, the INITIAL wait is within the limit, the last completion is within the limit."""
        return self.done == self.n and self.max_initial_wait <= wait_limit and self.finish <= finish_limit

    def pass_strict(self, delay_limit=45.0, wait_limit=45.0, finish_limit=240.0):
        """Original rule plus the per-aircraft completion delay, so a policy cannot pass by starting everyone and then pausing them."""
        return self.pass_original(wait_limit, finish_limit) and self.max_delay <= delay_limit


# ---------------------------------------------------------------- policies
class Policy:
    name = "base"
    def decide(self, s: State) -> Dict[int, float]:
        raise NotImplementedError


def _slots(s: State, batt_kw: float) -> int:
    return max(0, min(s.chargers_available, int((s.cap_kw + batt_kw + 1e-8) // CHARGER_KW)))


class FCFS(Policy):
    """Reproduces the Round 3-5 behaviour: started jobs keep priority in admission order, then waiting jobs in arrival order; full power; whole chargers only; battery used greedily."""
    name = "fcfs"
    def decide(self, s):
        order = sorted((j for j in s.jobs if j.started), key=lambda j: j.first_service) + sorted((j for j in s.jobs if not j.started), key=lambda j: (j.arrival, j.idx))
        k = _slots(s, s.battery_max_kw)
        return {j.idx: CHARGER_KW for j in order[:k]}


class LeastLaxity(Policy):
    """Serve the jobs with the least slack first (deadline minus now minus remaining charge time at full power). Full power, whole chargers."""
    name = "least_laxity"
    def decide(self, s):
        lax = lambda j: j.deadline - s.t - j.remaining / CHARGER_KW * 60.0
        order = sorted(s.jobs, key=lambda j: (lax(j), j.arrival, j.idx)); k = _slots(s, s.battery_max_kw)
        return {j.idx: CHARGER_KW for j in order[:k]}


class EarliestDeadline(Policy):
    name = "earliest_deadline"
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.deadline, j.arrival, j.idx)); k = _slots(s, s.battery_max_kw)
        return {j.idx: CHARGER_KW for j in order[:k]}


class JointLeastLaxityEDF(LeastLaxity):
    """Round 7 joint policy: least-laxity charging AND deadline-ordered pad admission (pad and charger decisions are coupled by the same deadline information)."""
    name = "joint_ll_edf"; admission = "edf"


class AdaptiveShare(Policy):
    """Adaptive power allocation: up to one aircraft per available charger (FCFS), all sharing the available power equally (each at most 500 kW). Starts more aircraft sooner, each charging slower."""
    name = "adaptive_share"
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.arrival, j.idx))[: s.chargers_available]
        if not order: return {}
        p = min(CHARGER_KW, (s.cap_kw + s.battery_max_kw) / len(order))
        return {j.idx: p for j in order} if p > EPS else {}


class PredictiveBattery(Policy):
    """Causal battery dispatch: the policy ASSUMES the disruption will last `assumed_duration_min` in total (a planning assumption, fixed in advance, never the true value) and releases
    stored energy no faster than it can sustain until that assumed end. Then FCFS on whatever power that gives."""
    def __init__(self, assumed_duration_min: float = 120.0, base: Optional[Policy] = None):
        self.assumed = assumed_duration_min; self.base = base or FCFS(); self.name = f"predictive_battery_{int(assumed_duration_min)}"
    def decide(self, s):
        if s.disruption_active:
            left_h = max(self.assumed - s.disruption_elapsed, s.dt) / 60.0
            allowed = min(s.battery_max_kw, s.battery_kwh * s.efficiency / left_h)
            s = State(**{**s.__dict__, "battery_max_kw": allowed})
        return self.base.decide(s)


class OraclePolicy(Policy):
    """PERFECT-INFORMATION UPPER BOUND ONLY. Knows the true remaining disruption time. Never a deployable policy."""
    def __init__(self, base: Optional[Policy] = None):
        self.base = base or FCFS(); self.name = "oracle_battery_upper_bound"; self.needs_oracle = True
    def decide(self, s):
        if s.disruption_active and s.oracle_disruption_remaining is not None:
            left_h = max(s.oracle_disruption_remaining, s.dt) / 60.0
            allowed = min(s.battery_max_kw, s.battery_kwh * s.efficiency / left_h)
            s = State(**{**s.__dict__, "battery_max_kw": allowed})
        return self.base.decide(s)


class EDFFractional(Policy):
    """Deadline-aware adaptive power allocation: aircraft in earliest-deadline order get up to 500 kW each, the last one gets the remainder (a fractional rate), up to the available
    chargers and power (grid plus whatever the battery can give). Battery use is greedy. Assumes each aircraft's energy need and deadline are known on arrival (a stated assumption)."""
    def __init__(self, rate_floor_kw: float = 0.0): self.floor = rate_floor_kw; self.name = "edf_fractional" + (f"_floor{int(rate_floor_kw)}" if rate_floor_kw else "")
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.deadline, j.arrival, j.idx))[: s.chargers_available]; left = s.cap_kw + s.battery_max_kw; out = {}
        for j in order:
            r = min(CHARGER_KW, left, j.remaining * 60.0 / s.dt)
            if r <= EPS or (self.floor and r < self.floor and r < j.remaining * 60.0 / s.dt - EPS): continue
            out[j.idx] = r; left -= r
        return out


class JustInTime(Policy):
    """Deadline-aware just-in-time charging. Every selected aircraft gets the minimum rate that still finishes by its deadline (never above 500 kW); the battery supplies only the part
    of that total the grid cannot; any spare GRID power then speeds aircraft up in earliest-deadline order. If the minimum rates cannot be met even with the battery, it falls back to
    earliest-deadline full-rate charging. Causal: uses only deadlines (arrival + ideal charge time + slack, known on arrival), remaining energy and the current grid/battery state."""
    def __init__(self, rate_floor_kw: float = 0.0): self.floor = rate_floor_kw; self.name = "just_in_time" + (f"_floor{int(rate_floor_kw)}" if rate_floor_kw else "")
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.deadline, j.arrival, j.idx))[: s.chargers_available]
        if not order: return {}
        cap_e = lambda j: j.remaining * 60.0 / s.dt                       # most this aircraft can usefully take this step (kW)
        need = {}
        for j in order:
            hrs = max(j.deadline - s.t, s.dt) / 60.0; r = min(CHARGER_KW, j.remaining / hrs, cap_e(j))
            if self.floor: r = min(max(r, self.floor), CHARGER_KW, cap_e(j))
            need[j.idx] = r
        total = sum(need.values())
        if total <= s.cap_kw + s.battery_max_kw + 1e-9:
            spare = max(0.0, s.cap_kw - total)
            for j in order:
                add = min(spare, CHARGER_KW - need[j.idx], cap_e(j) - need[j.idx])
                if add > EPS: need[j.idx] += add; spare -= add
            return {k: v for k, v in need.items() if v > EPS}
        left = s.cap_kw + s.battery_max_kw; out = {}
        for j in order:
            r = min(CHARGER_KW, left, cap_e(j))
            if r > EPS: out[j.idx] = r; left -= r
        return out


# ---------------------------------------------------------------- engine
def run(design: Design, sc: Scenario, policy: Optional[Policy] = None, deadline_slack_min: float = 45.0, audit: bool = True) -> RunResult:
    design.validate(); sc.validate(); policy = policy or FCFS(); dt = float(sc.dt_min); n = len(sc.arrivals)
    order = sorted(range(n), key=lambda i: (sc.arrivals[i], i))
    jobs = [Job(i, sc.arrivals[i], sc.energy_kwh[i], sc.energy_kwh[i], deadline=sc.arrivals[i] + sc.energy_kwh[i] / CHARGER_KW * 60.0 + deadline_slack_min) for i in order]
    pad_queue: List[Job] = []; on_pad: Dict[int, Job] = {}; pad_free_at: List[Tuple[float, int]] = []; present: List[Job] = []
    nominal = design.grid_mw * 1000.0; soc_cap = design.battery_mwh * 1000.0
    soc = soc_cap * sc.soc0; floor = soc_cap * sc.soc_min; min_soc = soc
    delivered = grid_kwh = batt_used = 0.0; ai = 0; done = 0; paused_steps = 0; t = 0.0; steps = 0; policy_s = 0.0; busy_cm = 0.0; avail_cm = 0.0
    soc_bad = pow_bad = False; needs_oracle = getattr(policy, "needs_oracle", False); end_disruption = sc.disruption_start + sc.duration
    pad_load = 0
    while t < sc.horizon_min - EPS:
        # 1. arrivals join the pad queue; pads are released after charge + turnaround
        while ai < n and jobs[ai].arrival <= t + EPS: pad_queue.append(jobs[ai]); ai += 1
        if getattr(policy, "admission", "fcfs") == "edf": pad_queue.sort(key=lambda j: (j.deadline, j.arrival, j.idx))     # Round 7 extension: causal (deadline is known on arrival); default stays first-come
        if design.pads is not None:
            for fa, idx in list(pad_free_at):
                if fa <= t + EPS: pad_free_at.remove((fa, idx)); pad_load -= 1
            while pad_queue and pad_load < design.pads: j = pad_queue.pop(0); j.pad_in = t; present.append(j); pad_load += 1
        else:
            while pad_queue: j = pad_queue.pop(0); j.pad_in = t; present.append(j)
        # 2. resources now
        disrupted = sc.disruption_enabled and sc.disruption_start <= t < end_disruption
        cap = nominal * (sc.remaining if disrupted else 1.0); lost = sc.lost_chargers if disrupted else 0
        k_avail = max(0, design.chargers - lost)
        usable = max(0.0, soc - floor)
        bmax = min(design.discharge_mw * 1000.0, usable * sc.efficiency * 60.0 / dt) if disrupted else 0.0
        st = State(t=t, dt=dt, jobs=present, chargers_available=k_avail, cap_kw=cap, nominal_cap_kw=nominal, disruption_active=disrupted, disruption_elapsed=(t - sc.disruption_start) if disrupted else 0.0,
                   battery_kwh=usable, battery_max_kw=bmax, efficiency=sc.efficiency, oracle_disruption_remaining=(end_disruption - t) if (needs_oracle and disrupted) else None)
        c0 = time.perf_counter(); alloc = policy.decide(st); policy_s += time.perf_counter() - c0
        # 3. validate the policy's request against the physical limits (a policy may not exceed them)
        if len(alloc) > k_avail: raise EngineError(f"{policy.name}: {len(alloc)} aircraft charging but only {k_avail} chargers available")
        total = 0.0; alloc = dict(alloc)
        for idx, kw in list(alloc.items()):
            j = next((x for x in present if x.idx == idx), None)
            if j is None: raise EngineError(f"{policy.name}: allocated power to aircraft {idx} that is not on a pad")
            if kw < -EPS or kw > CHARGER_KW + EPS: raise EngineError(f"{policy.name}: {kw} kW exceeds a charger")
            need_kw = j.remaining * 60.0 / dt                      # FIX (Round 7): a charger throttles in the last step so no more than the remaining energy is delivered or drawn
            if need_kw < kw - 1e-9: kw = alloc[idx] = max(0.0, need_kw)
            total += kw
        if total > cap + bmax + 1e-6: raise EngineError(f"{policy.name}: requests {total} kW but only {cap + bmax} kW is available")
        grid_p = min(total, cap); batt_p = total - grid_p
        h = dt / 60.0
        if batt_p > 0:
            draw = batt_p * h / sc.efficiency
            if soc - draw < floor - 1e-6: soc_bad = True
            soc -= draw; batt_used += batt_p * h
        min_soc = min(min_soc, soc); grid_kwh += grid_p * h; delivered += total * h
        if total > cap + bmax + 1e-6: pow_bad = True
        # 4. progress
        for j in list(present):
            kw = alloc.get(j.idx, 0.0)
            if kw > EPS:
                if not j.started: j.started = True; j.first_service = t
                j.remaining -= kw * h; j.served_steps += 1
                if j.remaining <= 1e-7:
                    j.remaining = 0.0; j.finish = t + dt; present.remove(j); done += 1
                    if design.pads is not None: pad_free_at.append((j.finish + sc.turnaround_min, j.idx))
            elif j.started: j.paused_steps += 1; paused_steps += 1
        avail_cm += k_avail * dt; busy_cm += total / CHARGER_KW * dt; steps += 1; t += dt
        if done == n: break
    started = [j for j in jobs if j.started]; waits = [j.first_service - j.arrival for j in started]
    finish = max((j.finish for j in jobs if j.finish is not None), default=sc.horizon_min) if done == n else sc.horizon_min
    delays = [j.finish - j.arrival - j.energy / CHARGER_KW * 60.0 for j in jobs if j.finish is not None]
    total_energy = sum(sc.energy_kwh); cons = abs((grid_kwh + batt_used) - delivered)
    if audit and done == n: cons = max(cons, abs(delivered - total_energy))
    return RunResult(done=done, n=n, max_initial_wait=max(waits, default=sc.horizon_min), mean_initial_wait=(sum(waits) / len(waits)) if waits else sc.horizon_min, finish=finish,
                     max_delay=max(delays, default=sc.horizon_min), interrupted_jobs=sum(1 for j in jobs if j.paused_steps > 0), paused_job_steps=paused_steps, unmet_kwh=max(0.0, total_energy - delivered),
                     delivered_kwh=delivered, grid_kwh=grid_kwh, battery_kwh_used=batt_used, min_soc_kwh=min_soc, charger_utilization=(busy_cm / avail_cm) if avail_cm > 0 else 0.0,
                     deadline_misses=sum(1 for j in jobs if j.finish is None or j.finish > j.deadline), policy_seconds=policy_s, steps=steps, conservation_error_kwh=cons, soc_violation=soc_bad, power_violation=pow_bad)


# ---------------------------------------------------------------- scenario generators (the Round 3-5 generator, plus clearly named extensions)
def round35_scenario(interval: float, remaining: float, duration: float, lost: int, seed: int, *, dt_min: int = 5, n_arrivals: int = 24, energy_kwh: float = 250.0, **extra) -> Scenario:
    """Same arrival rule as the original scripts: arrival_i = max(0, i*interval + choice([-5, 0, 5])) from random.Random(seed)."""
    r = random.Random(seed); arr = sorted(max(0, i * interval + r.choice([-5, 0, 5])) for i in range(n_arrivals))
    return Scenario(arrivals=tuple(float(a) for a in arr), energy_kwh=tuple([energy_kwh] * n_arrivals), dt_min=dt_min, disruption_start=extra.pop("disruption_start", 30.0), duration=float(duration), remaining=float(remaining),
                    lost_chargers=int(lost), **extra)


def varied_energy(sc: Scenario, seed: int, choices: Sequence[float] = (200.0, 250.0, 300.0)) -> Scenario:
    r = random.Random(10 ** 6 + seed); e = tuple(r.choice(choices) for _ in sc.arrivals)
    return Scenario(**{**sc.__dict__, "energy_kwh": e})
