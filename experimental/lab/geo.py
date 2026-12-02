"""Geographic jurisdiction resolution and point-fact layers (lab).
RESOLUTION: point-in-polygon against county and incorporated-place boundary files (U.S. Census cartographic/TIGER data, public domain), fetched once by scripts/fetch_geo.py into
experimental/data/geo/boundaries/. A grid index keeps lookups to microseconds. If boundary data is missing the answer is "unresolved": the lab NEVER guesses a jurisdiction from the
nearest city centre and NEVER substitutes another jurisdiction's evidence.
FACTS: per-point queries of public layers (flood zone, wetlands, airspace class, roads, population ...). Layers are lazy: nothing is queried until asked; results are cached on disk with
retrieval date; live network queries happen only with --geo-live. A fact is a MAP FACT at one point with source and limits. It is never a suitability, compliance or safety conclusion."""
import calendar, hashlib, json, math, re, threading, time, urllib.parse, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
BOUND = HERE / "data/geo/boundaries"; CACHE = HERE / "cache/geo"
CENSUS_NOTE = "U.S. Census Bureau boundaries are statistical/legal-area approximations at the stated vintage; annexations after that date are not reflected, and Census place boundaries are not a substitute for a city's or county's own jurisdiction record."
def _ring_contains(x, y, ring):
    inside = False; n = len(ring); j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]; xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: inside = not inside
        j = i
    return inside
def polygon_contains(x, y, poly):   # poly = [outer, hole, hole...]
    return _ring_contains(x, y, poly[0]) and not any(_ring_contains(x, y, h) for h in poly[1:])
def geom_polys(g):
    if not g: return []
    return [g["coordinates"]] if g["type"] == "Polygon" else (g["coordinates"] if g["type"] == "MultiPolygon" else [])
class GridIndex:
    def __init__(self, features, cell=0.25):
        self.cell, self.g, self.items = cell, {}, []
        for f in features:
            polys = geom_polys(f.get("geometry"))
            if not polys: continue
            xs = [p[0] for poly in polys for p in poly[0]]; ys = [p[1] for poly in polys for p in poly[0]]; k = len(self.items); self.items.append((f, polys))
            for cx in range(int(math.floor(min(xs) / cell)), int(math.floor(max(xs) / cell)) + 1):
                for cy in range(int(math.floor(min(ys) / cell)), int(math.floor(max(ys) / cell)) + 1): self.g.setdefault((cx, cy), []).append(k)
    def at(self, lon, lat):
        out = []
        for k in self.g.get((int(math.floor(lon / self.cell)), int(math.floor(lat / self.cell))), []):
            f, polys = self.items[k]
            if any(polygon_contains(lon, lat, p) for p in polys): out.append(f)
        return out
def _name(p): return (p.get("NAME") or p.get("BASENAME") or p.get("name") or "").strip()
def doc_key(name, known):
    """Map a boundary name ('Palm Beach County', 'Lakeland city') to a jurisdiction name used by the document corpus, or None. Exact normalised match only."""
    n = re.sub(r"\s+(county|city|town|village|cdp)$", "", name.strip(), flags=re.I).lower()
    return next((k for k in known if k.lower() == n), None)
