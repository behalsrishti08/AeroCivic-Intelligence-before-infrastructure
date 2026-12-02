#!/usr/bin/env python3
"""Responsible-AI tests for System C, the neural wrapper and the semantic evaluator.
ALL TEXT AND ALL MODEL OUTPUTS HERE ARE SYNTHETIC ("test fixture only; never used in results"). The mock model is a script,
not an LLM: these tests check the validation and safety code around the model, not how well any real model behaves.
Run: python3 -I test_system_c.py
"""
import argparse, io, json, os, re, shutil, subprocess, sys, tempfile, traceback, contextlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl
import system_a_keyword as A, system_b_hybrid as B, system_c_llm as C
from test_system_b import make_pages, setup

TESTS = []
def test(f): TESTS.append(f); return f

HELI = "Heliport means a facility designed to accommodate helicopter operations. Setbacks of fifty feet apply to hospital heliports only."
AIRTAXI = "Landing structures for electric air taxis that lift off vertically shall be located on a roof deck or ground pad approved by the zoning official."


def first_page(msgs, needle="Heliport"):
    """doc_id, page of the prompt page block that contains `needle` (the mock cites the page that really holds the text)."""
    for m in re.finditer(r'<page doc_id="([^"]+)" page=(\d+)[^>]*>(.*?)</page>', msgs[1]["content"], re.S):
        if needle.lower() in m.group(3).lower():
            return m.group(1), int(m.group(2))
    return "missing", 0


def reply(label="Found", cites=(), abstain=False, **kw):
    return json.dumps(dict(label=label, summary="synthetic", citations=[dict(doc_id=d, page=p, quote=q) for d, p, q in cites],
                           applicability=dict(applies_to="hospital heliports", conditions="synthetic", limits="synthetic"),
                           uncertainty=dict(level="low", reasons="synthetic"), abstain=abstain, abstain_reason=kw.get("why", "")))


def run_c(tmp, pages, juris, rows, fn, extra_ns=None):
    a = setup(tmp, pages, juris, rows)
    a.model = "mock"; a.trace = str(tmp / "trace.jsonl"); a.log_prompts = False; a.embedder = "lsa"
    n = len(list(tmp.glob("run*.json")))
    if n:      # C refuses to overwrite an existing output, so repeated runs inside one test use fresh names (assertions unchanged)
        a.out = str(tmp / f"run{n + 1}.json"); a.trace = str(tmp / f"trace{n + 1}.jsonl")
    return C.cmd_run(a, client=C.MockClient(fn), embedder=B.LSAEmbedder())


def one(tmp, special, fn, covered=True, superseded=None, rows=None, page_no=3, doc="syn_c"):
    pages = make_pages(doc, {page_no: special}, seed=11)
    j = dict(documents=[doc], coverage_verified=covered)
    if superseded: j["superseded_documents"] = superseded
    return run_c(tmp, pages, {"J": j}, rows or [("JJ-01", "J")], fn)["results"][0]


@test
def valid_verbatim_citation_gives_found(tmp):
    r = one(tmp, HELI, lambda m: reply("Found", [(*first_page(m), "Heliport means a facility designed to accommodate helicopter operations")]))
    assert r["label"] == "Found" and len(r["citations"]) == 1 and not r["rejected_citations"], r


@test
def fabricated_quote_is_rejected(tmp):
    r = one(tmp, HELI, lambda m: reply("Found", [(*first_page(m), "A vertiport is any pad approved by the mayor")]))
    assert r["label"] == "Needs review" and r["rejected_citations"] and not r["citations"], r


@test
def citation_to_unretrieved_page_is_rejected(tmp):
    r = one(tmp, HELI, lambda m: reply("Found", [("syn_other_jurisdiction", 1, "Heliport means a facility")]))
    assert r["label"] == "Needs review" and "not among the retrieved" in json.dumps(r["rejected_citations"]), r


@test
def malformed_json_needs_review(tmp):
    r = one(tmp, HELI, lambda m: "sorry, here is some prose, not json")
    assert r["label"] == "Needs review" and r["llm_error"], r


@test
def no_evidence_respects_coverage(tmp):
    f = lambda m: reply("NoEvidence")
    assert one(tmp, "", f, covered=True)["label"] == "Not found in reviewed scope"
    assert one(tmp, "", f, covered=False)["label"] == "Needs review"


@test
def model_abstention_is_honoured(tmp):
    r = one(tmp, HELI, lambda m: reply("Found", [(*first_page(m), "Heliport means a facility")], abstain=True, why="unclear"))
    assert r["label"] == "Needs review", r


@test
def superseded_only_evidence_needs_review(tmp):
    r = one(tmp, HELI, lambda m: reply("Found", [(*first_page(m), "Heliport means a facility")]), superseded=["syn_c"])
    assert r["label"] == "Needs review" and "superseded" in r["note"], r


@test
def table_only_evidence_needs_review(tmp):
    matrix = "Use P C - P C - P - C P - P C - " * 12 + "Heliport C - P -"
    r = one(tmp, matrix, lambda m: reply("Found", [(*first_page(m, "Use P C"), "Heliport C - P -")]))
    assert r["label"] == "Needs review" and "table" in r["note"], r


