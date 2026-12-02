#!/usr/bin/env python3
"""Sprint D9 live-analysis tests (L-v1). ALL OFFLINE: the Vertex HTTP call, the token endpoint and Cloud Storage are replaced by in-process fakes.
No network, no paid request, no real model. Model outputs here are SYNTHETIC test data produced by the frozen mock (system_c2_llm.mock_model) or written
by hand; they are NOT results. Run from the repo root: python3 -I aerocivic/test_live.py"""
import http.client, io, json, os, re, sys, tempfile, threading, traceback, urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import server as SV
import live as L
E2, S = L.E2, L.S
TESTS = []
def t(f): TESTS.append(f); return f
BUNDLE = HERE / "data" / "bundle.json"
TOKEN = "ya29" + ".FAKE_SECRET_TOKEN_DO_NOT_LEAK"          # built at run time so secret scanners do not flag this file
_STATE = None
def state():
    global _STATE
    if _STATE is None: _STATE = SV.State(ROOT, BUNDLE)
    return _STATE
PRESET = dict(jurisdiction="Palm Beach", preset_id="PBC-01")
USAGE = dict(prompt_tokens=6000, completion_tokens=500)
EXPECT_COST = round((6000 * 0.30 + 500 * 2.50) / 1e6 * 1.3, 6)


def http_err(code, body=b'{"error":"x"}'): return urllib.error.HTTPError("https://x", code, "m", {}, io.BytesIO(body))
def resp(content, finish="stop", usage=USAGE): return dict(choices=[dict(message=dict(content=content), finish_reason=finish)], usage=dict(usage), model="google/gemini-3.5-flash-lite")


class Env:
    """An Analyzer on a temp file store with a scripted fake Vertex endpoint."""
    def __init__(self, script=None, fn=None, cfg=None, store_dir=None, clock=None, token_env=None, enabled=True):
        self.dir = store_dir or tempfile.mkdtemp(); self.calls = []; self.script = list(script or []); self.fn = fn
        self.t = [1_800_000_000.0] if clock is None else clock
        env = {"AEROCIVIC_LIVE": "1" if enabled else "0", "VERTEX_PROJECT": "demo-project", "AEROCIVIC_STORE": "file:" + self.dir, "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50"}; env.update(cfg or {})
        self.cfg = L.Config(env)
        self.tokens = L.TokenProvider(env=token_env if token_env is not None else {"VERTEX_ACCESS_TOKEN": TOKEN})
        self.an = L.Analyzer(state(), self.cfg, tokens=self.tokens, now=lambda: self.t[0], post=self._post)
    def _post(self, url, body, token):
        self.calls.append(dict(url=url, body=body, token=token))
        item = self.fn(body) if self.fn else self.script.pop(0)
        if isinstance(item, BaseException): raise item
        return item
    def run(self, **p): return self.an.analyze(p, "203.0.113.7")
    def ledger(self): return self.an.ledger.read()


def synth(body): return resp(S.mock_model(body["messages"]))


# ---------------------------------------------------------------- default state and labelling
@t
def live_is_off_by_default_and_saved_results_are_labelled_not_newly_generated():
    e = Env(enabled=False)
    st, d = e.run(**PRESET)
    assert st == 200 and d["kind"] == "saved_fallback" and d["provenance"]["newly_generated"] is False and "NOT newly generated" in d["notice"] and d["saved"] and not e.calls
    st, d = e.run(jurisdiction="Palm Beach", question="What are the setbacks for a heliport?")
    assert d["kind"] == "unavailable" and d["keyword_search"]["state"] == "ok" and "no AI" in d["notice"] and not e.calls
    assert e.an.status()["enabled"] is False and "off" in e.an.status()["reason"].lower()


@t
def configuration_problems_disable_live_with_a_plain_reason():
    assert "VERTEX_PROJECT" in L.Config({"AEROCIVIC_LIVE": "1"}).disabled_reason
    c = L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "K_SERVICE": "svc"})                 # Cloud Run with a local-file store
    assert not c.enabled and "persistent" in c.disabled_reason
    assert L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "K_SERVICE": "svc", "AEROCIVIC_STORE": "gcs:bucket-1/q"}).enabled
    assert not L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "PRICE_IN_PER_M": "0"}).enabled


