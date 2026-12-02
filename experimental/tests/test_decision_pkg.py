"""Integrity of the vendored decision package: its ORIGINAL 70 tests pass, and every file except decision.py's import block is byte-identical to the delivered zip (hashes in VENDOR.md)."""
import hashlib, re, subprocess, sys, unittest
from pathlib import Path
PKG = Path(__file__).resolve().parents[1] / "lab" / "decision"
class Package(unittest.TestCase):
    def test_original_70_tests_pass(self):
        r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(PKG), "-p", "test_*.py"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:]); self.assertIn("Ran 70 tests", r.stderr)
    def test_files_match_the_delivered_package(self):
        want = dict(re.findall(r"- `([^`]+)` `([0-9a-f]{64})`", (PKG / "VENDOR.md").read_text())); self.assertEqual(len(want), 10)
        for f, h in want.items():
            got = (PKG / f).read_bytes()
            if f == "decision.py":   # the only change: relative imports with a fallback to the original ones
                orig = got.decode().replace('try:   # vendored into experimental/lab/decision (package import); the fallback keeps the original standalone layout working\n    from .economics import Alternative, comparable, nonnegative\n    from .regional import Journey, compare\nexcept ImportError:\n    from economics import Alternative, comparable, nonnegative\n    from regional import Journey, compare\n', 'from economics import Alternative, comparable, nonnegative\nfrom regional import Journey, compare\n').encode()
                self.assertEqual(hashlib.sha256(orig).hexdigest(), h, f)
            else: self.assertEqual(hashlib.sha256(got).hexdigest(), h, f)
    def test_licensed(self):
        lic = (PKG.parents[2] / "LICENSE").read_text(); self.assertIn("Apache License", lic); self.assertIn("Version 2.0, January 2004", lic)
        self.assertIn("Apache-2.0", (PKG / "VENDOR.md").read_text())
if __name__ == "__main__": unittest.main()
