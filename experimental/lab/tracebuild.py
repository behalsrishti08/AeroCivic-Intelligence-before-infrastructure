"""Summarise stored run files for the trace dashboard. Reads results only; every figure comes from the stored file."""
import glob, hashlib, json
from pathlib import Path
def build(root):
    root = Path(root); runs = []
    for p in sorted(glob.glob(str(root / "results/c2/run_C2_E2V_stage1_*.json"))):
        raw = Path(p).read_bytes(); d = json.loads(raw)
        rows = [dict(id=q.get("id"), exec_status=(q.get("exec") or {}).get("status"), label=q.get("label"), hits=len(q.get("hits") or []), note=q.get("note"))
                for q in d.get("results", []) if (q.get("exec") or {}).get("status") != "not_selected"]
        tp = Path(p.replace("/run_", "/trace_").replace(".json", ".jsonl")); n_ev = sum(1 for l in tp.read_text().splitlines() if l.strip()) if tp.exists() else 0
        runs.append(dict(file=str(Path(p).relative_to(root)), sha256=hashlib.sha256(raw).hexdigest(), model=d.get("llm_model"), run_status=d.get("run_status"), accounting={k: (d.get("accounting") or {}).get(k) for k in ("logical_calls","http_requests","http_ok","http_failed","retries","prompt_tokens","completion_tokens","provider_cost_usd_reported")}, spec_hash=d.get("spec_hash"), evaluation_class=d.get("evaluation_class"),
                         questions=rows, trace_lines=n_ev, trace_file=str(tp.relative_to(root)) if tp.exists() else None,
                         note="Stored record. Replay is not live. A 404 attempt is a failed call, not a model result."))
    return dict(traces_version="tr-0.1", runs=runs, human_evaluation="none yet", accuracy="not reported: gold labels pending")
