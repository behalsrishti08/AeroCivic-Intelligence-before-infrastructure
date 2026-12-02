"""Fetch Florida county and incorporated-place boundaries (U.S. Census TIGERweb, public domain) for geographic jurisdiction resolution. RUN BY YOU (needs network).
  python3 experimental/scripts/fetch_geo.py            # writes experimental/data/geo/boundaries/fl_counties.geojson and fl_places.geojson
  python3 experimental/scripts/fetch_geo.py --check    # tries each point layer at the SunTrax demo point and prints what each service returns (no files written)
Boundaries are slightly simplified (about 55 m) to stay small; that tolerance is recorded in the provenance and is far smaller than the uncertainty of a conceptual point.
Source: https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb  (layer names are discovered, not hard-coded; the vintage text comes from the service itself)."""
import argparse, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
BASE = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb"; OUT = ROOT / "experimental/data/geo/boundaries"
def get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AeroCivic-lab/0.1 (hackathon research)"}), timeout=timeout) as r: return json.loads(r.read())
def find(service_hint, layer_name):
    svcs = [s["name"] for s in get(BASE + "?f=json").get("services", []) if service_hint.lower() in s["name"].lower() and s["type"] == "MapServer"]
    for sv in svcs:
        d = get(f"https://tigerweb.geo.census.gov/arcgis/rest/services/{sv}/MapServer?f=json")
        for l in d.get("layers", []):
            if l["name"].lower() == layer_name.lower(): return f"https://tigerweb.geo.census.gov/arcgis/rest/services/{sv}/MapServer/{l['id']}", d.get("serviceDescription", "")
    raise RuntimeError(f"no service matching '{service_hint}' with layer '{layer_name}'")
def pull(layer, where, fields):
    feats, off = [], 0
    while True:
        q = dict(where=where, outFields=fields, f="geojson", outSR=4326, returnGeometry="true", maxAllowableOffset=0.0005, resultOffset=off, resultRecordCount=500)
        d = get(layer + "/query?" + urllib.parse.urlencode(q), 120); f = d.get("features", []); feats += f
        if len(f) < 500: return feats
        off += 500
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    if a.check:
        from lab import geo as G
        fx = G.Facts(live=True, cache="/tmp/aerocivic_geo_check")
        for l in G.LAYERS:
            r = fx.query_one(l, 28.10376, -81.88522); print(f"{l['id']:20} {r['status']:14} {(r.get('message') or json.dumps(r.get('attributes', [])[:1]))[:150]}")
        return
    OUT.mkdir(parents=True, exist_ok=True); now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for kind, hint, lname, where, fields, expect in (("counties", "State_County", "Counties", "STATE='12'", "NAME,GEOID,STATE,COUNTY", 67), ("places", "Places_CouSub", "Incorporated Places", "STATE='12'", "NAME,GEOID,STATE,PLACE", 300)):
        layer, desc = find(hint, lname); feats = pull(layer, where, fields)
        if kind == "counties" and len(feats) != expect: sys.exit(f"expected {expect} Florida counties, got {len(feats)}; not writing")
        prov = dict(source="U.S. Census Bureau TIGERweb", layer_url=layer, retrieved_at=now, service_description=desc[:300], simplification_deg=0.0005, features=len(feats), licence="public domain (U.S. government work)", limitation="Statistical/legal-area approximations at the service's stated vintage; annexations since then are not reflected.")
        (OUT / f"fl_{kind}.geojson").write_text(json.dumps(dict(type="FeatureCollection", provenance=prov, features=feats))); print(f"{kind}: {len(feats)} features from {layer}")
if __name__ == "__main__": main()
