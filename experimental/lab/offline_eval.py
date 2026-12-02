"""Offline BEHAVIOURAL comparison of retrieval-level systems on the 30 preset questions. NOT an accuracy evaluation: no gold labels exist and none are created here.
Compares: saved A (keyword rules), saved B2 (hybrid BGE), lab BM25 single search (RulePlanner), lab heuristic agent. Reports page overlap, gap handling, steps. Model-based systems are NOT run (needs approval)."""
import json
from . import tools as T, agent as A, planner as P
def top_pages(bundle, qid, sysid, k=5):
    return [(h["doc_id"], h["page"]) for h in ((bundle["results"].get(qid, {}).get(sysid) or {}).get("hits") or [])][:k]
def jaccard(a, b):
    a, b = set(a), set(b); return round(len(a & b) / len(a | b), 3) if (a | b) else None
def run(ctx):
    rows = []
    for q in ctx.state.bundle["questions"]:
        j = q["jurisdiction"]; text = q["text"]; r = {}
        for name, pl in (("lab_single_search", P.RulePlanner()), ("lab_heuristic_agent", P.HeuristicPlanner())):
            a = A.Investigator(ctx, pl); res = a.run(text, j); r[name] = dict(status=res["status"], steps=res["steps_used"], pages=[(e["doc_id"], e["page"]) for e in res["evidence_pages"]][:5], gaps=[g["code"] for g in res["gaps"]])
        saved = {s: top_pages(ctx.state.bundle, q["id"], s) for s in ("A", "B2")}
        rows.append(dict(id=q["id"], jurisdiction=j, question=text, captured=q["has_captured_documents"], saved=saved, systems=r,
                         overlap=dict(heuristic_vs_B2=jaccard([tuple(p) for p in r["lab_heuristic_agent"]["pages"]], saved["B2"]), single_vs_B2=jaccard([tuple(p) for p in r["lab_single_search"]["pages"]], saved["B2"]), A_vs_B2=jaccard(saved["A"], saved["B2"]))))
    unc = [x for x in rows if not x["captured"]]; cap = [x for x in rows if x["captured"]]
    summ = dict(questions=len(rows), captured=len(cap), uncaptured=len(unc),
                uncaptured_reported_as_gap={n: sum(1 for x in unc if x["systems"][n]["status"] == "evidence_gap") for n in ("lab_single_search", "lab_heuristic_agent")},
                captured_with_pages={n: sum(1 for x in cap if x["systems"][n]["status"] == "evidence_found") for n in ("lab_single_search", "lab_heuristic_agent")},
                mean_steps={n: round(sum(x["systems"][n]["steps"] for x in rows) / len(rows), 2) for n in ("lab_single_search", "lab_heuristic_agent")})
    return dict(kind="offline_behavioural_comparison", accuracy="not measured: gold labels pending", human_evaluation="none", models_called=0, cost_usd=0.0, summary=summ, rows=rows,
                notes=["Overlap with saved retrieval is descriptive. A higher overlap is not higher accuracy.", "Model-only, conventional RAG with a model, C-v0.2 and the model-driven agent are not run here; see EVALUATION_PLAN.md."])
