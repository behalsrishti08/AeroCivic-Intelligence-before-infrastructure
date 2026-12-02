"""Bounded local spatial query over a user-supplied FAA Digital Obstacle File (.dat).
Layout per FAA DOF ReadMe (05-21-2026): 127-char fixed-width records. No network access, no redistribution:
the file is downloaded by the user from the FAA and read in place from cache/dof/."""
import math, re, time
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
DOF_DIR = HERE / "cache/dof"
README = "https://www.faa.gov/air_traffic/flight_info/aeronav/digital_products/dof/media/DOF_README_05-21-2026.pdf"
LIGHT = dict(R="red", D="medium-intensity white strobe and red", H="high-intensity white strobe and red", M="medium-intensity white strobe", S="high-intensity white strobe", F="flood", C="dual medium catenary", W="synchronized red", L="lighted, type unknown", N="none", U="unknown")
HACC = {"1": "±20 ft", "2": "±50 ft", "3": "±100 ft", "4": "±250 ft", "5": "±500 ft", "6": "±1000 ft", "7": "±1/2 NM", "8": "±1 NM", "9": "unknown"}   # DOF_README accuracy table
VACC = dict(A="±3 ft", B="±10 ft", C="±20 ft", D="±50 ft", E="±125 ft", F="±250 ft", G="±500 ft", H="±1000 ft", I="unknown")

def _dms(d, m, s, h):
    v = int(d) + int(m) / 60 + float(s) / 3600
    return -v if h in ("S", "W") else v

def parse_line(ln):
    """Return a dict for one record, or None if the line does not match the documented layout."""
    if len(ln.rstrip("\n")) < 127 or ln[2] != "-": return None
    try:
        lat = _dms(ln[35:37], ln[38:40], ln[41:46], ln[46]); lon = _dms(ln[48:51], ln[52:54], ln[55:60], ln[60])
    except ValueError: return None
    f = lambda a, b: ln[a - 1:b].strip()
    agl = f(84, 88); amsl = f(90, 94)
    return dict(oas=f(1, 2), number=f(4, 9), verified=f(11, 11) == "O", status="verified" if f(11, 11) == "O" else "unverified" if f(11, 11) == "U" else f(11, 11),
                state=f(16, 17), city=f(19, 34), lat=round(lat, 6), lon=round(lon, 6), type=f(63, 80), quantity=f(82, 82),
                agl_ft=int(agl) if agl.isdigit() else None, amsl_ft=int(amsl) if amsl.isdigit() else None,
                lighting=LIGHT.get(f(96, 96), f(96, 96)), horizontal_accuracy=HACC.get(f(98, 98), f"code {f(98, 98)}"), vertical_accuracy=VACC.get(f(100, 100), f"code {f(100, 100)}"),
                faa_study=f(104, 117), action=f(119, 119), julian_date=f(121, 127))

def _hav(la1, lo1, la2, lo2):
    p = math.pi / 180; a = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(a))

def latest_file(d=None):
    d = Path(d or DOF_DIR)
    fs = sorted(x for x in d.glob("*") if x.suffix.lower() == ".dat") if d.exists() else []
    return fs[-1] if fs else None

_QC = {}
def query(lat, lon, radius_m=3000, env=None, d=None, limit=25):
    f = latest_file(d)
    key = (f and str(f), f and f.stat().st_mtime if hasattr(f, "stat") else None, round(lat, 5), round(lon, 5), radius_m, env, limit)
    if key not in _QC:
        if len(_QC) > 64: _QC.clear()
        _QC[key] = _query(lat, lon, radius_m, env, d, limit)
    return _QC[key]
def _query(lat, lon, radius_m=3000, env=None, d=None, limit=25):
    """env = (west_m, south_m, east_m, north_m) offsets from the point (the layout envelope), else a circle."""
    f = latest_file(d)
    if not f: return None
    if env:
        dl = lambda m: m / (111320 * math.cos(math.radians(lat))); dn = lambda m: m / 110574
        box = (lat + dn(env[1]), lat + dn(env[3]), lon + dl(env[0]), lon + dl(env[2]))
    else:
        dn = radius_m / 110574; dl = radius_m / (111320 * math.cos(math.radians(lat))); box = (lat - dn, lat + dn, lon - dl, lon + dl)
    la0, la1 = int(abs(box[0])), int(abs(box[1])); hits = []; n = 0; currency = ""
    with open(f, encoding="latin-1") as fh:
        for i, ln in enumerate(fh):
            if i == 0: currency = ln[2:26].strip(); continue
            if i < 4 or ln[2:3] != "-": continue
            try: dd = int(ln[35:37])
            except ValueError: continue
            if dd < min(la0, la1) or dd > max(la0, la1): continue
            r = parse_line(ln)
            if not r: continue
            n += 1
            if box[0] <= r["lat"] <= box[1] and box[2] <= r["lon"] <= box[3]:
                r["distance_m"] = int(_hav(lat, lon, r["lat"], r["lon"]))
                if env or r["distance_m"] <= radius_m: hits.append(r)
    hits.sort(key=lambda r: r["distance_m"])
    import hashlib; return dict(file=f.name, file_sha256=hashlib.sha256(f.read_bytes()).hexdigest()[:16], vintage=dict(data_currency=currency, layout_readme_date="2026-05-21 (DOF_README)", note="currency date is the data vintage; the README date is the format document"), currency=currency, scanned_records=n, count=len(hits), hits=hits[:limit], truncated=len(hits) > limit)
