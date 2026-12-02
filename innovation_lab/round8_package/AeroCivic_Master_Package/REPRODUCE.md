# Reproducibility and integrity
Original files in experiments/ are unchanged. Python 3, NumPy and SciPy needed (standard library for most early rounds). No paid inference calls in experiment scripts. Use isolated working copy because scripts overwrite matching JSON results. Some earlier scripts execute on import; inspect before importing. Full reruns may take substantial CPU time. Record Python/NumPy/SciPy versions, platform, elapsed time, seeds, stdout and output hashes. Exact floating-point JSON may differ by environment; compare semantic metrics and document tolerance rather than silently replacing reference.

```bash
cd AeroCivic_Master_Package
shasum -a 256 -c SHA256SUMS.txt
cp -R experiments /tmp/aerocivic-repro
cd /tmp/aerocivic-repro
python -m venv .venv
source .venv/bin/activate
python -m pip install numpy scipy
python aerocivic_round8g.py
```
Run earlier rounds in numerical order as needed; 4 imports 3, 8C imports 8B, 8G imports 8F. Keep original JSON separate from regenerated output. No full rerun was performed during packaging. AST parsing and JSON parsing succeeded for all included files. Rounds 6–7 are missing; obtain from Claude repo and record hashes. Do not treat prior screenshots or conversation reports as independent acceptance evidence.
