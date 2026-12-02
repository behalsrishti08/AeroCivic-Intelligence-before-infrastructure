"""Intelligence sufficiency: is a tested charging-order change enough, is equipment needed, or is the evidence not there yet? Computed ONLY from results that were actually run.
Held-out results decide 'meets' and 'improves' (new conditions and new seeds, run once). The label always speaks about what was TESTED; it never claims that no possible policy or design works.
Precedence (codes are mutually exclusive): baseline_meets > not_enough_evidence (nothing tested) > policy_meets > equipment_or_joint_meets > policy_improves_not_enough > none_tested_meets."""
from __future__ import annotations
CODES = ("baseline_meets", "policy_meets", "equipment_or_joint_meets", "policy_improves_not_enough", "none_tested_meets", "not_enough_evidence")
TITLE = {"baseline_meets": "Your design is enough in what was tested", "policy_meets": "A charging-order change alone was enough in what was tested",
         "equipment_or_joint_meets": "Equipment changes were needed in what was tested", "policy_improves_not_enough": "A charging-order change helps but was not enough",
         "none_tested_meets": "Nothing tested met the rule", "not_enough_evidence": "Not enough evidence to say"}
NEXT = {"baseline_meets": "Check the assumptions behind the result (grid capacity, arrival pattern, energy per aircraft) with the people who own them before relying on it.",
        "policy_meets": "Ask the operator whether this charging order is practical, then confirm with the stricter tests; no equipment change was needed in these runs.",
        "equipment_or_joint_meets": "Review the listed change with the utility and site owner; the capital units are hypothetical, so cost has to be priced separately.",
        "policy_improves_not_enough": "Combine the better charging order with an equipment change, or revisit the rule and the assumptions; open Improve to see what was tried.",
        "none_tested_meets": "Widen what is tested (bigger steps, other resources) or revisit the rule and the assumptions; some conditions may be proven infeasible on energy.",
        "not_enough_evidence": "Run the investigation with conditions that fail, or let the engine generate alternatives, before drawing a conclusion."}

def _rate(p, n): return p / n if n else 0.0
def _cap(t): return t[:1].upper() + t[1:] if t else t
def _f(p, n): return f"{p} of {n}"

def classify(base_train, base_ho, verified, n_tested, rule_text):
    """base_train, base_ho: (passed, runs) or None. verified: [{id, kind, description, ho: (passed, runs), train: (passed, runs)}] for alternatives checked on held-out conditions. n_tested: alternatives retested."""
    out = lambda code, detail, ev: dict(code=code, title=TITLE[code], detail=detail + f" Rule: {rule_text}.", next_step=NEXT[code], evidence=ev, scope="tested alternatives only; a finite search cannot show that nothing else would work")
    ev = dict(baseline_training=base_train, baseline_held_out=base_ho, alternatives_tested=n_tested, alternatives_checked_on_new_conditions=len(verified))
    if base_ho is None: return out("not_enough_evidence", "Your design was not checked on new conditions, so sufficiency cannot be judged.", ev)
    if base_train[0] == base_train[1] and base_ho[0] == base_ho[1]:
        return out("baseline_meets", f"Your design met the rule in {_f(*base_train)} training runs and {_f(*base_ho)} runs on new conditions.", ev)
    if n_tested == 0:
        return out("not_enough_evidence", f"Your design met the rule in {_f(*base_train)} training runs and {_f(*base_ho)} on new conditions, and no alternative was generated" + (" because no training condition failed." if base_train[0] == base_train[1] else "."), ev)
    br = _rate(*base_ho); meets = lambda v: v["ho"][0] == v["ho"][1]; better = lambda v: _rate(*v["ho"]) > br + 1e-9
    pol = [v for v in verified if v["kind"] == "policy"]; eq = [v for v in verified if v["kind"] in ("resource", "joint")]
    ev = dict(ev, policies_checked=[dict(id=v["id"], description=v["description"], held_out=v["ho"], training=v["train"]) for v in pol],
              equipment_or_joint_checked=[dict(id=v["id"], kind=v["kind"], description=v["description"], held_out=v["ho"], training=v["train"]) for v in eq])
    pm = [v for v in pol if meets(v)]
    if pm: v = pm[0]; return out("policy_meets", f"{_cap(v['description'])} met the rule in {_f(*v['ho'])} runs on new conditions ({_f(*v['train'])} training runs) with your equipment unchanged; your design as configured: {_f(*base_ho)}.", ev)
    em = [v for v in eq if meets(v)]
    if em:
        v = min(em, key=lambda v: (v["kind"] != "resource", v["id"])); pb = [p for p in pol if better(p)]
        return out("equipment_or_joint_meets", f"No tested charging order alone met the rule on new conditions" + (f" ({pb[0]['description']} improved it to {_f(*pb[0]['ho'])})" if pb else "") + f". {_cap(v['description'])} ({'equipment' if v['kind'] == 'resource' else 'charging order plus equipment'}) met it in {_f(*v['ho'])} runs on new conditions; your design: {_f(*base_ho)}.", ev)
    pb = [p for p in pol if better(p)]
    if pb: v = max(pb, key=lambda v: _rate(*v["ho"])); return out("policy_improves_not_enough", f"{_cap(v['description'])} raised the runs that met the rule on new conditions from {_f(*base_ho)} to {_f(*v['ho'])}, but no tested change, alone or with equipment, met it in every run.", ev)
    return out("none_tested_meets", f"{n_tested} alternative(s) were tested; none met the rule in every run on new conditions" + (f" ({len(verified)} were checked there)" if verified else " (none improved enough on training conditions to be checked there)") + f". Your design: {_f(*base_ho)} on new conditions.", ev)

def from_report(rep, describe, rule_text):
    val = {v.candidate_id: v for v in rep.validation}; b = val.get("baseline")
    verified = [dict(id=c.id, kind=c.kind, description=describe(c.changes), ho=(val[c.id].metrics.passed, val[c.id].metrics.runs), train=(rep.retest[c.id].passed, rep.retest[c.id].runs)) for c in rep.candidates if c.id in val]
    return classify((rep.baseline.passed, rep.baseline.runs), (b.metrics.passed, b.metrics.runs) if b else None, verified, sum(1 for c in rep.candidates if c.id in rep.retest), rule_text)
