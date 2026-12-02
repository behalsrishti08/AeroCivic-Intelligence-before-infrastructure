#!/usr/bin/env python3
"""Tests for the embedding cache and fingerprinting. Synthetic/fake embedder: plumbing only, NOT results."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import embed_cache as EC, system_b_cached as SC
import numpy as np
T = []
def t(name, ok): T.append((name, bool(ok))); print(("PASS  " if ok else "FAIL  ") + name)

class Counting:
    name = "counting"
    def __init__(s): s.n = 0
    def _e(s, x):
        s.n += len(x); Z = np.array([[len(a), sum(map(ord, a)) % 97, 1.0] for a in x], dtype=np.float32)
        return Z / np.linalg.norm(Z, axis=1, keepdims=True)
    fit_encode_docs = encode_queries = _e

d = tempfile.mkdtemp()
inner = Counting(); c = EC.CachedEmbedder(inner, "m1", Path(d) / "a.sqlite")
x1 = c.fit_encode_docs(["alpha", "beta", "alpha"]); n1 = inner.n
x2 = c.fit_encode_docs(["alpha", "beta"])
t("second call served from cache (no inner calls)", inner.n == n1 and c.stats["hits"] >= 2)
t("cached vectors are identical to computed vectors", np.array_equal(x1[0], x2[0]) and np.array_equal(x1[1], x2[1]))
c2 = EC.CachedEmbedder(Counting(), "m1", Path(d) / "a.sqlite")
c2.fit_encode_docs(["alpha"]); t("cache persists across processes/instances", c2.stats["misses"] == 0)
c3 = EC.CachedEmbedder(inner2 := Counting(), "m2-different-model", Path(d) / "a.sqlite")
c3.fit_encode_docs(["alpha"]); t("different model_id never reuses another model's vectors", c3.stats["misses"] == 1 and inner2.n == 1)
c.encode_queries(["alpha"]); t("docs and queries are cached under separate roles", c.stats["misses"] >= 3)
t("empty input handled", c.fit_encode_docs([]).shape[0] == 0)

env = dict(os.environ)
r = subprocess.run([sys.executable, str(HERE / "system_b_cached.py"), "run", "x", "x", "x", d + "/o.json", "--embedder", "fake"], capture_output=True, text=True, env={k: v for k, v in env.items() if k != "AAM_TEST"})
t("fake embedder refused without AAM_TEST=1", r.returncode != 0 and not Path(d + "/o.json").exists())
res = ROOT / "results"
env["AAM_TEST"] = "1"
o1, o2 = d + "/r1.json", d + "/r2.json"
for o in (o1, o2):
    subprocess.run([sys.executable, str(HERE / "system_b_cached.py"), "run", str(res / "passages.jsonl"), str(res / "juris.json"), str(res / "annotations_run1.xlsx"), o, "--embedder", "fake", "--cache-dir", d + "/cc"], capture_output=True, text=True, env=env, check=True)
a, b = json.load(open(o1)), json.load(open(o2))
t("cold and warm runs give identical results (canonical hash)", a["results_canonical_sha256"] == b["results_canonical_sha256"])
t("warm run had zero cache misses", b["fingerprint"]["cache"]["misses"] == 0 and a["fingerprint"]["cache"]["misses"] > 0)
r = subprocess.run([sys.executable, str(HERE / "system_b_cached.py"), "run", str(res / "passages.jsonl"), str(res / "juris.json"), str(res / "annotations_run1.xlsx"), o1, "--embedder", "fake", "--cache-dir", d + "/cc"], capture_output=True, text=True, env=env)
t("refuses to overwrite an existing run file", r.returncode != 0 and "refusing to overwrite" in (r.stderr + r.stdout))
fp = a["fingerprint"]
t("fingerprint records code, input hashes, versions", all(k in fp for k in ("code_sha256", "passages_sha256", "juris_sha256", "annotations_sha256", "python", "model", "cache")))
t("fingerprint marks test run as FAKE and not as BGE", fp["model"]["name"].startswith("FAKE") and a.get("TEST_ONLY"))
fz = ROOT / "FROZEN_HASHES.txt"
ok = True
for line in fz.read_text().splitlines():
    h, p = line.split(None, 1)
    ok &= hashlib.sha256((ROOT / p.strip()).read_bytes()).hexdigest() == h
t("frozen A, B-v0.1 and result files byte-identical to FROZEN_HASHES.txt", ok)
print(f"{sum(o for _, o in T)}/{len(T)} passed (plumbing only; NOT results)"); sys.exit(0 if all(o for _, o in T) else 1)
