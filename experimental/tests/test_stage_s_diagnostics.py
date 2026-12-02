"""Stage S diagnostics: multi-turn request construction, provider-error capture, redaction, cost accounting, guard enforcement. FAKE transport only: no network, no credentials, no spend."""
import hashlib, io, json, sys, tempfile, unittest, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import vertex as V, evalgate as G, agent as A, planner as P
from aerocivic import live as LV
sys.path.insert(0, str(ROOT / "experimental/scripts")); import live_smoke as SM
SECRET = "ya29.SUPERSECRETTOKENVALUE123456"
ENV = dict(VERTEX_PROJECT="p", VERTEX_MODEL="gemini-3.5-flash-lite", VERTEX_ACCESS_TOKEN=SECRET)
LAB = L.Lab()
OBS = json.dumps(dict(tool="obstacles_near", args=dict(lat=28.10376, lon=-81.88522, radius_m=3000, k=5), rationale="check FAA obstacles"))
FIN = json.dumps(dict(tool="finish", args=dict(reason="enough"), rationale="done"))
def ok(text, pt=1081, ct=76): return dict(choices=[dict(message=dict(content=text), finish_reason="stop")], usage=dict(prompt_tokens=pt, completion_tokens=ct))
def err403(url="u"): return urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(json.dumps(dict(error=dict(code=403, status="PERMISSION_DENIED", message="Permission denied. Bearer " + SECRET + " key AIzaSyA1234567890123456789012345 for " + SECRET,
    details=[dict(**{"@type": "type.googleapis.com/google.rpc.ErrorInfo"}, reason="IAM_PERMISSION_DENIED", domain="googleapis.com", metadata=dict(service="aiplatform.googleapis.com", consumer="projects/123", secret_field="nope"))]))).encode()))
def approval(d, usd=0.05): p = Path(d) / "APPROVAL.json"; p.write_text(json.dumps(dict(approved_by="test fixture", stage="S", max_usd=usd, date="2026-11-29"))); return p
class Rig:
    def __init__(self, script, usd=0.05):
        self.bodies, self.script, self.tmp = [], list(script), tempfile.TemporaryDirectory()
        def post(url, body, token):
            self.bodies.append((url, body, token)); x = self.script.pop(0)
            if isinstance(x, Exception): raise x
            return x
        cfg = LV.Config(ENV); self.raw = V.VertexLab(cfg, LV.TokenProvider(env=ENV), post)
        self.guard = G.Guard(self.raw, "S", approval_path=approval(self.tmp.name, usd))
        self.inv = A.Investigator(LAB.ctx, P.LLMPlanner(self.guard.llm), max_steps=4, max_llm_calls=4, run_id="diag")
    def run(self): return self.inv.run(SM.Q, SM.JUR, SM.CTX)
class SecondRequest(unittest.TestCase):
    def test_second_request_is_same_contract_as_first_with_observation_added(self):
        r = Rig([ok(OBS), ok(FIN)]); res = r.run()
        (u1, b1, t1), (u2, b2, t2) = r.bodies
        self.assertEqual(u1, u2); self.assertEqual(t1, t2); self.assertEqual(set(b1), set(b2)); self.assertEqual(b1["model"], b2["model"]); self.assertEqual(b1["model"], "google/gemini-3.5-flash-lite")
        for b in (b1, b2): self.assertEqual([m["role"] for m in b["messages"]], ["user"]); self.assertEqual(b["temperature"], 0)   # single-turn, one user message each
        self.assertTrue(u1.endswith("/locations/global/endpoints/openapi/chat/completions") and u1.startswith("https://aiplatform.googleapis.com/v1/projects/p/"))
        self.assertIn('"tool": "obstacles_near"', b2["messages"][0]["content"]); self.assertNotIn("Recent observations (JSON): [{", b1["messages"][0]["content"])
        self.assertEqual(res["stop_reason"], "planner_finished")
    def test_successful_multi_turn_accounting(self):
        r = Rig([ok(OBS, 1000, 70), ok(FIN, 1300, 40)]); res = r.run(); a = SM.accounting(r.guard, r.raw, r.inv)
        self.assertEqual((a["requests_attempted"], a["requests_succeeded"], a["requests_rejected"], a["planner_events"], a["planner_events_not_sent"]), (2, 2, 0, 2, 0))
        self.assertEqual((a["billable_input_tokens"], a["billable_output_tokens"]), (2300, 110)); costs = [x["cost_usd"] for x in a["per_request"]]
        self.assertAlmostEqual(sum(costs), a["cumulative_settled_usd"], places=5); self.assertAlmostEqual(res["cost_usd_settled"], sum(costs), places=5)
        plans = [e for e in r.inv.trace.events if e["node"] == "plan"]; self.assertEqual([e["detail"]["request_outcome"] for e in plans], ["ok", "ok"]); self.assertAlmostEqual(plans[0]["cost_usd_settled"], costs[0], places=6); self.assertAlmostEqual(plans[1]["cost_usd_settled"], costs[1], places=6)
