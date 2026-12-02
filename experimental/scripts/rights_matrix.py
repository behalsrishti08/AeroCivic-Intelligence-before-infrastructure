"""Regenerates docs/DOCUMENT_RIGHTS_MATRIX.md from experimental/lab/rights.json (the single source of truth the server enforces)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; R = json.loads((ROOT / "experimental/lab/rights.json").read_text())
L = ["# Document rights matrix (573-page corpus)", "", f"Version {R['version']}, compiled {R['reviewed_on']}. {R['reviewer_note']}", "", f"**Enforced policy:** {R['policy']['rule']}", "", f"**Model processing:** {R['policy']['model_processing']}", "",
     "Enforcement points: `Lab.page` (excerpt window + official link), an egress filter on every JSON response of the lab server (`lab/rights.py`), and `experimental/tests/test_rights.py` (independent leak scan of responses and served data files). The FAA-7460 ingestion skip is unchanged: " + R["not_in_corpus"]["faa-7460"], "",
     "| Document | Publisher | Version | Pages | Source URL | License / terms found | Ingestion | Public redistribution | Public excerpt cap | Attribution | Status | Verification evidence |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for d, m in R["documents"].items():
    L.append("| " + " | ".join([f"`{d}`: {m['title']}", m["publisher"], m["version"], str(m["pages"]), m["source_url"] or "NOT RECORDED (owner to supply)", m["license"], m["ingestion_rights"], m["public_redistribution"], f"{m['permitted_public_excerpt_chars']} chars", m["attribution"], m["status"], "<br>".join(m["evidence"])]).replace("\n", " ") + " |")
L += ["", "## Owner actions", "", "1. Supply the missing source URLs (NASA paper, FDOT guidebook PDF) and confirm the origin of the Lakeland chapter 14 file.", "2. For each document, decide whether to raise the excerpt cap (edit `permitted_public_excerpt_chars` in `experimental/lab/rights.json`) after confirming terms in writing or by an explicit public-domain statement. Do not raise it on the basis that a document is publicly accessible.", "3. Record decisions in `experimental/docs/REUSE_REVIEW_TABLE.md`; this matrix does not replace your decision.", ""]
(ROOT / "docs/DOCUMENT_RIGHTS_MATRIX.md").write_text("\n".join(L)); print("written", len(L), "lines")