class Boundaries:
    def __init__(self, root=BOUND):
        self.root = Path(root); self.counties = self.places = None; self.meta = {}
        for kind in ("counties", "places"):
            f = self.root / f"fl_{kind}.geojson"
            if f.exists():
                d = json.loads(f.read_text()); setattr(self, kind, GridIndex(d.get("features", []))); self.meta[kind] = d.get("provenance") or {}
    @property
    def available(self): return self.counties is not None
    def resolve(self, lat, lon, known=()):
        base = dict(point=dict(lat=lat, lon=lon), limitations=[CENSUS_NOTE, "Resolution identifies the geographic area only. It does not say which code applies to a proposed use, and it makes no determination."])
        if not self.available:
            return dict(base, status="unresolved", reason="No boundary dataset is loaded. Run experimental/scripts/fetch_geo.py. No jurisdiction is assumed.", county=None, municipality=None, unincorporated=None, applicable_local=None, doc_jurisdiction=None, datasets={})
        cs = self.counties.at(lon, lat)
        if not cs: return dict(base, status="outside_loaded_boundaries", reason="The point is not inside any loaded Florida county polygon (water, or outside Florida).", county=None, municipality=None, unincorporated=None, applicable_local=None, doc_jurisdiction=None, datasets=self.meta)
        county = _name(cs[0]["properties"]); ps = self.places.at(lon, lat) if self.places else None
        muni = _name(ps[0]["properties"]) if ps else None
        if self.places is None: unincorporated = None
        else: unincorporated = not ps
        primary = muni or county; dk = doc_key(primary, known) or None
        also = [county] if muni else []
        return dict(base, status="resolved", county=county, municipality=muni, unincorporated=unincorporated, applicable_local=primary, also_consider=also, doc_jurisdiction=dk,
                    corpus_coverage=("local code documents are captured for this jurisdiction" if dk else f"No local code documents are captured for {primary}: this is an evidence gap, not an absence of rules."),
                    basis="point-in-polygon", datasets=self.meta)
