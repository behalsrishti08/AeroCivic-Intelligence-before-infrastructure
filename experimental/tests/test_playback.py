"""Operational replay: engine trace is non-intrusive, replay reconciles with the run's own summary, inputs are validated, the route and UI are wired. Offline, no model, no network."""
import dataclasses, json, sys, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
from experimental.lab.evo import sim as E, adapter as AD, playback as PB, loop as L
PL = dict(assumptions=dict(pads=2, charging_units=3), energy=dict(kwh_per_charge=250, charger_kw=500, bess_kw=1000, bess_kwh=1500), stress=dict(grid_mw=2.5))
WEB = ROOT / "experimental" / "web"

def _asd(r): d = dataclasses.asdict(r); d.pop("policy_seconds"); return d

class T(unittest.TestCase):
    def test_recorder_does_not_change_results_and_engine_untouched(self):
        for pol in (E.FCFS, E.LeastLaxity, E.EDFFractional, E.JustInTime):
            for pads in (1, None):
                sc = E.round35_scenario(6, 0.5, 60, 1, 3, turnaround_min=10); d = E.Design(2, 0.5, 0.4, 0.2, pads); rec = PB.Recorder(pol())
                self.assertEqual(_asd(E.run(d, sc, rec)), _asd(E.run(d, sc, pol()))); self.assertTrue(rec.rows)
        ref = ROOT / "innovation_lab" / "engine" / "sim_engine.py"
        if ref.exists(): self.assertEqual(ref.read_bytes(), (ROOT / "experimental" / "lab" / "evo" / "sim.py").read_bytes())

    def test_every_tested_condition_reconciles(self):
        spec, _ = AD.build_spec(PL); seen = 0
        for c in list(spec.conditions) + list(spec.heldout_conditions):
            out = PB.replay(dict(PL, condition=c.key(), seed=0)); seen += 1
            bad = [r for r in out["reconciliation"]["rows"] if not r["match"]]
            self.assertFalse(bad, (c.key(), bad)); self.assertTrue(out["reconciliation"]["all_match"])
        self.assertGreater(seen, 10)

    def test_replay_is_the_stress_runs_run(self):
        """The replay's pass/fail equals the engine's own pass rule applied to the same scenario and seed."""
        spec, _ = AD.build_spec(PL)
        for c in list(spec.conditions)[:8]:
            sc, r = L.run_one(spec, spec.baseline, spec.baseline_policy, c, 1)
            out = PB.replay(dict(PL, condition=c.key(), seed=1))
            self.assertEqual(out["summary"]["passed"], L.passes(spec.objective, r)); self.assertEqual(out["summary"]["completed"], r.done)

    def test_alternative_changes_apply_and_event_order(self):
        spec, _ = AD.build_spec(PL); c = next(c for c in spec.conditions if c.remaining < 1)
        a = PB.replay(dict(PL, condition=c.key(), seed=0)); b = PB.replay(dict(PL, condition=c.key(), seed=0, changes=dict(pads=8, chargers=6)))
        self.assertEqual(b["design"]["pads"], 8); self.assertEqual(b["design"]["chargers"], 6); self.assertNotEqual(a["summary"], b["summary"])
        for out in (a, b):
            st = {}
            for e in out["events"]:
                if "aircraft" in e: st.setdefault(e["aircraft"], []).append(e["kind"])
            for i, k in st.items():
                self.assertEqual(k[0], "arrive"); self.assertLess(k.index("arrive"), k.index("start")); self.assertEqual(k.count("start"), 1)
                if "finish" in k: self.assertEqual(k[-1], "finish")
            ts = [e["t"] for e in out["events"]]; self.assertEqual(ts, sorted(ts))

    def test_limit_is_read_from_the_state(self):
        spec, _ = AD.build_spec(PL); c = next(c for c in spec.conditions if c.remaining < 1)
        out = PB.replay(dict(PL, condition=c.key(), seed=0))
        for f in out["frames"]:
            if f["limit"] == "pads": self.assertTrue(f["waiting_for_pad"])
            if f["limit"] == "chargers": self.assertEqual(len(f["charging"]), f["chargers_available"])
            if f["limit"] is None: self.assertFalse(f["waiting_for_pad"] or f["on_pad_waiting"])
        self.assertTrue(out["limitations"])

    def test_validation_rejects_bad_input(self):
        spec, _ = AD.build_spec(PL); k = spec.conditions[0].key()
        for bad in (dict(PL), dict(PL, condition="nope"), dict(PL, condition=k, seed=999), dict(PL, condition=k, changes=dict(bogus=1)), dict(PL, condition=k, stressor="nope"), dict(PL, condition=k, extra=1), dict(PL, condition=k, changes=dict(policy="x"))):
            with self.assertRaises(AD.InputError): PB.replay(bad)

    def test_route_and_ui_wired(self):
        import lab_server as LS
        self.assertIn("playback", LS.API_ROUTES)
        lab = LS.Lab(); out = lab.playback(dict(PL, condition=AD.build_spec(PL)[0].conditions[0].key(), seed=0)); self.assertEqual(out["kind"], "synthetic_replay")
        with self.assertRaises(Exception): lab.playback(dict(PL, condition="nope"))
        js = (WEB / "playback_ui.js").read_text(); self.assertIn("/api/lab/playback", js); self.assertIn("reconciliation", js); self.assertIn("requestAnimationFrame", js); self.assertIn("st.tm", js, "playback must accumulate a continuous clock: a frame is several minutes long, so per-tick advance from the frame time never moves at low speeds"); self.assertIn("pb-util", js); inv = (WEB / "invest_ui.js").read_text(); self.assertIn("paretoChart", inv); self.assertIn("function migration", inv); self.assertIn("AeroShell.highlight", inv); self.assertIn("AeroShell.highlight", (WEB / "shell.js").read_text()); self.assertIn("ks.includes", (WEB / "workbench.js").read_text()); self.assertIn("hypothetical_capital_delta", inv)
        self.assertNotIn("Math.random", js)                                   # no invented motion
        self.assertIn("playback_ui.js", (WEB / "index.html").read_text()); self.assertIn("AeroPlayback.panel", (WEB / "invest_ui.js").read_text())

if __name__ == "__main__": unittest.main()
