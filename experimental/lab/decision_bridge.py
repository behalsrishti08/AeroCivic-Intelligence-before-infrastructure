"""The ONLY product entry point to the vendored decision package (lab/decision). It adds what the package leaves to its caller:
matched test identities, units, input provenance, reviewed regulatory criteria and reviewed evidence. Closes the weaknesses found in the 2026-11-30 audit
(see lab/decision/VENDOR.md); tests/test_decision_bridge.py has a regression test for each. No model calls, no network, no invented data.
Checkpoint A: provenance, regulatory rule gate, evidence validity, geometry screen. Checkpoint B: matched identities, minimum viable infrastructure, operations versus equipment, decision reversal, fragility."""
from __future__ import annotations
import json
from pathlib import Path
import hashlib, math
from .decision import engineering as ENG, economics as ECO, decision as DEC, regional as REG
from .provenance import INPUT_CLASS, REG_REF_FIELDS, tag
import quote_match as QM   # frozen matcher, read-only (same import as lab/tools.py)

HERE = Path(__file__).resolve().parent; CORPUS = HERE.parent / "corpus"
RULES_FILE = HERE / "reviewed_rules.json"; LINKS_FILE = HERE / "evidence_links.json"
UNITS = ("multiple_of_aircraft_dimension",)

def _json(p, default):
    try: return json.loads(Path(p).read_text())
    except Exception: return default

def _page(doc_id, pdf_page):
    f = CORPUS / doc_id / "pages.jsonl"
    if not f.exists(): return None
    with f.open() as fh:
        for ln in fh:
            d = json.loads(ln)
            if d.get("page") == pdf_page: return d
    return None

def rule_gate(rule_id, rules=None):
    """A regulatory or guidance criterion is usable only if a person reviewed it AND it still matches the captured document. A document id and page number alone never validate a rule.
    Returns {status: 'reviewed'|'unknown', rule, reasons}. 'unknown' is the honest answer whenever anything is missing."""
    rules = (rules if rules is not None else _json(RULES_FILE, {}).get("rules", []))
    r = next((x for x in rules if isinstance(x, dict) and x.get("id") == rule_id), None); why = []
    if r is None: return dict(status="unknown", rule=None, reasons=[f"no reviewed criterion with id {rule_id!r}"])
    miss = [k for k in ("id",) + REG_REF_FIELDS if r.get(k) in (None, "", [])]
    if miss: why.append("missing fields: " + ", ".join(miss))
    man = _json(CORPUS / str(r.get("doc_id")) / "manifest.json", None)
    if man is None: why.append("document not in the captured corpus")
    else:
        if r.get("document_version") != man.get("version"): why.append("document version does not match the captured document")
        if r.get("text_sha256") != man.get("text_sha256"): why.append("document text fingerprint does not match the captured document")
    pg = _page(str(r.get("doc_id")), r.get("pdf_page")) if man else None
    if man and pg is None: why.append("PDF page not in the captured document")
    if pg is not None:
        if str(r.get("printed_page")) != str(pg.get("printed_page")): why.append(f"printed page {r.get('printed_page')} does not match the captured page ({pg.get('printed_page')})")
        if QM.check_citation(str(r.get("passage") or ""), pg.get("text") or "")["status"] != "valid": why.append("passage not found on that page by the frozen quote matcher")
    c = r.get("criterion") or {}
    if not (isinstance(c, dict) and c.get("kind") == "dimension_factor" and isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool) and c["value"] > 0): why.append("criterion must be {kind: dimension_factor, value > 0}")
    if r.get("units") not in UNITS: why.append("units not recognised")
    return dict(status="unknown" if why else "reviewed", rule=r, reasons=why)

