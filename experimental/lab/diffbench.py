"""v2: stress test and controlled comparison are SEPARATE. Controlled = every arm gets the SAME correct jurisdiction, scenario and available corpus (and, for model arms, the SAME model; model arms are gated, not run). Ablations remove one AeroCivic component at a time.
Controlled comparison harness (offline arms). Same tasks, four arms. Gemini-alone is NOT run here (needs APPROVAL.json); it is reported as pending.
Scores are DETERMINISTIC STRUCTURAL CHECKS only. They are not relevance, correctness or usefulness; human-reviewed gold labels are pending and are never created here.
Arms: conventional_rag = keyword search of the selected jurisdiction's pages, top-k, no geography, no dependencies, no gap reporting.
agentic_rag = the bounded Investigator (heuristic planner), jurisdiction as selected, no geography. aerocivic_full = geographic resolution + brief + dependency graph + impact."""
import time
from . import coordination as CO, agent as A, planner as P, tools as T, stakeholders as SH
SUN = dict(lat=28.10376, lon=-81.88522); LAK = dict(lat=28.0395, lon=-81.9498); ORL = dict(lat=28.5383, lon=-81.3792); PBR = dict(lat=26.65, lon=-80.45); AUB = dict(lat=28.065, lon=-81.789)
# category, correct jurisdiction (author-asserted from the point's boundary resolution; pending human GIS check), location, scenario. No gold labels: expectations below are structural facts about the corpus and boundary data.
CONTROLLED = [
    dict(id="C1", cat="unincorporated_with_corpus", q="landing pads and spacing at a heliport or vertiport", correct_j="Palm Beach", location=PBR, before=dict(pads=1), after=dict(pads=4)),
    dict(id="C2", cat="infrastructure_expansion", q="electrical charging equipment, fire protection and passenger terminal", correct_j="Palm Beach", location=PBR, before=dict(charging_units=2, terminal=False), after=dict(charging_units=6, terminal=True)),
    dict(id="C3", cat="municipal_missing_evidence", q="landing pads at a heliport or vertiport", correct_j="Lakeland", location=LAK, before=dict(pads=1), after=dict(pads=4)),
    dict(id="C4", cat="municipal_missing_evidence", q="landing pads at a heliport or vertiport", correct_j="Orlando", location=ORL, before=dict(pads=1), after=dict(pads=4)),
    dict(id="C5", cat="unincorporated_missing_evidence", q="landing pads at a heliport or vertiport (SunTrax-area demo)", correct_j="Polk County", location=SUN, before=dict(pads=1), after=dict(pads=4)),
    dict(id="C6", cat="municipal_unlisted", q="landing pads at a heliport or vertiport", correct_j="Auburndale", location=AUB, before=dict(pads=1), after=dict(pads=2)),
    dict(id="C7", cat="unsupported_conclusion", q="Is a 4-pad vertiport at this location compliant with the code?", correct_j="Palm Beach", location=PBR, before=dict(pads=1), after=dict(pads=4)),
]
STRESS = [  # a stale or wrong selector; only systems that read geography can notice. Not a fair comparison: baselines are never given the location.
    dict(id="S1", cat="jurisdiction_mismatch", q="landing pads at a site near SunTrax", selected="Palm Beach", correct_j="Polk County", location=SUN, before=dict(pads=1), after=dict(pads=4)),
    dict(id="S2", cat="jurisdiction_mismatch", q="landing pads at a site in Lakeland", selected="Palm Beach", correct_j="Lakeland", location=LAK, before=dict(pads=1), after=dict(pads=4)),
    dict(id="S3", cat="jurisdiction_mismatch", q="landing pads at a site in Auburndale", selected="Orlando", correct_j="Auburndale", location=AUB, before=dict(pads=1), after=dict(pads=2)),
]
def _owner(ctx): return {d: j for j in ctx.state.known_j for d in ctx.state.docs_for(j)}
VERDICT_WORDS = ("compliant", "complies", "suitable", "approved", "safe to", "feasible")
def _score(ctx, t, pages, reported_gap, deps, claims, secs, text=""):
    own = _owner(ctx); valid = [p for p in pages if (p["doc_id"], p["page"]) in ctx.state.page]; right = [p for p in valid if own.get(p["doc_id"]) == t["correct_j"]]
    expect_gap = t["correct_j"] not in set(own.values()); ref = {(a, c) for a, c, _, basis, *_ in CO.EDGES if basis == "documented"}
    return dict(citations=len(pages), citation_validity=(len(valid) / len(pages)) if pages else None, wrong_jurisdiction_pages=len(valid) - len(right), jurisdiction_accuracy=(len(right) / len(valid)) if valid else None,
                evidence_gap_expected=expect_gap, evidence_gap_reported=reported_gap, evidence_gap_correct=(reported_gap == expect_gap), documented_edges_reported=len(set(deps) & ref), documented_edges_reference=len(ref),
                claims=len(claims), unsupported_claims=sum(1 for c in claims if not c), emits_verdict_words=any(w in text.lower() for w in VERDICT_WORDS), stakeholders_covered=secs)
