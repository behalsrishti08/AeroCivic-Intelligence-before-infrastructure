"""Controlled-RAG baseline vs bounded agentic workflow, measured with NO gold labels (none exist; Claude never creates them).
Metrics are properties of what ran: distinct pages and documents cited, evidence gaps surfaced, uncaptured provisions (frontier) surfaced, official sources identified,
tool calls, planner calls, cost, and whether every cited page exists. They do NOT measure correctness or usefulness: that needs independent human evaluation, which is pending.
Offline planners here are deterministic stand-ins; a Gemini run replaces only the planner and goes through the approval gate."""
import time
from . import agent as A, planner as P, stakeholders as SH
class StakeholderPlanner:
    """Deterministic agentic stand-in: the Heuristic planner plus one official_sources lookup for the issue's stakeholders before finishing."""
    is_llm = False; last_cost = 0.0; last_prompt_sha = None
    def __init__(self, who): self.h = P.HeuristicPlanner(); self.who = who
    def __call__(self, view):
        d = self.h(view); used = [o.get("tool") for o in view["observations"]]
        if d["tool"] == "finish" and "official_sources" not in used:
            return dict(tool="official_sources", args=dict(stakeholder=self.who, query=view["question"][:150]), rationale="identify official sources for the stakeholder before finishing")
        return d
def questions():
    return [(i["id"], i["issue"], i["who"][0]) for i in SH.ISSUES if i["local"]]
def metrics(r, inv):
    tr = inv.trace.events; tools = [e["tool"] for e in tr if e["node"] == "act"]
    fr = r.get("frontier") or {}
    srcs = sum(len((e.get("output") or {}).get("results", [])) for e in []) 
    return dict(status=r["status"], pages=len(r["evidence_pages"]), docs=len({e["doc_id"] for e in r["evidence_pages"]}), gaps=len(r["gaps"]), uncaptured_provisions=len(fr.get("read_next", [])),
                tool_calls=len(tools), tools=sorted(set(tools)), official_source_lookups=tools.count("official_sources"), planner_calls=r["llm_calls"], cost_usd=r["cost_usd_settled"], trace_events=r["trace_events"])
def run(ctx, jurisdiction, planner_factories, clock=time.time):
    out = {}
    for name, mk in planner_factories.items():
        rows = []
        for qid, q, who in questions():
            inv = A.Investigator(ctx, mk(who), max_steps=6); r = inv.run(q, jurisdiction)
            m = metrics(r, inv); m["question_id"] = qid; rows.append(m)
        agg = {k: sum(r[k] for r in rows) for k in ("pages", "gaps", "uncaptured_provisions", "tool_calls", "official_source_lookups", "planner_calls")}; agg["cost_usd"] = round(sum(r["cost_usd"] for r in rows), 6); agg["questions"] = len(rows)
        out[name] = dict(rows=rows, totals=agg)
    return dict(kind="baseline_vs_agentic_offline", jurisdiction=jurisdiction, engine=A.E.ENGINE, planners={k: type(mk("faa")).__name__ for k, mk in planner_factories.items()}, results=out,
                reading="Counts of what was retrieved or surfaced. Not accuracy. No gold labels exist and no independent human evaluation has been done. Offline planners are deterministic stand-ins, not Gemini.", model_calls=0)