def geometry_screen(aircraft_d_m, width_m, length_m, rule_id, rules=None):
    """Package geometry screen, but ONLY with a reviewed criterion; otherwise 'unknown' with the reasons. Dimensions are user assumptions unless tagged otherwise. Never an approval."""
    g = rule_gate(rule_id, rules); inputs = dict(aircraft_dimension_m=tag(aircraft_d_m, "user_assumption"), width_m=tag(width_m, "user_assumption"), length_m=tag(length_m, "user_assumption"))
    if g["status"] != "reviewed":
        return dict(id="geometry", status="unknown", detail="No reviewed criterion is available, so the geometry was not screened.", reasons=g["reasons"], inputs=inputs, approval=False)
    r = g["rule"]; src = f"{r['doc_id']} ({r['document_version']}), PDF page {r['pdf_page']} / printed page {r['printed_page']}, reviewed by {r['reviewed_by']} on {r['reviewed_on']}"
    f = ENG.compatibility(aircraft_d_m, width_m, length_m, r["criterion"]["value"], src)
    return dict(id=f.id, status=f.status, detail=f.detail + " Screening only; not an approval.", reasons=[], source=src, applicability=r["applicability"], inputs=inputs, approval=False)

def evidence_validity(field_refs, page_text=None, links=None):
    """Evidence is VALID only through a human-reviewed claim-to-passage link (lab/evidence_links.json) whose anchor is still on the captured page.
    field_refs: {field: {doc_id, page, issue}}. A bare reference string, a document id, or a page number is presence, not validity, and is reported as 'unknown'."""
    links = links if links is not None else _json(LINKS_FILE, {}).get("links", []); out = {}
    for field, ref in field_refs.items():
        if not isinstance(ref, dict) or not {"doc_id", "page", "issue"} <= set(ref):
            out[field] = dict(status="unknown", reason="a reference without a reviewed claim-to-passage link is presence, not evidence"); continue
        l = next((x for x in links if x.get("doc_id") == ref["doc_id"] and x.get("page") == ref["page"] and ref["issue"] in (x.get("issues") or [])), None)
        if l is None: out[field] = dict(status="unknown", reason="no reviewed link for this page and issue"); continue
        txt = page_text(ref["doc_id"], ref["page"]) if page_text else ((_page(ref["doc_id"], ref["page"]) or {}).get("text") or "")
        ok = " ".join(str(l.get("anchor", "")).split()).lower() in " ".join(txt.split()).lower() and bool(l.get("anchor"))
        out[field] = dict(status="supported", claim=l.get("claim"), doc_id=ref["doc_id"], pdf_page=ref["page"]) if ok else dict(status="unknown", reason="reviewed anchor no longer on the captured page")
    return out

def readiness(findings):
    """Package readiness over bridge findings: 'supported' evidence counts as present; anything else stays unknown."""
    F = [ENG.Finding(k, "reference_present" if v.get("status") == "supported" else v.get("status") if v.get("status") in ("gap", "outside_scope", "meets_screen", "applicable_guidance") else "unknown", v.get("detail") or v.get("reason") or "", v.get("source") or "") for k, v in findings.items()]
    return ENG.readiness(F)


# ============================================================ Checkpoint B: decisions
DECISION_TAG = "decision-1"   # part of the stress cache identity
COST_KEYS = ("per_charger", "per_grid_mw", "per_battery_mwh", "per_discharge_mw", "per_pad")
QTY = (("per_charger", "chargers"), ("per_grid_mw", "grid_mw"), ("per_battery_mwh", "battery_mwh"), ("per_discharge_mw", "discharge_mw"), ("per_pad", "pads"))

def identity(spec) -> dict:
    """EXACT comparison identity: scenario, training conditions and seeds, service requirement (objective), held-out conditions and seeds. Matching counts is not enough."""
    parts = dict(scenario=spec.digest(), conditions=[c.key() for c in spec.conditions], seeds=list(spec.seeds), service_requirement=spec.objective.to_dict(),
                 heldout_conditions=[c.key() for c in spec.heldout_conditions], heldout_seeds=list(spec.heldout_seeds))
    return dict(parts, id=hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:24])

