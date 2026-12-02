"""Stitch shell and Decision Insights (batch 2.5): one navigation logic (the sidebar drives the existing journey buttons), real data only, honest unavailable states."""
import re, unittest
from pathlib import Path
WEB = Path(__file__).resolve().parents[1] / "web"
def nocomments(js): return re.sub(r"/\*.*?\*/", "", js, flags=re.S)
class StitchShell(unittest.TestCase):
    def setUp(self): self.js = nocomments((WEB / "stitch_shell.js").read_text()); self.css = (WEB / "stitch.css").read_text(); self.idx = (WEB / "index.html").read_text()
    def test_loaded_and_sidebar_reuses_journey(self):
        self.assertIn("stitch.css", self.idx); self.assertIn("stitch_shell.js", self.idx); self.assertLess(self.idx.index("journey.js"), self.idx.index("stitch_shell.js"))
        self.assertIn('#ux-journey .jv[data-verb=', self.js); self.assertIn("MutationObserver", self.js)
        for k in ("explore", "design", "investigate", "improve", "understand", "coordinate"): self.assertIn(f'["{k}"', self.js)
        self.assertNotIn("<nav", self.js); self.assertNotRegex(self.js, r'h\("nav"')   # a legacy rule hides every nav element (shell.css)
    def test_insights_uses_real_results_only(self):
        self.assertIn("AeroInvest", self.js); self.assertIn("engineering.stress.summary", self.js)
        for fake in ("620,000", "99.8", "10k Runs", "Validated 10", "LMEU", "Confidence index", "Year 4.3", "savings", "Savings"): self.assertNotIn(fake, self.js)
        for honest in ("Decision insights appear after an investigation", "Proposed physical experiments", "Out of date", "Offline engine", "not an approval"): self.assertIn(honest, self.js)
        self.assertNotIn("not built yet", self.js)   # the planner exists (Coordinate); the Insights page must not contradict it
    def test_status_pill_is_real(self):
        self.assertIn('fetch("/api/lab/status")', self.js); self.assertIn("code_changed_since_start", self.js); self.assertNotIn("System Healthy", self.js)
    def test_fonts_declared_same_origin_with_fallbacks(self):
        self.assertIn("url(fonts/Newsreader-Variable.woff2)", self.css); self.assertIn("url(fonts/PlusJakartaSans-Variable.woff2)", self.css); self.assertNotRegex(self.css, r"https?://")
        self.assertIn("Georgia,serif", self.css); self.assertTrue((WEB / "fonts" / "README.md").exists())
    def test_understand_hooks_insights(self):
        self.assertIn('U.stage === "understand" && window.AeroInsights', (WEB / "shell.js").read_text())
if __name__ == "__main__": unittest.main()
