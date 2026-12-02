"""Round 6: can intelligent, CAUSAL scheduling meet the Round 5 resilience targets with 4 MW grid and only 2 MWh storage?   (A hypothesis, not a required outcome.)
Run from innovation_lab/:  python3 round6/round6_experiment.py [train|validate|ood|pads|bound|all]

PRE-REGISTERED PROTOCOL (fixed before any result was seen):
  Fixed resources   grid 4 MW, storage 2 MWh.   Searched: chargers 6..10, battery discharge 1,2,3,4 MW (20 designs).
  Policies          fcfs (the Round 3-5 behaviour), least_laxity, earliest_deadline, adaptive_share, predictive_battery_{60,120,240} (planning assumptions fixed in advance, never the true
                    duration), oracle_battery_upper_bound (PERFECT INFORMATION, an upper bound only, never a deployable result).
  Conditions        the 54 Round 4/5 conditions (interval 4/5/6 x remaining .25/.5/.75 x duration 60/120 x lost chargers 0/1/2).
  Targets           ORIGINAL rule: all 24 aircraft complete, INITIAL wait <= 45 min, last completion <= 240 min.   STRICT rule: original rule AND every aircraft's completion delay
                    (completion - arrival - ideal 30 min charge) <= 45 min. Both are reported; the strict rule stops a policy passing by starting everyone and then pausing them.
  Selection         training seeds 0..9 only. A design/policy is a finalist only if it passes every training run under the STRICT rule.
  Validation        seeds 200..219, never used before. Run once for the finalists (and for the best partial performers so a failure is informative). The script refuses to run the
                    validation twice (it writes validation_used.json); a second look would no longer be a held-out test.
  Out-of-distribution  the pre-registered audit perturbations (soc50, eff90, reserve20, severe, lost3, surge, realistic) on seeds 300..309, for finalists/best partials.
  No requirement is relaxed. If nothing passes, the result is INFEASIBLE WITHIN THE TESTED SEARCH SPACE.
"""
import itertools, json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "engine"))
import sim_engine as E
OUT = HERE / "round6_results.json"; VAL_FLAG = HERE / "validation_used.json"
CONDS = list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [0, 1, 2]))
TRAIN, VALID, AUDIT = list(range(10)), list(range(200, 220)), list(range(300, 310))
DESIGNS = [E.Design(n, 4.0, 2.0, p) for n in range(6, 11) for p in (1, 2, 3, 4)]
AMENDMENT = ("POST-HOC PROTOCOL AMENDMENT: the first 8 policies (up to oracle) were pre-registered and produced no finalist on the training seeds. After seeing that null result, deadline-aware fractional "
             "policies (edf_fractional, just_in_time, and a 100 kW minimum-rate variant of each) were added because the energy bound showed energy alone does not rule the targets out. They were NOT chosen "
             "using the validation or audit seeds, which were untouched at that point. Treat their results as exploratory until they pass the untouched validation seeds.")
def policies(): return [E.FCFS(), E.LeastLaxity(), E.EarliestDeadline(), E.AdaptiveShare(), E.PredictiveBattery(60), E.PredictiveBattery(120), E.PredictiveBattery(240), E.OraclePolicy(),
                        E.EDFFractional(), E.JustInTime(), E.EDFFractional(100.0), E.JustInTime(100.0)]
def save(k, v):
    d = json.loads(OUT.read_text()) if OUT.exists() else {}; d[k] = v; OUT.write_text(json.dumps(d, indent=1, default=str))

def evaluate(design, policy, conds, seeds, **kw):
    rs = []
    for c in conds:
        for s in seeds:
            sc = E.round35_scenario(c[0], c[1], c[2], c[3], s, **{k: v for k, v in kw.items() if k != "vary_energy"})
            if kw.get("vary_energy"): sc = E.varied_energy(sc, s)
            rs.append(E.run(design, sc, policy))
    return rs
