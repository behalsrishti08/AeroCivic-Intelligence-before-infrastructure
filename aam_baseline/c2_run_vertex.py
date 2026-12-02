#!/usr/bin/env python3
"""D8E staged runs through Vertex AI (Gemini) with the UNCHANGED E-v2 runner (aam_baseline/c2_exec_v2.py).

This wrapper only swaps the HTTP client: E-v2 builds ExecClient(...) at run time, and here that name is replaced by aerocivic/live.VertexClient, which
inherits E-v2's retry policy, truncation detection, 402/401/403 halt, attempt log and conservative cost bound. The frozen C-v0.2 prompt, schema,
validators, run-time freeze checks, planned-worst-case check and exit codes are all E-v2's own. Nothing is sent unless --confirm-live-spend is given.

  plan : offline, prints the planned worst-case cost (no token, no network)
  run  : live. Needs VERTEX_ACCESS_TOKEN (e.g. $(gcloud auth print-access-token)) in the environment. The token is never written anywhere.

Results written by this tool are marked evaluation_class = "new_vertex_gemini_evaluation" and carry a provider block, so they cannot be confused with the
historical 2026-11-24 development runs (OpenRouter route, E-v1/D8C execution), which stay untouched and labelled historical."""
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "aam_baseline")); sys.path.insert(0, str(ROOT / "aerocivic"))
import c2_exec_v2 as E2          # noqa: E402
import live as L                 # noqa: E402

HISTORICAL_NOTE = ("Historical development runs (2026-11-24: C-v0.1 and the incomplete C-v0.2 Dev-10 run) used google/gemini-2.5-flash through OpenRouter with the E-v1/D8C "
                   "execution layer. This run used Vertex AI with E-v2. Provider route, default reasoning behaviour and structured-output handling may differ, so numbers are "
                   "not directly comparable with the historical runs unless the same questions are rerun under the same settings.")


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run"):
        s = sub.add_parser(name)
        for n in ("passages", "juris", "annotations"): s.add_argument(n)
        if name == "run": s.add_argument("out")
        s.add_argument("--retrieval-from", required=True); s.add_argument("--only", required=True, help="e.g. PBC-03 for Stage 1")
        s.add_argument("--model", default="gemini-3.8-flash"); s.add_argument("--max-output-tokens", type=int, required=True)
        s.add_argument("--price-in-per-m", type=float, required=True); s.add_argument("--price-out-per-m", type=float, required=True); s.add_argument("--price-margin", type=float, default=1.3)
        s.add_argument("--reasoning-effort", choices=["", "low", "medium", "high"], default="", help="empty = provider default (recorded in the output). Changing it changes the experiment.")
        if name == "run":
            s.add_argument("--trace"); s.add_argument("--project", required=True); s.add_argument("--location", default="us-central1")
            s.add_argument("--max-requests", type=int, required=True); s.add_argument("--max-total-tokens", type=int, required=True)
            s.add_argument("--max-cost-usd", type=float, required=True); s.add_argument("--confirm-live-spend", action="store_true")
        else:
            s.add_argument("--max-cost-usd", type=float, default=1.0)
    return ap.parse_args(argv)


def main(argv=None):
    a = parse(argv)
    common = [a.passages, a.juris, a.annotations] + ([a.out] if a.cmd == "run" else []) + ["--retrieval-from", a.retrieval_from, "--only", a.only,
              "--max-output-tokens", str(a.max_output_tokens), "--price-in-per-m", str(a.price_in_per_m), "--price-out-per-m", str(a.price_out_per_m), "--price-margin", str(a.price_margin)]
    if a.cmd == "plan":
        return E2.main(["plan"] + common) or 0
    cfg = L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": a.project, "VERTEX_LOCATION": a.location, "VERTEX_MODEL": a.model, "VERTEX_REASONING_EFFORT": a.reasoning_effort,
                    "PRICE_IN_PER_M": str(a.price_in_per_m), "PRICE_OUT_PER_M": str(a.price_out_per_m), "PRICE_MARGIN": str(a.price_margin), "LIVE_MAX_OUTPUT_TOKENS": str(a.max_output_tokens),
                    "AEROCIVIC_STORE": "file:/tmp/aerocivic_stage_unused"})
    if not cfg.enabled:
        raise SystemExit("configuration problem: " + str(cfg.disabled_reason) + ". Nothing was run.")
    tokens = L.TokenProvider()
    if not a.confirm_live_spend:
        raise SystemExit("A live run needs --confirm-live-spend. Nothing was run.")
    try:
        tokens.token()
    except L.AuthError:
        raise SystemExit("No access token: export VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token). Nothing was run.")
    E2.ExecClient = lambda model, max_requests, max_total_tokens, max_output_tokens, max_cost_usd, pin, pout, margin, transient_retries=1: \
        L.VertexClient(cfg, tokens, max_requests, max_total_tokens, max_cost_usd, transient_retries=transient_retries, max_output_tokens=max_output_tokens)
    run_argv = ["run"] + common + ["--model", "vertex_ai/" + a.model, "--confirm-live-spend", "--max-cost-usd", str(a.max_cost_usd), "--max-requests", str(a.max_requests),
                                   "--max-total-tokens", str(a.max_total_tokens)] + (["--trace", a.trace] if a.trace else [])
    code = E2.main(run_argv)
    try:
        p = Path(a.out); d = json.loads(p.read_text())
        d["evaluation_class"] = "new_vertex_gemini_evaluation"
        d["provider"] = dict(name="vertex_ai", api="OpenAI-compatible chat completions", model=a.model, location=a.location, reasoning_effort=a.reasoning_effort or "provider default",
                             project_sha256_16=hashlib.sha256(a.project.encode()).hexdigest()[:16], wrapper="aam_baseline/c2_run_vertex.py", live_version=L.LIVE_VERSION)
        d["historical_comparison_note"] = HISTORICAL_NOTE
        p.write_text(json.dumps(d, indent=1))
    except Exception:
        pass                                                   # an aborted placeholder or unreadable file is left exactly as E-v2 wrote it
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        print(f"RUN STATUS ABORTED: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr); sys.exit(E2.EXIT_CODES[E2.RUN_ABORTED])