def require_matched(identities):
    """Raise unless every identity is the same in every component (the package's own check only compares test counts)."""
    ids = list(identities)
    if not ids: raise ValueError("no identities")
    for k in ("scenario", "conditions", "seeds", "service_requirement", "heldout_conditions", "heldout_seeds"):
        if any(json.dumps(i[k], sort_keys=True) != json.dumps(ids[0][k], sort_keys=True) for i in ids): raise ValueError(f"unmatched comparison: {k} differs")

def _cost_basis(spec, cost):
    """Hypothetical units (the engine's placeholder coefficients) unless the user supplies every coefficient in USD. Never mixed."""
    if cost is None: return dict(units="hypothetical units (not currency)", coef={k: getattr(spec.cost_model, k) for k in COST_KEYS}, input_class="synthetic", basis="placeholder coefficients from the engine's cost model; not prices")
    if not isinstance(cost, dict) or cost.get("units") != "USD": raise ValueError("user cost coefficients must state units 'USD'")
    miss = [k for k in COST_KEYS if k not in cost]
    if miss: raise ValueError("USD cost basis needs every coefficient: missing " + ", ".join(miss))
    for k in COST_KEYS: ECO.nonnegative(k, cost[k])
    return dict(units="USD", coef={k: float(cost[k]) for k in COST_KEYS}, input_class="user_assumption", basis="coefficients entered by the user; not verified")

def _capital(res, coef): return sum(coef[c] * (getattr(res, q) or 0) for c, q in QTY)

def _rows(spec, rep, basis):
    from .evo import loop as L, view as V
    val = {v.candidate_id: v for v in rep.validation}; out = []
    for cid in ["baseline"] + [c.id for c in rep.candidates if c.id in val]:
        c = None if cid == "baseline" else next(x for x in rep.candidates if x.id == cid); res, pol = L._apply(spec, c); v = val[cid]; t = rep.retest.get(cid) or rep.baseline
        out.append(dict(id=cid, kind="baseline" if c is None else c.kind, description="Your design as configured" if c is None else V._fmt(c.changes), changes={} if c is None else dict(c.changes),
                        held_out=(v.metrics.passed, v.metrics.runs), training=(t.passed, t.runs), cost=round(_capital(res, basis["coef"]), 6), quantities={q: getattr(res, q) or 0 for _, q in QTY}, policy=pol))
    return out

def _gate_reason(name, v):
    return None if v is True else f"{name} not established" if v is None else f"{name} found a gap"

