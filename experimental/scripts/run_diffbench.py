import sys, json, pathlib
R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "experimental"), str(R), str(R / "aam_baseline"), str(R / "aerocivic")]
import lab_server as L
from lab import diffbench as D
rep = D.run_all(L.Lab()); out = R / "experimental" / "results" / "diffbench_offline_v2.json"; out.parent.mkdir(exist_ok=True); out.write_text(json.dumps(rep, indent=1, default=str))
for part in ("controlled", "stress"):
    print(f"== {part.upper()}: {rep[part]['rule']}"); print(f"{'task':4}{'arm':24}{'cit':>4}{'wrongJ':>7}{'gapOK':>6}{'edges':>6}{'confl':>6}{'unsup':>6}{'verdict':>8}{'ms':>8}")
    for r in rep[part]["rows"]: print(f"{r['task']:4}{r['arm']:24}{r['citations']:>4}{r['wrong_jurisdiction_pages']:>7}{str(r['evidence_gap_correct']):>6}{r['documented_edges_reported']:>4}/{r['documented_edges_reference']}{r.get('conflicts_reported', '-'):>6}{r['unsupported_claims']:>6}{str(r['emits_verdict_words']):>8}{r['latency_ms']:>8}" + (" ERR:" + r["tool_error"] if r.get("tool_error") else ""))
print("model arms:", rep["model_arms"]["gemini_alone"])
