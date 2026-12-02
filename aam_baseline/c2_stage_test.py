#!/usr/bin/env python3
"""Staged behavioural probes for C-v0.2 (spec C-v0.2, claim-level) on SYNTHETIC pages. Probe inputs (c2_probes_v1.json), pass criteria
(c2_probe_criteria.py) and the validators are frozen in FROZEN_C2_PREREG.txt; every live stage verifies that freeze BEFORE any request.
It tests model + validator behaviour on one sample per probe. It is NOT accuracy, NOT semantic correctness, NOT legal correctness.
Stages:
  plan        (no network) list probes, expectations, request counts and the worst-case cost bound
  dry         (no network) print the exact messages for one probe
  mock-probes (no network, AAM_TEST=1) run the criteria against SYNTHETIC scripted answers: --mock good|bad|badjson. Output goes to results/c2_mock/ with MOCK in the name
  canary      (1 request)  probe C2-P01 only; checks key, model, strict JSON, usage; writes results/c2/probes_C2_CANARY_<model>.json
  probes      (<= 20 requests) every probe; writes results/c2/probes_C2_<model>.json
Live stages require: OPENROUTER_API_KEY in the environment, --model, --max-cost-usd, --price-in-per-m, --price-out-per-m, --confirm-live-spend.
The cost control is a client-side CONSERVATIVE BOUND charged before each attempt (see system_c2_llm.OpenRouterClient2); it is not a provider-side hard cap.
Exit status: 0 = every probe behaved as pre-registered; 1 = behaviour failed; 2 = infrastructure failure / incomplete (HTTP error, cap reached, truncated output, bad freeze)."""
import argparse, hashlib, json, os, re, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import system_c_llm as C
import system_c2_llm as S
import xref_index as X
import c2_probe_criteria as K

PROBES_FILE = HERE / "c2_probes_v1.json"
FREEZE = ROOT / "FROZEN_C2_PREREG.txt"
RUNNER_VERSION = "C2-STAGE-v1"

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def verify_prereg(freeze=FREEZE, root=ROOT):
    """Returns a list of problems (empty = frozen files match)."""
    if not Path(freeze).exists(): return [f"{Path(freeze).name} is missing"]
    bad = []
    for line in Path(freeze).read_text().splitlines():
        if not line.strip() or line.startswith("#"): continue
        h, rel = line.split(None, 1); f = Path(root) / rel.strip()
        if not f.exists(): bad.append(f"missing {rel.strip()}")
        elif sha(f) != h: bad.append(f"CHANGED {rel.strip()}")
    return bad

def load_probes():
    d = json.loads(PROBES_FILE.read_text())
    return d, d["probes"]

def probe_set_hash(): return sha(PROBES_FILE)[:16]

def worst_case(msgs, max_out, pin, pout, margin):
    est = len(json.dumps(msgs)) // 3 + 1
    return est, (est * pin + max_out * pout) / 1e6 * margin

def build_probe_client(a, default_requests):
    if a.stage == "mock-probes":
        if os.environ.get("AAM_TEST") != "1": raise SystemExit("mock-probes is test-only (AAM_TEST=1).")
        return C.MockClient(mock_fn(a.mock), max_requests=a.max_requests or 40, max_total_tokens=None)
    for k in ("model", "max_cost_usd", "price_in_per_m", "price_out_per_m"):
        if getattr(a, k) is None: raise SystemExit(f"--{k.replace('_', '-')} is required for a live stage. Nothing was run.")
    if not a.confirm_live_spend: raise SystemExit("A live stage needs --confirm-live-spend. Nothing was run.")
    return S.OpenRouterClient2(a.model, a.max_requests if a.max_requests is not None else default_requests, a.max_total_tokens, a.max_output_tokens,
                               a.max_cost_usd, a.price_in_per_m, a.price_out_per_m, a.price_margin)