def summ(rs):
    n = len(rs)
    return dict(runs=n, pass_original=sum(r.pass_original() for r in rs), pass_strict=sum(r.pass_strict() for r in rs), worst_initial_wait=max(r.max_initial_wait for r in rs), worst_finish=max(r.finish for r in rs),
                worst_completion_delay=round(max(r.max_delay for r in rs), 1), runs_with_interruptions=sum(1 for r in rs if r.interrupted_jobs > 0), max_interrupted_aircraft=max(r.interrupted_jobs for r in rs), incomplete_runs=sum(1 for r in rs if r.done < r.n),
                max_unmet_kwh=round(max(r.unmet_kwh for r in rs), 1), mean_charger_utilization=round(sum(r.charger_utilization for r in rs) / n, 3), mean_deadline_misses=round(sum(r.deadline_misses for r in rs) / n, 3),
                mean_policy_ms_per_run=round(1000 * sum(r.policy_seconds for r in rs) / n, 3), conservation_max_err=max(r.conservation_error_kwh for r in rs), soc_violations=sum(r.soc_violation for r in rs), power_violations=sum(r.power_violation for r in rs))
def key(d, p): return f"{d.chargers}ch/{d.discharge_mw:g}MW|{p.name}"

def fluid_bound(design, sc, delay_limit=45.0):
    """Policy-independent NECESSARY condition under the STRICT rule. Even with perfect foresight and perfectly divisible power, the energy that must be delivered by each aircraft deadline
    cannot exceed the most the site could have supplied by then (grid up to its cap and the charger count, plus the battery's usable energy limited by its discharge power). If this fails for a
    condition, no scheduling policy can pass that condition under the strict rule. Passing it proves nothing (it ignores whole-charger and per-aircraft 500 kW limits)."""
    dt = 1.0; end = sc.disruption_start + sc.duration; deadlines = sorted((a + e / E.CHARGER_KW * 60 + delay_limit, e) for a, e in zip(sc.arrivals, sc.energy_kwh))
    horizon = int(max(d for d, _ in deadlines)) + 2; cum_supply = []; supply = 0.0; batt_left = design.battery_mwh * 1000 * sc.soc0 * sc.efficiency   # usable energy actually deliverable
    batt_left = max(0.0, batt_left - design.battery_mwh * 1000 * sc.soc_min * sc.efficiency)
    for m in range(horizon):
        disr = sc.disruption_enabled and sc.disruption_start <= m < end; cap = design.grid_mw * 1000 * (sc.remaining if disr else 1.0); k = design.chargers - (sc.lost_chargers if disr else 0)
        base = min(k * E.CHARGER_KW, cap); extra = 0.0
        if disr:
            extra = min(design.discharge_mw * 1000, max(0.0, k * E.CHARGER_KW - base)) * dt / 60; extra = min(extra, batt_left); batt_left -= extra
        supply += base * dt / 60 + extra; cum_supply.append(supply)
    need = 0.0
    for dl, e in deadlines:
        need += e; m = min(int(dl), horizon - 1)
        if need > cum_supply[m] + 1e-6: return dict(feasible_necessary_condition=False, deadline_min=round(dl, 1), energy_due_kwh=round(need, 1), max_supply_kwh=round(cum_supply[m], 1))
    return dict(feasible_necessary_condition=True)


def interval_bound(design, sc, delay_limit=45.0):
    """Tighter NECESSARY condition (strict rule): for every window [t1, t2], the energy of all aircraft that arrive at or after t1 and must finish by t2 cannot exceed the most the site could supply
    inside that window (grid up to its cap and the charger count, plus the battery's usable energy limited by discharge power). Holds for ANY policy, including perfect foresight, because it
    only uses physical limits. If it fails the condition is infeasible under the strict rule; if it passes nothing is proven."""
    end = sc.disruption_start + sc.duration; jobs = [(a, a + e / E.CHARGER_KW * 60 + delay_limit, e) for a, e in zip(sc.arrivals, sc.energy_kwh)]
    horizon = int(max(d for _, d, _ in jobs)) + 2; base = []; room = []
    for m in range(horizon):
        disr = sc.disruption_enabled and sc.disruption_start <= m < end; cap = design.grid_mw * 1000 * (sc.remaining if disr else 1.0); k = design.chargers - (sc.lost_chargers if disr else 0)
        b = min(k * E.CHARGER_KW, cap); base.append(b / 60.0); room.append(min(design.discharge_mw * 1000, max(0.0, k * E.CHARGER_KW - b)) / 60.0 if disr else 0.0)
    pb = [0.0]; pr = [0.0]
    for m in range(horizon): pb.append(pb[-1] + base[m]); pr.append(pr[-1] + room[m])
    pool = max(0.0, design.battery_mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency); worst = None
    for t1 in sorted({a for a, _, _ in jobs}):
        for t2 in sorted({d for _, d, _ in jobs}):
            if t2 <= t1: continue
            need = sum(e for a, d, e in jobs if a >= t1 - 1e-9 and d <= t2 + 1e-9)
            if need <= 0: continue
            i1, i2 = int(t1), min(int(t2), horizon); supply = (pb[i2] - pb[i1]) + min(pool, pr[i2] - pr[i1])
            if need > supply + 1e-6 and (worst is None or need - supply > worst["shortfall_kwh"]): worst = dict(window_min=(t1, round(t2, 1)), energy_due_kwh=round(need, 1), max_supply_kwh=round(supply, 1), shortfall_kwh=round(need - supply, 1))
    return dict(feasible_necessary_condition=worst is None, **(worst or {}))


