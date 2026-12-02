"""Allow-listed tools for the planning investigator. Each tool is deterministic and offline; none calls a model.
Arguments are validated strictly BEFORE execution; a model can only choose among these tools and cannot add its own."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for _p in (ROOT / "aam_baseline", ROOT):
    if str(_p) not in sys.path: sys.path.insert(0, str(_p))
import quote_match as QM   # frozen, imported read-only
import xref_index as XI    # frozen, imported read-only
from . import geometry as G, frontier as FR

TOPIC_TERMS = {  # retrieval aid only; lab heuristic, not a legal taxonomy
    "definitions": ["definition", "heliport", "vertiport", "facility", "aircraft"],
    "where allowed": ["heliport", "vertiport", "district", "permitted", "accessory", "landing"],
    "permitted vs conditional": ["permitted", "conditional", "approval", "heliport", "district"],
    "approval process": ["approval", "review", "application", "class", "conditional"],
    "airport compatibility": ["airport", "zone", "airspace", "height", "compatibility"],
    "noise": ["noise", "sound", "decibel", "performance", "standards"],
    "state and federal": ["faa", "federal", "state", "florida", "department", "aviation"],
    "dimensions and setbacks": ["setback", "feet", "distance", "residential", "acre", "separation"],
}
MAX_STR = 300

class ToolError(ValueError): pass

class Ctx:
    def __init__(self, state, inventory=None, jurisdictions=None, matrix=None):
        self.state = state
        self.inventory = (inventory or {}).get("features", []) if isinstance(inventory, dict) else (inventory or [])
        self.jurisdictions = jurisdictions or [{"name": j["name"], "lat": j.get("lat"), "lon": j.get("lon")} for j in state.bundle["jurisdictions"]]
        self.matrix = matrix or {}
        self._xidx = None
    def xidx(self):
        if self._xidx is None: self._xidx = XI.build_index(self.state.passages)
        return self._xidx

def _s(v, name, mx=MAX_STR):
    if not isinstance(v, str) or not v.strip() or len(v) > mx: raise ToolError(f"{name} must be a non-empty string up to {mx} characters")
    if any(ord(c) < 32 for c in v): raise ToolError(f"{name} has control characters")
    return v.strip()
def _i(v, name, lo, hi):
    if isinstance(v, bool) or not isinstance(v, int) or not (lo <= v <= hi): raise ToolError(f"{name} must be an integer {lo}..{hi}")
    return v
def _f(v, name, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (lo <= v <= hi): raise ToolError(f"{name} must be a number {lo}..{hi}")
    return float(v)

def _juris(c, a):
    j = _s(a.get("jurisdiction"), "jurisdiction", 60)
    if j not in c.state.known_j and j != "__official__": raise ToolError("unknown jurisdiction")
    return j

def t_search_pages(c, a):
    j = _s(a.get("jurisdiction"), "jurisdiction", 60); q = _s(a.get("query"), "query"); k = _i(a.get("k", 5), "k", 1, 8)
    if j not in c.state.known_j and j != "__official__":   # well-formed arguments, but no captured corpus for this place: a coverage gap, not invalid arguments (bug e6/e8)
        return dict(state="jurisdiction_not_covered", message=f"No regulatory documents are captured for '{j}'. This is missing document coverage, not a rejected request; searching again cannot find local text.", jurisdiction=j, results=[])
    r = c.state.search(q, j, k=k)
    return dict(state=r["state"], message=r["message"], jurisdiction=j,
                results=[dict(doc_id=x["doc_id"], page=x["page"], score=x["score"], matched_terms=x["matched_terms"], snippet=x["snippet"][:200]) for x in r["results"]])

def t_read_page(c, a):
    d = _s(a.get("doc_id"), "doc_id", 80); p = _i(a.get("page"), "page", 1, 5000)
    t = c.state.page.get((d, p))
    if t is None: raise ToolError("page not in the captured corpus")
    t = re.sub(r"\s+", " ", t)
    return dict(doc_id=d, page=p, chars=len(t), text=t[:1200], truncated=len(t) > 1200)

def t_list_xrefs(c, a):
    d = _s(a.get("doc_id"), "doc_id", 80); p = _i(a.get("page"), "page", 1, 5000)
    if (d, p) not in c.state.page: raise ToolError("page not in the captured corpus")
    refs = XI.refs_for(c.xidx(), [(d, p)])
    return dict(doc_id=d, page=p, completeness="not claimed (X-v1 regex index)", count=len(refs),
                refs=[dict(exact=r["exact"], target=r["target"], availability=r["availability"]) for r in refs[:12]],
                unresolved=[r["exact"] for r in XI.unresolved(refs)][:12])

def t_evidence_frontier(c, a):
    ps = a.get("pages")
    if not isinstance(ps, list) or not (1 <= len(ps) <= 8): raise ToolError("pages must be a list of 1..8 {doc_id,page}")
    keys = []
    for x in ps:
        if not isinstance(x, dict): raise ToolError("page entries must be objects")
        d = _s(x.get("doc_id"), "doc_id", 80); p = _i(x.get("page"), "page", 1, 5000)
        if (d, p) not in c.state.page: raise ToolError("page not in the captured corpus")
        keys.append((d, p))
    return FR.for_pages(c.xidx(), keys)

def t_topic_terms(c, a):
    t = _s(a.get("topic"), "topic", 60).lower()
    key = next((k for k in TOPIC_TERMS if k in t or t in k), None)
    return dict(topic=t, terms=TOPIC_TERMS.get(key, []), note="lab retrieval aid; not a legal taxonomy" if key else "no term list for this topic")

def t_check_coverage(c, a):
    j = _juris(c, a); t = _s(a.get("topic"), "topic", 60)
    row = (c.matrix.get("cells") or {}).get(j) or {}
    cell = row.get(t)
    if cell is None:
        docs = c.state.docs_for(j)
        return dict(jurisdiction=j, topic=t, state="not_captured" if not docs else "unknown_topic", detail="no matrix row" if docs else "no documents captured for this jurisdiction")
    return dict(jurisdiction=j, topic=t, **cell)

def t_verify_quote(c, a):
    d = _s(a.get("doc_id"), "doc_id", 80); p = _i(a.get("page"), "page", 1, 5000); q = _s(a.get("quote"), "quote", 600)
    if (d, p) not in c.state.page: raise ToolError("page not in the captured corpus")
    r = QM.check_citation(q, c.state.page[(d, p)])
    return dict(doc_id=d, page=p, status=r["status"], why=r["why"], words=r["words"], note="Q-v1 structural check only; says nothing about meaning (semantic entailment: not_checked)")

def t_nearest_facilities(c, a):
    lat = _f(a.get("lat"), "lat", -90, 90); lon = _f(a.get("lon"), "lon", -180, 180); k = _i(a.get("k", 3), "k", 1, 5)
    feats = [f for f in c.inventory if (f.get("properties") or {}).get("feature_status") in ("verified_geographic", "reference_marker")]
    return dict(measurement="geometric distance only; not a standard, setback or finding", results=G.nearest(lat, lon, feats, k=k),
                jurisdiction_hint=G.nearest_jurisdiction(lat, lon, c.jurisdictions), inventory_size=len(feats))

def t_search_official(c, a):
    """Search ingested FEDERAL/STATE official documents (page-level). Local codes are searched with search_pages and never mixed in here."""
    q = _s(a.get("query"), "query", 200); k = _i(a.get("k", 5), "k", 1, 10); st = c.state
    r = st.search(q, "__official__", k=k)
    if r.get("state") == "no_documents_captured": return dict(state="no_official_documents_ingested", results=[], message="No federal or state documents have been ingested yet; official sources are only identified. Run experimental/scripts/fetch_official.py.")
    return dict(state="ok", results=[dict(doc_id=x["doc_id"], page=x["page"], score=x["score"], matched_terms=x["matched_terms"], snippet=x["snippet"][:200], page_basis=st.juris["__official__"]["document_meta"].get(x["doc_id"], {}).get("page_basis")) for x in r["results"]])
def t_geo_context(c, a):
    """Resolve a conceptual point to county/municipality (boundary data) and return CACHED map facts. Map facts are not findings; a missing layer is a gap."""
    geo = getattr(c, "geo", None)
    if geo is None: return dict(state="geo_not_configured", message="No geographic module in this context.")
    lat, lon = _f(a.get("lat"), "lat", -90, 90), _f(a.get("lon"), "lon", -180, 180)
    res = geo.resolve(lat, lon, c.state.known_j); only = [x.strip() for x in str(a.get("layers", "")).split(",") if x.strip()][:8] or None
    known = {l["id"] for l in geo.facts.registry()}
    if only and not set(only) <= known: raise ToolError("unknown layer id(s): " + ", ".join(sorted(set(only) - known)))
    facts = geo.facts.at(lat, lon, cached_only=True, only=only)
    return dict(state=res["status"], resolution=res, facts=[dict(layer=f["layer"], status=f["status"], attributes=f.get("attributes"), limits=f["limits"], issues=f.get("issues")) for f in facts], note="Geographic facts are not suitability, compliance or safety findings.")
def t_official_sources(c, a):
    from . import stakeholders as SH
    who = _s(a.get("stakeholder", "any"), "stakeholder", 20).lower(); q = _s(a.get("query", "vertiport"), "query", 200).lower()
    if who not in ("any", "suntrax", "faa", "fdot", "local"): raise ToolError("stakeholder must be any, suntrax, faa, fdot or local")
    terms = [t for t in re.findall(r"[a-z0-9]+", q) if len(t) > 2][:8]
    rows = []
    for sid, sr in SH.SRC.items():
        if who != "any" and sr["stakeholder"] != who: continue
        hay = (sr["title"] + " " + sr["fact"]).lower(); hit = [t for t in terms if t in hay]
        if hit or not terms: rows.append((len(hit), sr))
    rows.sort(key=lambda r: -r[0])
    return dict(tier="identified", ingested=False, retrieved_on=SH.RETRIEVED, results=[SH._src_view(r[1]["id"]) for r in rows[:5]],
                note="Official sources located by search; their full text is not in the corpus. Use for what to read, not as a finding.")


def t_energy_estimate(c, a):
    """Deterministic arithmetic (lab/energy.py). Never a model. Result is an estimate under stated assumptions, not verified grid capacity."""
    from . import energy as EN
    keys = ("chargers", "charger_kw", "simultaneous", "reference_ancillary", "ev_l2_kw", "ev_dcfc_kw", "flights_per_day", "kwh_per_charge", "turnaround_min", "operating_hours")
    try: r = EN.plan({k: a[k] for k in keys if k in a})
    except (ValueError, TypeError) as e: raise ToolError("energy_estimate: " + str(e))
    return dict(peak_kw=r["peak"]["total_peak_kw"], peak_mw=r["peak"]["total_peak_mw"], aircraft_charging_kw=r["peak"]["aircraft_charging_kw"], exceeds_fdot_1mw_planning_baseline=r["fdot_planning_baseline"]["exceeds"],
                missing=r["missing"], grid=r["grid"]["statement"], stakeholders=[s["name"] for s in r["stakeholders"]], kind="deterministic_estimate", source=r["source"]["title"] + ", " + r["source"]["date"])
def t_comparable_projects(c, a):
    from . import kb as KB
    return dict(projects=[dict(id=p["id"], name=p["name"], location=p["location"], type=p["type"], status=p["status"], challenges=p["challenges"], sources=[s["url"] for s in p["sources"]]) for p in KB.comparable_projects(a.get("jurisdiction"), limit=5)],
                kind="documented_seed_list", note="No causes inferred; not a census; no rejected or cancelled siting decision verified yet.")
def t_planning_questions(c, a):
    from . import kb as KB
    q = KB.planning_questions(); return dict(questions=[x["q"] for x in q["questions"]], status=q["status"], source=q["source"]["title"] + ", " + q["source"]["date"], note=q["verification"])
def t_stakeholder_dependencies(c, a):
    """Cross-stakeholder tensions and dependencies from the rule table (lab/coordination.py). Documented items cite sources; hypotheses are labelled."""
    from . import stakeholders as SH, coordination as CO
    j = _s(a.get("jurisdiction"), "jurisdiction", 60); pads = int(_i(a.get("pads", 1), "pads", 1, 4))
    b = SH.build(c, j, dict(pads=pads)); g = CO.graph(b); cf = CO.conflicts(b)
    return dict(counts=g["counts"], tensions=[dict(id=x["id"], between=x["between"], basis=x["basis"], text=x["text"][:260], sources=x.get("src", [])) for x in cf[:6]], reading=g["reading"], kind="rule_table_not_findings")
def t_development_findings(c, a):
    """Prioritized developer findings (what we found, why it matters, what it could affect, next steps, who to ask, known vs unknown) for a scenario. Deterministic; no costs, durations, risk scores or approval predictions."""
    from . import planning as PL, infra as I, energy as EN
    asm = I.assumptions(dict(pads=int(_i(a.get("pads", 1), "pads", 1, 4)), charging_units=int(_i(a.get("charging_units", 2), "charging_units", 0, 24)), terminal=bool(a.get("terminal", True))))
    loc = dict(lat=_f(a["lat"], "lat", -90, 90), lon=_f(a["lon"], "lon", -180, 180)) if a.get("lat") is not None and a.get("lon") is not None else None
    en = EN.plan(dict(chargers=asm["charging_units"], charger_kw=350, terminal=asm["terminal"])) if asm["charging_units"] > 0 else None
    pk = PL.packet(c, _s(a.get("jurisdiction"), "jurisdiction", 60), asm, None, loc, None, energy=en); F = pk["findings"]; top = int(_i(a.get("top", 5), "top", 1, 11))
    return dict(kind="development_findings", rules=F["rules"], jurisdiction=pk["jurisdiction"], determination=F["determination"], findings=[dict(rank=f["rank"], id=f["id"], domain=f["domain"], title=f["title"], headline=f["headline"], why=f["why"][:300], affects=[dict(area=x["area"], basis=x["basis"], text=x["text"][:160]) for x in f["affects"][:3]],
                next_steps=f["next_steps"][:3], coordinate=[x["name"] for x in f["coordinate"]][:4], ranked_because=f["priority_reasons"][:2], missing=f["known"]["missing"][:3]) for f in F["findings"][:top]])
def t_planning_considerations(c, a):
    """Planning-phase considerations, documented bottlenecks, ordering and who to contact for a scenario (data/kb/planning_*.json). Basis labels separate documented, hypothesis and unknown. No durations or costs."""
    from . import planning as PL, infra as I
    asm = I.assumptions(dict(pads=int(_i(a.get("pads", 1), "pads", 1, 4)), charging_units=int(_i(a.get("charging_units", 2), "charging_units", 0, 24)), terminal=bool(a.get("terminal", True))))
    cons = PL.applicable(asm); seq = PL.sequence([x["id"] for x in cons]); topic = a.get("topic")
    if topic is not None: topic = _s(topic, "topic", 40); cons = [x for x in cons if x["domain"] == topic]
    return dict(count=len(cons), considerations=[dict(id=x["id"], domain=x["domain"], title=x["title"], basis=x["basis"], owners=x["owners"], first_unknown=(x["unknowns"] or [""])[0][:160]) for x in cons[:20]],
                documented_bottlenecks=[dict(id=x["id"], note=x["bottleneck"]["note"][:220]) for x in PL.applicable(asm) if x.get("bottleneck")], documented_gates=[g["items"] for g in seq["gates"]],
                kind="authored_map_not_findings", note="Basis labels apply. No duration, cost or outcome is estimated. Domains: site_selection, aviation, infrastructure, environment_community, commercial, safety, resilience, approvals.")
def t_search_facts(c, a):
    """Keyword search over the hand-written fact cards (data/kb/fact_cards.json)."""
    import json as _j; from pathlib import Path as _P
    q = _s(a.get("query"), "query"); k = _i(a.get("k", 3), "k", 1, 5)
    cards = _j.loads((_P(__file__).resolve().parents[1] / "data/kb/fact_cards.json").read_text())["cards"]
    terms = {w for w in re.findall(r"[a-z0-9]{3,}", q.lower())}
    sc = sorted(((len(terms & set(re.findall(r"[a-z0-9]{3,}", x["text"].lower()))), x) for x in cards), key=lambda t: -t[0])
    return dict(results=[dict(id=x["id"], source_id=x["source_id"], text=x["text"]) for n, x in sc if n][:k])
def t_obstacles_near(c, a):
    """Known FAA Digital Obstacle File records within radius of a point (local file, Florida). Verified and unverified records are labelled; a record is NOT a survey and absence is NOT clearance."""
    from . import dof as DOF
    lat = _f(a.get("lat"), "lat", -90, 90); lon = _f(a.get("lon"), "lon", -180, 180); rad = _f(a.get("radius_m", 1500), "radius_m", 100, 5000); k = _i(a.get("k", 5), "k", 1, 10)
    r = DOF.query(lat, lon, radius_m=rad, limit=5000)
    if r is None: return dict(status="not_loaded", message="no DOF file in cache/dof/")
    tall = sorted(r["hits"], key=lambda h: -(h["agl_ft"] or 0))[:k]
    return dict(status="ok" if r["count"] else "none_at_point", radius_m=rad, count=r["count"], vintage=r["vintage"], file_sha256=r["file_sha256"], tallest=[{x: h[x] for x in ("number", "type", "agl_ft", "amsl_ft", "status", "distance_m", "lighting", "vertical_accuracy")} for h in tall],
                caveat="Known obstacles of aviation interest only; verified (O) and unverified (U) are different reliability; not a Part 77 evaluation, not a clearance finding.")
def t_regulatory_status(c, a):
    from . import stakeholders as SH
    d = SH.SRC.get("faa-ac-150-5390-4"); cur = SH.SRC.get("faa-eb105a")
    return dict(current=dict(id=cur["id"], title=cur["title"], status=cur["status"], version=cur["version"]), draft=dict(id=d["id"], title=d["title"], status="draft (not a requirement)", version=d["version"], note=d.get("note", "")),
                statement="Treat EB 105A as the current FAA vertiport guidance until a final circular is published. Provision-level comparison needs both texts ingested.")

TOOLS = {
    "search_pages": dict(fn=t_search_pages, args="jurisdiction:str, query:str, k:int=5", doc="Keyword search over captured pages of one jurisdiction."),
    "read_page": dict(fn=t_read_page, args="doc_id:str, page:int", doc="Read the first 1200 chars of one captured page."),
    "list_xrefs": dict(fn=t_list_xrefs, args="doc_id:str, page:int", doc="Cross-references on a page and whether their targets are captured."),
    "evidence_frontier": dict(fn=t_evidence_frontier, args="pages:[{doc_id,page}] (1..8)", doc="Uncaptured provisions the given pages depend on, by authority tier."),
    "topic_terms": dict(fn=t_topic_terms, args="topic:str", doc="Suggested search terms for a topic."),
    "check_coverage": dict(fn=t_check_coverage, args="jurisdiction:str, topic:str", doc="Evidence coverage cell for jurisdiction and topic."),
    "verify_quote": dict(fn=t_verify_quote, args="doc_id:str, page:int, quote:str", doc="Structural check that a quotation appears on a page."),
    "nearest_facilities": dict(fn=t_nearest_facilities, args="lat:float, lon:float, k:int=3", doc="Nearest verified facilities (geometry only)."),
    "search_official": dict(fn=t_search_official, args="query:str, k:int(1..10)", doc="Search ingested federal/state official documents (page-level). Empty until documents are ingested."),
    "geo_context": dict(fn=t_geo_context, args="lat:float, lon:float, layers:str(optional comma list of layer ids, max 8)", doc="Resolve a conceptual point to its county/municipality from boundary data and return cached map facts (flood, wetlands, airspace, roads, population) with limits. Facts are not findings."),
    "official_sources": dict(fn=t_official_sources, args="stakeholder:str(any|suntrax|faa|fdot|local), query:str", doc="Official federal/state/SunTrax sources identified (not ingested) for a stakeholder."),
    "energy_estimate": dict(fn=t_energy_estimate, args="chargers:int(0..24), charger_kw:float, simultaneous:int(optional), flights_per_day:float(optional), kwh_per_charge:float(optional)", doc="Deterministic estimate of peak charging demand in kW/MW under stated assumptions. Not verified grid capacity."),
    "comparable_projects": dict(fn=t_comparable_projects, args="jurisdiction:str", doc="Documented AAM projects and studies from cited sources (seed list; no causes inferred)."),
    "planning_questions": dict(fn=t_planning_questions, args="", doc="Planning questions seeded from FDOT guidebook checklist topics (our wording)."),
    "stakeholder_dependencies": dict(fn=t_stakeholder_dependencies, args="jurisdiction:str, pads:int(1..4, optional)", doc="Who depends on whom and where stakeholder interests may conflict for this proposal; documented items cite sources, others are labelled hypotheses."),
    "regulatory_status": dict(fn=t_regulatory_status, args="", doc="Current FAA vertiport guidance versus the draft that would replace it."),
    "development_findings": dict(fn=t_development_findings, args="jurisdiction:str, pads:int=1, charging_units:int=2, terminal:bool=True, lat:float=None, lon:float=None, top:int=5", doc="Prioritized developer findings for a scenario: what was found (data), why it matters, what it could affect, next steps, who to ask, known versus unknown. Deterministic; no costs, durations or approval predictions."),
    "obstacles_near": dict(fn=t_obstacles_near, args="lat:float, lon:float, radius_m:float=1500, k:int=5", doc="Known FAA Digital Obstacle File records near a point (vintage reported; not a clearance finding)."),
    "search_facts": dict(fn=t_search_facts, args="query:str, k:int=3", doc="Keyword search over verified fact cards (FDOT table, BETA specification, FAA guidance status)."),
    "planning_considerations": dict(fn=t_planning_considerations, args="pads:int(1..4), charging_units:int(0..24), terminal:bool, topic:str(optional domain id)", doc="Planning-phase considerations for the scenario with evidence basis (documented/hypothesis/unknown), documented bottlenecks and documented ordering. Not findings; no durations or costs."),
    "finish": dict(fn=None, args="reason:str", doc="Stop and report."),
}
def run_tool(ctx, name, args):
    if name not in TOOLS or TOOLS[name]["fn"] is None: raise ToolError(f"unknown or non-executable tool: {name}")
    if not isinstance(args, dict) or len(args) > 6: raise ToolError("args must be an object")
    return TOOLS[name]["fn"](ctx, args)
