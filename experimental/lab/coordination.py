"""Cross-stakeholder coordination engine (lab). Explicit relationships between scenario changes, stakeholder responsibilities, evidence and open questions.
Edges carry a BASIS: documented (a source we identified or captured says so), derived (computed from evidence/gaps), hypothesis (our prompt, no source). Only documented or derived
relations may be called "evidence-backed". Nothing here assigns work to a named person or agency, decides suitability, or implies agency review or endorsement.
Responsible-stakeholder entries are SUGGESTED CATEGORIES to discuss in a meeting."""
import hashlib, json, time
from pathlib import Path
from . import stakeholders as SH, infra as I, tools as T
ST = list(SH.ROLES)
# What a change in the scenario touches. rule -> (issues touched, why, basis, sources)
TRIGGERS = {
    "pads": dict(issues=["design-criteria", "airspace-notice", "ground-access", "noise-environment"], why="More pads change facility size, operations count and traffic; the notice, design criteria, access and noise questions all depend on them.", basis="derived", src=["faa-eb105a", "faa-7460"]),
    "charging_units": dict(issues=["power-charging"], why="Charging load and battery fire/electrical approvals scale with the number of units.", basis="hypothesis", src=[]),
    "terminal": dict(issues=["land-use", "accessibility-community", "ground-access", "power-charging"], why="A passenger terminal adds a building use, accessibility duties, passenger access and electrical service to the picture.", basis="derived", src=["fdot-aam"]),
    "aircraft_class": dict(issues=["design-criteria", "noise-environment", "research-handoff"], why="The aircraft size class drives which design reference and which test or noise data matter.", basis="documented", src=["faa-eb105a", "suntrax-fdot"]),
    "jurisdiction": dict(issues=["land-use", "state-site-approval", "hazard-zones", "noise-environment", "power-charging", "ground-access", "accessibility-community"], why="Local code, zoning approval and local utilities change with the governing jurisdiction.", basis="derived", src=["fdot-site-approval"]),
    "component": dict(issues=[], why="Selecting a component only changes which issues are highlighted.", basis="derived", src=[]),
}
# Sequence and dependency edges between issues (documented ones cite the FDOT page that lists the order).
EDGES = [
    ("land-use", "state-site-approval", "precedes", "documented", ["fdot-site-approval"], "FDOT lists local zoning approval (or confirmation it does not apply) as the first step."),
    ("state-site-approval", "landing-area-notice", "coordinates_with", "documented", ["fdot-site-approval", "faa-forms"], "FDOT lists FAA Form 7480-1 with a favorable determination before its site-approval application."),
    ("landing-area-notice", "airspace-notice", "coordinates_with", "derived", ["faa-forms", "faa-pham-11-2"], "Both are FAA notices; FAA's review of a new airport includes the Part 77 obstruction check."),
    ("design-criteria", "landing-area-notice", "informs", "derived", ["faa-eb105a", "faa-pham-11-2"], "FAA's review checks conformance with agency design criteria; EB 105A is the vertiport design guidance."),
    ("research-handoff", "design-criteria", "informs", "hypothesis", [], "Test results could inform dimensions; no source says how or when they would be published."),
    ("research-handoff", "noise-environment", "informs", "hypothesis", [], "Measured test noise could support environmental review; no source confirms availability."),
    ("hazard-zones", "land-use", "constrains", "derived", ["fl-332-15"], "State law asks FDOT to review hazard-zone regulations that local land use must respect."),
    ("ground-access", "land-use", "depends_on", "derived", ["fdot-aam"], "Access and parking standards sit inside the local approval pathway."),
    ("power-charging", "land-use", "depends_on", "hypothesis", [], "Utility and building approvals usually accompany the land-use approval; no source captured."),
    ("accessibility-community", "land-use", "depends_on", "derived", ["fdot-aam"], "FDOT's toolkit lists public-engagement material for local governments."),
]
# Potential conflicts: only those with a documented basis are called evidence-backed.
CONFLICTS = [
    dict(id="fed-state-traffic-pattern", issues=["state-site-approval", "landing-area-notice"], between=["faa", "fdot"], basis="documented", src=["faa-counsel-2020", "fac-14-60-005", "fl-330-30"],
         text="An FAA legal interpretation (2020, Miami heliport) says a Florida requirement about signed agreements for air traffic patterns is preempted, while Florida's site-approval rule and statute have contained such a requirement.",
         limits="One letter about one dispute. The current rule text, whether it applies to vertiports and whether Florida changed it are NOT established here.", next="Ask FDOT and the FAA airports district office which requirement currently governs a vertiport."),
    dict(id="guidance-vs-binding", issues=["design-criteria"], between=["faa", "local"], basis="documented", src=["faa-eb105a"],
         text="FAA presents EB 105A as non-binding guidance with voluntary conformity, so a local code that adopts, ignores or restates it creates a place where requirements may diverge.", limits="Whether any local code references EB 105A is not established.", next="Search the local code for references to FAA engineering briefs or design guidance."),
    dict(id="sequence-dependency", issues=["land-use", "state-site-approval", "landing-area-notice"], between=["local", "fdot", "faa"], basis="documented", src=["fdot-site-approval"],
         text="FDOT's page puts local zoning first, then the FAA notice, then FDOT site approval, so a delay or change in one stakeholder's step moves the others.", limits="The page covers airports; confirm for vertiports.", next="Draw the actual approval timeline with each office."),
]
def issue_map(b): return {r["id"]: r for r in b["matrix"]}
def graph(b):
    rows = issue_map(b); nodes = [dict(id=k, kind="stakeholder", label=SH.ROLES[k][0]) for k in ST] + [dict(id=r["id"], kind="issue", label=r["issue"], evidence_counts=dict(captured=len(r["captured_evidence"]), identified=len(r["identified_sources"]), missing=len(r["missing_evidence"])), unresolved=len(r["unresolved_questions"])) for r in b["matrix"]]
    edges = [dict(source=s, target=r["id"], relation="involved_in", basis="derived") for r in b["matrix"] for s in r["stakeholders"]]
    for a, c, rel, basis, src, why in EDGES:
        if a in rows and c in rows: edges.append(dict(source=a, target=c, relation=rel, basis=basis, sources=src, why=why))
    return dict(kind="cross_stakeholder_graph", nodes=nodes, edges=edges, counts=dict(nodes=len(nodes), edges=len(edges), documented=sum(1 for e in edges if e["basis"] == "documented"), hypothesis=sum(1 for e in edges if e["basis"] == "hypothesis")),
                reading="Edges marked hypothesis are our prompts, not findings. 'documented' means an identified source states the relation; the source was not read end to end.")
