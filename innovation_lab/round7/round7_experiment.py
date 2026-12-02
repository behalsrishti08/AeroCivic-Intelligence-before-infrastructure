"""Round 7: joint resource optimisation. Protocol is in docs/ROUND7_PREREGISTRATION.md (its SHA-256 is stored in the results file).
Run from innovation_lab/:  python3 round7/round7_experiment.py [train|milp|validate|all]
SYNTHETIC. Hypothetical cost units. No claim of real savings. Validation is run once per (design, policy) and guarded by round7/validation_used.json."""
import hashlib, itertools, json, math, random, sys, time
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "engine")); sys.path.insert(0, str(ROOT / "evolution"))
import sim_engine as E
from contracts import ResourceSpec, Objective, CostModel
import loop as L
OUT = HERE / "round7_results.json"; VAL_FLAG = HERE / "validation_used.json"
PREREG = next((q for q in (ROOT.parent / "experimental" / "docs" / "ROUND7_PREREGISTRATION.md", ROOT.parent / "docs" / "ROUND7_PREREGISTRATION.md", ROOT / "docs" / "ROUND7_PREREGISTRATION.md") if q.exists()), ROOT / "docs" / "ROUND7_PREREGISTRATION.md")
OBJ = Objective(max_initial_wait_min=45.0, max_completion_delay_min=45.0, max_finish_min=300.0); SPEC = SimpleNamespace(objective=OBJ)
LEVELS = dict(interval=[4, 6], remaining=[.25, .5, .75], duration=[60, 120], start=[30, 60], turnaround=[5, 10, 15], eff=[1.0, .9], soc0=[1.0, .8], lost=[0, 1, 2])
NEWLV = dict(interval=[5, 8], remaining=[.15, .4, .6], duration=[90, 150], start=[45], turnaround=[7.5, 20], eff=[.85], soc0=[.9], lost=[3])
TRAIN_SEEDS, VAL_SEEDS = list(range(10)), list(range(500, 520))
POLICIES = {"fcfs": E.FCFS, "least_laxity": E.LeastLaxity, "joint_ll_edf": E.JointLeastLaxityEDF}
PADS, CHG, GRID, STORE = [4, 6, 8, 10, 12], [6, 8, 10, 12], [4.0, 6.0, 8.0], [(0.0, 0.0), (2.0, 2.0), (3.0, 2.0)]
DESIGNS = [(c, p, g, s) for c in CHG for p in PADS for g in GRID for s in STORE]
BASE = (8, 8, 6.0, (2.0, 2.0)); MAXD = (12, 12, 8.0, (3.0, 2.0))
COSTS = {"default": CostModel(), "grid_heavy": CostModel(per_grid_mw=20.0), "pad_heavy": CostModel(per_pad=3.0)}

def sample(levels, n, seed):
    allc = [dict(zip(levels, v)) for v in itertools.product(*levels.values())]; r = random.Random(seed); r.shuffle(allc); return allc[:n]
TRAIN_C = sample(LEVELS, 36, 7); VAL_C = sample(NEWLV, 24, 77)

def scenario(c, seed, n=24):
    sc = E.round35_scenario(c["interval"], c["remaining"], c["duration"], c["lost"], seed, n_arrivals=n, disruption_start=float(c["start"]), turnaround_min=float(c["turnaround"]), efficiency=c["eff"], soc0=c["soc0"])
    return E.varied_energy(sc, seed)
def rspec(d): ch, pads, g, (mwh, dis) = d; return ResourceSpec(ch, g, mwh, dis, pads)
def cost(d, cm): return round(cm.capital(rspec(d)), 4)
def design_obj(d): ch, pads, g, (mwh, dis) = d; return E.Design(ch, g, mwh, dis, pads)

_bound_cache = {}
def infeasible(g, store, c, seed):
    k = (g, store, json.dumps(c, sort_keys=True), seed)
    if k not in _bound_cache: _bound_cache[k] = L.energy_bound(SPEC, ResourceSpec(24, g, store[0], store[1]), scenario(c, seed))["infeasible"]
    return _bound_cache[k]

def evaluate(d, pol, conds, seeds):
    ch, pads, g, store = d; rs = []; inf = []
    for c in conds:
        for s in seeds:
            rs.append(E.run(design_obj(d), scenario(c, s), POLICIES[pol](), deadline_slack_min=45.0)); inf.append(infeasible(g, store, c, s))
    return rs, inf

