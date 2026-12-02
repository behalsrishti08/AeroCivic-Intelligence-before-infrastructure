"""Evidence frontier: which cited-but-uncaptured provisions the retrieved pages DEPEND on, grouped by authority tier and ranked by how many retrieved pages point at them.
Deterministic, from the frozen X-v1 cross-reference index (regex; completeness not claimed). It says what to read or capture next; it says nothing about what those provisions require."""
TIER = {"article": "local code (same jurisdiction)", "chapter": "local code (same jurisdiction)", "section": "local code (same jurisdiction)", "table": "local code (same jurisdiction)",
        "statute": "Florida statute (state)", "cfr": "federal regulation"}
UNRES = ("not_captured", "external_not_captured")
def _rows(refs):
    d = {}
    for r in refs:
        if r["availability"] not in UNRES: continue
        k = (r["target"], r["kind"]); e = d.setdefault(k, dict(target=r["target"], tier=TIER.get(r["kind"], "other"), availability=r["availability"], pages=set(), mentions=0)); e["pages"].add((r["doc_id"], r["page"])); e["mentions"] += 1
    out = [dict(target=e["target"], tier=e["tier"], availability=e["availability"], depends_pages=len(e["pages"]), mentions=e["mentions"], pages=sorted(e["pages"])[:6]) for e in d.values()]
    out.sort(key=lambda x: (-x["depends_pages"], -x["mentions"], x["target"])); return out
def for_pages(xidx, pages, top=8):
    keys = set(map(tuple, pages)); refs = [r for r in xidx["refs"] if (r["doc_id"], r["page"]) in keys]; rows = _rows(refs)
    tiers = {}
    for r in rows: tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
    return dict(kind="evidence_frontier", pages_considered=len(keys), unresolved_targets=len(rows), by_tier=tiers, read_next=rows[:top], completeness="not claimed (X-v1 regex index)",
                meaning="Provisions these pages point to that are not in the captured corpus. It is a reading list, not a finding about what they require.")
def corpus(xidx, top=15):
    rows = _rows(xidx["refs"]); tiers = {}
    for r in rows: tiers[r["tier"]] = tiers.get(r["tier"], 0) + 1
    return dict(kind="corpus_capture_priority", unresolved_targets=len(rows), by_tier=tiers, capture_next=rows[:top], completeness="not claimed (X-v1 regex index)",
                meaning="Targets cited from captured pages but not captured, ranked by how many captured pages cite them. Capturing the top items closes the most dangling references.")
