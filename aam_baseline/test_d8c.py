#!/usr/bin/env python3
"""Sprint D8C offline tests: spending safeguards (monkeypatched urlopen, NO network, fake key), probe set and criteria, pre-registration freeze,
retrieval-reuse verifier, comparison tool, mock/live separation, captured-PDF verifier, K-v2 swapped-value check.
ALL MODEL OUTPUTS ARE SYNTHETIC FIXTURES. Run from the repo root: python3 -I aam_baseline/test_d8c.py"""
import hashlib, io, json, os, shutil, subprocess, sys, tempfile, traceback, urllib.error, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "aam_baseline"
sys.path.insert(0, str(HERE))
os.environ["AAM_TEST"] = "1"
import system_c_llm as C
import system_c2_llm as S
import c2_checks as K
import c2_stage_test as T
import c2_probe_criteria as PC
import verify_retrieval_reuse as V
R = ROOT / "results"
TESTS = []
def t(f): TESTS.append(f); return f

class FakeResp:
    def __init__(self, body): self.b = json.dumps(body).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.b

def ok_body(usage=None, finish="stop"):
    b = dict(choices=[dict(message=dict(content="{}"), finish_reason=finish)], model="fake/model")
    if usage is not None: b["usage"] = usage
    return b

class Net:
    """Replaces urllib.request.urlopen and time.sleep for the duration of a test."""
    def __init__(self, script): self.script, self.calls = list(script), 0
    def __enter__(self):
        self.old = (urllib.request.urlopen, S.time.sleep)
        def fake(req, timeout=None):
            self.calls += 1; x = self.script.pop(0) if self.script else self.script_last
            self.script_last = x
            if isinstance(x, Exception): raise x
            return FakeResp(x)
        urllib.request.urlopen = fake; S.time.sleep = lambda s: None; return self
    def __exit__(self, *a): urllib.request.urlopen, S.time.sleep = self.old; return False

MSG = [dict(role="system", content="s"), dict(role="user", content="x" * 3000)]
def client(cap=0.05, req=50, tok=10 ** 7, out=100, pin=1.0, pout=10.0, margin=1.0):
    os.environ["OPENROUTER_API_KEY"] = "test-not-a-key"
    return S.OpenRouterClient2("fake/model", req, tok, out, cap, pin, pout, margin)

def http(code): return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(b""))

@t
def cost_bound_blocks_before_the_first_request():
    c = client(cap=0.0001)
    with Net([ok_body({"cost": 0.0})]) as n:
        try: c.complete(MSG); raise AssertionError("sent")
        except C.BudgetExhausted as e: assert "cost bound" in str(e)
        assert n.calls == 0 and c.http_requests == 0

