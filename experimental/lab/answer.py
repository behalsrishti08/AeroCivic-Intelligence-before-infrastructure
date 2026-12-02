"""One-flow answer: deterministic LangGraph investigation + engineering calculations + scenario + decision findings -> ONE guarded Gemini synthesis -> validated points.
What the model receives: the question, the scenario parameters, the actual investigation result (evidence page text, tool findings, gaps), the deterministic energy sketch, the
Decision Impact findings and the coordination summary. What it may do: turn those into short per-stakeholder points. What it may not do: add facts, decide suitability/approval/
compliance/safety, or state a number that is not traceable to a cited tool result, a cited quotation, the scenario or the question. Everything else is dropped and counted.
Without a model (kill switch on, no quota, provider error) the same deterministic result is returned with an honest 'no model synthesis' state. Offline module: it never calls a model itself;
the caller injects synth(prompt)->dict(ok, text, ...)."""
import json, re, time
from . import tools as T, synthesis as SY, semantic as SM, answer_first as AF, afford as AFD, suntrax as STX
ANSWER_VERSION = "one-flow-v2"
MAX_Q = 800
KEYS = {"question", "jurisdiction", "location", "assumptions", "before", "energy", "component", "override", "stress", "simulation_inputs"}   # simulation_inputs: used only for a baseline-versus-proposed question (no full stress run)
SUNTRAX = dict(lat=28.10376, lon=-81.88522)           # conceptual reference point near SunTrax, not a proposed site
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
DETERMINATION = "none: this answer lists and cites provisions, calculations and open questions; it makes no suitability, approval, compliance, safety or engineering-adequacy finding."


def _numbers(text):
    out = []
    for m in NUM.finditer(text or ""):
        raw = m.group(0).replace(",", "")
        try: out.append((float(raw), len(raw.split(".")[1]) if "." in raw else 0, m.group(0)))
        except ValueError: pass
    return out
def _pool(*objs):
    pool = set()
    for o in objs:
        for x in SY._leaves(o):
            if isinstance(x, (int, float)): pool.add(float(x))
            elif isinstance(x, str):
                for v, _, _ in _numbers(x): pool.add(v)
    return pool
def _traceable(v, dec, pool):
    tol = 0.5 * 10 ** -dec + 1e-9
    for x in pool:
        if abs(v - x) <= tol or abs(v * 1000 - x) <= tol * 1000 or abs(v / 1000 - x) <= tol / 1000 or abs(v / 100 - x) <= tol / 100: return True
    return False
def validate_points(points, ctx, findings, scenario, lab=None):
    """Structural validation (frozen quote matcher, tool values, banned determination language) THEN numeric traceability: every number in a point's text must appear in a cited
    tool result, a cited quotation, the cited page number, the scenario or the question; otherwise the point is dropped."""
    r = SY.validate(points, ctx, findings); keep, dropped = [], list(r["dropped"])
    for p in r["valid_points"]:
        pools = [scenario]
        for c in p["cites"][:4]:
            if c.get("kind") == "tool": pools.append((findings or {}).get(c.get("tool")))
            elif c.get("kind") == "page": pools += [str(c.get("quote", "")), c.get("page"), re.findall(r"\d+", str(c.get("doc_id", "")))]
            elif c.get("kind") == "source": pools.append(c.get("id"))
        pool = _pool(*pools)
        bad = [raw for v, dec, raw in _numbers(p["text"]) if not _traceable(v, dec, pool)]
        if bad: dropped.append(dict(point=str(p)[:120], reason="number not traceable to a cited result, quotation or the scenario: " + ", ".join(bad[:3])))
        else:
            fl = SM.flags(p, findings, doc_meta=SM.doc_meta(lab), scenario=scenario); keep.append(dict(p, review_flags=fl) if fl else p)
    flagged = [dict(stakeholder=p.get('stakeholder'), flags=[f['flag'] for f in p['review_flags']]) for p in keep if p.get('review_flags')]
    return dict(valid_points=keep, semantic_flagged=flagged, dropped=dropped, structural_validity_rate=round(len(keep) / max(1, len(keep) + len(dropped)), 3), numeric_check="traceability to cited results, quotations and scenario",
                semantic_entailment="not_checked", human_reviewed=False)