def mvi(spec, rep, cost=None, capital_budget=None, gates=None) -> dict:
    """Minimum Viable Infrastructure: the lowest-cost alternative that met the rule in EVERY held-out run, among alternatives already checked on held-out conditions.
    Downstream of the sufficiency protocol (never replaces it, never runs held-out again). Two answers: 'strict' needs the engineering and evidence gates too (package rule);
    'operational' ignores those gates and says so. gates: {candidate id: {engineering: True|False|None, evidence: True|False|None}}; missing = not established."""
    basis = _cost_basis(spec, cost); ident = identity(spec); rows = _rows(spec, rep, basis); gates = gates or {}
    if capital_budget is not None:
        if not isinstance(capital_budget, dict) or capital_budget.get("units") != basis["units"]: raise ValueError(f"capital budget must be given in the same units as the costs ({basis['units']})")
        ECO.nonnegative("capital budget", capital_budget.get("value")); bval = float(capital_budget["value"])
    else: bval = max([r["cost"] for r in rows] + [0.0])
    cands = [DEC.Candidate(ECO.Alternative(r["id"], ident["id"], r["cost"], r["held_out"][0], r["held_out"][1], True), (gates.get(r["id"]) or {}).get("engineering"), (gates.get(r["id"]) or {}).get("evidence"), r["cost"]) for r in rows]
    pk = DEC.minimum_infrastructure(cands, bval); rejected = {}
    for r in rows:   # correct reasons (the package reports every failure as 'operational sufficiency not established'); same rejected set as the package
        g = gates.get(r["id"]) or {}; why = []
        if r["held_out"][0] != r["held_out"][1]: why.append(f"met the rule in {r['held_out'][0]} of {r['held_out'][1]} held-out runs (all required)")
        for nm, key in (("engineering screen", "engineering"), ("evidence review", "evidence")):
            x = _gate_reason(nm, g.get(key))
            if x: why.append(x)
        if capital_budget is not None and r["cost"] > bval: why.append(f"cost {r['cost']:g} exceeds the capital budget {bval:g} ({basis['units']})")
        if why: rejected[r["id"]] = why
    if set(rejected) != set(pk["rejected"]): raise AssertionError("bridge and package disagree on which alternatives are rejected")
    ok = [r for r in rows if r["held_out"][0] == r["held_out"][1]]; op = min(ok, key=lambda r: (r["cost"], r["id"])) if ok else None
    return dict(kind="minimum_viable_infrastructure", identity=ident["id"], units=basis["units"], cost_basis=dict(input_class=basis["input_class"], basis=basis["basis"], coefficients=basis["coef"]),
                strict=dict(status=pk["status"], winners=pk["winners"], lowest_cost=pk["lowest_cost_usd"]), rejected=rejected,
                operational=None if op is None else dict(id=op["id"], description=op["description"], cost=op["cost"], held_out=op["held_out"], pending="engineering and evidence gates not established" if not (gates.get(op["id"]) or {}).get("engineering") is True or not (gates.get(op["id"]) or {}).get("evidence") is True else None),
                alternatives=[{k: r[k] for k in ("id", "kind", "held_out", "training", "cost", "quantities")} for r in rows],   # descriptions are in summary.alternatives (size-limited result)
                inputs=dict(held_out_counts="synthetic", cost=basis["input_class"]),
                statement=(f"Lowest-cost option that met the rule in every held-out run: {op['description']} ({op['cost']:g} {basis['units']})." if op else "No alternative checked on new conditions met the rule in every run.")
                + " Engineering and evidence gates must be established before this is more than an operational screen. Not a recommendation to build, not a cost estimate.")

def operations_vs_equipment(m) -> dict:
    """Cheapest held-out-sufficient charging-order-only option against the cheapest held-out-sufficient equipment option, in the same units. 'relative cost difference', never ROI or savings."""
    rows = m["alternatives"]; ok = lambda r: r["held_out"][0] == r["held_out"][1]
    ops = [r for r in rows if ok(r) and r["kind"] in ("policy", "baseline")]; eq = [r for r in rows if ok(r) and r["kind"] in ("resource", "joint")]
    if not ops or not eq: return dict(status="insufficient_test_evidence", detail="Needs one held-out-sufficient charging-order option and one held-out-sufficient equipment option.")
    o, e = min(ops, key=lambda r: r["cost"]), min(eq, key=lambda r: r["cost"])
    v = ECO.intelligence_value(ECO.Alternative(e["id"], m["identity"], e["cost"], *e["held_out"], True), ECO.Alternative(o["id"], m["identity"], o["cost"], *o["held_out"], True))
    return dict(status=v["status"], operations=o["id"], equipment=e["id"], cost_difference=v["lifecycle_difference_usd"], relative_cost_difference=v["roi"], units=m["units"],
                detail=f"Under these {m['units']}, the equipment option costs {v['lifecycle_difference_usd']:g} more than the charging-order option; both met the rule in every held-out run. Conditional on the tested requirements; not a realised saving.")

