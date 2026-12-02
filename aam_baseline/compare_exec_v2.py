"""C-v0.1 vs C-v0.2 comparison report, execution-aware (Sprint D8E). Offline; reads stored runs only; makes no request and no accuracy claim.

Every selected question appears in the report with an explicit status and every count is shown with its denominator:
  answered | abstained | truncated | invalid_output | http_failed | unsent    (all in the denominator)
  not_selected | no_corpus                                                    (listed and counted, outside the denominator, with the reason)
A failure is never dropped from a denominator. For runs made by the archived D8C execution layer (no `exec` block) statuses are DERIVED from
llm_error text, review reasons and the trace; truncation is then INFERRED from completion tokens near the cap (per-question finish_reason was not
recorded by that layer) and is labelled as inferred.

Usage: python3 compare_exec_v2.py --c01 results/run_C.json --c02 RUN.json [--trace TRACE.jsonl] --out comparison.json [--md report.md]"""
import argparse, json, re, sys
from pathlib import Path

DONE = ("answered", "abstained")
DENOM = ("answered", "abstained", "truncated", "invalid_output", "http_failed", "unsent")
OUTSIDE = ("not_selected", "no_corpus")
SAFE_NOTE = "No gold labels exist. Nothing here measures accuracy, correctness or improvement. Statuses describe execution and structural validation only."


def derive_legacy(rec, trace_rec, cap):
    """Status for a result produced without an `exec` block. Returns (status, derived_detail)."""
    if not rec.get("hits"):
        return "no_corpus", "no retrieval hits recorded for this question"
    err = (rec.get("llm_error") or "")
    if err.startswith("not sent") or err.startswith("budget:"):
        return "unsent", err
    m = re.search(r"HTTP (\d{3})", err)
    if m or err.startswith("LLM call failed"):
        return "http_failed", err
    if err.startswith("invalid JSON"):
        u = (trace_rec or {}).get("usage") or {}
        ct = u.get("completion_tokens")
        if isinstance(ct, (int, float)) and cap and ct >= 0.95 * cap:
            return "truncated", f"INFERRED: last-attempt completion_tokens {int(ct)} >= 95% of the {cap}-token cap; per-question finish_reason was not recorded"
        return "invalid_output", "invalid JSON; truncation could not be inferred (no usage near the cap)"
    if rec.get("claims"):
        return "answered", ""
    if rec.get("model_abstained") or (rec.get("review_status") or {}).get("reasons") is not None:
        return "abstained", "model returned no claims"
    return "invalid_output", "no claims and no recorded error"


def load_trace(path):
    if not path: return {}
    return {t["id"]: t for t in (json.loads(l) for l in Path(path).read_text().splitlines() if l.strip())}