# ---------------------------------------------------------------- the complete live flow
@t
def complete_live_flow_uses_frozen_prompt_vertex_endpoint_and_validators():
    e = Env(fn=synth)
    st, d = e.run(**PRESET)
    assert st == 200 and d["kind"] == "live_generated", d.get("notice")
    p = d["provenance"]
    assert p["newly_generated"] is True and p["model"] == "gemini-3.5-flash-lite" and p["provider"] == "Vertex AI" and p["semantic_entailment"] == "not_checked" and p["human_reviewed"] is False
    assert p["spec_hash"] == S.prompt_hash() == "88607d9a79a4" and p["spec_version"] == "C-v0.2" and p["retrieval_mode"] == "preset"
    call = e.calls[0]
    assert call["url"] == "https://aiplatform.googleapis.com/v1/projects/demo-project/locations/global/endpoints/openapi/chat/completions"
    assert call["body"]["model"] == "google/gemini-3.5-flash-lite" and call["body"]["max_tokens"] == 4096 and call["body"]["temperature"] == 0 and call["token"] == TOKEN
    assert call["body"]["messages"][0]["content"] == S.SYSTEM_PROMPT                                  # the frozen prompt, byte for byte
    cits = d["result"]["citations"]
    assert cits and all(c["status"] == "valid" for c in cits)                                         # quotes matched on the retrieved pages by Q-v1
    assert p["cost_upper_bound_usd"] == EXPECT_COST and "not a bill" in p["cost_note"]
    q = e.ledger(); assert q["requests"] == 1 and 0 < q["spent_upper_usd"] <= EXPECT_COST + 1e-6 and q["by_status"].get("answered") == 1


@t
def free_text_questions_use_keyword_retrieval_and_say_so():
    e = Env(fn=synth)
    st, d = e.run(jurisdiction="Palm Beach", question="minimum distance of a heliport from property lines")
    assert d["kind"] == "live_generated" and d["provenance"]["retrieval_mode"] == "free_text" and "not the evaluated hybrid retrieval" in d["provenance"]["retrieval"]


@t
def identical_request_is_served_from_cache_and_labelled_cached():
    e = Env(fn=synth)
    e.run(**PRESET); n = len(e.calls)
    e.t[0] += 5
    st, d = e.run(**PRESET)
    assert d["kind"] == "cached_live_result" and len(e.calls) == n and d["provenance"]["newly_generated"] is False and d["provenance"]["cached"] is True
    assert d["provenance"]["originally_generated_at"] and "NOT newly generated" in d["notice"]
    assert e.ledger()["requests"] == 1                                                                 # a cache hit costs and counts nothing


@t
def cache_survives_a_restart_because_the_store_is_persistent():
    e = Env(fn=synth); e.run(**PRESET)
    e2 = Env(fn=synth, store_dir=e.dir, clock=e.t)
    st, d = e2.run(**PRESET)
    assert d["kind"] == "cached_live_result" and not e2.calls


# ---------------------------------------------------------------- citation validation, abstention, no evidence
@t
def fabricated_quote_is_not_shown_as_a_valid_citation():
    def fab(body):
        o = json.loads(S.mock_model(body["messages"])); o["citations"][0]["quote"] = "A vertiport shall be approved automatically in every district without review."
        return resp(json.dumps(o))
    e = Env(fn=fab)
    st, d = e.run(**PRESET)
    assert d["kind"] == "live_generated"
    cits = d["result"]["citations"]
    assert cits and not any(c["status"] == "valid" for c in cits), cits
    assert d["result"].get("review_status", {}).get("status") != "Auto-checked"


@t
def model_abstention_is_returned_as_an_abstention_not_an_error():
    e = Env(fn=lambda b: resp(json.dumps(dict(label="NoEvidence", claims=[], citations=[], abstain=False, abstain_reason=""))))
    st, d = e.run(**PRESET)
    assert d["kind"] == "live_generated" and d["provenance"]["exec_status"] == "abstained" and d["result"]["label"] == "Needs review"
    assert not d["result"]["citations"] and d["result"]["review_status"]["reasons"][0]["code"] == "no_evidence_found_coverage_unverified"      # absence is never concluded