def _norm(lab, p):
    if not isinstance(p, dict) or set(p) - KEYS: raise T.ToolError("body must be an object with question and optionally jurisdiction, location, assumptions, before, energy, component, override")
    q = T._s(p.get("question"), "question", MAX_Q); loc, basis = p.get("location"), None
    if loc is not None:
        if not isinstance(loc, dict) or set(loc) - {"lat", "lon"}: raise T.ToolError("location must be {lat, lon}")
        loc = dict(lat=T._f(loc.get("lat"), "lat", -90, 90), lon=T._f(loc.get("lon"), "lon", -180, 180)); basis = "stated by the user"
    elif re.search(r"sun\s*trax", q + " " + str(p.get("jurisdiction") or ""), re.I) and (p.get("jurisdiction") in (None, "") or re.search(r"sun\s*trax", str(p.get("jurisdiction")), re.I)):
        loc, basis = dict(SUNTRAX), "SunTrax reference point (conceptual, not a proposed site)"
    j = p.get("jurisdiction"); j = T._s(j, "jurisdiction", 60) if j is not None else None
    return dict(question=q, jurisdiction=j, location=loc, location_basis=basis, assumptions=p.get("assumptions") if isinstance(p.get("assumptions"), dict) else {}, before=p.get("before") if isinstance(p.get("before"), dict) else None,
                energy=p.get("energy") if isinstance(p.get("energy"), dict) else None, component=p.get("component"), override=p.get("override"), stress=p.get("stress") if isinstance(p.get("stress"), dict) else None, simulation_inputs=p.get("simulation_inputs") if isinstance(p.get("simulation_inputs"), dict) else None)

def _safe(fn, errors, name):
    try: return fn()
    except T.ToolError as e: errors.append(dict(part=name, error=str(e)[:200])); return None
    except Exception as e: errors.append(dict(part=name, error=type(e).__name__)); return None

def _impact_view(im):
    if not im: return None
    r = im["impact"]
    return dict(changed=r.get("changed"), findings=[dict(issue_id=f["issue_id"], issue=f["issue"], changes=f.get("changes"), why_it_matters=str(f.get("why_it_matters"))[:260], stakeholders=f.get("stakeholders")) for f in r["findings"][:8]],
                finding_count=len(r["findings"]), determination=r.get("determination"))
def _coord_view(co):
    if not co: return None
    acts = co["actions"]; return dict(action_count=len(acts), conflict_count=len(co["conflicts"]), actions=[json.dumps(a, default=str)[:220] for a in acts[:6]], next_actions=[dict(id=a.get("id"), issue=a.get("issue"), action=a.get("action"), suggested_categories=a.get("suggested_categories"), note=a.get("assignment_note")) for a in acts[:12]], jurisdiction_used=co.get("jurisdiction_used"), jurisdiction_basis=co.get("jurisdiction_basis"))
def _stress_view(r):
    """The typed, validated simulation result as the model receives it: only fields the Evolution Engine computed. Research notes (which contain figures from other experiments) are deliberately NOT included."""
    if not r or r.get("status") != "ok": return None
    v = r["summary"]; lim = v.get("limiting_resource") or {}
    return dict(status="completed", direct_answer=v["direct_answer"], limiting_resource=lim.get("statement"), infeasibility=(v.get("infeasibility") or {}).get("statement"), why_it_matters=v.get("why_it_matters"),
                stress=[dict(name=x["name"], description=x["description"], passed=x["passed"], runs=x["runs"]) for x in v.get("stress", [])],
                alternatives=[dict(id=a["id"], description=a["description"], retest_pass_rate=a["retest_pass_rate"], held_out_passed=(a["held_out"] or {}).get("passed"), held_out_runs=(a["held_out"] or {}).get("runs"), hypothetical_capital_delta=a["hypothetical_capital_delta"]) for a in v.get("alternatives", [])[:5]],
                limitations=v.get("limitations", [])[:6], interpretation=v.get("interpretation"), total_runs=v["reproducibility"]["total_runs"], determination=v["determination"])

