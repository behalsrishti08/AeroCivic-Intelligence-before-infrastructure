"""Bounded, engineering-driven candidate check. Step 1 (deterministic): closed-form necessary capacity (pads, chargers, grid) vs the permitted search space, under the frozen pad-occupancy model.
Step 2: simulate ONLY survivors on training conditions with fresh seeds (300-304, never used for discovery or held-out). Acceptance rule untouched; protocol v1 and v2 both reported and labelled.
No held-out ledger use, no paid calls. Usage: PYTHONPATH=. python3 experimental/scripts/feasibility_search.py"""
import dataclasses, json, itertools
from experimental.lab.evo import adapter as AD, loop as L
from experimental.lab import counterfactual as C
FRESH = tuple(range(300, 305))
def body(iv, pads, ch, grid, proto="v1"):
    st = dict(grid_mw=grid, arrival_interval_min=iv)
    if proto == "v2": st["protocol"] = "v2"
    return dict(assumptions=dict(pads=pads, charging_units=ch), energy=dict(kwh_per_charge=250, charger_kw=500), stress=st)
def check(iv, grid=2.5):
    sp, ip = AD.build_spec(body(iv, 1, 2, grid)); tb = C.throughput_bounds(ip, search_bounds=sp.bounds); lim = tb["search_limits"]; need = tb["needed_for_demand"]
    return dict(interval_min=iv, needed=need, permitted_max=lim, impossible_resources=tb["beyond_search"], feasible_space=not tb["beyond_search"])
def survivors(iv, grid=2.5):
    r = check(iv, grid); lim, need = r["permitted_max"], r["needed"]
    return [(p, c) for p in range(need["pads"], lim["pads"] + 1) for c in range(need["chargers"], lim["chargers"] + 1)] if r["feasible_space"] else []
def fresh_pass(iv, pads, ch, grid, proto):
    s = AD.build_spec(body(iv, pads, ch, grid, proto))[0]; ok = n = 0; worst = 0
    for c in s.conditions:
        for sd in FRESH:
            _, r = L.run_one(s, s.baseline, s.baseline_policy, c, sd); ok += L.passes(s.objective, r); n += 1; worst = max(worst, r.max_delay)
    return ok, n, round(worst, 1)
if __name__ == "__main__":
    out = []
    for iv in (6, 12):
        c = check(iv); print(json.dumps(c)); sv = survivors(iv); rec = dict(check=c, survivors=sv, results=[])
        for p, ch in sv:
            row = dict(pads=p, chargers=ch, v1=fresh_pass(iv, p, ch, 2.5, "v1"), v2=fresh_pass(iv, p, ch, 2.5, "v2")); rec["results"].append(row); print(row)
        out.append(rec)
    json.dump(out, open("docs_feasibility.json", "w"), indent=1)
