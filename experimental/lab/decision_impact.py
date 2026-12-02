"""Decision Impact Engine (lab). One workflow: baseline scenario -> change an infrastructure assumption -> which stakeholder dependencies move -> reinvestigate the relevant evidence
(real tool run, no model unless a planner is injected) -> potential conflicts and open questions -> consolidated action register -> comparative brief.
Every finding carries: what changed, why it matters, what supports it (source ids and captured pages), its basis (documented / derived / hypothesis) and a human-review flag.
It lists provisions to read and questions to ask. It makes no suitability, compliance, safety or feasibility finding."""
import hashlib, html, json
from . import coordination as CO, stakeholders as SH, infra as I, agent as A, planner as P, tools as T
REINVEST = {   # change -> the question the agent investigates; wording is ours, a retrieval prompt, not a legal test
    "pads": "number of landing pads or landing areas at one heliport or vertiport, spacing and capacity",
    "charging_units": "electrical charging equipment, battery storage and fire protection at a heliport or vertiport",
    "terminal": "passenger terminal or accessory building at a heliport or vertiport, parking and occupancy",
    "aircraft_class": "aircraft size, weight class and noise at a heliport or vertiport",
    "jurisdiction": "heliport or vertiport definition where allowed and approval process",
}
ACTION_FOR = {
    "pads": "Re-check the landing-area notice, design-criteria and ground-access questions for the new pad count",
    "charging_units": "Ask the local building/fire and utility offices what applies to the new charging load",
    "terminal": "Confirm which land-use, accessibility and ground-access provisions a passenger terminal adds",
    "aircraft_class": "Confirm which design reference and noise or test data apply to the new aircraft size class",
    "jurisdiction": "Re-run the whole brief for the new jurisdiction and recheck the documented approval sequence",
}
def _counts(r): return dict(captured=len(r["captured_evidence"]), identified=len(r["identified_sources"]), official_captured=len(r.get("official_captured", [])), missing=len(r["missing_evidence"]), questions=len(r["unresolved_questions"]), map_facts=sum(1 for f in r.get("geographic_facts", []) if f["status"] in ("ok", "none_at_point")))
def run(ctx, b0, b1, before, after, jur_before=None, location=None, planner_factory=None, geo=None):
    """b0, b1: briefs for the baseline and the changed scenario (same location and jurisdiction policy). before/after: assumption dicts."""
    jur = b1["jurisdiction"]; a, c = I.assumptions(before), I.assumptions(after); changed = [k for k in a if a[k] != c[k]]
    imp = CO.impact(ctx, jur, before, after, None, None, jur_before, geo); g = CO.graph(b1); conf = CO.conflicts(b1); r0 = CO.issue_map(b0) if False else {r["id"]: r for r in b0["matrix"]}; r1 = {r["id"]: r for r in b1["matrix"]}
    local_has_docs = jur in ctx.state.known_j and bool(ctx.state.docs_for(jur)); findings = []; reviews = []
    # one reinvestigation per changed assumption (bounded: <=4 changes x <=6 steps), restricted to the resolved jurisdiction's own corpus
    rein = {}
    for k in changed:
        q = REINVEST[k]
        if not local_has_docs: rein[k] = dict(status="evidence_gap", reason=f"No local-code documents are captured for {jur}; nothing was searched in another jurisdiction.", pages=[], gaps=[dict(code="no_documents_captured", jurisdiction=jur)], steps=0, llm_calls=0, engine=None, question=q); continue
        inv = A.Investigator(ctx, (planner_factory() if planner_factory else P.HeuristicPlanner()), max_steps=6, run_id="impact-" + k); res = inv.run(q, jur, dict(assumptions=c, **({"location": location} if location else {})))
        rein[k] = dict(status=res["status"], pages=[dict(doc_id=e["doc_id"], page=e["page"], terms=e.get("matched_terms", [])[:4]) for e in res["evidence_pages"][:6]], gaps=[dict(code=x["code"]) for x in res["gaps"]], steps=res["steps_used"], llm_calls=res["llm_calls"], engine=res["engine"], question=q, trace_events=res["trace_events"], frontier_missing=[t["target"] for t in ((res.get("frontier") or {}).get("read_next") or [])[:5]])
    off = {}
    for k in changed:
        o = T.run_tool(ctx, "search_official", dict(query=REINVEST[k], k=3)); off[k] = o
    for it in imp["issues_touched"]:
        x0, x1 = r0.get(it["issue_id"]), r1[it["issue_id"]]; ripple = [e for e in imp["downstream_links"] if e["source"] == it["issue_id"]]
        supports = [dict(kind="official_source", id=s["id"], title=s["title"], url=s["url"], tier=s["tier"]) for s in x1["identified_sources"] + x1.get("official_captured", [])] + [dict(kind="local_code_page", doc_id=e["doc_id"], page=e["page"]) for e in x1["captured_evidence"]] + [dict(kind="map_fact", layer=f["layer"], status=f["status"]) for f in x1.get("geographic_facts", [])]
        basis = sorted({r["basis"] for r in it["reasons"]}, key=["documented", "derived", "hypothesis"].index)[0]
        why = f"{'; '.join(sorted({r['why'] for r in it['reasons']}))} It touches {len(it['stakeholders'])} stakeholder perspective(s)" + (f" and feeds {len(ripple)} downstream step(s)." if ripple else ".")
        flags = ["requires human review"]
        if basis == "hypothesis": flags.append("basis is our prompt, not a source")
        if not x1["captured_evidence"] and "local" in it["stakeholders"]: flags.append(f"no local-code pages relevant to this issue found for {jur} (keyword-only matches are not counted)")
        if any(not s.get("ingested") for s in x1["identified_sources"]): flags.append("official sources identified but not read by the tool")
        if any(cf for cf in conf if it["issue_id"] in cf["issues"]): flags.append("potential conflict to reconcile")
        findings.append(dict(issue_id=it["issue_id"], issue=it["issue"], stakeholders=it["stakeholders"], changes=[dict(change=r["change"], from_=r["from_"], to=r["to"]) for r in it["reasons"]], basis=basis, why_it_matters=why,
                             investigate_by=[dict(stakeholder=SH.ROLES[s][0], category=CO.CATEGORY[s]) for s in it["stakeholders"]], next_actions=[a["action"] for a in CO.register(b1) if a["issue_id"] == it["issue_id"]][:4], evidence_before=_counts(x0) if x0 else None, evidence_after=_counts(x1), supports=supports, new_questions=it["new_questions"], downstream=ripple, review_flags=flags))
    # consolidated action register: standing actions on touched issues + change-raised + evidence-derived
    ids = {f["issue_id"] for f in findings}; actions = []
    for act in CO.register(b1):
        if act["issue_id"] in ids: actions.append(dict(act, origin="standing action on an affected issue"))
    for k in changed:
        affected = [f for f in findings if any(c["change"] == k for c in f["changes"])]; cats = sorted({CO.CATEGORY[s] for f in affected for s in f["stakeholders"]})
        actions.append(dict(id=f"change#{k}", issue_id=None, issue=f"change: {k}", action=ACTION_FOR[k], suggested_categories=cats, assigned_to=None, assignment_note="Suggested categories only; nobody assigned or contacted.", status="open", review="unreviewed", origin="raised by the change"))
        for t in rein[k].get("frontier_missing", []): actions.append(dict(id=f"gap#{k}:{t}", issue_id=None, issue=f"evidence gap after reinvestigation ({k})", action=f"Capture {t}: cited by retrieved pages, not in the corpus", suggested_categories=["local government or industry"], assigned_to=None, assignment_note="Suggested categories only.", status="open", review="unreviewed", origin="derived from reinvestigation"))
    for cf in conf:
        if set(cf["issues"]) & ids: actions.append(dict(id=f"conflict#{cf['id']}", issue_id=None, issue="potential conflict", action=cf.get("next") or "Reconcile the gap with the relevant offices", suggested_categories=[CO.CATEGORY[s] for s in cf.get("between", []) if s in CO.CATEGORY], assigned_to=None, assignment_note="Suggested categories only.", status="open", review="unreviewed", origin="potential conflict"))
    stk = {s: dict(issues=[f["issue"] for f in findings if s in f["stakeholders"]], questions=sum(len(f["new_questions"]) for f in findings if s in f["stakeholders"])) for s in CO.ST}
    out = dict(kind="decision_impact", conceptual=True, jurisdiction=jur, jurisdiction_basis=(b1.get("geography") or {}).get("jurisdiction_basis"), resolution=(b1.get("geography") or {}).get("resolution"), changed=[dict(key=k, from_=a[k], to=c[k]) for k in changed],
               baseline=dict(assumptions=a, brief_sha256=b0["sha256"], summary=b0["summary"]), after=dict(assumptions=c, brief_sha256=b1["sha256"], summary=b1["summary"]), findings=findings, stakeholders=stk,
               reinvestigation=rein, official_search={k: dict(state=v["state"], hits=len(v["results"])) for k, v in off.items()}, conflicts=[dict(id=x["id"], text=x["text"], basis=x["basis"], limits=x["limits"], status=x["status"]) for x in conf if set(x["issues"]) & ids],
               action_register=actions, human_review=[dict(finding=f["issue"], flags=f["review_flags"]) for f in findings], dependency_graph=dict(counts=g["counts"]),
               determination="none: lists what moved, why, what supports it and what a human must check. No suitability, compliance, safety, feasibility or approval finding. Dimensions and layouts are illustrative.",
               limitations=["Trigger rules are authored by the AeroCivic team; 'hypothesis' rows are prompts.", "Reinvestigation retrieves pages; it does not read or apply them.", f"Local-code evidence exists for: {', '.join(sorted(j for j in ctx.state.known_j if ctx.state.docs_for(j))) or 'none'}.", "Federal and state sources are identified, and ingested only where the corpus manifest says so."], human_reviewed=False)
    out["sha256"] = hashlib.sha256(json.dumps(out, sort_keys=True, default=str).encode()).hexdigest()
    return out
