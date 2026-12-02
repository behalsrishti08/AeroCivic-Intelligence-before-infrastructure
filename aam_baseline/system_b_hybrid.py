#!/usr/bin/env python3
"""System B: hybrid retrieval (BM25 + dense embeddings + reciprocal rank fusion).

Status: B-v0.1. Retrieval only; no generation (that is System C). No accuracy measured.
System A (system_a_keyword.py, spec A-v0.2) is imported, never modified. Same page-level
passages, same question rows, same label rule and same run-JSON schema as A, so A's `eval`
command scores B's output unchanged.

Usage (same inputs as A):
  python3 system_b_hybrid.py run PASSAGES.jsonl JURIS.json ANNOTATIONS.xlsx RUN_B.json
         [--embedder lsa|fastembed|st] [--queries original|paraphrase] [--k 5]

Design decisions, all fixed BEFORE looking at any B result and never tuned on the questions:
  * Query text per question number is frozen in QUERIES / PARAPHRASES below (hash recorded).
  * BM25 k1=1.5, b=0.75 (textbook defaults) over whole pages.
  * Dense scores use ~180-word windows (30 overlap) because encoders truncate (MiniLM 256
    tokens, bge-small 512 tokens) and a page is longer; a page's dense score = max window.
  * RRF constant 60 (Cormack et al. 2009 default), over the two full rankings.
  * Label rule = System A's rule applied to B's top-k pages: a page is evidence only if it
    holds a spec term and passes the spec gate. Pages retrieved without any term are shown
    but never support a label. This isolates the retrieval effect.
  * No score threshold anywhere (a threshold would be tuning).
  * Index is built per jurisdiction, so another jurisdiction's text cannot be retrieved.
  * Documents named in juris.json "superseded_documents" are retrieved and flagged, but
    never count as label evidence.
  * Table-like pages (>=50 single-letter tokens and >=10% of tokens) are flagged
    needs_original_pdf_check; labels from tables must be read in the original PDF.

Embedders:
  lsa        TF-IDF + truncated SVD, scikit-learn only, fully offline. Latent semantic
             analysis, NOT a neural encoder. Default here because the build sandbox has no
             network and no model weights. Weak at paraphrase compared with neural models.
  fastembed  BAAI/bge-small-en-v1.5 via ONNX Runtime (no PyTorch). UNTESTED in the build sandbox.
  st         same model via sentence-transformers. UNTESTED in the build sandbox.
"""
import argparse, hashlib, json, math, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_a_keyword as A  # frozen System A; imported read-only

SPEC_VERSION = "B-v0.1"
RRF_K = 60
BM25_K1, BM25_B = 1.5, 0.75
WIN, STRIDE = 180, 150
TABLE_MIN_SINGLES, TABLE_MIN_RATIO = 50, 0.10
MODEL_NAME = "BAAI/bge-small-en-v1.5"

QUERIES = {
    1: "definition of vertiport: a facility for vertical take-off and landing aircraft",
    2: "definition of heliport or helipad: a facility for helicopter landing and take-off",
    3: "zoning districts where aviation landing facilities such as heliports or vertiports are allowed",
    4: "whether a heliport or vertiport is a permitted use, conditional use, or special exception",
    5: "public hearing or special approval procedure required for a heliport or vertiport",
    6: "airport overlay district or airport compatibility regulations and height limits near airports",
    7: "noise limits or noise compatibility rules for airports, heliports or aircraft operations",
    8: "FAA, FDOT or state approval required for a heliport, vertiport or aircraft landing area",
    9: "setback, distance or location requirements for heliport or vertiport landing areas",
    10: "requirements for a heliport or vertiport that refer to another section, article or chapter",
}
# Second wording, mostly avoiding the keywords A depends on. Used only for the robustness test.
PARAPHRASES = {
    1: "what the code says a landing site for electric air taxis that lift off vertically is",
    2: "what the code says a place for helicopters to land and take off is",
    3: "which kinds of land or districts can host a rooftop or ground pad for rotorcraft",
    4: "whether a landing pad for rotorcraft is allowed outright or only with extra permission",
    5: "whether a neighbourhood meeting, board review or special permission is needed for an aircraft landing pad",
    6: "special zones around airports that limit what can be built nearby, including height",
    7: "rules about sound levels or noise from aircraft landing areas",
    8: "whether federal or state aviation agencies must sign off on a landing pad",
    9: "how far an aircraft landing pad must sit from property boundaries",
    10: "landing pad rules that depend on another part of the code",
}
STOP = set("a an the of or and to for in on at by is are be as that this with from it its if than then such any".split())


