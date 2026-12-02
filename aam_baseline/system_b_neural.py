#!/usr/bin/env python3
"""System B-v0.2-bge-small: the SAME B retrieval (frozen queries, constants, label rule) with a neural embedder.

Kept as a separate, separately versioned experiment. B-v0.1 (LSA) outputs and code are not modified.
The embedder must be named explicitly; if it cannot load, this stops with an error. There is no fallback to LSA.
Usage: python3 system_b_neural.py run PASSAGES JURIS ANNOTATIONS RUN_B2.json --embedder fastembed|st [--k 5] [--queries original|paraphrase]
UNTESTED in the build sandbox (no network, no model weights, no fastembed). Run smoke_test_fastembed.py first.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_b_hybrid as B

B.SPEC_VERSION = "B-v0.2-bge-small"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run")
    for n in ("passages", "juris", "annotations", "out"):
        s.add_argument(n)
    s.add_argument("--embedder", required=True, choices=["fastembed", "st"])
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--queries", default="original", choices=["original", "paraphrase"])
    a = ap.parse_args()
    try:
        emb = B.make_embedder(a.embedder)
    except Exception as e:  # ImportError, model download failure, etc.
        raise SystemExit(f"Cannot load embedder '{a.embedder}' ({type(e).__name__}: {str(e)[:200]}). "
                         "Nothing was run and no output was written. LSA is NOT substituted; use system_b_hybrid.py --embedder lsa explicitly if you want that experiment.")
    B.cmd_run(a, embedder=emb)


if __name__ == "__main__":
    main()
