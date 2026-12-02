"""Front-end to back-end check: the page script (run in Node against a DOM stand-in) calls a REAL local AeroCivic server whose Vertex endpoint is a scripted fake.
No network, no model call, no spend. Synthetic model outputs are NOT results. Not a real browser."""
import json, subprocess, sys, traceback
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import test_live as TL

HTML = HERE / "static" / "index.html"; TESTS = []
def t(f): TESTS.append(f); return f
BIG = {"LIVE_CLIENT_HOURLY": "99", "LIVE_CLIENT_DAILY": "99", "LIVE_DAILY_REQUESTS": "99", "LIVE_DAILY_USD": "0.5"}

def page(env, **scen):
    with TL.Srv(env.an) as s:
        r = subprocess.run(["node", str(HERE / "dom_live.js"), str(HTML), f"http://127.0.0.1:{s.port}", json.dumps(scen)], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)

@t
def live_result_is_requested_shown_labelled_and_downloadable():
    e = TL.Env(fn=TL.synth, cfg=BIG); o = page(e, **TL.PRESET)
    assert "Live AI: ON" in o["modes"] and "Run live analysis" in o["before"] and "Privacy" in o["before"]
    assert "Analysing" in o["busyText"]                                                              # loading state while the request is in flight
    assert len(o["sent"]) == 1 and o["sent"][0]["url"] == "/api/analyze" and json.loads(o["sent"][0]["body"]) == dict(jurisdiction="Palm Beach", preset_id="PBC-01")
    assert "Live: newly generated" in o["after"] and "Quote found on that page" in o["after"] and "Not reviewed by a human" in o["after"] and "gemini-3.5-flash-lite" in o["after"] and "meaning check: not_checked" in o["after"]
    assert "[object" not in o["after"] and "undefined" not in o["after"]
    assert "Not reviewed by a human" in o["brief"] and "not a compliance determination" in o["brief"] and "NEWLY GENERATED" in o["brief"].upper() and o["guidedStillThere"]
    assert len(e.calls) == 1

@t
def repeating_the_request_is_shown_as_cached_never_as_new():
    e = TL.Env(fn=TL.synth, cfg=BIG); page(e, **TL.PRESET); o = page(e, **TL.PRESET)
    assert "Cached: earlier AI output, NOT newly generated" in o["after"] and "Live: newly generated" not in o["after"] and "served from cache" in o["after"]
    assert "CACHED" in o["brief"] and len(e.calls) == 1

@t
def disabled_live_mode_shows_saved_fallback_and_free_text_shows_keyword_search():
    e = TL.Env(enabled=False); o = page(e, **TL.PRESET)
    assert "Live AI: OFF" in o["modes"] and "switched off" in o["before"] and o["disabledBefore"] is True and not o["sent"]
    o = page(e, jurisdiction="Palm Beach", question="what are the setbacks for a heliport")
    assert o["disabledBefore"] is True and not e.calls
    TL_on = TL.Env(fn=TL.synth, cfg=BIG, enabled=True)
    o = page(TL.Env(fn=TL.synth, cfg=dict(BIG, LIVE_DAILY_USD="0.0001")), **TL.PRESET)               # budget too small: server answers with a labelled fallback
    assert "Saved result, NOT newly generated" in o["after"] and "budget" in o["after"].lower() and "Live: newly generated" not in o["after"]

@t
def abstention_provider_failure_quota_and_no_evidence_are_reported_plainly():
    e = TL.Env(fn=lambda b: TL.resp(json.dumps(dict(label="NoEvidence", claims=[], citations=[], abstain=False, abstain_reason=""))), cfg=BIG)
    o = page(e, **TL.PRESET); assert "Live: newly generated" in o["after"] and "evidence found in the captured pages" in o["after"] and "does not show that no rule exists" in o["after"] and "No supported claim" in o["brief"]
    e = TL.Env(script=[TL.http_err(402)], cfg=BIG); o = page(e, **TL.PRESET)
    assert "Saved result, NOT newly generated" in o["after"] and "did not finish" in o["after"] and "Live: newly generated" not in o["after"]
    e = TL.Env(fn=TL.synth, cfg=dict(BIG, LIVE_DAILY_REQUESTS="1")); page(e, jurisdiction="Palm Beach", preset_id="PBC-02"); o = page(e, **TL.PRESET)
    assert "daily limit" in o["after"].lower() and "Saved result, NOT newly generated" in o["after"]
    e = TL.Env(fn=TL.synth, cfg=BIG); o = page(e, jurisdiction="Palm Beach", question="zzzz qqqq xxxx wwww")
    assert "No evidence in the captured pages" in o["after"] and not e.calls

@t
def access_code_is_sent_as_a_header_and_never_displayed():
    e = TL.Env(fn=TL.synth, cfg=dict(BIG, AEROCIVIC_ACCESS_CODE="demo-code-1")); o = page(e, **TL.PRESET)
    assert "access code" in o["before"].lower() and "needs the demo access code" in o["after"] and not e.calls
    o = page(e, code="demo-code-1", **TL.PRESET)
    assert "Live: newly generated" in o["after"] and o["sent"][0]["headers"]["X-AeroCivic-Code"] == "demo-code-1" and "demo-code-1" not in o["after"] and "demo-code-1" not in json.dumps(o["res"])

if __name__ == "__main__":
    ok = 0
    for f in TESTS:
        try: f(); print("PASS ", f.__name__); ok += 1
        except Exception: print("FAIL ", f.__name__); traceback.print_exc()
    print(f"\n{ok}/{len(TESTS)} frontend-to-backend tests passed (Node DOM stand-in -> real local server -> FAKE Vertex; NO network, NO model call, NO spend; NOT a real browser)")
    sys.exit(0 if ok == len(TESTS) else 1)
