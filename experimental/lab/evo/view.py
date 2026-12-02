"""Answer-first view of an EvolutionReport for the interface and the Decision Passport. Pure restatement of computed fields: no new number is created here and no model is involved.
Every sentence is built from report fields; the tests check each number in the text against the report."""
from __future__ import annotations
from .contracts import *
from . import adapter as AD
from .loop import STRESSOR_TEXT
from . import sufficiency as SUF, policies_ext as PX
EVO_VER = "stress-1"
VERSION_TAG = "view-6"   # bump when summary wording or fields change: it is part of the stress cache identity

RESEARCH_NOTES = (   # static, reviewed statements from Rounds 1-7 (see docs/ROUND6_VALIDATION.md, ROUND7_RESULTS.md); all synthetic
    "Waiting time to START charging is not enough: an aircraft can start on time and still finish late after being paused, so this test also checks each aircraft's total delay.",
    "Adding one resource can move the bottleneck: in the research simulations, adding landing pads made the grid the limit, and adding grid made the pads the limit.",
    "Passing the conditions a design was tuned on did not guarantee passing new ones: in the research, designs that were fully acceptable on training conditions passed only 92-93% of new-condition runs; only the all-maximum design passed every one.",
    "A smarter schedule cannot create energy: in some conditions no schedule can meet the deadlines with the energy available, and the engine says so with the bound instead of trying harder.",
    "These are synthetic simulations, not measured operations, and say nothing about real costs, regulatory approval or universal resilience.")

def _pct(x): return f"{round(x * 100, 1):g}%"
def _fmt(c: dict):
    parts = []
    for k, v in (c or {}).items():
        parts.append(f"schedule by '{v}' ({PX.POLICY_TEXT.get(v, v)})" if k == "policy" else f"{v} landing pads" if k == "pads" else f"{v} chargers" if k == "chargers" else f"grid capacity {v:g} MW" if k == "grid_mw" else f"storage {v * 1000:g} kWh" if k == "battery_mwh" else f"storage power {v * 1000:g} kW" if k == "discharge_mw" else f"{k} {v}")
    return ", ".join(parts)


KIND_TEXT = {"energy_infeasible_in_window": "not enough energy before the deadlines", "pad_bound": "landing pads", "policy_limited": "charging order", "incomplete_energy": "energy not delivered in time", "resource_limited": "not identified", "passes": "none"}
NEXT_BY_KIND = {   # what the user can investigate next, per diagnosis kind; each maps to a contextual action the interface can offer (no number is invented here)
    "energy_infeasible_in_window": dict(label="Ask what grid capacity or storage could be available", ask="What grid capacity and storage would this site need so the failing conditions are no longer provably short of energy?"),
    "pad_bound": dict(label="Test more landing pads or faster turnaround", ask="Which condition fails because of landing pads, and what pad count or turnaround would the simulation test?"),
    "policy_limited": dict(label="Compare charging orders", ask="Which charging order passes the failing conditions, and what are its trade-offs?"),
    "incomplete_energy": dict(label="Review energy per charge and storage", ask="Why are some aircraft not fully charged in the failing conditions?"),
    "resource_limited": dict(label="Review demand and the rule", ask="No single resource explains the failures; what demand or delay-rule assumptions should be reviewed?"),
}
def _cond(key):
    i, r, d, l = key.split("|")
    return dict(interval_min=float(i[1:]), grid_remaining=float(r[1:]), duration_min=float(d[1:]), chargers_lost=int(l[1:]))
def _cond_text(c):
    if c["grid_remaining"] >= 1: return f"Normal day, aircraft every {c['interval_min']:g} min"
    return f"Outage {c['duration_min']:g} min, grid at {round(c['grid_remaining'] * 100):g}%, {c['chargers_lost']} charger(s) out, aircraft every {c['interval_min']:g} min"