class Second403(unittest.TestCase):
    def setUp(self): self.r = Rig([ok(OBS), err403()]); self.res = self.r.run()
    def test_status_and_stop(self): self.assertEqual(self.res["status"], "planner_invalid"); self.assertEqual(len(self.r.bodies), 2)   # no third request
    def test_provider_error_fields_captured_and_classified(self):
        ev = self.r.raw.events[1]; pe = ev["provider"]; self.assertEqual((ev["kind"], ev["status"], pe["code"], pe["status"]), ("http_error", 403, 403, "PERMISSION_DENIED"))
        self.assertEqual(pe["reasons"], ["IAM_PERMISSION_DENIED"]); self.assertEqual(pe["domain"], "googleapis.com"); self.assertEqual(pe["metadata"], {"service": "aiplatform.googleapis.com"}); self.assertTrue(pe["body_parsed"])
        d = [e for e in self.r.inv.trace.events if e["node"] == "plan"][1]; self.assertEqual(d["detail"]["error_class"], "provider_error"); self.assertEqual(d["detail"]["http_status"], 403); self.assertEqual(d["detail"]["request_outcome"], "rejected"); self.assertTrue(d["error"].startswith("invalid_decision: HTTP 403"))
    def test_failed_request_has_zero_cost_not_a_stale_value(self):
        plans = [e for e in self.r.inv.trace.events if e["node"] == "plan"]; self.assertGreater(plans[0]["cost_usd_settled"], 0); self.assertEqual(plans[1]["cost_usd_settled"], 0.0)
        a = SM.accounting(self.r.guard, self.r.raw, self.r.inv); self.assertEqual((a["requests_attempted"], a["requests_succeeded"], a["requests_rejected"]), (2, 1, 1)); self.assertAlmostEqual(a["cumulative_settled_usd"], plans[0]["cost_usd_settled"], places=6)
    def test_no_secret_anywhere(self):
        a = SM.accounting(self.r.guard, self.r.raw, self.r.inv); blob = json.dumps([self.res, a, self.r.raw.events, self.r.inv.trace.events], default=str)
        for s in (SECRET, "SUPERSECRET", "AIzaSyA1234567890123456789012345", "Bearer ya29", "projects/123", "secret_field", "nope"): self.assertNotIn(s, blob)
class Classification(unittest.TestCase):
    def test_invalid_planner_output_keeps_bounded_retry_and_is_not_a_provider_error(self):
        r = Rig([ok("not json"), ok("still not json")]); res = r.run(); self.assertEqual(res["status"], "planner_invalid"); self.assertEqual(len(r.bodies), 2)
        self.assertEqual({e["detail"]["error_class"] for e in r.inv.trace.events if e["node"] == "plan"}, {"invalid_planner_output"}); self.assertEqual(SM.accounting(r.guard, r.raw, r.inv)["requests_succeeded"], 2)
    def test_transient_provider_error_does_not_trigger_an_automatic_resend(self):
        r = Rig([urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(b"{}")), ok(OBS)]); res = r.run(); self.assertEqual(len(r.bodies), 1); self.assertEqual(res["status"], "planner_invalid")
        self.assertEqual(r.raw.events[0]["provider"]["body_parsed"], True)
class GuardEnforcement(unittest.TestCase):
    def test_failed_attempts_count_toward_the_call_ceiling(self):
        sent = []; tmp = tempfile.TemporaryDirectory()
        def post(u, b, t): sent.append(1); raise urllib.error.HTTPError(u, 500, "x", {}, io.BytesIO(b"{}"))
        g = G.Guard(V.VertexLab(LV.Config(ENV), LV.TokenProvider(env=ENV), post), "S", approval_path=approval(tmp.name))
        for _ in range(4):
            with self.assertRaises(V.VertexError): g.llm("hi")
        with self.assertRaises(G.GateError): g.llm("hi")
        self.assertEqual(len(sent), 4); self.assertEqual((g.attempts, g.calls), (4, 0))
    def test_worst_case_checked_against_remaining_budget_before_sending(self):
        sent = []; tmp = tempfile.TemporaryDirectory(); g = G.Guard(V.VertexLab(LV.Config(ENV), LV.TokenProvider(env=ENV), lambda u, b, t: sent.append(1) or ok("{}")), "S", approval_path=approval(tmp.name, 0.0005))
        with self.assertRaises(G.GateError): g.llm("hi")
        self.assertEqual(sent, [])
    def test_billed_failure_is_charged(self):
        tmp = tempfile.TemporaryDirectory(); g = G.Guard(V.VertexLab(LV.Config(ENV), LV.TokenProvider(env=ENV), lambda u, b, t: ok("   ", 500, 5)), "S", approval_path=approval(tmp.name))
        with self.assertRaises(V.VertexError): g.llm("hi")
        self.assertGreater(g.spent, 0); self.assertEqual(g.ledger[-1]["outcome"], "rejected")
    def test_halt_after_403_sends_nothing_more_and_does_not_count_an_attempt(self):
        tmp = tempfile.TemporaryDirectory(); sent = []
        def post(u, b, t): sent.append(1); raise err403(u)
        g = G.Guard(V.VertexLab(LV.Config(ENV), LV.TokenProvider(env=ENV), post), "S", approval_path=approval(tmp.name))
        for _ in range(3):
            with self.assertRaises(V.VertexError): g.llm("hi")
        self.assertEqual((len(sent), g.attempts), (1, 1))
class Preserved(unittest.TestCase):
    def test_original_stage_s_result_is_unchanged(self):
        f = ROOT / "experimental/data/live_smoke_result.stage_s_2026-11-29.json"; self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), "19fb7967201efc490f75d229d3b63531c5718095f062f1aacc2bb1e74816fb26")
        d = json.loads(f.read_text()); self.assertEqual((d["status"], d["llm_calls"], d["model_events"][1]["status"]), ("planner_invalid", 1, 403))
if __name__ == "__main__": unittest.main()
