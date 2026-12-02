"""Conceptual infrastructure components and their evidence links. Everything here is CONCEPTUAL: dimensions are typical size classes for illustration, not a design,
not an engineering validation, not a regulatory approval and not a statement about operational safety. Evidence = pages found by the existing hybrid/keyword search over the captured
corpus plus the Evidence Frontier (provisions those pages cite that are not captured). Output never states what is required, allowed or safe."""
from . import tools as T, frontier as FR
CLASSES = {  # lab prompts for what may need a source; NOT a legal taxonomy and NOT a list of what applies
    "aviation authority": ["faa", "federal aviation", "heliport", "vertiport", "airspace"], "land use / zoning": ["zoning", "district", "conditional", "permitted", "approval"],
    "building and fire": ["building code", "fire", "occupancy", "structure"], "electrical / utility": ["electrical", "utility", "power", "charging"],
    "environmental / noise": ["noise", "environmental", "sound", "stormwater"], "access and traffic": ["parking", "access", "traffic", "driveway", "road"]}
COMPONENTS = {
    "pad": dict(label="Vertiport pad (landing and take-off area)", dims_m="about 30 m across (illustrative size class)", terms=["heliport", "vertiport", "landing", "takeoff", "pad"],
                classes=["aviation authority", "land use / zoning", "environmental / noise", "building and fire"], topics=["Definitions", "Where allowed", "Dimensions and setbacks"]),
    "evtol": dict(label="eVTOL aircraft (generic size class)", dims_m="about 12 m span, 9 m long (illustrative, not a specific aircraft)", terms=["aircraft", "evtol", "vtol", "helicopter", "noise"],
                  classes=["aviation authority", "environmental / noise"], topics=["Definitions", "Noise"]),
    "terminal": dict(label="Passenger terminal (conceptual)", dims_m="about 24 x 14 m footprint (illustrative)", terms=["terminal", "passenger", "accessory", "building", "occupancy"],
                     classes=["land use / zoning", "building and fire", "access and traffic"], topics=["Where allowed", "Approval process"]),
    "charging": dict(label="Charging equipment (conceptual)", dims_m="units about 2 x 1 m each (illustrative)", terms=["charging", "electrical", "utility", "battery", "fire"],
                     classes=["electrical / utility", "building and fire"], topics=["Definitions", "Approval process"]),
    "electrical": dict(label="Electrical yard: transformer and switchgear (conceptual)", dims_m="about 12 x 9 m yard (illustrative)", terms=["electrical", "utility", "transformer", "substation", "power"],
                       classes=["electrical / utility", "building and fire"], topics=["Definitions", "Approval process"]),
    "bess": dict(label="Battery energy storage (conceptual)", dims_m="three container-style enclosures, about 16 x 8 m (illustrative)", terms=["battery", "storage", "fire", "electrical", "hazard"],
                 classes=["electrical / utility", "building and fire", "environmental / noise"], topics=["Definitions", "Approval process"]),
    "solar": dict(label="Solar canopy (conceptual)", dims_m="about 18 x 11 m canopy (illustrative)", terms=["solar", "photovoltaic", "electrical", "structure", "height"],
                  classes=["electrical / utility", "building and fire", "land use / zoning"], topics=["Where allowed", "Approval process"]),
    "ground_access": dict(label="Ground access and parking (conceptual)", dims_m="road about 7 m wide (illustrative)", terms=["parking", "access", "traffic", "driveway", "road"],
                          classes=["access and traffic", "land use / zoning"], topics=["Where allowed", "Approval process"]),
}
ASSUME = {"aircraft_class": ("generic eVTOL, small", "generic eVTOL, medium"), "pads": (1, 4), "charging_units": (0, 8), "terminal": (False, True)}
def assumptions(a):
    a = a or {}
    if not isinstance(a, dict) or set(a) - set(ASSUME): raise T.ToolError("assumptions may contain only: " + ", ".join(ASSUME))
    out = dict(aircraft_class=ASSUME["aircraft_class"][0], pads=1, charging_units=2, terminal=True)
    if "aircraft_class" in a:
        if a["aircraft_class"] not in ASSUME["aircraft_class"]: raise T.ToolError("unknown aircraft_class")
        out["aircraft_class"] = a["aircraft_class"]
    for k in ("pads", "charging_units"):
        if k in a: out[k] = int(T._i(a[k], k, *ASSUME[k]))
    if "terminal" in a:
        if not isinstance(a["terminal"], bool): raise T.ToolError("terminal must be true or false")
        out["terminal"] = a["terminal"]
    return out
def evidence(ctx, component, jurisdiction, assume=None):
    if component not in COMPONENTS: raise T.ToolError("unknown component")
    if jurisdiction not in ctx.state.known_j: raise T.ToolError("unknown jurisdiction")
    spec = COMPONENTS[component]; asm = assumptions(assume)
    r = T.run_tool(ctx, "search_pages", dict(jurisdiction=jurisdiction, query=" ".join(spec["terms"]), k=6)); pages = [(x["doc_id"], x["page"]) for x in r["results"]]
    fr = FR.for_pages(ctx.xidx(), pages) if pages else None
    text = " ".join(ctx.state.page[k].lower() for k in pages)
    classes = [dict(name=c, mentioned_in_retrieved_pages=any(t in text for t in CLASSES[c]), matched=[t for t in CLASSES[c] if t in text][:4]) for c in spec["classes"]]
    cov = [T.run_tool(ctx, "check_coverage", dict(jurisdiction=jurisdiction, topic=t)) for t in spec["topics"]]
    return dict(kind="component_evidence", component=component, label=spec["label"], feature_status="conceptual", display_label="CONCEPTUAL. Not a real, proposed or approved site.",
                dimensions_note=spec["dims_m"], assumptions=asm, jurisdiction=jurisdiction, search_state=r["state"], evidence_pages=r["results"], authority_classes=classes, coverage=cov,
                missing_dependencies=(fr or {}).get("read_next", []), frontier_by_tier=(fr or {}).get("by_tier", {}), frontier_completeness="not claimed (X-v1 regex index)",
                reading="Pages to read and provisions they cite that are not captured. 'mentioned' means a keyword appears on a retrieved page; it does not mean the page applies or what it requires.",
                determination="none: no suitability, approval, compliance, engineering or safety finding is made. A human planner decides.", human_reviewed=False,
                validation="not engineering-validated; semantic entailment: not_checked")