def cost_reversal(m) -> dict:
    """Decision reversal on cost: by what factor would one cost coefficient have to change for the second-cheapest held-out-sufficient option to become the cheapest? Closed form (cost is linear)."""
    ok = sorted([r for r in m["alternatives"] if r["held_out"][0] == r["held_out"][1]], key=lambda r: (r["cost"], r["id"]))
    if len(ok) < 2: return dict(status="not_applicable", detail="Fewer than two options met the rule in every held-out run, so there is no ranking to reverse.")
    a, b = ok[0], ok[1]; coef = m["cost_basis"]["coefficients"]; out = []
    if abs(a["cost"] - b["cost"]) < 1e-9 and a["quantities"] == b["quantities"]: return dict(status="tie", current=a["id"], challenger=b["id"], thresholds=[], units=m["units"], detail="The two cheapest options use the same equipment and cost the same; they differ only in charging order, so no cost change separates them.")
    for c, q in QTY:
        d = coef[c] * (a["quantities"][q] - b["quantities"][q])
        if not d: continue
        f = 1 + (b["cost"] - a["cost"]) / d
        if f > 0: out.append(dict(coefficient=c, factor=round(f, 4), direction="higher" if f > 1 else "lower"))
    return dict(status="ok", current=a["id"], challenger=b["id"], thresholds=sorted(out, key=lambda x: abs(math.log(x["factor"]))), units=m["units"],
                detail="Each line: the factor by which that ONE cost coefficient would have to change for the challenger to become cheaper; others fixed. Cost coefficients are " + m["cost_basis"]["basis"] + ".")

def journey_reversal(*, ground: dict, air: dict, value_of_time: float) -> dict:
    """Ground versus air journey: the value of time at which the two have equal generalized cost. Keyword-only and role-checked (the package function is positional).
    Every input is a user assumption; no routing, demand or fare data is supplied by AeroCivic."""
    keys = ("od_id", "scenario_id", "access", "wait", "ride", "transfer", "egress", "fare", "connection_cost", "available")
    for role, d in (("ground", ground), ("air", air)):
        if not isinstance(d, dict) or set(d) - set(keys) - {"mode"} or d.get("mode", role) != role: raise ValueError(f"{role} journey: unknown fields or wrong mode")
    J = lambda role, d: REG.Journey(role, d.get("od_id"), d.get("scenario_id"), *(d.get(k) for k in keys[2:9]), d.get("available"))
    r = DEC.reversal(J("ground", ground), J("air", air), value_of_time)
    fare = r["equal_cost_air_journey_usd"]
    return dict(r, equal_cost_air_journey_feasible=fare >= 0, note=("The equal-cost air price is negative: no feasible fare makes the journeys equal at this value of time." if fare < 0 else "Conditional comparison of user-entered journeys; not demand, not a fare recommendation."),
                inputs="user_assumption", roles=dict(first="ground", second="air"))

def fragility(m, rob, rev) -> dict:
    """Decision Fragility: how easily the operational choice changes. Combines robustness (tougher tests passed) and cost reversal (smallest factor that flips the ranking). Display bands are stated, not findings."""
    op = m.get("operational")
    if not op: return dict(status="no_choice", detail="No option met the rule in every held-out run, so there is no choice whose fragility can be shown.")
    row = next((r for r in (rob or {}).get("rows", []) if r["id"] == op["id"]), None)
    held = None if row is None else sum(1 for s in row["stressors"].values() if s[0] == s[1]); total = None if row is None else len(row["stressors"])   # cells are [passed, runs, worst_delay_min]
    near = min((abs(math.log(t["factor"])) for t in (rev or {}).get("thresholds", [])), default=None)
    band = "not_assessed" if held is None else "fragile" if (held < total or (near is not None and near < math.log(1.25))) else "moderate" if near is not None and near < math.log(2) else "stable_in_tested_range"
    return dict(status="ok", choice=op["id"], tougher_tests_met=held, tougher_tests_total=total, nearest_cost_reversal_factor=None if near is None else round(math.exp(near), 3), band=band,
                bands="fragile: fails any tougher test, or a cost coefficient within x1.25 flips the ranking; moderate: within x2; stable_in_tested_range: otherwise. Bands are display thresholds, not findings.")

