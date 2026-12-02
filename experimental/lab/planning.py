"""Developer-facing planning intelligence (lab): considerations, documented dependencies, bottlenecks, who to contact, prepared questions.
Reads data/kb/planning_considerations.json, planning_evidence.json, delay_cases.json, org_questions.json. Deterministic, no model call.
Every item carries a basis (documented | documented_secondary | documented_research | hypothesis | unknown). It never estimates a duration, a cost or an approval outcome,
and it makes no suitability, approval, compliance, engineering or safety finding. A human planner decides."""
import hashlib, json
from . import kb as KB, tools as T, infra as I, stakeholders as SH

ORDER = {"required_input", "must_precede", "triggers", "requires_review"}
EARLY = "start_early_guidance"
DETERMINATION = "none: no suitability, approval, compliance, engineering or safety finding is made, and no duration, cost or outcome is estimated. A human planner decides."

def _c(): return KB.load("planning_considerations")
def _ev(): return KB.load("planning_evidence")
def _cases(): return KB.load("delay_cases")
def _oq(): return KB.load("org_questions")

def applicable(asm):
    """Considerations that apply to this scenario (assumptions already validated by infra.assumptions)."""
    on = {"always"}
    if asm["charging_units"] > 0: on.add("charging")
    if asm["terminal"]: on.add("terminal")
    if asm["pads"] > 1: on.add("multi_pad")
    return [x for x in _c()["considerations"] if set(x["applies_when"]) & on]

def _evidence_view(x):
    reg = _ev()["evidence"]; out = []
    for e in x["evidence"]:
        s = reg.get(e["src"], {})
        out.append(dict(src=e["src"], title=s.get("title"), tier=s.get("tier"), read=s.get("read"), where=e["loc"], says=e["note"], url=s.get("url"), doc_id=s.get("doc_id")))
    return out

def sequence(ids):
    """Layers from DOCUMENTED ordering edges only. Anything else is listed as unordered, never guessed."""
    ids = set(ids); ms = _c()["milestones"]; edges = [e for e in _c()["edges"] if e["relation"] in ORDER and e["basis"] == "documented"
        and (e["source"] in ids or e["source"] in ms) and (e["target"] in ids or e["target"] in ms) and e["source"] != e["target"]]
    nodes = {n for e in edges for n in (e["source"], e["target"])}; level = {n: 0 for n in nodes}
    for _ in range(len(nodes) + 1):
        ch = False
        for e in edges:
            if level[e["target"]] < level[e["source"]] + 1: level[e["target"]] = level[e["source"]] + 1; ch = True
        if not ch: break
    else: raise ValueError("cycle in documented ordering edges")
    layers = {}
    for n, l in level.items(): layers.setdefault(l, []).append(n)
    side = lambda rel: [e for e in _c()["edges"] if e["relation"] == rel and e["source"] in ids and e["target"] in (ids | set(ms))]
    return dict(gates=[dict(layer=l, items=sorted(v)) for l, v in sorted(layers.items())], edges=edges,
                start_early=[e for e in side(EARLY)], may_overlap=side("may_run_in_parallel"), no_dependency_found=side("no_dependency_found"),
                unordered=sorted(ids - nodes),
                reading="Gates follow only ordering that a source states (e.g. FDOT's application needs the zoning determination and FAA paperwork). 'may_overlap' and 'start_early' are documented guidance. 'no_dependency_found' is absence of evidence, not proof of independence.")

def contacts(cons):
    reg = _ev()["organizations"]; mine = {}
    for x in cons:
        for o in x["owners"]: mine.setdefault(o, []).append(x["id"])
    return [dict(id=o, name=reg[o]["name"], role=reg[o]["role"], contact_path=reg[o]["contact"], considerations=ids, source=reg[o]["src"]) for o, ids in sorted(mine.items(), key=lambda kv: -len(kv[1]))]

def questions(orgs, fills):
    out = {}; qs = _oq()["questions"]
    for o in orgs:
        if o in qs:
            out[o] = [dict(q=q["q"].format(**fills), considerations=q["considerations"]) for q in qs[o]]
    return out