def to_markdown(r):
    L = ["# AeroCivic Decision Impact Brief (CONCEPTUAL)", "", f"**Executive summary:** {len(r['findings'])} issue(s) affected across {sum(1 for v in r['stakeholders'].values() if v['issues'])} of 4 stakeholder perspectives; {sum(1 for v in r['reinvestigation'].values() if v['status'] == 'evidence_gap')} of {len(r['reinvestigation'])} re-searches hit an evidence gap; {len(r['conflicts'])} potential conflict(s); {len(r['action_register'])} suggested actions. Nothing here is a compliance, suitability or safety finding.", "", f"Jurisdiction used: **{r['jurisdiction']}** ({(r.get('jurisdiction_basis') or 'chosen').replace('_', ' ')}). " + "; ".join(f"**{c['key']}**: {c['from_']} → {c['to']}" for c in r["changed"] or [dict(key='no change', from_='', to='')]), "", f"> {r['determination']}", "",
         f"Baseline brief {r['baseline']['brief_sha256'][:12]} vs changed brief {r['after']['brief_sha256'][:12]}.", "", "## Stakeholders affected"]
    for s, v in r["stakeholders"].items(): L.append(f"- **{SH.ROLES[s][0]}**: {len(v['issues'])} issue(s), {v['questions']} new question(s)" + (": " + "; ".join(v["issues"]) if v["issues"] else ""))
    L += ["", "## What changed, why it matters, what supports it"]
    for f in r["findings"]:
        L += ["", f"### {f['issue']}", f"- Changes: " + "; ".join(f"{c['change']} {c['from_']} → {c['to']}" for c in f["changes"]) + f" (basis: **{f['basis']}**)", f"- Why it matters: {f['why_it_matters']}", f"- Evidence before → after: {json.dumps(f['evidence_before'])} → {json.dumps(f['evidence_after'])}",
              "- Supported by: " + ("; ".join((s.get("title") or f"{s.get('doc_id')} p.{s.get('page')}" if s["kind"] != "map_fact" else f"map fact {s['layer']} ({s['status']})") + f" [{s['kind']}]" for s in f["supports"]) or "nothing captured (gap)"),
              "- Who investigates: " + "; ".join(i['stakeholder'] for i in f["investigate_by"]), "- New questions: " + "; ".join(f["new_questions"]), "- Next actions: " + "; ".join(f["next_actions"]), "- **Human review:** " + "; ".join(f["review_flags"])]
    L += ["", "## Reinvestigation (real tool runs)"]
    for k, v in r["reinvestigation"].items(): L.append(f"- {k}: {v['status']}; {len(v['pages'])} page(s)" + (" " + ", ".join(f"{p['doc_id']} p.{p['page']}" for p in v["pages"]) if v["pages"] else "") + f"; {v['steps']} step(s), {v['llm_calls']} model call(s)" + (f"; {v.get('reason', '')}" if v.get("reason") else ""))
    L += ["", "## Potential conflicts and gaps (to reconcile; not findings)"] + [f"- [{c['basis']}] {c['text']} Limits: {c['limits']}" for c in r["conflicts"]]
    L += ["", "## Consolidated action register (suggested categories; nobody assigned)"] + [f"- [{a['origin']}] {a['action']} ({', '.join(a['suggested_categories'])})" for a in r["action_register"]]
    L += ["", "## Requires human review"] + [f"- {h['finding']}: {'; '.join(h['flags'])}" for h in r["human_review"]] + ["", "## Limitations"] + [f"- {x}" for x in r["limitations"]] + ["", f"Content hash: {r['sha256']}"]
    return "\n".join(L)
