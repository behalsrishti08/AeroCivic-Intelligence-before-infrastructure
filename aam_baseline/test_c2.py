#!/usr/bin/env python3
"""C-v0.2 offline regression tests. ALL TEXT AND MODEL OUTPUTS ARE SYNTHETIC FIXTURES (never results). No network, no paid call, no key.
Run from the repo root: python3 -I aam_baseline/test_c2.py"""
import hashlib, json, os, subprocess, sys, tempfile, traceback, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "aam_baseline"))
import system_c_llm as C
import system_c2_llm as C2
import c2_checks as K
import xref_index as X
import quote_match as Q

R = ROOT / "results"
ANN_SHA = "99ab92b4df3bb523d2c45b635cb25d1279440a3b8e483e9387e7b1b887e4ff6a"   # annotation workbook as it was when D8B started (never modified by this sprint)
TESTS = []


def t(f):
    TESTS.append(f); return f


PAGE = """ARTICLE 4  USE REGULATIONS
B. General Standards for Aviation-Related Uses
   1. Setbacks
      a. No structure or navigation aid shall be located within 50 feet of any property line.
      b. There shall be a 100-foot setback between the edge of the landing area and the property line.
   2. Heliport Accessory Uses
      A Heliport may be allowed on parcels containing a minimum of ten acres, Accessory to a Hospital may be Permitted by Right.
      A Heliport shall be Permitted by Right if located more than 1,000 feet from a parcel of land with a residential use.
      Accessory to a Public Park, subject to Class A Conditional Use approval if located within 1,000 feet from a parcel with a residential use.
      The helipad shall not be commercial. A helipad for emergency purposes is exempt, except where Section 9.Z applies.
      See Art. 16, Table 4.A.9.A and F.S. § 125.022(4). Vertical take-off sites use condi-
      tional approval.
"""
AIRTAXI = "Landing structures for electric air taxis that lift off vertically shall be located on a roof deck approved by the zoning official."
EXCAV = "Excavation near a former heliport site requires a water quality review before any soil is removed from the parcel."
TABLE = "Use Matrix  " + " ".join("P - A B D" for _ in range(40))
D = "doc1"
TERMS = ["heliport", "helipad", "vertiport", "vertical take-off", "landing area"]
QUESTION = "Where may a heliport be located and under what conditions?"
PAGES = {(D, 1): dict(doc_id=D, page=1, text=PAGE), (D, 2): dict(doc_id=D, page=2, text=AIRTAXI), (D, 3): dict(doc_id=D, page=3, text=EXCAV), (D, 4): dict(doc_id=D, page=4, text=TABLE)}
PAGES[(D, 5)] = dict(doc_id=D, page=5, text="Further limits for aviation uses are stated in Article 22.")
XIDX = X.build_index(list(PAGES.values()))


def cite(i, quote, page=1, why="The quote states where a heliport may be located and how."):
    return dict(id=i, doc_id=D, page=page, quote=quote, why_relevant=why)


def claim(i, text, ids, kind="rule", deps=(), parent=""):
    return dict(id=i, kind=kind, text=text, citation_ids=list(ids), depends_on=list(deps), parent_id=parent)


def ans(claims, cites, label="Found", abstain=False, why=""):
    return dict(label=label, claims=claims, citations=cites, abstain=abstain, abstain_reason=why)


def V(out, coverage=False, superseded=(), terms=TERMS, question=QUESTION, pages=None, err=None):
    return C2.validate_answer(out, pages or PAGES, set(superseded), question, terms, coverage, XIDX, llm_error=err)


def cl(rec, cid):
    return next(c for c in rec["claims"] if c["id"] == cid)


def codes(c):
    return {f["code"] for f in c["flags"]}


Q_MAY = "Accessory to a Hospital may be Permitted by Right."
Q_MORE = "A Heliport shall be Permitted by Right if located more than 1,000 feet from a parcel of land with a residential use."
Q_WITHIN = "Accessory to a Public Park, subject to Class A Conditional Use approval if located within 1,000 feet from a parcel with a residential use."
Q_SETB = "No structure or navigation aid shall be located within 50 feet of any property line."
Q_100 = "There shall be a 100-foot setback between the edge of the landing area and the property line."


# ---- claims, citations, dependencies
@t
def valid_claim_is_structurally_validated_and_primary():
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)]))
    c = cl(r, "c1"); assert c["own_status"] == "supported" and c["structurally_validated"] and c["in_primary_view"] and r["primary_claim_ids"] == ["c1"]
    assert c["semantic_entailment"] == "not_checked" and r["semantic_entailment"] == "not_checked" and r["label"] == "Found"


