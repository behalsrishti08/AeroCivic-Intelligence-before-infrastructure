#!/usr/bin/env python3
"""Review interface v3 (Sprint D8A): static, self-contained page. No server, network or key. Reads inputs, modifies none.
Usage: python3 -I build_review_ui_v3.py RESULTS_DIR OUT.html [--fixture]     (refuses to overwrite OUT)
Reads run_A.json, run_B.json (B1: BM25+LSA), run_B2_bge.json (B2: BM25+BGE, optional), run_C.json + trace_C.jsonl (C), passages.jsonl, juris.json.
Quote spans are computed here with the Q-v1 matcher on the stored page text. C-v0.1 recorded labels/validation are shown as recorded."""
import argparse, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import quote_match as Q

SYSTEMS = [("A", "run_A.json", "A: keyword"), ("B1", "run_B.json", "B1: BM25 + LSA"),
           ("B2", "run_B2_bge.json", "B2: BM25 + BGE-small"), ("C", "run_C.json", "C: BGE retrieval + LLM")]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_systems(R):
    systems = []
    for key, fn, label in SYSTEMS:
        if not (R / fn).exists():
            continue
        run = json.load(open(R / fn)); inp = run.get("inputs", {}); ret = run.get("retrieval") or {}
        meta = dict(spec_version=run.get("spec_version"), spec_hash=run.get("spec_hash"), embedder=run.get("embedder") or ret.get("embedder"),
                    model=run.get("llm_model"), query_set=run.get("query_set"), query_set_hash=run.get("query_set_hash"),
                    question_set_hash=inp.get("question_set_hash"), k=run.get("k"), rrf_k=run.get("rrf_k") or ret.get("rrf_k"),
                    passages_sha256=inp.get("passages_sha256"), juris_sha256=inp.get("juris_sha256"), generated=run.get("generated"))
        if key == "C" and ret.get("spec"):
            meta["spec_hash"] = ret["spec"].split("/")[-1]
            meta["spec_version"] = f"{run.get('spec_version')} over {ret['spec'].split('/')[0]}"
        systems.append(dict(key=key, label=label, file=fn, file_sha=sha(R / fn), meta=meta, run=run))
    return systems


def c_views(R, C, pages):
    trace = {}
    if (R / "trace_C.jsonl").exists():
        for l in (R / "trace_C.jsonl").read_text(encoding="utf-8").splitlines():
            if l.strip():
                t = json.loads(l); trace[t["id"]] = t
    for r in C["run"]["results"]:
        valid, rej = [], []
        for c in r.get("citations") or []:
            m = Q.find_quote(c["quote"], pages.get((c["doc_id"], int(c["page"])), {}).get("text", ""))
            valid.append(dict(c, start=m["start"], end=m["end"], q_mode=m["mode"]))
        validq = {Q.normalize(c["quote"])[0] for c in valid}
        try:
            raw = (json.loads(trace[r["id"]]["raw_output"]).get("citations") or []) if r["id"] in trace else []
        except Exception:
            raw = []
        for c in raw:
            if Q.normalize(str(c.get("quote", "")))[0] in validq:
                continue
            key = (c.get("doc_id"), int(c.get("page", -1))); txt = pages.get(key, {}).get("text", "")
            ck = Q.check_citation(c.get("quote", ""), txt) if txt else dict(status="rejected", why="page not available", match=None)
            m = ck["match"] or {}
            why = next((x["why"] for x in r.get("rejected_citations", []) if x.get("page") == key[1]), "rejected (reason not stored)")
            rej.append(dict(doc_id=key[0], page=key[1], quote=c.get("quote", ""), why=why, q_status=ck["status"], q_why=ck["why"],
                            q_mode=m.get("mode"), start=m.get("start"), end=m.get("end")))
        if not raw and r.get("rejected_citations"):
            rej = [dict(doc_id=x.get("doc_id"), page=x.get("page"), quote="", why=x.get("why"), q_status="unknown", q_why="trace not available") for x in r["rejected_citations"]]
        r["c_view"] = dict(valid=valid, rejected=rej, table_like=sum(1 for c in valid if c.get("needs_original_pdf_check")),
                           superseded=any(c.get("superseded_document") for c in valid), no_keyword=sum(1 for c in valid if c.get("evidence_without_keyword")))


