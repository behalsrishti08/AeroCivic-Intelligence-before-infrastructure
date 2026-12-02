#!/usr/bin/env python3
"""Pre-cache USGS imagery tiles around the camera presets so the demo works offline. Run on a networked machine: python3 experimental/scripts/prefetch_naip.py [--max-tiles 1500]
Public-domain source (see lab/naip.py). Florida only, zoom 8..17, capped."""
import argparse, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from experimental.lab import naip as N
SITES = {"suntrax": (28.1188, -81.8339, 3.0), "lakeland": (28.04, -81.95, 4.0), "orlando": (28.54, -81.38, 5.0), "palm_beach": (26.71, -80.05, 5.0)}  # lat, lon, half-width km (schematic centres)
def tiles(lat, lon, km, z):
    n = 2 ** z; dx = km / (40075 * math.cos(math.radians(lat)) / n); dy = km / (40075 / n); cx = (lon + 180) / 360 * n; cy = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return [(z, x, y) for x in range(int(cx - dx), int(cx + dx) + 1) for y in range(int(cy - dy), int(cy + dy) + 1)]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max-tiles", type=int, default=1500); ap.add_argument("--zmax", type=int, default=16); a = ap.parse_args()
    t = N.Tiles(ROOT / "experimental/cache/naip", live=True); want = []
    for z in range(8, a.zmax + 1):
        for lat, lon, km in SITES.values(): want += tiles(lat, lon, km, z)
    want = sorted(set(want))[: a.max_tiles]; print(len(want), "tiles to ensure (cached ones are skipped)")
    for i, (z, x, y) in enumerate(want): t.get(z, x, y); print("\r", i + 1, t.stats, end="")
    print("\ndone", t.stats)
if __name__ == "__main__": main()
