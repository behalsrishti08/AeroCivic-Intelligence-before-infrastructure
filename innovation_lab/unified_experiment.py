"""AeroCivic Innovation Lab, round 2: ONE engine joining configuration generation (Genesis), aircraft/charger queues (AAM Twin), grid-capped charging and an outage energy balance (Ripple).
Standard library only. Offline. Deterministic (seeded). SYNTHETIC inputs: not SunTrax data, not a site assessment, not a recommendation. Lives outside production code (not copied into the image).
Round-1 weakness addressed: low utilisation looked free because no aircraft deadline existed. Here every config must serve all arrivals and is scored on waiting time (including random-arrival p95), so under-building is penalised.
Run:  python3 innovation_lab/unified_experiment.py   -> prints a summary and writes innovation_lab/unified_results.json"""
import heapq, json, random, statistics, sys
from pathlib import Path
CHARGER_KW, SERVICE_MIN, ARRIVALS, INTERVAL = 500, 30, 24, 5
GRID_CAPS_KW, MIN_PADS, MAX_WAIT_MIN = (2000, 2500, 3000, 3500, 4000), 4, 20
OUTAGE = dict(start_min=60, hours=2.0, external_kw=1000, battery_kwh=2000)
def simulate(pads, chargers, arrivals, service=SERVICE_MIN, cap_kw=None):
    """FCFS. An aircraft needs a pad, then a charger, and holds both while charging. Concurrent chargers are limited by the grid cap (managed charging). Returns waits and completions (minutes)."""
    k = chargers if cap_kw is None else min(chargers, int(cap_kw // CHARGER_KW))
    if k < 1 or pads < 1: raise ValueError("no usable charger or pad")
    free_at = [0.0] * k; pad_free = [0.0] * pads; heapq.heapify(free_at); heapq.heapify(pad_free)
    waits, ends, starts = [], [], []
    for a in sorted(arrivals):
        p = heapq.heappop(pad_free); c = heapq.heappop(free_at)
        start = max(a, p, c); end = start + service
        waits.append(start - a); starts.append(start); ends.append(end); heapq.heappush(free_at, end); heapq.heappush(pad_free, end)
    return waits, starts, ends
def arrivals_det(): return [i * INTERVAL for i in range(ARRIVALS)]
def arrivals_random(seed): r = random.Random(seed); t, out = 0.0, []; [out.append(t := t + r.expovariate(1 / INTERVAL)) for _ in range(ARRIVALS)]; return out
def outage_uncovered_kwh(starts, ends, o=OUTAGE):
    """Energy the charging schedule draws during the outage window minus what external power and the battery can supply. Simplified: constant power per active charger, no losses, unlimited battery discharge power."""
    t0, t1 = o["start_min"], o["start_min"] + o["hours"] * 60
    demand = sum(max(0.0, min(e, t1) - max(s, t0)) / 60 * CHARGER_KW for s, e in zip(starts, ends))
    supply = o["external_kw"] * o["hours"] + o["battery_kwh"]
    return round(max(0.0, demand - supply), 1), round(demand, 1)
def evaluate(pads, chargers, cap, seeds=200):
    w, s, e = simulate(pads, chargers, arrivals_det(), cap_kw=cap)
    p95s = []
    for sd in range(seeds):
        ww, _, _ = simulate(pads, chargers, arrivals_random(sd), cap_kw=cap); p95s.append(sorted(ww)[int(0.95 * (len(ww) - 1))])
    unc, dem = outage_uncovered_kwh(s, e)
    eff = min(chargers, cap // CHARGER_KW)
    return dict(pads=pads, chargers=chargers, grid_cap_kw=cap, effective_concurrent_chargers=int(eff), installed_kw=chargers * CHARGER_KW, avg_wait_min=round(statistics.mean(w), 1), max_wait_min=round(max(w), 1),
                random_p95_wait_min_mean=round(statistics.mean(p95s), 1), random_p95_wait_min_worst=round(max(p95s), 1), last_completion_min=round(max(e), 1), outage_demand_kwh=dem, outage_uncovered_kwh=unc)
def dominates(a, b, keys): return all(a[k] <= b[k] for k in keys) and any(a[k] < b[k] for k in keys)
def run():
    allc = [evaluate(p, c, g) for p in range(2, 9) for c in range(2, 13) for g in GRID_CAPS_KW]
    feasible = [x for x in allc if x["pads"] >= MIN_PADS and x["max_wait_min"] <= MAX_WAIT_MIN]
    keys = ["installed_kw", "grid_cap_kw", "pads", "random_p95_wait_min_mean", "outage_uncovered_kwh"]
    pareto = [x for x in feasible if not any(dominates(y, x, keys) for y in feasible)]
    pareto.sort(key=lambda x: (x["grid_cap_kw"], x["installed_kw"], x["pads"]))
    by_c = {c: next(x for x in allc if x["pads"] == 8 and x["chargers"] == c and x["grid_cap_kw"] == 4000) for c in (2, 4, 6, 8, 12)}
    return dict(assumptions=dict(charger_kw=CHARGER_KW, service_min=SERVICE_MIN, arrivals=ARRIVALS, interval_min=INTERVAL, grid_caps_kw=list(GRID_CAPS_KW), min_pads=MIN_PADS, max_wait_min=MAX_WAIT_MIN, outage=OUTAGE, random_seeds=200,
                                 note="SYNTHETIC. Chargers beyond grid_cap/charger_kw cannot run concurrently (managed charging). Grid capacity is a design variable here; real utility capacity is unknown and must come from the utility."),
                configurations_evaluated=len(allc), feasible=len(feasible), pareto=pareto, charger_sweep_8_pads=by_c,
                findings=["Concurrent charging is limited by min(chargers, grid_cap/charger_kw): chargers beyond that add installed kW but no throughput.", "Feasibility uses the deterministic arrival pattern; random-arrival p95 shows how fragile a 'zero wait' result is.",
                          "Not validated against real arrivals, aircraft energy needs, equipment downtime or real utility limits."])
if __name__ == "__main__":
    r = run(); out = Path(__file__).with_name("unified_results.json"); out.write_text(json.dumps(r, indent=1))
    print("evaluated", r["configurations_evaluated"], "feasible", r["feasible"], "pareto", len(r["pareto"]))
    for x in r["pareto"]: print(f"  pads {x['pads']} chargers {x['chargers']} grid {x['grid_cap_kw']} kW (effective {x['effective_concurrent_chargers']}) installed {x['installed_kw']} kW  avg {x['avg_wait_min']} max {x['max_wait_min']} p95~{x['random_p95_wait_min_mean']} outage-uncovered {x['outage_uncovered_kwh']} kWh")
    print("sweep @8 pads, 4 MW grid (avg wait, random p95):", {c: (v['avg_wait_min'], v['random_p95_wait_min_mean']) for c, v in r["charger_sweep_8_pads"].items()}); print("wrote", out)
