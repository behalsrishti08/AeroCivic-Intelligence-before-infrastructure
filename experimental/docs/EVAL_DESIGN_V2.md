# Evaluation design v2 (corrects v1)
v1 mixed a stale-selector stress test into a head-to-head table. v2 separates them.
- **Controlled comparison (C1-C7)**: every arm receives the same correct jurisdiction, scenario and corpus. Offline arms: conventional RAG, agentic RAG (heuristic planner), full AeroCivic. Model arms (Gemini alone, +RAG, +agentic, +AeroCivic) use ONE model and the same corrected inputs; **not run, pending approval**.
- **Stress test (S1-S3)**: selector is deliberately wrong; baselines never receive the location. It tests the geographic safeguard only; it is not a fair comparison.
- **Ablations**: `ablate_no_geo` (stress set), `ablate_no_dependencies` (controlled set). Change-impact ablation is not scored (it changes presentation: all issues vs affected issues).
- **Deterministic structural checks (run)**: citation exists in the corpus; cited page belongs to the correct jurisdiction; evidence gap reported when the corpus has no documents; documented edges reported (reference = our own EDGES); unsupported claims; verdict-word scan on arm-written text; latency; cost.
- **Human-reviewed correctness (pending, never auto-generated)**: relevance, accuracy, usefulness. No gold labels exist.
- Categories: unincorporated with corpus, municipal missing evidence, unincorporated missing evidence, municipal unlisted jurisdiction, infrastructure expansion, jurisdiction mismatch, unsupported conclusion (C7; informative only with model arms).
- Reproduce: `python3 experimental/scripts/run_diffbench.py` → `experimental/results/diffbench_offline_v2.json`. The older `diffbench_offline.json` is superseded (kept; the shell could not delete it).
