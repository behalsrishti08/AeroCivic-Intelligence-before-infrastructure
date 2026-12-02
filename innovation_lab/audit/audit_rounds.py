"""Audit of the Round 1-5 artifacts. Run from innovation_lab/:  python3 audit/audit_rounds.py [stage]   (stages: repro, counts, pareto, holdout, interruptions, sensitivity, all)
Originals are never modified: they are run from a temporary copy and compared byte for byte with the supplied JSON. Results go to audit/audit_results.json (merged by stage).

PRE-REGISTERED PERTURBATIONS (fixed here, before any sensitivity result was seen; every outcome is reported, failures included):
  dt1            time step 1 min instead of 5
  eff90, eff80   battery discharge efficiency 0.9 / 0.8
  reserve20      20% of storage held in reserve (unusable)
  soc50          battery only 50% full when the disruption starts
  energy_var     aircraft energy drawn from {200, 250, 300} kWh (dt 1 min)
  start0/60/120/240   disruption begins at minute 0/60/120/240 instead of 30
  severe         grid remaining 0.0 or 0.1 instead of 0.25/0.5/0.75
  long           duration 180 or 240 min instead of 60/120
  lost3          three chargers unavailable during the disruption
  surge          arrival interval 3 or 2 min (heavier demand than the 4-6 min search envelope)
  realistic      dt 1, efficiency 0.9, 10% reserve, 90% initial charge, energy {200,250,300}
Seeds for the audit: 300..319 (not used by the original search 0..9 or the original hold-out 100..119). Seeds 200..219 are reserved, untouched, for Round 6 validation.
"""
import hashlib, itertools, json, os, subprocess, sys, tempfile, shutil, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "engine")); sys.path.insert(0, str(ROOT / "rounds1_5"))
import sim_engine as E
OUT = HERE / "audit_results.json"
CONDS = list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [0, 1, 2]))
SPACE5 = list(itertools.product(range(6, 11), [4, 5, 6, 7], range(5), [1, 2, 3, 4]))
NAMED = {"original_7_4_2_1": (7, 4, 2, 1), "round4_8_8_2_1": (8, 8, 2, 1), "round5A_8_4_3_2": (8, 4, 3, 2), "round5B_8_7_2_2": (8, 7, 2, 2)}
AUDIT_SEEDS = list(range(300, 320))

def save(k, v):
    d = json.loads(OUT.read_text()) if OUT.exists() else {}
    d[k] = v; OUT.write_text(json.dumps(d, indent=1, default=str))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dominated(q, r): return all(a <= b for a, b in zip(q, r)) and tuple(q) != tuple(r)
def frontier(items, key):
    return [r for r in items if not any(dominated(key(q), key(r)) for q in items)]

def stage_repro():
    ref = ROOT / "rounds1_5"; sums = dict(l.split()[::-1] for l in (ref / "SHA256SUMS.txt").read_text().splitlines() if l.strip()); res = {"hash_check": {}, "byte_identical": {}}
    for f, h in sums.items(): res["hash_check"][f] = (sha(ref / f) == h)
    tmp = Path(tempfile.mkdtemp())
    for f in ref.glob("*.py"): shutil.copy(f, tmp / f.name)
    for f, out in [("aerocivic_experiments.py", "round1_reproduced.json"), ("aerocivic_round2.py", None), ("aerocivic_round3.py", None), ("aerocivic_round4.py", None), ("aerocivic_round5.py", None)]:
        t0 = time.time(); r = subprocess.run([sys.executable, f], cwd=tmp, capture_output=True, text=True)
        if out: (tmp / out).write_text(r.stdout); target, refname = tmp / out, "aerocivic_experiment_results.json"
        else: refname = f.replace(".py", "_results.json"); target = tmp / refname
        res["byte_identical"][refname] = dict(identical=(target.exists() and sha(target) == sha(ref / refname)) if not out else json.loads(target.read_text()) == json.loads((ref / refname).read_text()), returncode=r.returncode, seconds=round(time.time() - t0, 1))
    save("reproduction", res); print(json.dumps(res, indent=1))

