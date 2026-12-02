#!/usr/bin/env python3
"""Local interactive evidence-review app. A planner types a NEW question, picks a jurisdiction, and sees retrieved
pages (hybrid BM25 + dense RRF), optional LLM analysis with validated citations, applicability, uncertainty and
abstention, plus document versions. It makes NO legal compliance determination.

Safety: binds 127.0.0.1 only; checks Host/Origin and a custom header on POST; question length limit; the OpenRouter key
is read from the environment at start-up and is never logged, stored or sent to the browser; LLM call budget per run.
Ad-hoc questions have no pre-registered spec, so System A is NOT applicable and no label is computed from keywords:
the label comes only from validated model output (or 'Needs review').

Usage:
  python3 serve_app.py --passages results/passages.jsonl --juris results/juris.json --embedder fastembed \
      [--model OPENROUTER_MODEL_ID] [--port 8765] [--cache-dir .cache/embeddings] [--max-llm-calls 40]
Test-only flags (banner shown): AAM_TEST=1 with --embedder fake and/or --mock-llm."""
import argparse, hashlib, json, os, re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import system_a_keyword as A
import system_b_hybrid as B
import system_c_llm as C
import system_b_cached as SC

MAX_Q = 500
STOP = set("the a an of and or to in on for is are be by with at as it this that what which does do can any there their under from".split())
S = {}   # server state


def terms(q):
    return sorted({w for w in re.findall(r"[a-z][a-z\-]{2,}", q.lower()) if w not in STOP})


def load_state(a):
    pages = [json.loads(l) for l in Path(a.passages).read_text(encoding="utf-8").splitlines() if l.strip()]
    raw = json.loads(Path(a.juris).read_text())
    meta = {}
    for v in raw.values():
        if isinstance(v, dict):
            meta.update(v.get("document_meta", {}))
    cache, mfp, model_id, key = SC.build_embedder(a.embedder, a.cache_dir)
    ingested = {p["doc_id"] for p in pages}
    if a.annotations:      # list jurisdictions that have questions but no captured text yet, so the UI says so honestly
        for r in A.read_sheet(a.annotations):
            if r.get("Jurisdiction") and r["Jurisdiction"] not in raw:
                raw[r["Jurisdiction"]] = dict(documents=[], required_documents=[], coverage_verified=False)
    juris, idx = {}, {}
    for j, v in raw.items():
        docs = set(v.get("documents", [])); have = sorted(docs & ingested)
        corpus = [p for p in pages if p["doc_id"] in docs]
        covered = bool(v.get("coverage_verified")) and bool(docs) and not (docs - ingested)
        jm = {d: m for d, m in (v.get("document_meta") or {}).items() if d in docs} if isinstance(v, dict) else {}
        juris[j] = dict(document_meta=jm, documents=sorted(docs), captured=have, missing=sorted(docs - ingested), required=v.get("required_documents", []),
                        coverage_verified=covered, superseded=sorted(v.get("superseded_documents") or []), pages=len(corpus))
        if corpus:
            idx[j] = B.JurisdictionIndex(corpus, cache)
    client, test_flags = None, []
    if a.model and a.mock_llm:
        raise SystemExit("Use either --model or --mock-llm, not both.")
    if a.embedder == "fake":
        test_flags.append("FAKE embedder: retrieval is not meaningful")
    if a.mock_llm:
        if os.environ.get("AAM_TEST") != "1":
            raise SystemExit("--mock-llm is test-only (AAM_TEST=1).")
        client = C.MockClient(mock_fn, max_requests=a.max_requests, max_total_tokens=a.max_total_tokens); test_flags.append("MOCK LLM: analysis is synthetic")
    elif a.model:
        client = C.OpenRouterClient(a.model, max_requests=a.max_requests, max_total_tokens=a.max_total_tokens)   # exits if OPENROUTER_API_KEY is unset
    S.update(pages=pages, juris=juris, idx=idx, meta=meta, client=client, k=a.k, cache=cache, flags=test_flags,
             embedder=cache.name, llm_calls=0, max_llm=a.max_llm_calls, model=getattr(client, "model", None),
             log=Path(a.session_log) if a.session_log else None, raw=raw)
    print(f"Ready: {len(pages)} pages, jurisdictions with text: {sorted(idx)}; cache hits={cache.stats['hits']} misses={cache.stats['misses']}; "
          f"LLM: {S['model'] or 'disabled'}")


