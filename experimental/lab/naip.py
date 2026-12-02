"""Same-origin, opt-in cache for USGS National Map imagery tiles (USDA/USGS orthoimagery, mostly NAIP in Florida).
Why a proxy: the page's Content-Security-Policy allows images only from its own origin, and we do not relax it. The browser asks THIS server; this server (only when started with --naip)
fetches a tile from one fixed USGS host and stores it on disk, so later use is offline.
Terms (checked 2026-11-27): USGS states National Map services and data are free and in the public domain, and the National Map help page states there are no use restrictions on the services.
Crediting USGS is a courtesy. Limits kept anyway: fixed upstream host, Florida area only, zoom <= 18, small timeouts and size cap, low concurrency, on-disk cache."""
import time, math, threading, urllib.request
from pathlib import Path
UPSTREAM = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}"
ATTRIBUTION = "Imagery: USDA and USGS, The National Map (public domain). Map services and data available from U.S. Geological Survey, National Geospatial Program."
FL = (-87.7, 24.3, -79.8, 31.1); MAXZ = 18; MAX_BYTES = 400_000
_sem = threading.Semaphore(4)
def bounds(z, x, y):
    n = 2 ** z; lon = lambda i: i / n * 360 - 180; lat = lambda j: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * j / n))))
    return lon(x), lat(y + 1), lon(x + 1), lat(y)
def in_florida(z, x, y):
    w, s, e, n = bounds(z, x, y); return not (e < FL[0] or w > FL[2] or n < FL[1] or s > FL[3])
def valid(z, x, y):
    return all(isinstance(v, int) and not isinstance(v, bool) for v in (z, x, y)) and 0 <= z <= MAXZ and 0 <= x < 2 ** z and 0 <= y < 2 ** z and in_florida(z, x, y)
def default_fetch(z, x, y):
    req = urllib.request.Request(UPSTREAM.format(z=z, y=y, x=x), headers={"User-Agent": "AeroCivicLab/0.1 (research prototype; cached; contact: project owner)"})
    with urllib.request.urlopen(req, timeout=10) as r:
        ct = r.headers.get("Content-Type", ""); b = r.read(MAX_BYTES + 1)
    if not ct.startswith("image/") or len(b) > MAX_BYTES or len(b) < 100: raise ValueError("unexpected upstream response")
    return ct, b
class Tiles:
    def __init__(self, cache_dir, live=False, fetch=default_fetch): self.dir = Path(cache_dir); self.live = live; self.fetch = fetch; self.stats = dict(hits=0, fetched=0, misses=0, errors=0); self._inflight = {}; self._guard = threading.Lock()
    def count(self):
        """Cached tile count. Walking every tile directory took ~0.3 s per /status call, so the answer is reused for 30 s (status display only)."""
        now = time.monotonic(); c = getattr(self, "_cnt", None)
        if c and now - c[0] < 30: return c[1]
        n = sum(1 for _ in self.dir.rglob('*.img')) if self.dir.exists() else 0; self._cnt = (now, n); return n
    def mode(self): return "live (fetches from USGS, caches on disk)" if self.live else "cache only (no network)"
    def path(self, z, x, y): return self.dir / str(z) / str(y) / f"{x}.img"
    def get(self, z, x, y):
        """Return (content_type, bytes) or None. Disk cache first; concurrent requests for the same missing tile share one upstream fetch (dedup)."""
        if not valid(z, x, y): return None
        p = self.path(z, x, y); k = (z, x, y)
        r = self._read(p)
        if r: self.stats["hits"] += 1; return r
        if not self.live: self.stats["misses"] += 1; return None
        with self._guard:
            lk = self._inflight.setdefault(k, threading.Lock())
        with lk:
            try:
                r = self._read(p)
                if r: self.stats["deduped"] = self.stats.get("deduped", 0) + 1; return r
                with _sem:
                    try: ct, b = self.fetch(z, x, y)
                    except Exception: self.stats["errors"] += 1; return None
                p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_suffix(".part"); tmp.write_bytes(b); tmp.replace(p); self.stats["fetched"] += 1; return ct, b
            finally:
                with self._guard: self._inflight.pop(k, None)
    @staticmethod
    def _read(p):
        try: b = p.read_bytes()
        except OSError: return None
        return ("image/png" if b[:4] == b"\x89PNG" else "image/jpeg"), b