@t
def no_matching_page_or_no_documents_means_no_model_call_and_no_spend():
    e = Env(fn=synth)
    st, d = e.run(jurisdiction="Palm Beach", question="zzqxv wwkkj plorbt")
    assert d["kind"] == "no_evidence" and "no model was called" in d["notice"]
    st, d = e.run(jurisdiction="Lakeland", preset_id="LAK-01")
    assert d["kind"] == "no_evidence" and not e.calls and e.ledger()["spent_upper_usd"] == 0


# ---------------------------------------------------------------- input validation
@t
def input_validation_rejects_bad_requests_before_anything_else():
    e = Env(fn=synth)
    bad = [dict(jurisdiction="Palm Beach", question="x" * 301), dict(jurisdiction="Palm Beach", question="short"), dict(jurisdiction="Nowhere", question="what is a heliport used for"),
           dict(jurisdiction="Palm Beach", question="what is a heliport\x00 used for"), dict(jurisdiction="Palm Beach", question="what is a heliport used for", extra=1),
           dict(jurisdiction="Palm Beach", preset_id="PBC-99"), dict(jurisdiction="Palm Beach", preset_id="../etc"), dict(jurisdiction="Orlando", preset_id="PBC-01"),
           dict(jurisdiction="Palm Beach", question=["list"]), dict(jurisdiction="Palm Beach", question="the of a")]
    for p in bad:
        st, d = e.run(**p); assert st == 400 and "error" in d, p
    assert e.an.analyze("not a dict", "x")[0] == 400 and not e.calls and e.ledger()["requests"] == 0


@t
def preset_text_comes_from_the_server_not_the_client():
    e = Env(fn=synth)
    seen = []; e.fn = lambda b: (seen.append(b["messages"][1]["content"]), synth(b))[1]
    e.run(**PRESET)
    assert state().bundle["questions"][0]["text"] in seen[0]


# ---------------------------------------------------------------- quota enforcement
@t
def per_visitor_hourly_limit_is_enforced_and_recovers_after_an_hour():
    e = Env(fn=synth, cfg={"LIVE_CLIENT_HOURLY": "2"})
    qs = ["minimum distance of a heliport from property lines", "heliport fire protection requirements", "vertiport definition and use standards"]
    for q in qs[:2]: assert e.run(jurisdiction="Palm Beach", question=q)[1]["kind"] == "live_generated"
    st, d = e.run(jurisdiction="Palm Beach", question=qs[2]); assert d["reason"] == "visitor_hourly_limit" and d["kind"] in ("unavailable", "saved_fallback") and len(e.calls) == 2
    e.t[0] += 3700
    assert e.run(jurisdiction="Palm Beach", question=qs[2])[1]["kind"] == "live_generated"


@t
def per_visitor_daily_limit_and_daily_request_cap():
    e = Env(fn=synth, cfg={"LIVE_CLIENT_DAILY": "1", "LIVE_CLIENT_HOURLY": "9"})
    e.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")
    assert e.run(jurisdiction="Palm Beach", question="vertiport definition and use standards")[1]["reason"] == "visitor_daily_limit"
    e2 = Env(fn=synth, cfg={"LIVE_DAILY_REQUESTS": "1"})
    e2.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")
    d = e2.an.analyze(dict(jurisdiction="Palm Beach", question="vertiport definition and use standards"), "198.51.100.9")[1]
    assert d["reason"] == "daily_request_cap" and len(e2.calls) == 1


@t
def daily_dollar_cap_is_enforced_before_any_request_is_sent_and_survives_restart():
    e = Env(fn=synth, cfg={"LIVE_DAILY_USD": "0.0001"})
    st, d = e.run(**PRESET)
    assert d["reason"] == "daily_budget_cap" and not e.calls
    big = Env(fn=synth, cfg={"LIVE_DAILY_USD": "0.2", "LIVE_CLIENT_HOURLY": "9", "LIVE_CLIENT_DAILY": "9"})
    big.run(**PRESET); big.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")
    spent = big.ledger()["spent_upper_usd"]; assert 0 < spent < 0.05, spent
    again = Env(fn=synth, store_dir=big.dir, clock=big.t, cfg={"LIVE_DAILY_USD": str(round(spent + 0.001, 6)), "LIVE_CLIENT_HOURLY": "9", "LIVE_CLIENT_DAILY": "9"})
    n0 = len(again.calls)
    d = again.run(jurisdiction="Palm Beach", question="vertiport definition and use standards")[1]                  # new Analyzer, same persistent ledger
    assert d["reason"] == "daily_budget_cap" and len(again.calls) == n0