def decision_view(spec, rep, rob) -> dict:
    m = mvi(spec, rep); rev = cost_reversal(m)
    return dict(tag=DECISION_TAG, mvi=m, operations_vs_equipment=operations_vs_equipment(m), cost_reversal=rev, robustness=rob, fragility=fragility(m, rob, rev))

def passport_items(dv) -> list:
    """Claim-level Passport items: each says what was computed, from which results, with which input classes, its limits and the actual rejection reasons."""
    m = dv["mvi"]; ref = f"computed by decision_bridge.mvi from held-out validation (comparison identity {m['identity']})"
    items = [dict(basis="calculated", tool="decision", text=m["statement"], computation=ref, input_classes=m["inputs"], limitations="operational screen only until engineering and evidence gates are established; cost in " + m["units"])]
    for k, why in m["rejected"].items(): items.append(dict(basis="calculated", tool="decision", text=f"Not chosen: {k}: " + "; ".join(why), computation=ref))
    if dv["cost_reversal"].get("status") == "ok" and dv["cost_reversal"]["thresholds"]:
        t = dv["cost_reversal"]["thresholds"][0]; items.append(dict(basis="calculated", tool="decision", text=f"The choice reverses if {t['coefficient']} is {t['factor']}x its assumed value ({m['units']}).", computation="decision_bridge.cost_reversal (closed form)", input_classes=dict(cost=m["cost_basis"]["input_class"])))
    f = dv["fragility"]
    if f.get("status") == "ok": items.append(dict(basis="calculated", tool="decision", text=f"Decision fragility: {f['band']} (tougher tests met {f['tougher_tests_met']}/{f['tougher_tests_total']}; nearest cost reversal x{f['nearest_cost_reversal_factor']}). Bands are display thresholds, not findings (definitions in the decision record).", computation="decision_bridge.fragility from robustness (training conditions) and cost reversal"))
    items.append(dict(basis="gap", text="Engineering screen: no reviewed criterion in lab/reviewed_rules.json, so geometry was not screened (unknown)."))
    return items


# ============================================================ R9.8 batch 2: ground-first mobility comparison (FTR02, FTR12, FTR13, FTR14, FTR19)
JOURNEY_FIELDS = ("access", "wait", "ride", "transfer", "egress", "fare", "connection_cost")