def to_html(r):
    e = html.escape; body = "<ul>" + "".join(f"<li>{e(l[2:])}</li>" if l.startswith("- ") else "" for l in to_markdown(r).split("\n")) + "</ul>"
    parts = [f"<!doctype html><html lang=en><meta charset=utf-8><title>Decision Impact Brief (conceptual)</title><style>body{{font:14px/1.5 system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px}}h2{{border-bottom:1px solid #ccc}}.w{{color:#8a4b00}}</style><h1>AeroCivic Decision Impact Brief</h1><p class=w><b>CONCEPTUAL.</b> {e(r['determination'])}</p>",
             f"<p>Jurisdiction used: <b>{e(r['jurisdiction'])}</b> ({e((r.get('jurisdiction_basis') or 'chosen').replace('_', ' '))}). Changes: " + e("; ".join(f"{c['key']}: {c['from_']} → {c['to']}" for c in r["changed"])) + "</p><h2>What changed, why it matters, what supports it</h2>"]
    for f in r["findings"]:
        parts.append(f"<h3>{e(f['issue'])}</h3><ul><li>Basis: <b>{e(f['basis'])}</b>. {e(f['why_it_matters'])}<li>Evidence before → after: {e(json.dumps(f['evidence_before']))} → {e(json.dumps(f['evidence_after']))}<li>Supported by: " + e("; ".join((s.get("title") or f"{s.get('doc_id')} p.{s.get('page')}") if s["kind"] != "map_fact" else f"map fact {s['layer']} ({s['status']})" for s in f["supports"]) or "nothing captured (gap)") + "<li>New questions: " + e("; ".join(f["new_questions"])) + f"<li class=w><b>Human review:</b> {e('; '.join(f['review_flags']))}</ul>")
    parts.append("<h2>Reinvestigation (real tool runs)</h2><ul>" + "".join(f"<li>{e(k)}: {e(v['status'])}, {len(v['pages'])} page(s), {v['steps']} step(s), {v['llm_calls']} model call(s) {e(v.get('reason', ''))}" for k, v in r["reinvestigation"].items()) + "</ul><h2>Potential conflicts and gaps</h2><ul>" + "".join(f"<li>[{e(c['basis'])}] {e(c['text'])} <i>Limits: {e(c['limits'])}</i>" for c in r["conflicts"]) + "</ul><h2>Consolidated action register (suggested categories; nobody assigned)</h2><ul>" + "".join(f"<li>[{e(a['origin'])}] {e(a['action'])} ({e(', '.join(a['suggested_categories']))})" for a in r["action_register"]) + "</ul><h2>Limitations</h2><ul>" + "".join(f"<li>{e(x)}" for x in r["limitations"]) + f"</ul><p>Content hash {e(r['sha256'])}. Generated offline; no model call.</p></html>")
    return "".join(parts)
