#!/usr/bin/env bash
# Everything that is ready but waits on the project owner. Default = DRY RUN (calls nothing).
#   bash experimental/scripts/when_approved.sh                # dry run: shows reuse-review and approval status
#   bash experimental/scripts/when_approved.sh --ingest       # public downloads only (no cost); skips any source whose reuse terms you have not reviewed
#   bash experimental/scripts/when_approved.sh --stage-s      # Stage S only (<=4 Vertex calls, <= $0.05; Guard enforces both)
#   bash experimental/scripts/when_approved.sh --run          # --ingest then --stage-s
# Reuse gate: a source whose register entry says "not verified" is ingested only if its id is in experimental/data/official/REUSE_REVIEWED.json (a JSON list YOU write after reading the publisher's terms).
# Stage S gate: experimental/APPROVAL.json written by YOU, VERTEX_PROJECT, VERTEX_ACCESS_TOKEN. This script never writes either file.
set -u
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}; IDS="faa-eb105a faa-ac-150-5390-4 faa-7460 fl-332-15 fl-330-30 fdot-aam fdot-site-approval"
REV=experimental/data/official/REUSE_REVIEWED.json
reviewed() { [ -f "$REV" ] && $PY -c "import json,sys;sys.exit(0 if '$1' in json.load(open('$REV')) else 1)" 2>/dev/null; }
ingest() { for i in $IDS; do if reviewed "$i"; then echo "== ingest $i"; $PY experimental/scripts/fetch_official.py --only "$i" || echo "   (failed: recorded as a gap, continuing)"; else echo "== SKIP $i (reuse terms not in REUSE_REVIEWED.json)"; fi; done
  $PY experimental/scripts/build_all.py >/dev/null 2>&1 || true; $PY experimental/scripts/verify_ingest.py; }
stage_s() { if [ -f experimental/APPROVAL.json ] && [ -n "${VERTEX_PROJECT:-}" ] && [ -n "${VERTEX_ACCESS_TOKEN:-}" ]; then $PY experimental/scripts/live_smoke.py --run; else echo "Stage S skipped: APPROVAL.json / VERTEX_PROJECT / VERTEX_ACCESS_TOKEN not all present."; fi; }
case "${1:-}" in
  --ingest) ingest ;; --stage-s) stage_s ;; --run) ingest; stage_s ;;
  *) echo "DRY RUN. Sources and reuse-review status:"; for i in $IDS; do echo "  $i  reuse reviewed: $(reviewed "$i" && echo yes || echo NO)"; done
     echo "Stage S: APPROVAL.json $( [ -f experimental/APPROVAL.json ] && echo present || echo MISSING ); VERTEX_PROJECT ${VERTEX_PROJECT:-unset}; token $( [ -n "${VERTEX_ACCESS_TOKEN:-}" ] && echo set || echo unset )"
     $PY experimental/scripts/live_smoke.py 2>&1 | tail -8 ;;
esac