class _Dinic:
    def __init__(self, n): self.g = [[] for _ in range(n)]
    def add(self, u, v, c): self.g[u].append([v, c, len(self.g[v])]); self.g[v].append([u, 0.0, len(self.g[u]) - 1])
    def maxflow(self, s, t):
        flow = 0.0
        while True:
            lvl = [-1] * len(self.g); lvl[s] = 0; q = [s]
            for u in q:
                for v, c, _ in self.g[u]:
                    if c > 1e-9 and lvl[v] < 0: lvl[v] = lvl[u] + 1; q.append(v)
            if lvl[t] < 0: return flow
            it = [0] * len(self.g)
            def dfs(u, f):
                if u == t: return f
                while it[u] < len(self.g[u]):
                    e = self.g[u][it[u]]; v, c, rev = e
                    if c > 1e-9 and lvl[v] == lvl[u] + 1:
                        d = dfs(v, min(f, c))
                        if d > 1e-9: e[1] -= d; self.g[v][rev][1] += d; return d
                    it[u] += 1
                return 0.0
            while True:
                f = dfs(s, 1e18)
                if f <= 1e-9: break
                flow += f

def flow_feasible(design, sc, delay_limit=45.0, dt=5):
    """EXACT feasibility (strict rule, delay <= limit) of the divisible-power relaxation: aircraft are charged at any rate up to 500 kW, preemption and rate changes are free, charger COUNT is
    treated only as a power ceiling per slot (min(chargers x 500, grid) + battery), the battery is one shared energy pool. A max-flow that delivers every aircraft's energy proves such a schedule
    exists; a shortfall PROVES no policy (even with perfect foresight and ideal power sharing) can meet the strict rule under these resources. Slots that only partly overlap a window are allowed
    (a relaxation, so a reported shortfall is a valid proof)."""
    n = len(sc.arrivals); end = sc.disruption_start + sc.duration; jobs = [(a, a + e / E.CHARGER_KW * 60 + delay_limit, e) for a, e in zip(sc.arrivals, sc.energy_kwh)]
    T = int(max(d for _, d, _ in jobs) // dt) + 2; S, B, K = 0, 1, 2; J0 = 3; L0 = J0 + n; sink = L0 + T; G = _Dinic(sink + 1); h = dt / 60.0; total = sum(e for _, _, e in jobs)
    pool = max(0.0, design.battery_mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency); G.add(B, sink, pool)
    for i, (a, d, e) in enumerate(jobs):
        G.add(S, J0 + i, e)
        for k in range(T):
            t0, t1 = k * dt, (k + 1) * dt
            if t1 > a + 1e-9 and t0 < d - 1e-9: G.add(J0 + i, L0 + k, E.CHARGER_KW * h)
    for k in range(T):
        t0 = k * dt; mid = t0 + dt / 2; disr = sc.disruption_enabled and sc.disruption_start <= mid < end; cap = design.grid_mw * 1000 * (sc.remaining if disr else 1.0); kk = design.chargers - (sc.lost_chargers if disr else 0)
        ceil_ = max(0.0, kk) * E.CHARGER_KW; gcap = min(ceil_, cap); G.add(L0 + k, sink, gcap * h)
        if disr: G.add(L0 + k, B, min(design.discharge_mw * 1000, max(0.0, ceil_ - gcap)) * h)
    f = G.maxflow(S, sink)
    return dict(feasible=f >= total - 1e-6, delivered_kwh=round(f, 1), required_kwh=round(total, 1), shortfall_kwh=round(max(0.0, total - f), 1))

def stage_train():
    t0 = time.time(); rows = {}
    for d in DESIGNS:
        for p in policies():
            rows[key(d, p)] = dict(chargers=d.chargers, discharge_mw=d.discharge_mw, policy=p.name, **summ(evaluate(d, p, CONDS, TRAIN)))
        print(d.chargers, d.discharge_mw, round(time.time() - t0), "s", flush=True)
    fin = [k for k, v in rows.items() if v["pass_strict"] == v["runs"] and not v["policy"].startswith("oracle")]; fin_oracle = [k for k, v in rows.items() if v["pass_strict"] == v["runs"] and v["policy"].startswith("oracle")]
    partial = sorted(rows, key=lambda k: (-rows[k]["pass_strict"], rows[k]["worst_completion_delay"]))[:12]
    best_by_policy = {}
    for k, v in rows.items():
        b = best_by_policy.get(v["policy"])
        if b is None or v["pass_strict"] > rows[b]["pass_strict"]: best_by_policy[v["policy"]] = k
    save("train", dict(protocol_amendment=AMENDMENT, seeds=TRAIN, conditions=len(CONDS), designs=len(DESIGNS), rows=rows, finalists_strict_all_pass=fin, oracle_upper_bound_all_pass=fin_oracle, top_partial=partial, best_by_policy={p: dict(key=k, pass_strict=rows[k]["pass_strict"], pass_original=rows[k]["pass_original"], runs=rows[k]["runs"]) for p, k in best_by_policy.items()},
                        total_runs=len(rows) * len(CONDS) * len(TRAIN)))
    print("finalists", fin, "oracle", fin_oracle[:3]); print("best by policy", {p: (rows[k]["pass_strict"], rows[k]["pass_original"], k) for p, k in best_by_policy.items()})

def lookup(k):
    ch, rest = k.split("ch/"); mw, pol = rest.split("MW|"); d = E.Design(int(ch), 4.0, 2.0, float(mw)); p = next(x for x in policies() if x.name == pol); return d, p

def stage_validate():
    if VAL_FLAG.exists(): print("REFUSED: the validation seeds 200..219 were already used (validation_used.json). Reusing them would no longer be a held-out test."); return
    tr = json.loads(OUT.read_text())["train"]; ks = list(dict.fromkeys(tr["finalists_strict_all_pass"] + tr["top_partial"][:6] + [v["key"] for v in tr["best_by_policy"].values()]))
    ks = list(dict.fromkeys(ks + ["8ch/1MW|least_laxity", "8ch/2MW|least_laxity", "8ch/1MW|fcfs", "8ch/3MW|adaptive_share"]))
    PROVEN = lambda c: c[0] == 4 and c[1] == .25 and c[2] == 120      # the 3 conditions proved infeasible by flow_feasible (any policy, strict rule); identified by proof, not by policy performance
    res = {}
    for k in ks:
        d_, p_ = lookup(k); full = summ(evaluate(d_, p_, CONDS, VALID)); sub = summ(evaluate(d_, p_, [c for c in CONDS if not PROVEN(c)], VALID)); full["on_the_51_conditions_not_proven_infeasible"] = sub; res[k] = full
    VAL_FLAG.write_text(json.dumps(dict(used=True, seeds=VALID, keys=ks))); save("validation", dict(seeds=VALID, rows=res, selected_from="training only"))
    for k, v in res.items(): print(k, v["pass_strict"], "/", v["runs"], "orig", v["pass_original"], "| 51 conds:", v["on_the_51_conditions_not_proven_infeasible"]["pass_strict"], "/", v["on_the_51_conditions_not_proven_infeasible"]["runs"], "worst delay", v["worst_completion_delay"])

PERT = {"soc50": dict(soc0=0.5), "eff90": dict(efficiency=0.9), "reserve20": dict(soc_min=0.2), "lost3": dict(), "surge": dict(), "severe": dict(), "realistic": dict(dt_min=1, efficiency=0.9, soc_min=0.1, soc0=0.9, vary_energy=True)}
def pert_conds(name):
    if name == "severe": return list(itertools.product([4, 5, 6], [0.0, 0.1], [60, 120], [0, 1, 2]))
    if name == "lost3": return list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [3]))
    if name == "surge": return list(itertools.product([2, 3], [.25, .5, .75], [60, 120], [0, 1, 2]))
    return CONDS
