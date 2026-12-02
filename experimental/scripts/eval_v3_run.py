"""Four-condition evaluation (A1 Gemini alone, A2 +conventional RAG, A3 +agentic RAG, A4 full AeroCivic).
DRY RUN (default, no model call, free):  python3 experimental/scripts/eval_v3_run.py --price-in 0.10 --price-out 0.40   (USD per 1M tokens: YOU supply the real prices)
REAL RUN needs ALL of: experimental/APPROVAL.json (stage "F", written by you), VERTEX_PROJECT + VERTEX_ACCESS_TOKEN (+ VERTEX_MODEL: one id for all conditions), and --run.
Output: experimental/results/eval_v3_<timestamp>.json (raw outputs, per-row scores, summary, prompt hashes). Gold labels are author-asserted pending human review; the output is NOT a validated result until reviewed."""
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import eval_v3 as E, evalgate as G
AVG_IN, AVG_OUT = 2500, 250   # per call; ASSUMPTIONS for the worst-case figure only (agentic observations grow the prompt), not measurements
def dry(lab, qs, repeats, pin, pout):
    n = E.worst_case_calls(qs, repeats); bad = E.check_gold(lab.ctx, qs)
    return dict(dry_run=True, stage="F", questions=len(qs), conditions=list(E.CONDS), repeats=repeats, worst_case_calls=n, gold_problems=bad, order_seed=20261203, prompt_hashes=E.prompt_hashes(lab.ctx, qs),
                assumed_tokens_per_call=dict(input=AVG_IN, output=AVG_OUT, note="assumption, not measured; run stage S first for real token counts"),
                worst_case_usd=None if pin is None or pout is None else round(n * (AVG_IN * pin + AVG_OUT * pout) / 1e6, 4), stage_cap_usd=G.STAGES["F"]["cap_usd"], approval_file_present=G.APPROVAL.exists(), nothing_was_called=True)
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--run", action="store_true"); ap.add_argument("--repeats", type=int, default=1); ap.add_argument("--price-in", type=float); ap.add_argument("--price-out", type=float); a = ap.parse_args(argv)
    lab = L.Lab(); qs = E.load_questions()
    if not a.run: print(json.dumps(dry(lab, qs, a.repeats, a.price_in, a.price_out), indent=1)); return 0
    if E.check_gold(lab.ctx, qs): sys.exit("gold check failed; fix questions first")
    try: raw = G.vertex_llm_factory("F", max_output_tokens=400); guard = G.Guard(raw, "F")
    except G.GateError as e: sys.exit(f"BLOCKED by the approval gate: {e}")
    out = E.run_all(lab.ctx, qs, guard.llm, a.repeats)
    out.update(kind="eval_v3_live", model=getattr(getattr(raw, "cfg", None), "model", "?"), calls=guard.calls, cost_usd_settled=round(guard.spent, 6), prompt_hashes=E.prompt_hashes(lab.ctx, qs), ledger=guard.ledger, review="gold labels author-asserted; human review pending")
    f = ROOT / "experimental/results" / time.strftime("eval_v3_%Y%m%dT%H%M%S.json"); f.write_text(json.dumps(out, indent=1)); print(json.dumps(out["summary"], indent=1)); print("wrote", f); return 0
if __name__ == "__main__": sys.exit(main())
