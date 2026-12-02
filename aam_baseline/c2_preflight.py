#!/usr/bin/env python3
"""C-v0.2 live-experiment PREFLIGHT. Offline: no network, no model, no key value is read or printed. It checks the things that must be true before you
spend anything, and writes a report (never overwritten) for you to review before running the canary, the probes or the Dev-10 run.
Checks: frozen historical hashes; pre-registration freeze (probe set, criteria, validators, runner); C-v0.2 prompt hash; stored-retrieval reuse (source C run vs B2 run);
passages / question-set hashes; captured Article 4 PDF present and hash-correct; OPENROUTER_API_KEY present (yes/no only); output names free; and the conservative
cost CEILING of each live stage computed from the real prompts, the prices you pass and the margin. A ceiling is the most the client will allow itself to charge;
it is NOT a forecast and NOT a provider-side cap (set a credit limit on the key too).
  python3 aam_baseline/c2_preflight.py --model google/gemini-2.5-flash --price-in-per-m 0.30 --price-out-per-m 2.50 [--price-margin 1.5] --out results/c2_preflight/preflight_<tag>.json"""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import system_c_llm as C
import system_c2_llm as S
import c2_stage_test as T
import verify_retrieval_reuse as V
import c2_probe_criteria as K

EXPECTED_PROMPT_HASH = "88607d9a79a4"
DEV10 = dict(max_requests=12, max_output_tokens=1600, max_total_tokens=150_000)
CANARY = dict(max_requests=3, max_output_tokens=800, max_total_tokens=20_000)
PROBES = dict(max_requests=22, max_output_tokens=800, max_total_tokens=80_000)

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def ceiling(prompts, cfg, pin, pout, margin):
    per = []
    for m in prompts:
        est = len(json.dumps(m)) // 3 + 1
        per.append(dict(est_prompt_tokens=est, worst_case_attempt_usd=(est * pin + cfg["max_output_tokens"] * pout) / 1e6 * margin))
    w = [x["worst_case_attempt_usd"] for x in per]; extra = max(0, cfg["max_requests"] - len(per))
    # ceiling = every planned request at its worst case + the allowed extra attempts (retries) each at the most expensive worst case
    return dict(planned_requests=len(per), max_requests=cfg["max_requests"], max_output_tokens=cfg["max_output_tokens"], max_total_tokens=cfg["max_total_tokens"],
                max_prompt_tokens_est=max(x["est_prompt_tokens"] for x in per), worst_case_ceiling_usd=round(sum(w) + extra * max(w), 4),
                planned_worst_case_usd=round(sum(w), 4))

