"""Operational replay of ONE simulated run (Evolution Engine), driven by what the engine itself decided at every step.
The validated engine (sim.py) is NOT modified: a recording wrapper sees exactly the State the policy sees and the allocation it returns; frames and events are derived from that record with the engine's own arithmetic,
then converted from the engine's 500 kW units to the user's units by the same exact linear scaling the engine uses. Nothing is animated or invented.
The replay is reconciled against the run's own summary (RunResult); any mismatch is reported, never hidden. Synthetic simulation: it shows what the MODEL did, not measured operations."""
from __future__ import annotations
import dataclasses
from . import sim as E, loop as L, adapter as AD, view as V
from .contracts import ResourceSpec

TOL = 1e-6
LIMIT_TEXT = {"pads": "Aircraft waiting for a landing pad", "chargers": "Every available charger busy while aircraft wait", "power": "Chargers free but available power (grid plus storage) cannot supply another aircraft at full rate"}
CHANGE_KEYS = {"pads", "chargers", "grid_mw", "battery_mwh", "discharge_mw", "policy"}

class Recorder(E.Policy):
    """Delegates every decision to the real policy and records the State it saw and the allocation it returned. Changes nothing the engine computes."""
    def __init__(self, inner): self.inner = inner; self.name = inner.name; self.rows = []
    def __getattr__(self, k): return getattr(self.inner, k)          # needs_oracle, admission, ... come from the real policy
    def decide(self, s):
        a = self.inner.decide(s)
        self.rows.append(dict(t=s.t, dis=s.disruption_active, cap=s.cap_kw, k=s.chargers_available, soc=s.battery_kwh, jobs={j.idx: j.remaining for j in s.jobs}, alloc=dict(a)))
        return a

def derive(rows, sc, pads, dt):
    """Frames and events from the recorded decisions, using the engine's own rules (a charger throttles in its last step; grid is used first, storage covers the rest)."""
    h = dt / 60.0; n = len(sc.arrivals); frames = []; ev = []; seen = set(); started = set(); served_prev = set(); fin_at = {}; was_dis = False; E_ = E.EPS
    for a in sorted(range(n), key=lambda i: (sc.arrivals[i], i)): ev.append(dict(t=sc.arrivals[a], kind="arrive", ac=a, arrival=sc.arrivals[a]))
    for r in rows:
        t = r["t"]; eff = {}
        for i, kw in r["alloc"].items():
            if i in r["jobs"]: eff[i] = min(kw, max(0.0, r["jobs"][i] * 60.0 / dt))
        eff = {i: kw for i, kw in eff.items() if kw > E_}; total = sum(eff.values()); grid = min(total, r["cap"]); batt = total - grid
        if r["dis"] != was_dis: ev.append(dict(t=t, kind="disruption_start" if r["dis"] else "disruption_end")); was_dis = r["dis"]
        for i in r["jobs"]:
            if i not in seen: seen.add(i); ev.append(dict(t=t, kind="pad_in", ac=i))
        for i in eff:
            if i not in started: started.add(i); ev.append(dict(t=t, kind="start", ac=i))
            elif i not in served_prev: ev.append(dict(t=t, kind="resume", ac=i))
        for i in r["jobs"]:
            if i in started and i in served_prev and i not in eff: ev.append(dict(t=t, kind="pause", ac=i))
        for i, kw in eff.items():
            if r["jobs"][i] - kw * h <= 1e-7: fin_at[i] = t + dt; ev.append(dict(t=t + dt, kind="finish", ac=i))
        queue = [i for i in sorted(range(n), key=lambda i: (sc.arrivals[i], i)) if sc.arrivals[i] <= t + E_ and i not in seen]
        busy = len(r["jobs"]) + (sum(1 for i, f in fin_at.items() if f + sc.turnaround_min > t + E_ and f <= t + E_) if pads is not None else 0)
        frames.append(dict(t=t, disrupted=r["dis"], cap_kw=r["cap"], chargers_available=r["k"], grid_kw=grid, batt_kw=batt, soc_kwh=r["soc"], queue=queue, on_pad=[i for i in r["jobs"] if i not in eff], charging={str(i): round(kw, 4) for i, kw in eff.items()},
                           done=sum(1 for f in fin_at.values() if f <= t + dt + E_), pads_used=busy))
        served_prev = set(eff)
    return dict(frames=frames, events=ev)

def _find_condition(spec, key):
    for c in tuple(spec.conditions) + tuple(spec.heldout_conditions):
        if c.key() == key: return c
    raise AD.InputError("condition is not one of the tested conditions: " + str(key))