def conflicts(b):
    rows = issue_map(b); out = []
    for c in CONFLICTS:
        if not all(i in rows for i in c["issues"]): continue
        out.append(dict(c, evidence_backed=c["basis"] == "documented", sources=[SH._src_view(i) for i in c["src"]], status="potential conflict to reconcile; not a finding"))
    for r in b["matrix"]:  # derived: captured local pages exist but cited provisions are missing
        if r["captured_evidence"] and any(m["tier"] == "missing" for m in r["missing_evidence"]):
            out.append(dict(id="gap-" + r["id"], issues=[r["id"]], between=["local"], basis="derived", evidence_backed=True, text=f"Retrieved local pages on '{r['issue']}' depend on provisions that are not captured, so the local position cannot be stated completely.", limits="Derived from the cross-reference index (regex), completeness not claimed.", sources=[], status="gap to close; not a finding"))
    return out
def impact(ctx, jurisdiction, before, after, comp_before=None, comp_after=None, jur_before=None, geo=None):
    """Change-impact analysis: which issues, stakeholders and open questions a scenario change touches. Deterministic; cites the rule's basis."""
    a, c = I.assumptions(before), I.assumptions(after); changed = [k for k in a if a[k] != c[k]]
    if jur_before and jur_before != jurisdiction: changed.append("jurisdiction")
    if comp_before != comp_after: changed.append("component")
    b = SH.build(ctx, jurisdiction, after, comp_after, None, geo); rows = issue_map(b); touched = {}
    for k in changed:
        t = TRIGGERS[k]
        for i in t["issues"]:
            if i in rows: touched.setdefault(i, []).append(dict(change=k, from_=(a.get(k) if k in a else (jur_before if k == "jurisdiction" else comp_before)), to=(c.get(k) if k in c else (jurisdiction if k == "jurisdiction" else comp_after)), why=t["why"], basis=t["basis"], sources=t["src"]))
    items = []
    for i, why in touched.items():
        r = rows[i]; items.append(dict(issue_id=i, issue=r["issue"], stakeholders=r["stakeholders"], reasons=why, new_questions=r["unresolved_questions"][:2], evidence=dict(captured=len(r["captured_evidence"]), identified=len(r["identified_sources"]), missing=len(r["missing_evidence"]))))
    stk = {s: sum(1 for it in items if s in it["stakeholders"]) for s in ST}
    ripple = [dict(source=e["source"], target=e["target"], relation=e["relation"], basis=e["basis"]) for e in graph(b)["edges"] if e["relation"] != "involved_in" and (e["source"] in touched) ]
    return dict(kind="change_impact", changed=changed, issues_touched=items, stakeholders_affected=stk, downstream_links=ripple, basis_note="documented/derived/hypothesis labels come from the trigger rules; hypothesis rows are prompts, not findings", determination="none")