def stage_counts():
    r = lambda n: json.loads((ROOT / "rounds1_5" / n).read_text())
    r1, r2, r3, r4, r5 = r("aerocivic_experiment_results.json"), r("aerocivic_round2_results.json"), r("aerocivic_round3_results.json"), r("aerocivic_round4_results.json"), r("aerocivic_round5_results.json")
    c = {}
    cfg = [(p, ch, u) for p, ch, u in itertools.product(range(2, 7), range(2, 13), [.5, .75, 1])]; c["round1"] = dict(candidates_computed=len(cfg), reported=r1["genesis"]["candidates"], matching_computed=sum(1 for p, ch, u in cfg if ch >= p and ch * .5 * u <= 3 and p >= 4), matching_reported=r1["genesis"]["matching"], pareto_reported=len(r1["genesis"]["pareto"]),
                                                note="'candidates' is a hard-coded constant in the script; it equals the real product size (5x11x3=165), so it is correct, but it is not computed.")
    c["round2"] = dict(designs=r2["designs"], patterns=r2["patterns"], runs_reported=r2["runs"], runs_expected=len(r2["rows"]) * r2["patterns"] * 2, passing_reported=r2["passing"], passing_recount=sum(1 for x in r2["rows"] if x["passes"]), note="burst pattern has 30 arrivals, the others 24")
    c["round3"] = dict(rows=len(r3["rows"]), runs_reported=r3["runs"], runs_expected=len(r3["rows"]) * 10, designs=sorted({x["design"] for x in r3["rows"]}), combos_per_design=len(r3["rows"]) // 3)
    c["round4"] = dict(candidates=len(r4["rows"]), train_runs_reported=r4["train_runs"], train_runs_expected=len(r4["rows"]) * len(r4["conditions"]) * len(r4["train_seeds"]), holdout_runs_reported=r4["holdout_runs"], total=r4["train_runs"] + r4["holdout_runs"], feasible_recount=sum(1 for x in r4["rows"] if x["robust"] == len(r4["conditions"])), frontier=[x["design"] for x in r4["frontier"]])
    c["round5"] = dict(candidates=len(r5["rows"]), runs_reported=r5["runs"], runs_expected=(len(r5["rows"]) + 2) * 540 + len(r5["holdout"]) * 1080, feasible_reported=r5["feasible"], feasible_recount=sum(1 for x in r5["rows"] if x["passed"] == x["total"]), frontier=[x["design"] for x in r5["frontier"]],
                       heldout=[dict(design=x["design"], passed=x["passed"], total=x["total"], worst_wait=x["worst_wait"], worst_finish=x["worst_finish"]) for x in r5["holdout"]],
                       note="the Round 4 count 82,080 = 150 x 540 + 1 x 1080; the Round 5 count 219,240 = 402 x 540 + 2 x 1080 (the two extra designs are the original and the Round 4 design)")
    save("counts", c); print(json.dumps(c, indent=1))

def stage_pareto():
    r2, r4, r5 = (json.loads((ROOT / "rounds1_5" / n).read_text()) for n in ("aerocivic_round2_results.json", "aerocivic_round4_results.json", "aerocivic_round5_results.json")); res = {}
    f2 = [x for x in r2["rows"] if x["passes"]]; fr2 = frontier(f2, lambda x: (x["chargers"], x["grid_mw"], x["battery_mwh"])); res["round2"] = dict(feasible=len(f2), frontier_recomputed=[(x["chargers"], x["grid_mw"], x["battery_mwh"]) for x in fr2], frontier_reported=[(x["chargers"], x["grid_mw"], x["battery_mwh"]) for x in r2["pareto"]])
    f4 = [x for x in r4["rows"] if x["robust"] == len(r4["conditions"])]; fr4 = frontier(f4, lambda x: tuple(x["design"])); res["round4"] = dict(feasible=len(f4), frontier_recomputed=[x["design"] for x in fr4], frontier_reported=[x["design"] for x in r4["frontier"]])
    f5 = [x for x in r5["rows"] if x["passed"] == x["total"]]; fr5 = frontier(f5, lambda x: tuple(x["design"])); res["round5"] = dict(feasible=len(f5), frontier_recomputed=[x["design"] for x in fr5], frontier_reported=[x["design"] for x in r5["frontier"]],
                                                                                                                           dominance_rule="all four resources minimised equally (chargers, grid MW, storage MWh, discharge MW); no cost weights; a design is dominated only if another feasible design is <= in all four and different")
    # feasible designs near the frontier edge: how thin is the margin?
    res["round5"]["feasible_designs_sorted_by_grid"] = sorted([tuple(x["design"]) + (x["worst_wait"],) for x in f5])[:80]
    res["round5"]["search_space_edges"] = dict(grid_mw_tested=[4, 5, 6, 7], note="grid 3 and 8 MW were NOT in the Round 5 space; 4 MW is the lowest tested, so 'the minimum feasible grid' is a property of the search space, not a finding")
    res["round5"]["frontier_all_feasible_have_8_chargers"] = all(x["design"][0] == 8 for x in f5)
    res["round5"]["feasible_by_chargers"] = {str(k): sum(1 for x in f5 if x["design"][0] == k) for k in range(6, 11)}
    save("pareto", res); print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "feasible_designs_sorted_by_grid"} for k, v in res.items()}, indent=1))