def build(c01, c02, trace=None, cap_hint=None):
    cap = cap_hint or ((c02.get("accounting") or {}).get("caps") or {}).get("max_output_tokens")
    legacy = "exec" not in c02
    v1 = {r["id"]: r for r in c01["results"]}
    rows = []
    for r in c02["results"]:
        if legacy:
            status, detail = derive_legacy(r, (trace or {}).get(r["id"]), cap)
        else:
            status, detail = r["exec"]["status"], r["exec"].get("reason") or ""
        rs = r.get("review_status") or {}
        cnt = rs.get("counts") or {}
        a = v1.get(r["id"], {})
        v1_valid = len(a.get("citations") or []) if a else None      # C-v0.1 stores only validated citations here; rejected ones are in rejected_citations
        rows.append(dict(id=r["id"], jurisdiction=r.get("jurisdiction"), question=r.get("question"), c02_status=status, c02_status_detail=detail,
                         c02_status_derived_from_legacy_fields=legacy, c02_review_status=rs.get("status"),
                         c02_claims=cnt.get("claims"), c02_valid_citations=cnt.get("citations_valid"), c02_flags=dict(high=cnt.get("flags_high"), review=cnt.get("flags_review"), note=cnt.get("flags_note")),
                         c02_review_reason_codes=[x.get("code") for x in rs.get("reasons", [])],
                         c01_label=a.get("label"), c01_valid_citations=v1_valid, c01_model_abstained=a.get("model_abstained")))
    counts = {s: sum(1 for x in rows if x["c02_status"] == s) for s in DENOM + OUTSIDE}
    denom = sum(counts[s] for s in DENOM)
    done = counts["answered"] + counts["abstained"]
    status_line = ("COMPLETE" if denom and done == denom else "INCOMPLETE") + f": {done} of {denom} selected questions have a finished C-v0.2 outcome " \
                  f"({counts['answered']} answered, {counts['abstained']} abstained); " + \
        ", ".join(f"{counts[s]} {s}" for s in ("truncated", "invalid_output", "http_failed", "unsent") if counts[s]) + \
        (f"; {counts['not_selected']} not selected, {counts['no_corpus']} without a captured corpus (outside the denominator)" if counts["not_selected"] or counts["no_corpus"] else "")
    return dict(report="C-v0.1 vs C-v0.2 execution-aware comparison (E-v2 view)", no_accuracy_claim=SAFE_NOTE, exec_version=c02.get("exec_version", "legacy (D8C execution layer, no run status recorded)"),
                run_status=c02.get("run_status", "not recorded by the D8C execution layer (it exited 0)"), statuses_derived_from_legacy_fields=legacy,
                incompleteness_banner=status_line, denominator=denom, denominator_definition="selected questions with a captured corpus; failures and unsent questions are INCLUDED",
                status_counts=counts, both_systems_have_an_answer=sum(1 for x in rows if x["c02_status"] in DONE and x["c01_label"] is not None),
                c01_questions_in_denominator=sum(1 for x in rows if x["c02_status"] in DENOM and x["c01_label"] is not None),
                accounting=c02.get("accounting"), per_question=rows)


def markdown(rep, title):
    L = [f"# {title}", "", f"**{rep['incompleteness_banner']}**", "", rep["no_accuracy_claim"], "",
         f"Run status: `{rep['run_status']}`. Exec version: {rep['exec_version']}. Denominator = {rep['denominator']} ({rep['denominator_definition']}).", "",
         "| Status | Count | Of denominator |", "|---|---|---|"]
    for s in DENOM + OUTSIDE:
        L.append(f"| {s} | {rep['status_counts'][s]} | {'yes' if s in DENOM else 'no (outside)'} |")
    L += ["", "| ID | C-v0.1 | C-v0.2 exec status | C-v0.2 claims / valid cites | C-v0.2 review status | Detail |", "|---|---|---|---|---|---|"]
    for x in rep["per_question"]:
        if x["c02_status"] in OUTSIDE: continue
        L.append(f"| {x['id']} | {x['c01_label']} ({x['c01_valid_citations']} valid cites) | **{x['c02_status']}** | {x['c02_claims']} / {x['c02_valid_citations']} | {x['c02_review_status']} | {x['c02_status_detail'][:140]} |")
    if rep["statuses_derived_from_legacy_fields"]:
        L += ["", "Statuses above were DERIVED from the D8C run's llm_error text, review reasons and trace because that execution layer recorded no per-question status. 'truncated' is inferred from completion tokens near the cap, not from a recorded finish_reason."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--c01", required=True); ap.add_argument("--c02", required=True); ap.add_argument("--trace"); ap.add_argument("--out", required=True); ap.add_argument("--md")
    ap.add_argument("--title", default="C-v0.1 vs C-v0.2: execution-aware comparison")
    a = ap.parse_args(argv)
    for p in (a.out, a.md):
        if p and Path(p).exists(): raise SystemExit(f"{p} already exists; refusing to overwrite. Nothing was written.")
    c01, c02 = json.load(open(a.c01)), json.load(open(a.c02))
    if c02.get("status") == "in_progress" or c02.get("status") == "aborted":
        raise SystemExit(f"{a.c02} is not a finished run (status {c02.get('status')}). Nothing was written.")
    rep = build(c01, c02, load_trace(a.trace))
    Path(a.out).write_text(json.dumps(rep, indent=1))
    if a.md: Path(a.md).write_text(markdown(rep, a.title))
    print(rep["incompleteness_banner"])


if __name__ == "__main__":
    main()