def to_csv(r):
    import csv, io
    s = io.StringIO(); w = csv.writer(s); w.writerow(["origin", "issue", "action", "suggested_categories", "assigned_to", "status", "review"])
    for a in r["action_register"]: w.writerow([a["origin"], a["issue"], a["action"], " | ".join(a["suggested_categories"]), "", a["status"], a["review"]])
    return s.getvalue()

# ---------- regulatory change: current guidance vs proposed replacement ----------
def regulatory_change(ctx, b, jur, geo=None):
    """Uses only the registered version relations (stakeholders.SOURCES). It does NOT compare provisions: that needs both texts ingested. Draft and current are labelled separately throughout."""
    pairs = [(d, SH.SRC[r["target"]]) for d in SH.SOURCES if d.get("status") == "draft" for r in d["relations"] if r["type"] == "would_supersede" and r["target"] in SH.SRC]
    rows = []; edges = CO.EDGES
    for draft, cur in pairs:
        both = bool(SH.INGESTED.get(draft["id"])) and bool(SH.INGESTED.get(cur["id"]))
        for it in SH.ISSUES:
            if cur["id"] not in it["src"] and draft["id"] not in it["src"]: continue
            row = next(r for r in b["matrix"] if r["id"] == it["id"])
            down = [dict(to=e[1], relation=e[2], basis=e[3]) for e in edges if e[0] == it["id"]]; up = [dict(from_=e[0], relation=e[2], basis=e[3]) for e in edges if e[1] == it["id"]]
            local = T.run_tool(ctx, "search_pages", dict(jurisdiction=jur, query="Advisory Circular Engineering Brief FAA heliport design standard", k=3)) if jur in ctx.state.known_j and ctx.state.docs_for(jur) else None
            rows.append(dict(issue_id=it["id"], issue=it["issue"],
                what_changed=f"Current: {cur['title']} ({cur['version']}). Proposed: {draft['title']} ({draft['version']}), which would cancel the current document ONLY upon final publication. Provision-level differences are {'not computed here' if not both else 'not computed here (both texts are ingested; a person must compare them)'}.",
                why_it_matters=f"{it['issue']} currently relies on the current guidance; a final replacement could change the criteria planners and applicants are pointed to, and any local code or approval condition that cites the current document by name.",
                investigate=[dict(stakeholder=SH.ROLES[s][0], category=CO.CATEGORY[s]) for s in it["who"]],
                evidence=dict(current=dict(id=cur["id"], status=cur["status"], version=cur["version"], url=cur["url"], read_by_tool=bool(SH.INGESTED.get(cur["id"]))), draft=dict(id=draft["id"], status="draft (not a requirement)", version=draft["version"], url=draft["url"], read_by_tool=bool(SH.INGESTED.get(draft["id"]))),
                              local_pages_mentioning_faa_guidance=[dict(doc_id=x["doc_id"], page=x["page"], terms=x["matched_terms"][:4]) for x in local["results"]] if local else [], local_state=("searched" if local else f"no local-code pages captured for {jur}; nothing searched elsewhere")),
                unresolved_dependencies=[f"Final publication date of the replacement is unknown; comments on the draft are due 2027-01-11 per the FAA page (updated 2026-10-23); the final publication date is not stated and is unverified.", "AC 150/5390-2D (also to be cancelled) is not separately registered or ingested.", f"Neither text is ingested; provision comparison is blocked." if not both else "Both texts ingested: provision comparison is a human task."] + [f"{d['relation']} -> {d['to']} ({d['basis']})" for d in down] + [f"{u['relation']} <- {u['from_']} ({u['basis']})" for u in up],
                next_actions=["Read EB 105A in full (its 67 pages are in the lab corpus and citable); ingest the draft AC only after its reuse terms are reviewed.", "Track final publication and any effective-date or transition text; until then treat EB 105A as the current guidance.", "Ask the FAA Airports office which document applies to a proposal filed before final publication.", "Check whether local ordinances or approval conditions name EB 105A or AC 150/5390-2D and would need updating."],
                human_review=["requires human review", "draft guidance is not a requirement"]))
    out = dict(kind="regulatory_change", conceptual=True, jurisdiction=jur, current_vs_draft=[dict(current=c["id"], draft=d["id"], current_status=c["status"], draft_status=d["status"]) for d, c in pairs], findings=rows,
               determination="none: shows which issues rely on guidance that a draft would replace, and what a person must check. No claim about what the draft provisions say or whether any design would comply.",
               limitations=["Version relationships come from the FAA draft page read on the registration date.", "No provision-level comparison without ingested texts.", "Comment deadline 2027-01-11 is from the FAA page read 2026-11-28 (page updated 2026-10-23); final publication date is unverified."], human_reviewed=False)
    out["sha256"] = hashlib.sha256(json.dumps(out, sort_keys=True, default=str).encode()).hexdigest(); return out
