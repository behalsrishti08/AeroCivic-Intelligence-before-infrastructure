#!/usr/bin/env python3
"""Persistent embedding cache (sqlite, stdlib) as a wrapper around any B embedder. Does not modify frozen code.
Key = sha256(model_id | role | text). model_id must change whenever the model weights/code change, so a stale
vector can never be returned for a different model. A cache miss calls the real embedder; there is no fallback model.
Cached vectors are the exact float32 vectors the inner embedder returned (already L2-normalised)."""
import hashlib, sqlite3, threading, time
from pathlib import Path


class CachedEmbedder:
    def __init__(self, inner, model_id, cache_path):
        import numpy as np
        self.np, self.inner, self.model_id = np, inner, model_id
        self.name = inner.name                      # identical name -> identical run labelling
        Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(cache_path), check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS emb (k TEXT PRIMARY KEY, dim INTEGER, v BLOB, created REAL)")
        self.stats = dict(hits=0, misses=0, embed_s=0.0)

    def _key(self, role, text):
        return hashlib.sha256(f"{self.model_id}\x00{role}\x00{text}".encode("utf-8")).hexdigest()

    def _run(self, role, texts, fn):
        with self.lock:
            return self._run_locked(role, texts, fn)

    def _run_locked(self, role, texts, fn):
        np = self.np
        keys = [self._key(role, t) for t in texts]
        have = {}
        for i in range(0, len(keys), 500):           # sqlite variable limit safe
            chunk = keys[i:i + 500]
            q = ",".join("?" * len(chunk))
            for k, dim, v in self.db.execute(f"SELECT k,dim,v FROM emb WHERE k IN ({q})", chunk):
                have[k] = np.frombuffer(v, dtype=np.float32).reshape(dim)
        miss_idx = [i for i, k in enumerate(keys) if k not in have]
        self.stats["hits"] += len(texts) - len(miss_idx)
        self.stats["misses"] += len(miss_idx)
        if miss_idx:
            t0 = time.perf_counter()
            Z = np.asarray(fn([texts[i] for i in miss_idx]), dtype=np.float32)
            self.stats["embed_s"] += time.perf_counter() - t0
            rows = [(keys[i], int(Z.shape[1]), Z[j].tobytes(), time.time()) for j, i in enumerate(miss_idx)]
            self.db.executemany("INSERT OR REPLACE INTO emb VALUES (?,?,?,?)", rows)
            self.db.commit()
            for j, i in enumerate(miss_idx):
                have[keys[i]] = Z[j]
        return np.stack([have[k] for k in keys]) if keys else np.zeros((0, 0), dtype=np.float32)

    def fit_encode_docs(self, texts):
        return self._run("d", texts, self.inner.fit_encode_docs)

    def encode_queries(self, texts):
        return self._run("q", texts, self.inner.encode_queries)


def model_fingerprint():
    """Identify the actual FastEmbed/BGE weights on disk (sha256 of the .onnx file) plus library versions."""
    import importlib.metadata as md, os, tempfile
    info = {}
    for pkg in ("fastembed", "onnxruntime", "numpy"):
        try:
            info[pkg] = md.version(pkg)
        except Exception:
            info[pkg] = None
    roots = [os.environ.get("FASTEMBED_CACHE_PATH"), str(Path(tempfile.gettempdir()) / "fastembed_cache"),
             str(Path.home() / ".cache" / "fastembed")]
    for r in [x for x in roots if x and Path(x).exists()]:
        for p in Path(r).rglob("*.onnx"):
            if "bge-small-en-v1.5" in str(p):
                h = hashlib.sha256()
                with open(p, "rb") as f:
                    for blk in iter(lambda: f.read(1 << 20), b""):
                        h.update(blk)
                info["model_file"] = p.name
                info["model_file_sha256"] = h.hexdigest()
                info["model_file_bytes"] = p.stat().st_size
                return info
    info["model_file_sha256"] = None
    return info
