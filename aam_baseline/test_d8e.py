#!/usr/bin/env python3
"""Sprint D8E offline regression tests: one or more tests for every execution failure observed in the D8D Dev-10 run, plus run status, exit status,
retry policy, HTTP 402 stop, unsent records, denominators, and frozen/historical file integrity.
All clients are test doubles or have a faked transport: NO network, NO paid request. Outputs are synthetic and are not results.
Run from the repo root: python3 -I aam_baseline/test_d8e.py"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, traceback, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "aam_baseline"
sys.path.insert(0, str(HERE))
import c2_exec_v2 as E
import compare_exec_v2 as CMP
import system_c2_llm as S
import system_c_llm as C
R = ROOT / "results"
TESTS = []
def t(f): TESTS.append(f); return f

TRUNC = '{"label":"Found","claims":[{"id":"c1","kind":"rule","text":"Heliports may be'            # cut off mid-string: not valid JSON
USAGE = lambda ct, pt=5000, **kw: dict(prompt_tokens=pt, completion_tokens=ct, completion_tokens_details=dict(reasoning_tokens=0), **kw)
def http(code): return urllib.error.HTTPError("http://test.invalid", code, "x", {}, None)
def ok_resp(msgs, ct=300): return E.Response(S.mock_model(msgs), USAGE(ct), "mock-synthetic", "stop")
def trunc_resp(ct=1590, fin="length"): return E.Response(TRUNC, USAGE(ct), "mock-synthetic", fin)

class Seq:
    """Behaviour per HTTP request, in order: 'ok', 'trunc', 'bad' (invalid JSON, finish stop), an HTTPError, an Exception, or a Response."""
    def __init__(self, *b): self.b = list(b); self.n = 0
    def __call__(self, msgs, mt):
        x = self.b[self.n] if self.n < len(self.b) else "ok"; self.n += 1
        if x == "ok": return ok_resp(msgs)
        if x == "trunc": return trunc_resp()
        if x == "bad": return E.Response("not json at all", USAGE(12), "mock-synthetic", "stop")
        return x

def args(d, **kw):
    base = dict(passages=str(R / "passages.jsonl"), juris=str(R / "juris.json"), annotations=str(R / "annotations_run1.xlsx"), out=str(d / "run_C2_MOCK_e2.json"),
                trace=str(d / "trace_C2_MOCK_e2.jsonl"), embedder=None, retrieval_from=str(R / "run_C.json"), k=5, no_cache=False, cache_dir=None)
    base.update(kw); return argparse.Namespace(**base)

def run(behaviours, policy_kw=None, **kw):
    d = Path(tempfile.mkdtemp()); client = E.ScriptedClient(fn=Seq(*behaviours), **(policy_kw or {}))
    return E.cmd_run(args(d, **kw), client=client), client, d

def an(client, behaviours, policy=None):
    client.fn = Seq(*behaviours)
    return E.analyse2(client, "T-01", "Q?", [dict(doc_id="d", page=1, text="Heliports are allowed.")], {}, policy or E.RetryPolicy())

# ---------------------------------------------------------------- D8D failure 1: truncated output retried identically
@t
def truncated_response_is_not_retried_with_identical_settings():
    c = E.ScriptedClient(); r = an(c, ["trunc", "ok"])
    assert r["status"] == E.Q_TRUNCATED and c.http_requests == 1 and c.max_tokens_seen == [1600], (r["status"], c.http_requests)
    assert r["info"]["finish_reasons"] == ["length"] and "not retried with identical settings" in r["err"]

@t
def truncation_is_detected_from_completion_tokens_when_finish_reason_is_missing():
    c = E.ScriptedClient(); r = an(c, [E.Response(TRUNC, USAGE(1580), "m", None), "ok"])
    assert r["status"] == E.Q_TRUNCATED and c.http_requests == 1
    c = E.ScriptedClient(); r = an(c, [E.Response("{broken", USAGE(40), "m", None), "ok"])     # short invalid output without finish_reason: not proven truncated
    assert r["out"] is not None and c.http_requests == 2

@t
def escalation_retry_uses_a_strictly_larger_cap_and_happens_at_most_once():
    pol = E.RetryPolicy(on_truncation="escalate-once", escalate_to=4096)
    c = E.ScriptedClient(); r = an(c, ["trunc", "ok"], pol)
    assert r["out"] is not None and c.max_tokens_seen == [1600, 4096] and r["info"]["escalated"] and r["info"]["finish_reasons"] == ["length", "stop"]
    c = E.ScriptedClient(); r = an(c, ["trunc", "trunc", "ok"], pol)
    assert r["status"] == E.Q_TRUNCATED and c.http_requests == 2 and c.max_tokens_seen == [1600, 4096], c.max_tokens_seen
    c = E.ScriptedClient(); r = an(c, ["trunc", "ok"], E.RetryPolicy(on_truncation="escalate-once", escalate_to=1600))     # not larger: no retry, never identical
    assert r["status"] == E.Q_TRUNCATED and c.http_requests == 1
    for bad in (dict(on_truncation="escalate-once"), dict(on_truncation="again"), dict(max_logical_calls=0)):
        try: E.RetryPolicy(**bad); raise AssertionError(bad)
        except SystemExit: pass

@t
def invalid_json_without_truncation_gets_one_bounded_retry_only():
    c = E.ScriptedClient(); r = an(c, ["bad", "bad", "ok"])
    assert r["status"] == E.Q_INVALID and c.http_requests == 2
    c = E.ScriptedClient(); assert an(c, ["bad", "ok"])["out"] is not None and c.http_requests == 2
    c = E.ScriptedClient(); assert an(c, ["bad", "ok"], E.RetryPolicy(invalid_json_retries=0))["status"] == E.Q_INVALID and c.http_requests == 1
    c = E.ScriptedClient(); assert an(c, ["bad", "ok"], E.RetryPolicy(max_logical_calls=1))["status"] == E.Q_INVALID and c.http_requests == 1

@t
def default_policy_text_forbids_identical_retry_of_truncation():
    d = E.RetryPolicy().describe(); assert d["identical_retry_of_truncation"] == "never" and d["on_truncation"] == "none" and d["max_logical_calls_per_question"] == 2

@t
def parsed_output_with_finish_length_is_flagged_not_silently_accepted():
    c = E.ScriptedClient(); good = json.dumps(dict(label="NoEvidence", claims=[], citations=[], abstain=True, abstain_reason="synthetic"))
    r = an(c, [E.Response(good, USAGE(1600), "m", "length")])
    assert r["out"] is not None and any("finish_reason was 'length'" in n for n in r["info"]["notes"])

# ---------------------------------------------------------------- D8D failure 2: requests continued after HTTP 402
@t
def http_402_stops_the_run_and_every_remaining_question_is_recorded_unsent():
    run_, c, d = run(["ok", "ok", http(402), "ok", "ok", "ok"])
    ex = run_["exec"]
    assert c.http_requests == 3 and c.halted["http_status"] == 402, (c.http_requests, c.halted)
    assert run_["run_status"] == E.RUN_BUDGET and run_["exit_code"] == 3 and ex["halt"]["kind"] == "payment_required" and ex["halt"]["at_question"] == "PBC-03"
    assert ex["status_counts"][E.Q_ANSWERED] + ex["status_counts"][E.Q_ABSTAINED] == 2 and ex["status_counts"][E.Q_HTTP] == 1 and ex["status_counts"][E.Q_UNSENT] == 7
    assert [u["id"] for u in ex["unsent"]] == [f"PBC-{i:02d}" for i in range(4, 11)] and all("HTTP 402" in u["reason"] for u in ex["unsent"])
    assert ex["denominator"] == 10 and ex["status_counts"][E.Q_NO_CORPUS] == 20

@t
def an_already_halted_client_refuses_further_requests():
    c = E.ScriptedClient(fn=Seq(http(402), "ok")); r = an(c, [http(402), "ok"])
    assert r["status"] == E.Q_HTTP and r["halt"]["http_status"] == 402 and c.http_requests == 1
    r2 = E.analyse2(c, "T-02", "Q?", [dict(doc_id="d", page=1, text="x")], {}, E.RetryPolicy())
    assert r2["status"] == E.Q_HTTP and c.http_requests == 1, "a request was sent after HTTP 402"

@t
def authorisation_failure_aborts_the_run_and_is_never_retried():
    run_, c, d = run([http(401), "ok"]); assert c.http_requests == 1 and run_["run_status"] == E.RUN_ABORTED and run_["exit_code"] == 4
    assert run_["exec"]["halt"]["kind"] == "authorisation"

@t
def request_cap_exhaustion_is_budget_exhausted_with_unsent_recorded_and_exit_3():
    run_, c, d = run(["ok"] * 10, policy_kw=dict(max_requests=2))
    ex = run_["exec"]; assert c.http_requests == 2 and run_["run_status"] == E.RUN_BUDGET and run_["exit_code"] == 3
    assert ex["status_counts"][E.Q_UNSENT] == 8 and ex["denominator"] == 10 and "request cap" in ex["halt"]["reason"] and len(ex["unsent"]) == 8

# ---------------------------------------------------------------- D8D failure 3: exit status 0 on an incomplete run
@t
def incomplete_run_has_status_incomplete_and_nonzero_exit_and_does_not_retry():
    run_, c, d = run(["ok", "trunc", "ok", "ok"])
    assert c.http_requests == 10, c.http_requests                         # one request per question: no wasted retry of the truncated one
    assert run_["run_status"] == E.RUN_INCOMPLETE and run_["exit_code"] == 2 and run_["exec"]["halt"] is None
    assert run_["exec"]["status_counts"][E.Q_TRUNCATED] == 1

@t
def only_a_run_where_every_selected_question_finished_is_complete_and_exits_zero():
    run_, c, d = run(["ok"] * 10)
    assert run_["run_status"] == E.RUN_COMPLETE and run_["exit_code"] == 0 and run_["exec"]["denominator"] == 10
    ex = run_["exec"]; assert ex["status_counts"][E.Q_ANSWERED] + ex["status_counts"][E.Q_ABSTAINED] == 10

@t
def abstention_counts_as_finished_but_is_reported_separately():
    counts = {s: 0 for s in E.ALL_Q_STATUSES}; counts[E.Q_ANSWERED], counts[E.Q_ABSTAINED] = 3, 1
    assert E.run_status(counts, 4, None) == E.RUN_COMPLETE
    counts[E.Q_TRUNCATED] = 1; assert E.run_status(counts, 5, None) == E.RUN_INCOMPLETE
    assert E.run_status(counts, 5, dict(kind="budget", reason="x")) == E.RUN_BUDGET
    assert E.run_status(counts, 5, None, aborted=True) == E.RUN_ABORTED
    assert E.run_status({s: 0 for s in E.ALL_Q_STATUSES}, 0, None) == E.RUN_INCOMPLETE       # nothing selected is not "complete"

@t
def an_unexpected_error_marks_the_output_aborted_with_exit_4_and_no_results():
    d = Path(tempfile.mkdtemp()); a = args(d)
    def boom(msgs, mt): raise ValueError("synthetic failure")
    seq = Seq("ok", "ok")
    def fn(msgs, mt): return seq(msgs, mt) if seq.n < 2 else boom(msgs, mt)
    try: E.cmd_run(a, client=E.ScriptedClient(fn=fn)); raise AssertionError("expected ValueError")
    except ValueError: pass
    j = json.load(open(a.out)); assert j["run_status"] == "aborted" and j["exit_code"] == 4 and j["completed_question_ids"] == ["PBC-01", "PBC-02"] and "results" not in j

@t
def main_returns_the_run_exit_status_and_an_exception_exits_4():
    d = Path(tempfile.mkdtemp()); (d / "c2_mock").mkdir()
    base = [str(R / "passages.jsonl"), str(R / "juris.json"), str(R / "annotations_run1.xlsx")]
    orig = E.ScriptedClient
    try:
        E.ScriptedClient = lambda fn=None, **kw: orig(fn=Seq("ok", "trunc"))
        rc = E.main(["mock-run"] + base + [str(d / "c2_mock" / "run_C2_MOCK_a.json"), "--retrieval-from", str(R / "run_C.json")]); assert rc == 2, rc
        E.ScriptedClient = orig
        rc = E.main(["mock-run"] + base + [str(d / "c2_mock" / "run_C2_MOCK_b.json"), "--retrieval-from", str(R / "run_C.json")]); assert rc == 0, rc
    finally:
        E.ScriptedClient = orig
    p = subprocess.run([sys.executable, "-I", str(HERE / "c2_exec_v2.py"), "mock-run", str(d / "missing.jsonl"), str(R / "juris.json"), str(R / "annotations_run1.xlsx"),
                        str(d / "c2_mock" / "run_C2_MOCK_c.json"), "--retrieval-from", str(R / "run_C.json")], capture_output=True, text=True)
    assert p.returncode == 4 and "ABORTED" in p.stderr, (p.returncode, p.stderr[-300:])

# ---------------------------------------------------------------- denominators and unsent records
@t
def every_question_has_exactly_one_status_and_counts_cover_all_30_rows():
    run_, c, d = run(["ok", "trunc", http(402)])
    ex = run_["exec"]; assert sum(ex["status_counts"].values()) == 30 == len(run_["results"]) and all(r["exec"]["status"] in E.ALL_Q_STATUSES for r in run_["results"])
    assert ex["denominator"] == 10 and ex["status_counts"][E.Q_NO_CORPUS] == 20

@t
def only_selects_questions_and_lists_the_rest_as_not_selected():
    run_, c, d = run(["ok"], only="PBC-03")
    ex = run_["exec"]; assert c.http_requests == 1 and ex["denominator"] == 1 and ex["status_counts"][E.Q_NOT_SELECTED] == 29 and ex["only"] == ["PBC-03"]
    assert run_["run_status"] == E.RUN_COMPLETE and [r["id"] for r in run_["results"] if r["exec"]["status"] == E.Q_ANSWERED] == ["PBC-03"]
    try: run(["ok"], only="PBC-99"); raise AssertionError("unknown ID accepted")
    except SystemExit: pass

@t
def comparison_never_shrinks_the_denominator_for_failures():
    run_, c, d = run(["ok", "trunc", http(402)])
    rep = CMP.build(json.load(open(R / "run_C.json")), run_)
    assert rep["denominator"] == 10 and rep["status_counts"]["unsent"] == 7 and rep["status_counts"]["http_failed"] == 1 and rep["status_counts"]["truncated"] == 1
    assert rep["incompleteness_banner"].startswith("INCOMPLETE") and "1 truncated" in rep["incompleteness_banner"] and "7 unsent" in rep["incompleteness_banner"]
    assert rep["c01_questions_in_denominator"] == 10 and "accuracy" in rep["no_accuracy_claim"].lower() and not rep["statuses_derived_from_legacy_fields"]
    md = CMP.markdown(rep, "t"); assert "Denominator = 10" in md and "truncated" in md and "unsent" in md

@t
def legacy_d8d_run_is_classified_with_every_failure_visible_and_inference_labelled():
    p = R / "c2" / "run_C2_dev10_google_gemini-2.5-flash.json"
    if not p.exists(): return
    rep = CMP.build(json.load(open(R / "run_C.json")), json.load(open(p)), CMP.load_trace(R / "c2" / "trace_C2_dev10_google_gemini-2.5-flash.jsonl"))
    c = rep["status_counts"]; assert (c["answered"], c["abstained"], c["truncated"], c["http_failed"], c["unsent"], c["no_corpus"]) == (2, 1, 4, 1, 2, 20), c
    assert rep["denominator"] == 10 and rep["incompleteness_banner"].startswith("INCOMPLETE: 3 of 10") and rep["statuses_derived_from_legacy_fields"]
    assert all("INFERRED" in x["c02_status_detail"] for x in rep["per_question"] if x["c02_status"] == "truncated")
    assert "not recorded" in rep["run_status"]

# ---------------------------------------------------------------- the real client with a faked transport
def live_client(**kw):
    os.environ["OPENROUTER_API_KEY"] = "test-key-not-real"
    c = E.ExecClient("test/model", kw.pop("max_requests", 20), 10**6, kw.pop("cap", 1600), kw.pop("max_cost", 5.0), 0.3, 2.5, 1.3, **kw)
    c.sent = []; c._sleep = lambda s: c.sent.append(("sleep", s)); return c

def reply(content="{}", fin="stop", usage=None, extra=None):
    d = dict(choices=[dict(message=dict(content=content), finish_reason=fin)], usage=usage or USAGE(10), model="test/model"); d.update(extra or {}); return d

MSG = [dict(role="system", content="s"), dict(role="user", content="u" * 300)]

@t
def real_client_stops_on_402_and_never_sends_again():
    c = live_client(); n = []
    def send(body): n.append(body); raise http(402)
    c._send = send
    try: c.complete_ex(MSG); raise AssertionError("no HaltRun")
    except E.HaltRun as h: assert h.http_status == 402 and h.kind == "payment_required"
    try: c.complete_ex(MSG); raise AssertionError("no HaltRun on 2nd call")
    except E.HaltRun: pass
    assert len(n) == 1 and c.http_requests == 1 and c.halted["http_status"] == 402 and c.attempt_log[0]["http_status"] == 402

@t
def provider_error_text_is_recorded_for_http_failures_with_the_key_redacted():
    import io
    c = live_client(); body = io.BytesIO(b'{"error":{"message":"Insufficient credits for key test-key-not-real"}}')
    c._send = lambda b: (_ for _ in ()).throw(urllib.error.HTTPError("http://x", 402, "x", {}, body))
    try: c.complete_ex(MSG); raise AssertionError
    except E.HaltRun: pass
    d = c.attempt_log[0]["error_detail"]; assert "Insufficient credits" in d and "test-key-not-real" not in d and "[redacted]" in d
    c = live_client(); c._send = lambda b: (_ for _ in ()).throw(http(402))                   # unreadable body: recorded as unavailable (None)
    try: c.complete_ex(MSG)
    except E.HaltRun: pass
    assert c.attempt_log[0]["error_detail"] is None

@t
def real_client_transient_errors_get_one_bounded_retry_then_fail():
    c = live_client(); seq = [http(429), reply()]; c._send = lambda b: (_ for _ in ()).throw(seq.pop(0)) if isinstance(seq[0], Exception) else seq.pop(0)
    r = c.complete_ex(MSG); assert r.http_status == 200 and c.http_requests == 2 and ("sleep", 1) in c.sent
    c = live_client(); c._send = lambda b: (_ for _ in ()).throw(http(503))
    try: c.complete_ex(MSG); raise AssertionError
    except E.ProviderError as e: assert e.http_status == 503 and c.http_requests == 2          # 1 try + 1 retry (transient_retries=1)
    c = live_client(transient_retries=0); c._send = lambda b: (_ for _ in ()).throw(http(503))
    try: c.complete_ex(MSG); raise AssertionError
    except E.ProviderError: assert c.http_requests == 1

@t
def real_client_timeout_is_counted_and_error_text_never_contains_the_key():
    c = live_client(); c._send = lambda b: (_ for _ in ()).throw(TimeoutError("secret test-key-not-real"))
    try: c.complete_ex(MSG); raise AssertionError
    except E.ProviderError as e: assert "test-key-not-real" not in str(e) and str(e) == "TimeoutError" and c.http_failed == 2

@t
def real_client_drops_response_format_once_and_remembers():
    c = live_client(); bodies = []
    def send(b):
        bodies.append(dict(b))
        if "response_format" in b: raise http(400)
        return reply()
    c._send = send; c.complete_ex(MSG); c.complete_ex(MSG)
    assert "response_format" in bodies[0] and "response_format" not in bodies[1] and "response_format" not in bodies[2] and len(bodies) == 3

@t
def real_client_missing_choices_and_missing_finish_reason_do_not_crash():
    c = live_client(); c._send = lambda b: {"usage": {}}; r = c.complete_ex(MSG)
    assert r.content == "" and r.finish_reason is None and c.requests_without_usage == 1
    c._send = lambda b: {"choices": [{"message": {"content": None}}], "usage": USAGE(5)}; assert c.complete_ex(MSG).content == ""

@t
def real_client_request_cap_blocks_before_sending():
    c = live_client(max_requests=1); sent = []; c._send = lambda b: (sent.append(1), reply())[1]
    c.complete_ex(MSG)
    try: c.complete_ex(MSG); raise AssertionError
    except C.BudgetExhausted: assert len(sent) == 1

@t
def real_client_charges_the_escalated_cap_to_the_cost_bound_and_logs_every_attempt():
    c1, c2 = live_client(), live_client(); c1._send = c2._send = lambda b: reply(usage=dict(prompt_tokens=100, completion_tokens=10))    # no cost reported: worst case stays charged
    c1.complete_ex(MSG, max_tokens=1600); c2.complete_ex(MSG, max_tokens=4096)
    est = len(json.dumps(MSG)) // 3 + 1
    assert abs(c1.upper_bound_spent - (est * 0.3 + 1600 * 2.5) / 1e6 * 1.3) < 1e-9 and abs(c2.upper_bound_spent - (est * 0.3 + 4096 * 2.5) / 1e6 * 1.3) < 1e-9
    assert c2.attempt_log[0]["max_tokens"] == 4096 and c2.max_output_tokens == 1600 and c2.snapshot()["caps"]["max_output_tokens"] == 1600

@t
def per_attempt_log_marks_unavailable_fields_as_none_never_zero():
    assert E.usage_fields({}) == dict(prompt_tokens=None, completion_tokens=None, reasoning_tokens=None, cached_tokens=None, cost_usd=None)
    f = E.usage_fields(dict(prompt_tokens=7, completion_tokens=9, completion_tokens_details=dict(reasoning_tokens=0), prompt_tokens_details=dict(cached_tokens=3), cost=0.001))
    assert f == dict(prompt_tokens=7, completion_tokens=9, reasoning_tokens=0, cached_tokens=3, cost_usd=0.001)
    assert E.usage_fields(dict(completion_tokens="9", completion_tokens_details="x"))["completion_tokens"] is None
    c = live_client(); c._send = lambda b: reply(usage=dict(prompt_tokens=1, completion_tokens=2)); c.complete_ex(MSG)
    assert c.attempt_log[0]["reasoning_tokens"] is None and c.attempt_log[0]["finish_reason"] == "stop"

# ---------------------------------------------------------------- live guards
def live_args(d, **kw):
    base = dict(args(d, out=str(d / "run_C2_E2_test.json"), trace=str(d / "trace_C2_E2_test.jsonl")).__dict__)
    base.update(model="test/model", confirm_live_spend=True, max_cost_usd=0.01, price_in_per_m=0.3, price_out_per_m=2.5, price_margin=1.3, max_requests=5,
                max_total_tokens=150000, max_output_tokens=4096, only="PBC-03"); base.update(kw); return argparse.Namespace(**base)

@t
def planned_worst_case_above_the_cost_limit_refuses_before_any_request_or_output():
    d = Path(tempfile.mkdtemp()); a = live_args(d); orig = E.verify_freeze; E.verify_freeze = lambda *x, **k: []
    try: E.cmd_run(a); raise AssertionError("ran")
    except SystemExit as e: assert "planned worst case" in str(e) and "Nothing was run" in str(e)
    finally: E.verify_freeze = orig
    assert not Path(a.out).exists() and not Path(a.trace).exists()

@t
def live_run_needs_confirm_flag_and_a_matching_freeze():
    d = Path(tempfile.mkdtemp()); orig = E.verify_freeze; E.verify_freeze = lambda *x, **k: []
    try: E.cmd_run(live_args(d, confirm_live_spend=False, max_cost_usd=5.0)); raise AssertionError
    except SystemExit as e: assert "--confirm-live-spend" in str(e)
    finally: E.verify_freeze = orig
    E.verify_freeze = lambda *x, **k: ["CHANGED aam_baseline/c2_checks.py"]
    try: E.cmd_run(live_args(d, max_cost_usd=5.0)); raise AssertionError
    except SystemExit as e: assert "frozen files do not match" in str(e)
    finally: E.verify_freeze = orig

@t
def verify_freeze_detects_changed_and_missing_files_and_real_freeze_is_clean():
    d = Path(tempfile.mkdtemp()); (d / "f.txt").write_text("a")
    (d / "FROZEN_C2_PREREG.txt").write_text("0" * 64 + "  f.txt\n" + hashlib.sha256(b"zz").hexdigest() + "  gone.txt\n")
    bad = E.verify_freeze(d); assert "CHANGED f.txt" in bad and "missing gone.txt" in bad and any("FROZEN_C2E_EXEC.txt is missing" in b for b in bad)
    assert E.verify_freeze() == [], E.verify_freeze()

@t
def planned_worst_case_counts_every_permitted_logical_call_at_its_largest_cap():
    est, pin, pout, m = 9000, 0.3, 2.5, 1.3
    one = lambda cap: (est * pin + cap * pout) / 1e6 * m
    assert abs(E.planned_worst_case(est, 4096, E.RetryPolicy(), pin, pout, m) - 2 * one(4096)) < 1e-12
    assert abs(E.planned_worst_case(est, 1600, E.RetryPolicy(on_truncation="escalate-once", escalate_to=4096), pin, pout, m) - (one(1600) + one(4096))) < 1e-12
    assert abs(E.planned_worst_case(est, 4096, E.RetryPolicy(max_logical_calls=1), pin, pout, m) - one(4096)) < 1e-12

# ---------------------------------------------------------------- preservation
@t
def research_layer_is_unchanged_prompt_schema_and_all_frozen_hashes():
    assert S.SPEC_VERSION == "C-v0.2" and S.prompt_hash() == "88607d9a79a4"
    for line in (ROOT / "FROZEN_C2_PREREG.txt").read_text().splitlines():
        if len(line.split()) == 2 and len(line.split()[0]) == 64:
            h, rel = line.split(); assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == h, rel
    for line in (ROOT / "FROZEN_HASHES.txt").read_text().splitlines():
        if len(line.split()) >= 2 and len(line.split()[0]) == 64:
            h, rel = line.split(None, 1); assert hashlib.sha256((ROOT / rel.strip().lstrip("*")).read_bytes()).hexdigest() == h, rel
    import c2_checks as K, quote_match as Q, xref_index as X
    assert K.CHECKS_VERSION and Q.QM_VERSION and X.XREF_VERSION

@t
def archived_d8c_execution_layer_is_byte_identical_to_the_frozen_originals():
    a = HERE / "archive" / "c2_exec_v1_D8C"
    for n in ("system_c2_llm.py", "c2_stage_test.py", "compare_c01_c02.py"):
        assert (a / n).read_bytes() == (HERE / n).read_bytes() or n == "compare_c01_c02.py", n
    for line in (a / "MANIFEST.sha256").read_text().splitlines():
        h, n = line.split(); assert hashlib.sha256((a / n).read_bytes()).hexdigest() == h, n

@t
def historical_outputs_probe_set_and_annotation_workbook_are_untouched():
    for rel, pre in (("results/c2/run_C2_dev10_google_gemini-2.5-flash.json", "50645a65"), ("results/c2/probes_C2_google_gemini-2.5-flash.json", "a921d842"),
                     ("results/annotations_run1.xlsx", "99ab92b4df3bb523")):
        p = ROOT / rel
        if p.exists(): assert hashlib.sha256(p.read_bytes()).hexdigest().startswith(pre), rel
    assert hashlib.sha256((R / "annotations_run1.xlsx").read_bytes()).hexdigest() == "99ab92b4df3bb523d2c45b635cb25d1279440a3b8e483e9387e7b1b887e4ff6a"

@t
def a_new_run_cannot_overwrite_a_historical_output():
    d = Path(tempfile.mkdtemp()); a = args(d, out=str(R / "c2" / "run_C2_dev10_google_gemini-2.5-flash.json"))
    before = hashlib.sha256(Path(a.out).read_bytes()).hexdigest() if Path(a.out).exists() else None
    try: E.cmd_run(a, client=E.ScriptedClient(fn=Seq("ok"))); raise AssertionError("overwrote")
    except SystemExit as e: assert "already exists" in str(e) or "MOCK" in str(e)
    if before: assert hashlib.sha256(Path(a.out).read_bytes()).hexdigest() == before

@t
def mock_outputs_stay_labelled_synthetic():
    run_, c, d = run(["ok"] * 10)
    assert run_["synthetic"] and "SYNTHETIC" in run_["synthetic_notice"] and run_["exec_version"] == "E-v2" and run_["spec_hash"] == "88607d9a79a4"
    try: E.cmd_run(args(Path(tempfile.mkdtemp()), out="run_C2_MOCK_x.json"), client=None); raise AssertionError
    except SystemExit: pass

if __name__ == "__main__":
    fails = 0
    for f in TESTS:
        try: f(); print("PASS ", f.__name__)
        except Exception as e:
            fails += 1; print("FAIL ", f.__name__, "->", repr(e)[:300]); traceback.print_exc(limit=3)
    print(f"\n{len(TESTS) - fails}/{len(TESTS)} D8E tests passed (test doubles and faked transport, NO network, NO paid request; NOT results)")
    sys.exit(1 if fails else 0)