@t
def claim_without_citation_is_audit_only_and_text_preserved():
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right.", ["q1"]), claim("c2", "Heliports are banned in all parks.", [])], [cite("q1", Q_MAY)]))
    assert r["primary_claim_ids"] == ["c1"] and r["audit_claim_ids"] == ["c2"]
    c2 = cl(r, "c2"); assert c2["own_status"] == "unsupported" and not c2["in_primary_view"] and c2["text"] == "Heliports are banned in all parks."
    assert r["review_status"]["status"] == "Partially supported" and "unsupported_claims_excluded_from_primary_view" in {x["code"] for x in r["review_status"]["reasons"]}


@t
def claim_with_unknown_citation_id_is_unsupported():
    r = V(ans([claim("c1", "x", ["q9"])], [cite("q1", Q_MAY)]))
    c = cl(r, "c1"); assert c["own_status"] == "unsupported" and "citation_id_unknown" in codes(c)
    assert r["audit_claim_ids"] == ["c1"] and r["review_status"]["status"] == "Needs review"


@t
def compound_claim_with_one_rejected_quote_is_partial_not_validated():
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right and a park heliport needs approval.", ["q1", "q2"])],
              [cite("q1", Q_MAY), cite("q2", "A park heliport is always forbidden by the board")]))
    c = cl(r, "c1"); assert c["own_status"] == "partial" and not c["structurally_validated"] and c["in_primary_view"]
    assert r["review_status"]["status"] == "Partially supported" and r["review_status"]["counts"]["partial"] == 1


@t
def unsupported_exception_flags_dependent_rule_via_parent_id():
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right if located more than 1,000 feet from a parcel.", ["q1"]),
               claim("c2", "Except where Section 9.Z applies.", [], kind="exception", parent="c1")], [cite("q1", Q_MORE)]))
    c1 = cl(r, "c1"); assert c1["own_status"] == "supported" and c1["effective_status"] == "dependent_flagged" and not c1["structurally_validated"]
    assert c1["failed_dependencies"] == ["c2"] and r["audit_claim_ids"] == ["c2"] and r["primary_claim_ids"] == ["c1"]
    assert "claims_flagged_for_failed_dependency" in {x["code"] for x in r["review_status"]["reasons"]}


@t
def unsupported_condition_flags_dependent_rule_via_depends_on():
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right.", ["q1"], deps=["c2"]), claim("c2", "if 5 miles from a school", [], kind="condition")], [cite("q1", Q_MORE)]))
    assert cl(r, "c1")["effective_status"] == "dependent_flagged" and cl(r, "c1")["failed_dependencies"] == ["c2"]


@t
def supported_exception_keeps_rule_validated():
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right if located more than 1,000 feet from a parcel.", ["q1"], deps=["c2"]),
               claim("c2", "The helipad shall not be commercial.", ["q2"], kind="limit", parent="c1")], [cite("q1", Q_MORE), cite("q2", "The helipad shall not be commercial.")]))
    assert cl(r, "c1")["structurally_validated"] and cl(r, "c2")["structurally_validated"]


@t
def partial_exception_also_flags_parent():
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right.", ["q1"]), claim("c2", "not commercial", ["q2", "q3"], kind="limit", parent="c1")],
              [cite("q1", Q_MORE), cite("q2", "The helipad shall not be commercial."), cite("q3", "invented text that is not on the page")]))
    assert cl(r, "c2")["own_status"] == "partial" and cl(r, "c1")["effective_status"] == "dependent_flagged"


@t
def unresolved_and_circular_dependencies_are_flagged():
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right.", ["q1"], deps=["c7"])], [cite("q1", Q_MORE)]))
    assert cl(r, "c1")["effective_status"] == "dependent_flagged" and cl(r, "c1")["unresolved_dependencies"] == ["c7"]
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right.", ["q1"], deps=["c2"]), claim("c2", "The helipad shall not be commercial.", ["q2"], kind="limit", deps=["c1"])],
              [cite("q1", Q_MORE), cite("q2", "The helipad shall not be commercial.")]))
    assert all(not c["structurally_validated"] for c in r["claims"]) and any("circular" in u for c in r["claims"] for u in c["unresolved_dependencies"])
    r = V(ans([claim("c1", "The helipad shall not be commercial.", ["q1"], kind="limit", parent="c9")], [cite("q1", "The helipad shall not be commercial.")]))
    assert cl(r, "c1")["unresolved_dependencies"] == ["c9 (parent)"]


