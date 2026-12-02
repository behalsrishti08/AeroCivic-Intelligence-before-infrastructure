"""Stage S2: ONE guarded final-answer synthesis call on an evidence-rich Palm Beach question, through the same Analyzer controls as the public app
(kill switch/config, per-request limit, daily budget, per-visitor limits, circuit breaker, conservative accounting) using an ISOLATED local quota store, never the production store.
Default = DRY RUN: builds the real prompt offline, prints exact worst-case cost for S2, for Stage S and combined; calls nothing.
  python3 experimental/scripts/live_one_flow_s2.py                 dry run + cost pack
Real run needs ALL of: experimental/APPROVAL.json written by the project owner with stage "S2" (approved_by, stage, max_usd <= 0.02, date); VERTEX_PROJECT; VERTEX_ACCESS_TOKEN; the flag --run.
Writes experimental/data/live_one_flow_s2_result.<timestamp>.json (never overwrites). Model output is validated by the same checks as in the app; nothing here is an evaluation result."""
import json, os, sys, time, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L, live as LV
from lab import answer as AN, evalgate as G, planner as P, agent as A
from aam_baseline import c2_exec_v2 as E2
BODY = dict(question="What setback and FAA or FDOT requirements apply to a heliport or vertiport, and who should be consulted about changing from 2 pads and 4 chargers to 4 pads and 8 chargers?", jurisdiction="Palm Beach",
            assumptions=dict(pads=4, charging_units=8, terminal=True), before=dict(pads=2, charging_units=4, terminal=True))
OUT_TOKENS = 1200
def cfg_env(extra=None):
    e = dict(os.environ); e.update(AEROCIVIC_LIVE="1", VERTEX_MODEL=e.get("VERTEX_MODEL", "gemini-3.5-flash-lite")); e.update(extra or {}); return e
def s2_prompt(lab):
    cap = {}
    AN.build(lab, BODY, lambda pr: cap.setdefault("p", pr) and dict(ok=False, reason="disabled", message="dry")); return cap["p"]
def worst_one(cfg, chars, out_tokens):
    est_in = len(json.dumps([dict(role="user", content="x" * chars)])) // 3 + 1
    pol = E2.RetryPolicy(on_truncation="none", escalate_to=0, invalid_json_retries=0, max_logical_calls=1, transient_retries=1)
    return E2.planned_worst_case(est_in, out_tokens, pol, cfg.price_in, cfg.price_out, cfg.margin), est_in
def stage_s_worst(lab, cfg):
    sys.path.insert(0, str(ROOT / "experimental/scripts")); import live_smoke as S
    sizes = []; H = P.HeuristicPlanner()
    class Rec:
        is_llm = False; last_cost = 0.0; last_prompt_sha = None
        def __call__(self, view): sizes.append(len(P.prompt_for(view))); return H(view)
    A.Investigator(lab.ctx, Rec(), max_steps=4, max_llm_calls=4, run_id="s-size").run(S.Q, S.JUR, S.CTX)
    per = [(c, worst_one(cfg, c, 768)[0]) for c in sizes]
    return dict(planner_prompt_chars=sizes, per_call_worst_usd=[round(w, 5) for _, w in per], worst_usd_no_retry=round(sum(w for _, w in per), 5), worst_usd_with_one_transient_retry_each=round(2 * sum(w for _, w in per), 5), max_calls=4, note="sizes from the deterministic planner path; a real LLM planner may choose other tools, so the Stage S gate cap ($0.05) and its per-call worst-case check still apply")
def dry(lab):
    cfg = LV.Config(cfg_env({"VERTEX_PROJECT": os.environ.get("VERTEX_PROJECT", "dry-run")})); prompt = s2_prompt(lab); w, est_in = worst_one(cfg, len(prompt), OUT_TOKENS); ss = stage_s_worst(lab, cfg)
    s2 = dict(prompt_chars=len(prompt), est_input_tokens=est_in, max_output_tokens=OUT_TOKENS, worst_usd_one_attempt=round(w, 5), worst_usd_with_one_transient_retry=round(2 * w, 5), max_requests=1)
    comb = round(ss["worst_usd_with_one_transient_retry_each"] + s2["worst_usd_with_one_transient_retry"], 5)
    return dict(dry_run=True, nothing_was_called=True, model=cfg.model, price_per_m_in_out=[cfg.price_in, cfg.price_out], margin=cfg.margin, stage_s=ss, stage_s2=s2, combined_worst_case_usd=comb, combined_ceiling_usd=0.05, within_ceiling=comb <= 0.05,
                approval_file_present=G.APPROVAL.exists(), question=BODY["question"], gate=G.dry_run("S2"))