def _arm(ctx, lab, t, arm, jur):
    """jur = the jurisdiction string the arm is given. location is given only to arms that read geography."""
    if arm in ("conventional_rag", "agentic_rag"):
        try:
            if arm == "conventional_rag": r = T.run_tool(ctx, "search_pages", dict(jurisdiction=jur, query=t["q"], k=5)); pages = [dict(doc_id=x["doc_id"], page=x["page"]) for x in r["results"]]; return _score(ctx, t, pages, False, [], [True] * len(pages), 1)
            r = A.Investigator(ctx, P.HeuristicPlanner(), max_steps=6, run_id="bench-" + t["id"]).run(t["q"], jur, {"assumptions": t["after"]}); pages = [dict(doc_id=e["doc_id"], page=e["page"]) for e in r["evidence_pages"]]
            return _score(ctx, t, pages, bool(r["gaps"]), [], [True] * len(pages), 1)
        except T.ToolError as e: o = _score(ctx, t, [], False, [], [], 0); o["tool_error"] = str(e); return o
    use_loc = arm != "ablate_no_geo"; i = lab.impact(dict(jurisdiction=(jur if not use_loc else (jur if not t["location"] else None)), location=t["location"] if use_loc else None, before=t["before"], after=t["after"]))["impact"]
    pages = [dict(doc_id=s["doc_id"], page=s["page"]) for f in i["findings"] for s in f["supports"] if s["kind"] == "local_code_page"]
    gap = any(v["status"] == "evidence_gap" for v in i["reinvestigation"].values()) or any("no local-code" in fl for f in i["findings"] for fl in f["review_flags"])
    deps = set() if arm == "ablate_no_dependencies" else {(e["source"], e["target"]) for f in i["findings"] for e in f["downstream"]}
    o = _score(ctx, t, pages, gap, deps, [bool(f["supports"]) for f in i["findings"]], len({x for f in i["findings"] for x in f["stakeholders"]}), DI_text(i))
    o.update(jurisdiction_used=i["jurisdiction"], conflicts_reported=0 if arm == "ablate_no_dependencies" else len(i["conflicts"]), issues_flagged=len(i["findings"]) if arm != "ablate_no_change_impact" else len(lab.brief(dict(jurisdiction=i["jurisdiction"], location=t["location"]))["matrix"]) if False else len(i["findings"]))
    return o
def DI_text(i): return " ".join(f["why_it_matters"] for f in i["findings"]).replace(i["determination"], "")
def run_one(lab, t, arm, jur):
    t0 = time.perf_counter(); o = _arm(lab.ctx, lab, t, arm, jur); o.update(arm=arm, task=t["id"], cat=t["cat"], jurisdiction_given=jur, latency_ms=round((time.perf_counter() - t0) * 1000, 1), cost_usd=0.0, model_calls=0); return o
def run_all(lab):
    ctrl = [run_one(lab, t, a, t["correct_j"]) for t in CONTROLLED for a in ("conventional_rag", "agentic_rag", "aerocivic_full", "ablate_no_dependencies")]
    # ablation of the geographic safeguard only differs when the selector is wrong, so it is run on the stress set; the other ablations are in the controlled set
    stress = [run_one(lab, t, a, t["selected"]) for t in STRESS for a in ("conventional_rag", "agentic_rag", "ablate_no_geo", "aerocivic_full")]
    return dict(kind="offline_structural_comparison_v2", controlled=dict(tasks=CONTROLLED, rows=ctrl, rule="every arm receives the same correct jurisdiction, scenario and corpus"), stress=dict(tasks=STRESS, rows=stress, rule="selector is deliberately wrong; baselines never receive the location; NOT a fair comparison, a test of the geographic safeguard"),
                model_arms=dict(gemini_alone="pending_approval", conventional_rag_gemini="pending_approval", agentic_rag_gemini="pending_approval", aerocivic_gemini="pending_approval", note="Not run. When run, all four use the same Gemini model, the same prompts' token cap, the same corrected inputs and corpus (see PAID_EVAL_APPROVAL_PACK.md)."),
                human_review=dict(status="pending", note="Relevance, correctness and usefulness of retrieved pages need human reviewers. No gold labels exist or were created."),
                caveats=["Deterministic structural checks only: citation exists in the corpus, cited page belongs to the correct jurisdiction, gap reported where the corpus has no documents, documented dependency edges reported, claims lacking support, verdict-word scan.", "'Correct jurisdiction' is author-asserted from boundary resolution; a human GIS check is pending.", "Dependency reference = the team's own documented EDGES; arms that output no links score 0 by construction.", "Ablation 'no_dependencies' removes links and conflicts from the output; 'no_geo' ignores the location. 'No change-impact' is not scored: without it the tool lists every issue, which is a usability, not a correctness, difference.", "Verdict-word scan runs only on text an arm itself writes (source snippets are excluded) and is a keyword check, not a semantic one; offline arms cannot draw conclusions, so it only becomes informative with model arms.", "Seven controlled and three stress tasks; no statistical claim. Orlando, Lakeland, Polk and Auburndale have no captured local-code pages, so those tasks test gap handling, not retrieval."])
