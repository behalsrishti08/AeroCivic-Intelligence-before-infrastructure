#!/usr/bin/env bash
# One-shot runner for the Mac Terminal. Run from the repo root:  bash run_on_mac.sh
# - never writes your key to disk; it is read silently into this process only
# - never substitutes a model: any failure stops the script
# - writes only NEW files (run_B2_*, run_C*, smoke_*, review.html); frozen files are untouched
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q fastembed numpy scikit-learn openpyxl pdfplumber pypdf

echo "== 0. frozen hashes =="
shasum -a 256 -c FROZEN_HASHES.txt || { echo "HASH MISMATCH - stop"; exit 1; }

echo "== 1. smoke test BGE-small (FastEmbed) =="
python3 aam_baseline/smoke_test_fastembed.py --out results/smoke_fastembed.json
echo "== 2. B-v0.2 neural =="
R=results; A=$R/annotations_run1.xlsx
python3 aam_baseline/system_b_neural.py run $R/passages.jsonl $R/juris.json $A $R/run_B2_bge.json --embedder fastembed
python3 aam_baseline/system_b_neural.py run $R/passages.jsonl $R/juris.json $A $R/run_B2_bge_paraphrase.json --embedder fastembed --queries paraphrase

echo "== 3. tests =="
python3 -I aam_baseline/system_a_keyword.py selftest
python3 -I aam_baseline/test_system_b.py
python3 -I aam_baseline/test_system_c.py

echo "== 4. System C =="
if [ -z "${OPENROUTER_API_KEY:-}" ]; then read -r -s -p "OpenRouter key (hidden, not saved): " OPENROUTER_API_KEY; echo; export OPENROUTER_API_KEY; fi
read -r -p "OpenRouter model id (you choose; no default): " MODEL
python3 aam_baseline/system_c_llm.py run $R/passages.jsonl $R/juris.json $A $R/run_C.json --embedder fastembed --model "$MODEL" --trace $R/trace_C.jsonl
unset OPENROUTER_API_KEY
grep -c "sk-or" $R/run_C.json $R/trace_C.jsonl || true   # expect 0 matches: key must not appear in outputs

echo "== 5. review UI =="
python3 aam_baseline/build_review_ui.py $R docs/review.html --annotations $A
open docs/review.html
echo "Done. Send me results/smoke_fastembed.json, run_B2_bge.json, run_C.json (no key is inside)."