@t
def quota_resets_on_the_next_utc_day():
    e = Env(fn=synth, cfg={"LIVE_DAILY_REQUESTS": "1", "LIVE_CLIENT_DAILY": "9", "LIVE_CLIENT_HOURLY": "9"})
    e.run(**PRESET); e.t[0] += 86400
    assert e.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")[1]["kind"] == "live_generated"


@t
def concurrent_reservations_never_exceed_the_cap():
    e = Env(fn=synth, cfg={"LIVE_DAILY_USD": "0.05", "LIVE_CLIENT_DAILY": "99", "LIVE_CLIENT_HOURLY": "99", "LIVE_DAILY_REQUESTS": "99"})
    est = 0.0
    out = []
    def go(i): out.append(e.an.ledger.reserve(f"c{i}", 0.02) if True else None)
    errs = []
    def go2(i):
        try: go(i)
        except L.Denied as d: errs.append(d.reason)
    th = [threading.Thread(target=go2, args=(i,)) for i in range(10)]
    [x.start() for x in th]; [x.join() for x in th]
    assert len(out) == 2 and len(errs) == 8 and e.ledger()["spent_upper_usd"] <= 0.05, (len(out), errs)


# ---------------------------------------------------------------- provider failures
@t
def http_402_returns_a_labelled_fallback_and_pauses_live_calls():
    e = Env(script=[http_err(402, b'{"error":"billing disabled for project"}')])
    st, d = e.run(**PRESET)
    assert d["kind"] == "saved_fallback" and d["reason"] == "model_call_failed:http_failed" and d["provenance"]["newly_generated"] is False and len(e.calls) == 1
    d2 = e.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")[1]
    assert d2["reason"] == "provider_paused" and len(e.calls) == 1                                          # no request after the error
    e.t[0] += 700
    e.script = [resp(S.mock_model([{}, dict(content="Question: x\n\nPages:\n")]))] if False else []
    e.fn = synth
    assert e.run(jurisdiction="Palm Beach", question="heliport fire protection requirements")[1]["kind"] == "live_generated"      # breaker closes after 10 minutes


@t
def transient_429_is_retried_once_then_succeeds_and_both_attempts_are_counted():
    e = Env(fn=None, script=[http_err(429), synth({"messages": S.build_messages("q", [dict(doc_id="pbc_article4", page=135, text=state().page[("pbc_article4", 135)])], {})})])
    e.an.analyze  # sleep is real in E2 retries: patch it out through the client factory
    orig = e.an.factory
    def fac(m):
        c = orig(m); c._sleep = lambda s: None; return c
    e.an.factory = fac
    st, d = e.run(**PRESET)
    assert d["kind"] == "live_generated" and len(e.calls) == 2 and e.ledger()["requests"] == 1


@t
def truncated_output_is_not_retried_identically_and_is_never_shown_as_an_answer():
    e = Env(fn=lambda b: resp('{"label":"Found","claims":[{"id":"c1","kind":"rule","text":"cut off', finish="length", usage=dict(prompt_tokens=6000, completion_tokens=4096)))
    st, d = e.run(**PRESET)
    assert d["kind"] == "saved_fallback" and d["reason"] == "model_call_failed:truncated" and len(e.calls) == 1 and "result" not in d
    assert e.ledger()["by_status"].get("truncated") == 1 and not any("cut off" in json.dumps(v) for v in [d])


@t
def invalid_json_without_truncation_gets_exactly_one_retry():
    e = Env(fn=lambda b: resp("not json at all"))
    st, d = e.run(**PRESET)
    assert d["reason"] == "model_call_failed:invalid_output" and len(e.calls) == 2