def mobility(body: dict) -> dict:
    """Ground-first comparison of user-entered (or labelled synthetic example) journeys for one origin-destination: generalized cost (F008 = fare + value of time x hours),
    passenger budget eligibility (F017), availability, Pareto set, best eligible option (no-build ground options allowed), ground-air crossover value of time (before affordability),
    optional lifecycle cost (F009) and break-even (F010). A missing value is UNKNOWN, never zero. No demand, routing, fare or Census data is supplied by AeroCivic."""
    from . import formulas as FM
    if not isinstance(body, dict) or set(body) - {"journeys", "budget_usd", "value_of_time_usd_per_h", "input_class", "od_id", "lifecycle", "break_even"}: raise ValueError("unknown field")
    ic = body.get("input_class", "user_assumption")
    if ic not in ("synthetic", "user_assumption"): raise ValueError("input_class must be synthetic or user_assumption")
    vot = ECO.nonnegative("value of time", body.get("value_of_time_usd_per_h")); budget = ECO.nonnegative("budget", body.get("budget_usd")); od = str(body.get("od_id") or "od-1")[:40]
    js = body.get("journeys")
    if not isinstance(js, list) or not 1 <= len(js) <= 8: raise ValueError("journeys must be a list of 1 to 8")
    rows, known = [], []
    for j in js:
        if not isinstance(j, dict) or set(j) - set(JOURNEY_FIELDS) - {"name", "kind", "available"}: raise ValueError("journey: unknown fields")
        name = str(j.get("name") or "").strip()[:40]; kind = j.get("kind")
        if not name or kind not in ("ground", "air"): raise ValueError("each journey needs a name and kind 'ground' or 'air'")
        miss = [k for k in JOURNEY_FIELDS if j.get(k) is None]
        if miss: rows.append(dict(name=name, kind=kind, status="unknown", reasons=["missing: " + ", ".join(miss) + " (unknown, not zero)"], available=j.get("available"))); continue
        av = j.get("available")
        if av not in (True, False, None): raise ValueError("available must be true, false or null")
        known.append(REG.Journey(name, od, "s", *(j[k] for k in JOURNEY_FIELDS), av)); rows.append(dict(name=name, kind=kind))
    if len({r["name"] for r in rows}) != len(rows): raise ValueError("journey names must be unique")
    cmp = {r["name"]: r for r in REG.compare(known, vot)} if known else {}
    for r in rows:
        if r.get("status") == "unknown": continue
        c = cmp[r["name"]]; why = []
        if c["available"] is not True: why.append("availability not established" if c["available"] is None else "not available")
        if c["cost_usd"] > budget + 1e-9: why.append(f"cost ${c['cost_usd']:g} exceeds the ${budget:g} passenger budget")
        r.update(minutes=c["minutes"], cost_usd=c["cost_usd"], generalized_cost_usd=c["generalized_cost_usd"], pareto=c["pareto"], reasons=why,
                 status="eligible" if not why else "unknown" if c["available"] is None and len(why) == 1 else "ineligible")
    el = [r for r in rows if r["status"] == "eligible"]; best = min(el, key=lambda r: (r["generalized_cost_usd"], r["name"])) if el else None
    gb = min((r for r in el if r["kind"] == "ground"), key=lambda r: r["generalized_cost_usd"], default=None); cross = []
    for a in (r for r in rows if r["kind"] == "air" and r.get("minutes") is not None):
        if gb is None: break
        x = FM.linear_crossover(gb["cost_usd"], gb["minutes"] / 60.0, a["cost_usd"], a["minutes"] / 60.0)
        cross.append(dict(ground=gb["name"], air=a["name"], equal_cost_value_of_time_usd_per_h=x if x is not None and x >= 0 else None,
                          note="before affordability: the air option must also be within the passenger budget and available to be eligible"))
    out = dict(kind="mobility_comparison", od_id=od, value_of_time_usd_per_h=vot, budget_usd=budget, input_class=ic, rows=rows, best_eligible=None if best is None else best["name"],
               no_build_option=bool(best and best["kind"] == "ground"), crossovers=cross,
               statement=(f"Lowest generalized cost among eligible options: {best['name']} (${best['generalized_cost_usd']:.2f} at ${vot:g}/h)." if best else "No option is eligible under the stated budget and availability.") + " Comparison of the journeys entered; not a demand forecast or a fare recommendation.")
    lc = body.get("lifecycle")
    if lc is not None:
        if not isinstance(lc, dict) or set(lc) - {"capex", "annual_opex", "discount_rate"}: raise ValueError("lifecycle must be {capex, annual_opex, discount_rate}")
        out["lifecycle"] = dict(present_cost_usd=FM.lifecycle_usd(lc.get("capex"), lc.get("annual_opex") or [], lc.get("discount_rate")), years=len(lc.get("annual_opex") or []), basis="end-of-year cash flows, no residual value", input_class=ic)
    be = body.get("break_even")
    if be is not None:
        if not isinstance(be, dict) or set(be) - {"fixed", "price", "variable"}: raise ValueError("break_even must be {fixed, price, variable}")
        u = FM.break_even_units(be.get("fixed"), be.get("price"), be.get("variable"))
        out["break_even"] = dict(units=u, statement="No finite break-even: the price does not exceed the variable cost." if u is None else f"Break-even at {u:g} paying passengers (fixed / (price - variable)).", input_class=ic)
    return out