@t
def at_most_three_quotations_per_claim():
    cs = [cite(f"q{i}", Q_MAY) for i in range(1, 5)]
    r = V(ans([claim("c1", "may", ["q1", "q2", "q3", "q4"])], cs)); assert "extra_citation_ids_ignored" in codes(cl(r, "c1")) and cl(r, "c1")["own_status"] == "supported"
    r = V(ans([claim("c1", "may", ["q1", "q2", "q3", "q4"])], cs[:3] + [cite("q4", "not on the page at all")]))
    assert cl(r, "c1")["own_status"] == "supported"                         # the fourth id is beyond the limit and ignored, not counted against the claim


# ---- Q-v1 inside C-v0.2
@t
def hyphen_broken_quote_validates_with_span():
    r = V(ans([claim("c1", "Vertical take-off sites use conditional approval.", ["q1"])], [cite("q1", "Vertical take-off sites use conditional approval.")]))
    c = r["citations"][0]; assert c["status"] == "valid" and c["q_mode"] == "hyphen_drop" and PAGE[c["start"]:c["end"]].startswith("Vertical") and "condi-\n" in PAGE[c["start"]:c["end"]]


@t
def over_40_words_rejected_not_truncated():
    q = " ".join(["word"] * 41); r = V(ans([claim("c1", "x", ["q1"])], [cite("q1", q)]))
    assert r["citations"][0]["status"] == "rejected" and "over 40" in r["citations"][0]["why"] and r["citations"][0]["quote"] == q


# ---- wording checks (flags only)
@t
def may_to_shall_and_shall_to_may_flagged_high():
    r = V(ans([claim("c1", "A hospital heliport shall be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)])); f = [x for x in cl(r, "c1")["flags"] if x["code"] == "modality_changed"]
    assert f and f[0]["severity"] == "high" and cl(r, "c1")["text"] == "A hospital heliport shall be Permitted by Right."   # not rewritten
    r = V(ans([claim("c1", "A Heliport may be Permitted by Right if located more than 1,000 feet away.", ["q1"])], [cite("q1", Q_MORE)])); assert "modality_changed" in codes(cl(r, "c1"))


@t
def dropped_may_and_unchanged_modality():
    r = V(ans([claim("c1", "A hospital heliport is Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)])); assert "modality_dropped" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)])); assert not codes(cl(r, "c1"))


@t
def negation_dropped_and_added_flagged():
    r = V(ans([claim("c1", "The helipad shall be commercial.", ["q1"])], [cite("q1", "The helipad shall not be commercial.")])); assert "negation_dropped" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A hospital heliport may not be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)])); assert "negation_added" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "The helipad shall not be commercial.", ["q1"])], [cite("q1", "The helipad shall not be commercial.")])); assert not codes(cl(r, "c1"))


@t
def swapped_numbers_changed_values_and_units_flagged():
    both = [cite("q1", Q_SETB), cite("q2", Q_100)]
    r = V(ans([claim("c1", "The landing area needs a 50 feet setback and structures need 100 feet.", ["q1", "q2"])], both)); assert "possible_swapped_values" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "Structures must be 50 feet from the property line and the landing area 100 feet.", ["q1", "q2"])], both)); assert "possible_swapped_values" not in codes(cl(r, "c1")) and "number_not_in_quote" not in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right if located more than 10,000 feet away.", ["q1"])], [cite("q1", Q_MORE)])); assert "number_not_in_quote" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right if located more than 1,000 acres away.", ["q1"])], [cite("q1", Q_MORE)])); assert "unit_changed" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right if located more than 1000 ft away.", ["q1"])], [cite("q1", Q_MORE)])); assert not (codes(cl(r, "c1")) & {"number_not_in_quote", "unit_changed"})   # 1,000 feet == 1000 ft


@t
def spelled_numbers_and_decimals_not_altered():
    r = V(ans([claim("c1", "A Heliport may be allowed on parcels with a minimum of 10 acres.", ["q1"])], [cite("q1", "A Heliport may be allowed on parcels containing a minimum of ten acres,")])); assert "number_not_in_quote" not in codes(cl(r, "c1")) and "unit_changed" not in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A Heliport may be allowed on parcels with a minimum of 1 acres.", ["q1"])], [cite("q1", "A Heliport may be allowed on parcels containing a minimum of ten acres,")])); assert "number_not_in_quote" in codes(cl(r, "c1"))