def breaking_points(rep):
    """Every number is a tested result. 'by_axis' only aggregates tested conditions per value; nothing is interpolated between tested values."""
    dg = {d.condition: d for d in rep.diagnoses}; rows = []
    for k, m in rep.baseline_by_condition.items():
        c = _cond(k); d = dg.get(k); sev = "met" if m.pass_rate == 1.0 else ("partly" if m.pass_rate > 0 else "failed")
        rows.append(dict(condition=k, label=_cond_text(c), axes=c, pass_rate=m.pass_rate, passed=m.passed, runs=m.runs, worst_delay_min=m.worst_completion_delay_min, severity=sev,
                         kind=d.kind if d else None, limiting=KIND_TEXT.get(d.kind) if d else None, proven_infeasible=bool(d and d.proven_infeasible), mechanism=d.mechanism if d else None))
    order = {"failed": 0, "partly": 1, "met": 2}; rows.sort(key=lambda r: (order[r["severity"]], r["pass_rate"], -r["worst_delay_min"]))
    by_axis = {}
    for ax, nm in (("interval_min", "Aircraft arrive every (min)"), ("grid_remaining", "Grid supply kept during outage"), ("duration_min", "Outage length (min)"), ("chargers_lost", "Chargers out")):
        g = {}
        for r in rows:
            v = r["axes"][ax]; a = g.setdefault(v, [0, 0, 0]); a[0] += r["passed"]; a[1] += r["runs"]; a[2] += 1
        by_axis[ax] = dict(name=nm, values=[dict(value=v, passed=a[0], runs=a[1], conditions=a[2]) for v, a in sorted(g.items())])
    kinds = []
    for r in rows:
        if r["kind"] and r["kind"] != "passes" and r["kind"] not in kinds: kinds.append(r["kind"])
    nxt = [dict(kind=k, count=sum(1 for r in rows if r["kind"] == k), **NEXT_BY_KIND[k]) for k in kinds if k in NEXT_BY_KIND]
    fails = [r for r in rows if r["severity"] != "met"]
    return dict(rows=rows, by_axis=by_axis, failing=len(fails), tested=len(rows), next=nxt,
                note="Each row is a tested condition. Aggregates group the tested conditions by one setting; values between tested settings were not run and are not estimated.")