def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 1.0)
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den; return (round(max(0, c - h), 4), round(min(1, c + h), 4))

def summ(rs, inf):
    n = len(rs); ok = [L.passes(OBJ, r) for r in rs]; feas = [i for i in range(n) if not inf[i]]; kf = sum(ok[i] for i in feas); wo = Objective(max_initial_wait_min=45.0, max_completion_delay_min=None, max_finish_min=300.0)
    return dict(runs=n, passes=sum(ok), pass_rate_raw=round(sum(ok) / n, 4), proven_infeasible_runs=sum(inf), feasible_runs=len(feas), feasible_passes=kf, pass_rate_feasible=round(kf / len(feas), 4) if feas else None,
                wilson95_feasible=wilson(kf, len(feas)), acceptable=(kf == len(feas)), infeasible_but_passed=sum(1 for i in range(n) if inf[i] and ok[i]), pass_rate_initial_wait_only=round(sum(L.passes(wo, r) for r in rs) / n, 4),
                worst_delay=round(max(r.max_delay for r in rs), 1), runs_with_interruptions=sum(1 for r in rs if r.interrupted_jobs), max_unmet_kwh=round(max(r.unmet_kwh for r in rs), 1),
                mean_deadline_misses=round(sum(r.deadline_misses for r in rs) / n, 3), conservation_max_err=max(r.conservation_error_kwh for r in rs), soc_viol=sum(r.soc_violation for r in rs), pow_viol=sum(r.power_violation for r in rs))

def save(k, v):
    d = json.loads(OUT.read_text()) if OUT.exists() else {}; d[k] = v; d["_prereg_sha256"] = hashlib.sha256(PREREG.read_bytes()).hexdigest(); OUT.write_text(json.dumps(d, indent=1, default=str))

# ---------------------------------------------------------------- training table
_acc = {}
def table():
    if _acc: return _acc
    t0 = time.time()
    for d in DESIGNS:
        for p in POLICIES:
            rs, inf = evaluate(d, p, TRAIN_C, TRAIN_SEEDS); _acc[(d, p)] = summ(rs, inf)
    _acc["_seconds"] = round(time.time() - t0, 1); return _acc
def key(d, p): return f"{d[0]}ch|{d[1]}pads|{d[2]:g}MW|{d[3][0]:g}MWh/{d[3][1]:g}MW|{p}"

