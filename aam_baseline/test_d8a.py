#!/usr/bin/env python3
"""Sprint D8A regression tests: Q-v1 quote matcher, offline re-check, review interface v3. Stdlib + node only; no network, no model call.
Run from the repo root: python3 aam_baseline/test_d8a.py  (needs docs/review_v3.html built by build_review_ui_v3.py for the UI tests, or builds a temp copy)."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, traceback
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "aam_baseline"))
import quote_match as Q
import build_review_ui_v3 as V

R = ROOT / "results"
PAGES = {}
for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
    if l.strip():
        p = json.loads(l); PAGES[(p["doc_id"], p["page"])] = p["text"]
P135 = PAGES[("pbc_article4", 135)]
HIST = {"aam_baseline/system_c_llm.py": "e23f709d5a7e3d4b51c400c4c391fe260fdb33aeff363aa582c5ab08295d6cb2",
        "results/run_C.json": "cc784f80ace00d63fcab60b4842fda6692efdffb04935baa4e9adaf2ca18878a",
        "results/trace_C.jsonl": "0e7157e9f94fe186ab7c40da88a22b337b93c1f200215835b0bc77082e05b572",
        "results/c_probes_google_gemini-2.5-flash.json": "e2e043c5420697eda66f423832ac9af1e93ab856858851cbe9bfda0667aafff8"}
TESTS = []


def t(f):
    TESTS.append(f); return f


def ok(q, page):
    return Q.check_citation(q, page)["status"] == "valid"


PBC02 = ("A facility designed to accommodate helicopter operations or other vertical take-off and landing rotorcraft, "
         "including facilities and structures, needed for heliport businesses to function. [Ord. 2017-025]")


@t
def pbc02_recovered_with_original_span():
    r = Q.check_citation(PBC02, P135); m = r["match"]
    assert r["status"] == "valid" and m["mode"] == "hyphen_keep" and m["occurrences"] == 1
    span = P135[m["start"]:m["end"]]
    assert span.endswith("025]") and "2017-" in span and "\n" in span          # span is in ORIGINAL text, including the line break
    assert Q.normalize(span, "hyphen_keep")[0] == Q.normalize(PBC02)[0]


@t
def pbc02_variants_without_tag_and_with_space():
    assert ok(PBC02.replace(" [Ord. 2017-025]", ""), P135)
    assert ok(PBC02.replace("2017-025", "2017- 025"), P135)


@t
def pbc02_not_matched_when_number_altered():
    for bad in ("2017025", "2017 025", "2018-025", "2017-026", "2017-0250"):
        assert not ok(PBC02.replace("2017-025", bad), P135), bad


@t
def all_recorded_valid_citations_stay_valid_and_equal_c_v01():
    import system_c_llm as C
    run = json.load(open(R / "run_C.json"))
    n = 0
    for r in run["results"]:
        for c in r.get("citations") or []:
            txt = PAGES[(c["doc_id"], int(c["page"]))]
            assert C.norm(c["quote"]) in C.norm(txt) and ok(c["quote"], txt) and Q.find_quote(c["quote"], txt)["mode"] == "plain"; n += 1
    assert n == 26


@t
def over_cap_quotes_still_rejected_and_never_truncated():
    run = json.load(open(R / "run_C.json")); trace = {json.loads(l)["id"]: json.loads(l) for l in open(R / "trace_C.jsonl") if l.strip()}
    rejected = 0
    for qid, tr in trace.items():
        for c in json.loads(tr["raw_output"])["citations"]:
            if len(c["quote"].split()) > 40:
                r = Q.check_citation(c["quote"], PAGES[(c["doc_id"], int(c["page"]))]); assert r["status"] == "rejected" and "over 40" in r["why"]; rejected += 1
    assert rejected == 4
    assert not ok(" ".join(["word"] * 41), "word " * 60)
    assert Q.check_citation("shall", "x shall y")["status"] == "valid"            # a short quote is not padded or altered


@t
def soft_hyphen_join_only_between_lowercase_letters():
    assert ok("conditional use approval", "subject to Class A condi-\n      tional use approval.")
    assert not ok("conditionaluse", "subject to condi-\n   tional use")
    assert ok("Class A conditional", "Class A Condi-\n   tional")             # lower-case letters on both sides of the break: soft hyphenation
    assert not ok("conditional", "Class A Condi-\n   Tional")                # capital after the break: hyphen is kept, no join
    assert not ok("conditional", "Class A condi-\n   (tional)")               # punctuation after the break: no join
    assert not ok("1015", "page 10-\n15 of the code")                          # digits never joined
    assert not ok("take off", "vertical take-off and landing")                 # in-line hyphen preserved
    assert not ok("takeoff", "vertical take-off and landing")
    assert ok("take-off", "vertical take-off and landing")


@t
def line_break_hyphen_kept_for_numbers_and_compounds():
    assert ok("1,000-foot setback", "a 1,000-\n   foot setback")
    assert not ok("1,000foot setback", "a 1,000-\n   foot setback")
    assert ok("Sec. 4.B.2-\n 3", "Sec. 4.B.2-\n  3")


@t
def modality_and_numbers_are_not_altered():
    page = "A Heliport shall be Permitted by Right if located more than 1,000 feet from a parcel. Accessory to a Hospital may be Permitted by Right."
    assert ok("shall be Permitted by Right if located more than 1,000 feet", page)
    for bad in ("may be Permitted by Right if located more than 1,000 feet", "shall be Permitted by Right if located less than 1,000 feet",
                "shall be Permitted by Right if located within 1,000 feet", "located more than 100 feet", "located more than 10,000 feet",
                "Accessory to a Hospital shall be Permitted by Right", "located more than 1000 feet"):
        assert not ok(bad, page), bad
    assert not ok("1,000 feet", "located more than 11,000 feet")                 # partial number
    assert not ok("400 feet", "not within 4000 feet of a residential use")


@t
def partial_word_and_empty_and_missing_text_rejected():
    assert not ok("eliport", "A heliport is a facility")
    assert not ok("", "anything") and not ok("   ", "anything") and not ok("...", "anything")
    assert not ok("rotorcraft hangar", "rotorcraft and a hangar")                 # words in other order/with insertions: no fuzzy match
    assert not ok("A facility designed to accommodate aircraft", P135)


@t
def span_maps_back_to_original_text():
    q = "Storage buildings for aircraft shall be allowed as principal structures."
    m = Q.find_quote(q, P135); assert m["matched"]
    assert Q.normalize(P135[m["start"]:m["end"]])[0] == Q.normalize(q)[0]
    assert Q.find_quote("Heliport", P135)["occurrences"] >= 2


@t
def frozen_and_historical_artifacts_unchanged():
    out = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.count(": OK") == 6, out.stdout + out.stderr
    for f, h in HIST.items():
        assert hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h, f
    import system_c_llm as C
    assert C.SPEC_VERSION == "C-v0.1"


@t
def offline_recheck_changes_only_pbc02():
    tmp = Path(tempfile.mkdtemp()) / "re.json"
    out = subprocess.run([sys.executable, "-I", str(ROOT / "aam_baseline/revalidate_quotes.py"), str(R), str(tmp)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    d = json.load(open(tmp)); assert d["totals"] == dict(citations=31, recorded_valid=26, q_v1_valid=27, q_v1_rejected=4)
    assert [(r["id"], r["page"]) for r in d["changed_vs_recorded"]] == [("PBC-02", 135)] and "labels not recomputed" in d["kind"]
    again = subprocess.run([sys.executable, "-I", str(ROOT / "aam_baseline/revalidate_quotes.py"), str(R), str(tmp)], capture_output=True, text=True)
    assert again.returncode != 0 and "refusing to overwrite" in (again.stderr + again.stdout)


def facts(html):
    out = subprocess.run(["node", str(ROOT / "aam_baseline/ui_v3_dom_check.js"), str(html)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def build(results, name):
    d = Path(tempfile.mkdtemp()); out = d / name; V.build(results, str(out)); return out


F = {}


def get_facts():
    if "f" not in F:
        F["page"] = build(R, "v3.html"); F["f"] = facts(F["page"])
    return F["f"]


@t
def ui_builder_refuses_overwrite_and_leaves_inputs_alone():
    page = build(R, "x.html")
    try:
        V.build(R, str(page)); raise AssertionError("overwrote")
    except SystemExit as e:
        assert "refusing to overwrite" in str(e)
    for f, h in HIST.items():
        assert hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h


@t
def ui_distinguishes_four_systems_and_shows_versions():
    f = get_facts(); html = F["page"].read_text()
    assert f["questions"]["PBC-01"]["cols"] == ["A: keyword", "B1: BM25 + LSA", "B2: BM25 + BGE-small", "C: BGE retrieval + LLM"]
    cfg = f["cfg"]["table"]
    for s in ("A-v0.2", "B-v0.1", "B-v0.2-bge-small", "C-v0.1", "google/gemini-2.5-flash", "fastembed:BAAI/bge-small", "lsa-tfidf", "aa8a512bb79f", "c5f31fbc736c", "a13a147fed40ab6356337c92391c0179312e66d0aeb1cf5d6fbfa3c6c14b5414"[:70]):
        assert s in cfg, s
    assert "b37314ca6020" in cfg and "bd75092b9b77" in cfg                       # B1 and B2/C jurisdiction fingerprints differ and are both shown
    assert f["has_gold_warning_in_html"] and "No human gold labels exist yet" in html


@t
def ui_b2_and_c_identical_pages_and_banner():
    f = get_facts(); assert f["banner"]["cls"].endswith("okb") and "identical ordered retrieved pages" in f["banner"]["text"]
    checks = f["cfg"]["checks"][0]; assert all(c.startswith(":OK") for c in checks) and "30/30" in checks[-1]
    assert "banner okb B2 and C retrieved identical ordered pages" in f["questions"]["PBC-04"]["cmpq"]
    b1 = {r["id"]: [h["page"] for h in r["hits"]] for r in json.load(open(R / "run_B.json"))["results"]}
    b2 = {r["id"]: [h["page"] for h in r["hits"]] for r in json.load(open(R / "run_B2_bge.json"))["results"]}
    cc = {r["id"]: [h["page"] for h in r["hits"]] for r in json.load(open(R / "run_C.json"))["results"]}
    assert all(b2[i] == cc[i] for i in cc) and sum(b1[i] == cc[i] for i in cc if cc[i]) < 10


@t
def ui_flags_mismatched_retrieval_and_missing_b2():
    d = Path(tempfile.mkdtemp()); shutil.copytree(R, d / "r")
    run = json.load(open(d / "r/run_C.json")); h = [r for r in run["results"] if r["id"] == "PBC-04"][0]["hits"]; h[0], h[1] = h[1], h[0]
    json.dump(run, open(d / "r/run_C.json", "w")); out = d / "m.html"; V.build(d / "r", str(out)); f = facts(out)
    assert f["banner"]["cls"].endswith("mis") and "MISMATCH" in f["banner"]["text"]
    assert "RETRIEVAL MISMATCH" in f["questions"]["PBC-04"]["cmpq"] and "banner mis" in f["questions"]["PBC-04"]["cmpq"]
    assert "banner okb" in f["questions"]["PBC-01"]["cmpq"]
    run2 = json.load(open(R / "run_C.json")); run2["embedder"] = "other"; run2["retrieval"]["embedder"] = "lsa"; json.dump(run2, open(d / "r/run_C.json", "w"))
    out2 = d / "m2.html"; V.build(d / "r", str(out2)); assert "embedder" in facts(out2)["banner"]["text"]
    (d / "r/run_B2_bge.json").unlink(); out3 = d / "m3.html"; V.build(d / "r", str(out3)); f3 = facts(out3)
    assert f3["banner"]["cls"].endswith("mis") and "missing" in f3["banner"]["text"]


@t
def ui_rejected_citation_shown_separately_with_recheck():
    q = get_facts()["questions"]["PBC-02"]
    assert q["rejected"] and "Rejected citations (not evidence)" in q["rejected_text"] and "quote not found verbatim" in q["rejected_text"]
    assert "Ord. 2017" in q["rejected_text"] and "Q-v1 offline re-check: this quote does match" in q["rejected_text"] and "historical run is unchanged" in q["rejected_text"]
    assert len(q["rej_marks"]) == 1 and q["rej_marks"][0][0].startswith("r|A facility designed") and q["rej_marks"][0][0].endswith("025]")
    q5 = get_facts()["questions"]["PBC-05"]; assert q5["rejected"] and "still rejected" in q5["rejected_text"] and "over 40 words" in q5["rejected_text"]
    assert "Rejected citations" not in get_facts()["questions"]["PBC-01"]["text"] and not get_facts()["questions"]["PBC-01"]["rejected"]


@t
def ui_highlight_and_pdf_navigation():
    f = get_facts(); q = f["questions"]["PBC-01"]
    assert q["cite_marks"] and q["cite_marks"][0][0].startswith("c|A facility designed") and len(q["cite_marks"][0]) == 1
    hits = {h["page"] for h in json.load(open(R / "run_C.json"))["results"][0]["hits"]}
    run = {r["id"]: r for r in json.load(open(R / "run_C.json"))["results"]}
    exp = {h["page"] for h in run["PBC-01"]["hits"]} | {135}
    got = {int(u.split("#page=")[1]) for u in q["hrefs"]}
    assert exp <= got and all(u.startswith("https://pbc.gov/uldc/pdf/Article4.pdf#page=") for u in q["hrefs"])
    ok_n = sum(1 for qid, qq in f["questions"].items() for m in qq["cite_marks"] if len(m) == 1)
    assert ok_n == sum(len(r.get("citations") or []) for r in run.values()) == 26    # every validated citation highlights (was 0/26 in v2)
    assert "PDF page" in f["questions"]["PBC-01"]["viewer_title"]


@t
def ui_needs_review_is_not_presented_as_conclusion():
    f = get_facts()
    for qid in ("PBC-02", "PBC-07"):
        q = f["questions"][qid]; assert q["needsbox"] and q["details"] and "not a verified regulatory conclusion" in q["text"]
    run = {r["id"]: r for r in json.load(open(R / "run_C.json"))["results"]}
    for qid, r in run.items():
        q = f["questions"][qid]
        assert q["needsbox"] == r["label"].startswith("Needs review")
        if r["label"].startswith("Needs") and r.get("summary"):
            assert q["details"] and "Show unverified model text anyway" in q["text"]
        if r.get("summary"):
            assert q["unvbox"] and "NOT undergone claim-level validation" in q["text"]


@t
def ui_separates_model_uncertainty_from_evidence_status():
    q = get_facts()["questions"]["PBC-03"]
    assert q["modelunc"].startswith("Model-reported uncertainty (self-assessed, not validated)") and "low" in q["modelunc"] and "no reason given" in q["modelunc"]
    assert q["evstat"].startswith("Evidence-validation status (observable)") and "4 validated citation(s); 1 rejected citation(s)" in q["evstat"]
    assert "low" not in q["evstat"]


@t
def ui_missing_jurisdiction_and_metadata_are_jurisdiction_specific():
    f = get_facts(); run = {r["id"]: r for r in json.load(open(R / "run_C.json"))["results"]}
    n = 0
    for qid, r in run.items():
        q = f["questions"][qid]
        if r["jurisdiction"] != "Palm Beach":
            n += 1
            assert r["label"] == "Needs review" and q["needsbox"] and not r["hits"]
            assert "No documents captured for " + r["jurisdiction"] in q["docs"] and "pbc_article4" not in q["docs"] and not q["hrefs"]
            assert "no model call was made" in q["cmpq"] and not q["unvbox"]
        else:
            assert "pbc_article4" in q["docs"] and "No documents captured" not in q["docs"]
    assert n == 20


def main():
    bad = 0
    for i, f in enumerate(TESTS, 1):
        try:
            f(); print(f"ok   {i:2d} {f.__name__}")
        except Exception:
            bad += 1; print(f"FAIL {i:2d} {f.__name__}"); traceback.print_exc()
    print(f"\n{len(TESTS) - bad}/{len(TESTS)} D8A tests passed"); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