def spec_hash(q):
    blob = json.dumps(dict(q=q, rrf=RRF_K, k1=BM25_K1, b=BM25_B, win=WIN, stride=STRIDE,
                           table=[TABLE_MIN_SINGLES, TABLE_MIN_RATIO], model=MODEL_NAME), sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def tok(text):
    out = []
    for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()):
        if w in STOP:
            continue
        if len(w) > 4 and w.endswith("es"):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out


class BM25Index:
    def __init__(self, pages):
        self.docs = [tok(p["text"]) for p in pages]
        self.n = len(pages)
        self.avg = (sum(len(d) for d in self.docs) / self.n) or 1.0
        self.df = {}
        for d in self.docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1
        self.tf = [{} for _ in self.docs]
        for i, d in enumerate(self.docs):
            for t in d:
                self.tf[i][t] = self.tf[i].get(t, 0) + 1

    def scores(self, query):
        q = tok(query)
        sc = [0.0] * self.n
        for t in set(q):
            df = self.df.get(t, 0)
            if not df:
                continue
            idf = math.log(1 + (self.n - df + 0.5) / (df + 0.5))
            for i in range(self.n):
                f = self.tf[i].get(t, 0)
                if f:
                    ln = len(self.docs[i]) or 1
                    sc[i] += idf * f * (BM25_K1 + 1) / (f + BM25_K1 * (1 - BM25_B + BM25_B * ln / self.avg))
        return sc