# ---------- shared action register ----------
CATEGORY = {"suntrax": "research / testing body", "faa": "federal aviation authority", "fdot": "state transportation planning", "local": "local government or industry"}
def register(b):
    acts = []
    for r in b["matrix"]:
        for n, a in enumerate(r["next_actions"]):
            acts.append(dict(id=f"{r['id']}#{n + 1}", issue_id=r["id"], issue=r["issue"], action=a, suggested_categories=[CATEGORY[s] for s in r["stakeholders"]], assigned_to=None, assignment_note="Suggested categories only. Nobody has been assigned or asked.", status="open", review="unreviewed"))
    return acts
# ---------- persistence with audit trail ----------
import threading, os
_FLOCK = threading.Lock()
class FileBackend:
    """One JSON file per investigation. get -> (doc|None, generation); cas = compare-and-swap on the generation (content hash), serialised in-process."""
    def __init__(self, root): self.dir = Path(root)
    def get(self, iid):
        p = self.dir / f"{iid}.json"
        if not p.exists(): return None, "0"
        b = p.read_bytes(); return json.loads(b), hashlib.sha1(b).hexdigest()    # generation = content hash (file mtimes are too coarse to detect two quick writes)
    def cas(self, iid, d, expected):
        with _FLOCK:
            cur = self.get(iid)[1]
            if cur != str(expected): return False
            self.dir.mkdir(parents=True, exist_ok=True); p = self.dir / f"{iid}.json"; tmp = p.with_suffix(".tmp"); tmp.write_text(json.dumps(d, indent=1)); os.replace(tmp, p); return True
    def ids(self): return sorted(f.stem for f in self.dir.glob("*.json")) if self.dir.exists() else []
class Scoped:
    """Per-visitor namespace over any backend: keys are '<owner>__<id>'; a visitor can list, read and write only their own, up to a cap."""
    def __init__(self, inner, owner, cap=20): self.inner, self.pre, self.cap = inner, owner + "__", cap
    def get(self, iid): return self.inner.get(self.pre + iid)
    def cas(self, iid, d, expected):
        if expected == "0" and len(self.ids()) >= self.cap: raise T.ToolError(f"limit of {self.cap} saved investigations per visitor reached")
        return self.inner.cas(self.pre + iid, d, expected)
    def ids(self): return [i[len(self.pre):] for i in self.inner.ids() if i.startswith(self.pre)]
