#!/usr/bin/env python3
"""Show the paid-evaluation plan. Makes NO model call. Usage: python3 experimental/scripts/eval_gate.py [--stage A|B|C]"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experimental.lab import evalgate as G
ap = argparse.ArgumentParser(); ap.add_argument("--stage", choices=sorted(G.STAGES)); a = ap.parse_args()
for st in ([a.stage] if a.stage else sorted(G.STAGES)): print(json.dumps(G.dry_run(st)))
try: ap_ = G.load_approval(); print("approval file present:", {k: ap_[k] for k in ("stage", "max_usd", "date")})
except G.GateError as e: print("gate closed:", e)
