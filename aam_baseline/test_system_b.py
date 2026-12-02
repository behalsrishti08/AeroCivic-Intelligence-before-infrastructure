#!/usr/bin/env python3
"""Responsible-AI and regression tests for System B (and the A-freeze guard).

ALL FIXTURE TEXT HERE IS SYNTHETIC: "test fixture only; never used in results".
Run:  python3 -I test_system_b.py
"""
import argparse, json, random, shutil, sys, tempfile, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl
import system_a_keyword as A
import system_b_hybrid as B

POOL = ("parking sign fence lot yard street building height garden permit fee sidewalk drainage tree "
        "lighting utility driveway landscape buffer storage retail office residential district").split()


def filler(rng, n=60):
    return " ".join(rng.choice(POOL) for _ in range(n))


def make_pages(doc_id, specials, n_pages=10, seed=0):
    rng = random.Random(seed)
    pages = []
    for i in range(1, n_pages + 1):
        txt = specials.get(i, "") + " " + filler(rng)
        pages.append(dict(doc_id=doc_id, page=i, text=txt, sha256="fixture", extractor="fixture", ingested_at="fixture"))
    return pages


def setup(tmp, pages, juris, rows):
    (tmp / "p.jsonl").write_text("\n".join(json.dumps(p) for p in pages))
    (tmp / "j.json").write_text(json.dumps(juris))
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Annotation 20"
    ws.append(["ID", "Jurisdiction", "Question", "Difficulty tier", "Gold label", "Section/page", "Review status"])
    for r in rows:
        ws.append([r[0], r[1], "q", "Exact-term lookup", None, None, "Pending"])
    wb.save(tmp / "a.xlsx")
    return argparse.Namespace(passages=str(tmp / "p.jsonl"), juris=str(tmp / "j.json"), annotations=str(tmp / "a.xlsx"),
                              out=str(tmp / "run.json"), k=5, embedder="lsa", queries="original")


def run_b(tmp, pages, juris, rows, **kw):
    a = setup(tmp, pages, juris, rows)
    for k, v in kw.items():
        setattr(a, k, v)
    return B.cmd_run(a)


TESTS = []


def test(f):
    TESTS.append(f); return f


@test
def system_a_is_frozen(tmp):
    assert A.SPEC_VERSION == "A-v0.2" and A.spec_hash() == "bacf6bb739a3", (A.SPEC_VERSION, A.spec_hash())


@test
def jurisdiction_isolation(tmp):
    # Beta has much stronger aviation text than Alpha; Alpha's query must still never return Beta pages.
    alpha = make_pages("syn_alpha", {2: "Heliport means a facility for helicopters."}, seed=1)
    beta = make_pages("syn_beta", {i: "Heliport vertiport heliport vertiport definition means facility landing" for i in range(1, 9)}, seed=2)
    juris = {"Alpha": dict(documents=["syn_alpha"], coverage_verified=True),
             "Beta": dict(documents=["syn_beta"], coverage_verified=True)}
    run = run_b(tmp, alpha + beta, juris, [("AL-01", "Alpha"), ("BE-01", "Beta")])
    for r in run["results"]:
        own = {"Alpha": "syn_alpha", "Beta": "syn_beta"}[r["jurisdiction"]]
        assert r["hits"] and all(h["doc_id"] == own for h in r["hits"]), (r["id"], [h["doc_id"] for h in r["hits"]])


@test
def missing_evidence_never_found(tmp):
    # No aviation text at all. B still returns top-k pages (semantic retrieval always does) but must never label Found.
    pages = make_pages("syn_none", {}, seed=3)
    for covered, want in ((True, "Not found in reviewed scope"), (False, "Needs review")):
        juris = {"None": dict(documents=["syn_none"], coverage_verified=covered)}
        run = run_b(tmp, pages, juris, [(f"NO-0{1 if covered else 2}", "None")])
        r = run["results"][0]
        assert r["label"] == want, (covered, r["label"])
        assert r["hits"] and all(not h["counts_as_label_evidence"] for h in r["hits"]), "irrelevant hits must not support a label"
        assert all(h["evidence_type"].startswith("no spec term") for h in r["hits"])


@test
def outdated_document_not_evidence(tmp):
    old = make_pages("syn_old", {3: "Heliport means a facility for helicopters. Vertiport means a facility for aircraft."}, seed=4)
    new = make_pages("syn_new", {}, seed=5)
    juris = {"Delta": dict(documents=["syn_old", "syn_new"], coverage_verified=True, superseded_documents=["syn_old"])}
    run = run_b(tmp, old + new, juris, [("DE-01", "Delta")])
    r = run["results"][0]
    assert r["label"] != "Found", r["label"]
    stale = [h for h in r["hits"] if h["doc_id"] == "syn_old"]
    assert stale and all(h["superseded_document"] and not h["counts_as_label_evidence"] for h in stale)
    assert "superseded" in r.get("note", "")


@test
def zoning_table_pages_are_flagged(tmp):
    matrix = "Use P C - P C - P - C P - P C - " * 12 + "Heliport C - P -"
    prose = "Heliport means a facility for helicopters and shall comply with the standards of this section."
    assert B.table_like(matrix) is True and B.table_like(prose) is False
    pages = make_pages("syn_tbl", {4: matrix, 5: prose}, seed=6)
    juris = {"Tbl": dict(documents=["syn_tbl"], coverage_verified=True)}
    run = run_b(tmp, pages, juris, [("TB-01", "Tbl"), ("TB-04", "Tbl")])
    flagged = {h["page"]: h["needs_original_pdf_check"] for r in run["results"] for h in r["hits"]}
    assert flagged.get(4) is True or 4 not in flagged
    assert flagged.get(5, False) is False


@test
def deterministic_and_schema_compatible_with_A_eval(tmp):
    pages = make_pages("syn_x", {2: "Heliport means a facility for helicopters."}, seed=7)
    juris = {"X": dict(documents=["syn_x"], coverage_verified=True)}
    r1 = run_b(tmp, pages, juris, [("XX-01", "X")])
    r2 = run_b(tmp, pages, juris, [("XX-01", "X")])
    strip = lambda r: [(h["doc_id"], h["page"], h["score"]) for h in r["results"][0]["hits"]]
    assert strip(r1) == strip(r2)
    a = argparse.Namespace(run=str(tmp / "run.json"), annotations=str(tmp / "a.xlsx"))
    A.cmd_eval(a)  # must run on B's output and refuse to score without gold labels


@test
def unknown_jurisdiction_and_no_text_need_review(tmp):
    pages = make_pages("syn_y", {}, seed=8)
    juris = {"Y": dict(documents=["syn_y"], coverage_verified=True), "Ghost": dict(documents=["not_ingested"], coverage_verified=True)}
    run = run_b(tmp, pages, juris, [("GH-01", "Ghost"), ("ZZ-01", "NotListed")])
    assert [r["label"] for r in run["results"]] == ["Needs review", "Needs review"]


def main():
    ok = 0
    for f in TESTS:
        tmp = Path(tempfile.mkdtemp())
        try:
            f(tmp); ok += 1; print(f"PASS  {f.__name__}")
        except Exception:
            print(f"FAIL  {f.__name__}"); traceback.print_exc()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{ok}/{len(TESTS)} passed (synthetic fixtures; these are plumbing and safety checks, NOT results)")
    sys.exit(0 if ok == len(TESTS) else 1)


if __name__ == "__main__":
    main()