@t
def boundary_operators_changed_dropped_added():
    r = V(ans([claim("c1", "Class A Conditional Use applies if located <1000 ft from a residential use.", ["q1"])], [cite("q1", Q_WITHIN)])); f = [x for x in cl(r, "c1")["flags"] if x["code"] == "boundary_operator_changed"]
    assert f and f[0]["severity"] == "high" and "within" in f[0]["detail"]
    r = V(ans([claim("c1", "Class A Conditional Use applies if located within 1,000 feet of a residential use.", ["q1"])], [cite("q1", Q_WITHIN)])); assert "boundary_operator_changed" not in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "Permitted by Right if located at least 1,000 feet from a residential use.", ["q1"])], [cite("q1", Q_MORE)])); assert "boundary_operator_changed" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "Permitted by Right at 1,000 feet from a residential use.", ["q1"])], [cite("q1", Q_MORE)])); assert "boundary_operator_dropped" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "A Heliport shall be Permitted by Right.", ["q1"])], [cite("q1", "A Heliport shall be Permitted by Right")])); assert "boundary_operator_added" not in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "Class A applies more than 1,000 feet away.", ["q1"])], [cite("q1", "Accessory to a Public Park, subject to Class A Conditional Use approval if located within 1,000 feet")])); assert "boundary_operator_changed" in codes(cl(r, "c1"))


@t
def exception_wording_in_quote_without_linked_claim_is_flagged():
    q = "A helipad for emergency purposes is exempt, except where Section 9.Z applies."
    r = V(ans([claim("c1", "An emergency helipad is exempt.", ["q1"])], [cite("q1", q)])); assert "condition_in_quote_not_represented" in codes(cl(r, "c1"))
    r = V(ans([claim("c1", "An emergency helipad is exempt.", ["q1"], deps=["c2"]), claim("c2", "except where Section 9.Z applies", ["q1"], kind="exception", parent="c1")], [cite("q1", q)]))
    assert "condition_in_quote_not_represented" not in codes(cl(r, "c1"))


@t
def structural_validation_is_not_semantic_entailment():
    r = V(ans([claim("c1", "Parks are exempt from every heliport requirement.", ["q1"])], [cite("q1", Q_WITHIN)]))
    c = cl(r, "c1"); assert c["own_status"] == "supported" and c["semantic_entailment"] == "not_checked"        # structurally supported although the meaning is wrong
    assert r["review_status"]["status"] != "Structurally supported" and "not semantic entailment" in r["review_status"]["scope"]


# ---- relevance
@t
def relevant_evidence_without_keyword_overlap_is_kept():
    r = V(ans([claim("c1", "Electric air-taxi landing structures shall be on an approved roof deck.", ["q1"])],
              [cite("q1", "Landing structures for electric air taxis that lift off vertically shall be located on a roof deck", page=2,
                    why="Electric air taxis that lift off vertically are vertical take-off aircraft; the quote says where their landing structures go.")]))
    c = r["citations"][0]; assert c["status"] == "valid" and c["relevance"]["signal"] == "explanation_only" and c["relevance"]["relevance_verified"] is False
    assert {f["code"] for f in c["relevance"]["flags"]} == {"no_keyword_signal"} and r["primary_claim_ids"] == ["c1"] and r["review_status"]["status"] != "Needs review"


@t
def irrelevant_evidence_with_keyword_overlap_is_not_called_verified():
    r = V(ans([claim("c1", "Heliport sites need a water quality review.", ["q1"])],
              [cite("q1", "Excavation near a former heliport site requires a water quality review", page=3, why="Excavation requires soil removal permits and groundwater sampling.")]))
    c = r["citations"][0]; assert c["status"] == "valid" and c["relevance"]["signal"] == "keyword_in_quote"             # keyword overlap alone does not reject...
    assert "explanation_not_connected_to_question" in {f["code"] for f in c["relevance"]["flags"]}                       # ...and is not accepted as proof of relevance
    assert c["relevance"]["relevance_verified"] is False and r["review_status"]["status"] == "Supported with review flags"
    assert r["review_status"]["counts"]["flags_review"] >= 1


@t
def keyword_in_surrounding_context_counts_and_missing_explanation_flagged():
    r = V(ans([claim("c1", "Vertical takeoff sites need approval.", ["q1"])], [cite("q1", "use condi-\n      tional approval", why="")]))
    c = r["citations"][0]
    assert c["status"] == "valid" and c["relevance"]["signal"] == "keyword_in_context" and "explanation_missing" in {f["code"] for f in c["relevance"]["flags"]}