def compare(byk):
    cmp = dict(has_b2="B2" in byk and "C" in byk, per_question={}, checks=[])
    if not cmp["has_b2"]:
        return cmp
    b2, c = byk["B2"], byk["C"]
    for fld, lab in (("embedder", "embedder"), ("spec_hash", "retrieval spec hash"), ("rrf_k", "RRF constant"), ("k", "top-k"),
                     ("passages_sha256", "passages fingerprint"), ("question_set_hash", "question-set hash"), ("juris_sha256", "jurisdiction-metadata fingerprint")):
        x, y = b2["meta"].get(fld), c["meta"].get(fld)
        cmp["checks"].append(dict(ok=str(x) == str(y), text=f"{lab}: B2={str(x)[:24]} C={str(y)[:24]}"))
    bq = {r["id"]: r for r in b2["run"]["results"]}
    for r in c["run"]["results"]:
        bp = [(h["doc_id"], h["page"]) for h in bq.get(r["id"], {}).get("hits", [])]; cp = [(h["doc_id"], h["page"]) for h in r["hits"]]
        cmp["per_question"][r["id"]] = dict(identical=bp == cp and r["id"] in bq, b2=[p for _, p in bp], c=[p for _, p in cp], pages=[p for _, p in cp])
    n_id = sum(v["identical"] for v in cmp["per_question"].values()); n = len(cmp["per_question"])
    cmp["checks"].append(dict(ok=(n_id == n), text=f"identical ordered retrieved pages for B2 and C on {n_id}/{n} questions"))
    return cmp


def build(R, out, fixture=False):
    R = Path(R)
    if Path(out).exists():
        raise SystemExit(f"{out} exists; refusing to overwrite")
    if not (R / "run_A.json").exists():
        raise SystemExit("run_A.json is required")
    juris = json.load(open(R / "juris.json")); pages = {}
    for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            p = json.loads(l); pages[(p["doc_id"], p["page"])] = p
    systems = load_systems(R); byk = {s["key"]: s for s in systems}
    if "C" in byk:
        c_views(R, byk["C"], pages)
    cmp = compare(byk)
    cnt, shas = {}, {}
    for (d, pg), p in pages.items():
        shas[d] = p["sha256"]; cnt[d] = cnt.get(d, 0) + 1
    docs = {}
    for j, v in juris.items():
        if isinstance(v, dict):
            for d in v.get("documents", []):
                docs[d] = dict(v.get("document_meta", {}).get(d, {}), jurisdiction=j, sha256=shas.get(d, ""), pages=cnt.get(d), coverage_verified=bool(v.get("coverage_verified")))
    need = {(h["doc_id"], h["page"]) for s in systems for q in s["run"]["results"] for h in q["hits"]}
    if "C" in byk:
        for r in byk["C"]["run"]["results"]:
            need |= {(c["doc_id"], int(c["page"])) for c in r["c_view"]["valid"] + r["c_view"]["rejected"] if c.get("page") is not None}
    qtext = {}
    for s in systems:
        for q in s["run"]["results"]:
            if q.get("question"):
                qtext.setdefault(q["id"], q["question"])
            elif q.get("query"):
                qtext.setdefault(q["id"], q["query"])
    data = dict(systems=[dict(key=s["key"], label=s["label"], file=s["file"], file_sha=s["file_sha"], meta=s["meta"], run=s["run"]) for s in systems],
                docs=docs, cmp=cmp, fixture=fixture, questions=qtext, pages={f"{d}:{p}": pages[(d, p)]["text"] for (d, p) in sorted(need) if (d, p) in pages})
    html = (HERE / "review_v3_template.html").read_text(encoding="utf-8")
    html = html.replace("__SCRIPT__", (HERE / "review_v3.js").read_text(encoding="utf-8")).replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    Path(out).write_text(html, encoding="utf-8")
    n = sum(v["identical"] for v in cmp["per_question"].values())
    print(f"wrote {out} ({len(html)//1024} KB; systems {[s['key'] for s in systems]}; B2==C ordered pages on {n}/{len(cmp['per_question'])})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--fixture", action="store_true")
    a = ap.parse_args(); build(a.results, a.out, a.fixture)
