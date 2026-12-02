"""Shared scenario -> Evolution Engine ScenarioSpec. Strict validation: unknown keys, out-of-range or missing inputs are rejected, never guessed.
The shared scenario (assumptions.pads / charging_units, energy.charger_kw / bess_kw / bess_kwh / kwh_per_charge / flights_per_day / operating_hours / turnaround_min) is reused; what the energy sketch cannot
know (the grid capacity you assume, how close together aircraft arrive, the delay you will accept) is asked for explicitly in `stress`."""
from __future__ import annotations
import math
from .contracts import *

class InputError(ValueError):
    def __init__(self, msg, missing=None): super().__init__(msg); self.missing = list(missing or [])

ASSUME_KEYS = {"aircraft_class", "pads", "charging_units", "terminal"}
ENERGY_KEYS = {"charger_kw", "reference_ancillary", "ev_l2_kw", "ev_dcfc_kw", "solar", "solar_kwp", "peak_sun_hours", "bess", "bess_kw", "bess_kwh", "flights_per_day", "kwh_per_charge", "turnaround_min", "operating_hours", "efficiency", "simultaneous", "aircraft", "terminal"}
SHARED_MAX = {"pads": 4, "chargers": 8}   # what the shared scenario (conceptual layout, lab/infra.py ASSUME) can represent: an alternative must be applicable to it (tests/test_adapt.py checks)
STRESS_KEYS = {"protocol", "grid_mw", "arrival_interval_min", "max_delay_min", "policy", "demand_mix"}

def _num(d, k, lo, hi, what, required=False, default=None):
    v = d.get(k)
    if v is None or v == "" or (isinstance(v, (int, float)) and v == 0 and required):
        if required: raise InputError(f"{what} is needed", [k])
        return default
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise InputError(f"{what} must be a number")
    if not (lo <= v <= hi): raise InputError(f"{what} must be between {lo:g} and {hi:g}")
    return float(v)