def stage_holdout():
    # train seeds 0..9 vs hold-out 100..119: disjoint seeds, but SAME 54 conditions and the same generator. How different are the arrival patterns?
    def pat(i, s): return tuple(E.round35_scenario(*i, s).arrivals)
    res = {}; tr = {(c[0], pat(c, s)) for c in CONDS for s in range(10)}; ho = {(c[0], pat(c, s)) for c in CONDS for s in range(100, 120)}
    res["distinct_train_patterns"] = len(tr); res["distinct_holdout_patterns"] = len(ho); res["patterns_in_both"] = len(tr & ho)
    res["same_conditions_in_both"] = True
    res["what_hold_out_tests"] = "different random jitter of arrival times (each arrival shifted by -5, 0 or +5 min) on the SAME 54 disruption conditions. It does not test different disruption timing, severity beyond 0.25-0.75, durations beyond 60-120, battery state, aircraft energy variability or arrival rates outside 4-6 min."
    res["fixed_disruption_start_min"] = 30
    save("holdout_independence", res); print(json.dumps(res, indent=1))

def evalset(design, conds, seeds, **kw):
    out = []; n, g, b, p = design; D = E.Design(n, g, b, p)
    for c in conds:
        for s in seeds:
            interval, remaining, duration, lost = c[:4]; extra = dict(kw)
            sc = E.round35_scenario(interval, remaining, duration, lost, s, **{k: v for k, v in extra.items() if k not in ("vary_energy",)})
            if extra.get("vary_energy"): sc = E.varied_energy(sc, s)
            out.append(E.run(D, sc, E.FCFS()))
    return out
def summarize(rs):
    return dict(runs=len(rs), pass_original=sum(r.pass_original() for r in rs), pass_strict=sum(r.pass_strict() for r in rs), worst_wait=max(r.max_initial_wait for r in rs), worst_finish=max(r.finish for r in rs), worst_delay=round(max(r.max_delay for r in rs), 1),
                interrupted_runs=sum(1 for r in rs if r.interrupted_jobs > 0), max_interrupted_jobs=max(r.interrupted_jobs for r in rs), max_paused_job_steps=max(r.paused_job_steps for r in rs), max_unmet_kwh=round(max(r.unmet_kwh for r in rs), 1),
                incomplete_runs=sum(1 for r in rs if r.done < r.n), conservation_max_err=max(r.conservation_error_kwh for r in rs), soc_violations=sum(r.soc_violation for r in rs), power_violations=sum(r.power_violation for r in rs))