def stage_ood():
    tr = json.loads(OUT.read_text())["train"]; ks = list(dict.fromkeys(tr["finalists_strict_all_pass"] + [v["key"] for v in tr["best_by_policy"].values()])); res = {}
    for name, kw in PERT.items():
        res[name] = {k: summ(evaluate(*lookup(k), pert_conds(name), AUDIT, **kw)) for k in ks}
        print(name, {k: (v["pass_strict"], v["runs"]) for k, v in res[name].items()}, flush=True)
    save("ood", dict(seeds=AUDIT, perturbations=PERT, rows=res))

def stage_bound():
    out = {}
    designs = (E.Design(24, 4.0, 2.0, 4), E.Design(10, 4.0, 2.0, 4), E.Design(8, 4.0, 2.0, 2), E.Design(8, 4.0, 2.0, 1), E.Design(8, 4.0, 3.0, 2), E.Design(8, 7.0, 2.0, 2))
    for d in designs:
        bad = []
        for c in CONDS:
            fails = 0; first = None
            for s in TRAIN:
                b = flow_feasible(d, E.round35_scenario(*c, s))
                if not b["feasible"]: fails += 1; first = first or b
            if fails: bad.append(dict(condition=dict(interval=c[0], remaining=c[1], duration=c[2], lost=c[3]), seeds_infeasible=f"{fails}/{len(TRAIN)}", example=first))
        out[f"{d.chargers}ch/{d.grid_mw:g}MW/{d.battery_mwh:g}MWh/{d.discharge_mw:g}MW"] = dict(conditions_infeasible_even_in_the_divisible_power_relaxation=len(bad), of=len(CONDS), details=bad)
    save("flow_feasibility_strict_rule", dict(note=flow_feasible.__doc__, rows=out)); print({k: (v["conditions_infeasible_even_in_the_divisible_power_relaxation"], v["of"]) for k, v in out.items()})