def summarize(rep: EvolutionReport, interp: dict = None) -> dict:
    sp = rep.scenario; b = rep.baseline; delay = sp.objective.max_completion_delay_min; rule = f"every aircraft finishing within {delay:g} minutes of its ideal charge time" if delay is not None else "every aircraft starting within the allowed wait"
    normal = [m for k, m in rep.baseline_by_condition.items() if k.split("|")[1] == "r1"]; outage = [m for k, m in rep.baseline_by_condition.items() if k.split("|")[1] != "r1"]
    np_ = (sum(m.passed for m in normal), sum(m.runs for m in normal)); op_ = (sum(m.passed for m in outage), sum(m.runs for m in outage))
    inf = [d for d in rep.diagnoses if d.proven_infeasible]; bott = rep.bottlenecks; top = max(bott.items(), key=lambda kv: kv[1]["gain"]) if bott else None
    if b.pass_rate == 1.0: direct = f"Your design met the rule ({rule}) in all {b.runs} simulated runs, normal days and outages."
    else:
        direct = f"Your design met the rule ({rule}) in {b.passed} of {b.runs} simulated runs ({_pct(b.pass_rate)})."
        if np_[1]: direct += f" On normal days (no outage): {np_[0]} of {np_[1]}. During outages: {op_[0]} of {op_[1]}."
    def pick(part):
        best = max(((k, x[part]) for k, x in bott.items() if x[part]["gain"] not in (None, 0) and k != "everything at once"), key=lambda kv: kv[1]["gain"], default=None); return best
    lim = None
    if bott:
        lim = dict(normal_day=None, outage=None, statements=[])
        for part, label in (("normal_day", "On a normal day (no outage)"), ("outage", "During an outage")):
            base_rate = next(iter(bott.values()))[part]["baseline"]
            if base_rate is None or base_rate == 1.0: continue
            best = pick(part)
            if best and best[1]["gain"] > 0:
                lim[part] = dict(resource=best[0], pass_rate_if_relaxed=best[1]["pass_rate"], baseline_pass_rate=base_rate, relaxed_design=bott[best[0]]["relaxed_design"])
                lim["statements"].append(f"{label}, the resource whose relief helps most is {best[0]}: relaxing only that raises the pass rate from {_pct(base_rate)} to {_pct(best[1]['pass_rate'])} in this simulation" + (" (not 100%: once it is relieved, another resource limits)." if best[1]["pass_rate"] < 1.0 else "."))
            else: lim["statements"].append(f"{label}, no single resource relaxed alone changes the pass rate: the shortfall is shared between resources or set by the energy available.")
        ev = bott.get("everything at once")
        if ev: lim["everything_relaxed"] = dict(pass_rate=ev["pass_rate"], relaxed_design=ev["relaxed_design"]); lim["statements"].append(f"With every resource relieved at once the pass rate would be {_pct(ev['pass_rate'])} in this simulation.")
        lim["statement"] = " ".join(lim["statements"]); lim["resource"] = (lim["outage"] or lim["normal_day"] or {}).get("resource") if (lim["outage"] or lim["normal_day"]) else None
    infeas = None
    if inf:
        sf = [(e.value) for d in inf for e in d.evidence if e.metric in ("shortfall_kwh_min", "shortfall_kwh_max")]
        infeas = dict(conditions=[d.condition for d in inf], count=len(inf), of=len(rep.scenario.conditions), shortfall_kwh_min=min(sf), shortfall_kwh_max=max(sf),
                      statement=f"In {len(inf)} of {len(rep.scenario.conditions)} test conditions no schedule can meet the rule with these resources: even with perfect foresight the energy available before the deadlines falls short by {min(sf):g} to {max(sf):g} kWh. Better scheduling cannot fix that; more energy (grid, storage) or a looser rule can.")
    val = {v.candidate_id: v for v in rep.validation}; alts = []
    for c in rep.candidates:
        r = rep.retest.get(c.id); p = next((x for x in rep.pareto if x.candidate_id == c.id), None); v = val.get(c.id)
        alts.append(dict(id=c.id, kind=c.kind, changes=c.changes, description=_fmt(c.changes), rationale=c.rationale, hypothetical_capital_delta=c.hypothetical_capital_delta, retest_pass_rate=r.pass_rate if r else None,
                         retest_worst_delay_min=r.worst_completion_delay_min if r else None, dominated=bool(p and p.dominated), held_out=dict(pass_rate=v.metrics.pass_rate, passed=v.metrics.passed, runs=v.metrics.runs, worst_delay_min=v.metrics.worst_completion_delay_min) if v else None,
                         meets_rule_on_held_out=bool(v and v.metrics.pass_rate == 1.0), split=(rep.splits or {}).get(c.id, {}), from_diagnoses=list(c.from_diagnoses), scenario_changes=AD.scenario_changes(dict(changes=c.changes))))
    base_val = val.get("baseline"); base_ho = base_val.metrics.pass_rate if base_val else None
    for a in alts:   # outcome is a label of what was measured, never a recommendation: only a held-out result can make it 'meets_rule' or 'improved'
        ho = (a["held_out"] or {}).get("pass_rate")
        if ho is not None: a["outcome"] = "meets_rule" if ho == 1.0 else ("improved" if ho > (base_ho if base_ho is not None else b.pass_rate) + 1e-9 else "no_improvement")
        else: a["outcome"] = "not_verified" if (a["retest_pass_rate"] or 0) > b.pass_rate + 1e-9 else "no_improvement"
    for a in alts:   # where each alternative came from, stated plainly; "user-selected" is only ever set by the page after a person confirms a change
        combo = isinstance(a.get("changes"), dict) and len(a["changes"]) > 1; comp = combo and str(a.get("rationale", "")).startswith("Complementary pair")
        a["origin"] = dict(source="Generated by the engine from a diagnosed limit" + (" (a charging-order change and an equipment change, tested together)" if a["kind"] == "joint" else " (a charging-order change only; no equipment)" if a["kind"] == "policy" else" (a pair of resources that depend on each other, tested together even though neither may help alone)" if comp else " (a combination of changes that each helped alone)" if combo else " (a single change)"), status="simulation-confirmed" if a["outcome"] in ("meets_rule", "improved") else ("illustrative, not confirmed on new conditions" if a["outcome"] == "not_verified" else "illustrative, did not help"))
    alts.sort(key=lambda a: ({"meets_rule": 0, "improved": 1, "not_verified": 2, "no_improvement": 3}[a["outcome"]], -(a["held_out"] or {}).get("pass_rate", -1), -a["retest_pass_rate"], a["hypothetical_capital_delta"]))
    n_ok = sum(1 for a in alts if a["meets_rule_on_held_out"]); n_better = sum(1 for a in alts if a["outcome"] in ("meets_rule", "improved"))
    why = []
    if b.pass_rate_initial_wait_only != b.pass_rate: why.append(f"Judged only by how long aircraft wait to start charging, the same runs would look better ({_pct(b.pass_rate_initial_wait_only)} instead of {_pct(b.pass_rate)}); the stricter rule also counts pauses after charging starts.")
    if alts: why.append(f"{len(alts)} alternative configuration(s) were tried on the same conditions; {n_ok} passed every held-out run (new conditions and new random seeds)." if any(a['held_out'] for a in alts) else f"{len(alts)} alternative configuration(s) were tried on the same conditions; none reached the held-out check.")
    stress = [dict(name=k, description=STRESSOR_TEXT.get(k, k), pass_rate=m.pass_rate, passed=m.passed, runs=m.runs, worst_delay_min=m.worst_completion_delay_min) for k, m in rep.challenge.items()]
    split = dict(normal=dict(passed=np_[0], runs=np_[1]), outage=dict(passed=op_[0], runs=op_[1]))
    verdict = dict(status="meets_rule" if b.pass_rate == 1.0 else ("partly" if b.pass_rate > 0 else "does_not_meet"),
                   headline=("Your design met the rule in every tested run." if b.pass_rate == 1.0 else f"Your design met the rule in {_pct(b.pass_rate)} of tested runs." if b.pass_rate > 0 else "Your design did not meet the rule in any tested run."),
                   alternatives_tried=len(alts), alternatives_better=n_better, alternatives_meeting_rule=n_ok)
    steps = []
    if infeas: steps.append(dict(text=f"Ask the serving utility what capacity and storage could be available: in {infeas['count']} of {infeas['of']} tested conditions even perfect scheduling is {infeas['shortfall_kwh_min']:g} to {infeas['shortfall_kwh_max']:g} kWh short.", because="infeasibility"))
    ev = (lim or {}).get("everything_relaxed")
    if ev and ev["pass_rate"] < 1.0: steps.append(dict(text=f"Relieving every resource at once still met the rule in only {_pct(ev['pass_rate'])} of runs, so review the demand and the rule as well: arrival rate, energy per charge and the allowed delay.", because="limiting_resource.everything_relaxed"))
    kinds = {d.kind for d in rep.diagnoses}
    if "policy_limited" in kinds: steps.append(dict(text="In some conditions energy is available but the charging order is the problem: compare charging orders in the advanced settings.", because="diagnoses.policy_limited"))
    if "pad_bound" in kinds: steps.append(dict(text="In some conditions landing-pad capacity, not energy, is what runs out: review pad count and aircraft turnaround time.", because="diagnoses.pad_bound"))
    if n_better == 0 and alts: steps.append(dict(text=f"None of the {len(alts)} alternatives tried improved on your design, so no change is suggested here. Combined or larger changes than those tested were not explored; a qualified engineer should review the design before anything is chosen.", because="alternatives.outcome"))
    steps.append(dict(text=f"Check the demand assumptions behind this result: aircraft arriving every {interp['arrival_interval_min']['value']:g} min ({interp['arrival_interval_min']['source']})." if interp and interp.get("arrival_interval_min") else "Check the demand assumptions behind this result: how often aircraft arrive and how much energy each charge needs.", because="interpretation"))
    pc = dict(rep.policy_comparison or {})
    if pc.get("rows"):
        pc["rows"] = [dict(r, label=PX.POLICY_TEXT.get(r["policy"], r["policy"]), product_only=r["policy"] in PX.PRODUCT_ONLY) for r in pc["rows"]]
        pc["note"] = ("Every charging order was run on your equipment with the same conditions and the same random seeds. 'Only this' counts runs where this order met the rule and yours did not; "
                      "'only yours' the reverse. These are counts over a designed set of conditions, not a statistical sample, so no confidence interval is given. Orders marked 'added in the product' "
                      "are checked by product tests only and were not part of the Round 6-7 research validation. Learned (reinforcement-learning) policies are research only and are not offered.")
    suff = SUF.from_report(rep, _fmt, f"every aircraft finishing within {delay:g} min of its ideal charge time and the last by minute {sp.objective.max_finish_min:g}" if delay is not None else "every aircraft starting within the allowed wait")
    return dict(kind="stress_test", version=EVO_VER, **({"protocol": "v2"} if getattr(sp, "protocol", "v1") == "v2" else {}), policy_comparison=pc, sufficiency=suff, demand_mix=getattr(sp, "demand_mix", "uniform"), verdict=verdict, split=split, next_steps=steps[:5], direct_answer=direct, limiting_resource=lim, infeasibility=infeas, why_it_matters=why, interpretation=interp, stress=stress, alternatives=alts, baseline=b.to_dict(),
                baseline_held_out=(dict(pass_rate=base_val.metrics.pass_rate, passed=base_val.metrics.passed, runs=base_val.metrics.runs) if base_val else None),
                breaking_points=breaking_points(rep), baseline_split=(rep.splits or {}).get('baseline', {}),
                conditions=[dict(condition=k, pass_rate=m.pass_rate, passed=m.passed, runs=m.runs, worst_delay_min=m.worst_completion_delay_min) for k, m in rep.baseline_by_condition.items()],
                diagnoses=[dict(id=d.id, condition=d.condition, kind=d.kind, binding_constraint=d.binding_constraint, mechanism=d.mechanism, proven_infeasible=d.proven_infeasible, evidence=[{k: v for k, v in e.to_dict().items() if not (k == "condition" and v == d.condition)} for e in d.evidence]) for d in rep.diagnoses],   # a ref without "condition" is about the diagnosis's own condition (kept compact: the cached result is size-limited)
                limitations=list(rep.limitations), research_notes=list(RESEARCH_NOTES), external_verification_required=list(rep.external_verification_required), assumptions=list(rep.assumptions),
                reproducibility=dict(rep.reproducibility.to_dict(), result_digest=rep.result_digest()), events=list(rep.events), explanation=rep.explanation, cost_units="hypothetical (not currency)",
                determination="This is a simulation-based planning aid. It is not an engineering design, a compliance finding, an approval, or a prediction of real-world performance.")


