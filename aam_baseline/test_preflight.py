#!/usr/bin/env python3
"""Preflight tests: hard HTTP caps incl. retries, request/token accounting, canary exit status, output checks before spend,
per-jurisdiction document versions in the UIs. urllib is replaced by a stub: NO network, NO paid call. Plumbing only, NOT results.
Run: python3 -I test_preflight.py"""
import argparse, io, json, os, shutil, subprocess, sys, tempfile, threading, urllib.error
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; RES = ROOT / "results"
sys.path.insert(0, str(HERE))
os.environ["AAM_TEST"] = "1"
import system_c_llm as C, system_b_cached as SC
T, SKIPPED = [], []
def t(name, ok, extra=""): T.append(bool(ok)); print(("PASS  " if ok else "FAIL  ") + name + (f"   {extra}" if (extra and not ok) else ""))

FAKE_KEY = "fake-test-key-0000"
os.environ["OPENROUTER_API_KEY"] = FAKE_KEY
C.time.sleep = lambda s: None                          # no real waiting in retry loops
MSGS = [dict(role="system", content="s"), dict(role="user", content="u")]

class Resp:
    def __init__(s, body): s.b = json.dumps(body).encode()
    def read(s): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): return False

def ok_body(content="{}", usage=True, finish="stop", cost=None):
    d = dict(choices=[dict(message=dict(content=content), finish_reason=finish)], model="m")
    if usage: d["usage"] = dict(prompt_tokens=100, completion_tokens=20, **({"cost": cost} if cost is not None else {}))
    return d

def install(script):
    """script: list of ('ok', body) | ('http', code). Counts real attempts; raises if the script is exhausted."""
    calls = {"n": 0, "bodies": []}
    def fake(req, timeout=0):
        calls["n"] += 1; calls["bodies"].append(json.loads(req.data))
        kind, v = script[min(calls["n"], len(script)) - 1]
        if kind == "http": raise urllib.error.HTTPError("u", v, "x", {}, None)
        return Resp(v)
    C.urllib.request.urlopen = fake
    return calls

# 1 caps include retries ------------------------------------------------------------------------------------------
calls = install([("http", 503)] * 50)
c = C.OpenRouterClient("m", max_requests=4)
try: c.complete(MSGS)
except RuntimeError: pass
t("one complete() with persistent 503 makes 3 attempts (retries counted)", c.http_requests == 3 == calls["n"])
try: c.complete(MSGS); ok = False
except (RuntimeError, C.BudgetExhausted): ok = True
t("cap of 4 stops the 4th+ attempts; actual sends never exceed the cap", c.http_requests <= 4 and calls["n"] <= 4, f"{c.http_requests}/{calls['n']}")
try: c.complete(MSGS); ok = False
except C.BudgetExhausted: ok = True
t("after the cap, complete() raises BudgetExhausted without sending", ok and calls["n"] == 4)

calls = install([("ok", ok_body("not json")), ("ok", ok_body("not json"))])
c = C.OpenRouterClient("m", max_requests=1)
try: C.analyse(c, "q", [dict(doc_id="d", page=1, text="t")], {}); ok = False
except C.BudgetExhausted: ok = True
t("analyse()'s invalid-JSON retry cannot exceed the cap (BudgetExhausted propagates)", ok and calls["n"] == 1)

calls = install([("http", 400), ("ok", ok_body("{}"))])
c = C.OpenRouterClient("m", max_requests=5); c.complete(MSGS)
t("400 -> retry without response_format counts as a second HTTP request", c.http_requests == 2 and c.http_failed == 1 and c.http_ok == 1 and "response_format" not in calls["bodies"][1])
t("default client is never unbounded", C.OpenRouterClient("m").max_requests == C.DEFAULT_MAX_REQUESTS and C.OpenRouterClient("m").max_total_tokens == C.DEFAULT_MAX_TOTAL_TOKENS)

# 2 accounting ---------------------------------------------------------------------------------------------------
calls = install([("ok", ok_body(cost=0.001)), ("ok", ok_body(usage=False)), ("ok", ok_body(finish="length", cost=0.002))])
c = C.OpenRouterClient("m", max_requests=10, max_output_tokens=777)
for _ in range(3): c.complete(MSGS)
s = c.snapshot()
t("accounting sums provider-reported tokens and counts requests", s["http_requests"] == 3 and s["prompt_tokens"] == 200 and s["completion_tokens"] == 40 and s["total_tokens"] == 240, str(s))
t("response without usage is flagged, not guessed", s["requests_without_usage"] == 1)
t("provider cost is summed only from reported values", s["provider_cost_usd_reported"] == 0.003 and s["cost_reports"] == 2)
t("finish_reason 'length' is recorded", s["finish_reasons"].get("length") == 1 and s["finish_reasons"].get("stop") == 2)
t("configured max_output_tokens is what is sent", all(b["max_tokens"] == 777 for b in calls["bodies"]))
t("accounting snapshot never contains the key", FAKE_KEY not in json.dumps(s) and FAKE_KEY not in repr(vars(c).get("model")))
calls = install([("ok", ok_body())])
c = C.OpenRouterClient("m", max_requests=10, max_total_tokens=300, max_output_tokens=900)
try: c.complete(MSGS); ok = False
except C.BudgetExhausted: ok = True
t("token cap blocks a request whose worst case exceeds it, before sending", ok and calls["n"] == 0)