def stage_train():
    T = table(); res = {}
    res["seconds"] = T["_seconds"]; res["runs_per_design_policy"] = len(TRAIN_C) * len(TRAIN_SEEDS); res["total_runs"] = len(DESIGNS) * len(POLICIES) * len(TRAIN_C) * len(TRAIN_SEEDS)
    res["conditions"] = TRAIN_C
    ic = [(c, sum(infeasible(g, st, c, s) for s in TRAIN_SEEDS for g, st in [(MAXD[2], MAXD[3])])) for c in TRAIN_C]
    res["conditions_proven_infeasible_even_with_max_energy_resources"] = [dict(c, infeasible_seeds=n) for c, n in ic if n]
    # Q3 + acceptable sets
    q3 = {}
    for p in POLICIES:
        acc = [d for d in DESIGNS if T[(d, p)]["acceptable"]]; q3[p] = dict(acceptable_designs=len(acc), of=len(DESIGNS), min_cost={n: min((cost(d, cm) for d in acc), default=None) for n, cm in COSTS.items()},
                                                                            cheapest={n: next((list(d) for d in sorted(acc, key=lambda d: cost(d, cm))[:1]), None) for n, cm in COSTS.items()})
    res["Q3_policy_comparison"] = q3
    # Q2 joint vs sequential, per policy and weighting
    def accept(d, p): return T[(d, p)]["acceptable"]
    def vals(var): return {"pads": PADS, "chargers": CHG, "grid": GRID, "store": STORE}[var]
    def cost_of_var(var, v, cm):
        d = list(MAXD); idx = {"chargers": 0, "pads": 1, "grid": 2, "store": 3}[var]; z = [4, 4, 4.0, (0.0, 0.0)]; z[idx] = v; zz = list(z)
        return cm.capital(ResourceSpec(zz[0] if idx == 0 else 1, zz[2] if idx == 2 else 0.5, zz[3][0] if idx == 3 else 0.0, zz[3][1] if idx == 3 else 0.0, zz[1] if idx == 1 else 1)) - cm.capital(ResourceSpec(1, 0.5, 0.0, 0.0, 1)) 
    def sequential(order, p, cm):
        cur = dict(zip(["chargers", "pads", "grid", "store"], MAXD)); flags = []
        for var in order:
            chosen = None
            for v in sorted(vals(var), key=lambda v: cost_of_var(var, v, cm)):
                t = dict(cur); t[var] = v; dd = (t["chargers"], t["pads"], t["grid"], t["store"])
                if accept(dd, p): chosen = v; break
            if chosen is None: chosen = max(vals(var), key=lambda v: cost_of_var(var, v, cm)); flags.append(f"{var}: nothing acceptable at this stage, kept maximum")
            cur[var] = chosen
        dd = (cur["chargers"], cur["pads"], cur["grid"], cur["store"]); return dd, accept(dd, p), flags
    q2 = {}
    for p in POLICIES:
        for wn, cm in COSTS.items():
            acc = [d for d in DESIGNS if accept(d, p)]; joint = min(acc, key=lambda d: cost(d, cm)) if acc else None
            sa, oka, fa = sequential(["pads", "chargers", "grid", "store"], p, cm); sb, okb, fb = sequential(["store", "grid", "chargers", "pads"], p, cm)
            q2[f"{p}|{wn}"] = dict(joint=dict(design=list(joint) if joint else None, cost=cost(joint, cm) if joint else None), sequential_pads_first=dict(design=list(sa), cost=cost(sa, cm), acceptable=oka, flags=fa),
                                   sequential_storage_first=dict(design=list(sb), cost=cost(sb, cm), acceptable=okb, flags=fb))
    res["Q2_joint_vs_sequential"] = q2
    # Q1 congestion migration around BASE (fcfs and least_laxity)
    q1 = {}
    for p in ("fcfs", "least_laxity"):
        rows = []
        for var, idx, values in (("pads", 1, PADS), ("chargers", 0, CHG), ("grid", 2, GRID), ("storage", 3, STORE)):
            for v in values:
                d = list(BASE); d[idx] = v; d = tuple(d); s = T[(d, p)]; binding = []
                if not s["acceptable"]:
                    for rvar, ridx, rvals in (("pads", 1, PADS), ("chargers", 0, CHG), ("grid", 2, GRID), ("storage", 3, STORE)):
                        e = list(d); e[ridx] = max(rvals, key=(lambda x: x[0]) if rvar == "storage" else None) if rvar == "storage" else max(rvals)
                        if T[(tuple(e), p)]["acceptable"]: binding.append(rvar)
                rows.append(dict(vary=var, value=v if var != "storage" else list(v), design=list(d), pass_rate_feasible=s["pass_rate_feasible"], acceptable=s["acceptable"], single_relaxation_fixes=binding if not s["acceptable"] else None))
        q1[p] = rows
    res["Q1_congestion_migration_around_baseline"] = dict(baseline=list(BASE), rows=q1)
    res["baseline_design"] = {p: T[(BASE, p)] for p in POLICIES}; res["max_design"] = {p: T[(MAXD, p)] for p in POLICIES}
    res["acceptable_designs_by_policy"] = {p: [list(d) for d in DESIGNS if T[(d, p)]["acceptable"]] for p in POLICIES}
    save("train", res); return res

