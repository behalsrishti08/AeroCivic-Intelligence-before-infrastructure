"""Paid-evaluation gate (prepared, NOT used). Nothing in the lab makes a paid call. A model may only be reached through Guard.llm(), which refuses unless a human-written approval file exists
and the stage, call count and dollar cap all fit. Claude never writes the approval file. Stage figures come from docs/EVALUATION_PLAN.md (estimates, not measurements).
Wiring a real model client (Vertex AI Gemini through the production L-v1 ledger) is pending approval and is deliberately not implemented here."""
import json, time
from pathlib import Path
STAGES = {  # estimated_usd and cap_usd are from EVALUATION_PLAN.md; max_calls is a lab ceiling for that stage, not a prediction
    "A": dict(label="10 dev questions x S0,S1,S2,S3 once, flash-lite", estimated_usd=0.25, cap_usd=0.50, max_calls=60),
    "B": dict(label="Stage A repeated 3 times (variance)", estimated_usd=0.97, cap_usd=1.50, max_calls=180),
    "C": dict(label="10 questions x 4 systems once, 3.8 Flash", estimated_usd=0.91, cap_usd=1.50, max_calls=60),
    "S": dict(label="Smoke test: ONE planner run (<=4 model calls) on one SunTrax (Polk County) question, flash-lite; measures real latency, tokens and cost before any larger stage", estimated_usd=0.01, cap_usd=0.05, max_calls=4),
    "S2": dict(label="One-flow synthesis test: ONE guarded model call (final-answer synthesis from real investigation results) on one evidence-rich Palm Beach question, flash-lite; separate from Stage S; NOT a Stage F question", estimated_usd=0.006, cap_usd=0.02, max_calls=1),
    "D": dict(label="Cross-stakeholder agentic run, 9 issue questions x (Palm Beach + Lakeland gap case) + 3 syntheses, flash-lite; estimate from docs/PAID_EVAL_APPROVAL_PACK.md (0.146 base, 0.214 with 2x output allowance)", estimated_usd=0.21, cap_usd=0.50, max_calls=120),
    "F": dict(label="Four-condition evaluation v3: 13 questions x (Gemini alone, +conventional RAG, +agentic RAG, full AeroCivic) x 1 repeat, ONE model id for all; worst case 156 calls (lab ceiling). Cost cannot be estimated until you supply the model prices: run scripts/eval_v3_run.py --dry-run --price-in X --price-out Y", estimated_usd=None, cap_usd=1.50, max_calls=160),
    "E": dict(label="Stage D repeated once on 3.8 Flash (model comparison); estimate 0.60 base, 0.80 with 2x output allowance", estimated_usd=0.80, cap_usd=1.50, max_calls=120),
}
APPROVAL = Path(__file__).resolve().parents[1] / "APPROVAL.json"   # created by the project owner, never by Claude
class GateError(RuntimeError):
    error_class = "guard_refused"   # the spending guard refused before any request was sent
def dry_run(stage):
    if stage not in STAGES: raise GateError("unknown stage")
    s = STAGES[stage]; return dict(stage=stage, **s, requires="a human-written experimental/APPROVAL.json naming this stage and a max_usd", would_call_model=False, note="dry run: nothing was called")
def load_approval(path=APPROVAL, today=None):
    if not Path(path).exists(): raise GateError("no approval file: paid calls are blocked")
    try: a = json.loads(Path(path).read_text())
    except Exception: raise GateError("approval file is not valid JSON")
    if not isinstance(a, dict) or not all(k in a for k in ("approved_by", "stage", "max_usd", "date")): raise GateError("approval needs approved_by, stage, max_usd, date")
    if a["stage"] not in STAGES: raise GateError("approval names an unknown stage")
    if not isinstance(a["max_usd"], (int, float)) or isinstance(a["max_usd"], bool) or not (0 < a["max_usd"] <= STAGES[a["stage"]]["cap_usd"]): raise GateError("max_usd must be positive and within the stage cap")
    if not str(a["approved_by"]).strip(): raise GateError("approved_by is empty")
    return a
class Guard:
    """Wraps a model callable llm(prompt)->(text, cost_usd). Enforces approval, stage ceiling and a settled-cost cap; keeps a ledger of what was spent."""
    def __init__(self, llm, stage, approval_path=APPROVAL, clock=time.time):
        self.a = load_approval(approval_path)
        if self.a["stage"] != stage: raise GateError("approval is for a different stage")
        self._llm, self.stage, self.calls, self.attempts, self.spent, self.ledger, self.clock = llm, stage, 0, 0, 0.0, [], clock
        self.last = {}
    def llm(self, prompt):
        """calls = successful requests; attempts = every request handed to the provider (successful or not). The call ceiling applies to ATTEMPTS, so failures cannot be retried past it.
        Before each request: ceiling, settled budget, and the worst-case cost of THIS prompt against the remaining budget. Billed failures are charged to `spent`."""
        s = STAGES[self.stage]; self.last = dict(outcome="not_sent", attempted=False, cost_usd=0.0)
        if self.attempts >= s["max_calls"]: raise GateError("stage call ceiling reached (failed attempts count)")
        if self.spent >= self.a["max_usd"]: raise GateError("approved budget spent")
        worst = getattr(self._llm, "_worst", None)
        if callable(worst):
            w = worst(prompt)
            if self.spent + w > self.a["max_usd"]: raise GateError(f"worst-case cost of this request (${w:.4f}) would exceed the approved budget; not sent")
        self.attempts += 1
        try: text, cost = self._llm(prompt)
        except Exception as e:
            b = float(getattr(e, "billed_usd", 0.0) or 0.0); attempted = getattr(e, "attempted", True)
            if not attempted: self.attempts -= 1
            self.spent += b
            self.last = dict(outcome="rejected" if attempted else "not_sent", attempted=bool(attempted), cost_usd=b, error_class=getattr(e, "error_class", "provider_error"), http_status=getattr(e, "http_status", None),
                             provider=getattr(e, "provider", None), billing_uncertain=bool(getattr(e, "billing_uncertain", False)))
            self.ledger.append(dict(t=self.clock(), outcome=self.last["outcome"], cost_usd=b, cumulative_usd=round(self.spent, 6), http_status=self.last["http_status"], error_class=self.last["error_class"]))
            raise
        self.calls += 1; self.spent += float(cost or 0.0)
        self.last = dict(outcome="ok", attempted=True, cost_usd=float(cost or 0.0))
        self.ledger.append(dict(t=self.clock(), outcome="ok", cost_usd=float(cost or 0.0), cumulative_usd=round(self.spent, 6)))
        if self.spent > self.a["max_usd"]: raise GateError("approved budget exceeded by the last call; stopping")
        return text, cost
def vertex_llm_factory(guard_stage, env=None, post=None, tokens=None, max_output_tokens=768):
    """Returns a raw VertexLab callable. It must be wrapped by Guard(...) which checks the approval file; calling this directly without
    an approval is refused too (belt and braces). Model and price come from the same env vars as production (VERTEX_PROJECT, VERTEX_MODEL ...)."""
    load_approval()   # raises GateError without a human-written experimental/APPROVAL.json
    from aerocivic import live as LV
    from . import vertex as V
    cfg = LV.Config(env); tk = tokens or LV.TokenProvider(env=env)
    return V.VertexLab(cfg, tk, post or LV.VertexClient._real_post, max_output_tokens=max_output_tokens)
