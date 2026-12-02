# AeroCivic experiment handoff — Rounds 1–5

These are the original available Python scripts and JSON results, preserved unchanged. Synthetic research prototypes, not validated engineering or regulatory findings. No credentials or production repository files included.

## Reproduction
Extract into an isolated folder. Preserve the supplied JSON as reference; run scripts in a separate working copy because scripts may overwrite results. Python 3 standard library only. Run in order:

```
python3 aerocivic_experiments.py > round1_reproduced.json
python3 aerocivic_round2.py
python3 aerocivic_round3.py
python3 aerocivic_round4.py
python3 aerocivic_round5.py
```
Round 4 imports Round 3; keep files together. Round 5 is self-contained. Round 3 refined boundary search was reported separately and is not included as a standalone artifact. Round 6 has not yet been executed.

## Instructions for Claude
Reproduce original artifacts before modifying them. Compare outputs with supplied JSON, audit counts, energy conservation, time discretization, queue interruptions, battery state and power limits, Pareto dominance and validation independence. Record discrepancies, do not silently fix originals. Treat reported results as hypotheses until reproduced. Then investigate Round 6: can causal adaptive charging and battery dispatch meet the same resilience targets with 4 MW grid and 2 MWh storage? Compare identical scenarios and seeds against FCFS; reserve new held-out scenarios, report failures and uncertainty. Integrate only validated deterministic tools into the existing shared scenario and evidence workflow. No paid calls, deployment, billing changes or production inference without explicit approval. Stage F remains NO-GO.
