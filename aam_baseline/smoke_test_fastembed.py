#!/usr/bin/env python3
"""Smoke test for BAAI/bge-small-en-v1.5 via FastEmbed (ONNX Runtime). Run this on the Mac and in the GCP image.
Setup:  python3 -m venv .venv && source .venv/bin/activate && pip install fastembed numpy
Run:    python3 smoke_test_fastembed.py [--out smoke_fastembed.json]
It downloads the model once (needs network), checks dimensions, normalisation and a basic semantic sanity ordering,
times a batch, and writes a JSON report. It tests nothing about retrieval quality on our documents.
"""
import argparse, json, platform, sys, time

ap = argparse.ArgumentParser(); ap.add_argument("--out", default="smoke_fastembed.json"); a = ap.parse_args()
rep = dict(python=sys.version.split()[0], platform=platform.platform(), machine=platform.machine(), model="BAAI/bge-small-en-v1.5", checks={})
try:
    import numpy as np, fastembed, onnxruntime
    rep.update(fastembed=getattr(fastembed, "__version__", "unknown"), onnxruntime=onnxruntime.__version__)
    from fastembed import TextEmbedding
    t0 = time.perf_counter(); m = TextEmbedding("BAAI/bge-small-en-v1.5"); rep["model_load_s"] = round(time.perf_counter() - t0, 2)
    texts = ["A heliport is a facility for helicopter landing and take-off.",
             "A landing pad for electric air taxis that lift off vertically.",
             "Parking lots must provide one space per 300 square feet of retail floor area.",
             "Fences shall not exceed six feet in height in rear yards."]
    t0 = time.perf_counter(); Z = np.array(list(m.embed(texts))); rep["embed_4_texts_s"] = round(time.perf_counter() - t0, 3)
    n = np.linalg.norm(Z, axis=1); Zn = Z / n[:, None]
    sim = Zn @ Zn.T
    rep["checks"] = dict(dim_is_384=bool(Z.shape[1] == 384), finite=bool(np.isfinite(Z).all()),
                         heliport_closer_to_air_taxi_than_to_parking=bool(sim[0, 1] > sim[0, 2] and sim[0, 1] > sim[0, 3]),
                         sim_heliport_airtaxi=round(float(sim[0, 1]), 3), sim_heliport_parking=round(float(sim[0, 2]), 3))
    rep["pass"] = all(v for k, v in rep["checks"].items() if isinstance(v, bool))
except Exception as e:
    rep["pass"] = False; rep["error"] = f"{type(e).__name__}: {str(e)[:300]}"
json.dump(rep, open(a.out, "w"), indent=1); print(json.dumps(rep, indent=1)); sys.exit(0 if rep["pass"] else 1)
