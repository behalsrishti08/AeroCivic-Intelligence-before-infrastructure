"""'Where does this come from?': one provenance record per significant finding, calculation or recommendation, shared by the UI and every export.
Each record has a KIND (exactly one of six), the source with its verification state, the method, the inputs, and the limits. Built from the same data the brief shows; nothing here is a model output."""
import html as _h
KINDS = {
    "official_data": "Official data: published by the named agency or dataset owner",
    "user_assumption": "Your assumption: chosen in this workspace, not measured",
    "deterministic_calculation": "Deterministic calculation: arithmetic or rules, reproducible, no model",
    "retrieved_evidence": "Retrieved evidence: pages found in captured documents, with citations",
    "ai_interpretation": "AI interpretation: written by a language model from evidence",
    "unavailable": "Unavailable: not known or not verified; shown so the gap is visible",
}
def rec(id, claim, kind, source="", verification="", method="", inputs=None, limits="", url=""):
    assert kind in KINDS, kind
    return dict(id=id, claim=claim, kind=kind, kind_label=KINDS[kind], source=source, url=url, verification=verification, method=method, inputs=inputs or [], limits=limits)
def build(brief=None, energy=None, questions=None, projects=None, assumptions=None, jurisdiction=None, geo_basis=None):
    R = {}; a = assumptions or {}
    if energy:
        src = energy["source"]; i = energy["inputs"]
        R["energy_inputs"] = rec("energy_inputs", f"{i['chargers']} chargers x {i['charger_kw']} kW, {i['simultaneous']} charging at once", "user_assumption", source="Chosen in the Plan step", method="Entered or defaulted by the user; the 350 kW default is our assumption",
            limits="The charger rating is not stated by the FDOT table. BETA's Charge Cube is rated 320 kW in its own spec table; 350 kW appears in its marketing text. Check the rating with the aircraft manufacturer.")
        R["energy_peak"] = rec("energy_peak", f"Estimated peak demand {energy['peak']['total_peak_kw']:,.0f} kW", "deterministic_calculation", source="AeroCivic electricity calculator", method="chargers charging at once x kW per charger, plus ancillary loads if the FDOT example loads are switched on",
            inputs=["energy_inputs"], verification="Arithmetic reproduced by tests; the FDOT reference case reproduces 1,223 kW exactly", limits="Not a utility load study; ignores diversity, charge curves, demand charges and aircraft availability.")
        R["fdot_reference"] = rec("fdot_reference", "FDOT reference: 2-charger vertiport = 1,223 kW; at least 1 MW should be planned", "official_data", source=f"{src['title']}, {src['date']}, table \"{src['table']}\", section {src['section']}", url=src["url"],
            verification="Read from the PDF text on 2026-11-28, rows re-added. " + src["printed_page"] + ".", method="Table rows quoted as numbers; the 1 MW figure is a planning statement, not a requirement", limits="The source gives 700 kW for two simultaneous eVTOL chargers and no per-charger rating. It says actual needs depend on manufacturer specifications and owner/operator needs.")
        R["grid"] = rec("grid", "Whether the serving utility can supply this demand", "unavailable", source="Serving utility", verification="Not known", method="No utility-capacity dataset is loaded; substation locations do not show available capacity", limits="Only the utility can say what capacity exists and how long an upgrade would take.")
        if energy.get("stakeholders"): R["energy_stakeholders"] = rec("energy_stakeholders", "Utility, aircraft manufacturer and fire/emergency as contextual stakeholders", "deterministic_calculation", source="AeroCivic electricity calculator", method="Added whenever an energy estimate is shown; no participation or agreement is implied", limits="Hypothesis about who should be consulted, not a finding.")
    R["faa_guidance"] = rec("faa_guidance", "FAA EB 105A is current; draft AC 150/5390-4 would replace it once final", "official_data", source="FAA Airports, AAM infrastructure pages", url="https://www.faa.gov/airports/new_entrants/aam_infrastructure",
        verification="FAA pages read 2026-11-28 (page updated 2026-10-23); the documents themselves are not ingested or read end to end", method="Status and dates from the FAA pages", limits="Provision-level differences are not computed. A draft is not a requirement. Comment deadline 2027-01-11 per the FAA page.")
    if questions: R["planning_questions"] = rec("planning_questions", "The 'planning questions to consider' list", "unavailable", source=f"{questions['source']['title']}, {questions['source']['date']}", verification="The guidebook PDF has not been opened; topics are paraphrased by us and not checked against its pages", method="Our wording of topic areas", limits="Not a quotation of the guidebook; not a checklist FDOT requires.")
    if projects: R["projects"] = rec("projects", "Documented comparable projects", "official_data", source="Public agency and project pages listed per project", verification="Seed list read from public pages on 2026-11-28; each entry carries its URLs and dates", method="Deterministic retrieval, Florida first; no causes inferred", limits="Not a census. No rejected or cancelled siting decision has been verified yet.")
    if brief:
        sm = brief["summary"]; cap = sm.get("captured_pages", 0)
        R["matrix"] = rec("matrix", f"{sm['issues']} planning questions linked to four stakeholder perspectives", "deterministic_calculation", source="AeroCivic planning-question rules", method="Each question is linked by rule to the sources and components it touches; your layout choices select which apply",
            verification="Rules reviewed by us; sources are identified by URL", limits="The links are our mapping, not an agency finding. No suitability, approval, compliance, engineering or safety conclusion is made.")
        R["local_evidence"] = rec("local_evidence", f"{cap} captured pages support this brief for {jurisdiction or brief.get('jurisdiction')}" if cap else f"No local code pages are captured for {jurisdiction or brief.get('jurisdiction')}", "retrieved_evidence" if cap else "unavailable",
            source="Captured document pages (page-level, with document and page numbers)" if cap else "Official local code identified but not yet ingested", verification="Each cited page can be opened with 'Show text'" if cap else "Ingest needs the official PDF and a reuse review by the project owner",
            method="Keyword and cross-reference retrieval over captured pages; no model", limits="Retrieval lists provisions to read. It does not interpret them. Absence of a hit is not proof that no rule exists.")
    R["scenario"] = rec("scenario", "Alternative versus your proposal", "deterministic_calculation", source="AeroCivic calculator and planning-question rules", method="Same calculations run on the alternative layout and charger count",
        inputs=["energy_inputs"], limits="Compares assumptions only; no engineering or environmental effect is calculated.")
    if geo_basis: R["jurisdiction"] = rec("jurisdiction", f"Jurisdiction: {jurisdiction}", "official_data", source="Public boundary data", verification=str(geo_basis), method="Point-in-polygon on the boundary layer", limits="Verify with the local government before relying on it.")
    R["ai"] = rec("ai", "AI interpretation", "ai_interpretation", source="None in this brief", verification="0 model calls were made to produce this brief", method="Gemini integration is built and tested offline; it is not enabled until the project owner approves live calls", limits="Nothing in this brief was written by a language model.")
    return R