# ---- cross references
@t
def cross_reference_index_records_and_availability():
    refs = {r["exact"]: r for r in XIDX["refs"] if r["page"] == 1}
    assert refs["Art. 16"]["availability"] == "not_captured" and refs["Table 4.A.9.A"]["availability"] == "not_captured"
    assert any(r["availability"] == "external_not_captured" and "125.022(4)" in r["target"] for r in XIDX["refs"] if r["page"] == 1)
    assert refs["Section 9.Z"]["kind"] == "section" and all(PAGE[r["start"]:r["end"]].split() == r["exact"].split() for r in XIDX["refs"] if r["page"] == 1)
    assert XIDX["completeness"] == "not claimed" and any("completeness is not claimed" in s for s in XIDX["limitations"])


@t
def question_relevant_vs_corpus_wide_and_unresolved_status():
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)]))
    xr = r["cross_references"]; assert {x["target"] for x in xr["unresolved_on_cited_pages"]} >= {"Article 16", "Table 4.A.9.A"}
    assert xr["on_retrieved_pages_not_cited"] and all(x["page"] != 1 for x in xr["on_retrieved_pages_not_cited"])            # other retrieved pages are listed separately
    assert "unresolved_cross_references_on_cited_pages" in {x["code"] for x in r["review_status"]["reasons"]}
    assert len(XIDX["refs"]) >= len(xr["on_cited_pages"]) and XIDX["summary"]["total"] == len(XIDX["refs"])                 # corpus-wide list is separate and larger


@t
def cross_reference_claim_must_name_an_indexed_target():
    q = "See Art. 16, Table 4.A.9.A and F.S. § 125.022(4)."
    ok = V(ans([claim("c1", "The text refers to Art. 16 for further restrictions.", ["q1"], kind="cross_reference")], [cite("q1", q)]))
    bad = V(ans([claim("c1", "The text refers to Article 22 for further restrictions.", ["q1"], kind="cross_reference")], [cite("q1", q)]))
    assert "cross_reference_target_not_in_index" not in codes(cl(ok, "c1")) and "cross_reference_target_not_in_index" in codes(cl(bad, "c1"))


# ---- tables, empty, hard failures
@t
def table_only_evidence_needs_review():
    q = "Use Matrix  " + " ".join(["P - A B D"] * 3)
    r = V(ans([claim("c1", "heliport row", ["q1"])], [cite("q1", q, page=4)]))
    assert r["citations"][0]["status"] == "valid" and r["label"] == "Needs review" and "evidence_only_on_table_like_pages" in {x["code"] for x in r["review_status"]["reasons"]}


@t
def empty_unsupported_abstain_and_malformed_outputs():
    assert V(ans([], [], label="Found"))["review_status"]["status"] == "Needs review"
    r = V(ans([claim("c1", "x", [])], [], label="Found")); assert r["label"] == "Needs review" and r["audit_claim_ids"] == ["c1"] and r["primary_claim_ids"] == []
    r = V(ans([claim("c1", "x", ["q1"])], [cite("q1", "invented")], label="Found")); assert r["label"] == "Needs review" and r["review_status"]["counts"]["citations_rejected"] == 1
    assert V(ans([], [], label="NoEvidence"))["label"] == "Needs review"
    assert V(ans([], [], label="NoEvidence"), coverage=True)["label"] == "Not found in reviewed scope"
    assert V(ans([claim("c1", "x", ["q1"])], [cite("q1", Q_MAY)], label="NoEvidence"))["label"] == "Needs review"
    assert V(ans([claim("c1", "x", ["q1"])], [cite("q1", Q_MAY)], abstain=True, why="unsure"))["label"] == "Needs review"
    for bad in (None, {}, dict(label="Maybe", claims=[], citations=[], abstain=False, abstain_reason=""), ans([claim("c1", "x", [])] * 2, []),
                ans([dict(id="c1", kind="rule", text="x")], []), ans([], [dict(id="q1", doc_id=D, page="x", quote="a", why_relevant="b")])):
        r = V(bad); assert r["label"] == "Needs review" and r["claims"] == [] and r["review_status"]["status"] == "Needs review"
    assert V(None, err="LLM call failed (HTTP 500)")["label"] == "Needs review"
    assert V(ans([claim("c1", "x", ["q1"])], [cite("q1", Q_MAY)]), superseded={D})["label"] == "Needs review"
    assert V(ans([claim("c1", "x", ["q1"])], [dict(cite("q1", Q_MAY), page=99)]))["citations"][0]["why"] == "page was not among the retrieved pages"


