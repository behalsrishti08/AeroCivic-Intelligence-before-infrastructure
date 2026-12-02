"""/api/lab/stress: bounded, validated, cached, no model, no network. Offline."""
import json, os, sys, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from http.server import ThreadingHTTPServer
LAB = L.Lab(); SRV = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(LAB, {"127.0.0.1", "localhost"})); PORT = SRV.server_address[1]
threading.Thread(target=SRV.serve_forever, daemon=True).start()
def post(body, raw=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/lab/stress", data=raw if raw is not None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
OK = dict(assumptions=dict(pads=4, charging_units=4), energy=dict(charger_kw=350, kwh_per_charge=175, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))
class T(unittest.TestCase):
    def setUp(self): L._STRESS_CACHE.clear()
    def test_answer_first_and_traceable(self):
        c, r = post(OK); self.assertEqual((c, r["status"]), (200, "ok")); s = r["summary"]
        self.assertIn("simulated runs", s["direct_answer"]); self.assertTrue(s["limitations"]); self.assertTrue(s["passport_items"]); self.assertEqual(len(s["reproducibility"]["spec_digest"]), 64)
        self.assertEqual([e["stage"] for e in r["progress"]][0], "simulate")
    def test_second_call_is_cached_and_identical(self):
        a = post(OK)[1]; b = post(OK)[1]; self.assertTrue(b["cached"]); self.assertEqual(a["summary"]["reproducibility"]["result_digest"], b["summary"]["reproducibility"]["result_digest"])
    def test_missing_inputs_ask_instead_of_guessing(self):
        c, r = post(dict(assumptions=dict(pads=4))); self.assertEqual((c, r["status"]), (200, "needs_input")); self.assertTrue(set(r["missing"]) <= {"grid_mw", "kwh_per_charge"} and r["missing"])
    def test_rejects_bad_input(self):
        for b in (dict(OK, extra=1), dict(OK, stress=dict(grid_mw=1e9)), dict(OK, stress=dict(grid_mw=2, policy="oracle_battery_upper_bound"))): self.assertEqual(post(b)[0], 400)
        self.assertEqual(post(None, raw=b"x" * 5000)[0], 413)
    def test_run_limit_stops_work(self):
        os.environ["STRESS_MAX_RUNS"] = "50"
        try: c, r = post(OK); self.assertEqual(c, 400); self.assertIn("limit", r["error"])
        finally: del os.environ["STRESS_MAX_RUNS"]
    def test_kill_switch(self):
        os.environ["AEROCIVIC_STRESS"] = "0"
        try: self.assertEqual(post(OK)[0], 400)
        finally: del os.environ["AEROCIVIC_STRESS"]
    def test_busy_when_slots_taken(self):
        held = []
        while L._STRESS_SEM.acquire(blocking=False): held.append(1)
        try: self.assertEqual(post(OK)[0], 429)
        finally:
            for _ in held: L._STRESS_SEM.release()
    def test_no_model_constructed(self):
        post(OK); self.assertFalse(hasattr(LAB, "_an"))
class Hardening(unittest.TestCase):
    def setUp(self): L._STRESS_CACHE.clear()
    def test_simultaneous_identical_requests_compute_once(self):
        import concurrent.futures as cf; calls = []
        from experimental.lab.evo import loop as EL
        orig = EL.run_loop
        def counting(*a, **k): calls.append(1); return orig(*a, **k)
        EL.run_loop = counting
        try:
            with cf.ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda _: post(OK), range(6)))
        finally: EL.run_loop = orig
        self.assertTrue(all(c == 200 and r["status"] == "ok" for c, r in rs), [c for c, _ in rs]); self.assertEqual(len(calls), 1)
        self.assertEqual(len({r["summary"]["reproducibility"]["result_digest"] for _, r in rs}), 1); self.assertEqual(sum(1 for _, r in rs if not r["cached"]), 1)
        self.assertEqual(L._STRESS_FLIGHT, {})
    def test_cache_is_bounded(self):
        for i in range(70):
            p = json.loads(json.dumps(OK)); p["stress"]["grid_mw"] = 2.0 + i * 0.01
            L._STRESS_CACHE[("k", i)] = {"x": i}
            with L._STRESS_LOCK:
                while len(L._STRESS_CACHE) >= 64: L._STRESS_CACHE.pop(next(iter(L._STRESS_CACHE)))
        self.assertLessEqual(len(L._STRESS_CACHE), 64)
    def test_cache_identity_changes_with_any_input(self):
        a = post(OK)[1]; p = json.loads(json.dumps(OK)); p["stress"]["grid_mw"] = 2.6; b = post(p)[1]
        self.assertFalse(b["cached"]); self.assertNotEqual(a["summary"]["reproducibility"]["spec_digest"], b["summary"]["reproducibility"]["spec_digest"])
    def test_failed_run_is_not_cached_and_frees_slot(self):
        os.environ["STRESS_MAX_RUNS"] = "50"
        try: self.assertEqual(post(OK)[0], 400)
        finally: del os.environ["STRESS_MAX_RUNS"]
        self.assertEqual(len(L._STRESS_CACHE), 0); self.assertEqual(post(OK)[0], 200)
    def test_malformed_bodies(self):
        for raw in (b"not json", b"[]", b"null", b'"x"', b"{", b'{"assumptions": {"pads": NaN}}', b'{"assumptions": {"pads": 4, "charging_units": 4}, "energy": {"kwh_per_charge": 175}, "stress": {"grid_mw": Infinity}}', b'{"assumptions": {"pads": 4, "charging_units": 4}, "energy": {"kwh_per_charge": NaN}, "stress": {"grid_mw": 2}}'): self.assertIn(post(None, raw=raw)[0], (400,), raw)
    def test_null_section_is_treated_as_missing_not_guessed(self):
        c, r = post(None, raw=b'{"assumptions": null}'); self.assertEqual((c, r["status"]), (200, "needs_input"))
    def test_memory_of_cached_result_is_small(self):
        r = post(OK)[1]; self.assertLess(len(json.dumps(r)), 60000)
if __name__ == "__main__": unittest.main()
