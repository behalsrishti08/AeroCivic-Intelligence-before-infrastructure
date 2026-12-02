#!/usr/bin/env python3
"""Read-only probe of candidate GIS services and a user-placed FAA DOF file. Run on YOUR machine (needs network). Calls only public metadata/query endpoints, no model, no cost.
Writes experimental/results/probe_sources.json. Nothing is promoted into the registry automatically."""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE.parent))
PTS = dict(suntrax=(28.10376, -81.88522), lakeland=(28.0395, -81.9498), orlando=(28.5383, -81.3792), palm_beach_unincorp=(26.62, -80.40))
SERVICES = {
 "fdot_aadt": ("https://services1.arcgis.com/O1JpcwDW8sjYuddV/ArcGIS/rest/services/Annual_Average_Daily_Traffic_TDA/FeatureServer/0", "YEAR_,ROADWAY,DESC_FRM,DESC_TO,AADT,COUNTY", 250),
 "orange_flu_21": ("https://ocgis4.ocfl.net/arcgis/rest/services/AGOL_Open_Data/MapServer/21", "*", 0),
 "orange_zoning_51": ("https://ocgis4.ocfl.net/arcgis/rest/services/AGOL_Open_Data/MapServer/51", "*", 0),
 "orlando_zoning_82": ("https://ocgis4.ocfl.net/arcgis/rest/services/AGOL_Open_Data/MapServer/82", "*", 0),
 "orlando_flu_83": ("https://ocgis4.ocfl.net/arcgis/rest/services/AGOL_Open_Data/MapServer/83", "*", 0),
 "lakeland_cd_service": ("https://gis.lakelandgov.net/arcgis/rest/services/Services/Lakeland10_CD_Data/MapServer", None, 0)}
def get(u, t=25):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "AeroCivic-lab-probe/1 (research)"}), timeout=t) as r: return json.loads(r.read())
out = {"probed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "services": {}}
for k, (url, fields, buf) in SERVICES.items():
    r = {"url": url}
    try:
        m = get(url + "?f=json"); r["name"] = m.get("name") or m.get("mapName"); r["geometry"] = m.get("geometryType"); r["fields"] = [f["name"] for f in m.get("fields", [])][:40]; r["max_record_count"] = m.get("maxRecordCount")
        r["copyright"] = m.get("copyrightText"); r["description"] = (m.get("description") or "")[:300]; r["last_edit"] = (m.get("editingInfo") or {}).get("dataLastEditDate"); r["sr"] = (m.get("extent") or m.get("fullExtent") or {}).get("spatialReference")
        if "layers" in m: r["layers"] = [(l["id"], l["name"]) for l in m["layers"]]
        if fields:
            r["queries"] = {}
            for pk, (la, lo) in PTS.items():
                q = dict(geometry=f"{lo},{la}", geometryType="esriGeometryPoint", inSR=4326, spatialRel="esriSpatialRelIntersects", outFields=fields, returnGeometry="false", f="json")
                if buf: q.update(distance=buf, units="esriSRUnit_Meter")
                try: d = get(url + "/query?" + urllib.parse.urlencode(q)); r["queries"][pk] = dict(error=d.get("error"), n=len(d.get("features", [])), first=(d.get("features") or [{}])[0].get("attributes"))
                except Exception as e: r["queries"][pk] = dict(exception=str(e)[:120])
    except Exception as e: r["exception"] = str(e)[:200]
    out["services"][k] = r; print(k, "->", r.get("name") or r.get("exception"), {p: (v.get("n"), v.get("error") and "ERR") for p, v in r.get("queries", {}).items()})
try:
    from experimental.lab import dof
    f = dof.latest_file(); d = {"file": f.name if f else None}
    if f:
        n = bad = 0; cur = ""; states = {}
        with open(f, encoding="latin-1") as fh:
            for i, ln in enumerate(fh):
                if i == 0: cur = ln[2:26].strip(); continue
                if i < 4: continue
                n += 1; rec = dof.parse_line(ln)
                if not rec: bad += 1
                else: states[rec["oas"]] = states.get(rec["oas"], 0) + 1
        d.update(currency=cur, records=n, unparsed=bad, fl_records=states.get("12"), sample=dof.query(28.10376, -81.88522, 5000)["hits"][:3], note="parse validity = column layout matches the FAA ReadMe on a real file; unparsed must be 0 or explained")
    out["dof"] = d; print("DOF:", {k: v for k, v in d.items() if k != "sample"})
except Exception as e: out["dof"] = dict(exception=str(e)[:200]); print("DOF probe failed:", e)
(HERE / "results/probe_sources.json").write_text(json.dumps(out, indent=1, default=str)); print("wrote experimental/results/probe_sources.json")