@t
def status_is_derived_without_confidence_numbers():
    r = V(ans([claim("c1", "A hospital heliport may be Permitted by Right.", ["q1"])], [cite("q1", Q_MAY)]), coverage=True)
    blob = json.dumps(r["review_status"]); assert "confidence" not in blob.replace("no confidence value", "") and "%" not in blob and "probab" not in blob.lower()
    assert r["review_status"]["status"] in ("Supported with review flags", "Structurally supported") and {x["code"] for x in r["review_status"]["reasons"]} >= {"unresolved_cross_references_on_cited_pages"}


# ---- namespace, budget, preservation, mock execution
HIST = {"aam_baseline/system_c_llm.py": "e23f709d5a7e3d4b51c400c4c391fe260fdb33aeff363aa582c5ab08295d6cb2", "results/run_C.json": "cc784f80ace00d63fcab60b4842fda6692efdffb04935baa4e9adaf2ca18878a",
        "results/trace_C.jsonl": "0e7157e9f94fe186ab7c40da88a22b337b93c1f200215835b0bc77082e05b572",
        "results/c_probes_google_gemini-2.5-flash.json": "e2e043c5420697eda66f423832ac9af1e93ab856858851cbe9bfda0667aafff8"}


@t
def historical_artifacts_and_c_v01_preserved():
    out = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True); assert out.returncode == 0 and out.stdout.count(": OK") == 6
    for f, h in HIST.items():
        assert hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h, f
    assert C.SPEC_VERSION == "C-v0.1" and C.prompt_hash() == "26ee306a69d6"
    assert C2.SPEC_VERSION == "C-v0.2" and C2.prompt_hash() != C.prompt_hash() and C2.prompt_hash() == C2.prompt_hash() and C2.JSON_SCHEMA["name"] != C.JSON_SCHEMA["name"]
    assert hashlib.sha256((ROOT / "results/annotations_run1.xlsx").read_bytes()).hexdigest() == ANN_SHA


@t
def output_namespace_and_overwrite_guards():
    d = Path(tempfile.mkdtemp())
    for bad in ("run_C.json", "run_C2.json", "results.json", "trace_C.jsonl", "run_B2_x.json"):
        try:
            C2.check_namespace(str(d / bad)); raise AssertionError(bad)
        except SystemExit as e:
            assert "C-v0.2 outputs must be named" in str(e)
    C2.check_namespace(str(d / "run_C2_MOCK_a.json"), str(d / "trace_C2_MOCK_a.jsonl"))
    (d / "run_C2_x.json").write_text("{}")
    try:
        C.check_outputs(str(d / "run_C2_x.json")); raise AssertionError("overwrite")
    except SystemExit as e:
        assert "refusing to overwrite" in str(e)


def ns(d, **kw):
    a = argparse.Namespace(passages=str(R / "passages.jsonl"), juris=str(R / "juris.json"), annotations=str(R / "annotations_run1.xlsx"), out=str(d / "run_C2_MOCK_t.json"),
                           trace=str(d / "trace_C2_MOCK_t.jsonl"), embedder=None, retrieval_from=str(R / "run_C.json"), k=5, no_cache=False, cache_dir=None)
    a.__dict__.update(kw); return a


@t
def live_run_requires_explicit_confirmation_and_never_runs_in_tests():
    d = Path(tempfile.mkdtemp()); a = ns(d, out=str(d / "run_C2_live.json"), trace=None, model="x", confirm_live_spend=False, max_cost_usd=0.2, max_requests=5, max_total_tokens=1000, max_output_tokens=100)
    try:
        C2.cmd_run(a); raise AssertionError("ran")
    except SystemExit as e:
        assert "--confirm-live-spend" in str(e)
    assert not (d / "run_C2_live.json").exists()
    r = subprocess.run([sys.executable, "-I", str(ROOT / "aam_baseline/system_c2_llm.py"), "run", a.passages, a.juris, a.annotations, str(d / "run_C2_live2.json"), "--retrieval-from", a.retrieval_from, "--model", "m"], capture_output=True, text=True)
    assert r.returncode != 0 and "--max-cost-usd" in r.stderr and not (d / "run_C2_live2.json").exists()