class Store:
    """Investigation store with a hash-chained audit trail. Every write is a compare-and-swap on the object generation and is retried on conflict, so two instances cannot silently fork the chain."""
    def __init__(self, root=None, clock=time.time, backend=None): self.backend = backend or FileBackend(root); self.dir = getattr(self.backend, "dir", None); self.clock = clock
    @staticmethod
    def _id(iid):
        if not isinstance(iid, str) or not iid.replace("-", "").isalnum() or len(iid) > 40: raise T.ToolError("bad investigation id")
        return iid
    def _update(self, iid, fn):
        for _ in range(6):
            d, gen = self.backend.get(self._id(iid))
            if d is None: raise T.ToolError("no such investigation")
            fn(d)
            if self.backend.cas(iid, d, gen): return d
        raise T.ToolError("investigation changed concurrently; reload and retry")
    @staticmethod
    def _h(prev, ev): return hashlib.sha256((prev + json.dumps(ev, sort_keys=True)).encode()).hexdigest()[:16]
    def _event(self, d, kind, detail):
        prev = d["audit"][-1]["hash"] if d["audit"] else "genesis"; ev = dict(t=round(self.clock(), 3), kind=kind, detail=detail, actor="local user (unauthenticated)")
        ev["hash"] = self._h(prev, ev); ev["prev"] = prev; d["audit"].append(ev)
    def save(self, name, scenario, brief_sha, actions, iid=None):
        if not isinstance(name, str) or not (1 <= len(name.strip()) <= 80): raise T.ToolError("name must be 1..80 characters")
        iid = iid or hashlib.sha256(f"{self.clock()}{name}".encode()).hexdigest()[:12]
        d = dict(id=iid, name=name.strip(), scenario=scenario, brief_sha256=brief_sha, actions=actions, audit=[], conceptual=True, human_review="unreviewed", note="Local file. Anyone with access to this machine can edit it; the audit chain detects accidental edits, not malicious ones.")
        self._event(d, "created", dict(brief_sha256=brief_sha, actions=len(actions)))
        if not self.backend.cas(self._id(iid), d, "0"): raise T.ToolError("investigation id already exists")
        return d
    def load(self, iid):
        d, _ = self.backend.get(self._id(iid))
        if d is None: raise T.ToolError("no such investigation")
        return d
    def list(self):
        out = []
        for i in self.backend.ids():
            try: d = self.backend.get(i)[0]; out.append(dict(id=d["id"], name=d["name"], created=d["audit"][0]["t"], human_review=d["human_review"], actions=len(d["actions"]), jurisdiction=d["scenario"].get("resolved_jurisdiction") or d["scenario"].get("jurisdiction")))
            except Exception: continue
        return out
    def note(self, iid, kind, detail): return self._update(iid, lambda d: self._event(d, kind, detail))
    def review(self, iid, action_id, status=None, review=None, note="", reviewer=""):
        return self._update(iid, lambda d: self._review(d, action_id, status, review, note, reviewer))
    def _review(self, d, action_id, status, review, note, reviewer):
        a = next((x for x in d["actions"] if x["id"] == action_id), None)
        if not a: raise T.ToolError("no such action")
        if status is not None:
            if status not in ("open", "in_discussion", "done", "not_applicable"): raise T.ToolError("bad status")
            a["status"] = status
        if review is not None:
            if review not in ("unreviewed", "reviewed", "disputed"): raise T.ToolError("bad review state")
            a["review"] = review
        if not isinstance(note, str) or len(note) > 300 or not isinstance(reviewer, str) or len(reviewer) > 60: raise T.ToolError("note up to 300 and reviewer up to 60 characters")
        self._event(d, "action_updated", dict(action=action_id, status=a["status"], review=a["review"], note=note.strip(), reviewer=reviewer.strip() or "(not given; unverified)"))
        d["human_review"] = "reviewed" if all(x["review"] == "reviewed" for x in d["actions"]) else ("partially reviewed" if any(x["review"] != "unreviewed" for x in d["actions"]) else "unreviewed")
        return d
    def verify(self, iid):
        d = self.load(iid); prev = "genesis"
        for ev in d["audit"]:
            core = {k: v for k, v in ev.items() if k not in ("hash", "prev")}
            if ev["prev"] != prev or ev["hash"] != self._h(prev, core): return dict(ok=False, broken_at=ev["t"])
            prev = ev["hash"]
        return dict(ok=True, events=len(d["audit"]))
def compare(ctx, a, b, builder=None):
    """Compare two saved investigations by regenerating their briefs from the stored scenarios (deterministic)."""
    def mk(d): s = d["scenario"]; return builder(s) if builder else SH.build(ctx, s["jurisdiction"], s.get("assumptions"), s.get("component"), s.get("location"))
    ba, bb = mk(a), mk(b); ra, rb = issue_map(ba), issue_map(bb); diffs = []
    for i in ra:
        x, y = ra[i], rb[i]; d = {k: (len(x[k]), len(y[k])) for k in ("captured_evidence", "identified_sources", "missing_evidence", "assumptions", "unresolved_questions") if len(x[k]) != len(y[k])}
        if d: diffs.append(dict(issue_id=i, issue=x["issue"], changes=d))
    sa, sb = a["scenario"], b["scenario"]
    return dict(kind="investigation_comparison", a=dict(id=a["id"], name=a["name"]), b=dict(id=b["id"], name=b["name"]), scenario_changes={k: (sa.get(k), sb.get(k)) for k in ("jurisdiction", "assumptions", "component") if sa.get(k) != sb.get(k)},
                summary=dict(a=ba["summary"], b=bb["summary"]), issue_differences=diffs, same_brief=ba["sha256"] == bb["sha256"], determination="none")