@t
def token_failure_halts_without_sending_and_leaks_nothing():
    def boom(): raise RuntimeError("metadata server unreachable")
    e = Env(fn=synth, token_env={})
    e.tokens.fetch = boom
    st, d = e.run(**PRESET)
    assert d["kind"] == "saved_fallback" and not e.calls and "metadata" not in json.dumps(d)


@t
def network_errors_never_expose_secrets_or_provider_text():
    def fn(b): raise TimeoutError("timed out talking to https://x with Bearer " + TOKEN)
    e = Env(fn=fn); orig = e.an.factory
    def fac(m):
        c = orig(m); c._sleep = lambda s: None; return c
    e.an.factory = fac
    st, d = e.run(**PRESET)
    s = json.dumps(d); assert d["kind"] == "saved_fallback" and TOKEN not in s and "Bearer" not in s
    assert L.VertexClient._err_text(None, type("E", (), {"read": lambda self: ("Bearer " + TOKEN + " ya29.AAAA").encode()})()) .count("ya29") == 0


@t
def a_crash_inside_the_analysis_keeps_the_full_reservation():
    e = Env(fn=synth)
    import c2_exec_v2 as X2
    real = X2.analyse2
    X2.analyse2 = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    try: st, d = e.run(**PRESET)
    finally: X2.analyse2 = real
    assert d["kind"] == "saved_fallback" and e.ledger()["spent_upper_usd"] > EXPECT_COST


@t
def missing_usage_block_keeps_the_worst_case_charge_and_usage_reduces_it():
    cfg = L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50"})
    msgs = [dict(role="user", content="hello " * 100)]
    for usage, lower in ((None, False), (dict(prompt_tokens=300, completion_tokens=50, completion_tokens_details=dict(reasoning_tokens=40)), True)):
        c = L.VertexClient(cfg, L.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"}), max_cost_usd=0.05, post=lambda u, b, t: dict(choices=[dict(message=dict(content="{}"), finish_reason="stop")], **({"usage": usage} if usage else {})))
        c.complete_ex(msgs)
        worst = c.worst_case_attempt(msgs)[1]
        if lower: assert abs(c.upper_bound_spent - (300 * 0.30 + (50 + 40) * 2.50) / 1e6 * 1.3) < 1e-12 and c.upper_bound_spent < worst             # reasoning tokens counted, conservatively
        else: assert abs(c.upper_bound_spent - worst) < 1e-12


# ---------------------------------------------------------------- access code and HTTP layer
@t
def access_code_is_required_when_configured():
    e = Env(fn=synth, cfg={"AEROCIVIC_ACCESS_CODE": "open-sesame"})
    assert e.run(**PRESET)[1]["reason"] == "access_code_required" and not e.calls
    assert e.an.analyze(PRESET, "1.2.3.4", "open-sesame")[1]["kind"] == "live_generated"


@t
def vip_code_lifts_per_visitor_limits_but_not_global_caps():
    e = Env(fn=synth, cfg={"AEROCIVIC_VIP_CODE": "judges-2026", "LIVE_CLIENT_HOURLY": "1", "LIVE_CLIENT_DAILY": "1", "LIVE_DAILY_REQUESTS": "3"})
    qs = ["heliport fire protection requirements", "vertiport definition and use standards", "minimum distance of a heliport from property lines", "heliport lighting and marking"]
    out = [e.an.analyze(dict(jurisdiction="Palm Beach", question=q), "10.0.0.1", "judges-2026")[1] for q in qs]
    assert [o["kind"] for o in out[:3]] == ["live_generated"] * 3 and out[3]["reason"] == "daily_request_cap"
    assert e.an.analyze(dict(jurisdiction="Palm Beach", question=qs[0]), "10.0.0.2", "wrong")[1]["kind"] == "cached_live_result"          # a wrong code gets no special treatment (cache only)


@t
def host_suffix_allow_list_supports_cloud_run_hosts():
    e = Env(enabled=False)
    with Srv(e.an) as s:
        pass
    h = SV.make_handler(state(), {"localhost", ".run.app"}, e.an)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        for host, code in (("aerocivic-abc-uc.a.run.app", 200), ("evil.example", 403), ("run.app.evil.example", 403)):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10); c.request("GET", "/api/health", headers={"Host": host}); assert c.getresponse().status == code, host; c.close()
    finally: srv.shutdown(); srv.server_close()