def passport_items(s: dict) -> list:
    """Items for the Decision Passport (same {basis, text} shape the passport already uses)."""
    items = [dict(basis="calculated", tool="stress_test", text=s["direct_answer"])]
    if s.get("limiting_resource"): items.append(dict(basis="calculated", tool="stress_test", text=s["limiting_resource"]["statement"]))
    if s.get("infeasibility"): items.append(dict(basis="calculated", tool="stress_test", text=s["infeasibility"]["statement"]))
    for a in s["alternatives"][:5]: items.append(dict(basis="calculated", tool="stress_test", text=f"Alternative {a['id']}: {a['description']}. Retest pass rate {_pct(a['retest_pass_rate'])}" + (f"; held-out {a['held_out']['passed']}/{a['held_out']['runs']}" if a["held_out"] else "; not held-out tested") + f"; outcome: {a['outcome'].replace('_', ' ')}" + f"; hypothetical capital change {a['hypothetical_capital_delta']:+g} units."))
    items += [dict(basis="gap", text=t) for t in s["limitations"]]
    items += [dict(basis="external_verification", text=t) for t in s["external_verification_required"]]
    items.append(dict(basis="stated", text=f"Reproducibility: spec {s['reproducibility']['spec_digest'][:12]}, engine {s['reproducibility']['engine_digest'][:12]}, result {s['reproducibility']['result_digest'][:12]}, {s['reproducibility']['total_runs']} runs."))
    return items

def passport_markdown(s: dict) -> str:
    L = ["## Design investigation (simulation)", "", f"_{s['determination']}_", ""] + [f"- [{i['basis']}] {i['text']}" for i in passport_items(s)] + ["", "### What the research showed (synthetic)"] + [f"- {t}" for t in s["research_notes"]]
    return "\n".join(L) + "\n"
