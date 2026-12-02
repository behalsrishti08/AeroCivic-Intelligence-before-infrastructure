"""Audit of the pilot questions: gold correctness (primary page), answer leakage, and fair evidence access. Offline; writes results/eval_audit.json."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import eval_v3 as E, tools as T
def audit(lab=None):
    lab = lab or L.Lab(); c = lab.ctx; qs = E.load_questions(); gold_problems = E.check_gold(c, qs); rows = []
    for q in qs:
        g = q["gold"]; ans = [v for grp in g.get("facts_any", []) for v in grp]; ql = E._norm(q["q"])
        r = dict(id=q["id"], type=q["type"], gold_on_primary_page=not any(p[0] == q["id"] for p in gold_problems), answer_in_question=[v for v in ans if E._norm(v) in ql])
        pool = E._pool(c, q); pp = {(x["doc_id"], x["page"]) for x in pool}; ev = {tuple(e) for e in g.get("evidence", [])}
        if q["type"] == "abstain":
            r.update(pool_pages=len(pp), local_scope_docs=[d for d in c.state.docs_for(q["jurisdiction"])] if q["jurisdiction"] in c.state.known_j else [], note="pool contains no page that answers it (checked: no gold)", official_only_pool=all(c.state.juris["__official__"]["documents"].count(d) for d, _ in pp) if pp else True)
        else:
            r.update(pool_pages=len(pp), gold_page_in_a2_pool=bool(ev & pp), gold_pages_in_pool=len(ev & pp), gold_pages=len(ev))
            sc = E.scopes(c, q); rk = []
            for e in ev:
                best = None
                for s in sc:
                    for i, x in enumerate(T.run_tool(c, "search_pages", dict(jurisdiction=s, query=q["q"], k=8))["results"]):
                        if (x["doc_id"], x["page"]) == e: best = i + 1 if best is None else min(best, i + 1)
                rk.append(best)
            r["gold_rank_in_scope_search_k8"] = rk
        rows.append(r)
    ans_rows = [r for r in rows if r["type"] != "abstain"]
    return dict(kind="eval_pilot_audit", questions=len(rows), gold_problems=gold_problems, answer_in_question=[r["id"] for r in rows if r["answer_in_question"]], answerable=len(ans_rows),
                gold_reachable_by_a2_pool=sum(r["gold_page_in_a2_pool"] for r in ans_rows), a1_receives_evidence=False, fact_cards_in_any_condition=False, rows=rows)
if __name__ == "__main__":
    a = audit(); (ROOT / "experimental/results/eval_audit.json").write_text(json.dumps(a, indent=1)); print(json.dumps({k: v for k, v in a.items() if k != "rows"}, indent=1))
    for r in a["rows"]: print(r["id"], r["type"], {k: v for k, v in r.items() if k in ("gold_page_in_a2_pool", "gold_pages_in_pool", "gold_pages", "gold_rank_in_scope_search_k8", "answer_in_question")})