# 3 canary exit status --------------------------------------------------------------------------------------------
def stage(*args):
    p = subprocess.run([sys.executable, str(HERE / "c_stage_test.py"), *args], capture_output=True, text=True, env=dict(os.environ, AAM_TEST="1"))
    return p
t("canary exits 0 only for a model that behaves (grounded mock)", stage("canary", "--mock", "grounded").returncode == 0)
t("canary exits 1 for valid JSON that misses the pre-registered behaviour (abstaining mock)", stage("canary", "--mock", "good").returncode == 1)
t("canary exits 1 for a fabricating model", stage("canary", "--mock", "bad").returncode == 1)
p = stage("canary", "--mock", "badjson"); t("canary exits 2 for unusable output", p.returncode == 2 and '"http_requests"' in p.stdout)
p = stage("canary", "--mock", "grounded", "--max-requests", "0"); t("canary with a zero request cap sends nothing and exits non-zero", p.returncode != 0 and '"http_requests": 0' in p.stdout.replace('":0', '": 0'))

# 4 output checks before spend --------------------------------------------------------------------------------------
d = Path(tempfile.mkdtemp())
(d / "c_probes_MOCK-grounded.json").write_text('{"keep":"me"}')
p = stage("probes", "--mock", "grounded", "--out-dir", str(d))
t("probes refuse an existing output before any request; file untouched", p.returncode != 0 and "already exists" in (p.stderr + p.stdout) and (d / "c_probes_MOCK-grounded.json").read_text() == '{"keep":"me"}')
d2 = Path(tempfile.mkdtemp()); p = stage("probes", "--mock", "grounded", "--out-dir", str(d2), "--max-requests", "3")
r = json.load(open(d2 / "c_probes_MOCK-grounded.json"))
t("probes stop at the request cap, mark the file incomplete, record accounting, exit 2", p.returncode == 2 and r["incomplete"] and r["accounting"]["http_requests"] == 3, p.stdout[-200:])
p = stage("probes", "--mock", "grounded", "--out-dir", str(d2), "--max-requests", "3")
t("a second probes run to the same name is refused", p.returncode != 0 and "already exists" in (p.stderr + p.stdout))

import argparse
def ns(out, trace=None, **kw):
    return argparse.Namespace(passages=str(RES / "passages.jsonl"), juris=str(RES / "juris.json"), annotations=str(RES / "annotations_run1.xlsx"), out=str(out),
                              embedder="fake", k=5, trace=trace, log_prompts=False, cache_dir=str(d / "cache"), no_cache=False, model="mock", **kw)
NOEV = json.dumps(dict(label="NoEvidence", summary="", citations=[], applicability=dict(applies_to="", conditions="", limits=""), uncertainty=dict(level="high", reasons="m"), abstain=False, abstain_reason=""))
mock = C.MockClient(lambda m: NOEV)
(d / "exists.json").write_text("{}")
try: C.cmd_run(ns(d / "exists.json"), client=mock); ok = False
except SystemExit as e: ok = "already exists" in str(e)
t("C refuses an existing --out before any request or model load", ok and mock.calls == 0 and not (d / "cache").exists())
(d / "tr.jsonl").write_text("x")
try: C.cmd_run(ns(d / "new1.json", trace=str(d / "tr.jsonl")), client=mock); ok = False
except SystemExit as e: ok = "already exists" in str(e)
t("C refuses an existing --trace before any request; --out not created", ok and mock.calls == 0 and not (d / "new1.json").exists())
try: C.cmd_run(ns(d / "nodir" / "x.json"), client=mock); ok = False
except SystemExit as e: ok = "Cannot write" in str(e)
t("C refuses an unwritable output folder", ok and mock.calls == 0)
env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
p = subprocess.run([sys.executable, str(HERE / "system_c_llm.py"), "run", str(RES / "passages.jsonl"), str(RES / "juris.json"), str(RES / "annotations_run1.xlsx"), str(d / "exists.json"),
                    "--embedder", "fake", "--model", "m", "--cache-dir", str(d / "cc")], capture_output=True, text=True, env=dict(env, AAM_TEST="1"))
