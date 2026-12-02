"""Independent verification of the Round 6 "250 kWh shortfall" infeasibility result.

Three DIFFERENT methods, none of which reuses the Round 6 max-flow code:
  (A) closed-form necessary-condition bound B(t-slot, 1-minute resolution): arithmetic anyone can recheck by hand.
  (B) an LP solved with scipy/HiGHS (different formulation: rates per aircraft per minute, battery as one energy pool).
  (C) the Round 6 Dinic max-flow value (imported only to compare).
Condition under test (the three failing conditions): 24 aircraft, 250 kWh each, 500 kW charger limit per aircraft, arrival i = max(0, interval*i + jitter in {-5,0,5}), interval 4 min,
grid 4 MW before the disruption, 25% of it (1 MW) during [30, 150), battery 2 MWh usable (soc0 = 1, reserve 0, efficiency 1), discharge only during the disruption, deadline_i = arrival_i + 30 + 45 min
(strict rule: completion delay <= 45 min beyond the ideal 30-minute charge). Chargers >= 24 so that the charger count never binds (the most favourable case for any policy).
ASSUMPTIONS the proof relies on (all inherited from the model): energy needed per aircraft is exactly 250 kWh at <= 500 kW; the grid cap applies at every instant; the battery can supply at most
min(discharge power, 2000 kWh total) and only during the disruption; an aircraft cannot receive energy before it arrives or after its deadline.
A result "infeasible" here is a PROOF about the relaxation (divisible power, free preemption, perfect foresight): any real policy is a special case, so it cannot do better.
It is NOT a proof for a different rule, different aircraft energy, soc0 < 1, or storage larger than 2 MWh.
"""
import sys, json, itertools
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine")); sys.path.insert(0, str(ROOT / "round6"))
import sim_engine as E
import round6_experiment as R6

KW, DT = 500.0, 1.0          # per-aircraft power limit, bound resolution (minutes)

def scenario_params(sc, delay_limit=45.0):
    arr = list(sc.arrivals); en = list(sc.energy_kwh)
    dl = [a + e / KW * 60 + delay_limit for a, e in zip(arr, en)]
    return arr, en, dl

def site_power(sc, design, minute):
    mid = minute + .5; disr = sc.disruption_enabled and sc.disruption_start <= mid < sc.disruption_start + sc.duration
    grid = design.grid_mw * 1000 * (sc.remaining if disr else 1.0)
    return grid, (design.discharge_mw * 1000 if disr else 0.0), disr

def bound_A(design, sc, delay_limit=45.0):
    """Closed-form necessary condition. Every aircraft i can only take energy in its window [a_i, d_i] at <= 500 kW, and at most e_i in total.
    delivered <= sum_minutes min(site power, 500*#windows open)/60  (grid part)  + min(pool, battery part).  Charger count is taken as unlimited."""
    arr, en, dl = scenario_params(sc, delay_limit); T = int(max(dl)) + 2; pool = design.battery_mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency
    grid_part = 0.0; batt_room = 0.0
    for m in range(T):
        n_open = sum(1 for a, d in zip(arr, dl) if a < m + 1 and d > m); cap = KW * n_open
        grid, dis, disr = site_power(sc, design, m)
        g = min(grid, cap); grid_part += g / 60.0
        if disr: batt_room += min(dis, cap - g) / 60.0
    # per-aircraft cap: sum e_i (an aircraft cannot take more than it needs)
    return min(sum(en), grid_part + min(pool, batt_room)), dict(grid_part_kwh=round(grid_part, 1), battery_room_kwh=round(batt_room, 1), pool_kwh=pool)

def bound_B(design, sc, delay_limit=45.0):
    """LP: variables x[i,m] (kW of aircraft i in minute m) and b[m] (battery kW). Maximise delivered energy. Constraints as in the docstring."""
    arr, en, dl = scenario_params(sc, delay_limit); n = len(arr); T = int(max(dl)) + 2
    idx = {}
    for i in range(n):
        for m in range(T):
            if arr[i] < m + 1 and dl[i] > m: idx[(i, m)] = len(idx)
    nb = len(idx); N = nb + T          # b[m] after the aircraft variables
    c = np.zeros(N); c[:nb] = -1.0 / 60.0           # maximise energy (kWh) = -sum x/60
    A, b = [], []
    for i in range(n):                                # energy cap per aircraft
        row = np.zeros(N)
        for m in range(T):
            if (i, m) in idx: row[idx[(i, m)]] = 1 / 60.0
        A.append(row); b.append(en[i])
    for m in range(T):                                # site power: sum x <= grid + b ; b <= discharge during disruption
        row = np.zeros(N)
        for i in range(n):
            if (i, m) in idx: row[idx[(i, m)]] = 1.0
        row[nb + m] = -1.0; grid, dis, disr = site_power(sc, design, m)
        A.append(row); b.append(grid)
    for m in range(T):
        pass
    row = np.zeros(N); row[nb:] = 1 / 60.0; A.append(row); b.append(design.battery_mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency)
    bounds = [(0, KW)] * nb + [(0, site_power(sc, design, m)[1]) for m in range(T)]
    res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), bounds=bounds, method="highs")
    return -res.fun, res.status

def main():
    d = E.Design(24, 4.0, 2.0, 2)
    out = dict(note=__doc__.strip().splitlines()[0], rows=[])
    for seed in range(10):
        sc = E.round35_scenario(4, .25, 120, 0, seed)
        a, ia = bound_A(d, sc); lp, st = bound_B(d, sc); fl = R6.flow_feasible(d, sc)
        need = sum(sc.energy_kwh)
        out["rows"].append(dict(seed=seed, required_kwh=need, closed_form_bound_kwh=round(a, 1), lp_max_kwh=round(lp, 1), round6_maxflow_kwh=fl["delivered_kwh"], detail=ia, lp_status=st))
        print(seed, need, round(a, 1), round(lp, 1), fl["delivered_kwh"], ia)
    # relaxation to see what WOULD make it feasible (documented separately, not a target change)
    sc = E.round35_scenario(4, .25, 120, 0, 0)
    for lim in (45, 50, 55, 60, 75):
        out.setdefault("delay_limit_sweep_seed0", {})[str(lim)] = round(bound_B(d, sc, lim)[0], 1)
    for mwh in (2.0, 2.25, 2.5, 3.0):
        dd = E.Design(24, 4.0, mwh, 2); out.setdefault("storage_sweep_seed0_strict45", {})[str(mwh)] = round(bound_B(dd, sc, 45)[0], 1)
    print(out["delay_limit_sweep_seed0"], out["storage_sweep_seed0_strict45"])
    (ROOT / "audit" / "infeasibility_proof.json").write_text(json.dumps(out, indent=1))
if __name__ == "__main__": main()