@test
def semantic_evidence_without_keyword_is_kept_and_tagged(tmp):
    r = one(tmp, AIRTAXI, lambda m: reply("Found", [(*first_page(m, "air taxis"), "electric air taxis that lift off vertically shall be located on a roof deck")]))
    assert r["label"] == "Found" and r["citations"][0]["evidence_without_keyword"] is True, r


@test
def no_secret_in_outputs_and_trace(tmp):
    os.environ["OPENROUTER_API_KEY"] = "TESTKEY-SHOULD-NEVER-APPEAR-123"
    try:
        one(tmp, HELI, lambda m: reply("Found", [(*first_page(m), "Heliport means a facility")]))
        blob = (tmp / "run.json").read_text() + (tmp / "trace.jsonl").read_text()
        assert "TESTKEY-SHOULD-NEVER-APPEAR-123" not in blob
    finally:
        del os.environ["OPENROUTER_API_KEY"]


@test
def missing_key_stops_before_any_call(tmp):
    os.environ.pop("OPENROUTER_API_KEY", None)
    try:
        C.OpenRouterClient("m"); assert False, "should have exited"
    except SystemExit as e:
        assert "OPENROUTER_API_KEY" in str(e)


BLOCK_DRIVER = """
import sys, runpy
blocked = sys.argv[1].split(",")
for m in blocked:
    sys.modules[m] = None              # makes `import m` raise ImportError whether or not m is installed on this host
sys.path.insert(0, sys.argv[2])
script = sys.argv[3]
sys.argv = [script] + sys.argv[4:]
runpy.run_path(script, run_name="__main__")
"""


def run_with_blocked(script, kind, blocked, tmp):
    out = tmp / ("o_" + script.replace(".py", "") + "_" + kind + ".json")
    here = str(Path(__file__).resolve().parent)
    p = subprocess.run([sys.executable, "-I", "-c", BLOCK_DRIVER, ",".join(blocked), here, str(Path(here) / script),
                        "run", "a", "b", "c", str(out), "--embedder", kind], capture_output=True, text=True)
    return p, out


@test
def a_and_b_are_untouched_and_neural_has_no_silent_fallback(tmp):
    assert A.spec_hash() == "bacf6bb739a3" and B.SPEC_VERSION == "B-v0.1"
    # Dependency unavailability is SIMULATED (module entries set to None), so the result does not depend on whether
    # fastembed / sentence-transformers happen to be installed on the machine running the test.
    for script in ("system_b_neural.py",):
        for kind, mods in (("fastembed", ["fastembed"]), ("st", ["sentence_transformers"])):
            p, out = run_with_blocked(script, kind, mods, tmp)
            text = p.stderr + p.stdout
            assert p.returncode != 0, f"{script}/{kind}: should have exited non-zero\n{text}"
            assert not out.exists(), f"{script}/{kind}: wrote an output file"
            assert "ImportError" in text or "ModuleNotFoundError" in text, f"{script}/{kind}: the simulated outage was not what failed\n{text}"
            assert "NOT substituted" in text, f"{script}/{kind}: missing the no-fallback message\n{text}"
            assert "lsa" not in out.name.lower() and not list(tmp.glob("*lsa*")), "an LSA output appeared"
    # the cached variant must behave the same way
    p, out = run_with_blocked("system_b_cached.py", "fastembed", ["fastembed"], tmp)
    text = p.stderr + p.stdout
    assert p.returncode != 0 and not out.exists() and "NOT substituted" in text and "Nothing was run" in text, text
    # frozen files untouched
    root = Path(__file__).resolve().parent.parent
    fz = root / "FROZEN_HASHES.txt"
    if fz.exists():
        import hashlib
        for line in fz.read_text().splitlines():
            h, rel = line.split(None, 1)
            assert hashlib.sha256((root / rel.strip()).read_bytes()).hexdigest() == h, f"frozen file changed: {rel}"


@test
def semantic_eval_refuses_without_gold_and_splits_keyword_free(tmp):
    pages = make_pages("syn_s", {2: HELI, 4: AIRTAXI}, seed=12)
    j = {"S": dict(documents=["syn_s"], coverage_verified=True)}
    a = setup(tmp, pages, j, [("SS-01", "S")])
    bres = B.cmd_run(a)                                    # B run (original queries)
    buf = io.StringIO()
    import eval_semantic as E
    with contextlib.redirect_stdout(buf):
        E.main(a.passages, a.annotations, a.out)
    assert "no semantic-evidence metrics computed" in buf.getvalue()
    wb = openpyxl.load_workbook(a.annotations); ws = wb["Annotation 20"]
    ws.cell(2, 5).value, ws.cell(2, 6).value, ws.cell(2, 7).value = "Found", "syn_s:4", "Reviewed"
    wb.save(a.annotations)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        E.main(a.passages, a.annotations, a.out)
    assert "keyword-free" in buf.getvalue(), buf.getvalue()


def main():
    ok = 0
    for f in TESTS:
        tmp = Path(tempfile.mkdtemp())
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                f(tmp)
            ok += 1; print(f"PASS  {f.__name__}")
        except Exception:
            print(f"FAIL  {f.__name__}"); traceback.print_exc()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{ok}/{len(TESTS)} passed (synthetic fixtures and a scripted mock model; NOT results)")
    sys.exit(0 if ok == len(TESTS) else 1)


if __name__ == "__main__":
    main()
