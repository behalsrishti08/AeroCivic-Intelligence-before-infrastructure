"""Bounded planning investigator (graph: plan -> act -> assess -> plan|finish). Finds and cites provisions; makes no suitability, approval or compliance finding.
Bounds: max_steps tool calls, max_llm_calls planner calls, max_invalid decisions. Every event in the trace comes from code that ran."""
import json
import time, uuid
from typing import TypedDict, Any
from . import engine as E, tools as T, planner as P, frontier as FR, infra as I
from .trace import Trace

class AgentState(TypedDict, total=False):
    question: str; jurisdiction: str; step: int; observations: list; gaps: list; evidence: list; decision: Any; invalid: int; llm_calls: int
    stop: str; done: bool; searches: int; frontier: Any; context: Any

class Investigator:
    def __init__(self, ctx, planner, max_steps=6, max_llm_calls=6, max_invalid=2, clock=time.time, run_id=None):
        self.ctx, self.planner, self.max_steps, self.max_llm, self.max_invalid, self.clock = ctx, planner, max_steps, max_llm_calls, max_invalid, clock
        self.trace = Trace(run_id or "run-" + uuid.uuid4().hex[:10], clock); self.cost = 0.0

    # --- nodes
    def _plan(self, s):
        t0 = self.clock(); view = dict(question=s["question"], jurisdiction=s["jurisdiction"], step=s["step"] + 1, max_steps=self.max_steps, gaps=s["gaps"], observations=s["observations"], context=s.get("context"))
        llm_calls = s["llm_calls"] + (1 if getattr(self.planner, "is_llm", False) else 0)
        try:
            d = self.planner(view); self.cost += getattr(self.planner, "last_cost", 0.0)
            self.trace.record("plan", "planner", view, d, t0, llm_call=getattr(self.planner, "is_llm", False), cost_usd=getattr(self.planner, "last_cost", 0.0),
                              extra=dict(planner=type(self.planner).__name__, prompt_sha=getattr(self.planner, "last_prompt_sha", None), rationale=d.get("rationale"), selected_tool=d.get("tool"), selected_args=json.dumps(d.get("args"), sort_keys=True, default=str)[:200],
                                         **self._acct(None)))
            return dict(decision=d, llm_calls=llm_calls)
        except Exception as e:
            cls = getattr(self.planner, "last_error_class", None) or ("provider_error" if getattr(e, "error_class", None) else "invalid_planner_output")
            if not getattr(self.planner, "is_llm", False): cls = "invalid_planner_output"
            self.cost += getattr(self.planner, "last_cost", 0.0)   # a billed failure still counts toward the settled cost
            self.trace.record("plan", "planner", view, None, t0, error=f"invalid_decision: {e}", llm_call=getattr(self.planner, "is_llm", False), cost_usd=getattr(self.planner, "last_cost", 0.0),
                              extra=dict(planner=type(self.planner).__name__, **self._acct(cls)))
            inv = s["invalid"] + 1
            # A provider error or guard refusal ends the run at once: re-sending is a new billable attempt, and the same failure is expected. An invalid planner OUTPUT keeps the bounded retry.
            stop_now = cls in ("provider_error", "guard_refused")
            return dict(decision=None, invalid=inv, llm_calls=llm_calls, stop="planner_invalid" if (inv >= self.max_invalid or stop_now) else "")

    def _acct(self, error_class):
        """Per-event accounting. request_attempted: a request reached the provider. request_outcome: ok | rejected (provider error) | not_sent (guard/halt/invalid output after a good reply).
        cost_usd_event is this event's own settled cost; the trace's cost_usd_settled is the same number (never a running total or a stale value)."""
        pl = self.planner
        if not getattr(pl, "is_llm", False): return dict(error_class=error_class)
        info = dict(getattr(pl, "last_info", None) or {}); out = dict(error_class=error_class, request_attempted=bool(info.get("attempted", False)), request_outcome=info.get("outcome", "unknown"), cost_usd_event=float(getattr(pl, "last_cost", 0.0) or 0.0))
        if info.get("http_status") is not None: out["http_status"] = info["http_status"]
        if info.get("provider"): out["provider_error"] = {k: v for k, v in info["provider"].items() if k != "body_parsed"}
        if info.get("billing_uncertain"): out["billing_uncertain"] = True
        return out

    def _act(self, s):
        d = s.get("decision")
        if not d: return {}
        if d["tool"] == "finish": return dict(stop="planner_finished", observations=s["observations"] + [dict(tool="finish", reason=str(d["args"].get("reason", ""))[:200])])
        t0 = self.clock()
        try:
            out = T.run_tool(self.ctx, d["tool"], d["args"]); err = None
        except T.ToolError as e:
            out, err = None, f"rejected_args: {e}"
        self.trace.record("act", d["tool"], d["args"], out if out is not None else err, t0, error=err, extra=dict(tool_args=json.dumps(d["args"], sort_keys=True, default=str)[:300], output_summary=_summ(out) if out is not None else None))
        obs = dict(tool=d["tool"], args=d["args"], result=out) if err is None else dict(tool=d["tool"], args=d["args"], error=err)
        return dict(step=s["step"] + 1, observations=s["observations"] + [obs], searches=s["searches"] + (1 if d["tool"] == "search_pages" and err is None else 0))

    def _assess(self, s):
        t0 = self.clock(); gaps = list(s["gaps"]); ev = list(s["evidence"]); last = s["observations"][-1] if s["observations"] else {}
        r = last.get("result") or {}
        if last.get("tool") == "search_pages" and r:
            if r["state"] != "ok": gaps.append(dict(code=r["state"], detail=r["message"], jurisdiction=r["jurisdiction"]))
            else:
                for x in r["results"]:
                    k = (x["doc_id"], x["page"])
                    if k not in [(e["doc_id"], e["page"]) for e in ev]: ev.append(dict(doc_id=x["doc_id"], page=x["page"], score=x["score"], matched_terms=x["matched_terms"]))
        if last.get("tool") == "list_xrefs" and r.get("unresolved"): gaps.append(dict(code="unresolved_cross_reference", detail=r["unresolved"][:6], where=(r["doc_id"], r["page"])))
        if last.get("tool") == "check_coverage" and r.get("state") == "not_captured": gaps.append(dict(code="coverage_not_captured", detail=r.get("detail", ""), jurisdiction=r["jurisdiction"], topic=r["topic"]))
        stop = s.get("stop", "")
        if not stop and s["step"] >= self.max_steps: stop = "step_budget_exhausted"
        if not stop and s["llm_calls"] >= self.max_llm and getattr(self.planner, "is_llm", False): stop = "llm_budget_exhausted"
        self.trace.record("assess", "rules", dict(step=s["step"], last=last.get("tool")), dict(gaps=len(gaps), evidence=len(ev), stop=stop), t0)
        return dict(gaps=gaps, evidence=ev, stop=stop)

    def _route(self, s): return "finish" if s.get("stop") else "plan"
    def _finish(self, s):
        t0 = self.clock(); fr = None
        if s["evidence"]:
            fr = FR.for_pages(self.ctx.xidx(), [(e["doc_id"], e["page"]) for e in s["evidence"][:8]]); self.trace.record("finish", "evidence_frontier", [(e["doc_id"], e["page"]) for e in s["evidence"][:8]], fr, t0)
        t1 = self.clock(); self.trace.record("finish", "assemble", dict(stop=s.get("stop")), dict(evidence=len(s["evidence"]), gaps=len(s["gaps"])), t1); return dict(done=True, frontier=fr)

    @staticmethod
    def clean_context(c):
        """Validate the planning context the UI passes: a CONCEPTUAL location, an optional component, scenario assumptions. Nothing else gets through."""
        if c is None: return None
        if not isinstance(c, dict) or set(c) - {"location", "component", "assumptions", "energy"}: raise T.ToolError("context may contain only location, component, assumptions, energy")
        out = dict(conceptual=True, label="CONCEPTUAL. Not a real, proposed or approved site.")
        if c.get("location") is not None:
            l = c["location"]
            if not isinstance(l, dict) or set(l) - {"lat", "lon"}: raise T.ToolError("location must be {lat, lon}")
            out["location"] = dict(lat=T._f(l.get("lat"), "lat", -90, 90), lon=T._f(l.get("lon"), "lon", -180, 180))
        if c.get("component") is not None:
            if c["component"] not in I.COMPONENTS: raise T.ToolError("unknown component")
            out["component"] = c["component"]
        out["assumptions"] = I.assumptions(c.get("assumptions"))
        if c.get("energy") is not None:
            e = c["energy"]
            if not isinstance(e, dict) or set(e) - {"chargers", "charger_kw"}: raise T.ToolError("energy may contain only chargers, charger_kw")
            out["energy"] = dict(chargers=int(T._i(e.get("chargers", 2), "chargers", 0, 24)), charger_kw=T._f(e.get("charger_kw", 350), "charger_kw", 1, 5000))
        return out
    def run(self, question, jurisdiction, context=None):
        context = self.clean_context(context)
        g = E.new_graph(AgentState)
        g.add_node("plan", self._plan); g.add_node("act", self._act); g.add_node("assess", self._assess); g.add_node("finish", self._finish)
        g.add_edge(E.START, "plan"); g.add_edge("plan", "act"); g.add_edge("act", "assess"); g.add_conditional_edges("assess", self._route); g.add_edge("finish", E.END)
        app = E.compile_graph(g, max_steps=(self.max_steps + self.max_invalid + 2) * 4 + 8)
        s = app.invoke(dict(context=context, question=question, jurisdiction=jurisdiction, step=0, observations=[], gaps=[], evidence=[], decision=None, invalid=0, llm_calls=0, stop="", done=False, searches=0))
        stop = s["stop"]; ev = s["evidence"]
        status = "planner_invalid" if stop == "planner_invalid" else ("evidence_found" if ev else "evidence_gap")
        return dict(kind="lab_investigation", status=status, stop_reason=stop, engine=E.ENGINE, planner=type(self.planner).__name__, question=question, jurisdiction=jurisdiction,
                    evidence_pages=ev, gaps=s["gaps"], frontier=s.get("frontier"), steps_used=s["step"], llm_calls=s["llm_calls"], cost_usd_settled=round(self.cost, 6),
                    context=context, extraction="not_run", determination="none: this result lists provisions to read; it makes no suitability, approval or compliance finding",
                    tool_findings=[dict(tool=o["tool"], origin="deterministic tool, no model", result=o["result"]) for o in s["observations"] if o.get("tool") in ("energy_estimate", "regulatory_status", "comparable_projects", "planning_questions", "stakeholder_dependencies", "planning_considerations", "development_findings", "obstacles_near", "nearest_facilities", "geo_context", "search_official") and o.get("result")],
                    trace_events=len(self.trace.events), run_id=self.trace.run_id, human_reviewed=False)

def replay_check(ctx, planner_factory, question, jurisdiction, recorded_events):
    """Re-run with a fresh planner and compare (node, tool, input hash, output hash) with a recorded trace. Timestamps and durations are ignored."""
    inv = Investigator(ctx, planner_factory()); inv.run(question, jurisdiction)
    key = lambda ev: [(e["node"], e["tool"], e["input_sha256"], e["output_sha256"], e["error"]) for e in ev]
    a, b = key(recorded_events), key(inv.trace.events)
    return dict(identical=a == b, recorded=len(a), replayed=len(b), first_difference=next((i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y), None if len(a) == len(b) else min(len(a), len(b)) + 1))

def _summ(o):
    """Bounded, content-free summary of a tool output for the trace (counts and state only)."""
    if not isinstance(o, dict): return str(type(o).__name__)
    return {k: (len(v) if isinstance(v, (list, dict)) else (v if isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) < 60) else "…")) for k, v in list(o.items())[:8]}
