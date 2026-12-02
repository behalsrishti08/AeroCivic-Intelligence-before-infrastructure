#!/usr/bin/env python3
"""Offline build of lab data files into experimental/data/. No network, no model. Usage (repo root): python3 experimental/scripts/build_all.py
Inventory is built only if experimental/data/geo/ntad_aviation_fl_raw.geojson (+ .meta.json) exists (run scripts/fetch_ntad.py first); otherwise only reference markers are written and the output says so."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"):
    sys.path.insert(0, str(p))
from experimental.lab import geometry, places, frontier, inventory, graphbuild, coverage, tracebuild, provenance
import xref_index as X
OUT = ROOT / "experimental" / "data"
def w(name, obj): (OUT / name).parent.mkdir(parents=True, exist_ok=True); (OUT / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False)); print("wrote", name)
def main():
    b = json.loads((ROOT / "aerocivic/data/bundle.json").read_text()); ps = [json.loads(l) for l in (ROOT / "results/passages.jsonl").read_text().splitlines() if l.strip()]
    marks = inventory.reference_markers(b); raw = OUT / "geo/ntad_aviation_fl_raw.geojson"
    if raw.exists(): inv = inventory.build(raw, extra_markers=marks); inv["status"] = "built_from_ntad"
    else:
        inv = dict(type="FeatureCollection", fixture=False, inventory_version="inv-0.1", features=marks, status="markers_only_ntad_not_fetched",
                   notice="NTAD facilities NOT loaded: run experimental/scripts/fetch_ntad.py on a networked machine. Only reference markers are present.")
        assert not provenance.validate_collection(inv)
    ver = {f["properties"]["ident"]: f for f in inv["features"] if f["properties"]["feature_status"] == "verified_geographic" and f["properties"].get("ident")}; rec = []
    for f in list(inv["features"]):
        pr = f["properties"]; o = ver.get(pr.get("ident")) if pr["feature_status"] == "reference_marker" and pr.get("ident") else None
        if o:   # the cited dataset now has this facility: keep the dataset record, drop the secondary-source marker, and say so
            km = geometry.haversine_km(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], o["geometry"]["coordinates"][1], o["geometry"]["coordinates"][0])
            rec.append(dict(ident=pr["ident"], dropped_marker=pr["name"], marker_source=pr["source"]["id"], kept_record=o["properties"]["name"], offset_m=round(km * 1000), rule="NTAD record kept; secondary-source marker removed")); inv["features"].remove(f)
    if rec: inv["reconciliation"] = rec; print("reconciled", rec)
    w("geo/inventory.geojson", inv); g = graphbuild.build(b, ps, X.build_index(ps)); assert graphbuild.validate(g)["ok"]; w("graph.json", g)
    w("places.json", places.build(inv)); w("frontier.json", frontier.corpus(X.build_index(ps))); w("coverage.json", coverage.build(b)); w("traces.json", tracebuild.build(ROOT)); print("inventory status:", inv["status"], "features:", len(inv["features"]))
if __name__ == "__main__": main()
