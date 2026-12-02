#!/usr/bin/env python3
"""B-v0.2-bge-small with a persistent embedding cache and a full run fingerprint.
Same retrieval, constants, queries and label rule as system_b_neural.py / system_b_hybrid.py (imported, unmodified).
Writes a NEW run file only. The embedder must be named; there is no LSA fallback.
Usage: python3 system_b_cached.py run PASSAGES JURIS ANNOTATIONS OUT.json --embedder fastembed [--queries original|paraphrase] [--cache-dir DIR]
Test-only: --embedder fake requires AAM_TEST=1 and is labelled FAKE in the output."""
import argparse, hashlib, json, os, platform, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import system_a_keyword as A
import system_b_hybrid as B
import embed_cache as EC

B.SPEC_VERSION = "B-v0.2-bge-small"      # same spec as system_b_neural.py; cache does not change results


class FakeEmbedder:
    """TEST ONLY. Hashed bag-of-words; not a retrieval model."""
    name = "FAKE-test-embedder (not a model)"

    def _enc(self, texts):
        import numpy as np, re
        Z = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z]+", t.lower()):
                Z[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
        n = np.linalg.norm(Z, axis=1, keepdims=True); n[n == 0] = 1
        return Z / n
    fit_encode_docs = encode_queries = _enc


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_results_sha(results):
    return hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest()


def build_embedder(kind, cache_dir):
    if kind == "fake":
        if os.environ.get("AAM_TEST") != "1":
            raise SystemExit("--embedder fake is test-only (set AAM_TEST=1). Nothing was run.")
        inner, fp = FakeEmbedder(), {"fake": True}
    else:
        try:
            inner = B.make_embedder(kind)
        except Exception as e:
            raise SystemExit(f"Cannot load embedder '{kind}' ({type(e).__name__}: {str(e)[:200]}). Nothing was run. LSA is NOT substituted.")
        fp = EC.model_fingerprint()
    model_id = f"{inner.name}|{B.MODEL_NAME if kind != 'fake' else 'fake'}|{fp.get('model_file_sha256')}|{fp.get('fastembed')}|{fp.get('onnxruntime')}"
    key = hashlib.sha256(model_id.encode()).hexdigest()[:12]
    cache = EC.CachedEmbedder(inner, model_id, Path(cache_dir) / f"emb_{key}.sqlite")
    return cache, fp, model_id, key


def fingerprint(a, cache, mfp, model_id, key, wall_s):
    code = {n: sha(HERE / n) for n in ("system_a_keyword.py", "system_b_hybrid.py", "system_b_neural.py", "system_b_cached.py", "embed_cache.py", "system_c_llm.py") if (HERE / n).exists()}
    return dict(run_fingerprint_version=2, python=platform.python_version(), platform=platform.platform(), machine=platform.machine(),
                libs={k: v for k, v in mfp.items() if k in ("fastembed", "onnxruntime", "numpy")},
                model=dict(name=("FAKE (test only)" if mfp.get("fake") else B.MODEL_NAME), file=mfp.get("model_file"), file_sha256=mfp.get("model_file_sha256"), bytes=mfp.get("model_file_bytes")),
                cache=dict(key=key, model_id_sha256=hashlib.sha256(model_id.encode()).hexdigest()[:16], **{k: (round(v, 3) if isinstance(v, float) else v) for k, v in cache.stats.items()}),
                code_sha256=code, passages_sha256=sha(a.passages), juris_sha256=sha(a.juris), annotations_sha256=sha(a.annotations),
                wall_s=round(wall_s, 3))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run")
    for n in ("passages", "juris", "annotations", "out"):
        s.add_argument(n)
    s.add_argument("--embedder", required=True, choices=["fastembed", "st", "fake"])
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--queries", default="original", choices=["original", "paraphrase"])
    s.add_argument("--cache-dir", default=str(HERE.parent / ".cache" / "embeddings"))
    a = ap.parse_args()
    if Path(a.out).exists():
        raise SystemExit(f"{a.out} already exists; refusing to overwrite an experiment output. Choose a new name.")
    cache, mfp, model_id, key = build_embedder(a.embedder, a.cache_dir)
    t0 = time.perf_counter()
    B.cmd_run(a, embedder=cache)
    run = json.loads(Path(a.out).read_text())
    run["fingerprint"] = fingerprint(a, cache, mfp, model_id, key, time.perf_counter() - t0)
    run["results_canonical_sha256"] = canonical_results_sha(run["results"])
    if a.embedder == "fake":
        run["TEST_ONLY"] = "fake embedder; outputs are not results"
    Path(a.out).write_text(json.dumps(run, indent=1), encoding="utf-8")
    print(f"cache hits={cache.stats['hits']} misses={cache.stats['misses']} embed_s={cache.stats['embed_s']:.1f} key={key}")


if __name__ == "__main__":
    main()