def dev10_prompts():
    passages = [json.loads(l) for l in open(ROOT / "results/passages.jsonl") if l.strip()]; byk = {(p["doc_id"], p["page"]): p for p in passages}
    src = json.load(open(ROOT / "results/run_C.json")); meta = {}
    for v in json.load(open(ROOT / "results/juris.json")).values(): meta.update(v.get("document_meta", {}))
    return [S.build_messages(r["question"], [byk[(h["doc_id"], h["page"])] for h in r["hits"]], meta) for r in src["results"] if r["hits"]]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True); ap.add_argument("--price-in-per-m", type=float, required=True); ap.add_argument("--price-out-per-m", type=float, required=True)
    ap.add_argument("--price-margin", type=float, default=1.3); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if Path(a.out).exists(): sys.exit(f"{a.out} exists; not overwriting.")
    checks = []
    def chk(name, ok, detail=""): checks.append(dict(check=name, ok=bool(ok), detail=detail))
    r = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True)
    chk("frozen A / B-v0.1 / result files unchanged (FROZEN_HASHES.txt)", r.returncode == 0 and r.stdout.count(": OK") == 6, f"{r.stdout.count(': OK')} OK")
    bad = T.verify_prereg(); chk("pre-registration freeze (probes, criteria, validators, runner) matches FROZEN_C2_PREREG.txt", not bad, "; ".join(bad))
    chk(f"C-v0.2 prompt/schema hash is {EXPECTED_PROMPT_HASH}", S.prompt_hash() == EXPECTED_PROMPT_HASH, S.prompt_hash())
    chk("probe set has 20 probes with a registered criterion each", len(T.load_probes()[1]) == 20 and all(p["criterion"] in K.REGISTRY for p in T.load_probes()[1]))
    src, b2 = json.load(open(ROOT / "results/run_C.json")), json.load(open(ROOT / "results/run_B2_bge.json")); passages = [json.loads(l) for l in open(ROOT / "results/passages.jsonl") if l.strip()]
    diffs, notes, nq, nh = V.compare(src, src, b2, passages)
    diffs = [d for d in diffs if d["kind"] != "juris_sha256_vs_B2"]
    chk("stored BGE retrieval: C-v0.1 run and B2 run have identical ordered pages, scores and ranks", not diffs and nq == 10, f"{nq} questions, {nh} hits, {len(diffs)} difference(s)")
    chk("passages.jsonl hash equals the hash recorded in run_C.json and run_B2_bge.json", sha(ROOT / "results/passages.jsonl") == src["inputs"]["passages_sha256"] == b2["inputs"]["passages_sha256"])
    chk("retrieval embedder recorded in run_C.json is the BGE ONNX model", "bge-small" in str(src["retrieval"].get("embedder")), str(src["retrieval"].get("embedder")))
    pdf = ROOT / "captured/pbc_article4/Article4.pdf"; rec = "3fc0558093bac76116300bdb84c07757b0404c5d77a118f5dc360b72feb2b951"
    chk("original captured Article 4 PDF restored and hash-correct", pdf.exists() and sha(pdf) == rec, str(pdf) if pdf.exists() else "missing: run verify_captured_pdf.py PATH --restore")
    chk("OPENROUTER_API_KEY is set in this shell (value never read into the report)", bool(os.environ.get("OPENROUTER_API_KEY")), "set" if os.environ.get("OPENROUTER_API_KEY") else "NOT set; export it before the live commands")
    tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", a.model)
    names = dict(canary=f"results/c2/probes_C2_CANARY_{tag}.json", probes=f"results/c2/probes_C2_{tag}.json", dev10_run=f"results/c2/run_C2_dev10_{tag}.json", dev10_trace=f"results/c2/trace_C2_dev10_{tag}.jsonl")
    for k, v in names.items(): chk(f"output name free: {v}", not (ROOT / v).exists())
    chk("mock outputs are in results/c2_mock and docs/mock only; results/c2 holds no MOCK file", not any("MOCK" in p.name.upper() for p in (ROOT / "results/c2").glob("*")) if (ROOT / "results/c2").exists() else True)
    pin, pout, mg = a.price_in_per_m, a.price_out_per_m, a.price_margin
    probe_msgs = [S.build_messages(p["q"], p["pages"], T.load_probes()[0]["doc_meta"]) for p in T.load_probes()[1]]
    stages = dict(canary=ceiling(probe_msgs[:1], CANARY, pin, pout, mg), probes=ceiling(probe_msgs, PROBES, pin, pout, mg), dev10=ceiling(dev10_prompts(), DEV10, pin, pout, mg))
    tot = sum(s["worst_case_ceiling_usd"] for s in stages.values())
    rep = dict(report="C-v0.2 live preflight", all_checks_ok=all(c["ok"] for c in checks), model=a.model, prices=dict(in_per_m=pin, out_per_m=pout, margin=mg, note="verify on the provider's model page; these are YOUR inputs"),
               checks=checks, stage_ceilings=stages, sum_of_ceilings_usd=round(tot, 4), user_budget_usd=0.20,
               cost_control_note="ceilings are charged client-side before each attempt (retries included); failed attempts and responses without usage keep the worst-case charge. Not a provider-side cap.",
               expected_commands_use=dict(canary=CANARY, probes=PROBES, dev10=DEV10), output_names=names)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(rep, indent=1))
    for c in checks: print(("OK   " if c["ok"] else "FAIL ") + c["check"] + (f"  [{c['detail']}]" if c["detail"] else ""))
    for k, s in stages.items(): print(f"{k:7s} {s['planned_requests']:2d} planned / {s['max_requests']:2d} max requests, max_output {s['max_output_tokens']}, worst-case ceiling ${s['worst_case_ceiling_usd']}")
    print(f"sum of ceilings ${rep['sum_of_ceilings_usd']} vs your ${rep['user_budget_usd']} budget; ALL CHECKS OK: {rep['all_checks_ok']} -> {a.out}")
    sys.exit(0 if rep["all_checks_ok"] else 1)

if __name__ == "__main__":
    main()