def build_spec(payload: dict) -> Tuple[ScenarioSpec, dict]:
    """Return (spec, interpretation). The interpretation lists every value used and where it came from, so the UI and the passport can show it."""
    if not isinstance(payload, dict): raise InputError("body must be an object")
    extra = set(payload) - {"assumptions", "energy", "stress"}
    if extra: raise InputError("unknown field: " + ", ".join(sorted(extra)))
    a = payload.get("assumptions") or {}; en = payload.get("energy") or {}; st = payload.get("stress") or {}
    for name, d, allowed in (("assumptions", a, ASSUME_KEYS), ("energy", en, ENERGY_KEYS), ("stress", st, STRESS_KEYS)):
        if not isinstance(d, dict): raise InputError(f"{name} must be an object")
        bad = set(d) - allowed
        if bad: raise InputError(f"unknown {name} input: " + ", ".join(sorted(bad)))
    pads = int(_num(a, "pads", 1, 24, "landing pads", default=1)); chargers = int(_num(a, "charging_units", 1, 24, "chargers", default=2))
    charger_kw = _num(en, "charger_kw", 50, 1500, "charger rating (kW)", default=350.0)
    kwh = _num(en, "kwh_per_charge", 10, 2000, "energy per aircraft charge (kWh)", required=True)
    grid = _num(st, "grid_mw", 0.1, 50, "assumed available grid capacity (MW)", required=True)
    bess_kw = _num(en, "bess_kw", 0, 20000, "storage power (kW)", default=0.0) or 0.0; bess_kwh = _num(en, "bess_kwh", 0, 40000, "storage energy (kWh)", default=0.0) or 0.0
    if (bess_kw > 0) != (bess_kwh > 0): raise InputError("storage needs both power (kW) and energy (kWh), or neither")
    turn = _num(en, "turnaround_min", 0, 60, "turnaround (min)", default=10.0) or 10.0
    delay = _num(st, "max_delay_min", 10, 120, "acceptable delay (min)", default=45.0)
    proto = st.get("protocol") or "v1"
    if proto not in ("v1", "v2"): raise InputError("protocol must be v1 or v2")
    policy = st.get("policy", "fcfs")
    if policy not in REGISTRY["causal_policies"]: raise InputError("policy must be one of: " + ", ".join(REGISTRY["causal_policies"]))
    mix = st.get("demand_mix") or "uniform"
    if mix not in REGISTRY["demand_mixes"]: raise InputError("demand_mix must be one of: " + ", ".join(REGISTRY["demand_mixes"]))
    fl, hrs = en.get("flights_per_day"), en.get("operating_hours"); src = "default"
    if st.get("arrival_interval_min") not in (None, ""): interval = _num(st, "arrival_interval_min", 2, 20, "arrival interval (min)"); src = "you gave it"
    elif fl and hrs and fl > 0 and hrs > 0: interval = max(2.0, min(20.0, round(hrs * 60.0 / fl, 1))); src = "from flights per day and operating hours"
    else: interval = 6.0
    interval = round(interval, 2)
    base = ResourceSpec(chargers, round(grid, 4), round(bess_kwh / 1000.0, 4), round(bess_kw / 1000.0, 4), pads).validate()
    iv = lambda x: round(interval * x, 2); lost_max = max(0, chargers - 1)
    outage = {Condition(iv(m), r, d, min(l, lost_max)).validate() for m in (1.0, 0.75) for r in (0.5, 0.25) for d in (60.0, 120.0) for l in (0, 1)}
    normal = {Condition(iv(m), 1.0, 60.0, 0).validate() for m in (1.0, 0.75)}                      # normal-day demand, no outage: separates 'cannot keep up on a normal day' from 'cannot ride out an outage'
    conds = tuple(sorted(outage | normal, key=lambda c: c.key()))
    held = tuple(sorted({Condition(iv(m), r, 90.0, min(l, lost_max)).validate() for m, r, l in ((0.6, 0.4, 0), (1.3, 0.15, 0), (1.0, 0.4, 1), (0.75, 0.15, 2))}, key=lambda c: c.key()))
    charge_min = kwh / charger_kw * 60.0; finish = float(math.ceil((23 * interval + 10 + charge_min + delay + 30) / 5.0) * 5)
    stress = tuple(s for s in ("soc50", "eff90", "reserve20", "lost3_more", "surge", "severe_grid") if bess_kwh > 0 or s in ("lost3_more", "surge", "severe_grid"))
    bounds = {"pads": (1, max(pads, min(SHARED_MAX["pads"], 60, max(pads * 2, pads + 4)))), "chargers": (1, max(chargers, min(SHARED_MAX["chargers"], 40, max(chargers * 2, chargers + 2)))), "grid_mw": (0.1, min(50.0, max(grid * 2, grid + 2))),
              "battery_mwh": (0.0, min(40.0, max(bess_kwh / 1000.0 * 2, kwh * 24 / 1000.0 * 0.5))), "discharge_mw": (0.0, min(20.0, max(bess_kw / 1000.0 * 2, chargers * charger_kw / 1000.0 * 0.5)))}
    spec = ScenarioSpec("shared-scenario", base, policy, Objective(max_initial_wait_min=delay, max_completion_delay_min=delay, max_finish_min=finish), conds, tuple(range(5)), held, tuple(range(100, 105)),
                        stress=stress, bounds=bounds, protocol=proto, turnaround_min=turn, charger_kw=charger_kw, energy_kwh=kwh, aircraft=24, demand_mix=mix,
                        assumptions=("Design-day model: a wave of 24 aircraft arrives at a steady interval with small timing variation; one grid outage per scenario.", f"Grid capacity {grid:g} MW is YOUR assumption; only the serving utility can state available capacity.")
                        + ((f"Mixed fleet: each aircraft needs {0.8 * kwh:g}, {kwh:g} or {1.2 * kwh:g} kWh (drawn per aircraft, seeded per run). Every aircraft still gets the same delay allowance; per-aircraft deadlines are not modelled.",) if mix == "mixed" else ())).validate()
    interp = dict(landing_pads=pads, chargers=chargers, charger_kw=charger_kw, energy_per_charge_kwh=kwh, assumed_grid_mw=grid, storage_kwh=bess_kwh, storage_kw=bess_kw, turnaround_min=turn, acceptable_delay_min=delay,
                  arrival_interval_min=dict(value=interval, source=src), policy=policy, demand_mix=mix, aircraft_in_wave=24, finish_limit_min=finish, protocol=proto)
    return spec, interp

def scenario_changes(candidate: dict) -> dict:
    """Map a candidate's changes back onto the shared scenario fields, so applying an alternative updates exactly the inputs that produced it. Returns {assumptions:{}, energy:{}, stress:{}}."""
    out = dict(assumptions={}, energy={}, stress={}); ch = candidate.get("changes") or {}
    if "pads" in ch: out["assumptions"]["pads"] = int(ch["pads"])
    if "chargers" in ch: out["assumptions"]["charging_units"] = int(ch["chargers"])
    if "grid_mw" in ch: out["stress"]["grid_mw"] = float(ch["grid_mw"])
    if "battery_mwh" in ch: out["energy"]["bess_kwh"] = round(float(ch["battery_mwh"]) * 1000.0, 3)
    if "discharge_mw" in ch: out["energy"]["bess_kw"] = round(float(ch["discharge_mw"]) * 1000.0, 3)
    if "policy" in ch: out["stress"]["policy"] = ch["policy"]
    return out
