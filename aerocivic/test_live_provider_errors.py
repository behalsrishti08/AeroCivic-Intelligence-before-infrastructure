#!/usr/bin/env python3
"""Provider-error regression tests for the public live-analysis path (added 2026-11-29 after the Stage S HTTP 403 investigation).
ALL OFFLINE: scripted fake Vertex responses, no network, no model call, no spend. Run from the repo root: python3 -I aerocivic/test_live_provider_errors.py"""
import json, sys, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_live as T
S = T.S
TESTS = []
def t(f): TESTS.append(f); return f
BILLING_403 = b'{"error":{"code":403,"status":"PERMISSION_DENIED","message":"Access requires an eligible paid billing account in a supported region, subject to our terms and policies."}}'
Q2 = dict(jurisdiction="Palm Beach", question="heliport fire protection requirements")
def nosleep(e):
    orig = e.an.factory
    def fac(m):
        c = orig(m); c._sleep = lambda s: None; return c
    e.an.factory = fac
    return e

@t
def billing_403_falls_back_pauses_live_calls_releases_the_reservation_and_leaks_nothing():
    e = nosleep(T.Env(script=[T.http_err(403, BILLING_403)]))
    st, d = e.run(**T.PRESET)
    assert d["kind"] == "saved_fallback" and d["reason"] == "model_call_failed:http_failed" and d["provenance"]["newly_generated"] is False and len(e.calls) == 1
    assert e.ledger()["spent_upper_usd"] == 0.0 and e.ledger()["by_status"] == {"http_failed": 1}      # a refused request is not billed, so the budget estimate is released
    assert T.TOKEN not in json.dumps(d) and "Bearer" not in json.dumps(d)
    d2 = e.run(**Q2)[1]
    assert d2["reason"] == "provider_paused" and len(e.calls) == 1                                    # nothing is sent while paused
    e.t[0] += 130
    assert not e.an.ledger.breaker_open()[0]                                                          # authorisation pause is 2 minutes
    e.fn = T.synth
    assert e.run(**Q2)[1]["kind"] == "live_generated"                                                 # recovers by itself once billing works

@t
def repeated_403_probes_cannot_drain_the_daily_budget():
    e = nosleep(T.Env(fn=lambda body: T.http_err(403, BILLING_403), cfg={"LIVE_CLIENT_DAILY": "100", "LIVE_CLIENT_HOURLY": "100"}))
    for i in range(6):
        e.run(**T.PRESET); e.t[0] += 130                                                              # six probes, each after the pause expires
    assert len(e.calls) == 6 and e.ledger()["spent_upper_usd"] == 0.0 and e.ledger()["requests"] == 6

@t
def rate_limit_429_on_every_attempt_trips_a_short_breaker_and_is_not_charged():
    e = nosleep(T.Env(script=[T.http_err(429), T.http_err(429)]))
    d = e.run(**T.PRESET)[1]
    assert d["kind"] == "saved_fallback" and len(e.calls) == 2 and e.ledger()["spent_upper_usd"] == 0.0
    assert e.an.ledger.breaker_open()[0] and e.an.ledger.breaker_open()[1]["reason"] == "rate_limited"
    assert e.run(**Q2)[1]["reason"] == "provider_paused" and len(e.calls) == 2
    e.t[0] += 70
    assert not e.an.ledger.breaker_open()[0]                                                          # 429 pause is about a minute

@t
def a_429_followed_by_success_is_charged_normally_and_does_not_trip_the_breaker():
    e = nosleep(T.Env(script=[T.http_err(429), T.synth({"messages": S.build_messages("q", [dict(doc_id="pbc_article4", page=135, text=T.state().page[("pbc_article4", 135)])], {})})]))
    d = e.run(**T.PRESET)[1]
    assert d["kind"] == "live_generated" and not e.an.ledger.breaker_open()[0] and e.ledger()["spent_upper_usd"] > 0

@t
def server_errors_stay_conservatively_charged_because_generation_may_have_started():
    e = nosleep(T.Env(script=[T.http_err(503), T.http_err(503)]))
    d = e.run(**T.PRESET)[1]
    assert d["kind"] == "saved_fallback" and e.ledger()["spent_upper_usd"] > 0 and not e.an.ledger.breaker_open()[0]

if __name__ == "__main__":
    ok = 0
    for f in TESTS:
        try: f(); print("PASS ", f.__name__); ok += 1
        except Exception: print("FAIL ", f.__name__); traceback.print_exc()
    print(f"\n{ok}/{len(TESTS)} provider-error tests passed (in-process fakes, NO network, NO model call, NO spend)")
    sys.exit(0 if ok == len(TESTS) else 1)
