"""Decision UI wiring (checkpoint C, batch 1): the page shows only server results (summary.decision, /api/lab/whatif_ops) and never computes decision numbers itself. Browser journey: docs/CHECKPOINT.md."""
import re, unittest
from pathlib import Path
WEB = Path(__file__).resolve().parents[1] / "web"
def nocomments(js): return re.sub(r"/\*.*?\*/", "", js, flags=re.S)
def code_only(js): return re.sub(r'"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`', '""', nocomments(js))   # arithmetic checks look at code, not prose
class DecisionUI(unittest.TestCase):
    def test_wired_into_improve_and_investigate_and_loaded(self):
        js = (WEB / "decision_ui.js").read_text(); inv = (WEB / "invest_ui.js").read_text(); idx = (WEB / "index.html").read_text()
        self.assertIn("sm.decision", js); self.assertIn('post("/api/lab/whatif_ops"', js); self.assertIn("window.AeroDecision.card(sm)", inv); self.assertIn("window.AeroDecision.whatif(I.ranPayload", inv)
        self.assertIn("decision_ui.js", idx)
    def test_no_browser_side_decision_arithmetic_or_forbidden_claims(self):
        js = (WEB / "decision_ui.js").read_text(); code = code_only(js); js = nocomments(js)
        self.assertNotRegex(code, r"capital\(|cost\s*[*+-]\s*\d|Math\.log|pass_rate\s*[<>]")   # cost, reversal and fragility come from decision_bridge
        for bad in ("ROI", "savings", "approved", "certified", "guarantee"): self.assertNotIn(bad, js)
        self.assertIn("Nothing is changed in your scenario", js); self.assertIn("never used", (WEB.parent / "lab" / "evo" / "whatif_ops.py").read_text())
    def test_states(self):
        js = (WEB / "decision_ui.js").read_text()
        for s in ("st.busy", "st.err", 'role: "alert"', "was not returned for this result", "stopped_by_limit"): self.assertIn(s, js)
if __name__ == "__main__": unittest.main()

class MobilityUI(unittest.TestCase):
    def test_wired_server_computed_and_labelled(self):
        js = (WEB / "mobility_ui.js").read_text(); sh = (WEB / "shell.js").read_text(); idx = (WEB / "index.html").read_text()
        self.assertIn('post("/api/lab/mobility"', js); self.assertIn("window.AeroMobility.panel()", sh); self.assertIn("mobility_ui.js", idx)
        self.assertIn("SYNTHETIC EXAMPLE", js); self.assertIn("never zero", js); self.assertIn("S.mobility", js)
        self.assertNotRegex(code_only(js), r"fare\s*\+|/\s*60\s*\*|value_of_time_usd_per_h\s*\*|\.fare\s*[+*]")   # generalized cost is computed on the server only
    def test_states_and_focus(self):
        js = (WEB / "mobility_ui.js").read_text()
        for s in ("m.busy", "m.err", 'role: "alert"', "Out of date", "No options yet", "focus()"): self.assertIn(s, js)
