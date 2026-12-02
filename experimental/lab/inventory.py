"""Build the geographic inventory from a RAW authoritative GeoJSON (downloaded by scripts/fetch_ntad.py) plus a sidecar .meta.json.
Refuses input without provenance. A synthetic test fixture is allowed only with allow_fixture=True and is stamped fixture=true so the UI cannot show it as verified."""
import hashlib, json
from pathlib import Path
from .provenance import LABELS, sha256_obj, validate_collection

FL_BBOX = (-87.7, 24.3, -79.8, 31.1)  # lon_min, lat_min, lon_max, lat_max; coarse Florida box, then state attribute filter when present
K_IDENT = ("IDENT", "ident", "FAA_ID", "LocationID", "ARPT_ID", "faa_id")
K_NAME = ("FAC_NAME", "fac_name", "NAME", "name", "ARPT_NAME")
K_TYPE = ("SITE_TYPE_CODE", "TYPE_CODE", "type_code", "FAC_TYPE", "TYPE", "SITE_TYPE")
K_STATE = ("STATE_CODE", "state_code", "STATE", "STATE_NAME", "state_name")
KIND = (("HELI", "heliport"), ("SEAPLANE", "seaplane_base"), ("GLIDER", "gliderport"), ("BALLOON", "balloonport"), ("ULTRA", "ultralight"), ("AIRPORT", "airport"), ("ARPT", "airport"))
def _pick(pr, keys):
    for k in keys:
        if pr.get(k) not in (None, ""): return str(pr[k])
    return None
CODE = {"A": "airport", "H": "heliport", "C": "seaplane_base", "G": "gliderport", "U": "ultralight", "B": "balloonport"}  # FAA site-type letter codes as used by NTAD SITE_TYPE_CODE; shown to the user as reported
def _kind(t):
    u = (t or "").upper()
    if u in CODE: return CODE[u]
    for frag, k in KIND:
        if frag in u: return k
    return "other_or_unknown"
def _fl(pr, lon, lat):
    s = (_pick(pr, K_STATE) or "").upper()
    if s: return s in ("FL", "FLORIDA")
    return FL_BBOX[0] <= lon <= FL_BBOX[2] and FL_BBOX[1] <= lat <= FL_BBOX[3]

def build(raw_path, allow_fixture=False, extra_markers=()):
    raw_path = Path(raw_path); meta_path = raw_path.with_suffix(".meta.json")
    if not meta_path.exists(): raise ValueError("missing sidecar .meta.json (url, retrieved_on, dataset_version, licence): refusing input without provenance")
    meta = json.loads(meta_path.read_text()); raw_bytes = raw_path.read_bytes(); raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    for k in ("url", "retrieved_on", "dataset_version", "licence"):
        if not meta.get(k): raise ValueError(f"meta.{k} missing")
    fixture = bool(meta.get("fixture"))
    if fixture and not allow_fixture: raise ValueError("input is a test fixture; refusing to build a public inventory from it")
    if meta.get("sha256") and meta["sha256"] != raw_sha: raise ValueError("raw file hash does not match meta.sha256")
    fc = json.loads(raw_bytes); out = []; skipped = 0
    for f in fc.get("features", []):
        g = f.get("geometry") or {}
        if g.get("type") != "Point": skipped += 1; continue
        lon, lat = g["coordinates"][:2]; pr = f.get("properties") or {}
        if not _fl(pr, lon, lat): continue
        rec = dict(ident=_pick(pr, K_IDENT), name=_pick(pr, K_NAME), facility_kind=_kind(_pick(pr, K_TYPE)), faa_type=_pick(pr, K_TYPE), city=_pick(pr, ("CITY", "city")), county=_pick(pr, ("COUNTY_NAME", "county")),
               use=_pick(pr, ("FACILITY_USE_CODE",)), elevation_ft=pr.get("ELEV"), attributes_note="city, county, use and elevation are as reported in the cited dataset")
        out.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[round(lon, 6), round(lat, 6)]),
                        properties=dict(**rec, feature_status="verified_geographic", display_label=LABELS["verified_geographic"],
                                        source=dict(id=meta.get("source_id", "NTAD_Aviation_Facilities"), dataset_version=meta["dataset_version"], retrieved_on=meta["retrieved_on"],
                                                    licence=meta["licence"], licence_status=meta.get("licence_status", "stated_in_catalog_unconfirmed"), sha256=raw_sha, url=meta["url"]),
                                        record_sha256=sha256_obj(pr), original_attributes=pr)))
    out.extend(extra_markers)
    inv = dict(type="FeatureCollection", fixture=fixture, inventory_version="inv-0.1", raw_sha256=raw_sha, raw_features=len(fc.get("features", [])), skipped_non_point=skipped,
               florida_features=len(out) - len(extra_markers), features=out,
               notice=("TEST FIXTURE: synthetic points, NOT real facilities." if fixture else "Facility locations from the cited dataset as retrieved; not independently surveyed."))
    probs = validate_collection(inv)
    if probs: raise ValueError(f"inventory failed provenance validation: {probs[:3]}")
    return inv

def reference_markers(bundle):
    """Markers that are NOT verified facility locations: schematic jurisdiction centres from the app bundle, and SunTrax Heliport (FAA 67FA) from a secondary FAA-data reproduction."""
    ms = []
    for j in bundle.get("jurisdictions", []):
        if j.get("lat") is None: continue
        rec = dict(name=j["name"] + " (schematic city-centre marker)", ident=None, facility_kind="jurisdiction_marker", jurisdiction=j["name"])
        ms.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[j["lon"], j["lat"]]),
                       properties=dict(**rec, feature_status="reference_marker", display_label=LABELS["reference_marker"],
                                       source=dict(id="aerocivic-bundle-jurisdictions", dataset_version="bundle_version 1", retrieved_on="2026-11-27", licence="project data", sha256=sha256_obj(j)),
                                       note="Schematic centre used by the existing app. Not a boundary.")))
    lat = 28 + 6 / 60 + 40.2727 / 3600; lon = -(81 + 49 / 60 + 52.0105 / 3600)
    rec = dict(name="SunTrax Heliport (FAA 67FA)", ident="67FA", facility_kind="heliport")
    ms.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[round(lon, 6), round(lat, 6)]),
                   properties=dict(**rec, feature_status="reference_marker", display_label=LABELS["reference_marker"],
                                   source=dict(id="airnav-67FA", dataset_version="FAA information effective 14 MAY 2026 (as shown by AirNav)", retrieved_on="2026-11-27",
                                               licence="Facts reproduced by a third-party site; not an open-data licence. Replace with the NTAD record once fetched.", sha256=sha256_obj(dict(lat=lat, lon=lon, ident="67FA")), url="https://airnav.com/airport/67FA"),
                                   note="Secondary source. SkyVector lists a different reference point for the same facility (N28 7.13 / W81 50.03), so treat location as approximate until the NTAD record is checked.")))
    return ms
