#!/usr/bin/env python3
"""RUN ON YOUR MAC (needs network; free public data). Downloads Florida aviation facilities from the NTAD ArcGIS FeatureServer and writes a raw GeoJSON plus a
.meta.json sidecar (url, retrieved_on, sha256, licence as stated by the data.gov catalog). Makes no paid call. Usage: python3 experimental/scripts/fetch_ntad.py"""
import hashlib, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
URL = "https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_Aviation_Facilities/FeatureServer/0/query"
OUT = Path(__file__).resolve().parents[1] / "data" / "geo" / "ntad_aviation_fl_raw.geojson"
def get(params):
    with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(params), timeout=60) as r: return json.load(r)
def main():
    env = "-87.7,24.3,-79.8,31.1"; feats, off = [], 0
    while True:
        d = get(dict(where="1=1", geometry=env, geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects", outFields="*", outSR=4326, f="geojson", resultOffset=off, resultRecordCount=1000))
        fs = d.get("features", []); feats += fs
        if len(fs) < 1000 and not d.get("exceededTransferLimit"): break
        off += len(fs)
    raw = json.dumps(dict(type="FeatureCollection", features=feats)).encode(); OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_bytes(raw)
    meta = dict(source_id="NTAD_Aviation_Facilities", url=URL, retrieved_on=time.strftime("%Y-%m-%d"), dataset_version="NTAD Aviation Facilities FeatureServer layer 0 (updated every 28 days by FAA/BTS); retrieved " + time.strftime("%Y-%m-%d"),
                licence="CC0-1.0 as stated in data.gov catalog metadata", licence_status="stated_in_catalog_unconfirmed", sha256=hashlib.sha256(raw).hexdigest(), record_count=len(feats))
    OUT.with_suffix(".meta.json").write_text(json.dumps(meta, indent=1)); print("wrote", OUT, len(feats), "features")
if __name__ == "__main__": sys.exit(main())