# ---------------------------------------------------------------- exact (MILP) benchmark on small instances
def milp_feasible(d, sc, time_limit=30.0):
    import numpy as np
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import lil_matrix
    ch, pads, g, (mwh, dis) = d; n = len(sc.arrivals); dt = int(sc.dt_min); h = dt / 60.0; KW = E.CHARGER_KW; T = int(OBJ.max_finish_min // dt); end = sc.disruption_start + sc.duration
    arr, en = sc.arrivals, sc.energy_kwh; dl = [min(a + e / KW * 60 + 45.0, OBJ.max_finish_min) for a, e in zip(arr, en)]
    tn = int(math.ceil(sc.turnaround_min / dt)); idx = {}
    def var(name, *k):
        key = (name,) + k
        if key not in idx: idx[key] = len(idx)
        return idx[key]
    for i in range(n):
        for t in range(T):
            for nm in ("z", "p", "s", "f"): var(nm, i, t)
    for t in range(T): var("b", t)
    N = len(idx); lo = np.zeros(N); hi = np.ones(N); integ = np.zeros(N)
    rows = []; lb = []; ub = []
    def con(coefs, l, u): rows.append(coefs); lb.append(l); ub.append(u)
    for i in range(n):
        for t in range(T):
            hi[var("p", i, t)] = KW
            if (t + 1) * dt <= arr[i] + 1e-9: hi[var("z", i, t)] = 0; hi[var("p", i, t)] = 0
            for nm in ("z", "s", "f"): integ[var(nm, i, t)] = 1
            con({var("p", i, t): 1, var("z", i, t): -KW}, -np.inf, 0)                                         # power only if a charger is used
            con({var("s", i, t): 1, var("z", i, t): -1}, 0, np.inf)                                           # started by t once charging at t
            if t: con({var("s", i, t): 1, var("s", i, t - 1): -1}, 0, np.inf); con({var("f", i, t): 1, var("f", i, t - 1): -1}, 0, np.inf)
            cum = {var("p", i, tau): h for tau in range(t + 1)}; cum[var("f", i, t)] = -en[i]; con(cum, 0, np.inf)    # f=1 only once the aircraft has all its energy
        T_i = int(dl[i] // dt) - 1; con({var("f", i, T_i): 1}, 1, 1)                                           # finished by the deadline (end of step T_i)
        w = int((arr[i] + 45.0) // dt); con({var("z", i, t): 1 for t in range(int(arr[i] // dt), min(T, w + 1))}, 1, np.inf)   # initial wait <= 45
    for t in range(T):
        disr = sc.disruption_enabled and sc.disruption_start <= t * dt + dt / 2 < end; cap = g * 1000 * (sc.remaining if disr else 1.0); k = ch - (sc.lost_chargers if disr else 0)
        hi[var("b", t)] = dis * 1000 if disr else 0.0
        con({var("z", i, t): 1 for i in range(n)}, -np.inf, max(0, k))
        c = {var("p", i, t): 1 for i in range(n)}; c[var("b", t)] = -1; con(c, -np.inf, cap)
        occ = {}
        for i in range(n):
            occ[var("s", i, t)] = 1
            if t - tn - 1 >= 0 and tn >= 0: occ[var("f", i, t - tn - 1)] = occ.get(var("f", i, t - tn - 1), 0) - 1       # pad released after the turnaround
        con(occ, -np.inf, pads)
    pool = mwh * 1000 * (sc.soc0 - sc.soc_min) * sc.efficiency; con({var("b", t): h for t in range(T)}, -np.inf, pool)
    A = lil_matrix((len(rows), N))
    for r, cf in enumerate(rows):
        for j, v in cf.items(): A[r, j] = v
    res = milp(c=np.zeros(N), constraints=LinearConstraint(A.tocsr(), lb, ub), integrality=integ, bounds=Bounds(lo, hi), options=dict(time_limit=time_limit))
    return {0: "feasible", 2: "infeasible", 1: "unknown"}.get(res.status, "unknown") if res.status != 1 else ("feasible" if res.x is not None else "unknown")

def stage_milp_hard():
    """POST-HOC (added after the pre-registered 8-aircraft MILP set turned out non-discriminating: all 24 feasible and every heuristic passed). 12 aircraft, tight designs; fixed in this function before running."""
    out = []; designs = [(6, 4, 4.0, (2.0, 2.0)), (8, 4, 4.0, (2.0, 2.0)), (6, 6, 4.0, (2.0, 2.0))]
    conds = [dict(interval=4, remaining=.25, duration=120, start=30, turnaround=10, eff=1.0, soc0=1.0, lost=2), dict(interval=4, remaining=.5, duration=120, start=30, turnaround=10, eff=.9, soc0=.8, lost=1),
             dict(interval=4, remaining=.25, duration=60, start=30, turnaround=15, eff=1.0, soc0=1.0, lost=0), dict(interval=4, remaining=.75, duration=120, start=60, turnaround=10, eff=.9, soc0=1.0, lost=2)]; t0 = time.time()
    for d in designs:
        for ci, c in enumerate(conds):
            for seed in (1001, 1002):
                sc = scenario(c, seed, n=12); ts = time.time(); m = milp_feasible(d, sc, 25.0); secs = round(time.time() - ts, 1)
                heur = {p: L.passes(OBJ, E.run(design_obj(d), sc, POLICIES[p](), deadline_slack_min=45.0)) for p in POLICIES}
                out.append(dict(design=list(d), condition=c, seed=seed, milp=m, milp_seconds=secs, heuristics_pass=heur, bound_infeasible=L.energy_bound(SPEC, ResourceSpec(24, d[2], d[3][0], d[3][1]), sc)['infeasible'])); print(d, ci, seed, m, heur, flush=True)
    summ_ = {m: sum(1 for o in out if o['milp'] == m) for m in ('feasible', 'infeasible', 'unknown')}; gap = [o for o in out if o['milp'] == 'feasible' and not any(o['heuristics_pass'].values())]
    save('milp_hard_posthoc', dict(note='POST-HOC set, 12 aircraft. MILP as in `milp`. unknown = time limit.', instances=out, summary=summ_, feasible_but_no_heuristic_passes=len(gap), total_seconds=round(time.time() - t0, 1)))

def stage_milp():
    out = []; r = random.Random(11); designs = [(8, 4, 4.0, (2.0, 2.0)), (8, 6, 6.0, (2.0, 2.0)), (6, 6, 6.0, (2.0, 2.0)), (8, 4, 6.0, (0.0, 0.0)), (10, 6, 4.0, (3.0, 2.0)), (6, 4, 4.0, (2.0, 2.0))]
    conds = sample(LEVELS, 8, 5); t0 = time.time()
    for d in designs:
        for c in conds[:4]:
            seed = r.randrange(1000, 2000); sc = scenario(c, seed, n=8); ts = time.time(); m = milp_feasible(d, sc); secs = round(time.time() - ts, 1)
            heur = {p: L.passes(OBJ, E.run(design_obj(d), sc, POLICIES[p](), deadline_slack_min=45.0)) for p in POLICIES}
            out.append(dict(design=list(d), condition=c, seed=seed, milp=m, milp_seconds=secs, heuristics_pass=heur, bound_infeasible=L.energy_bound(SPEC, ResourceSpec(24, d[2], d[3][0], d[3][1]), sc)["infeasible"]))
            print(out[-1]["design"], m, heur, flush=True)
    summ_ = {m: sum(1 for o in out if o["milp"] == m) for m in ("feasible", "infeasible", "unknown")}
    gap = [o for o in out if o["milp"] == "feasible" and not any(o["heuristics_pass"].values())]
    save("milp", dict(note="MILP: whole-charger binaries, divisible power per aircraft, pad occupancy until finish+turnaround (aircraft may wait OFF the pad, which is more favourable than the engine's pad queue), 8 aircraft. NOT OR-Tools CP-SAT (unavailable offline). 'unknown' = time limit, never read as infeasible.",
                      instances=out, summary=summ_, feasible_but_no_heuristic_passes=len(gap), total_seconds=round(time.time() - t0, 1)))

# ---------------------------------------------------------------- final validation (once)
def stage_validate():
    if VAL_FLAG.exists(): sys.exit("validation already used; refusing to look at the held-out set twice")
    tr = json.loads(OUT.read_text())["train"]; picks = {}
    for k, v in tr["Q2_joint_vs_sequential"].items():
        p, wn = k.split("|")
        if wn != "default": continue
        for nm in ("joint", "sequential_pads_first", "sequential_storage_first"):
            d = v[nm]["design"]
            if d: picks[f"{nm}|{p}"] = (tuple(d[:3]) + (tuple(d[3]),), p)
    picks["baseline|fcfs"] = (BASE, "fcfs"); picks["max_design|fcfs"] = (MAXD, "fcfs"); picks["max_design|joint_ll_edf"] = (MAXD, "joint_ll_edf")
    res = {}
    for name, (d, p) in picks.items():
        rs, inf = evaluate(d, p, VAL_C, VAL_SEEDS); res[name] = dict(design=list(d), policy=p, cost_default=cost(d, COSTS["default"]), **summ(rs, inf))
    VAL_FLAG.write_text(json.dumps(dict(used=True, at=time.strftime("%Y-%m-%d %H:%M:%S"), picks=list(picks))))
    save("validation", dict(conditions=VAL_C, seeds=VAL_SEEDS, selected_from="training only", rows=res))

if __name__ == "__main__":
    st = sys.argv[1] if len(sys.argv) > 1 else "all"
    if st in ("train", "all"): r = stage_train(); print("train done", r["seconds"], "s", r["total_runs"], "runs")
    if st in ("milp", "all"): stage_milp()
    if st == "milp_hard": stage_milp_hard()
    if st in ("validate", "all"): stage_validate()
