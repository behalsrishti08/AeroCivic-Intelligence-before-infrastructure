"""Baseline versus proposed, for "what changes if we install 8 chargers?"-type questions (bug e5/e6/e8/e9).

Two deterministic parts, no model:
  1. energy arithmetic (lab/energy.py) for the current and the proposed equipment, same other inputs;
  2. when the simulation inputs are complete, the frozen Evolution Engine simulator run for BOTH configurations on the same
     training conditions and seeds (paired, run by run). Held-out conditions are never used here. Synthetic simulation only.
Missing simulation inputs are listed by name; nothing is guessed. Nothing is applied to the person's scenario.
"""
from __future__ import annotations
import math
from . import energy as EN
from .planner import proposed_count

CF_VERSION = "counterfactual-1"
_EN_ALLOWED = ("charger_kw", "reference_ancillary", "ev_l2_kw", "ev_dcfc_kw", "flights_per_day", "kwh_per_charge", "turnaround_min", "operating_hours", "bess", "bess_kw", "bess_kwh", "solar", "solar_kwp", "peak_sun_hours", "simultaneous")

_PLAN_KEYS = {"chargers", "charger_kw", "simultaneous", "reference_ancillary", "ev_l2_kw", "ev_dcfc_kw", "flights_per_day", "kwh_per_charge", "turnaround_min", "operating_hours", "solar_kwp", "peak_sun_hours", "bess_kw", "bess_kwh"}

def parse(question, assumptions):
    """Return {charging_units?: n, pads?: n} proposed by the question, or None when the question proposes no equipment change."""
    a = assumptions or {}; bc, bp = a.get("charging_units"), a.get("pads"); ch = {}
    n = proposed_count(question or "", "chargers", bc)
    if n is not None and n != bc: ch["charging_units"] = n
    n = proposed_count(question or "", "pads", bp)
    if n is not None and n != bp: ch["pads"] = n
    return ch or None

def _energy(cfg):
    r = EN.plan({k: v for k, v in cfg.items() if k in _PLAN_KEYS}); pk = r["peak"]
    return dict(chargers=cfg["chargers"], peak_kw=pk["total_peak_kw"], aircraft_charging_kw=pk["aircraft_charging_kw"], exceeds_fdot_1mw=bool(r["fdot_planning_baseline"]["exceeds"]),
                daily_energy=r.get("daily_energy"), charging_capacity=r.get("charging_capacity"), missing=r["missing"])

def _sim_body(assumptions, energy, stress):
    """The same body Investigate sends to the simulator, assembled from what the person entered."""
    if isinstance(stress, dict) and set(stress) <= {"assumptions", "energy", "stress"}:
        b = {k: dict(v) for k, v in stress.items() if isinstance(v, dict)}
    else:
        b = dict(energy={k: v for k, v in (energy or {}).items() if k in _EN_ALLOWED and v not in (None, 0, "", False)}, stress={})
    a = dict(b.get("assumptions") or {}); a.setdefault("pads", (assumptions or {}).get("pads", 1)); a.setdefault("charging_units", (assumptions or {}).get("charging_units", 2))
    b["assumptions"] = {k: a[k] for k in ("pads", "charging_units") if k in a}
    return b

def throughput_bounds(interp, pads=None, chargers=None, search_bounds=None):
    """Closed-form steady-state capacity of each resource, in aircraft per hour, from the simulator's own inputs. Ignores randomness, outages and storage;
    a resource whose capacity is below the arrival rate cannot keep up on a normal day whatever the policy. Calculated, not simulated."""
    pads = interp["landing_pads"] if pads is None else pads; chargers = interp["chargers"] if chargers is None else chargers
    kwh, kw, turn, grid = interp["energy_per_charge_kwh"], interp["charger_kw"], interp["turnaround_min"], interp["assumed_grid_mw"]
    iv = (interp.get("arrival_interval_min") or {}).get("value") or 6.0; charge_min = kwh / kw * 60.0
    caps = dict(pads=round(pads * 60.0 / (charge_min + turn), 2), chargers=round(chargers * 60.0 / charge_min, 2), grid=round(grid * 1000.0 / kwh, 2))
    binding = min(caps, key=caps.get); demand = round(60.0 / iv, 2); need_rate = 60.0 / iv
    need = dict(pads=math.ceil(need_rate * (charge_min + turn) / 60.0 - 1e-9), chargers=math.ceil(need_rate * charge_min / 60.0 - 1e-9), grid_mw=round(need_rate * kwh / 1000.0, 2))
    out = dict(demand_per_hour=demand, capacity_per_hour=caps, binding=binding, keeps_up=caps[binding] >= demand, charge_min=round(charge_min, 1), pad_occupancy_min=round(charge_min + turn, 1),
               arrival_interval_min=iv, needed_for_demand=need, min_interval_with_current_min=round(60.0 / caps[binding], 1) if caps[binding] > 0 else None,
               basis="calculated: pads × 60 / (charge + turnaround); chargers × 60 / charge time; grid kW / kWh per aircraft. A necessary condition, not a guarantee: it ignores randomness, outages and storage.")
    if search_bounds:
        out["search_limits"] = {k: search_bounds[k][1] for k in ("pads", "chargers", "grid_mw") if k in search_bounds}
        out["beyond_search"] = [k for k, lim in (("pads", "pads"), ("chargers", "chargers"), ("grid_mw", "grid_mw")) if lim in out["search_limits"] and need[k] > out["search_limits"][lim] + 1e-9]
    return out