def _energy(ctx, asm):
    if asm["charging_units"] < 1: return None
    r = T.run_tool(ctx, "energy_estimate", dict(chargers=asm["charging_units"], charger_kw=350))
    return dict(aircraft_charging_kw=r["aircraft_charging_kw"], chargers=asm["charging_units"], charger_kw_assumed=350,
        note="350 kW per charger is OUR inference from FDOT's two-charger example (700 kW); FDOT does not state a per-charger rating. A planning illustration, not a design. The serving utility's available capacity is unknown and no value is assumed.",
        fdot_planning_baseline_mw=1.0, exceeds_fdot_1mw_baseline=bool(r["aircraft_charging_kw"] >= 1000), tool="energy_estimate (deterministic, no model)")

def _obstacles(ctx, loc):
    if not loc: return None
    try: r = T.run_tool(ctx, "obstacles_near", dict(lat=loc["lat"], lon=loc["lon"], radius_m=3000, k=3))
    except T.ToolError as e: return dict(status="unavailable", message=str(e))
    return dict(status=r.get("status"), radius_m=3000, count=r.get("count"), vintage=r.get("vintage"), tallest=r.get("tallest"), caveat=r.get("caveat"))

def packet(ctx, jurisdiction, assume=None, component=None, location=None, geo=None, brief=None, facts=None, energy=None, touched=None, with_findings=True):
    asm = I.assumptions(assume)
    try: b = brief or SH.build(ctx, jurisdiction, assume, component, location, geo)
    except T.ToolError as e:
        if "unknown jurisdiction" not in str(e): raise
        b = dict(matrix=[], summary=dict(captured_pages=0), sha256="unavailable: no captured documents for this jurisdiction")   # honest stub; nothing substituted
    cons = applicable(asm); ids = [x["id"] for x in cons]; byid = {x["id"]: x for x in cons}
    seq = sequence(ids); en = _energy(ctx, asm); obs = _obstacles(ctx, location)
    rows = {r["id"]: r for r in b["matrix"]}
    touches = {}
    for x in cons:
        iss = [dict(id=i, issue=rows[i]["issue"], captured_pages=len(rows[i]["captured_evidence"]), missing=len(rows[i]["missing_evidence"])) for i in x["issue_ids"] if i in rows]
        touches.setdefault(x["domain"], []).append(dict(id=x["id"], title=x["title"], basis=x["basis"], issues=iss, owners=x["owners"]))
    domains = _c()["domains"]
    investigate = [dict(id=x["id"], title=x["title"], domain=domains[x["domain"]], basis=x["basis"], question=x["question"], unknowns=x["unknowns"], evidence=_evidence_view(x), owners=x["owners"], triggers=x.get("triggers", []), nasa=x.get("nasa_categories", [])) for x in cons if x["basis"] in ("hypothesis", "unknown", "documented_secondary", "documented_research") or x["unknowns"]]
    bott = [dict(id=x["id"], title=x["title"], level=x["bottleneck"]["level"], note=x["bottleneck"]["note"], source=x["bottleneck"]["src"]) for x in cons if x.get("bottleneck")]
    cs = [dict(id=k["id"], name=k["name"], label=k["label"], kind=k["kind"], what_happened=k["what_happened"], documented_cause=k["documented_cause"], cause_basis=k["cause_basis"], limits=k["limits"],
               considerations=[i for i in k["considerations"] if i in byid], sources=[dict(src=s, title=_ev()["evidence"][s]["title"], tier=_ev()["evidence"][s]["tier"], url=_ev()["evidence"][s].get("url")) for s in k["sources"]])
          for k in _cases()["cases"] if any(i in byid for i in k["considerations"])]
    orgs = contacts(cons); fills = dict(peak_kw=(round(en["aircraft_charging_kw"]) if en else "n/a"), chargers=asm["charging_units"], pads=asm["pads"])
    qs = questions([o["id"] for o in orgs], fills)
    nasa = sorted({n for x in cons for n in x["nasa_categories"]})
    missing = [dict(id=x["id"], what=u) for x in cons for u in x["unknowns"]]
    missing += [dict(id=i, what=m["what"]) for i, r in rows.items() for m in r["missing_evidence"][:1]]
    used = sorted({e["src"] for x in cons for e in x["evidence"]}); reg = _ev()["evidence"]
    body = dict(kind="planning_packet", packet_version="pp-0.1", generated_by="AeroCivic lab (offline, deterministic; no model call)", jurisdiction=jurisdiction, conceptual=True, label="CONCEPTUAL. Not a real, proposed or approved site.",
        scenario=dict(assumptions=asm, component=component, location=location),
        touches=dict(by_domain={domains[k]: v for k, v in touches.items()}, counts=dict(considerations=len(cons), by_basis={bb: sum(1 for x in cons if x["basis"] == bb) for bb in sorted({x["basis"] for x in cons})}), nasa_groupings_touched=nasa),
        energy=en, obstacles=obs, investigate=investigate, sequence=seq, delays=dict(documented_bottlenecks=bott, cases=cs, case_gaps=_cases()["gaps"]),
        contacts=orgs, prepared_questions=qs, community=_oq()["likely_community_concerns"],
        evidence=dict(sources=[dict(id=s, title=reg[s]["title"], tier=reg[s]["tier"], read=reg[s]["read"], url=reg[s].get("url")) for s in used], tiers=_ev()["tiers"]),
        missing_information=missing, brief_sha256=b["sha256"], determination=DETERMINATION,
        limitations=["The map is authored from sources read on 2026-11-28; several were read only as search snippets or through a summarizing tool (see each source's 'read' field).", "Local code evidence is limited to what is captured; see brief_sha256 for the underlying evidence matrix.", "Delay evidence is a seed set, not a census; non-Florida cases are comparative only.", "No duration, cost or approval outcome is estimated anywhere in this packet."])
    if with_findings:
        from . import findings as FI
        body["findings"] = FI.build(dict(body, scenario=dict(body["scenario"], jurisdiction_basis=(geo or {}).get("basis"))), facts=facts, energy=energy, brief_summary=b.get("summary"), touched=touched)
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    return body