def _stress_state(req, raw, errors):
    """What the user must be told about the simulation: not_requested | completed | needs_input (lists what is missing, nothing guessed) | interrupted (a limit stopped it; NO partial numbers are reported because validation did not finish) | unavailable."""
    if req.get("stress") is None: return dict(status="not_requested")
    if raw and raw.get("status") == "ok": return dict(status="completed", cached=raw.get("cached"))
    if raw and raw.get("status") == "needs_input": return dict(status="needs_input", missing=raw.get("missing"), message=raw.get("error"))
    e = next((x for x in errors if x["part"] == "stress_test"), {}); msg = e.get("error", "")
    if "stopped by its limit" in msg: return dict(status="interrupted", message=msg, partial_results="none reported: the held-out validation did not finish")
    return dict(status="unavailable", message=msg or "the simulation did not run")

def _evidence(lab, inv, n=5, chars=700):
    out = []
    for e in (inv.get("evidence_pages") or [])[:n]:
        k = (e["doc_id"], e["page"]); out.append(dict(doc_id=k[0], page=k[1], text=" ".join(lab.state.page.get(k, "").split())[:chars], matched_terms=e.get("matched_terms")))
    return out

def _official(lab, q, k=4, chars=700):
    """Federal/state guidance pages (FAA, FDOT, NASA) found by the existing search_official tool. Kept apart from local code and labelled by scope; never presented as the local requirement."""
    r = T.run_tool(lab.ctx, "search_official", dict(query=q, k=k)); meta = {m["doc_id"]: m for m in getattr(lab, "corpus", [])}; out = []
    for x in r.get("results") or []:
        key = (x["doc_id"], x["page"]); m = meta.get(x["doc_id"], {})
        out.append(dict(doc_id=key[0], page=key[1], scope=m.get("scope"), version=m.get("version"), text=" ".join(lab.state.page.get(key, "").split())[:chars], matched_terms=x.get("matched_terms"), score=x.get("score")))
    return out
def _compact_energy(e):
    if not e: return None
    return dict(inputs=e.get("inputs"), peak=e.get("peak"), fdot_planning_baseline=e.get("fdot_planning_baseline"), missing=e.get("missing"), grid_statement=(e.get("grid") or {}).get("statement"), stakeholders=e.get("stakeholders"), source=(e.get("source") or {}).get("title"))
def build_prompt(req, inv, evidence, energy, impact, coord, official=None, max_chars=14000, stress=None):
    tools = {x["tool"]: x["result"] for x in (inv.get("tool_findings") or []) if x.get("result") is not None}
    c = lambda v: json.dumps(v, default=str)
    for n in (700, 500, 350, 240, 160):   # shrink page text, never cut the JSON mid-way (the energy, decision and coordination results must always arrive whole)
        tr = {k: (v if len(c(v)) <= 1800 else c(v)[:1800]) for k, v in tools.items()}
        co = dict(coord, actions=[a[:160] for a in (coord or {}).get("actions", [])[:6]], next_actions=None) if coord else None
        if co: co.pop("next_actions", None)
        body = dict(question=req["question"], scenario=dict(jurisdiction=inv.get("jurisdiction"), location=req["location"], location_basis=req["location_basis"], assumptions=req["assumptions"], before=req["before"]),
                    investigation=dict(status=inv.get("status"), stop_reason=inv.get("stop_reason"), gaps=inv.get("gaps"), evidence_pages=[dict(e, text=e["text"][:n]) for e in evidence], official_guidance_pages=[dict(e, text=e["text"][:n]) for e in (official or [])]),
                    tool_results=tr, energy_plan=_compact_energy(energy), decision_impact=impact, coordination=co, stress_test=stress)
        text = json.dumps(body, ensure_ascii=False, default=str)
        if len(text) <= max_chars: break
    else: text = text[:max_chars]
    return ("You write a short briefing for a planning meeting from the RESULTS BELOW only. You never say whether any site, use or project is allowed, suitable, safe, compliant, approved or endorsed, and you never add facts.\n"
            "Return ONE JSON object {\"points\":[{\"stakeholder\":\"suntrax|faa|fdot|local\",\"text\":\"<=300 chars\",\"cites\":[{\"kind\":\"page\",\"doc_id\":..,\"page\":..,\"quote\":\"<=25 words copied exactly from that page text\"} or "
            "{\"kind\":\"tool\",\"tool\":\"<name in tool_results, energy_plan, decision_impact, coordination or stress_test>\",\"value\":<a number or string that appears in that result>} or {\"kind\":\"source\",\"id\":\"<id>\"}]}]}. At most 8 points.\n"
            "stress_test (when present) is a deterministic simulation result: explain it in plain words, quote its numbers exactly as given, never add a number, never say a configuration is adequate, safe or approved, and say it is a synthetic simulation under the stated assumptions. If stress_test is absent say nothing about simulation.\n"
            "Every point needs at least one cite. Every number you write must come from a cited result, a cited quotation, the scenario or the question; say when a figure is an estimate under stated assumptions. "
            "evidence_pages are LOCAL code; official_guidance_pages are federal or state guidance (FAA, FDOT, NASA) and must be described as guidance, never as the local requirement. "
            "If investigation.status is evidence_gap or evidence_pages is empty, say plainly that no regulatory text was captured for this place (local code), mention any official_guidance_pages as guidance only, and otherwise talk only about what the tool results and scenario show, plus what is missing. "
            "Prefer pointing out what is missing or unresolved and who to ask.\nRESULTS (JSON): " + text), tools