def stage_interruptions():
    res = {}
    for name, d in NAMED.items():
        res[name] = dict(search_seeds=summarize(evalset(d, CONDS, range(10))), original_holdout_seeds=summarize(evalset(d, CONDS, range(100, 120))))
    save("interruptions_baseline_metrics", res); print(json.dumps(res, indent=1))

PERTS = {
    "dt1": dict(conds=CONDS, kw=dict(dt_min=1)),
    "eff90": dict(conds=CONDS, kw=dict(efficiency=0.9)), "eff80": dict(conds=CONDS, kw=dict(efficiency=0.8)),
    "reserve20": dict(conds=CONDS, kw=dict(soc_min=0.2)), "soc50": dict(conds=CONDS, kw=dict(soc0=0.5)),
    "energy_var": dict(conds=CONDS, kw=dict(dt_min=1, vary_energy=True)),
    "start0": dict(conds=CONDS, kw=dict(disruption_start=0.0)), "start60": dict(conds=CONDS, kw=dict(disruption_start=60.0)), "start120": dict(conds=CONDS, kw=dict(disruption_start=120.0)), "start240": dict(conds=CONDS, kw=dict(disruption_start=240.0)),
    "severe": dict(conds=list(itertools.product([4, 5, 6], [0.0, 0.1], [60, 120], [0, 1, 2])), kw={}),
    "long": dict(conds=list(itertools.product([4, 5, 6], [.25, .5, .75], [180, 240], [0, 1, 2])), kw={}),
    "lost3": dict(conds=list(itertools.product([4, 5, 6], [.25, .5, .75], [60, 120], [3])), kw={}),
    "surge": dict(conds=list(itertools.product([2, 3], [.25, .5, .75], [60, 120], [0, 1, 2])), kw={}),
    "realistic": dict(conds=CONDS, kw=dict(dt_min=1, efficiency=0.9, soc_min=0.1, soc0=0.9, vary_energy=True)),
}
def stage_sensitivity(which=None, n_seeds=10):
    res = json.loads(OUT.read_text()).get("sensitivity", {}) if OUT.exists() else {}
    r5 = json.loads((ROOT / "rounds1_5" / "aerocivic_round5_results.json").read_text()); feas = [tuple(x["design"]) for x in r5["rows"] if x["passed"] == x["total"]]; seeds = AUDIT_SEEDS[:n_seeds]
    for pname in (which or PERTS):
        spec = PERTS[pname]; t0 = time.time(); allres = {}
        for d in feas:
            allres[str(d)] = summarize(evalset(d, spec["conds"], seeds, **spec["kw"]))
        named = {k: allres[str(v)] if str(v) in allres else summarize(evalset(v, spec["conds"], seeds, **spec["kw"])) for k, v in NAMED.items()}
        survive_original = sum(1 for v in allres.values() if v["pass_original"] == v["runs"]); survive_strict = sum(1 for v in allres.values() if v["pass_strict"] == v["runs"])
        res[pname] = dict(conditions=len(spec["conds"]), seeds=seeds, kw=spec["kw"], feasible_designs_tested=len(feas), survive_original_rule=survive_original, survive_strict_rule=survive_strict, named=named, seconds=round(time.time() - t0))
        save("sensitivity", res); print(pname, "survive original", survive_original, "of", len(feas), "strict", survive_strict, "| 5A", named["round5A_8_4_3_2"]["pass_original"], "/", named["round5A_8_4_3_2"]["runs"], "5B", named["round5B_8_7_2_2"]["pass_original"], "/", named["round5B_8_7_2_2"]["runs"], round(time.time() - t0), "s", flush=True)

if __name__ == "__main__":
    stg = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in [("repro", stage_repro), ("counts", stage_counts), ("pareto", stage_pareto), ("holdout", stage_holdout), ("interruptions", stage_interruptions)]:
        if stg in (name, "all"): fn()
    if stg == "sensitivity": stage_sensitivity(sys.argv[2].split(",") if len(sys.argv) > 2 else None)