class TrickleStart(E.Policy):
    """DIAGNOSTIC ONLY (not a proposed policy): a metric-gaming policy. Every present aircraft gets a trickle (10 kW) so its INITIAL wait is zero, then earliest-deadline charging uses the rest."""
    name = "trickle_start_gaming_diagnostic"
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.deadline, j.arrival, j.idx))[: s.chargers_available]; left = s.cap_kw + s.battery_max_kw; out = {}
        for j in order:
            r = min(10.0, left, j.remaining * 60.0 / s.dt)
            if r > E.EPS: out[j.idx] = r; left -= r
        for j in order:
            if j.idx in out:
                add = min(E.CHARGER_KW - out[j.idx], left, j.remaining * 60.0 / s.dt - out[j.idx])
                if add > E.EPS: out[j.idx] += add; left -= add
        return out
def stage_gaming():
    res = {}
    for d in (E.Design(24, 4.0, 2.0, 4), E.Design(10, 4.0, 2.0, 4)):
        for p in (E.FCFS(), TrickleStart()):
            res[f"{d.chargers}ch/{d.discharge_mw:g}MW|{p.name}"] = summ(evaluate(d, p, CONDS, TRAIN))
    save("metric_gaming_diagnostic", dict(note="Shows that the ORIGINAL pass rule (initial wait only) can be satisfied by starting everyone with a trickle; the STRICT rule is not fooled.", rows=res))
    print({k: (v["pass_original"], v["pass_strict"], v["runs"], v["worst_completion_delay"]) for k, v in res.items()})

def stage_pads():
    res = {}
    for name, d in (("round5B_8ch_7MW_2MWh_2MW", E.Design(8, 7.0, 2.0, 2)), ("round5A_8ch_4MW_3MWh_2MW", E.Design(8, 4.0, 3.0, 2))):
        res[name] = {}
        for pads in (2, 3, 4, 5, 6, 8, None):
            dd = E.Design(d.chargers, d.grid_mw, d.battery_mwh, d.discharge_mw, pads); rs = []
            for c in CONDS:
                for s in TRAIN: rs.append(E.run(dd, E.round35_scenario(*c, s, turnaround_min=10.0), E.FCFS()))
            res[name]["pads=" + str(pads)] = summ(rs)
        print(name, {k: (v["pass_original"], v["pass_strict"], v["worst_initial_wait"]) for k, v in res[name].items()})
    save("pads_turnaround10", dict(note="FCFS only; aircraft occupy a pad from arrival until charging ends plus 10 min turnaround. A joint pad+charger scheduling policy was NOT implemented.", rows=res))

if __name__ == "__main__":
    st = sys.argv[1] if len(sys.argv) > 1 else "all"
    for n, fn in [("train", stage_train), ("validate", stage_validate), ("ood", stage_ood), ("bound", stage_bound), ("gaming", stage_gaming), ("pads", stage_pads)]:
        if st in (n, "all"): fn()