t("CLI: existing output is refused before the key check, model load and cache creation", p.returncode != 0 and "already exists" in (p.stderr + p.stdout) and not (d / "cc").exists())
bad = C.MockClient(lambda m: (_ for _ in ()).throw(ValueError("boom")))
try: C.cmd_run(ns(d / "ab.json"), client=bad); ok = False
except ValueError: ok = True
t("a crash mid-run leaves an explicit 'aborted' marker, not a half-written result", ok and json.load(open(d / "ab.json"))["status"] == "aborted")
cap = C.MockClient(lambda m: NOEV, max_requests=2)
run = C.cmd_run(ns(d / "capped.json", trace=str(d / "capped_trace.jsonl")), client=cap)
pb = [r for r in run["results"] if r["jurisdiction"] == "Palm Beach"]
t("run-level cap: only 2 questions sent, the rest are Needs review with a budget note", run["accounting"]["http_requests"] == 2 and run["accounting"]["budget_exhausted"] and sum(1 for r in pb if r.get("llm_error")) == 8 and all(r["label"] == "Needs review" for r in pb if r.get("llm_error")))
t("run file carries accounting and caps", run["accounting"]["caps"]["max_requests"] == 2 and "total_tokens" in run["accounting"])

# 5 document versions per jurisdiction -----------------------------------------------------------------------------------
import serve_app as S
a = argparse.Namespace(passages=str(RES / "passages.jsonl"), juris=str(RES / "juris.json"), annotations=str(RES / "annotations_run1.xlsx"), embedder="fake", model=None, mock_llm=True, k=5,
                       cache_dir=str(d / "cache2"), max_llm_calls=5, session_log=None, max_requests=10, max_total_tokens=50000)
with __import__("contextlib").redirect_stdout(io.StringIO()): S.load_state(a)
J = S.S["juris"]
t("app metadata is per jurisdiction: Palm Beach has its document, Lakeland and Orlando have none", "pbc_article4" in J["Palm Beach"]["document_meta"] and J["Lakeland"]["document_meta"] == {} and J["Orlando"]["document_meta"] == {} and J["Lakeland"]["documents"] == [])
code, o = S.ask(dict(jurisdiction="Lakeland", question="vertiport definition", use_llm=True))
t("Lakeland question: Needs review, no hits, no model call", o["label"] == "Needs review" and o["hits"] == [] and S.S["client"].calls == 0)
meta_json = d / "meta.json"
json.dump(dict(juris=J, llm=True, model="mock", flags=[], embedder="e", max_q=500, llm_calls=0, max_llm=5, accounting=S.S["client"].snapshot()), open(meta_json, "w"))
import shutil as _sh
if _sh.which("node"):
    q = subprocess.run(["node", str(HERE / "ui_dom_check.js"), "app", str(HERE / "app.html"), str(meta_json), "Palm Beach", "Lakeland", "Orlando"], capture_output=True, text=True)
    try: txt = json.loads(q.stdout)
    except Exception: txt = {}
    t("app page (DOM stand-in): Palm Beach shows its document; Lakeland/Orlando show none and never show pbc_article4",
      "pbc_article4" in txt.get("Palm Beach", "") and "pbc_article4" not in txt.get("Lakeland", "x") and "No documents captured" in txt.get("Lakeland", "") and "pbc_article4" not in txt.get("Orlando", "x"), q.stderr[-300:])
    out = d / "review.html"
    subprocess.run([sys.executable, str(HERE / "build_review_ui.py"), str(RES), str(out), "--annotations", str(RES / "annotations_run1.xlsx")], capture_output=True, text=True, check=True)
    q = subprocess.run(["node", str(HERE / "ui_dom_check.js"), "review", str(out), "x", "PBC-01", "LAK-01", "ORL-01"], capture_output=True, text=True)
    try: txt = json.loads(q.stdout)
    except Exception: txt = {}
    t("review page (DOM stand-in): PBC shows pbc_article4; LAK and ORL rows do not", "pbc_article4" in txt.get("PBC-01", "") and "pbc_article4" not in txt.get("LAK-01", "x") and "No documents captured for Lakeland" in txt.get("LAK-01", "") and "pbc_article4" not in txt.get("ORL-01", "x"), q.stderr[-300:])
else:
    SKIPPED.append("UI DOM checks (node not installed): run `node --version`; verify in a real browser instead")
    print("SKIP  UI DOM checks: node not installed (NOT counted as passed)")

# frozen files --------------------------------------------------------------------------------------------------------
import hashlib
ok = all(hashlib.sha256((ROOT / rel.strip()).read_bytes()).hexdigest() == h for h, rel in (l.split(None, 1) for l in (ROOT / "FROZEN_HASHES.txt").read_text().splitlines()))
t("frozen A, B-v0.1 and result files byte-identical to FROZEN_HASHES.txt", ok)
t("C-v0.1 prompt/schema hash unchanged (26ee306a69d6)", C.prompt_hash() == "26ee306a69d6")
print(f"{sum(T)}/{len(T)} passed" + (f", {len(SKIPPED)} SKIPPED: {SKIPPED}" if SKIPPED else "") + " (stubbed HTTP, fake embedder, mock models; NO network; NOT results)")
sys.exit(0 if all(T) and not SKIPPED else 1)