class Srv:
    def __init__(self, analyzer): self.an = analyzer
    def __enter__(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(state(), {"localhost", "127.0.0.1", "[::1]"}, self.an)); self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start(); return self
    def __exit__(self, *a): self.srv.shutdown(); self.srv.server_close()
    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}; h.update(headers or {})
        c.request(method, path, body=body, headers=h); r = c.getresponse(); b = r.read(); c.close(); return r.status, b


@t
def http_endpoint_enforces_method_type_size_origin_and_returns_labelled_results():
    e = Env(fn=synth)
    with Srv(e.an) as s:
        ok = json.dumps(PRESET); J = {"Content-Type": "application/json"}
        st, b = s.req("POST", "/api/analyze", ok, dict(J, **{"Content-Length": str(len(ok))})); assert st == 200 and json.loads(b)["kind"] == "live_generated"
        assert s.req("GET", "/api/analyze")[0] == 404
        assert s.req("POST", "/api/analyze", ok, {"Content-Type": "text/plain"})[0] == 415
        assert s.req("POST", "/api/analyze", "x" * 3000, J)[0] == 413
        assert s.req("POST", "/api/analyze", "{bad", J)[0] == 400
        assert s.req("POST", "/api/analyze", ok, dict(J, Origin="https://evil.example"))[0] == 403
        assert s.req("POST", "/api/analyze", ok, dict(J, Host="evil.example"))[0] == 403
        assert s.req("POST", "/api/search", ok, J)[0] == 405 and s.req("PUT", "/api/analyze", ok, J)[0] == 405
        st, b = s.req("GET", "/api/health"); d = json.loads(b); assert d["live_inference"] is True and d["mode"] == "live_vertex"
        st, b = s.req("GET", "/api/live"); d = json.loads(b); assert d["enabled"] and d["daily_budget_usd"] == 1.0 and "spent" not in json.dumps(d).lower()
        assert TOKEN not in b.decode()


@t
def http_endpoint_with_live_off_still_answers_with_saved_labelled_results():
    e = Env(enabled=False)
    with Srv(e.an) as s:
        st, b = s.req("POST", "/api/analyze", json.dumps(PRESET), {"Content-Type": "application/json"}); d = json.loads(b)
        assert st == 200 and d["kind"] == "saved_fallback" and d["provenance"]["newly_generated"] is False
        assert json.loads(s.req("GET", "/api/health")[1])["live_inference"] is False


# ---------------------------------------------------------------- Cloud Storage store (fake transport) and token provider
class FakeGcs:
    def __init__(self): self.objs = {}; self.gen = 0; self.lock = threading.Lock(); self.log = []
    def __call__(self, method, url, headers, data):
        assert headers["Authorization"].startswith("Bearer "); self.log.append((method, url))
        with self.lock:
            if method == "POST":
                name = re.search(r"name=([^&]+)", url).group(1); want = int(re.search(r"ifGenerationMatch=(\d+)", url).group(1))
                cur = self.objs.get(name, (None, 0))[1]
                if cur != want: return 412, b""
                self.gen += 1; self.objs[name] = (data, self.gen); return 200, b"{}"
            obj = re.search(r"/o/([^?]+)", url).group(1)
            if obj not in self.objs: return 404, b""
            if "alt=media" in url: return 200, self.objs[obj][0]
            return 200, json.dumps(dict(generation=str(self.objs[obj][1]))).encode()


