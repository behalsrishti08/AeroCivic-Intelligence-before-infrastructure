"""Smallest meaningful live test: ONE agentic investigation (<=4 model calls, flash-lite, cap $0.05) on a real SunTrax (Polk County) question.
Default is a DRY RUN that prints the plan and the worst-case cost and calls nothing. A real run needs ALL of:
  1. experimental/APPROVAL.json written by the project owner:  {"approved_by": "...", "stage": "S", "max_usd": 0.05, "date": "YYYY-MM-DD"}
  2. VERTEX_PROJECT (and optionally VERTEX_LOCATION, VERTEX_MODEL=gemini-3.5-flash-lite) set, plus a token: VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token)
  3. the flag --run
Writes experimental/data/live_smoke_result.json with the actual execution events (tool, inputs hash, outputs, ms), measured tokens, latency and cost. No chain-of-thought is requested or stored."""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import agent as A, planner as P, evalgate as G, engine as E
Q = "For a 4-pad vertiport with 8 chargers near the SunTrax test facility, what could delay the project, are any FAA-recorded obstacles nearby, and who should the developer coordinate with first?"
JUR = "Polk County"
CTX = dict(location=dict(lat=28.10376, lon=-81.88522), assumptions=dict(pads=4, charging_units=8, terminal=True))   # conceptual, not a proposed site
def accounting(guard, raw, inv):
    """Distinguishes planner events from provider requests. attempted = requests handed to the provider; succeeded = answered; rejected = provider error (HTTP/transport/bad response);
    not_sent = planner events that never reached the provider (guard refusal or halt after an earlier 401/402/403). Tokens and costs are per request; cumulative is the guard's settled total."""
    ev = getattr(raw, "events", []) or []; plans = [e for e in inv.trace.events if e["node"] == "plan"]
    per = [dict(n=i + 1, kind=e.get("kind"), ms=e.get("ms"), http_status=e.get("status"), input_tokens=e.get("input_tokens"), output_tokens=e.get("output_tokens"), cost_usd=e.get("cost_usd", e.get("billed_usd", 0.0)),
                provider_error=e.get("provider")) for i, e in enumerate(ev)]
    return dict(planner_events=len(plans), requests_attempted=guard.attempts, requests_succeeded=guard.calls, requests_rejected=sum(1 for e in ev if e.get("kind") in ("http_error", "error", "bad_response")),
                planner_events_not_sent=sum(1 for e in plans if (e.get("detail") or {}).get("request_attempted") is False),
                billable_input_tokens=sum(e.get("input_tokens") or 0 for e in ev if e.get("kind") == "call"), billable_output_tokens=sum(e.get("output_tokens") or 0 for e in ev if e.get("kind") == "call"),
                per_request=per, cumulative_settled_usd=round(guard.spent, 6), ledger=guard.ledger,
                error_classes=sorted({(e.get("detail") or {}).get("error_class") for e in plans if (e.get("detail") or {}).get("error_class")}))
def run(lab=None, llm_factory=None, approval=G.APPROVAL, out=None):
    lab = lab or L.Lab(); raw = (llm_factory or (lambda: G.vertex_llm_factory("S")))()
    guard = G.Guard(raw, "S", approval_path=approval); inv = A.Investigator(lab.ctx, P.LLMPlanner(guard.llm), max_steps=4, max_llm_calls=4, run_id="live-smoke")
    t0 = time.time(); r = inv.run(Q, JUR, CTX); wall = round(time.time() - t0, 2)
    res = dict(kind="live_smoke", stage="S", question=Q, jurisdiction=JUR, context=CTX, status=r["status"], stop_reason=r["stop_reason"], engine=E.info(), model=getattr(getattr(raw, "cfg", None), "model", "?"),
               llm_calls=guard.calls, cost_usd_settled=round(guard.spent, 6), wall_seconds=wall, model_events=getattr(raw, "events", []), evidence_pages=[(e["doc_id"], e["page"]) for e in r["evidence_pages"]][:10], gaps=[g["code"] for g in r["gaps"]],
               trace=[dict(seq=e["seq"], node=e["node"], tool=e["tool"], ms=e["duration_ms"], error=e["error"], llm_call=e["llm_call"], cost_usd=e["cost_usd_settled"]) for e in inv.trace.events],
               accounting=accounting(guard, raw, inv),
               determination="none", note="Execution events are the real tool trace. No private reasoning is requested or stored. Not an evaluation result.")
    if out: Path(out).write_text(json.dumps(res, indent=1))
    return res
if __name__ == "__main__":
    s = G.STAGES["S"]
    if "--run" not in sys.argv:
        print(json.dumps(dict(dry_run=True, stage="S", label=s["label"], max_calls=s["max_calls"], cap_usd=s["cap_usd"], estimated_usd=s["estimated_usd"], approval_file_present=G.APPROVAL.exists(), engine=E.info(), nothing_was_called=True), indent=1)); sys.exit(0)
    out = ROOT / "experimental/data/live_smoke_result.json"
    if out.exists(): out = out.with_name("live_smoke_result." + time.strftime("%Y%m%dT%H%M%S") + ".json")   # never overwrite an earlier real result
    try: r = run(out=out)
    except G.GateError as e: sys.exit(f"BLOCKED by the approval gate: {e}")
    print(json.dumps({k: r[k] for k in ("status", "engine", "model", "llm_calls", "cost_usd_settled", "wall_seconds", "evidence_pages", "gaps")}, indent=1)); print("accounting:", json.dumps({k: v for k, v in r["accounting"].items() if k not in ("per_request", "ledger")})); print("result written to", out)