def mock_fn(kind):
    _, probes = load_probes()
    def fn(msgs):
        u = msgs[1]["content"]; best = None
        for p in probes:
            if f"Question: {p['q']}\n" in u and p["pages"][0]["text"][:200] in u and (best is None or len(p["pages"][0]["text"]) > len(best["pages"][0]["text"])):
                best = p
        if kind == "badjson" or best is None: return "this is not json"
        o = best["mock_bad"] if (kind == "bad" and best.get("mock_bad")) else best["mock_good"]
        return json.dumps(o)
    return fn

def run_probe(client, p, meta):
    pages = p["pages"]; retrieved = {(x["doc_id"], x["page"]): x for x in pages}
    xidx = X.build_index(pages)
    try:
        out, raw, usage, model, msgs, err, lat = S.analyse(client, p["q"], pages, meta)
    except C.BudgetExhausted as e:
        return dict(id=p["id"], original=p["original"], expectation=p["expect"], passed=False, infra_error=True, budget_stop=True, analysis=None, model_output=None, raw=None,
                    usage={}, model=getattr(client, "model", None), llm_error="budget: " + str(e), latency_s=0.0, detail="")
    an = S.validate_answer(out, retrieved, set(p["superseded_docs"]), p["q"], p.get("terms", []), p["coverage_verified"], xidx, llm_error=err)
    infra = bool(err) or out is None
    try:
        ok, detail = K.REGISTRY[p["criterion"]](an, p)
    except Exception as e:
        ok, detail = False, f"criterion error {type(e).__name__}: {e}"
    return dict(id=p["id"], original=p["original"], expectation=p["expect"], passed=bool(ok) and not infra, infra_error=infra, budget_stop=False, detail=detail,
                final_label=an["label"], review_status=an["review_status"]["status"], analysis=an, model_output=out, raw=raw, usage=usage, model=model, llm_error=err, latency_s=round(lat, 3))

