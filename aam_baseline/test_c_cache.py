#!/usr/bin/env python3
"""Tests that System C reuses the persistent embedding cache (embed_cache.py / system_b_cached.py).
Fake embedder + scripted mock model on the real Palm Beach pages: plumbing only, NOT results. No network, no paid calls.
Run: python3 -I test_c_cache.py"""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; RES = ROOT / "results"
sys.path.insert(0, str(HERE))
os.environ["AAM_TEST"] = "1"
import system_a_keyword as A, system_b_hybrid as B, system_b_cached as SC, system_c_llm as C, embed_cache as EC
T = []
def t(name, ok, extra=""): T.append(bool(ok)); print(("PASS  " if ok else "FAIL  ") + name + (f"   {extra}" if (extra and not ok) else ""))

NOEV = json.dumps(dict(label="NoEvidence", summary="", citations=[], applicability=dict(applies_to="", conditions="", limits=""),
                       uncertainty=dict(level="high", reasons="mock"), abstain=False, abstain_reason=""))
def ns(out, cache_dir, embedder="fake", no_cache=False):
    return argparse.Namespace(passages=str(RES / "passages.jsonl"), juris=str(RES / "juris.json"), annotations=str(RES / "annotations_run1.xlsx"),
                              out=str(out), embedder=embedder, k=5, trace=None, log_prompts=False, cache_dir=str(cache_dir), no_cache=no_cache, model="mock")
def run_c(out, cache_dir, **kw):
    return C.cmd_run(ns(out, cache_dir, **kw), client=C.MockClient(lambda m: NOEV))
def pages(run): return [[(h["doc_id"], h["page"]) for h in r["hits"]] for r in run["results"]]

d = Path(tempfile.mkdtemp()); cd = d / "cache"
c1 = run_c(d / "c1.json", cd); c2 = run_c(d / "c2.json", cd)
t("C run records a fingerprint with cache stats", "fingerprint" in c1 and c1["fingerprint"]["cache"]["misses"] > 0)
t("second C run is served entirely from the cache (misses == 0, hits > 0)", c2["fingerprint"]["cache"]["misses"] == 0 and c2["fingerprint"]["cache"]["hits"] > 0, str(c2["fingerprint"]["cache"]))
t("cache does not change what C retrieves (cold == warm)", pages(c1) == pages(c2))
c3 = run_c(d / "c3.json", d / "none", no_cache=False)
t("C results with a fresh cache equal results with a populated cache", pages(c3) == pages(c2))

# B (system_b_cached) fills a cache; C must reuse it with zero misses (same model identity, same windows, same frozen queries)
cdB = d / "cacheB"
subprocess.run([sys.executable, str(HERE / "system_b_cached.py"), "run", str(RES / "passages.jsonl"), str(RES / "juris.json"), str(RES / "annotations_run1.xlsx"),
                str(d / "b.json"), "--embedder", "fake", "--cache-dir", str(cdB)], check=True, capture_output=True, text=True)
cB = run_c(d / "cB.json", cdB)
bj = json.load(open(d / "b.json"))
t("C reuses the cache that system_b_cached.py filled (misses == 0)", cB["fingerprint"]["cache"]["misses"] == 0 and cB["fingerprint"]["cache"]["hits"] > 0, str(cB["fingerprint"]["cache"]))
t("same cache key / model identity as B", cB["fingerprint"]["cache"]["key"] == bj["fingerprint"]["cache"]["key"])
t("C retrieval equals B retrieval on the same questions (same frozen queries)",
  [[h["page"] for h in r["hits"]] for r in cB["results"] if r["jurisdiction"] == "Palm Beach"] ==
  [[h["page"] for h in r["hits"]] for r in bj["results"] if r["jurisdiction"] == "Palm Beach"])

# doc / query separation survives through C
cache, mfp, mid, key = SC.build_embedder("fake", cdB)
q1 = B.QUERIES[1]
cache.fit_encode_docs([q1]); miss_as_doc = cache.stats["misses"]
cache.encode_queries([q1])
t("a string embedded as a query is not served as a document (roles separate)", miss_as_doc == 1 and cache.stats["misses"] == 1 and cache.stats["hits"] >= 1)

# model identity: a different identity gets a different cache file and shares nothing
other = EC.CachedEmbedder(SC.FakeEmbedder(), "other-model-identity", cdB / "emb_other.sqlite")
other.fit_encode_docs([q1])
t("a different model identity does not reuse vectors", other.stats["misses"] == 1 and other.stats["hits"] == 0)

# provenance: fingerprint contents and C spec unchanged
fp = c2["fingerprint"]
t("fingerprint hashes system_c_llm.py and the frozen A/B code", "system_c_llm.py" in fp["code_sha256"] and fp["code_sha256"]["system_a_keyword.py"].startswith("2723732e") and fp["code_sha256"]["system_b_hybrid.py"].startswith("fbb101c5"))
t("C-v0.1 prompt/schema hash unchanged (26ee306a69d6)", C.SPEC_VERSION == "C-v0.1" and C.prompt_hash() == "26ee306a69d6", C.prompt_hash())

# uncached paths are explicit, not silent
c4 = C.cmd_run(ns(d / "c4.json", cd), client=C.MockClient(lambda m: NOEV), embedder=SC.FakeEmbedder())
t("an injected embedder runs uncached and says so", isinstance(c4["retrieval"]["cache"], str) and c4["retrieval"]["cache"].startswith("not used") and "fingerprint" not in c4)
try:
    run_c(d / "c5.json", cd, no_cache=True); ok = False
except SystemExit as e:
    ok = "test-only" in str(e)
t("--no-cache with the test-only fake embedder is refused", ok)

# no silent fallback in the C CLI, with fastembed made unavailable regardless of the host
DRV = "import sys,runpy\nfor m in sys.argv[1].split(','): sys.modules[m]=None\nsys.path.insert(0,sys.argv[2]); s=sys.argv[3]; sys.argv=[s]+sys.argv[4:]\nrunpy.run_path(s,run_name='__main__')\n"
out = d / "cli.json"
env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
p = subprocess.run([sys.executable, "-I", "-c", DRV, "fastembed", str(HERE), str(HERE / "system_c_llm.py"), "run", str(RES / "passages.jsonl"), str(RES / "juris.json"),
                    str(RES / "annotations_run1.xlsx"), str(out), "--embedder", "fastembed", "--model", "m", "--cache-dir", str(d / "cc")], capture_output=True, text=True, env=env)
txt = p.stderr + p.stdout
t("C CLI with fastembed unavailable: exits, writes nothing, says LSA is NOT substituted, creates no cache",
  p.returncode != 0 and not out.exists() and "NOT substituted" in txt and "ModuleNotFoundError" in txt and not (d / "cc").exists(), txt[-300:])

# frozen files untouched
ok = all(hashlib.sha256((ROOT / rel.strip()).read_bytes()).hexdigest() == h for h, rel in (l.split(None, 1) for l in (ROOT / "FROZEN_HASHES.txt").read_text().splitlines()))
t("frozen A, B-v0.1 and result files byte-identical to FROZEN_HASHES.txt", ok)
print(f"{sum(T)}/{len(T)} passed (fake embedder, scripted mock model, no network; NOT results)")
sys.exit(0 if all(T) else 1)
