"""Prepare the live Gemini run WITHOUT making any call (no network, no credentials, no spend).
Builds the signature scenario (4 pads, 8 chargers at 350 kW), runs the deterministic LangGraph agent, then prints the exact prompts a live run would send:
the planner prompt (the model chooses tools through the same LangGraph loop) and the synthesis prompt (the model writes cited points from retrieved evidence AND deterministic tool results).
It reports character counts, SHA-256 prefixes and the worst-case cost under the guard's own pessimistic formula, so you can approve a bounded run knowingly.
  python3 experimental/scripts/gemini_dry_run.py [--jurisdiction "Palm Beach"] [--price-in 0.30 --price-out 2.50]   (prices are YOUR inputs; none is assumed)"""
import argparse, hashlib, json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
from experimental import lab_server as L
from experimental.lab import geo as GEO, planner as P, synthesis as SY
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--jurisdiction", default="Palm Beach"); ap.add_argument("--price-in", type=float); ap.add_argument("--price-out", type=float); ap.add_argument("--max-output", type=int, default=768); ap.add_argument("--margin", type=float, default=1.3)
    a = ap.parse_args(argv); e = tempfile.mkdtemp(); lab = L.Lab(geo=GEO.Geo(bound=e + "/n", cache=e))
    q = "How do charging power and draft FAA guidance affect a 4-pad vertiport with 8 charging units, and what comparable projects exist?"
    r = lab.investigate(dict(question=q, jurisdiction=a.jurisdiction, context=dict(energy=dict(chargers=8, charger_kw=350))))
    F = SY.findings_map(r["tool_findings"]); br = lab.brief(dict(jurisdiction=a.jurisdiction, assumptions=dict(pads=4, charging_units=8), energy=dict(chargers=8, charger_kw=350), questions=True))["brief"]
    view = dict(question=q, jurisdiction=a.jurisdiction, step=1, max_steps=6, gaps=[], observations=[], context=r["context"])
    prompts = dict(planner_step_1=P.prompt_for(view), synthesis=SY.prompt(br, lab.ctx, findings=F)); out = dict(model_calls_made=0, offline_agent_tools=[x["tool"] for x in r["tool_findings"]], prompts={})
    for k, v in prompts.items():
        d = dict(chars=len(v), sha256_16=hashlib.sha256(v.encode()).hexdigest()[:16], est_input_tokens_pessimistic=round(len(v) / 3))
        if a.price_in and a.price_out: d["worst_case_usd"] = round((len(v) / 3 * a.price_in + a.max_output * a.price_out) / 1e6 * a.margin, 5)
        out["prompts"][k] = d
    out["note"] = "A live agent run may take up to 6 planner calls plus 1 synthesis call; multiply the planner figure accordingly. The guard (APPROVAL.json) enforces the call and dollar caps. Nothing was sent."
    print(json.dumps(out, indent=1)); return 0
if __name__ == "__main__": sys.exit(main())