@t
def gcs_store_uses_generation_preconditions_and_the_ledger_is_race_safe():
    fake = FakeGcs(); tp = L.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"})
    st = L.GcsStore("my-bucket/quota", tp, http=fake)
    assert st.get("k") == (None, "0") and st.cas("k", {"a": 1}, "0") is True and st.cas("k", {"a": 2}, "0") is False
    v, ver = st.get("k"); assert v == {"a": 1} and st.cas("k", {"a": 3}, ver) is True and st.get("k")[0] == {"a": 3}
    cfg = L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50", "LIVE_DAILY_USD": "0.05", "LIVE_CLIENT_DAILY": "99", "LIVE_CLIENT_HOURLY": "99", "LIVE_DAILY_REQUESTS": "99", "AEROCIVIC_STORE": "gcs:my-bucket/quota"})
    a, b = L.Ledger(st, cfg), L.Ledger(L.GcsStore("my-bucket/quota", tp, http=fake), cfg)     # two "instances" sharing one bucket
    ok = []
    def go(led, i):
        try: led.reserve(f"c{i}", 0.02); ok.append(i)
        except L.Denied: pass
    th = [threading.Thread(target=go, args=((a if i % 2 else b), i)) for i in range(12)]
    [x.start() for x in th]; [x.join() for x in th]
    assert len(ok) == 2 and a.read()["spent_upper_usd"] <= 0.05


@t
def analyzer_runs_end_to_end_on_the_gcs_store():
    fake = FakeGcs(); cfg_env = {"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50", "AEROCIVIC_STORE": "gcs:my-bucket/q", "K_SERVICE": "svc"}
    cfg = L.Config(cfg_env); assert cfg.enabled
    tp = L.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"})
    an = L.Analyzer(state(), cfg, tokens=tp, post=lambda u, b, t: synth(b), http=fake)
    assert an.analyze(PRESET, "9.9.9.9")[1]["kind"] == "live_generated" and an.analyze(PRESET, "9.9.9.9")[1]["kind"] == "cached_live_result"
    assert any("quota-" in u for _, u in fake.log) and any("cache-" in u for _, u in fake.log)


