#!/usr/bin/env python3
"""Offline re-check of the STORED System C citations with the Q-v1 quote matcher. No model call, no network, no key.
Writes ONE new derived file; refuses to overwrite. It is a re-check of stored text, NOT a new experiment and NOT a relabelling:
run_C.json / trace_C.jsonl are never modified and the C-v0.1 final labels stay as recorded.
Usage: python3 -I revalidate_quotes.py RESULTS_DIR OUT.json"""
import json, sys, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import quote_match as Q


def main(R, out):
    R = Path(R)
    if Path(out).exists():
        raise SystemExit(f"{out} exists; refusing to overwrite")
    pages = {}
    for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            p = json.loads(l); pages[(p["doc_id"], p["page"])] = p["text"]
    run = {r["id"]: r for r in json.load(open(R / "run_C.json"))["results"]}
    rows = []
    for l in (R / "trace_C.jsonl").read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        t = json.loads(l); o = json.loads(t["raw_output"]); valid_q = {Q.normalize(c["quote"])[0] for c in run[t["id"]].get("citations", [])}
        for c in o.get("citations", []):
            key = (c["doc_id"], int(c["page"])); r = Q.check_citation(c["quote"], pages[key])
            was_valid = Q.normalize(c["quote"])[0] in valid_q
            rows.append(dict(id=t["id"], doc_id=key[0], page=key[1], words=r["words"], recorded_c_v0_1="valid" if was_valid else "rejected",
                             q_v1=r["status"], q_v1_why=r["why"], q_v1_mode=(r["match"] or {}).get("mode"),
                             span=[(r["match"] or {}).get("start"), (r["match"] or {}).get("end")]))
    changed = [r for r in rows if r["recorded_c_v0_1"] != r["q_v1"]]
    rep = dict(kind="offline re-check of stored citations; not an experiment; labels not recomputed", matcher=Q.QM_VERSION, max_quote_words=Q.MAX_QUOTE_WORDS,
               input_sha256={f: hashlib.sha256((R / f).read_bytes()).hexdigest() for f in ("run_C.json", "trace_C.jsonl", "passages.jsonl")},
               totals=dict(citations=len(rows), recorded_valid=sum(r["recorded_c_v0_1"] == "valid" for r in rows), q_v1_valid=sum(r["q_v1"] == "valid" for r in rows),
                           q_v1_rejected=sum(r["q_v1"] == "rejected" for r in rows)),
               changed_vs_recorded=changed, still_rejected=[r for r in rows if r["q_v1"] == "rejected"], rows=rows)
    json.dump(rep, open(out, "x"), indent=1)
    print(json.dumps(rep["totals"]), "changed:", [(r["id"], r["page"], r["recorded_c_v0_1"], "->", r["q_v1"]) for r in changed])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