def markdown(R):
    L = ["## Where does this come from?", "", "Every item is classified as one of: " + "; ".join(k.replace("_", " ") for k in KINDS) + ".", ""]
    for r in R.values():
        L += [f"- **{r['claim']}** ({r['kind'].replace('_', ' ')})", f"  - Source: {r['source']}" + (f" <{r['url']}>" if r["url"] else ""), f"  - Verification: {r['verification'] or 'n/a'}", f"  - Method: {r['method'] or 'n/a'}", f"  - Limits: {r['limits'] or 'n/a'}"]
    return "\n".join(L)
def html(R):
    e = _h.escape; rows = "".join(f"<tr><td>{e(r['claim'])}</td><td>{e(r['kind'].replace('_', ' '))}</td><td>{e(r['source'])}" + (f" (<a href=\"{e(r['url'])}\">link</a>)" if r["url"] else "") + f"</td><td>{e(r['verification'])}</td><td>{e(r['method'])}</td><td>{e(r['limits'])}</td></tr>" for r in R.values())
    return "<section><h2>Where does this come from?</h2><table border=\"1\" cellpadding=\"4\" style=\"border-collapse:collapse;font-size:12px\"><tr><th>Item</th><th>Type</th><th>Source</th><th>Verification</th><th>Method</th><th>Limits</th></tr>" + rows + "</table></section>"

def excerpt(ctx, doc_id, page, terms, n=260):
    """A short passage around the first matched term from a captured page (private working copy, cited by document and page; never the whole page)."""
    t = " ".join(str(ctx.state.page.get((doc_id, page), "")).split())
    if not t: return ""
    i = min([k for k in (t.lower().find(x.lower()) for x in terms) if k >= 0] or [0]); a = max(0, i - n // 3); s = t[a:a + n]
    return ("…" if a else "") + s + ("…" if a + n < len(t) else "")
def excerpts_for(brief, ctx, per_issue=1):
    out = []
    for r in brief["matrix"]:
        for e in r["captured_evidence"][:per_issue]:
            x = excerpt(ctx, e["doc_id"], e["page"], e.get("matched_terms") or [])
            if x: out.append(dict(issue_id=r["id"], issue=r["issue"], doc_id=e["doc_id"], page=e["page"], matched_terms=e.get("matched_terms", []), text=x, scope="local code"))
        for o in r.get("official_captured", [])[:per_issue]:   # federal/state guidance that has been read (never substitutes for local code)
            did = o["id"].replace("-", "_")
            try: hits = [h for h in ctx.state.search(r["issue"], "__official__", k=8)["results"] if h["doc_id"] == did]
            except Exception: hits = []
            if hits:
                h = hits[0]; x = excerpt(ctx, did, h["page"], h.get("matched_terms") or [])
                if x: out.append(dict(issue_id=r["id"], issue=r["issue"], doc_id=did, page=h["page"], matched_terms=h.get("matched_terms", []), text=x, scope="federal/state guidance (not local code)"))
    return out
def excerpts_markdown(X):
    if not X: return "## Supporting excerpts\n\nNo captured page matched any planning question for this jurisdiction, so there are no excerpts to show."
    return "\n".join(["## Supporting excerpts", "", "Short passages from captured pages, each cited by document and page. They are retrieved text, not interpretation."] + [f"- **{x['issue']}** ({x['doc_id']} p.{x['page']}, PDF page; {x.get('scope', 'local code')}): “{x['text']}”" for x in X])
def excerpts_html(X):
    e = _h.escape
    return "<section><h2>Supporting excerpts</h2>" + ("".join(f"<p><b>{e(x['issue'])}</b> ({e(x['doc_id'])} p.{x['page']}): &ldquo;{e(x['text'])}&rdquo;</p>" for x in X) or "<p>No captured page matched any planning question for this jurisdiction.</p>") + "</section>"