def run(lab, approval=G.APPROVAL, env=None, post=None, out=None):
    a = G.load_approval(approval)
    if a["stage"] != "S2": raise G.GateError("approval is for stage " + str(a["stage"]) + ", not S2")
    e = cfg_env(env or {}); 
    if not e.get("VERTEX_PROJECT"): raise G.GateError("VERTEX_PROJECT is not set")
    state = Path(tempfile.mkdtemp(prefix="aerocivic_s2_")); prompt = s2_prompt(lab)
    cfg0 = LV.Config(e); worst, _ = worst_one(cfg0, len(prompt), OUT_TOKENS)
    if 2 * worst > float(a["max_usd"]): raise G.GateError(f"worst case with one transient retry (${2 * worst:.4f}) exceeds the approved max_usd (${a['max_usd']}); not sent")
    e.update(AEROCIVIC_STORE="file:" + str(state), LIVE_DAILY_USD=str(a["max_usd"]), LIVE_DAILY_REQUESTS="1", LIVE_CLIENT_DAILY="1", LIVE_CLIENT_HOURLY="1", LIVE_MAX_REQUEST_USD=str(round(2 * worst + 0.0005, 5)), LIVE_MAX_CONCURRENT="1")
    cfg = LV.Config(e)
    if not cfg.enabled: raise G.GateError("analyzer disabled: " + str(cfg.disabled_reason))
    an = LV.Analyzer(lab.state, cfg, tokens=LV.TokenProvider(env=e), **({"post": post} if post else {})); lab._an = an
    os.environ["LAB_LLM_PLANNER"] = "0"   # S2 is approved as exactly ONE synthesis call; Gemini-driven tool choice (HybridPlanner) is a separate, later approval
    t0 = time.time(); r = lab.answer(BODY, "s2-local"); wall = round(time.time() - t0, 2); led = an.ledger.read(); syn = r.get("synthesis", {})
    res = dict(kind="live_one_flow_s2", stage="S2", model=cfg.model, question=BODY["question"], approved_max_usd=a["max_usd"], status=r.get("status"), synthesis_status=syn.get("status"), synthesis_reason=syn.get("reason"), valid_points=syn.get("valid_points"), dropped=syn.get("dropped"),
               usage=syn.get("usage"), cost_upper_bound_usd=syn.get("cost_upper_bound_usd"), ledger=led, wall_seconds=wall, evidence_pages=[(x["doc_id"], x["page"]) for x in (r.get("investigation") or {}).get("evidence_pages", [])], answer=r, note="Not an evaluation. One synthesis call; points validated by quote/number checks only; meaning not checked; not human reviewed.")
    if out: Path(out).write_text(json.dumps(res, indent=1, default=str))
    return res
if __name__ == "__main__":
    lab = L.Lab()
    if "--run" not in sys.argv: print(json.dumps(dry(lab), indent=1)); sys.exit(0)
    out = ROOT / "experimental/data" / ("live_one_flow_s2_result." + time.strftime("%Y%m%dT%H%M%S") + ".json")
    try: r = run(lab, out=out)
    except G.GateError as e: sys.exit(f"BLOCKED by the approval gate: {e}")
    print(json.dumps({k: r[k] for k in ("model", "status", "synthesis_status", "synthesis_reason", "cost_upper_bound_usd", "wall_seconds", "evidence_pages")}, indent=1)); print("valid points:", len(r["valid_points"] or []), "dropped:", len(r["dropped"] or [])); print("ledger:", json.dumps(r["ledger"])); print("result written to", out)