# ---------------- point-fact layers ----------------
LAYERS = [
    dict(id="fema_nfhl", export=True, group="Hazards", title="FEMA National Flood Hazard Layer: flood hazard zones", publisher="FEMA", service="https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer", layer_name="Flood Hazard Zones", fields="FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE", issues=["hazard-zones", "land-use"], who=["local", "fdot"],
         reuse="U.S. government data; FEMA states the service is for display and planning, effective FIRM panels govern.", limits="Effective regulatory flood maps are the FIRM panels; this is a digital compilation and can lag letters of map change. Not a flood determination.", url_status="located by web search 2026-11-27; layer id discovered on first query"),
    dict(id="nwi", export=True, group="Hazards", title="USFWS National Wetlands Inventory", publisher="U.S. Fish and Wildlife Service", service="https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer", layer_name="Wetlands", fields="ATTRIBUTE,WETLAND_TYPE,ACRES", issues=["hazard-zones", "noise-environment"], who=["local", "fdot"],
         reuse="Public data; USFWS asks users to cite the source and to read its data limitations.", limits="Mapped from aerial imagery at coarse scale; some wetlands are excluded or mis-mapped; not a jurisdictional wetland delineation.", url_status="located by web search 2026-11-27; unverified until first query"),
    dict(id="faa_class_airspace", group="Airspace", title="FAA class airspace (B, C, D, E surface areas)", publisher="FAA AIS open data hub", service="https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/arcgis/rest/services/Class_Airspace/FeatureServer", layer_name=None, layer_index=0, fields="NAME,CLASS,LOWER_VAL,UPPER_VAL,LOWER_UOM,UPPER_UOM", issues=["airspace-notice", "design-criteria"], who=["faa", "suntrax"],
         reuse="FAA open data; check the hub's terms. NOT for navigation.", limits="Not for flight planning. Says which charted class areas contain the point; it does not say whether an airspace authorisation or a 7460-1 notice is needed.", url_status="hub located by web search 2026-11-27; exact service path UNVERIFIED"),
    dict(id="census_bg", export=True, group="Community", title="Census 2020 block group population and housing units", publisher="U.S. Census Bureau (TIGERweb)", service="https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/Tracts_Blocks/MapServer", layer_name="Census Block Groups", fields="GEOID,BASENAME,POP100,HU100,AREALAND", issues=["accessibility-community", "noise-environment", "ground-access"], who=["local", "fdot"],
         reuse="Public domain (U.S. Census Bureau).", limits="2020 counts for the block group containing the point; a block group says nothing about people near a specific operation or noise exposure.", url_status="TIGERweb directory located by web search 2026-11-27; layer name unverified"),
    dict(id="census_roads", export=True, group="Ground access", title="Census TIGER primary and secondary roads (within 500 m)", publisher="U.S. Census Bureau (TIGERweb)", service="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer", layer_name="Primary Roads", fields="NAME,MTFCC,ROUTE", buffer_m=500, issues=["ground-access"], who=["fdot", "local"],
         reuse="Public domain (U.S. Census Bureau).", limits="Road centrelines for statistical use, not engineering survey; no capacity, access-permit or functional-class judgement.", url_status="TIGERweb directory located by web search 2026-11-27; layer name unverified"),
    dict(id="usgs_epqs", kind="epqs", group="Terrain", title="USGS 3DEP point elevation (EPQS)", publisher="U.S. Geological Survey", service="https://epqs.nationalmap.gov/v1/json", layer_name=None, fields="value,resolution", issues=["design-criteria", "hazard-zones"], who=["faa", "local"],
         reuse="USGS public data; credit USGS.", limits="Ground elevation from the best available 3DEP DEM at one point. Not an obstacle survey, not height above ground level of structures, and not an obstruction-surface assessment.", url_status="documented USGS National Map service; response NOT verified from this workspace", max_age_days=365),
    dict(id="fdot_aadt", group="Ground access", title="FDOT current Annual Average Daily Traffic (traffic breaks, within 150 m)", publisher="FDOT Transportation Data and Analytics Office", service="https://services1.arcgis.com/O1JpcwDW8sjYuddV/ArcGIS/rest/services/Annual_Average_Daily_Traffic_TDA/FeatureServer", layer_name=None, layer_index=0, fields="YEAR_,ROADWAY,DESC_FRM,DESC_TO,AADT,COUNTY,KFCTR,DFCTR,TFCTR", buffer_m=150, issues=["ground-access"], who=["fdot", "local"],
         reuse="Layer metadata carries no licence or access text (checked 2026-11-28); credit FDOT TDA; confirm terms with FDOT before any redistribution. AeroCivic only displays returned attributes and does not copy the dataset.", limits="Traffic breaks on FDOT-inventoried roads (polylines, UTM 17N); AADT is an annual volume. Says nothing about trip generation, access permits or capacity of any proposed facility. Absence of a break within 150 m is not absence of a road.", url_status="service metadata read 2026-11-28: layer 0 'Annual Average Daily Traffic (SECTADT)', polyline, fields YEAR_, ROADWAY, DESC_FRM, DESC_TO, AADT, COUNTY, KFCTR, DFCTR, TFCTR and others, maxRecordCount 2000, data last edited 2026-11-23; a query response is NOT yet verified from this lab", max_age_days=400),
    dict(id="faa_dof", kind="dof", group="Airspace", title="FAA Digital Obstacle File (local file, within 3 km)", publisher="FAA Aeronautical Information Services", service="local file cache/dof/*.dat (user-downloaded)", layer_name=None, fields="", issues=["airspace-notice", "design-criteria"], who=["faa"],
         reuse="The FAA DOF page states no DOF-specific terms (checked 2026-11-28). The file is read locally and never redistributed or committed.", limits="Known obstacles of interest to aviation (verified and unverified), 56-day cycle; not a complete obstruction list and never a substitute for an FAA obstruction evaluation.", url_status="official download https://www.faa.gov/air_traffic/flight_info/aeronav/digital_products/dof/ ; layout per DOF ReadMe 05-21-2026; no file loaded until the user places one in cache/dof/", max_age_days=60),
]
CANDIDATES = [  # documented by web research 2026-11-27; NO endpoint is called, no layer id is assumed. Promote to LAYERS only after fetch_geo.py --check shows a real response.
    dict(id="fdot_transit", group="Ground access", title="FDOT transit and multimodal layers", publisher="FDOT", status="not researched", issues=["ground-access"], who=["fdot"], limits="Not yet located."),
    dict(id="state_future_land_use", group="Land use", title="Statewide future land use source data (UF GeoPlan, 2020 edition)", publisher="University of Florida GeoPlan Center (Florida Geographic Data Library)", status="documented; metadata dated 2020-07-30; endpoint not confirmed; not queried", issues=["land-use"], who=["local"], limits="Compiled from local government data in 2020, so likely outdated and not the adopted local map. Never treated as zoning or approval."),
    dict(id="state_parcels_land_use", group="Land use", title="Statewide parcels with land-use codes (Florida DOR)", publisher="Florida Department of Revenue", status="documented, endpoint not confirmed", issues=["land-use"], who=["local"], limits="Tax-roll land-use codes, not zoning."),
    dict(id="polk_parcels_download", group="Land use", title="Polk County parcels (Property Appraiser GIS shapefile download)", publisher="Polk County Property Appraiser (polkflpa.gov, formerly polkpa.org)", status="official shapefile download documented (web Data Files page and FTP, GIS shapefiles, stated as updated daily); not downloaded or ingested", issues=["land-use"], who=["local"], download="https://www.polkflpa.gov/Downloads/DataFiles.aspx", limits="Parcel boundaries and tax-roll attributes, not zoning or future land use. Needs a shapefile reader and a user-run download; the lab does not guess zoning from parcels."),
    dict(id="polk_zoning_flu", group="Land use", title="Polk County zoning and future land use maps", publisher="Polk County (Land Development Division) / cities", status="no official downloadable zoning or future-land-use layer and no query service confirmed in the 2026-11-27 search", issues=["land-use"], who=["local"], limits="Evidence gap. Ask the county GIS office for the adopted layers or download from its portal; do not infer zoning from parcels or generalised statewide data."),
    dict(id="orange_county_flu_zoning", group="Land use", title="Orange County GIS: Future Land Use (layer 21), Orlando Zoning (82), Orlando Future Land Use (83), Zoning (51)", publisher="Orange County Government GIS (ocgis4.ocfl.net AGOL_Open_Data MapServer)", status="official county MapServer found by search 2026-11-28; layer 21 description read (county FLU incl. adoption and effective dates; unincorporated plus annexed-not-redesignated); layers 82, 83 and 51 seen in the service layer list only; no query response verified; fields not read", service="https://ocgis4.ocfl.net/arcgis/rest/services/AGOL_Open_Data/MapServer", issues=["land-use"], who=["local"], limits="Promote to LAYERS only after fetch_geo.py --check on the user's server returns a real response and the Orlando layers' fields and currency are read. Orlando FLU/zoning are shown by the county for the city; the City of Orlando's own adopted record controls."),
    dict(id="lakeland_cd_data", group="Land use", title="City of Lakeland Community Development Data (zoning/FLU spatial-join layers)", publisher="City of Lakeland GIS (gis.lakelandgov.net Lakeland10_CD_Data MapServer; gismims.lakelandgov.net portal FeatureServer)", status="official city service found by search 2026-11-28; item licenseInfo reads 'Public'; layer list and fields NOT read (host not reachable from the research session); no query response verified", service="https://gis.lakelandgov.net/arcgis/rest/services/Services/Lakeland10_CD_Data/MapServer", issues=["land-use"], who=["local"], limits="Layer ids unknown. Adopted Comprehensive Plan (effective 2026-01-20, Ord. 6132) is a separate document to ingest; the FLU map layer must be matched to it. Never used as zoning without the layer list confirmed."),
    dict(id="utilities_electric", group="Infrastructure", title="Public electric and utility infrastructure", publisher="various utilities / state agencies", status="not researched", issues=["ground-access"], who=["local"], limits="Not yet located; many utility layers are restricted."),
    dict(id="census_accessibility", group="Community", title="Census accessibility indicators", publisher="U.S. Census Bureau", status="not researched", issues=["accessibility-community"], who=["local"], limits="Not yet located."),
]
NOT_QUERYABLE = [dict(id="future_land_use", title="Adopted future land use and zoning maps", publisher="each county and city", issues=["land-use"], who=["local"], status="identified, not integrated",
                      limits="No single authoritative statewide zoning layer was found. Counties and cities publish their own maps; the lab does not guess zoning from other layers. This stays an evidence gap until a specific jurisdiction's layer is ingested."),
                 dict(id="fdot_aviation_inventory", title="FDOT aviation facility and airspace data", publisher="FDOT", issues=["state-site-approval", "airspace-notice"], who=["fdot"], status="identified, not integrated", limits="Not located as a public point-queryable layer in this session.")]
