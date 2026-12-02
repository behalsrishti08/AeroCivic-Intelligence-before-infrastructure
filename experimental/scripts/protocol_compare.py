"""Protocol v1 (frozen finish rule) vs v2 (schedule-span-aware) on the SAME simulated runs.
Diagnostic only: shows where the two rules agree and where v1 rejects a run solely because the arrival schedule is longer.
Fresh seeds 300-304 (never used by the shared scenario's training 0-4 or held-out 100-104). No paid calls. Usage: python3 -m experimental.scripts.protocol_compare [out.json]"""
import json, sys, dataclasses
from experimental.lab.evo import adapter as AD, loop as L
from experimental.lab.evo.contracts import Condition
SEEDS = tuple(range(300, 305)); MULTS = (0.6, 0.75, 1.0, 1.3, 1.6); OUTAGE = (("none", 1.0, 60.0, 0), ("outage", 0.4, 90.0, 0))
CASES = {"interval 6 min": dict(arrival_interval_min=6), "interval 12 min": dict(arrival_interval_min=12), "interval 18 min": dict(arrival_interval_min=18), "interval 20 min": dict(arrival_interval_min=20)}
def run():
    rows = []
    for name, st in CASES.items():
        for chargers, pads in ((4, 4), (8, 8)):
            body = dict(assumptions=dict(pads=pads, charging_units=chargers), energy=dict(kwh_per_charge=250, charger_kw=500), stress=dict(grid_mw=8, **st))
            s1, ip = AD.build_spec(body); s2 = dataclasses.replace(s1, protocol="v2"); nom = ip["arrival_interval_min"]["value"]
            for m in MULTS:
                for tag, rem, dur, lost in OUTAGE:
                    c = Condition(round(nom * m, 2), rem, dur, lost).validate(); res = []
                    for sd in SEEDS:
                        _, r1 = L.run_one(s1, s1.baseline, s1.baseline_policy, c, sd); _, r2 = L.run_one(s2, s2.baseline, s2.baseline_policy, c, sd); res.append((L.passes(s1.objective, r1), L.passes(s2.objective, r2), r1.finish, r1.max_delay))
                    rows.append(dict(case=name, chargers=chargers, pads=pads, arrival_scale=m, condition=tag, runs=len(res), v1_pass=sum(a for a, *_ in res), v2_pass=sum(b for _, b, *_ in res),
                                     v2_only=sum(b and not a for a, b, *_ in res), v1_only=sum(a and not b for a, b, *_ in res), worst_delay_min=round(max(x[3] for x in res), 2), finish_limit_v1=s1.objective.max_finish_min))
    return rows
if __name__ == "__main__":
    rows = run(); tot = lambda k: sum(r[k] for r in rows)
    out = dict(seeds=SEEDS, rows=rows, totals=dict(runs=tot("runs"), v1_pass=tot("v1_pass"), v2_pass=tot("v2_pass"), v2_only=tot("v2_only"), v1_only=tot("v1_only")))
    print(json.dumps(out["totals"])); [print(r) for r in rows if r["v2_only"] or r["v1_only"]]
    if len(sys.argv) > 1: json.dump(out, open(sys.argv[1], "w"), indent=1)
