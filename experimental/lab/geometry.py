"""Pure geometry. Results are geometric facts, never suitability findings."""
import math
R_KM = 6371.0088
def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2); dp = p2 - p1; dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_KM * math.asin(math.sqrt(a))
KM_PER_NM = 1.852; FT_PER_KM = 3280.839895
def nearest(lat, lon, features, k=3, kinds=None):
    """features: GeoJSON Points. Returns list of dicts sorted by distance."""
    rows = []
    for f in features:
        g = f.get("geometry") or {}
        if g.get("type") != "Point": continue
        pr = f.get("properties") or {}
        if kinds and pr.get("facility_kind") not in kinds: continue
        x, y = g["coordinates"][:2]; d = haversine_km(lat, lon, y, x)
        rows.append(dict(name=pr.get("name"), ident=pr.get("ident"), facility_kind=pr.get("facility_kind"), feature_status=pr.get("feature_status"),
                         distance_km=round(d, 3), distance_nm=round(d / KM_PER_NM, 3), distance_ft=round(d * FT_PER_KM)))
    rows.sort(key=lambda r: r["distance_km"]); return rows[:k]
def nearest_jurisdiction(lat, lon, jurisdictions, max_km=60):
    """jurisdictions: [{name, lat, lon}] schematic centres. Reports nearest centre only; this is NOT a boundary test."""
    best = None
    for j in jurisdictions:
        d = haversine_km(lat, lon, j["lat"], j["lon"])
        if best is None or d < best[0]: best = (d, j["name"])
    if best is None: return dict(jurisdiction=None, method="none")
    return dict(jurisdiction=best[1] if best[0] <= max_km else None, distance_km=round(best[0], 1), max_km=max_km,
                method="nearest schematic city centre; NOT a boundary test. Replace with official boundary polygons before any claim about which jurisdiction governs a point.")