def replay(body: dict) -> dict:
    if not isinstance(body, dict): raise AD.InputError("body must be an object")
    extra = set(body) - {"assumptions", "energy", "stress", "condition", "seed", "changes", "stressor"}
    if extra: raise AD.InputError("unknown field: " + ", ".join(sorted(extra)))
    spec, interp = AD.build_spec({k: body.get(k) for k in ("assumptions", "energy", "stress") if body.get(k) is not None})
    key = body.get("condition")
    if not isinstance(key, str): raise AD.InputError("condition is needed", ["condition"])
    cond = _find_condition(spec, key)
    seed = body.get("seed", spec.seeds[0])
    if isinstance(seed, bool) or seed not in tuple(spec.seeds) + tuple(spec.heldout_seeds): raise AD.InputError("seed must be one of the tested seeds")
    stressor = body.get("stressor")
    if stressor is not None and stressor not in spec.stress: raise AD.InputError("unknown tougher test: " + str(stressor))
    ch = body.get("changes") or {}
    if not isinstance(ch, dict) or set(ch) - CHANGE_KEYS: raise AD.InputError("changes may only name: " + ", ".join(sorted(CHANGE_KEYS)))
    res = dataclasses.replace(spec.baseline, **{k: v for k, v in ch.items() if k != "policy"}).validate() if ch else spec.baseline
    policy = ch.get("policy", spec.baseline_policy)
    if policy not in L.POLICY_FACTORY: raise AD.InputError("unknown policy")
    sc = L.make_scenario(spec, cond, seed, stressor); design = L.to_design(spec, res)
    rec = Recorder(L.POLICY_FACTORY[policy]()); r = E.run(design, sc, rec, deadline_slack_min=spec.objective.max_completion_delay_min or 45.0); tr = derive(rec.rows, sc, design.pads, float(sc.dt_min))
    k = L.k_of(spec); dt = float(sc.dt_min); h = dt / 60.0; u = lambda v: round(v / k, 3)       # engine units -> user units
    frames = []; first_limit = {}
    for f in tr["frames"]:
        ch_n = len(f["charging"]); lim = None
        if f["queue"]: lim = "pads"
        elif f["on_pad"]:
            lim = "chargers" if ch_n >= f["chargers_available"] else "power"
        if lim and lim not in first_limit: first_limit[lim] = f["t"]
        frames.append(dict(t=f["t"], disrupted=f["disrupted"], grid_cap_kw=u(f["cap_kw"]), chargers_available=f["chargers_available"], grid_kw=u(f["grid_kw"]), storage_kw=u(f["batt_kw"]), storage_kwh=u(f["soc_kwh"]),
                           waiting_for_pad=f["queue"], on_pad_waiting=f["on_pad"], charging={i: u(p) for i, p in f["charging"].items()}, completed=f["done"], pads_used=f["pads_used"], limit=lim))
    events = [dict(t=e["t"], kind=e["kind"], **({"aircraft": e["ac"]} if "ac" in e else {}), **({"arrival_min": e["arrival"]} if e["kind"] == "arrive" else {})) for e in tr["events"]]
    events.sort(key=lambda e: e["t"])        # a completion is stamped at the END of its step, so order by time (stable: ties keep recorded order)
    arr = {e["ac"]: e["arrival"] for e in tr["events"] if e["kind"] == "arrive"}
    started = {e["ac"]: e["t"] for e in tr["events"] if e["kind"] == "start"}; fin = {e["ac"]: e["t"] for e in tr["events"] if e["kind"] == "finish"}
    pad_in = {e["ac"]: e["t"] for e in tr["events"] if e["kind"] == "pad_in"}
    fleet = [dict(aircraft=i, arrival_min=arr[i], pad_in_min=pad_in.get(i), first_charge_min=started.get(i), finish_min=fin.get(i), energy_kwh=round(sc.energy_kwh[i] / k, 3)) for i in sorted(arr)]
    # reconciliation: values re-derived from the replay record against the engine's own RunResult
    dlv = sum(sum(f["charging"].values()) for f in tr["frames"]) * h; grid = sum(f["grid_kw"] for f in tr["frames"]) * h; bat = sum(f["batt_kw"] for f in tr["frames"]) * h
    waits = [started[i] - arr[i] for i in started]; fin_t = max(fin.values()) if len(fin) == r.n else sc.horizon_min
    rows = [("aircraft completed", len(fin), r.done), ("delivered energy (kWh)", dlv / k, r.delivered_kwh / k), ("grid energy (kWh)", grid / k, r.grid_kwh / k), ("storage energy used (kWh)", bat / k, r.battery_kwh_used / k),
            ("longest initial wait (min)", max(waits, default=sc.horizon_min), r.max_initial_wait), ("last completion (min)", fin_t, r.finish)]
    recon = [dict(name=n, replay=round(a, 4), simulation_summary=round(b / (1 if "kWh" not in n else 1), 4), match=abs(a - b) <= max(TOL, 1e-6 * abs(b))) for n, a, b in rows]
    obj = spec.objective
    return dict(status="ok", kind="synthetic_replay", condition=dict(key=key, label=V._cond_text(V._cond(key))), seed=seed, stressor=stressor, policy=policy, dt_min=dt, aircraft=r.n,
                design=dict(pads=res.pads, chargers=res.chargers, grid_mw=res.grid_mw, storage_mwh=res.battery_mwh, storage_mw=res.discharge_mw, charger_kw=spec.charger_kw),
                disruption=dict(start_min=sc.disruption_start, end_min=sc.disruption_start + sc.duration, grid_remaining=sc.remaining, chargers_lost=sc.lost_chargers),
                frames=frames, events=events, fleet=fleet, first_limit=first_limit, limit_text=LIMIT_TEXT,
                summary=dict(passed=L.passes(obj, r), completed=r.done, of=r.n, max_initial_wait_min=round(r.max_initial_wait, 2), max_completion_delay_min=round(r.max_delay, 2), finish_min=round(r.finish, 2), interrupted=r.interrupted_jobs,
                             limits=dict(max_initial_wait_min=obj.max_initial_wait_min, max_completion_delay_min=obj.max_completion_delay_min, max_finish_min=obj.max_finish_min)),
                reconciliation=dict(rows=recon, all_match=all(x["match"] for x in recon)),
                limitations=["One simulated run of the design-day model, not measured operations.", "Which resource 'limits' each minute is read from the simulated state (who waits for what); it is a diagnosis of the model, not an engineering finding.", "Grid capacity and every design number are the values you entered; this tool makes no approval, compliance or safety determination."])