class Facts:
    def __init__(self, live=False, cache=CACHE, fetch=None, clock=time.time):
        self.live, self.cache, self.clock = live, Path(cache), clock; self._fetch = fetch or self._http; self._disc = {}; self.lock = threading.Lock()
    @staticmethod
    def _http(url, timeout=12):
        req = urllib.request.Request(url, headers={"User-Agent": "AeroCivic-lab/0.1 (hackathon research)"})
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read(2_000_000))
    @staticmethod
    def _env(env):
        """Conceptual layout envelope in metres east/north of the point: (e_min, n_min, e_max, n_max), each within +-1000 m. Illustrative layout bounds, NOT a surveyed boundary."""
        if not env: return None
        v = [float(x) for x in env]
        if len(v) != 4 or any(abs(x) > 1000 for x in v) or v[0] >= v[2] or v[1] >= v[3]: raise ValueError("bad envelope")
        return v
    def _key(self, lid, lat, lon, r=0): return self.cache / (hashlib.sha256((f"{lid}|{lat:.5f}|{lon:.5f}" + ((f"|{r}" if isinstance(r, str) else f"|r{int(r)}") if r else "")).encode()).hexdigest()[:24] + ".json")
    def registry(self):
        vf = self.cache / "verified.json"
        try: ver = json.loads(vf.read_text()) if vf.exists() else {}
        except Exception: ver = {}
        q = [dict(id=l["id"], group=l.get("group", "Other"), title=l["title"], publisher=l["publisher"], service=l["service"], reuse=l["reuse"], limits=l["limits"], url_status=l["url_status"], issues=l["issues"], stakeholders=l["who"], overlay=bool(l.get("export")), max_age_days=l.get("max_age_days", 180),
                  endpoint_status="verified_response" if l["id"] in ver else "documented_unverified", verified_at=ver.get(l["id"]), status="queryable (lazy; cached)") for l in LAYERS]
        return q + [dict(c, stakeholders=c["who"], endpoint_status="candidate_not_integrated") for c in CANDIDATES] + [dict(n, group="Land use" if n["id"] == "future_land_use" else "Airspace", endpoint_status="candidate_not_integrated") for n in NOT_QUERYABLE]
    def _mark_verified(self, lid, when):
        vf = self.cache / "verified.json"
        with self.lock:
            try:
                d = json.loads(vf.read_text()) if vf.exists() else {}; d.setdefault(lid, when); vf.write_text(json.dumps(d))
            except Exception: pass
    def _layer_id(self, l):
        if l.get("layer_index") is not None: return l["layer_index"]
        if l["id"] in self._disc: return self._disc[l["id"]]
        d = self._fetch(l["service"] + "?f=json"); ids = [x["id"] for x in d.get("layers", []) if x.get("name", "").lower() == (l["layer_name"] or "").lower()]
        if not ids: raise RuntimeError(f"layer named '{l['layer_name']}' not found in the service")
        self._disc[l["id"]] = ids[0]; return ids[0]
    def _age_days(self, ts):
        try: return (self.clock() - calendar.timegm(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ"))) / 86400
        except Exception: return None
    def query_one(self, l, lat, lon, cached_only=False, radius_m=0, env=None):
        radius_m = max(0, min(5000, int(radius_m or 0))); env = self._env(env); kf = self._key(l["id"], lat, lon, radius_m if not env else "env" + ",".join(str(int(v)) for v in env))
        base = dict(layer=l["id"], verification="returned by the publisher's service; not independently verified by AeroCivic", scope=(dict(kind="layout_envelope", env_m=env, note="Bounding box of the conceptual, illustrative layout. It is not a surveyed or proposed site boundary.") if env else dict(kind="area" if radius_m else "point", radius_m=radius_m)), title=l["title"], publisher=l["publisher"], limits=l["limits"], reuse=l["reuse"], issues=l["issues"], stakeholders=l["who"], point=dict(lat=lat, lon=lon))
        if l.get("kind") == "dof":
            from . import dof as DOF
            r = DOF.query(lat, lon, radius_m or 3000, env)
            if r is None: return dict(dict(base, verification="read from the user-supplied FAA file; not independently verified by AeroCivic"), status="not_loaded", reason="no_local_file", message="No DOF file in cache/dof/. Download the FAA DOF zip, extract the .dat there. This is a gap, not a negative result.")
            return dict(dict(base, verification="read from the user-supplied FAA file; not independently verified by AeroCivic"), status="ok" if r["count"] else "none_at_point", attributes=r["hits"][:10], feature_count=r["count"], dof_scope=(f"inside the conceptual layout's bounding box" if env else f"within {int(radius_m or 3000)} m of the point"), tallest_agl_ft=max([h_["agl_ft"] or 0 for h_ in r["hits"]] or [0]), listed=min(10, r["count"]), truncated=r["count"] > 10, retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())), service=r["file"], layer_id="dof", currency=r["currency"], message=f"{r['count']} obstacle record(s) from {r['file']} (file currency: {r['currency']}). Local read; not an FAA obstruction evaluation." if r["count"] else f"No DOF record within the search area in {r['file']}. A DOF absence is not clearance.")
        if kf.exists():
            d = json.loads(kf.read_text()); d["from_cache"] = True; age = self._age_days(d.get("retrieved_at")); lim = l.get("max_age_days", 180)
            if age is not None and age > lim and d.get("status") in ("ok", "none_at_point"):
                d = dict(d, status="outdated", age_days=int(age), message=f"Cached answer is {int(age)} days old (limit {lim}). Re-query before relying on it; this is not a current result.")
            return d
        if not self.live: return dict(base, status="not_loaded", reason="live_disabled", message="Not queried: the server was started without --geo-live, so no public service is ever called. This is a gap, not a negative result.")
        if cached_only: return dict(base, status="not_loaded", reason="not_requested", message="Not queried yet: briefs and impact runs read only the disk cache. Use 'Query public layers' on the jurisdiction card to fetch this point. This is a gap, not a negative result.")
        try:
            if l.get("kind") == "epqs" and (radius_m or env): return dict(base, status="not_supported_for_area", message="This service answers one point at a time. No area summary is computed; the point value must not be applied to the whole area.")
            if l.get("kind") == "epqs":
                d = self._fetch(l["service"] + "?" + urllib.parse.urlencode(dict(x=lon, y=lat, units="Meters", wkid=4326, includeDate="false")))
                v = d.get("value"); ok = v not in (None, "", -1000000, "-1000000")
                res = dict(base, status="ok" if ok else "none_at_point", attributes=[dict(elevation_m=v, resolution=d.get("resolution"))] if ok else [], retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())), service=l["service"], layer_id="epqs",
                           message="" if ok else "No elevation value returned for this point (outside 3DEP coverage or water). A gap, not a measurement.")
                self.cache.mkdir(parents=True, exist_ok=True); kf.write_text(json.dumps(res)); self._mark_verified(l["id"], res["retrieved_at"]); return res
            lid = self._layer_id(l)
            q = dict(geometry=f"{lon},{lat}", geometryType="esriGeometryPoint", inSR=4326, spatialRel="esriSpatialRelIntersects", outFields=l["fields"], returnGeometry="false", f="json")
            rad = 0 if env else max(radius_m, l.get("buffer_m") or 0)
            if env:
                dl = lambda m: m / (111320 * math.cos(math.radians(lat))); dn = lambda m: m / 110574
                q.update(geometry=f"{lon + dl(env[0])},{lat + dn(env[1])},{lon + dl(env[2])},{lat + dn(env[3])}", geometryType="esriGeometryEnvelope", resultRecordCount=50)
            if rad: q.update(distance=rad, units="esriSRUnit_Meter", resultRecordCount=50)
            d = self._fetch(f"{l['service']}/{lid}/query?" + urllib.parse.urlencode(q))
            if "error" in d and q["outFields"] != "*":   # a listed field may not exist on the live layer: retry once asking for all fields, then keep only a bounded attribute set
                q["outFields"] = "*"; d = self._fetch(f"{l['service']}/{lid}/query?" + urllib.parse.urlencode(q)); wide = True
            else: wide = False
            if "error" in d: raise RuntimeError(str(d["error"].get("message", "service error"))[:120] + " " + "; ".join(str(x) for x in d["error"].get("details", []))[:80])
            allf = d.get("features", []); attrs = [x.get("attributes", {}) for x in allf][:5]
            if wide or l["fields"] == "*": attrs = [dict(list(a.items())[:10]) for a in attrs]
            res = dict(base, status="ok" if attrs else "none_at_point", attributes=attrs, retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())), service=l["service"], layer_id=lid,
                       feature_count=len(allf), truncated=bool(d.get("exceededTransferLimit")) or len(allf) >= 50,
                       message=("" if attrs else (f"No feature intersects the conceptual layout envelope. That covers only that rectangle; it is not a statement about a real site boundary or its surroundings." if env else "The layer returned no feature at this point. That is a map fact for this layer only, not evidence of absence of hazard or rule." if not radius_m else f"No feature intersects the {radius_m} m circle around the point for this layer. This says nothing about the rest of the site or its surroundings beyond the circle.")) + (f" Features intersecting a {radius_m} m circle are listed; a point result is never extended to the circle, and a circle result is never extended to the whole site." if radius_m and attrs else ""))
            self.cache.mkdir(parents=True, exist_ok=True); kf.write_text(json.dumps(res)); self._mark_verified(l["id"], res["retrieved_at"]); return res
        except Exception as e: return dict(base, status="unavailable", message="Service query failed: " + re.sub(r"\s+", " ", str(e))[:140] + ". Treat as a gap.")
    def _http_bytes(self, url, timeout=15):
        req = urllib.request.Request(url, headers={"User-Agent": "AeroCivic-lab/0.1 (hackathon research)"})
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.read(4_000_000), r.headers.get("Content-Type", "")
    def overlay(self, lid, bbox, w, h, fetch_bytes=None):
        """Server-side map image of one MapServer layer for a bounded bbox (cached on disk). Browser never contacts the publisher. Live only."""
        l = next((x for x in LAYERS if x["id"] == lid and x.get("export")), None)
        if not l: return dict(status="not_supported", message="This layer has no image export in the lab (point and area queries only).")
        if not (isinstance(bbox, (list, tuple)) and len(bbox) == 4 and all(isinstance(v, (int, float)) for v in bbox)): return dict(status="bad_request", message="bbox must be 4 numbers")
        w_, s_, e_, n_ = bbox
        if not (-90 <= s_ < n_ <= 90 and -180 <= w_ < e_ <= 180) or (e_ - w_) > 1.0 or (n_ - s_) > 1.0: return dict(status="bad_request", message="bbox must be inside the world and at most 1 degree on a side (zoom in first)")
        w = max(64, min(1024, int(w))); h = max(64, min(1024, int(h))); kf = self.cache / ("ov_" + hashlib.sha256(f"{lid}|{w_:.4f},{s_:.4f},{e_:.4f},{n_:.4f}|{w}x{h}".encode()).hexdigest()[:24] + ".png")
        if kf.exists(): return dict(status="ok", png=kf.read_bytes(), from_cache=True, retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(kf.stat().st_mtime)))
        if not self.live: return dict(status="not_loaded", reason="live_disabled", message="Not drawn: the server was started without --geo-live. This is a gap, not an empty map.")
        try:
            lyr = self._layer_id(l)
            url = l["service"] + "/export?" + urllib.parse.urlencode(dict(bbox=f"{w_},{s_},{e_},{n_}", bboxSR=4326, imageSR=4326, size=f"{w},{h}", format="png32", transparent="true", layers=f"show:{lyr}", f="image"))
            data, ct = (fetch_bytes or self._http_bytes)(url)
            if not data[:8] == b"\x89PNG\r\n\x1a\n": raise RuntimeError("service did not return a PNG image")
            self.cache.mkdir(parents=True, exist_ok=True); kf.write_bytes(data); self._mark_verified(lid + ":export", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())))
            return dict(status="ok", png=data, from_cache=False, retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())))
        except Exception as e: return dict(status="unavailable", message="Overlay request failed: " + re.sub(r"\s+", " ", str(e))[:140] + ". Treat as a gap.")
    def legend(self, lid):
        l = next((x for x in LAYERS if x["id"] == lid and x.get("export")), None)
        if not l: return dict(status="not_supported", entries=[])
        kf = self.cache / ("lg_" + lid + ".json")
        if kf.exists(): return json.loads(kf.read_text())
        if not self.live: return dict(status="not_loaded", reason="live_disabled", entries=[], message="Legend not fetched (no --geo-live).")
        try:
            lyr = self._layer_id(l); d = self._fetch(l["service"] + "/legend?f=json"); ent = next((x for x in d.get("layers", []) if x.get("layerId") == lyr), None)
            res = dict(status="ok" if ent else "none", entries=[dict(label=e.get("label", ""), contentType=e.get("contentType"), imageData=e.get("imageData")) for e in (ent or {}).get("legend", [])][:30], retrieved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())))
            self.cache.mkdir(parents=True, exist_ok=True); kf.write_text(json.dumps(res)); return res
        except Exception as e: return dict(status="unavailable", entries=[], message="Legend request failed: " + re.sub(r"\s+", " ", str(e))[:140])
    def at(self, lat, lon, cached_only=False, only=None, radius_m=0, env=None):
        env = self._env(env); out = []; threads = []; res = {}; LS = [l for l in LAYERS if not only or l["id"] in only]
        def run(l): res[l["id"]] = self.query_one(l, lat, lon, cached_only, radius_m, env)
        for l in LS: t = threading.Thread(target=run, args=(l,), daemon=True); t.start(); threads.append(t)
        for t in threads: t.join(25)
        return [res.get(l["id"], dict(layer=l["id"], title=l["title"], status="unavailable", message="timed out; treat as a gap", issues=l["issues"], stakeholders=l["who"], limits=l["limits"])) for l in LS] + ([] if only else [dict(layer=n["id"], title=n["title"], status="not_integrated", message=n["limits"], issues=n["issues"], stakeholders=n["who"], limits=n["limits"]) for n in NOT_QUERYABLE])
class Geo:
    def __init__(self, live=False, bound=BOUND, cache=CACHE, fetch=None):
        self.boundaries = Boundaries(bound); self.facts = Facts(live=live, cache=cache, fetch=fetch)
    docs_provider = None   # callable -> jurisdictions that actually have captured documents (set by the lab server)
    def resolve(self, lat, lon, known=()):
        r = self.boundaries.resolve(lat, lon, known)
        if r.get("status") == "resolved" and r.get("doc_jurisdiction") and self.docs_provider:
            try: has = r["doc_jurisdiction"] in set(self.docs_provider())
            except Exception: has = None
            if has is False: r = dict(r, corpus_coverage=f"No local code documents are captured for {r['applicable_local']}: this is an evidence gap, not an absence of rules.", documents_captured=False)
            elif has: r = dict(r, documents_captured=True)
        return r
