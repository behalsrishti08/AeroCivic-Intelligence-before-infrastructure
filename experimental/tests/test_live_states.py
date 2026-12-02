"""Live Gemini failure states, verified with FAKES only (no network, no credentials, no model, no spend). Every state must be distinct and honest; no state may replace the deterministic answer with canned text."""
import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import answer as AN
LAB = L.Lab(); WEB = ROOT / "experimental" / "web"
Q = dict(question="What setback and FAA or FDOT requirements apply to a heliport?", jurisdiction="Palm Beach", assumptions=dict(pads=4, charging_units=8, terminal=True))
FAKES = {"disabled": lambda p: dict(ok=False, reason="disabled"), "quota": lambda p: dict(ok=False, reason="daily budget cap reached", message="Live analysis is paused."),
         "provider_error": lambda p: dict(ok=False, reason="provider_403", message="The provider refused the request."), "garbage": lambda p: dict(ok=True, text="not json at all", model="fake-model", usage={}, cost_upper_bound_usd=0.0)}
class ServerStates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.off = AN.build(LAB, dict(Q)); cls.r = {k: AN.build(LAB, dict(Q), synth=f) for k, f in FAKES.items()}
    def test_states_are_distinct_and_deterministic_part_is_unchanged(self):
        self.assertEqual(self.off["synthesis"]["status"], "disabled")
        self.assertEqual({k: v["synthesis"]["status"] for k, v in self.r.items()}, {"disabled": "disabled", "quota": "unavailable", "provider_error": "unavailable", "garbage": "live_generated"})
        for k, v in self.r.items():
            self.assertEqual(v["status"], self.off["status"], k); self.assertEqual(v["investigation"]["tools_run"], self.off["investigation"]["tools_run"], k)
            self.assertEqual(len(v["investigation"].get("evidence_pages") or []), len(self.off["investigation"].get("evidence_pages") or []), k)
    def test_no_canned_replacement(self):
        g = self.r["garbage"]["synthesis"]; self.assertEqual(g["valid_points"], []); self.assertTrue(g["dropped"]); self.assertIn("unparseable", g["dropped"][0]["reason"])
        for k in ("quota", "provider_error"): self.assertNotIn("valid_points", self.r[k]["synthesis"]); self.assertIn("unaffected", self.r[k]["synthesis"]["notice"])
        self.assertEqual(self.r["provider_error"]["synthesis"]["reason"], "provider_403")
class PanelText(unittest.TestCase):
    def test_each_state_has_its_own_message(self):
        states = [dict(status="disabled", reason="disabled"), dict(status="unavailable", reason="daily budget cap reached"), dict(status="unavailable", reason="provider_403", notice="The provider refused the request."),
                  dict(status="live_generated", model="gemini-x", valid_points=[1, 2], dropped=[1]), dict(status="not_requested"), dict()]
        js = "const g={};(function(){" + (WEB / "synth_state.js").read_text().replace("typeof window !== \"undefined\" ? window : globalThis", "g") + "})();console.log(JSON.stringify(" + json.dumps(states) + ".map(s=>g.AeroSynthState(s))));"
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True).stdout)
        self.assertEqual([o["kind"] for o in out], ["disabled", "quota", "provider_error", "live", "offline", "unknown"])
        self.assertEqual(len({o["text"] for o in out}), len(out))
        for o in out: self.assertNotRegex(o["text"].lower(), r"\bsuccess|all good|verified answer|approved")
        self.assertIn("provider_403", out[2]["text"]); self.assertIn("2 point(s)", out[3]["text"]); self.assertIn("1 point(s) failed", out[3]["text"]); self.assertIn("not an error in your question", out[1]["text"])
    def test_panel_uses_the_mapper_and_page_loads_it_first(self):
        a = (WEB / "ask_ui.js").read_text(); h = (WEB / "index.html").read_text(); self.assertIn("window.AeroSynthState(s)", a); self.assertLess(h.index("synth_state.js"), h.index("ask_ui.js"))
if __name__ == "__main__": unittest.main()