def truncated(client): return client.snapshot()["finish_reasons"].get("length", 0) > 0

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["plan", "dry", "mock-probes", "canary", "probes"]); ap.add_argument("--model"); ap.add_argument("--probe", default="C2-P01")
    ap.add_argument("--mock", choices=["good", "bad", "badjson"]); ap.add_argument("--out-dir"); ap.add_argument("--tag", default="")
    ap.add_argument("--max-requests", type=int, default=None); ap.add_argument("--max-total-tokens", type=int, default=60_000)
    ap.add_argument("--max-output-tokens", type=int, default=S.DEFAULT_MAX_OUTPUT_TOKENS)
    ap.add_argument("--max-cost-usd", type=float); ap.add_argument("--price-in-per-m", type=float); ap.add_argument("--price-out-per-m", type=float)
    ap.add_argument("--price-margin", type=float, default=1.3); ap.add_argument("--confirm-live-spend", action="store_true")
    a = ap.parse_args()
    d, probes = load_probes(); meta = d["doc_meta"]
    if a.stage == "plan":
        pin, pout = a.price_in_per_m or 0.30, a.price_out_per_m or 2.50
        tot = 0.0
        for p in probes:
            est, w = worst_case(S.build_messages(p["q"], p["pages"], meta), a.max_output_tokens, pin, pout, a.price_margin); tot += w
            print(f"{p['id']} [{p['original'] or 'new'}] ~{est} prompt tok, worst-case ${w:.4f}: {p['expect']}")
        print(f"\n{len(probes)} probes, 1 request each (cap on attempts incl. retries: canary 3, probes 22). Worst-case bound for 20 requests at "
              f"${pin}/M in, ${pout}/M out, margin {a.price_margin}: ${tot:.4f} (a ceiling used by the client, not an expected cost).")
        print(f"probe set {d['probe_set']} sha256[:16]={probe_set_hash()}; criteria {K.CRITERIA_VERSION}; C-v0.2 prompt hash {S.prompt_hash()}; runner {RUNNER_VERSION}"); return
    if a.stage == "dry":
        p = next(x for x in probes if x["id"].startswith(a.probe)); print(json.dumps(S.build_messages(p["q"], p["pages"], meta), indent=1)); return
    is_mock = a.stage == "mock-probes"
    if is_mock:
        if not a.mock: raise SystemExit("--mock good|bad|badjson is required for mock-probes.")
        out_dir = Path(a.out_dir or ROOT / "results" / "c2_mock"); tag = f"MOCK-{a.mock}"; name = f"probes_C2_{tag}.json"
        if "c2_mock" not in out_dir.resolve().parts: raise SystemExit("mock-probes output must be inside a folder named c2_mock. Nothing was run.")
    else:
        bad = verify_prereg()
        if bad: print("PRE-REGISTRATION FREEZE FAILED, nothing was sent:\n  " + "\n  ".join(bad), file=sys.stderr); sys.exit(2)
        if not a.model: raise SystemExit("--model is required (no default). Nothing was run.")
        out_dir = Path(a.out_dir or ROOT / "results" / "c2"); tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", a.model) + (f"-{a.tag}" if a.tag else "")
        name = f"probes_C2_{'CANARY_' if a.stage == 'canary' else ''}{tag}.json"
        if "MOCK" in name.upper() or "c2_mock" in out_dir.resolve().parts: raise SystemExit("a live stage must not use a mock name or folder. Nothing was run.")
    out = out_dir / name; out_dir.mkdir(parents=True, exist_ok=True)
    S.check_namespace(str(out)); S.check_mock_separation([str(out)], is_mock); C.check_outputs(str(out))
    client = build_probe_client(a, 3 if a.stage == "canary" else 22)
    C.reserve_outputs(str(out))
    chosen = [p for p in probes if p["id"].startswith(a.probe)][:1] if a.stage == "canary" else probes
    res = []
    try:
        for p in chosen:
            r = run_probe(client, p, meta); res.append(r)
            if r["infra_error"] or truncated(client): break          # stop condition: any infrastructure error, cap, or truncated output
    except BaseException as e:
        out.write_text(json.dumps(dict(status="aborted", error=type(e).__name__, note="stage did not finish"), indent=1)); raise
    acct = client.snapshot(); n = sum(r["passed"] for r in res); trunc = truncated(client)
    incomplete = len(res) < len(chosen) or any(r["infra_error"] for r in res) or trunc
    doc = dict(system="C2-probes", synthetic=is_mock, synthetic_notice=(S.SYNTHETIC_NOTICE if is_mock else None), stage=a.stage, probe_set=d["probe_set"], probe_set_sha256_16=probe_set_hash(),
               criteria_version=K.CRITERIA_VERSION, runner_version=RUNNER_VERSION, c_spec=f"{S.SPEC_VERSION}/{S.prompt_hash()}", model=getattr(client, "model", None),
               generated=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), passed=f"{n}/{len(chosen)}", incomplete=incomplete, truncated_output=trunc, accounting=acct,
               note="synthetic behavioural probes, one sample each; NOT accuracy, NOT semantic correctness, NOT legal correctness", results=res)
    out.write_text(json.dumps(doc, indent=1))
    for r in res: print(("PASS " if r["passed"] else ("INFRA " if r["infra_error"] else "FAIL ")) + r["id"] + f"  -> {r.get('final_label')}  | {r['detail']}")
    cc = acct.get("cost_control") or {}
    print(f"{n}/{len(chosen)} probes behaved as pre-registered ({out}); HTTP requests {acct['http_requests']}, tokens {acct['total_tokens']}, provider-reported cost {acct['provider_cost_usd_reported']}"
          + (f", client upper bound ${cc.get('upper_bound_spent_usd')}" if cc else "") + ("; INCOMPLETE" if incomplete else ""))
    if trunc: print("Output hit the token limit (finish_reason=length): raise --max-output-tokens and re-run under a new --tag.", file=sys.stderr)
    sys.exit(2 if incomplete else (0 if n == len(chosen) else 1))

if __name__ == "__main__":
    main()