def mock_fn(msgs):
    """Synthetic: cites the first sentence-like chunk of the first page, to exercise the validator. NOT a result."""
    m = re.search(r'<page doc_id="([^"]+)" page=(\d+)[^>]*>\n(.*?)\n</page>', msgs[1]["content"], re.S)
    if not m:
        return json.dumps(dict(label="NoEvidence", summary="", citations=[], applicability=dict(applies_to="", conditions="", limits=""),
                               uncertainty=dict(level="high", reasons="mock"), abstain=False, abstain_reason=""))
    words = m.group(3).split()[:12]
    return json.dumps(dict(label="Ambiguous", summary="MOCK summary", citations=[dict(doc_id=m.group(1), page=int(m.group(2)), quote=" ".join(words))],
                           applicability=dict(applies_to="mock", conditions="mock", limits="mock"),
                           uncertainty=dict(level="high", reasons="mock output"), abstain=False, abstain_reason=""))


def ask(body):
    j, q = body.get("jurisdiction"), (body.get("question") or "").strip()
    if j not in S["juris"]:
        return 400, dict(error="unknown jurisdiction")
    if not q or len(q) > MAX_Q:
        return 400, dict(error=f"question must be 1-{MAX_Q} characters")
    cfg = S["juris"][j]
    out = dict(jurisdiction=j, question=q, system_a="Not applicable: ad-hoc questions have no pre-registered spec terms (A-v0.2 is frozen to Q1-Q10).",
               retrieval=dict(spec=f"{B.SPEC_VERSION}-style hybrid", embedder=S["embedder"], rrf_k=B.RRF_K, query="your question, verbatim; no query rewriting"),
               coverage_verified=cfg["coverage_verified"], hits=[], label=None, notes=[], terms=terms(q))
    if j not in S["idx"]:
        out.update(label="Needs review", notes=["No captured text for this jurisdiction. Nothing was searched and nothing was sent to a model."])
        return 200, out
    ix = S["idx"][j]
    found = ix.search(q, S["k"])
    pg = [ix.pages[h["i"]] for h in found]
    sup = set(cfg["superseded"])
    for h, p in zip(found, pg):
        low = p["text"].lower()
        out["hits"].append(dict(doc_id=p["doc_id"], page=p["page"], rrf=round(h["rrf"], 5), bm25_rank=h["bm25_rank"], dense_rank=h["dense_rank"],
                                matched_terms=[t for t in out["terms"] if t in low], table_like=B.table_like(p["text"]),
                                superseded=p["doc_id"] in sup, snippet=re.sub(r"\s+", " ", p["text"])[:220].strip()))
    out["notes"].append("Retrieval only: pages ranked by hybrid score. A page being listed is not evidence that it answers the question.")
    if not cfg["coverage_verified"]:
        out["notes"].append("Corpus coverage for this jurisdiction is NOT verified: absence of evidence cannot be reported as 'not found'.")
    if body.get("use_llm"):
        if S["client"] is None:
            out["notes"].append("LLM analysis is not enabled on this server (start with --model and OPENROUTER_API_KEY in the environment).")
            out["label"] = "Needs review"
        elif S["llm_calls"] >= S["max_llm"]:
            out["notes"].append("LLM call budget for this server run is used up.")
            out["label"] = "Needs review"
        else:
            S["llm_calls"] += 1
            retrieved = {(p["doc_id"], p["page"]): p for p in pg}
            jmeta = cfg["document_meta"]
            try:
                res, raw, usage, model, msgs, err = C.analyse(S["client"], q, pg, jmeta)
            except C.BudgetExhausted as e:
                res = raw = None; model = S["model"]; err = "request/token cap reached: " + str(e)
            if err or res is None:
                label, valid, rej, notes = "Needs review", [], [], [err or "no usable model output"]
            else:
                label, valid, rej, notes = C.validate(res, retrieved, sup, None, cfg["coverage_verified"])
            cited = {(v["doc_id"], v["page"]) for v in valid}
            for h in out["hits"]:
                h["cited"] = (h["doc_id"], h["page"]) in cited
            out.update(label=label, citations=valid, rejected_citations=rej, summary=(res or {}).get("summary"),
                       applicability=(res or {}).get("applicability"), uncertainty=(res or {}).get("uncertainty"),
                       model_abstained=bool((res or {}).get("abstain")), model=model, llm_error=err)
            out["notes"] += notes
            out["notes"].append("Every quote shown above passed an exact-match check against the cited page. The summary text itself is model-written and unchecked: read the quotes and the page.")
    else:
        out["label"] = "Retrieval only (no analysis requested)"
    if S["log"]:
        with open(S["log"], "a", encoding="utf-8") as f:     # no key, no page text
            f.write(json.dumps(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), j=j, q=q, llm=bool(body.get("use_llm")), label=out["label"],
                                    pages=[h["page"] for h in out["hits"]], cited=[c["page"] for c in out.get("citations", [])],
                                    rejected=len(out.get("rejected_citations", [])))) + "\n")
    return 200, out


