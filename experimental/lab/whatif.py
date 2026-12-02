"""Bounded what-if laboratory. Inputs: a CONCEPTUAL location, jurisdictions to compare, topics. Outputs: geometric measurements and an evidence comparison.
No suitability, approval, compliance or ranking output exists in this module by design."""
import time
from . import geometry as G, tools as T
from .provenance import LABELS, sha256_obj
MAX_J, MAX_T = 3, 4
def conceptual_marker(lat, lon, name="Conceptual location"):
    return dict(type="Feature", geometry=dict(type="Point", coordinates=[lon, lat]), properties=dict(name=name, feature_status="conceptual", display_label=LABELS["conceptual"], is_real_site=False))
def run(ctx, lat, lon, jurisdictions, topics, allow_empty=False):
    lat = T._f(lat, "lat", -90, 90); lon = T._f(lon, "lon", -180, 180)
    if not (isinstance(jurisdictions, list) and (1 if not allow_empty else 0) <= len(jurisdictions) <= MAX_J): raise T.ToolError(f"choose 1..{MAX_J} jurisdictions")
    if not (isinstance(topics, list) and 1 <= len(topics) <= MAX_T): raise T.ToolError(f"choose 1..{MAX_T} topics")
    for j in jurisdictions:
        if j not in ctx.state.known_j: raise T.ToolError("unknown jurisdiction")
    feats = [f for f in ctx.inventory if (f.get("properties") or {}).get("feature_status") in ("verified_geographic", "reference_marker")]
    near = G.nearest(lat, lon, feats, k=3); lines = []
    for n in near:
        f = next(x for x in feats if (x["properties"].get("ident"), x["properties"].get("name")) == (n["ident"], n["name"])); x, y = f["geometry"]["coordinates"][:2]
        lines.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[[lon, lat], [x, y]]),
                          properties=dict(name=f"distance to {n['name']}", feature_status="derived_measurement", display_label=LABELS["derived_measurement"], method="haversine great-circle distance on WGS84 sphere (R=6371.0088 km)",
                                          distance_km=n["distance_km"], distance_ft=n["distance_ft"], source=dict(id="lab-derived", dataset_version="lab-0.1", retrieved_on=time.strftime("%Y-%m-%d"), licence="derived from the sources of both endpoints", sha256=sha256_obj(n)))))
    rows = []
    for j in jurisdictions:
        for t in topics:
            cell = ((ctx.matrix.get("cells") or {}).get(j) or {}).get(t) or dict(state="not_captured" if not ctx.state.docs_for(j) else "unknown_topic")
            terms = T.run_tool(ctx, "topic_terms", dict(topic=t))["terms"] or t.split(); s = ctx.state.search(" ".join(terms[:5]), j, k=3)
            rows.append(dict(jurisdiction=j, topic=t, coverage_state=cell["state"], search_state=s["state"], pages=[dict(doc_id=r["doc_id"], page=r["page"], matched_terms=r["matched_terms"]) for r in s["results"]]))
    return dict(kind="lab_whatif", marker=conceptual_marker(lat, lon), measurements=near, measurement_features=lines, jurisdiction_hint=G.nearest_jurisdiction(lat, lon, ctx.jurisdictions),
                comparison=rows, determination="none: geometric facts and a list of provisions to read. No suitability, approval, compliance or ranking is produced.", human_reviewed=False)