def consequences(before, after, jur_before=None, jur_after=None):
    """What a design or location change touches, with the documented order it flows through. No durations."""
    a, c = I.assumptions(before), I.assumptions(after); changed = [k for k in ("pads", "charging_units", "terminal", "aircraft_class") if a[k] != c[k]]
    if jur_before and jur_after and jur_before != jur_after: changed.append("jurisdiction")
    A = {x["id"]: x for x in applicable(a)}; B = {x["id"]: x for x in applicable(c)}
    per = {}
    for k in changed:
        hit = [x for x in B.values() if k in x["triggers"]] + [x for i, x in A.items() if i not in B and k in x["triggers"]]
        per[k] = [dict(id=x["id"], title=x["title"], basis=x["basis"], owners=x["owners"], status=("no longer applies" if x["id"] not in B else "applies")) for x in hit]
    touched = {i["id"] for v in per.values() for i in v}; edges = [e for e in _c()["edges"] if e["relation"] in ORDER and e["basis"] == "documented"]
    down, frontier = set(), set(touched)
    while frontier:
        nxt = {e["target"] for e in edges if e["source"] in frontier and e["target"] not in down and e["target"] != e["source"]}; down |= nxt; frontier = nxt
    ms = _c()["milestones"]; titles = {**{i: x["title"] for i, x in B.items()}, **ms}
    return dict(kind="design_change_consequences", changed=changed, touched=per, newly_applicable=[dict(id=i, title=x["title"]) for i, x in B.items() if i not in A], no_longer_applicable=[dict(id=i, title=x["title"]) for i, x in A.items() if i not in B],
                downstream_documented=[dict(id=i, title=titles.get(i, i)) for i in sorted(down)],
                organizations=sorted({o for v in per.values() for it in v for o in it["owners"]}), basis="trigger lists are authored (hypothesis) except where a consideration cites a source; downstream links use documented ordering edges only", determination=DETERMINATION)

def summary(p):
    return dict(considerations=p["touches"]["counts"], documented_bottlenecks=[b["id"] for b in p["delays"]["documented_bottlenecks"]], organizations=len(p["contacts"]), gates=len(p["sequence"]["gates"]), cases=len(p["delays"]["cases"]), packet_sha256=p["sha256"])

