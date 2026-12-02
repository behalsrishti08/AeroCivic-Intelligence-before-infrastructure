"""FAA DOF parser validated against records checked by hand (coordinates recomputed from degrees/minutes/seconds, heights in feet, README accuracy and lighting tables) and by an independent token-based parser over every real record."""
import re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import dof as D
RAW = {'12-143123': '12-143123 U US FL KEY WEST         24 32 43.00N 081 48 11.00W TOWER              1 00040 00045 N 4 D N 2019ASO16739OE A 2020064 ', '12-020532': '12-020532 O US FL KEY WEST         24 32 45.00N 081 48 17.00W TOWER              1 00300 00306 R 5 D P 2010ASO02279OE A 2012012 ', '12-181375': '12-181375 O US FL TAMPA            27 59 55.76N 082 32 14.84W BLDG               1 00041 00065 N 1 A N 2020ASO33548OE A 2022035 ', '12-168495': '12-168495 O US FL PENSACOLA        30 28 00.84N 087 12 10.44W TOWER              1 00040 00131 N 1 A N 2019ASO25096OE A 2021139 ', '12-020512': '12-020512 O US FL MIAMI            25 58 01.07N 080 12 42.62W TOWER              1 01042 01049 H 1 B N 2022ASO40955OE C 2026152 ', '12-022667': '12-022667 O US FL KEY WEST         24 33 18.50N 081 45 07.91W BLDG               1 00034 00036 U 1 A U                A 2012033 '}
EXP = {'12-143123': {'lat': 24.545278, 'lon': -81.803056, 'agl': 40, 'amsl': 45, 'status': 'unverified', 'light': 'none', 'hacc': '±250 ft', 'vacc': '±50 ft'}, '12-020532': {'lat': 24.545833, 'lon': -81.804722, 'agl': 300, 'amsl': 306, 'status': 'verified', 'light': 'red', 'hacc': '±500 ft', 'vacc': '±50 ft'}, '12-181375': {'lat': 27.998822, 'lon': -82.537456, 'agl': 41, 'amsl': 65, 'status': 'verified', 'light': 'none', 'hacc': '±20 ft', 'vacc': '±3 ft'}, '12-168495': {'lat': 30.4669, 'lon': -87.2029, 'agl': 40, 'amsl': 131, 'status': 'verified', 'light': 'none', 'hacc': '±20 ft', 'vacc': '±3 ft'}, '12-020512': {'lat': 25.966964, 'lon': -80.211839, 'agl': 1042, 'amsl': 1049, 'status': 'verified', 'light': 'high-intensity white strobe and red', 'hacc': '±20 ft', 'vacc': '±10 ft'}, '12-022667': {'lat': 24.555139, 'lon': -81.752197, 'agl': 34, 'amsl': 36, 'status': 'verified', 'light': 'unknown', 'hacc': '±20 ft', 'vacc': '±3 ft'}}
class Hand(unittest.TestCase):
    def test_hand_checked_records(self):
        for k, line in RAW.items():
            r = D.parse_line(line + " " * 5); e = EXP[k]
            self.assertAlmostEqual(r["lat"], e["lat"], places=5); self.assertAlmostEqual(r["lon"], e["lon"], places=5); self.assertLess(r["lon"], 0)
            self.assertEqual((r["agl_ft"], r["amsl_ft"], r["status"], r["lighting"], r["horizontal_accuracy"], r["vertical_accuracy"]), (e["agl"], e["amsl"], e["status"], e["light"], e["hacc"], e["vacc"]))
    def test_accuracy_tables_complete(self):
        self.assertEqual(sorted(D.HACC), list("123456789")); self.assertEqual(sorted(D.VACC), list("ABCDEFGHI")); self.assertEqual(D.HACC["7"], "±1/2 NM")
    def test_independent_token_parser_agrees_on_every_real_record(self):
        f = ROOT / "experimental/cache/dof/12-FL.dat"
        if not f.exists(): self.skipTest("no DOF file")
        pat = re.compile(r"^12-(\d+) ([OU]) US FL (.{16}) (\d\d) (\d\d) ([\d.]+)([NS]) (\d\d\d) (\d\d) ([\d.]+)([EW]) .{18} (\d) (\d{5}) (\d{5}) ")
        n = 0
        with open(f, encoding="latin-1") as fh:
            for i, ln in enumerate(fh):
                if i < 4 or ln[2:3] != "-": continue
                m = pat.match(ln); self.assertIsNotNone(m, ln[:90]); r = D.parse_line(ln)
                lat = (int(m[4]) + int(m[5]) / 60 + float(m[6]) / 3600) * (1 if m[7] == "N" else -1); lon = (int(m[8]) + int(m[9]) / 60 + float(m[10]) / 3600) * (1 if m[11] == "E" else -1)
                self.assertAlmostEqual(r["lat"], lat, places=5); self.assertAlmostEqual(r["lon"], lon, places=5); self.assertEqual((r["agl_ft"], r["amsl_ft"], r["verified"]), (int(m[13]), int(m[14]), m[2] == "O")); n += 1
        self.assertGreater(n, 44000)
if __name__ == "__main__": unittest.main()