# ---------- unified component intelligence: four independent stakeholder sections ----------
def component_intel(b, component):
    """What each stakeholder perspective can say about ONE selected component. Each section is built only from that stakeholder's own sources, questions and gaps:
    a gap in one jurisdiction's local code never empties the SunTrax, FAA or FDOT sections. Nothing here is a finding."""
    if component not in I.COMPONENTS: raise T.ToolError("unknown component")
    rows = [r for r in b["matrix"] if component in r["components"]]; ids = {r["id"] for r in rows}; g = graph(b); conf = conflicts(b)
    deps = [e for e in g["edges"] if e["relation"] != "involved_in" and (e["source"] in ids or e["target"] in ids)]
    lbl = {r["id"]: r["issue"] for r in b["matrix"]}
    geo = (b.get("geography") or {}).get("resolution") or {}
    sections = {}
    for s in ST:
        mine = [r for r in rows if s in r["stakeholders"]]
        sources, seen = [], set()
        for r in mine:
            for x in r["identified_sources"] + r.get("official_captured", []):
                if x["stakeholder"] == s and x["id"] not in seen: seen.add(x["id"]); sources.append(x)
        local = [dict(e, issue=r["issue"]) for r in mine for e in r["captured_evidence"]] if s == "local" else []
        facts = {}
        for r in mine:
            for f in r.get("geographic_facts", []):
                if s in f.get("stakeholders", []): facts[f["layer"]] = f
        missing = [dict(m, issue=r["issue"]) for r in mine for m in r["missing_evidence"] if (s == "local" or "local" not in m["what"].lower() and "captured local" not in m["what"].lower())]
        if s != "local": missing = [m for m in missing if not m["what"].startswith("No captured local") and "cited by retrieved pages" not in m["what"]]
        qs = [dict(issue=r["issue"], question=q) for r in mine for q in r["unresolved_questions"]]
        acts = [dict(issue=r["issue"], action=a) for r in mine for a in r["next_actions"]]
        inter = [dict(issue=r["issue"], text=p["text"]) for r in mine for p in r["potential_interactions"] if p["tier"] == "potential_interaction"]
        my_deps = [dict(e, source_label=lbl.get(e["source"], e["source"]), target_label=lbl.get(e["target"], e["target"])) for e in deps if e["source"] in {r["id"] for r in mine} or e["target"] in {r["id"] for r in mine}]
        my_conf = [c for c in conf if s in c.get("between", []) and (set(c["issues"]) & ids)]
        gap = []
        if s == "local":
            if not local: gap.append(f"No local-code pages are captured for {b['jurisdiction']}" + (f" (point resolves to {geo.get('applicable_local')})" if geo.get("applicable_local") else "") + ". This is an evidence gap, not an absence of rules; nothing from another jurisdiction is used.")
        elif not sources: gap.append("No official source has been identified for this stakeholder and component yet.")
        if sources and not any(x.get("ingested") for x in sources): gap.append("Sources are identified, not yet ingested: the page text has not been read by the tool.")
        sections[s] = dict(stakeholder=s, name=ROLE_NAME[s], issues=[dict(id=r["id"], issue=r["issue"]) for r in mine], local_code_evidence=local, official_sources=sources, map_facts=list(facts.values()), missing=missing, unresolved_questions=qs,
                           dependencies=my_deps, potential_conflicts=my_conf, potential_interactions=inter, next_actions=acts, evidence_gaps=gap,
                           state=("has_evidence" if (local or any(x.get("ingested") for x in sources) or any(f["status"] in ("ok", "none_at_point") for f in facts.values())) else ("identified_sources_only" if sources else "gaps_only")))
    return dict(kind="component_intelligence", component=component, label=I.COMPONENTS[component]["label"], dimensions_note=I.COMPONENTS[component]["dims_m"], conceptual=True, jurisdiction=b["jurisdiction"], resolution=geo,
                jurisdiction_basis=(b.get("geography") or {}).get("jurisdiction_basis"), sections=sections, issue_count=len(rows), shared_dependencies=deps, brief_sha256=b["sha256"],
                determination="none: sources, gaps, questions and actions to discuss. No suitability, compliance, engineering or safety finding. Dimensions are illustrative.", human_reviewed=False)
ROLE_NAME = {k: v[0] for k, v in SH.ROLES.items()}
