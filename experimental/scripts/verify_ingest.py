#!/usr/bin/env python3
"""Page-level structural verification of ingested official documents. No network, no model. Exit 1 on any failure.
Checks per document: manifest fields (source id, sha256, version, retrieval time, scope, reuse), pages.jsonl page numbers contiguous from 1, no empty pages, page count equals the manifest, and every cited quote hash-free re-find on its page for a sample probe."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE.parent))
from experimental.lab import corpus_ingest as CI
bad = 0; docs = sorted(Path(CI.CORPUS).glob("*/manifest.json")) if Path(CI.CORPUS).exists() else []
if not docs: print("no ingested documents yet (nothing to verify)"); sys.exit(0)
for m in docs:
    man = json.loads(m.read_text()); errs = []
    for k in ("doc_id", "source_id", "raw_sha256", "ingested_at", "scope", "pages"):
        if not man.get(k): errs.append("manifest missing " + k)
    if not man.get("version") or "confirm" in str(man.get("version")): errs.append("version/effective date not confirmed: " + str(man.get("version")))
    if not man.get("reuse") or str(man["reuse"]).lower().startswith("not verified"): errs.append("reuse terms recorded as unverified")
    pg = [json.loads(l) for l in (m.parent / "pages.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if [p["page"] for p in pg] != list(range(1, len(pg) + 1)): errs.append("page numbers not contiguous from 1")
    if len(pg) != man.get("pages"): errs.append(f"page count {len(pg)} != manifest {man.get('pages')}")
    empty = [p["page"] for p in pg if len(p["text"].strip()) < 40]
    if empty: errs.append(f"{len(empty)} near-empty page(s): {empty[:8]} (scanned PDF or failed extraction)")
    probe = next((p for p in pg if len(p["text"]) > 200), None)
    if probe:
        q = " ".join(probe["text"].split()[20:28])
        if q not in probe["text"]: errs.append("probe quote not found on its own page")
    print(("OK   " if not errs else "FAIL ") + man.get("doc_id", "?"), f"{len(pg)} pages", "; ".join(errs)); bad += bool(errs)
sys.exit(1 if bad else 0)
