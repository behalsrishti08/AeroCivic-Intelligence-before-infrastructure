#!/usr/bin/env python3
"""Sprint D7 read-only audit statistics (stdlib + system_c_llm.norm). Reads run/trace/probe files; writes ONE new JSON. No model calls.
Usage: python3 -I audit_d7_stats.py RESULTS_DIR OUT.json   (refuses to overwrite OUT)"""
import json, re, sys, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_c_llm as C

def main(R, out):
    R = Path(R)
    if Path(out).exists(): raise SystemExit(f"{out} exists; refusing to overwrite")
    P = {}
    for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip(): p = json.loads(l); P[p["page"]] = p["text"]
    run = json.load(open(R / "run_C.json")); tr = {json.loads(l)["id"]: json.loads(l) for l in open(R / "trace_C.jsonl") if l.strip()}
    B1 = {r["id"]: [h["page"] for h in r["hits"]] for r in json.load(open(R / "run_B.json"))["results"]}
    B2 = {r["id"]: [h["page"] for h in r["hits"]] for r in json.load(open(R / "run_B2_bge.json"))["results"]}
    pb = [r for r in run["results"] if r["jurisdiction"] == "Palm Beach"]
    rep = dict(artifact_sha256={f: hashlib.sha256((R / f).read_bytes()).hexdigest() for f in ("run_C.json", "trace_C.jsonl", "c_probes_google_gemini-2.5-flash.json", "run_B2_bge.json", "passages.jsonl")})
    cites = []
    for q, t in tr.items():
        o = json.loads(t["raw_output"])
        for c in o["citations"]:
            qt, pg = c["quote"], int(c["page"]); words = len(qt.split())
            verb = C.norm(qt) in C.norm(P[pg])
            cause = "valid" if (verb and words <= C.MAX_QUOTE_WORDS) else None
            if cause is None:
                if verb: cause = f"verbatim but {words} words > {C.MAX_QUOTE_WORDS}"
                else:
                    stripped = re.sub(r"\s*\[Ord\.[^\]]*\]\s*$", "", qt)
                    cause = "not verbatim only because of a line-break hyphen (\"2017-\\n025\")" if C.norm(stripped) in C.norm(P[pg]) else "not verbatim (possible fabrication)"
            flat = re.sub(r"\s+", " ", P[pg])
            cites.append(dict(q=q, page=pg, words=words, outcome=cause, ui_would_highlight=(len(flat) == len(P[pg]) and re.sub(r"\s+", " ", qt).lower() in flat.lower())))
    rep["citations"] = dict(total=len(cites), valid=sum(c["outcome"] == "valid" for c in cites), rejected=[c for c in cites if c["outcome"] != "valid"],
                            ui_highlight_works=sum(c["ui_would_highlight"] for c in cites if c["outcome"] == "valid"), ui_highlight_denominator=sum(c["outcome"] == "valid" for c in cites))
    rep["retrieval_identity"] = dict(C_top5_equals_B2_bge=sum([h["page"] for h in r["hits"]] == B2[r["id"]] for r in pb), C_top5_equals_B1_lsa=sum([h["page"] for h in r["hits"]] == B1[r["id"]] for r in pb), n=len(pb))
    rep["labels"] = dict(model=[r["model_label"] for r in pb], final=[r["label"] for r in pb], uncertainty=[r["uncertainty"]["level"] for r in pb],
                         empty_uncertainty_reasons=[r["id"] for r in pb if not (r["uncertainty"] or {}).get("reasons")])
    rep["accounting_run_C"] = run["accounting"]
    json.dump(rep, open(out, "w"), indent=1); print(json.dumps({k: rep[k] for k in ("citations", "retrieval_identity", "labels")}, indent=1)[:2500])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