@t
def mock_execution_end_to_end_replay():
    d = Path(tempfile.mkdtemp()); a = ns(d); client = C.MockClient(C2.mock_model); run = C2.cmd_run(a, client=client)
    assert run["mock"] and run["spec_version"] == "C-v0.2" and run["quote_matcher"] == "Q-v1" and len(run["results"]) == 30 and run["accounting"]["http_requests"] == 10
    src = {r["id"]: r for r in json.load(open(R / "run_C.json"))["results"]}
    assert all([(h["doc_id"], h["page"]) for h in r["hits"]] == [(h["doc_id"], h["page"]) for h in src[r["id"]]["hits"]] for r in run["results"])
    pb = [r for r in run["results"] if r["jurisdiction"] == "Palm Beach"]; assert len(pb) == 10 and all(r["review_status"]["semantic_entailment"] == "not_checked" for r in pb)
    assert {r["id"]: r["label"] for r in pb}["PBC-07"] == "Needs review" and all(r["label"] == "Needs review" and not r["hits"] for r in run["results"] if r["jurisdiction"] != "Palm Beach")
    assert any(r["audit_claim_ids"] for r in pb) and all(r["citations"][0]["status"] == "valid" for r in pb if r["citations"])
    assert run["cross_reference_index"]["completeness"] == "not claimed" and len(run["timing"]["per_question_latency_s"]) == 10
    try:
        C2.cmd_run(ns(d), client=C.MockClient(C2.mock_model)); raise AssertionError("overwrote")
    except SystemExit as e:
        assert "refusing to overwrite" in str(e)
    bad = ns(d, out=str(d / "run_C2_MOCK_u.json"), trace=None); other = d / "other_passages.jsonl"; other.write_text((R / "passages.jsonl").read_text() + "\n"); bad.passages = str(other)
    try:
        C2.cmd_run(bad, client=C.MockClient(C2.mock_model)); raise AssertionError("hash mismatch ignored")
    except SystemExit as e:
        assert "hash mismatch" in str(e)


# ---- review interface v4 (DOM stand-in under Node; not a real browser)
import shutil, build_review_ui_v4 as V4


def mock_run(d, fn=None, name="run_C2_MOCK_ui.json"):
    C2.cmd_run(ns(d, out=str(d / name), trace=None), client=C.MockClient(fn or C2.mock_model)); return d / name


