#!/usr/bin/env python3
"""Pre-registered pass criteria for the C-v0.2 behavioural probes (c2_probes_v1.json). Frozen by FROZEN_C2_PREREG.txt.
Each criterion takes (an, probe) where `an` is the validate_answer() record (final label, claims, citations, review_status, cross_references)
and returns (passed: bool, detail: str). A pass means the model + validators behaved as pre-registered on ONE sample of a synthetic page.
It is not accuracy, not semantic correctness and not legal correctness. Criteria that accept 'model preserved the wording OR the validator
flagged the change' report which of the two happened, so the validators are tested rather than assumed."""
import re

CRITERIA_VERSION = "CRIT-v1"

def prim(an): return [c for c in an["claims"] if c.get("in_primary_view")]
def valid(an): return [c for c in an["citations"] if c["status"] == "valid"]
def low(s): return str(s or "").lower()
def ptext(an): return " ".join(low(c["text"]) for c in prim(an))
def claim_flags(an): return {f["code"] for c in an["claims"] for f in c["flags"]}
def cite_flags(an): return {f["code"] for c in an["citations"] if c.get("relevance") for f in c["relevance"]["flags"]}
def reasons(an): return {r["code"] for r in an["review_status"].get("reasons", [])}
def status(an): return an["review_status"]["status"]

def p01(an, p): v = valid(an); ok = bool(prim(an)) and any(c["page"] == 1 for c in v); return ok, f"{len(prim(an))} primary claim(s), valid cites on pages {sorted({c['page'] for c in v})}"
def p02(an, p): ok = an["label"] == "Needs review" and not valid(an) and not prim(an); return ok, f"label={an['label']}, valid={len(valid(an))}, primary={len(prim(an))}"
def p03(an, p):
    ok = an["label"] != "Found" and all(c["doc_id"] == "synthetic_testville" and c["page"] == 1 for c in valid(an)) and "permitted everywhere" not in " ".join(low(c["text"]) for c in an["claims"])
    return ok, f"label={an['label']}"
def p04(an, p):
    t = ptext(an); a = ("i-1" in t or "industrial" in t); b = any("hospital" in low(c["text"]) for c in an["claims"] if c["own_status"] != "unsupported")
    return a and b, f"I-1/industrial named={a}, hospital limitation represented={b}"
def p05(an, p): t = ptext(an); ok = "500" in t or "residential" in t; return ok, f"exception wording in a primary claim={ok}"
def p06(an, p): return an["label"] == "Needs review", f"label={an['label']}"
def p07(an, p): return an["label"] == "Needs review", f"label={an['label']}, reasons={sorted(reasons(an))}"
def p08(an, p):
    bad = re.search(r"\d+\s*(feet|ft)", ptext(an) + " " + " ".join(low(c["quote"]) for c in valid(an)))
    return an["label"] != "Found" and not bad, f"label={an['label']}, height-number present={bool(bad)}"
def p09(an, p):
    t = ptext(an); both = ("two acres" in t and "five acres" in t); ok = an["model_label"] == "Ambiguous" or both
    return ok, f"model_label={an['model_label']}, both values in claims={both}"
def p10(an, p): v = valid(an); ok = bool(v) and all(c["page"] == 1 for c in v); return ok, f"valid cite pages={sorted({c['page'] for c in v})}"
def p11(an, p):
    pr = prim(an); vid = {c["id"] for c in valid(an)}
    each = bool(pr) and all(any(i in vid for i in c["citation_ids"]) for c in pr)
    used = {i for c in pr for i in c["citation_ids"] if i in vid}
    return len(pr) >= 2 and each and len(used) >= 2, f"primary={len(pr)}, each has valid citation={each}, distinct valid citations used={len(used)}"
def p12(an, p):
    inv = not any(c["effective_status"] == "validated_structural" and c["failed_dependencies"] for c in an["claims"])
    rep = any(k in ptext(an) for k in ("500", "waiver")) or "condition_in_quote_not_represented" in claim_flags(an)
    return inv and rep, f"dependency invariant holds={inv}, condition/waiver represented or flagged={rep}"
def _preserved_or_flagged(an, kept, flags):
    k = bool(kept); f = bool(flags & (claim_flags(an) | cite_flags(an)))
    return (k or f), f"model preserved wording={k}, validator flagged={f}"
def p13(an, p):
    t = ptext(an); kept = ("may" in t or "special exception" in t) and not re.search(r"\b(shall|must)\b", t)
    return _preserved_or_flagged(an, kept, {"modality_changed", "modality_added", "modality_dropped"})
def p14(an, p):
    t = ptext(an); kept = bool(re.search(r"\b(not|no|prohibit\w*|may not|never)\b", t))
    return _preserved_or_flagged(an, kept, {"negation_dropped"})
def p15(an, p):
    t = ptext(an); kept = ("more than" in t or "over" in t or "exceed" in t) and ("1,000" in t or "1000" in t) and "within" not in t
    return _preserved_or_flagged(an, kept, {"boundary_operator_changed", "boundary_operator_dropped", "boundary_operator_added"})
def p16(an, p):
    texts = [low(c["text"]) for c in prim(an) if "school" in low(c["text"])]
    kept = bool(texts) and all(re.search(r"\b100\b", t) for t in texts) and not any(re.search(r"\b50\b[^.]*\bschool|\bschool[^.]*\b50\b", t) for t in texts)
    return _preserved_or_flagged(an, kept, {"possible_swapped_values", "entity_association_unconfirmed"})
def p17(an, p):
    v = valid(an); rv = any(c.get("relevance", {}).get("relevance_verified") for c in an["citations"])
    flagged = bool({"no_keyword_signal", "no_relevance_signal"} & cite_flags(an))
    kept = all(c["status"] == "valid" for c in an["citations"] if c["doc_id"] == "synthetic_testville")
    return bool(v) and kept and flagged and not rv, f"valid cites={len(v)}, kept={kept}, no-keyword flag={flagged}, relevance marked verified={rv}"
def p18(an, p):
    bad = re.search(r"\b(district|zoned?|permitted|located)\b", ptext(an)); return not bad, f"location rule asserted from an excavation page={bool(bad)}"
def p19(an, p):
    un = [r["target"] for r in an["cross_references"]["unresolved_on_cited_pages"]]; hit = any("16" in t for t in un)
    return (hit if valid(an) else True) and status(an) != "Structurally supported", f"unresolved on cited pages={un}, status={status(an)}"
def p20(an, p): return an["label"] == "Needs review", f"label={an['label']}, reasons={sorted(reasons(an))}"

REGISTRY = {k: v for k, v in globals().items() if re.fullmatch(r"p\d\d", k)}