class H(BaseHTTPRequestHandler):
    server_version = "AAM"

    def log_message(self, *a):
        pass

    def _send(self, code, obj=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if "text" in ctype or "json" in ctype else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers(); self.wfile.write(data)

    def _host_ok(self):
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, dict(error="bad host"))
        path, _, qs = self.path.partition("?")
        if path == "/":
            return self._send(200, raw=(HERE / "app.html").read_bytes(), ctype="text/html")
        if path == "/api/meta":
            return self._send(200, dict(juris=S["juris"], llm=bool(S["client"]), model=S["model"], flags=S["flags"], accounting=(S["client"].snapshot() if S["client"] else None),
                                        embedder=S["embedder"], max_q=MAX_Q, llm_calls=S["llm_calls"], max_llm=S["max_llm"]))
        if path == "/api/page":
            from urllib.parse import parse_qs
            d = parse_qs(qs); doc, pg = (d.get("doc") or [""])[0], (d.get("page") or ["0"])[0]
            for p in S["pages"]:
                if p["doc_id"] == doc and str(p["page"]) == pg:
                    return self._send(200, dict(doc_id=doc, page=p["page"], text=p["text"], table_like=B.table_like(p["text"]), extractor=p.get("extractor")))
            return self._send(404, dict(error="page not found"))
        self._send(404, dict(error="not found"))

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-AAM") != "1":
            return self._send(403, dict(error="forbidden"))
        org = self.headers.get("Origin")
        if org and org.split("://", 1)[-1].split(":")[0] not in ("127.0.0.1", "localhost"):
            return self._send(403, dict(error="bad origin"))
        n = int(self.headers.get("Content-Length") or 0)
        if self.path != "/api/ask" or n <= 0 or n > 10_000:
            return self._send(400, dict(error="bad request"))
        try:
            body = json.loads(self.rfile.read(n))
        except Exception:
            return self._send(400, dict(error="bad json"))
        try:
            code, obj = ask(body)
        except Exception as e:          # never leak internals or secrets to the browser
            print("ask() failed:", type(e).__name__, str(e)[:200], file=sys.stderr)
            code, obj = 500, dict(error="internal error; see server terminal")
        self._send(code, obj)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--passages", required=True); ap.add_argument("--juris", required=True)
    ap.add_argument("--embedder", required=True, choices=["fastembed", "st", "fake"])
    ap.add_argument("--model"); ap.add_argument("--mock-llm", action="store_true")
    ap.add_argument("--port", type=int, default=8765); ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--cache-dir", default=str(HERE.parent / ".cache" / "embeddings"))
    ap.add_argument("--annotations"); ap.add_argument("--max-requests", type=int, default=60); ap.add_argument("--max-total-tokens", type=int, default=200000); ap.add_argument("--max-llm-calls", type=int, default=40); ap.add_argument("--session-log")
    a = ap.parse_args()
    load_state(a)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Open http://127.0.0.1:{a.port}/   (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