def _peak_draw(spec, body_a, body_b):
    """Actual simulated peak aircraft charging power, from one reference replay per configuration: the heaviest normal day (no outage), first training seed.
    Distinct from installed capacity (chargers x rating) and from the hypothetical load if every charger ran at once: pads and grid limit what is really drawn."""
    from .evo import playback as P
    try:
        key = min((c for c in spec.conditions if c.remaining == 1.0 and c.lost_chargers == 0), key=lambda c: c.interval_min).key(); out = dict(condition=key, seed=spec.seeds[0])
        for name, b in (("current", body_a), ("proposed", body_b)):
            d = P.replay(dict(b, condition=key, seed=spec.seeds[0])); fr = d["frames"]
            out[name] = dict(peak_kw=round(max((sum(f["charging"].values()) for f in fr), default=0.0), 1), max_charging_at_once=max((len(f["charging"]) for f in fr), default=0), completed=d["summary"]["completed"], of=d["summary"]["of"])
        out["label"] = "one reference run: heaviest normal day, no outage, seed %d" % spec.seeds[0]; return out
    except Exception as e:      # the comparison above stands without it
        return dict(status="unavailable", message=str(e)[:160])

def simulate(body, changes, budget):
    """Paired simulation of the current and proposed equipment. Returns status ok | needs_input | not_comparable."""
    from .evo import adapter as AD, loop as L
    try: sa, ia = AD.build_spec(body)
    except AD.InputError as e:
        return dict(status="needs_input", missing=list(e.missing), message=str(e)) if e.missing else dict(status="invalid_input", message=str(e))
    pb = dict(body); pb["assumptions"] = dict(body["assumptions"], **changes)
    try: sb, _ = AD.build_spec(pb)
    except AD.InputError as e: return dict(status="invalid_input", message="proposed configuration: " + str(e))
    if [c.key() for c in sa.conditions] != [c.key() for c in sb.conditions] or sa.seeds != sb.seeds:
        return dict(status="not_comparable", message="the proposed equipment changes the set of test conditions (charger-loss cases), so a run-by-run comparison would not be like for like")
    ra = L.evaluate(sa, sa.baseline, sa.baseline_policy, sa.conditions, sa.seeds, None, budget)
    rb = L.evaluate(sb, sb.baseline, sb.baseline_policy, sb.conditions, sb.seeds, None, budget)
    pair = dict(both=0, only_proposed=0, only_current=0, neither=0)
    for k in ra:
        for x, y in zip(ra[k], rb[k]):
            px, py = L.passes(sa.objective, x), L.passes(sb.objective, y)
            pair["both" if px and py else "only_proposed" if py else "only_current" if px else "neither"] += 1
    def view(spec, runs):
        m = L.metrics(spec, [r for v in runs.values() for r in v]); sp = L.split_metrics(spec, runs)
        return dict(passed=m.passed, runs=m.runs, worst_delay_min=m.worst_completion_delay_min, worst_initial_wait_min=m.worst_initial_wait_min, max_unmet_kwh=m.max_unmet_kwh,
                    normal_day=sp.get("normal"), with_outage=sp.get("disrupted"))
    peak = _peak_draw(sa, body, pb)
    return dict(status="ok", current=view(sa, ra), proposed=view(sb, rb), paired=pair, peak_draw=peak, rule=dict(max_delay_min=sa.objective.max_completion_delay_min, max_finish_min=sa.objective.max_finish_min),
                spec_digest_current=sa.digest(), spec_digest_proposed=sb.digest(), basis="training conditions and seeds only (held-out never used); same seeds for both configurations; synthetic design-day model",
                grid_mw=sa.baseline.grid_mw, pads=[sa.baseline.pads, sb.baseline.pads], chargers=[sa.baseline.chargers, sb.baseline.chargers],
                bounds=dict(current=throughput_bounds(ia), proposed=throughput_bounds(ia, sb.baseline.pads, sb.baseline.chargers)))

def build(question, assumptions, energy=None, stress=None, budget=None):
    changes = parse(question, assumptions)
    if not changes: return None
    a = assumptions or {}; out = dict(kind="counterfactual", version=CF_VERSION, applied=False, current=dict(pads=a.get("pads"), charging_units=a.get("charging_units")),
                                      proposed=dict(dict(pads=a.get("pads"), charging_units=a.get("charging_units")), **changes), changes=changes)
    ecfg = {k: v for k, v in (energy or {}).items() if k in _EN_ALLOWED and v not in (None, "")}
    bc = a.get("charging_units") if isinstance(a.get("charging_units"), int) else (energy or {}).get("chargers", 2)
    try:
        out["energy"] = dict(current=_energy(dict(ecfg, chargers=int(bc))), proposed=_energy(dict(ecfg, chargers=int(out["proposed"]["charging_units"] or bc))))
        e0, e1 = out["energy"]["current"], out["energy"]["proposed"]; out["energy"]["delta_peak_kw"] = round(e1["peak_kw"] - e0["peak_kw"], 3)
    except (ValueError, TypeError, KeyError) as e: out["energy"] = dict(status="error", message=str(e))
    out["simulation"] = simulate(_sim_body(a, energy, stress), changes, budget) if budget is not None else dict(status="not_run", message="simulation is switched off on this server")
    return out