PASSPORT_NOTE = "Evidence Readiness Passport: a worksheet for a planning meeting. It is not a site assessment, regulatory approval, engineering certification or safety finding. A human decides."
def _claim_meta(i):
    """Claim-level provenance in the Markdown passport: how it was computed, input classes, limits (only where the item carries them)."""
    m = [f"computed: {i['computation']}" if i.get("computation") else "", ("inputs: " + ", ".join(f"{k} {v}" for k, v in i["input_classes"].items())) if isinstance(i.get("input_classes"), dict) else "", f"limits: {i['limitations']}" if i.get("limitations") else ""]
    m = [x for x in m if x]; return (" _(" + "; ".join(m) + ")_") if m else ""

def passport(out, lab=None):
    """Reorganise the answer already computed (no new facts, no new calls) into the seven passport sections. Each item carries how it was produced: calculated | retrieved | model_synthesized | external_verification | gap."""
    sc, inv, eng, dec, syn = out.get("scenario") or {}, out.get("investigation") or {}, (out.get("engineering") or {}).get("energy"), out.get("decision") or {}, out.get("synthesis") or {}
    calc, reg, miss, dep, ext, nxt = [], [], [], [], [], []
    if eng:
        pk = eng.get("peak") or {}; calc.append(dict(basis="calculated", text=f"Estimated peak charging demand {pk.get('total_peak_kw')} kW at {(eng.get('inputs') or {}).get('chargers')} chargers x {(eng.get('inputs') or {}).get('charger_kw')} kW (illustrative maximum, all at once).", tool="energy_plan"))
        for m in eng.get("missing") or []: miss.append(dict(basis="gap", text="Energy: " + m))
        g = eng.get("grid") or {}
        if g.get("statement"): ext.append(dict(basis="external_verification", text=g["statement"]))
        for st in eng.get("stakeholders") or []: dep.append(dict(basis="hypothesis", who=st.get("name"), text="; ".join(st.get("topics") or [])))
    for f in ((dec.get("impact") or {}).get("findings") or []): calc.append(dict(basis="calculated", text=f"{f['issue']}: " + "; ".join(f"{c['change']} {c['from_']} -> {c['to']}" for c in (f.get("changes") or [])) + f". {f.get('why_it_matters')}", tool="decision_impact")); dep.append(dict(basis="calculated", who=", ".join(f.get("stakeholders") or []), text=f["issue"]))
    st = (out.get("engineering") or {}).get("stress")
    if st and st.get("status") == "ok":
        for i in st["summary"]["passport_items"]: {"calculated": calc, "gap": miss, "external_verification": ext}.get(i["basis"], calc).append(i)
        if st["summary"].get("decision"):   # claim-level decision items: computation reference, input classes, limitations, actual rejection reasons
            from . import decision_bridge as DB
            for i in DB.passport_items(st["summary"]["decision"]): {"calculated": calc, "gap": miss}.get(i["basis"], calc).append(i)
    for e in inv.get("evidence_pages") or []: reg.append(dict(basis="retrieved", doc_id=e["doc_id"], page=e["page"], text=e["text"][:300]))
    for e in inv.get("official_pages") or []: reg.append(dict(basis="retrieved", doc_id=e["doc_id"], page=e["page"], text=f"[{e.get('scope')} guidance, not local code] " + e["text"][:260]))
    for t in inv.get("tool_findings") or []: calc.append(dict(basis="calculated", text=f"Tool result: {t['tool']} ({t.get('origin')})", tool=t["tool"]))
    for g in inv.get("gaps") or []: miss.append(dict(basis="gap", text=f"{g.get('code')}: {g.get('detail')}"))
    if not inv.get("evidence_pages"): miss.append(dict(basis="gap", text="No LOCAL code text was captured for this place; no local requirement is reported." + (" Federal/state guidance pages are listed separately." if inv.get("official_pages") else "")))
    for pt in syn.get("valid_points") or []: reg.append(dict(basis="model_synthesized", stakeholder=pt.get("stakeholder"), text=pt.get("text"), checked="quotations and numbers checked against the results; meaning not checked", cites=pt.get("cites")))
    ext.append(dict(basis="external_verification", text="Utility capacity and interconnection, engineering design, airspace and regulatory determinations must come from the responsible professionals and agencies."))
    for a in dec.get("coordination", {}).get("next_actions", []) if isinstance(dec.get("coordination"), dict) else []: nxt.append(dict(basis="suggested", text=a.get("action"), issue=a.get("issue"), suggested_categories=a.get("suggested_categories")))
    secs = [("Scenario and assumptions", [dict(basis="stated", text=json.dumps(sc.get("assumptions"), default=str)), dict(basis="stated", text="Location: " + json.dumps(sc.get("location")) + " (" + str(sc.get("location_basis")) + ")"), dict(basis="stated", text="Jurisdiction: " + str(sc.get("jurisdiction")))]),
            ("Calculated findings", calc), ("Regulatory evidence", reg), ("Missing evidence", miss), ("Stakeholder dependencies", dep), ("External verification required", ext), ("Recommended next actions", nxt)]
    import hashlib, datetime
    ident = hashlib.sha256(json.dumps(dict(question=out.get("question"), scenario=sc), sort_keys=True, default=str).encode()).hexdigest()[:12]
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    used = sorted({(i.get("doc_id")) for _, items in secs for i in items if i.get("doc_id")} | {c.get("doc_id") for pt in syn.get("valid_points") or [] for c in pt.get("cites", []) if c.get("doc_id")})
    meta = {m["doc_id"]: m for m in getattr(lab, "corpus", [])} if lab is not None else {}
    versions = [dict(doc_id=d, version=(meta.get(d) or {}).get("version") or "not recorded in the corpus manifest (frozen public pages: see the public corpus record)", source_url=(meta.get(d) or {}).get("url"), file_sha256=((meta.get(d) or {}).get("raw_sha256") or "")[:16] or None, scope=(meta.get(d) or {}).get("scope")) for d in used]
    sec_ver = ("Source versions used", [dict(basis="stated", who=v["doc_id"], text=f"{v['version']}; scope {v['scope']}; file sha256 {v['file_sha256']}; source {v['source_url']}") for v in versions])
    secs.append(sec_ver)
    md = ["# Evidence Readiness Passport", "", f"_{PASSPORT_NOTE}_", "", "**This document is NOT an approval, certification, permit, compliance finding or safety finding.**", "", f"**Scenario ID:** {ident}  |  **Generated:** {stamp}  |  **Answer version:** {ANSWER_VERSION}", "", f"**Question:** {out.get('question')}", ""]
    for name, items in secs:
        md += [f"## {name}", ""] + ([f"- [{i['basis']}] " + (f"{i['doc_id']} p.{i['page']}: " if i.get("doc_id") else "") + (f"{i['who']}: " if i.get("who") else "") + str(i.get("text")) + _claim_meta(i) for i in items] or ["- none"]) + [""]
    return dict(title="Evidence Readiness Passport", note=PASSPORT_NOTE, scenario_id=ident, generated_at=stamp, source_versions=versions, not_an_approval=True, sections=[dict(name=n, items=i) for n, i in secs], markdown="\n".join(md), determination=DETERMINATION)