def findings_md(F):
    L = ["## 0. Key findings, in priority order", "", "Order rules: " + " ".join(F["rules"]), ""]
    for f in F["findings"]:
        L += [f"### {f['rank']}. {f['title']} ({f['domain']})", "", "**What we found.** " + f["headline"], ""] + [f"- {d['label']}: {d['value']} [{d['kind']}]" for d in f["discovered"]]
        L += ["", "**Why it matters.** " + f["why"], "", "**What it could affect.**"] + [f"- {a['area']} [{a['basis']}]: {a['text']}" for a in f["affects"]]
        L += ["", "**What to do next.**"] + [f"- {s}" for s in f["next_steps"]] + ["", "**Who to coordinate with.** " + "; ".join(c["name"] for c in f["coordinate"]), ""]
        L += ["Questions to ask:"] + [f"- ({q['org_name']}) {q['q']}" for q in f["questions"]]
        k = f["known"]; L += ["", "**Known versus not known.**", "- Documented: " + (" | ".join(k["documented"]) or "none"), "- Dataset values: " + ("; ".join(k["data"]) or "none"), "- Calculated: " + ("; ".join(k["calculated"]) or "none"), "- Assumed: " + ("; ".join(k["assumed"]) or "none"), "- Potential implications (not established): " + (" | ".join(k["implications"][:3]) or "none"), "- Missing: " + ("; ".join(k["missing"][:6]) or "none"), "- Why ranked here: " + "; ".join(f["priority_reasons"] or ["no rule fired; fixed domain order"]), ""]
    return L + [F["determination"], ""]

def to_markdown(p):
    L = ["# Planning packet (conceptual scenario)", "", f"*{p['label']}*  Jurisdiction used: **{p['jurisdiction']}**. Packet {p['packet_version']}, evidence sha256 `{p['brief_sha256'][:12]}`.", "", "> " + p["determination"], ""]
    a = p["scenario"]["assumptions"]; L += [f"Scenario inputs: {a['pads']} pad(s), {a['charging_units']} charging unit(s), terminal {'yes' if a['terminal'] else 'no'}, aircraft class {a['aircraft_class']}.", ""]
    if p.get("findings"): L += findings_md(p["findings"])
    L += ["## 1. What this proposal touches", ""]
    for d, items in p["touches"]["by_domain"].items(): L += [f"**{d}**"] + [f"- {i['title']} ({i['basis'].replace('_', ' ')})" for i in items] + [""]
    if p["energy"]: L += [f"Charging illustration: {p['energy']['aircraft_charging_kw']:.0f} kW of aircraft charging ({p['energy']['chargers']} x {p['energy']['charger_kw_assumed']} kW, our inference). {p['energy']['note']}", ""]
    if p["obstacles"]: L += [f"Known obstacle records near the point (FAA obstacle file, not a survey): status {p['obstacles']['status']}, count {p['obstacles'].get('count')}.", ""]
    L += ["## 2. What needs investigation first", ""]
    for x in p["investigate"][:14]: L += [f"- **{x['title']}** ({x['basis'].replace('_', ' ')}): " + "; ".join(x["unknowns"][:2])]
    L += ["", "## 3. Order and overlap (documented only)", ""]
    for g in p["sequence"]["gates"]: L += [f"- Gate {g['layer'] + 1}: " + ", ".join(g["items"])]
    for e in p["sequence"]["start_early"]: L += [f"- Start early (guidance): {e['source']}. {e['note']}"]
    for e in p["sequence"]["may_overlap"]: L += [f"- May overlap: {e['source']} and {e['target']}. {e['note']}"]
    L += ["- No source we read orders these, so decide with counsel: " + ", ".join(p["sequence"]["unordered"]), ""]
    L += ["## 4. Potential delays and dependencies", ""]
    for b in p["delays"]["documented_bottlenecks"]: L += [f"- **{b['title']}**: {b['note']}"]
    for k in p["delays"]["cases"]: L += [f"- [{k['label']}] {k['name']}: {k['documented_cause']} ({k['cause_basis']})"]
    L += ["", "Gaps in the case evidence: " + "; ".join(p["delays"]["case_gaps"]), "", "## 5. Who to contact", ""]
    for o in p["contacts"]: L += [f"- **{o['name']}**: {o['role']}. Path: {o['contact_path']}"]
    L += ["", "## 6. Prepared questions (drafts; none sent)", ""]
    for o, qs in p["prepared_questions"].items():
        L += [f"**{next(c['name'] for c in p['contacts'] if c['id'] == o)}**"] + [f"- {q['q']}" for q in qs] + [""]
    L += ["## 7. Supporting evidence and what is missing", ""] + [f"- [{s['tier']}] {s['title']}: {s['read']}" for s in p["evidence"]["sources"]]
    L += ["", "Missing or unknown:"] + [f"- {m['what']}" for m in p["missing_information"][:20]] + ["", "Limitations:"] + [f"- {x}" for x in p["limitations"]]
    return "\n".join(L)