def v4(results, c2, name="v4.html"):
    out = Path(tempfile.mkdtemp()) / name; V4.build(results, str(out), str(c2))
    r = subprocess.run(["node", str(ROOT / "aam_baseline/ui_v4_dom_check.js"), str(out)], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    return json.loads(r.stdout), out


UI = {}


def ui():
    if "f" not in UI:
        d = Path(tempfile.mkdtemp()); UI["c2"] = mock_run(d); UI["f"], UI["html"] = v4(R, UI["c2"])
    return UI["f"]


@t
def ui_v4_compares_c01_and_c02_with_identical_retrieval_banner():
    f = ui(); q = f["questions"]["PBC-04"]
    assert q["cols"][-2:] == ["C: BGE retrieval + LLM", "C-v0.2: BGE retrieval + claim-level LLM (MOCK)"]
    assert f["banner"]["cls"].endswith("okb") and "MOCK" in f["banner"]["text"] and len(q["cmp"]) == 2 and all("identical ordered" in c for c in q["cmp"])
    assert f["cfg"]["checks"][-1].endswith("on 30/30 questions") and all(c.startswith(":OK") for c in f["cfg"]["checks"]) and f["html_has_gold_warning"]
    assert "C-v0.2" in f["cfg"]["table"] and "88607d9a79a4" in f["cfg"]["table"]            # prompt hash of C-v0.2 is displayed (C-v0.1: 26ee306a69d6 via spec hash row)


@t
def ui_v4_flags_retrieval_embedder_and_model_mismatches():
    d = Path(tempfile.mkdtemp()); c2 = json.load(open(mock_run(d)))
    h = [r for r in c2["results"] if r["id"] == "PBC-04"][0]["hits"]; h[0], h[1] = h[1], h[0]
    p = d / "run_C2_MOCK_swap.json"; p.write_text(json.dumps(c2)); f, _ = v4(R, p)
    assert f["banner"]["cls"].endswith("mis") and "banner mis RETRIEVAL MISMATCH B2 and C-v0.2" in " ".join(f["questions"]["PBC-04"]["cmp"]) and any("identical" in c and "29/30" in c for c in f["cfg"]["checks"])
    c2["results"] = [r for r in json.load(open(mock_run(d, name="run_C2_MOCK_b.json")))["results"]]; c2["retrieval"]["embedder"] = "lsa"; c2["llm_model"] = "google/gemini-2.5-flash"; c2["mock"] = False
    p = d / "run_C2_MOCK_emb.json"; p.write_text(json.dumps(c2)); f, _ = v4(R, p)
    assert f["banner"]["cls"].endswith("mis") and "embedder" in f["banner"]["text"] and "lsa" in f["cfg"]["bad_cells"][0]


@t
def ui_v4_primary_view_excludes_unsupported_claims_but_audit_keeps_them():
    q = ui()["questions"]["PBC-03"]
    assert "synthetic exception with no citation" not in q["c2primary"] and "synthetic exception with no citation" in q["c2audit"] and "excluded from the primary view" in q["c2audit"]
    c1 = q["claims"][0]; assert c1["id"] == "claim-c1" and "cite rej" == c1["cls"] and "NOT validated: dependency failed or unresolved" in c1["text"] and "structurally validated" not in c1["text"]
    assert "semantic entailment: not checked" in c1["text"] and "Partially supported" in q["c2chip"]


@t
def ui_v4_status_has_reasons_and_no_confidence_numbers():
    q = ui()["questions"]["PBC-03"]; s = q["c2status"]
    assert "Why (observable reasons only; no confidence value)" in s and "unresolved_cross_references_on_cited_pages" in s and "coverage_not_human_verified" in s and "%" not in s
    x = q["c2xref"]; assert "completeness not claimed" in x and "not a complete list" in x and "other retrieved pages (not cited)" in x


@t
def ui_v4_separates_captured_and_live_links_and_verifies_hashes():
    f = ui(); q = f["questions"]["PBC-01"]
    assert q["live"] and all(l["text"].startswith("live official PDF") and l["href"].startswith("https://pbc.gov/uldc/pdf/Article4.pdf#page=") for l in q["live"])
    cap = [b for b in q["captured_buttons"] if b["label"].startswith("captured")]; assert cap and "CAPTURED page text" in cap[0]["legend"] and cap[0]["marks"] and cap[0]["marks"][0].startswith("c|")
    assert "manifest hash match: yes" in q["doctable"] and "all runs used these exact captured pages: yes" in q["doctable"] and "never substituted" in q["doctable"]
    d = Path(tempfile.mkdtemp()); shutil.copytree(R, d / "r"); a = json.load(open(d / "r/run_A.json")); a["inputs"]["corpus_manifest"]["pbc_article4"]["sha256"] = "0" * 64; json.dump(a, open(d / "r/run_A.json", "w"))
    f2, _ = v4(d / "r", UI["c2"]); assert "manifest hash match: NO" in f2["questions"]["PBC-01"]["doctable"]
    (d / "r/passages.jsonl").write_text((R / "passages.jsonl").read_text() + "\n"); f3, _ = v4(d / "r", UI["c2"]); assert "all runs used these exact captured pages: NO" in f3["questions"]["PBC-01"]["doctable"]


@t
def ui_v4_needs_review_and_missing_jurisdiction():
    f = ui()
    for qid in ("PBC-07", "LAK-01", "ORL-05"):
        q = f["questions"][qid]; assert q["needsbox"] and "not a verified regulatory conclusion" in q["needsbox"]
    assert "No documents captured for Lakeland" in f["questions"]["LAK-01"]["doctable"] and "pbc_article4" not in f["questions"]["LAK-01"]["doctable"] and f["questions"]["LAK-01"]["claims"] == []
    def withclaims(messages):
        out = json.loads(C2.mock_model(messages)); out["label"] = "NoEvidence"; return json.dumps(out)
    d = Path(tempfile.mkdtemp()); p = mock_run(d, withclaims, "run_C2_MOCK_ne.json"); f2, _ = v4(R, p); q = f2["questions"]["PBC-04"]
    assert "Needs review" in q["c2chip"] and q["needsdetails"] and "Show unverified claims anyway" in q["text"]


@t
def ui_v4_v01_column_and_historical_files_unchanged():
    f = ui(); assert "Rejected citations (not evidence)" in f["questions"]["PBC-02"]["text"] and "UNVERIFIED model text" in f["questions"]["PBC-02"]["text"]
    for fn, h in HIST.items():
        assert hashlib.sha256((ROOT / fn).read_bytes()).hexdigest() == h
    try:
        V4.build(R, str(UI["html"]), str(UI["c2"])); raise AssertionError("overwrote")
    except SystemExit as e:
        assert "refusing to overwrite" in str(e)


def main():
    bad = 0
    for i, f in enumerate(TESTS, 1):
        try:
            f(); print(f"ok   {i:2d} {f.__name__}")
        except Exception:
            bad += 1; print(f"FAIL {i:2d} {f.__name__}"); traceback.print_exc()
    print(f"\n{len(TESTS) - bad}/{len(TESTS)} C-v0.2 tests passed (synthetic fixtures, mock model, NO network; NOT results)"); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