def build(lab, p, synth=None):
    """Return the one-flow answer. synth(prompt)->dict(ok, text, usage, model, finish_reason, cost_upper_bound_usd, latency_s) or dict(ok=False, reason, message); None = no model."""
    errors = []
    try: req = _norm(lab, p)
    except T.ToolError as e: return dict(kind="lab_answer", version=ANSWER_VERSION, status="invalid_request", error=str(e), determination=DETERMINATION)
    errors0 = []
    if req["location"] is None and req["jurisdiction"] not in lab.state.known_j:
        sraw = _safe(lambda: lab.stress(req["stress"]), errors0, "stress_test") if req["stress"] is not None else None   # the design simulation does not depend on a jurisdiction
        cf0 = _safe(lambda: lab.counterfactual(req["question"], req["assumptions"], req["energy"], req["stress"] or req["simulation_inputs"]), errors0, "counterfactual") if hasattr(lab, "counterfactual") else None
        o0 = dict(suntrax=_safe(lambda: STX.from_question(req["question"]), errors0, "suntrax"), affordability=_safe(lambda: AFD.from_question(req["question"]), errors0, "affordability"), counterfactual=cf0, engineering=dict(stress=sraw, stress_state=_stress_state(req, sraw, errors0)), errors=errors0, kind="lab_answer", version=ANSWER_VERSION, status="evidence_gap", question=req["question"], gaps=[dict(code="jurisdiction_not_covered", detail=f"No captured regulatory documents for '{req['jurisdiction']}'. Give a location (the lab can still run site and facility tools) or choose one of: " + ", ".join(sorted(lab.state.known_j)) + ".")],
                    covered_jurisdictions=sorted(lab.state.known_j), determination=DETERMINATION)
        o0["answer"] = AF.build(o0); return o0
    ctx = dict(assumptions=req["assumptions"])
    if req["energy"]: ctx["energy"] = {k: req["energy"][k] for k in ("chargers", "charger_kw") if k in req["energy"]} or None
    if ctx.get("energy") is None: ctx.pop("energy", None)
    if req["location"]: ctx["location"] = req["location"]
    inv = _safe(lambda: lab.investigate(dict(question=req["question"], jurisdiction=req["jurisdiction"], context=ctx, override=req["override"])), errors, "investigation")
    if inv is None: return dict(kind="lab_answer", version=ANSWER_VERSION, status="investigation_failed", errors=errors, determination=DETERMINATION)
    j = inv.get("jurisdiction") or req["jurisdiction"]
    base = dict(jurisdiction=j, assumptions=req["assumptions"], component=req["component"], location=req["location"], override=req["override"])
    ecfg = req["energy"] or ({"chargers": int(req["assumptions"]["charging_units"])} if isinstance(req["assumptions"].get("charging_units"), int) and 1 <= req["assumptions"]["charging_units"] <= 24 else None)
    energy = _safe(lambda: lab._energy(ecfg), errors, "energy") if ecfg else None
    stress_raw = _safe(lambda: lab.stress(req["stress"]), errors, "stress_test") if req["stress"] is not None else None
    stress = _stress_view(stress_raw)
    cf = _safe(lambda: lab.counterfactual(req["question"], req["assumptions"], req["energy"], req["stress"] or req["simulation_inputs"]), errors, "counterfactual") if hasattr(lab, "counterfactual") else None
    coord = _safe(lambda: lab.coordination(dict(base)), errors, "coordination") if (j in lab.state.known_j or req["location"]) else None
    impact = _safe(lambda: lab.impact(dict(jurisdiction=j, location=req["location"], override=req["override"], before=req["before"], after=req["assumptions"])), errors, "decision_impact") if req["before"] is not None else None
    evidence = _evidence(lab, inv); official = _safe(lambda: _official(lab, req["question"][:200]), errors, "official_guidance") or []; iv, cv = _impact_view(impact), _coord_view(coord)
    scenario = dict(assumptions=req["assumptions"], before=req["before"], energy_inputs=(energy or {}).get("inputs"), location=req["location"], question=req["question"])
    out = dict(kind="lab_answer", version=ANSWER_VERSION, status=inv.get("status"), question=req["question"],
               scenario=dict(jurisdiction=j, location=req["location"], location_basis=req["location_basis"] or ("resolved from the location" if req["location"] else "chosen by the user"), assumptions=req["assumptions"], before=req["before"], energy_inputs=(energy or {}).get("inputs")),
               investigation=dict(status=inv.get("status"), stop_reason=inv.get("stop_reason"), engine=inv.get("engine"), planner=inv.get("planner"), planner_mode=inv.get("planner_mode"), steps_used=inv.get("steps_used"), llm_calls=inv.get("llm_calls", 0), evidence_pages=evidence, official_pages=official,
                                  gaps=inv.get("gaps"), tools_run=[x["tool"] for x in (inv.get("tool_findings") or [])], tool_findings=inv.get("tool_findings"), run_id=inv.get("run_id"), geography=inv.get("geography"),
                                  trace=[dict(seq=e.get("seq"), node=e.get("node"), tool=e.get("tool"), duration_ms=e.get("duration_ms"), llm_call=bool(e.get("llm_call")), cost_usd_settled=e.get("cost_usd_settled", 0.0), error=e.get("error"), input_sha256=str(e.get("input_sha256", ""))[:12], output_sha256=str(e.get("output_sha256", ""))[:12]) for e in (inv.get("trace") or [])][:60],
                                  trace_origin="events written by the code that did the work during this request; no model reasoning is recorded or shown"),
               engineering=dict(energy=energy, stress=stress_raw, stress_state=_stress_state(req, stress_raw, errors)), decision=dict(impact=iv, coordination=cv), errors=errors, determination=DETERMINATION, human_reviewed=False)
    prompt, tools = build_prompt(req, inv, evidence, energy, iv, cv, official, stress=stress)
    findings = dict(tools); findings.update({k: v for k, v in (("energy_plan", energy), ("decision_impact", iv), ("coordination", cv), ("stress_test", stress)) if v is not None})
    syn = dict(status="not_requested", provider=None, notice="No model synthesis: the deterministic results above are complete on their own.")
    if synth is None: syn = dict(status="disabled", provider=None, reason="disabled", notice="Model synthesis is off. The deterministic investigation, calculations and findings are shown without a model.")
    else:
        r = synth(prompt)
        if not r.get("ok") and r.get("reason") == "disabled": syn = dict(status="disabled", provider=None, reason="disabled", notice="Model synthesis is off. The deterministic investigation, calculations and findings are shown without a model.")
        elif not r.get("ok"): syn = dict(status="unavailable", provider=None, reason=r.get("reason"), notice=str(r.get("message") or "Model synthesis is unavailable.") + " The deterministic results above are unaffected.")
        else:
            try: pts = SY.parse(r["text"]); v = validate_points(pts, lab.ctx, findings, scenario, lab)
            except Exception as e: v = dict(valid_points=[], dropped=[dict(point="(whole response)", reason="unparseable: " + str(e)[:80])], structural_validity_rate=0.0, semantic_entailment="not_checked", human_reviewed=False)
            syn = dict(status="live_generated", provider="Vertex AI (Gemini)", model=r.get("model"), usage=r.get("usage"), cost_upper_bound_usd=r.get("cost_upper_bound_usd"), latency_s=r.get("latency_s"), finish_reason=r.get("finish_reason"), **v,
                       notice="Points were written by a model from the results above, then checked: page quotations by the frozen matcher, tool values and numbers against the actual results. Meaning (semantic entailment) is not checked and nothing here is human-reviewed.")
    out["suntrax"] = _safe(lambda: STX.from_question(req["question"]), errors, "suntrax"); out["affordability"] = _safe(lambda: AFD.from_question(req["question"]), errors, "affordability"); out["synthesis"] = syn; out["prompt_chars"] = len(prompt); out["counterfactual"] = cf; out["answer"] = AF.build(out); out["passport"] = passport(out, lab)
    return out