@t
def missing_usage_keeps_the_worst_case_charge_and_stops_the_run():
    c = client(cap=0.05); est, w = c.worst_case_attempt(MSG)
    with Net([ok_body(None)]) as n:
        sent = 0
        try:
            for _ in range(100): c.complete(MSG); sent += 1
        except C.BudgetExhausted: pass
        assert sent == int(0.05 // w) and n.calls == sent, (sent, w)
    assert c.requests_without_usage == sent and c.upper_bound_spent >= sent * w * 0.999 and c.upper_bound_spent <= 0.05 + 1e-9
    assert c.snapshot()["cost_control"]["attempts_charged_worst_case"] == sent

@t
def reported_cost_replaces_the_worst_case_charge():
    c = client(cap=0.05); _, w = c.worst_case_attempt(MSG)
    with Net([ok_body({"prompt_tokens": 100, "completion_tokens": 10, "cost": 0.0002})]):
        for _ in range(5): c.complete(MSG)
    assert abs(c.upper_bound_spent - 0.001) < 1e-9 and c.upper_bound_spent < 5 * w and c.snapshot()["cost_control"]["attempts_charged_worst_case"] == 0

@t
def failed_attempts_and_retries_are_each_charged_and_counted():
    c = client(cap=0.05); _, w = c.worst_case_attempt(MSG)
    with Net([http(503), http(503), http(503)]) as n:
        try: c.complete(MSG); raise AssertionError("no error")
        except RuntimeError as e: assert "HTTP 503" in str(e)
        assert n.calls == 3
    s = c.snapshot()
    assert s["http_requests"] == 3 and s["http_failed"] == 3 and s["retries"] == 2 and abs(c.upper_bound_spent - 3 * w) < 1e-9

@t
def timeouts_are_charged_too():
    c = client(cap=0.05); _, w = c.worst_case_attempt(MSG)
    with Net([TimeoutError(), TimeoutError(), TimeoutError()]):
        try: c.complete(MSG)
        except RuntimeError: pass
    assert abs(c.upper_bound_spent - 3 * w) < 1e-9 and c.http_requests == 3

@t
def request_cap_counts_every_attempt_including_retries():
    c = client(cap=1.0, req=2)
    with Net([http(503), http(503), http(503)]) as n:
        try: c.complete(MSG); raise AssertionError("third attempt sent")
        except C.BudgetExhausted as e: assert "request cap" in str(e)
        assert n.calls == 2 and c.http_requests == 2

@t
def response_format_fallback_is_a_separate_charged_attempt():
    c = client(cap=1.0); _, w = c.worst_case_attempt(MSG)
    with Net([http(400), ok_body({"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.0001})]) as n:
        c.complete(MSG); assert n.calls == 2
    assert c.http_requests == 2 and abs(c.upper_bound_spent - (w + 0.0001)) < 1e-9

@t
def token_cap_blocks_before_sending():
    c = client(cap=1.0, tok=500, out=100)
    with Net([ok_body({})]) as n:
        try: c.complete(MSG); raise AssertionError("sent")
        except C.BudgetExhausted as e: assert "token cap" in str(e)
        assert n.calls == 0

@t
def underestimated_prompt_tokens_raise_the_estimate_for_later_attempts():
    c = client(cap=1.0); est0, _ = c.worst_case_attempt(MSG)
    with Net([ok_body({"prompt_tokens": est0 * 3, "completion_tokens": 5, "cost": 0.0001})]):
        c.complete(MSG)
    assert c.token_estimate_exceeded == 1 and c.est_scale > 3 and c.worst_case_attempt(MSG)[0] > est0 * 3

@t
def snapshot_does_not_claim_a_hard_cap_and_prices_are_mandatory():
    c = client(); k = c.snapshot()["cost_control"]
    assert "NOT a provider-side hard cap" in k["kind"] and k["price_margin"] == 1.0
    for bad in (dict(pin=0), dict(pout=-1), dict(cap=0), dict(margin=0.5)):
        try: client(**bad); raise AssertionError(f"accepted {bad}")
        except SystemExit: pass

@t
def cli_run_refuses_without_prices_or_cap_and_writes_nothing():
    d = Path(tempfile.mkdtemp()); out = d / "run_C2_x.json"
    base = [sys.executable, str(HERE / "system_c2_llm.py"), "run", str(R / "passages.jsonl"), str(R / "juris.json"), str(R / "annotations_run1.xlsx"), str(out),
            "--retrieval-from", str(R / "run_C.json"), "--model", "m", "--confirm-live-spend"]
    for extra in ([], ["--max-cost-usd", "0.1"], ["--max-cost-usd", "0.1", "--price-in-per-m", "0.3"]):
        r = subprocess.run(base + extra, capture_output=True, text=True, env=dict(os.environ, OPENROUTER_API_KEY="fake"))
        assert r.returncode != 0 and not out.exists()

@t
def prompt_and_schema_hash_unchanged_by_d8c():
    assert S.prompt_hash() == "88607d9a79a4" and S.SPEC_VERSION == "C-v0.2"

@t
def probe_set_is_complete_unique_and_covers_the_requested_behaviours():
    d, ps = T.load_probes(); ids = [p["id"] for p in ps]
    assert len(ids) == 20 and len(set(ids)) == 20 and all(p["criterion"] in PC.REGISTRY for p in ps)
    assert [p["original"] for p in ps[:10]] == [f"P{i}" for i in range(1, 11)]
    names = " ".join(ids).lower()
    for k in ("claim_level", "dependency", "modality", "negation", "numeric", "swapped", "semantic", "missing_cross", "table"): assert k in names, k
    for p in ps: assert p["pages"] and p["expect"] and p["mock_good"]

def run_all(kind):
    d, ps = T.load_probes(); client_ = C.MockClient(T.mock_fn(kind), max_requests=40); return {p["id"]: T.run_probe(client_, p, d["doc_meta"]) for p in ps}

@t
def scripted_good_answers_pass_every_criterion():
    res = run_all("good"); bad = {k: v["detail"] for k, v in res.items() if not v["passed"]}
    assert not bad, bad

@t
def scripted_bad_answers_fail_the_expected_probes_and_validators_catch_wording_changes():
    res = run_all("bad")
    for k in ("P02", "P03", "P04", "P05", "P08", "P09", "P10", "P11", "P12", "P18"):
        r = next(v for i, v in res.items() if i.startswith("C2-" + k)); assert not r["passed"], (k, r["detail"])
    for k in ("P13", "P14", "P15", "P16"):                                  # model changed the wording; the validator flagged it
        r = next(v for i, v in res.items() if i.startswith("C2-" + k)); assert r["passed"] and "flagged=True" in r["detail"] and "preserved wording=False" in r["detail"], (k, r["detail"])

@t
def unparseable_model_output_is_infrastructure_not_a_pass():
    res = run_all("badjson"); assert all(v["infra_error"] and not v["passed"] for v in res.values())

@t
def criteria_only_see_validated_fields_not_model_confidence():
    src = (HERE / "c2_probe_criteria.py").read_text(); assert "confidence" not in src and "semantic_entailment" not in src

@t
def freeze_detects_any_change_and_a_missing_file():
    d = Path(tempfile.mkdtemp()); (d / "a.txt").write_text("x"); fz = d / "F.txt"
    fz.write_text(hashlib.sha256(b"x").hexdigest() + "  a.txt\n"); assert T.verify_prereg(fz, d) == []
    (d / "a.txt").write_text("y"); assert T.verify_prereg(fz, d) == ["CHANGED a.txt"]
    (d / "a.txt").unlink(); assert T.verify_prereg(fz, d) == ["missing a.txt"]; assert T.verify_prereg(d / "none.txt", d)

@t
def real_freeze_file_matches_current_files():
    assert T.verify_prereg() == [], T.verify_prereg()

@t
def live_stage_stops_before_any_request_without_confirmation_or_with_mock_names():
    d = Path(tempfile.mkdtemp()); env = dict(os.environ, OPENROUTER_API_KEY="fake")
    r = subprocess.run([sys.executable, str(HERE / "c2_stage_test.py"), "canary", "--model", "fake/m", "--out-dir", str(d), "--max-cost-usd", "0.01", "--price-in-per-m", "0.3", "--price-out-per-m", "2.5"], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and not list(d.iterdir()), r.stderr
    r = subprocess.run([sys.executable, str(HERE / "c2_stage_test.py"), "canary", "--model", "MOCK", "--out-dir", str(d / "c2_mock"), "--confirm-live-spend", "--max-cost-usd", "0.01", "--price-in-per-m", "0.3", "--price-out-per-m", "2.5"], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and not (d / "c2_mock" / "probes_C2_CANARY_MOCK.json").exists()

@t
def mock_probes_must_live_in_a_c2_mock_folder_and_are_marked_synthetic():
    d = Path(tempfile.mkdtemp()); env = dict(os.environ, AAM_TEST="1")
    r = subprocess.run([sys.executable, str(HERE / "c2_stage_test.py"), "mock-probes", "--mock", "good", "--out-dir", str(d)], capture_output=True, text=True, env=env)
    assert r.returncode != 0 and not list(d.iterdir())
    r = subprocess.run([sys.executable, str(HERE / "c2_stage_test.py"), "mock-probes", "--mock", "good", "--out-dir", str(d / "c2_mock")], capture_output=True, text=True, env=env)
    doc = json.load(open(d / "c2_mock" / "probes_C2_MOCK-good.json")); assert doc["synthetic"] and "SYNTHETIC" in doc["synthetic_notice"] and r.returncode == 0 and doc["passed"] == "20/20"
    r = subprocess.run([sys.executable, str(HERE / "c2_stage_test.py"), "mock-probes", "--mock", "good", "--out-dir", str(d / "c2_mock")], capture_output=True, text=True, env=env)
    assert r.returncode != 0                                              # never overwritten

@t
def run_module_separates_mock_and_live_names():
    d = Path(tempfile.mkdtemp())
    for bad_args in ((C.MockClient(S.mock_model), "run_C2_real.json"), (None, "run_C2_MOCK_x.json")):
        import argparse
        a = argparse.Namespace(passages=str(R / "passages.jsonl"), juris=str(R / "juris.json"), annotations=str(R / "annotations_run1.xlsx"), out=str(d / bad_args[1]), trace=None, embedder=None,
                               retrieval_from=str(R / "run_C.json"), k=5, no_cache=False, cache_dir=None, model="m", confirm_live_spend=True, max_cost_usd=0.1, max_requests=3, max_total_tokens=1000,
                               max_output_tokens=100, price_in_per_m=0.3, price_out_per_m=2.5, price_margin=1.3)
        try: S.cmd_run(a, client=bad_args[0]); raise AssertionError("accepted")
        except SystemExit: pass
        assert not (d / bad_args[1]).exists()

def mock_run(d):
    import argparse
    a = argparse.Namespace(passages=str(R / "passages.jsonl"), juris=str(R / "juris.json"), annotations=str(R / "annotations_run1.xlsx"), out=str(d / "run_C2_MOCK_d8c.json"), trace=str(d / "trace_C2_MOCK_d8c.jsonl"),
                           embedder=None, retrieval_from=str(R / "run_C.json"), k=5, no_cache=False, cache_dir=None)
    return S.cmd_run(a, client=C.MockClient(S.mock_model)), a.out

@t
def mock_run_is_labelled_synthetic_everywhere():
    d = Path(tempfile.mkdtemp()); run, out = mock_run(d)
    assert run["synthetic"] and "SYNTHETIC" in run["synthetic_notice"] and all(r.get("synthetic") for r in run["results"] if r.get("hits"))
    ui = subprocess.run([sys.executable, str(HERE / "build_review_ui_v4.py"), str(R), str(d / "v4_MOCK.html"), "--c2", out], capture_output=True, text=True); assert ui.returncode == 0, ui.stderr
    h = (d / "v4_MOCK.html").read_text(); assert "SYNTHETIC / MOCK DATA" in h and "synthbanner" in h
    dom = subprocess.run(["node", str(HERE / "ui_v4_dom_check.js"), str(d / "v4_MOCK.html")], capture_output=True, text=True); assert dom.returncode == 0, dom.stderr
    assert json.loads(dom.stdout)["banner"]["text"].startswith("SYNTHETIC / MOCK DATA")

@t
def retrieval_reuse_verifier_passes_on_identical_and_records_each_difference():
    d = Path(tempfile.mkdtemp()); run, out = mock_run(d); passages = [json.loads(l) for l in open(R / "passages.jsonl") if l.strip()]
    src, b2 = json.load(open(R / "run_C.json")), json.load(open(R / "run_B2_bge.json"))
    diffs, _, nq, nh = V.compare(run, src, b2, passages); assert diffs == [] and nq == 10 and nh == 50
    bad = json.loads(json.dumps(run)); q = next(r for r in bad["results"] if r["hits"]); q["hits"][0], q["hits"][1] = q["hits"][1], q["hits"][0]
    kinds = {x["kind"] for x in V.compare(bad, src, b2, passages)[0]}; assert "ordered_pages" in kinds
    bad = json.loads(json.dumps(run)); q = next(r for r in bad["results"] if r["hits"]); q["hits"][0]["text_sha256"] = "0" * 64
    assert "page_text_hash" in {x["kind"] for x in V.compare(bad, src, b2, passages)[0]}
    bad = json.loads(json.dumps(run)); bad["inputs"]["passages_sha256"] = "0" * 64
    assert "passages_sha256_mismatch" in {x["kind"] for x in V.compare(bad, src, b2, passages)[0]}
    bad = json.loads(json.dumps(run)); bad["results"] = bad["results"][1:] + bad["results"][:1]
    assert "question_ids_or_order" in {x["kind"] for x in V.compare(bad, src, b2, passages)[0]}

@t
def every_c2_hit_carries_the_page_text_hash_of_the_stored_passage():
    d = Path(tempfile.mkdtemp()); run, _ = mock_run(d); byk = {(p["doc_id"], p["page"]): p for p in (json.loads(l) for l in open(R / "passages.jsonl") if l.strip())}
    n = 0
    for r in run["results"]:
        for h in r["hits"]: assert h["text_sha256"] == hashlib.sha256(byk[(h["doc_id"], h["page"])]["text"].encode()).hexdigest(); n += 1
    assert n == 50

@t
def comparison_tool_counts_outcomes_labels_synthetic_and_refuses_bad_names():
    d = Path(tempfile.mkdtemp()); run, out = mock_run(d); o = d / "cmp_MOCK.json"
    base = [sys.executable, str(HERE / "compare_c01_c02.py"), "--c1", str(R / "run_C.json"), "--c2", out, "--c1-trace", str(R / "trace_C.jsonl"), "--revalidation", str(R / "revalidation_Qv1_C.json")]
    r = subprocess.run(base + ["--out", str(o)], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    rep = json.load(open(o)); a = rep["aggregate"]
    assert rep["synthetic"] and a["questions"] == 10 and a["c1"]["citations_valid_qv1"] == 27 and a["c2"]["claims"] == len(sum([x["claims"] for x in run["results"] if x.get("claims")], []))
    assert a["c1_acceptance_recorded"]["denominator"] == 31 and any("not an evaluation" in c for c in rep["caveats"]) and any("not_checked" in c for c in rep["caveats"])
    assert subprocess.run(base + ["--out", str(d / "cmp_real.json")], capture_output=True, text=True).returncode != 0 and not (d / "cmp_real.json").exists()
    assert subprocess.run(base + ["--out", str(o)], capture_output=True, text=True).returncode != 0

@t
def captured_pdf_verifier_matches_only_the_exact_hash_and_never_overwrites():
    d = Path(tempfile.mkdtemp()); f = d / "a.pdf"; f.write_bytes(b"%PDF fake"); h = hashlib.sha256(b"%PDF fake").hexdigest()
    r = subprocess.run([sys.executable, str(HERE / "verify_captured_pdf.py"), str(f), "--expected", h], capture_output=True, text=True); assert r.returncode == 0 and "MATCH" in r.stdout
    r = subprocess.run([sys.executable, str(HERE / "verify_captured_pdf.py"), str(f), "--expected", "0" * 64], capture_output=True, text=True); assert r.returncode == 1 and "NOT the captured PDF" in r.stdout
    rec = ROOT / "captured/pbc_article4/Article4.pdf"
    if rec.exists(): assert hashlib.sha256(rec.read_bytes()).hexdigest() == "3fc0558093bac76116300bdb84c07757b0404c5d77a118f5dc360b72feb2b951"

@t
def k_v2_flags_swapped_values_in_either_order_and_not_correct_pairs():
    q = "The minimum setback is 50 feet from a residential lot line and 100 feet from a school"
    codes = lambda c: {f["code"] for f in K.check_numbers(c, [q])}
    assert "possible_swapped_values" in codes("The minimum setback from a school is 50 feet and from a residential lot line 100 feet.")
    assert "possible_swapped_values" in codes("The setback is 100 feet from a residential lot line and 50 feet from a school.")
    assert "possible_swapped_values" not in codes("The setback is 50 feet from a residential lot line and 100 feet from a school.")
    assert "possible_swapped_values" not in codes("The minimum setback from a school is 100 feet.")
    assert K.CHECKS_VERSION == "K-v2"

@t
def annotator_package_is_allowlist_only_blank_and_refuses_leaks():
    d = Path(tempfile.mkdtemp()); pdf = ROOT / "captured/pbc_article4/Article4.pdf"
    q = d / "q.csv"; q.write_text("ID,Jurisdiction,Question\nU-01,Palm Beach,What is the minimum lot size for a hospital heliport?\n")
    base = [sys.executable, str(HERE / "make_annotator_package.py")]
    if pdf.exists():
        r = subprocess.run(base + ["--questions", str(q), "--pdf", str(pdf), "--out", str(d / "pkg")], capture_output=True, text=True); assert r.returncode == 0, r.stderr
        names = sorted(x.name for x in (d / "pkg").iterdir()); assert names == ["ANNOTATION_INSTRUCTIONS.md", "Article4.pdf", "MANIFEST.json", "gold_template_blank.csv", "questions.csv"], names
        rows = list(__import__("csv").reader(open(d / "pkg" / "gold_template_blank.csv"))); assert all(c == "" for c in rows[1][3:]) and len(rows) == 2
        assert subprocess.run(base + ["--questions", str(q), "--pdf", str(pdf), "--out", str(d / "pkg")], capture_output=True, text=True).returncode != 0
    outside = d / "a.pdf"; outside.write_bytes(b"%PDF")
    assert subprocess.run(base + ["--questions", str(q), "--pdf", str(outside), "--out", str(d / "p2")], capture_output=True, text=True).returncode != 0
    q2 = d / "q2.csv"; q2.write_text("ID,Jurisdiction,Question,Gold label\nU-01,Palm Beach,x?,Found\n")
    assert subprocess.run(base + ["--questions", str(q2), "--pdf", str(pdf), "--out", str(d / "p3")], capture_output=True, text=True).returncode != 0
    q3 = d / "q3.csv"; q3.write_text("ID,Jurisdiction,Question\nU-01,Palm Beach,What did Gemini say about vertiports?\n")
    assert subprocess.run(base + ["--questions", str(q3), "--pdf", str(pdf), "--out", str(d / "p4")], capture_output=True, text=True).returncode != 0 and not (d / "p4").exists()

@t
def historical_files_are_unchanged():
    r = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True); assert r.returncode == 0 and r.stdout.count(": OK") == 6

def main():
    bad = 0
    for i, f in enumerate(TESTS, 1):
        try: f(); print(f"ok   {i:2d} {f.__name__}")
        except Exception: bad += 1; print(f"FAIL {i:2d} {f.__name__}"); traceback.print_exc()
    print(f"\n{len(TESTS) - bad}/{len(TESTS)} D8C tests passed (synthetic fixtures, monkeypatched network, NO real request; NOT results)"); sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