# ------------------------------------------------------------------ embedders
class LSAEmbedder:
    name = "lsa-tfidf-svd128 (scikit-learn; not a neural encoder)"

    def __init__(self, dim=128):
        self.dim = dim

    def fit_encode_docs(self, texts):
        import numpy as np
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vec = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), min_df=2, stop_words="english")
        X = self.vec.fit_transform(texts)
        n = max(2, min(self.dim, X.shape[1] - 1, X.shape[0] - 1))
        self.svd = TruncatedSVD(n_components=n, random_state=0)
        Z = self.svd.fit_transform(X)
        return self._norm(Z)

    def encode_queries(self, texts):
        return self._norm(self.svd.transform(self.vec.transform(texts)))

    @staticmethod
    def _norm(Z):
        import numpy as np
        n = np.linalg.norm(Z, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return Z / n


class FastEmbedEmbedder:
    name = f"fastembed:{MODEL_NAME} (ONNX)"

    def __init__(self):
        from fastembed import TextEmbedding
        self.m = TextEmbedding(MODEL_NAME)

    def fit_encode_docs(self, texts):
        import numpy as np
        Z = np.array(list(self.m.embed(texts)))
        return Z / np.linalg.norm(Z, axis=1, keepdims=True)

    def encode_queries(self, texts):
        import numpy as np
        Z = np.array(list(self.m.embed(texts)))
        return Z / np.linalg.norm(Z, axis=1, keepdims=True)


class STEmbedder:
    name = f"sentence-transformers:{MODEL_NAME}"

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.m = SentenceTransformer(MODEL_NAME)

    def fit_encode_docs(self, texts):
        return self.m.encode(texts, normalize_embeddings=True, batch_size=32)

    def encode_queries(self, texts):
        return self.m.encode(texts, normalize_embeddings=True)


def make_embedder(kind):
    return {"lsa": LSAEmbedder, "fastembed": FastEmbedEmbedder, "st": STEmbedder}[kind]()


# ------------------------------------------------------------------ retrieval
def windows(text):
    w = text.split()
    if len(w) <= WIN:
        return [" ".join(w)] if w else [""]
    return [" ".join(w[i:i + WIN]) for i in range(0, max(1, len(w) - 30), STRIDE)]


def table_like(text):
    toks = text.split()
    singles = sum(1 for x in toks if x in ("P", "C", "D", "A", "S", "X", "-", "–", "●", "•", "✓"))
    return singles >= TABLE_MIN_SINGLES and singles / max(1, len(toks)) >= TABLE_MIN_RATIO


def rank_of(scores):
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    r = {}
    for pos, i in enumerate(order, 1):
        if scores[i] > 0 or pos == 1:
            r[i] = pos
    return r


class JurisdictionIndex:
    """Everything is built from ONE jurisdiction's pages; no cross-jurisdiction state."""

    def __init__(self, pages, embedder):
        import numpy as np
        self.pages = pages
        t0 = time.perf_counter()
        self.bm25 = BM25Index(pages)
        self.win_text, self.win_page = [], []
        for pi, p in enumerate(pages):
            for w in windows(p["text"]):
                self.win_text.append(w)
                self.win_page.append(pi)
        self.emb = embedder
        self.W = embedder.fit_encode_docs(self.win_text)
        self.win_page = np.array(self.win_page)
        self.build_s = time.perf_counter() - t0

    def search(self, query, k):
        import numpy as np
        bm = self.bm25.scores(query)
        q = self.emb.encode_queries([query])[0]
        ws = self.W @ q
        dense = np.full(len(self.pages), -1.0)
        for wi, pi in enumerate(self.win_page):
            if ws[wi] > dense[pi]:
                dense[pi] = ws[wi]
        rb, rd = rank_of(bm), rank_of(list(dense))
        fused = {}
        for i in range(len(self.pages)):
            s = 0.0
            if i in rb:
                s += 1.0 / (RRF_K + rb[i])
            if i in rd:
                s += 1.0 / (RRF_K + rd[i])
            fused[i] = s
        order = sorted(fused, key=lambda i: -fused[i])[:k]
        return [dict(i=i, rrf=fused[i], bm25_rank=rb.get(i), dense_rank=rd.get(i),
                     bm25=round(bm[i], 3), dense_sim=round(float(dense[i]), 3)) for i in order]


def cmd_run(a, embedder=None):
    pages = [json.loads(l) for l in Path(a.passages).read_text(encoding="utf-8").splitlines() if l.strip()]
    raw = json.loads(Path(a.juris).read_text())
    juris = A.load_juris(a.juris)
    superseded = {j: set((v.get("superseded_documents") if isinstance(v, dict) else []) or []) for j, v in raw.items()}
    rows = [r for r in A.read_sheet(a.annotations) if r.get("ID")]
    qset = PARAPHRASES if a.queries == "paraphrase" else QUERIES
    embedder = embedder or make_embedder(a.embedder)
    ingested = {p["doc_id"] for p in pages}
    indexes, results, timings = {}, [], dict(index_build_s={}, query_ms=[])
    for row in rows:
        qid, j = row["ID"], row.get("Jurisdiction")
        spec = A.SPEC.get(A.qnum(qid))
        cfg = juris.get(j, dict(documents=[], required=[], coverage_verified=False))
        docs = set(cfg["documents"])
        missing = sorted(docs - ingested)
        covered = cfg["coverage_verified"] and bool(docs) and not missing
        corpus = [p for p in pages if p["doc_id"] in docs]
        rec = dict(id=qid, jurisdiction=j, hits=[], label=None, coverage_verified=covered,
                   query=qset.get(A.qnum(qid)))
        if missing:
            rec["note"] = "listed documents not ingested: " + ", ".join(missing)
        if spec is None or A.qnum(qid) not in qset:
            rec.update(label="Needs review", note="no frozen query/spec for this question number")
        elif not corpus:
            rec.update(label="Needs review", note="no captured text for this jurisdiction")
        else:
            if j not in indexes:
                indexes[j] = JurisdictionIndex(corpus, embedder)
                timings["index_build_s"][j] = round(indexes[j].build_s, 3)
            t0 = time.perf_counter()
            found = indexes[j].search(qset[A.qnum(qid)], a.k)
            timings["query_ms"].append((time.perf_counter() - t0) * 1000)
            ev_ex, ev_rel = False, False
            for h in found:
                p = indexes[j].pages[h["i"]]
                ex, rel, gate_ok, mention = A.assess(p["text"], spec)
                stale = p["doc_id"] in superseded.get(j, set())
                has_term = bool((ex or rel) and gate_ok)
                counts = has_term and not stale
                ev_ex |= bool(ex) and gate_ok and not stale
                ev_rel |= bool(rel) and gate_ok and not stale
                rec["hits"].append(dict(
                    doc_id=p["doc_id"], page=p["page"], score=round(h["rrf"], 5),
                    bm25_rank=h["bm25_rank"], dense_rank=h["dense_rank"], bm25=h["bm25"], dense_sim=h["dense_sim"],
                    evidence_type=(A.evidence_type(ex, rel, mention, spec) if has_term else "no spec term (retrieved only)"),
                    counts_as_label_evidence=counts, exact=ex if gate_ok else [], related=rel if gate_ok else [],
                    superseded_document=stale, needs_original_pdf_check=table_like(p["text"]),
                    snippet=A.snippet(p["text"], ex or rel) if has_term else re.sub(r"\s+", " ", p["text"])[:200].strip()))
            if ev_ex:
                rec["label"] = "Found"
            elif ev_rel:
                rec["label"] = "Ambiguous"
            elif covered:
                rec["label"] = "Not found in reviewed scope"
            else:
                rec["label"] = "Needs review"
                rec["note"] = (rec.get("note", "") + " no label evidence among retrieved pages; corpus coverage not verified, or evidence only in superseded documents").strip()
            if any(h["superseded_document"] for h in rec["hits"]):
                rec["note"] = (rec.get("note", "") + " some hits are from superseded documents (flagged, not counted)").strip()
        results.append(rec)
    qh = hashlib.sha256(json.dumps(sorted(qset.items())).encode()).hexdigest()[:12]
    run = dict(system="B", spec_version=SPEC_VERSION, spec_hash=spec_hash(qset), k=a.k, query_set=a.queries,
               query_set_hash=qh, embedder=embedder.name, rrf_k=RRF_K,
               generated=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
               timings=dict(index_build_s=timings["index_build_s"],
                            query_ms_mean=round(sum(timings["query_ms"]) / max(1, len(timings["query_ms"])), 2),
                            query_ms_max=round(max(timings["query_ms"], default=0), 2), n_queries=len(timings["query_ms"])),
               inputs=dict(passages_sha256=A.sha_file(a.passages), juris_sha256=A.sha_file(a.juris),
                           annotations_sha256_at_run=A.sha_file(a.annotations), question_set_hash=A.question_hash(rows),
                           corpus_manifest={d: dict(sha256=p["sha256"], extractor=p["extractor"]) for p in pages
                                            for d in [p["doc_id"]] if any(d in c["documents"] for c in juris.values())},
                           coverage={j: dict(c, covered=bool(c["coverage_verified"] and c["documents"]
                                                             and not set(c["documents"]) - ingested)) for j, c in juris.items()}),
               results=results)
    Path(a.out).write_text(json.dumps(run, indent=1), encoding="utf-8")
    print(f"System B {len(results)} questions -> {a.out} (spec {SPEC_VERSION}/{run['spec_hash']}, {embedder.name}, "
          f"queries={a.queries}, query mean {run['timings']['query_ms_mean']} ms)")
    return run


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run")
    for n in ("passages", "juris", "annotations", "out"):
        s.add_argument(n)
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--embedder", default="lsa", choices=["lsa", "fastembed", "st"])
    s.add_argument("--queries", default="original", choices=["original", "paraphrase"])
    s.set_defaults(f=cmd_run)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