def reg_markdown(r):
    L = ["# AeroCivic Regulatory Change Brief (CONCEPTUAL)", "", f"> {r['determination']}", "", "Current vs DRAFT: " + "; ".join(f"{x['current']} ({x['current_status']}) ← proposed {x['draft']} ({x['draft_status']})" for x in r["current_vs_draft"]), ""]
    for f in r["findings"]:
        L += [f"## {f['issue']}", f"- **What changed:** {f['what_changed']}", f"- **Why it matters:** {f['why_it_matters']}", "- **Who investigates (suggested categories; nobody assigned):** " + "; ".join(f"{i['stakeholder']} ({i['category']})" for i in f["investigate"]),
              f"- **Evidence:** current [{f['evidence']['current']['id']}]({f['evidence']['current']['url']}) status {f['evidence']['current']['status']}; DRAFT [{f['evidence']['draft']['id']}]({f['evidence']['draft']['url']}); local: {f['evidence']['local_state']}", "- **Unresolved dependencies:**"] + [f"  - {u}" for u in f["unresolved_dependencies"]] + ["- **Next actions:**"] + [f"  - {a}" for a in f["next_actions"]] + [f"- **Review:** {'; '.join(f['human_review'])}", ""]
    return "\n".join(L + ["## Limitations"] + [f"- {x}" for x in r["limitations"]] + ["", f"Content hash: {r['sha256']}"])
