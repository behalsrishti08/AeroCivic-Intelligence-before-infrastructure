"""Cost/security controls on the multi-step planner path. REAL guarded Analyzer, scripted fake provider: NO network, NO model, NO spend.
Verifies per-visitor cap, global request cap, concurrency, failed-call accounting, circuit breaker and kill switch while the planner makes several model calls per mission.
Quotas are NOT raised by these tests; they use the same conservative defaults the public deployment uses."""
import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import test_one_flow as T1

def choose(body):
    return dict(choices=[dict(message=dict(content=json.dumps(dict(tool="finish", args={"reason": "enough"}, rationale="t"))), finish_reason="stop")], usage=dict(prompt_tokens=800, completion_tokens=40), model="google/gemini-3.5-flash-lite")
Q = dict(question="What could delay a 4-pad vertiport near SunTrax?", assumptions=dict(pads=4, charging_units=8, terminal=True))
def mode(a): return ((a.get("investigation") or {}).get("planner_mode") or {}).get("kind")

class Limits(unittest.TestCase):
    def test_per_visitor_hourly_cap_degrades_planner_not_the_answer(self):
        r = T1.Rig(fn=choose, env={"LIVE_CLIENT_HOURLY": "4", "LIVE_CLIENT_DAILY": "10"})
        for _ in range(4): r.ask(Q)
        self.assertLessEqual(len(r.calls), 4)                      # never more provider calls than the visitor cap, however many planner steps ran
        n = len(r.calls); a = r.ask(Q)
        self.assertEqual(len(r.calls), n)                          # capped visitor: zero further provider calls
        self.assertIn(mode(a), ("offline_fallback", "offline_heuristic", "gemini_then_offline")); self.assertTrue(a.get("investigation"))
    def test_global_request_cap(self):
        r = T1.Rig(fn=choose, env={"LIVE_DAILY_REQUESTS": "3", "LIVE_CLIENT_HOURLY": "50", "LIVE_CLIENT_DAILY": "50"})
        for i in range(3): r.ask(Q, ip="203.0.113.%d" % (10 + i))
        self.assertLessEqual(len(r.calls), 3)
    def test_kill_switch_means_no_provider_call(self):
        r = T1.Rig(fn=choose, env={"AEROCIVIC_LIVE": "0"}); a = r.ask(Q)
        self.assertEqual(len(r.calls), 0); self.assertNotEqual(mode(a), "gemini_tools")
    def test_circuit_breaker_blocks_calls(self):
        r = T1.Rig(fn=choose); r.an.ledger.trip("test", 600); a = r.ask(Q)
        self.assertEqual(len(r.calls), 0); self.assertNotEqual(mode(a), "gemini_tools")
    def test_failed_calls_are_still_counted_and_answer_survives(self):
        r = T1.Rig(fn=lambda b: T1.http_err(500), env={"LIVE_CLIENT_HOURLY": "4"})
        def bad(b): raise T1.http_err(500)
        r.fn = bad; a = r.ask(Q)
        self.assertTrue(a.get("investigation")); q = r.an.ledger.read()
        self.assertGreaterEqual(q["requests"], 1); self.assertGreater(q["spent_upper_usd"], 0)   # a failure is not a free retry
    def test_concurrency_limit_returns_busy(self):
        r = T1.Rig(fn=choose); held = []
        while r.an.sem.acquire(blocking=False): held.append(1)
        try: out = r.an.guarded_text("x", "203.0.113.5")
        finally:
            for _ in held: r.an.sem.release()
        self.assertFalse(out["ok"]); self.assertEqual(out["reason"], "busy"); self.assertEqual(len(r.calls), 0)
    def test_default_public_limits_are_conservative(self):
        r = T1.Rig(env={}); c = r.cfg
        self.assertLessEqual(c.daily_requests, 150); self.assertLessEqual(c.client_daily, 10); self.assertLessEqual(c.client_hourly, 4)
if __name__ == "__main__": unittest.main()