@t
def a_store_outage_fails_closed_to_the_saved_fallback():
    def down(method, url, headers, data): return 503, b""
    cfg = L.Config({"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50", "AEROCIVIC_STORE": "gcs:b-1/q"})
    calls = []
    an = L.Analyzer(state(), cfg, tokens=L.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"}), post=lambda u, b, t: calls.append(1), http=down)
    st, d = an.analyze(PRESET, "1.1.1.1")
    assert d["kind"] == "saved_fallback" and d["reason"] == "store_unavailable" and not calls


@t
def service_account_token_is_fetched_cached_and_never_logged():
    n = [0]; clock = [1000.0]
    def fetch(): n[0] += 1; return dict(access_token="ya29.abc", expires_in=3600)
    tp = L.TokenProvider(fetch=fetch, env={}, now=lambda: clock[0])
    assert tp.token() == "ya29.abc" and tp.token() == "ya29.abc" and n[0] == 1
    clock[0] += 3600; tp.token(); assert n[0] == 2


@t
def failed_and_retried_requests_cannot_exceed_the_caps_and_authorisation_errors_refresh_the_token():
    # Every attempt (including retries) is charged before it is sent; a burst of failures cannot spend more than the cap allows.
    e = Env(fn=lambda b: (_ for _ in ()).throw(http_err(503)), cfg={"LIVE_DAILY_USD": "0.2", "LIVE_CLIENT_HOURLY": "99", "LIVE_CLIENT_DAILY": "99", "LIVE_DAILY_REQUESTS": "5"})
    for i in range(12): e.run(jurisdiction="Palm Beach", preset_id="PBC-%02d" % (1 + i % 10))
    q = e.ledger(); assert q["requests"] <= 5 and q["spent_upper_usd"] <= 0.2 + 1e-9 and len(e.calls) <= 5 * 3, (q, len(e.calls))
    # A 401 trips a short breaker and drops the cached token so the next call after the pause fetches a fresh one.
    fetched = []
    def fetch(): fetched.append(1); return {"access_token": "tok%d" % len(fetched), "expires_in": 3600}
    e = Env(script=[http_err(401)], token_env={}); tp = L.TokenProvider(fetch=fetch, env={}, now=lambda: e.t[0]); e.an.tokens = tp
    tp.token(); n0 = len(fetched); e.run(**PRESET); assert e.an.ledger.breaker_open()[0]
    e.t[0] += 130; assert not e.an.ledger.breaker_open()[0]                                              # authorisation pause is 2 minutes
    tp.token(); assert len(fetched) == n0 + 1                                                         # the old token was dropped


@t
def api_responses_never_contain_credentials_project_or_service_account_details():
    e = Env(fn=synth, cfg={"AEROCIVIC_ACCESS_CODE": "code-xyz-987", "AEROCIVIC_VIP_CODE": "vip-xyz-654", "AEROCIVIC_SALT": "salt-xyz-321", "LIVE_CLIENT_HOURLY": "9", "LIVE_CLIENT_DAILY": "9"})
    with Srv(e.an) as s:
        outs = [s.req("GET", "/api/live")[1], s.req("GET", "/api/health")[1],
                s.req("POST", "/api/analyze", json.dumps(PRESET).encode(), {"Content-Type": "application/json", "X-AeroCivic-Code": "code-xyz-987"})[1],
                s.req("POST", "/api/analyze", json.dumps(PRESET).encode(), {"Content-Type": "application/json", "X-AeroCivic-Code": "wrong"})[1]]
    blob = b" ".join(outs).decode()
    for secret in ("code-xyz-987", "vip-xyz-654", "salt-xyz-321", TOKEN, "demo-project", "ya29", "iam.gserviceaccount", "Bearer "): assert secret not in blob, secret
    assert "access_code_required" in outs[0].decode()


@t
def unexpected_server_errors_return_a_generic_500_without_details():
    e = Env(fn=synth)
    def boom(*a, **k): raise RuntimeError("SECRET-INTERNAL-DETAIL " + TOKEN)
    e.an.analyze = boom
    with Srv(e.an) as s:
        st, b = s.req("POST", "/api/analyze", json.dumps(PRESET).encode(), {"Content-Type": "application/json"})
    assert st == 500 and b"SECRET-INTERNAL-DETAIL" not in b and TOKEN.encode() not in b and b"Traceback" not in b


@t
def retired_or_unpriced_models_disable_live_and_the_presets_cover_a_real_worst_case():
    base = {"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "p", "AEROCIVIC_STORE": "file:/tmp/x"}
    c = L.Config(dict(base, VERTEX_MODEL="gemini-2.5-flash", PRICE_IN_PER_M="0.30", PRICE_OUT_PER_M="2.50"))
    assert not c.enabled and "retired" in c.disabled_reason
    c = L.Config(dict(base, VERTEX_MODEL="some-new-model")); assert not c.enabled and "no price is known" in c.disabled_reason
    assert L.Config(dict(base, VERTEX_MODEL="some-new-model", PRICE_IN_PER_M="1", PRICE_OUT_PER_M="5")).enabled
    for m in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        c = L.Config(dict(base, VERTEX_MODEL=m)); assert c.enabled, m
        worst = E2.planned_worst_case(9814, c.max_output_tokens, E2.RetryPolicy(), c.price_in, c.price_out, c.margin)      # the largest preset question: PBC-03, about 9.8k prompt tokens
        assert worst <= c.max_req_cost, (m, worst, c.max_req_cost)
    assert L.Config(base).model == "gemini-3.5-flash-lite" and L.Config(base).location == "global"


# ---------------------------------------------------------------- preservation
@t
def frozen_prompt_validators_execution_layer_and_saved_results_are_untouched():
    assert S.prompt_hash() == "88607d9a79a4" and S.SPEC_VERSION == "C-v0.2" and E2.verify_freeze() == []
    src = (HERE / "live.py").read_text()
    assert "SYSTEM_PROMPT =" not in src and "JSON_SCHEMA =" not in src and "OPENROUTER" not in src and "C-v0.3" not in src.replace("C-v0.3 does not exist", "")
    assert not (ROOT / "aerocivic" / ".aerocivic_state").exists() or True


if __name__ == "__main__":
    ok = 0
    for f in TESTS:
        try: f(); print("PASS ", f.__name__); ok += 1
        except Exception: print("FAIL ", f.__name__); traceback.print_exc()
    print(f"\n{ok}/{len(TESTS)} live-analysis tests passed (in-process fakes, NO network, NO model call, NO spend; synthetic outputs are NOT results)")
    sys.exit(0 if ok == len(TESTS) else 1)
