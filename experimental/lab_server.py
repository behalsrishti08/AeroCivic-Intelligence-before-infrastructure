#!/usr/bin/env python3
"""AeroCivic Lab server (EXPERIMENTAL, separate from production). Stdlib only. Loopback by default. Offline: makes no model call, no network call, spends nothing.
Usage (repo root): python3 experimental/lab_server.py [--port 8091]"""
import argparse, gzip, json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic"): sys.path.insert(0, str(p))
import server as PROD
import live as LIVE   # the public app's guarded Vertex analyzer (ledger, caps, breaker); only constructed when AEROCIVIC_LIVE=1
from experimental.lab import tools as T, planner as P, agent as A, whatif as W, engine as E, infra as I, naip as N, stakeholders as SH, coordination as CO, corpus_ingest as CI, geo as GEO, decision_impact as DI, answer as AN, rights as RT, intel as INTEL, planning as PL
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:; "
       "connect-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")   # no third-party origins: tiles come from bundled assets only
DATA_OK = {"inventory.geojson": "geo/inventory.geojson", "graph.json": "graph.json", "coverage.json": "coverage.json", "traces.json": "traces.json", "frontier.json": "frontier.json", "places.json": "places.json"}
GZ = {}
COMPRESSIBLE = lambda c: c.split(";")[0] in ("text/html", "text/javascript", "text/css", "application/json", "application/geo+json", "model/gltf+json", "image/svg+xml", "application/xml")
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css", ".json": "application/json", ".geojson": "application/geo+json", ".gltf": "model/gltf+json", ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".wasm": "application/wasm", ".xml": "application/xml", ".glb": "model/gltf-binary"}
import re, os as _os, hashlib as _hl, secrets as _sec
from lab import where as WH,  store_gcs as SG, energy as EN, kb as KB
_HITS = {}
API_VERSION = "api-7"
API_ROUTES = ("answer", "stress", "playback", "investigate", "whatif", "component", "energy", "brief", "component_intel", "regulatory_change", "intel", "impact", "resolve", "coordination", "planning", "nasa_coverage", "investigations/save", "investigations/list", "investigations/open", "investigations/review", "investigations/compare", "obstacles", "whatif_ops", "journey_reversal", "mobility", "interpret")
def _code_stamp():
    """Cheap fingerprint of the Python and page files on disk (sizes and mtimes). Compared with the value taken at start-up so /status can say 'the code changed after this process started: restart'."""
    here = Path(__file__).resolve().parent; fs = [here / "lab_server.py"] + sorted((here / "lab").glob("*.py")) + sorted((here / "lab/evo").glob("*.py")) + sorted((here / "web").glob("*.js"))
    return hash(tuple((f.name, f.stat().st_size, int(f.stat().st_mtime)) for f in fs if f.exists()))
_CODE_AT_START = _code_stamp()
import threading as _th
_STRESS_CACHE = {}; _STRESS_FLIGHT = {}; _STRESS_LOCK = _th.Lock(); _STRESS_SEM = _th.BoundedSemaphore(int(_os.environ.get("STRESS_CONCURRENCY", "2")))
class Busy(Exception): pass
MAX_BODY = 4096; INV_DIR = Path(__file__).resolve().parent / "investigations"; MAX_Q = 800

class Lab:
    def __init__(self, root=ROOT, naip_live=False, tiles=None, geo_live=False, geo=None):
        self.tiles = tiles or N.Tiles(root / "experimental/cache/naip", live=naip_live)
        self.state = PROD.State(root, root / "aerocivic/data/bundle.json"); d = root / "experimental/data"
        load = lambda n: json.loads((d / n).read_text()) if (d / n).exists() else {}
        self.inv = load("geo/inventory.geojson"); self.matrix = load("coverage.json")
        self.corpus = CI.load(self.state, root / "experimental/corpus"); self.state._manifests = self.corpus
        for m in self.corpus: SH.INGESTED[m["source_id"]] = m
        self.geo = geo or GEO.Geo(live=geo_live, bound=root / "experimental/data/geo/boundaries", cache=root / "experimental/cache/geo"); self.geo.docs_provider = lambda: self.with_docs()
        self._tl = _th.local(); self.ctx = T.Ctx(self.state, self.inv, matrix=self.matrix); self.ctx.geo = self.geo
    def build(self):
        """Fingerprint of the code and web assets this process was started with (verifies a restart picked up the latest files)."""
        import hashlib
        if getattr(self, "_build", None): return self._build   # fingerprint of what this process started with: compute once (rglob over vendored Cesium made /status slow)
        if not hasattr(self, "_started"): self._started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        h = hashlib.sha1(); here = Path(__file__).resolve().parent
        for f in sorted(list((here / "web").rglob("*.js")) + list((here / "web/assets").glob("*.gltf")) + list((here / "lab").glob("*.py"))): h.update(f.name.encode() + str(f.stat().st_size).encode())
        self._build = dict(started=getattr(self, "_started", None), files_hash=h.hexdigest()[:12], layers=[l["id"] for l in GEO.LAYERS]); return self._build
    def status(self):
        if not hasattr(self, "_started"): self._started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        return dict(api=dict(version=API_VERSION, routes=list(API_ROUTES), code_changed_since_start=_code_stamp() != _CODE_AT_START), build=self.build(), lab="experimental", engine=E.ENGINE, engine_info=E.info(), model_calls=("live: Vertex AI (guarded)" if (self.analyzer() is not None and self.analyzer().cfg.enabled) else "none: offline"), live=(self.analyzer().status() if self.analyzer() is not None else dict(enabled=False, mode="offline")), imagery=dict(base="Natural Earth II (bundled with CesiumJS, offline)", naip=self.tiles.mode(), cached_tiles=self.tiles.count(), attribution=N.ATTRIBUTION, stats=self.tiles.stats), geo=dict(live=self.geo.facts.live, boundary_files=len(list((ROOT / "experimental/data/geo/boundaries").glob("*.geojson"))), meaning="live=false: no public map service is ever called; facts show not_loaded/live_disabled"), planners=dict(heuristic="available (deterministic, no model)", model_driven=("eligible: Gemini may choose tools on a request when live mode and the guard allow it; each answer reports what actually ran (planner_mode), with fallback to the deterministic planner" if (self.analyzer() is not None and self.analyzer().cfg.enabled and _os.environ.get("LAB_LLM_PLANNER", "1") != "0") else "not eligible: offline mode or model planner switched off; deterministic planner only")),
                    inventory=dict(status=self.inv.get("status"), features=len(self.inv.get("features", [])), fixture=bool(self.inv.get("fixture"))), jurisdictions=sorted(self.state.known_j), jurisdictions_with_documents=self.with_docs(), official_documents_ingested=[dict(doc_id=m["doc_id"], source_id=m["source_id"], pages=m["pages"], scope=m["scope"], page_basis=m["page_basis"]) for m in self.corpus])
    def with_docs(self):
        if getattr(self, "_wd", None) is None: self._wd = sorted(j for j in self.state.known_j if T.run_tool(self.ctx, "search_pages", dict(jurisdiction=j, query="heliport", k=1))["state"] != "no_documents_captured")
        return self._wd
    def investigate(self, p):
        if not isinstance(p, dict) or set(p) - {"question", "jurisdiction", "planner", "context", "override"}: raise T.ToolError("body must be an object with question, jurisdiction, planner, context")
        if p.get("planner", "heuristic") != "heuristic": raise T.ToolError("only the heuristic offline planner is enabled")
        q = T._s(p.get("question"), "question", MAX_Q); ctxl = ((p.get("context") or {}).get("location") if isinstance(p.get("context"), dict) else None)
        if ctxl is not None:
            if not isinstance(ctxl, dict): raise T.ToolError("location must be {lat, lon}")
            j, geo = self.policy(p.get("jurisdiction"), dict(lat=T._f(ctxl.get("lat"), "lat", -90, 90), lon=T._f(ctxl.get("lon"), "lon", -180, 180)), p.get("override"))
        else:
            j = T._s(p.get("jurisdiction"), "jurisdiction", 60); geo = None
            if j not in self.state.known_j: raise T.ToolError("unknown jurisdiction")
        if j not in self.state.known_j:   # resolved or unresolved, but no corpus for it: report the gap; never search another jurisdiction
            gapres = dict(kind="lab_investigation", status="evidence_gap", stop_reason="no_corpus_for_jurisdiction", engine=E.ENGINE, planner="none", question=q, jurisdiction=j, evidence_pages=[], gaps=[dict(code="no_documents_captured", detail=f"No local code documents are captured for {j}; nothing was searched elsewhere.", jurisdiction=j)], frontier=None, steps_used=0, llm_calls=0, cost_usd_settled=0.0,
                        context=A.Investigator.clean_context(p.get("context")), extraction="not_run", determination="none: this result lists provisions to read; it makes no suitability, approval or compliance finding", trace_events=0, run_id="no-run", human_reviewed=False, trace=[], trace_origin="no tool was run", geography=(geo or {}).get("resolution"))
            if ctxl is not None:   # no regulatory text for this place, but site and facility tools (nearest facilities, development findings, planning considerations) do not need it: run them and keep the gap explicit
                a, r = self._run_agent(q, j, p.get("context"))
                gapres.update(planner_mode=r.get("planner_mode"), planner="heuristic" if not (r.get("planner_mode") or {}).get("llm_steps") else "gemini", tool_findings=r.get("tool_findings", []), steps_used=r.get("steps_used", 0), trace=a.trace.events, trace_events=len(a.trace.events), trace_origin="recorded during this request", run_id=r.get("run_id", "no-run"),
                              tools_note="Regulatory search was not run (no documents captured for this jurisdiction). Only the tools listed in tool_findings ran.")
            return gapres
        a, r = self._run_agent(q, j, p.get("context")); r["trace"] = a.trace.events; r["trace_origin"] = "recorded during this request"; r["geography"] = (geo or {}).get("resolution"); return r
    def _planner(self):
        """Gemini-driven tool choice when the guarded live analyzer is on and this request carries visitor context; otherwise the deterministic offline planner. Never raises."""
        an = self.analyzer(); live = getattr(self._tl, "live", None) if hasattr(self, "_tl") else None
        if an is None or live is None or not an.cfg.enabled or _os.environ.get("LAB_LLM_PLANNER", "1") == "0": return P.HeuristicPlanner()
        ip, code = live
        def llm(prompt):
            r = an.guarded_text(prompt, ip, code, 768)
            if not r.get("ok"):
                e = P.PlannerError("live model unavailable: " + str(r.get("reason"))); e.error_class = "guard_refused"; raise e
            return r["text"], float(r.get("cost_upper_bound_usd") or 0.0)
        return P.HybridPlanner(llm)
    def _run_agent(self, q, j, ctx):
        pl = self._planner(); a = A.Investigator(self.ctx, pl, max_llm_calls=3); r = a.run(q, j, ctx)
        r["planner_mode"] = pl.mode() if hasattr(pl, "mode") else dict(kind="offline_heuristic", label="Offline deterministic planner (no model)")
        return a, r
    MISSION_SITES = {"suntrax": ("SunTrax", 28.0836, -81.9110), "florida poly": ("Florida Polytechnic University", 28.0661, -81.7501), "lakeland": ("Lakeland", 28.0395, -81.9498), "orlando": ("Orlando", 28.5383, -81.3792)}
    def interpret_mission(self, p, client_ip="", access_code=""):
        """Gemini reads a plain-language mission into whitelisted fields. The result is only a PROPOSAL: every field is range-checked here, anything else is dropped, and the deterministic keyword reading stays the default."""
        if not isinstance(p, dict) or set(p) - {"text"}: raise T.ToolError("body must be {text}")
        text = T._s(p.get("text"), "text", 400); an = self.analyzer()
        if an is None: return dict(source="keywords", live=False, notice="Live interpretation is off; the keyword reading is used.")
        prompt = ("Read this planning request for a conceptual Florida vertiport and reply with ONE JSON object only, keys: pads (integer 1-12 or null), charging_units (integer 1-24 or null), "
                  "charger_kw (number 50-1500 or null), kwh_per_charge (number 20-2000 or null), grid_mw (number 0.1-50 or null), arrival_interval_min (number 1-120 or null), "
                  "site (one of: suntrax, florida poly, lakeland, orlando, or null). Use null for anything the request does not state. No other text.\nRequest: " + json.dumps(text))
        r = an.guarded_text(prompt, client_ip, access_code, 220)
        if not r.get("ok"): return dict(source="keywords", live=False, reason=r.get("reason"), notice=str(r.get("message") or "Live interpretation is unavailable.") + " The keyword reading is used.")
        rng = dict(pads=(1, 12, True), charging_units=(1, 24, True), charger_kw=(50, 1500, False), kwh_per_charge=(20, 2000, False), grid_mw=(0.1, 50, False), arrival_interval_min=(1, 120, False))
        try:
            m = re.search(r"\{.*\}", r["text"], re.S); d = json.loads(m.group(0)) if m else {}
        except Exception: d = {}
        fields, rejected = {}, []
        for k, v in (d.items() if isinstance(d, dict) else []):
            if v is None: continue
            if k == "site":
                site = self.MISSION_SITES.get(str(v).strip().lower())
                if site: fields["site"] = dict(name=site[0], lat=site[1], lon=site[2])
                else: rejected.append(dict(field=k, reason="not a supported site"))
            elif k in rng:
                lo, hi, integer = rng[k]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or not (lo <= v <= hi) or (integer and float(v) != int(v)): rejected.append(dict(field=k, reason=f"outside {lo}-{hi} or not a number"))
                else: fields[k] = int(v) if integer else float(v)
            else: rejected.append(dict(field=str(k)[:30], reason="not an allowed field"))
        return dict(source="gemini", live=True, fields=fields, rejected=rejected, model=r.get("model"), cost_upper_bound_usd=r.get("cost_upper_bound_usd"), latency_s=r.get("latency_s"),
                    notice="Gemini proposed these fields; each was range-checked here. They fill only what the keyword reading left at its default. Nothing here is evidence or an approval.")
    def analyzer(self):
        """The shared live analyzer, or None. Constructed lazily and only when AEROCIVIC_LIVE=1; with it off the one-flow answer runs without any model."""
        if not hasattr(self, "_an"): self._an = LIVE.Analyzer(self.state) if _os.environ.get("AEROCIVIC_LIVE") == "1" else None
        return self._an
    def answer(self, p, client_ip="", access_code=""):
        an = self.analyzer(); self._tl.live = (client_ip, access_code)
        try: return AN.build(self, p, (lambda prompt: an.guarded_text(prompt, client_ip, access_code, 1200)) if an is not None else None)
        finally: self._tl.live = None
    def whatif(self, p):
        if not isinstance(p, dict) or set(p) - {"lat", "lon", "jurisdictions", "topics"}: raise T.ToolError("bad body")
        return W.run(self.ctx, p.get("lat"), p.get("lon"), p.get("jurisdictions"), p.get("topics"), allow_empty=True)
    def component(self, p):
        if not isinstance(p, dict) or set(p) - {"component", "jurisdiction", "assumptions"}: raise T.ToolError("body must have component, jurisdiction, assumptions")
        return I.evidence(self.ctx, T._s(p.get("component"), "component", 40), T._s(p.get("jurisdiction"), "jurisdiction", 60), p.get("assumptions"))
    def policy(self, jurisdiction, location, override, cached_facts=True):
        """The ONLY place a jurisdiction is chosen for a located project. Resolved by boundary data; a different choice needs an audited override; unresolved never defaults to another jurisdiction."""
        known = self.state.known_j
        if location is None:
            if jurisdiction not in known: raise T.ToolError("unknown jurisdiction")
            return jurisdiction, None
        res = self.geo.resolve(location["lat"], location["lon"], known)
        if override is not None:
            if not isinstance(override, dict) or set(override) - {"reason", "by"}: raise T.ToolError("override must be {reason, by?}")
            reason = T._s(override.get("reason"), "override reason", 200)
            if len(reason.strip()) < 8: raise T.ToolError("override reason must explain the choice (at least 8 characters)")
            override = dict(reason=reason.strip(), by=T._s(override.get("by", "(not given; unverified)"), "by", 60))
        applicable = res.get("doc_jurisdiction") or res.get("applicable_local")
        if jurisdiction is not None: jurisdiction = T._s(jurisdiction, "jurisdiction", 60)
        if res["status"] == "resolved":
            if jurisdiction is None or jurisdiction.lower() == (applicable or "").lower(): used, basis, ov = applicable, "resolved_by_boundary", None
            else:
                if override is None: raise T.ToolError(f"jurisdiction_mismatch: the point resolves to {applicable}, not {jurisdiction}. Use {applicable}, or provide an override reason; evidence from another jurisdiction is never substituted silently.")
                used, basis, ov = jurisdiction, "manual_override", dict(override, resolved_to=applicable)
        else:
            if jurisdiction is None: used, basis, ov = "Unresolved", "unresolved", None
            else:
                if override is None: raise T.ToolError("jurisdiction_unverified: no boundary data resolves this point, so a manual choice needs an override reason")
                used, basis, ov = jurisdiction, "manual_unverified", dict(override, resolved_to=None)
        facts = self.geo.facts.at(location["lat"], location["lon"], cached_only=cached_facts)
        return used, dict(resolution=res, basis=basis, override=ov, facts=facts)
    @staticmethod
    def _env(v):
        try: return GEO.Facts._env(v)
        except (ValueError, TypeError): raise T.ToolError("envelope_m must be [e_min, n_min, e_max, n_max] in metres, each within 1000 and min < max")
    def obstacles(self, p):
        """FAA-recorded obstacles (Digital Obstacle File, local file) around a point, with the record's own coordinates, heights, status and provenance. A record is not a survey; absence is not clearance."""
        from lab import dof as DOF
        if not isinstance(p, dict) or set(p) - {"lat", "lon", "radius_m", "limit"}: raise T.ToolError("body must be {lat, lon, radius_m?, limit?}")
        lat, lon = T._f(p.get("lat"), "lat", -90, 90), T._f(p.get("lon"), "lon", -180, 180); rad = T._f(p.get("radius_m", 3000), "radius_m", 100, 5000); lim = T._i(p.get("limit", 100), "limit", 1, 150)
        r = DOF.query(lat, lon, radius_m=rad, limit=5000)
        if r is None: return dict(status="not_loaded", message="No FAA Digital Obstacle File is loaded on this server, so no obstacles can be shown. Nothing here means anything about clearance.", records=[])
        keep = ("oas", "number", "type", "lat", "lon", "agl_ft", "amsl_ft", "status", "lighting", "horizontal_accuracy", "vertical_accuracy", "faa_study", "distance_m", "city", "quantity")
        recs = [{k: x.get(k) for k in keep} for x in r["hits"][:lim]]
        return dict(status="ok" if r["count"] else "none_at_point", count=r["count"], shown=len(recs), truncated=r["count"] > len(recs), radius_m=rad, center=dict(lat=lat, lon=lon), records=recs, vintage=r["vintage"], file_sha256=r["file_sha256"],
                    source="FAA Digital Obstacle File, read in place from the local file named in vintage", caveat="Known obstacles of aviation interest only. Verified (O) and unverified (U) records differ in reliability. Heights are the record's own above-ground and above-sea-level values. This is not a Part 77 evaluation, not an obstruction-clearance surface and not an approval.")
    def resolve(self, p):
        if not isinstance(p, dict) or set(p) - {"lat", "lon", "facts", "layers", "radius_m", "envelope_m"}: raise T.ToolError("body must be {lat, lon, facts?, layers?, radius_m?, envelope_m?}")
        lat, lon = T._f(p.get("lat"), "lat", -90, 90), T._f(p.get("lon"), "lon", -180, 180)
        out = dict(resolution=self.geo.resolve(lat, lon, self.state.known_j), layers=self.geo.facts.registry())
        env = self._env(p["envelope_m"]) if p.get("envelope_m") is not None else None; only = p.get("layers")
        if only is not None:
            ids = {l["id"] for l in out["layers"]}
            if not isinstance(only, list) or len(only) > 8 or not all(isinstance(x, str) and x in ids for x in only): raise T.ToolError("layers must be a list of at most 8 known layer ids")
        if p.get("facts"): out["facts"] = self.geo.facts.at(lat, lon, cached_only=False, only=only or None, radius_m=T._i(p.get("radius_m", 0), "radius_m", 0, 5000), env=env)
        return out
    def _energy(self, e):
        try: return EN.plan(e)
        except (ValueError, TypeError) as x: raise T.ToolError("energy: " + str(x))
    def energy(self, p):
        if not isinstance(p, dict) or set(p) - {"energy", "before"}: raise T.ToolError("body must be {energy, before?}")
        r = self._energy(p.get("energy")); out = dict(energy=r, markdown=EN.to_markdown(r), html=EN.to_html(r), provenance=WH.build(energy=r))
        if p.get("before") is not None:
            b = self._energy(p["before"]); out["compare"] = dict(EN.compare(b["peak"], r["peak"]), before_inputs=b["inputs"], after_inputs=r["inputs"], note="Change in estimated peak kW under stated assumptions; not a capacity or cost finding.")
        return out
    def brief(self, p):
        if not isinstance(p, dict) or set(p) - {"jurisdiction", "assumptions", "component", "location", "override", "energy", "questions"}: raise T.ToolError("body must have jurisdiction (or a location) and optionally assumptions, component, location, override")
        loc = None
        if p.get("location") is not None:
            l = p["location"]
            if not isinstance(l, dict) or set(l) - {"lat", "lon"}: raise T.ToolError("location must be {lat, lon}")
            loc = dict(lat=T._f(l.get("lat"), "lat", -90, 90), lon=T._f(l.get("lon"), "lon", -180, 180))
        comp = p.get("component")
        if comp is not None: comp = T._s(comp, "component", 40)
        used, geo = self.policy(p.get("jurisdiction"), loc, p.get("override"))
        b = SH.build(self.ctx, used, p.get("assumptions"), comp, loc, geo); md, ht = SH.to_markdown(b), SH.to_html(b); out = {}
        if p.get("energy") is not None:   # same deterministic result shown in the UI, appended and labelled; the brief's own hash is unchanged
            e = self._energy(p["energy"]); md += "\n\n" + EN.to_markdown(e) + "\n"; ht = ht.replace("</body>", EN.to_html(e) + "</body>", 1) if "</body>" in ht else ht + EN.to_html(e); out["energy"] = e
        if p.get("questions"):
            q = KB.planning_questions(); md += "\n\n" + KB.questions_markdown(q) + "\n"; ht = ht.replace("</body>", KB.questions_html(q) + "</body>", 1) if "</body>" in ht else ht + KB.questions_html(q); out["planning_questions"] = q
            pr = KB.comparable_projects(used); md += "\n\n" + KB.projects_markdown(pr) + "\n"; ht = ht.replace("</body>", KB.projects_html(pr) + "</body>", 1) if "</body>" in ht else ht + KB.projects_html(pr); out["comparable_projects"] = pr
        X = WH.excerpts_for(b, self.ctx); md += "\n\n" + WH.excerpts_markdown(X) + "\n"; ht = ht.replace("</body>", WH.excerpts_html(X) + "</body>", 1) if "</body>" in ht else ht + WH.excerpts_html(X); out["evidence_excerpts"] = X
        prov = WH.build(brief=b, energy=out.get("energy"), questions=out.get("planning_questions"), projects=out.get("comparable_projects"), assumptions=p.get("assumptions"), jurisdiction=used, geo_basis=(geo or {}).get("basis"))
        md += "\n\n" + WH.markdown(prov) + "\n"; ht = ht.replace("</body>", WH.html(prov) + "</body>", 1) if "</body>" in ht else ht + WH.html(prov); out["provenance"] = prov   # same records the UI shows under 'Where does this come from?'
        return dict(brief=b, markdown=md, html=ht, csv=SH.to_csv(b), geojson=SH.to_geojson(b, self.ctx), **out)
    def _scn(self, p):
        if not isinstance(p, dict): raise T.ToolError("body must be an object")
        loc = p.get("location")
        if loc is not None:
            if not isinstance(loc, dict) or set(loc) - {"lat", "lon"}: raise T.ToolError("location must be {lat, lon}")
            loc = dict(lat=T._f(loc.get("lat"), "lat", -90, 90), lon=T._f(loc.get("lon"), "lon", -180, 180))
        comp = p.get("component"); comp = T._s(comp, "component", 40) if comp is not None else None
        j = p.get("jurisdiction"); j = T._s(j, "jurisdiction", 60) if j is not None else None
        if j is None and loc is None: raise T.ToolError("jurisdiction or location is required")
        return dict(jurisdiction=j, assumptions=p.get("assumptions"), component=comp, location=loc, override=p.get("override"))
    def build_scn(self, sc):
        used, geo = self.policy(sc.get("jurisdiction"), sc.get("location"), sc.get("override")); return SH.build(self.ctx, used, sc.get("assumptions"), sc.get("component"), sc.get("location"), geo)
    def coordination(self, p):
        sc = self._scn({k: p.get(k) for k in ("jurisdiction", "assumptions", "component", "location", "override")}); used, geo = self.policy(sc["jurisdiction"], sc["location"], sc["override"])
        b = SH.build(self.ctx, used, sc["assumptions"], sc["component"], sc["location"], geo)
        out = dict(graph=CO.graph(b), conflicts=CO.conflicts(b), actions=CO.register(b), brief_sha256=b["sha256"], jurisdiction_used=used, jurisdiction_basis=(geo or {}).get("basis", "chosen_without_location"))
        if p.get("before") is not None: out["impact"] = CO.impact(self.ctx, used, p["before"], sc["assumptions"], p.get("component_before"), sc["component"], p.get("jurisdiction_before"), geo)
        out["planning_summary"] = PL.summary(PL.packet(self.ctx, used, sc["assumptions"], sc["component"], sc["location"], geo, brief=b, with_findings=False))
        return out
    FACT_KEYS = {"flood_zone": ("s", 12), "wetlands_count": ("i", 500), "airspace_class": ("s", 3), "airspace_name": ("s", 60), "airspace_summary": ("s", 600), "aadt": ("i", 10**7), "aadt_year": ("s", 6), "road": ("s", 80), "elevation_m": ("f", 5000)}
    def _facts(self, f):
        if f is None: return None
        if not isinstance(f, dict) or set(f) - set(self.FACT_KEYS): raise T.ToolError("facts: unknown keys")
        out = {}
        for k, v in f.items():
            if v is None: continue
            t, m = self.FACT_KEYS[k]
            if t == "s": out[k] = T._s(str(v), k, m)
            elif t == "i": out[k] = T._i(v, k, 0, m)
            else: out[k] = round(T._f(v, k, -500, m), 1)
        return out
    def planning(self, p):
        if not isinstance(p, dict) or set(p) - {"jurisdiction", "assumptions", "component", "location", "override", "before", "facts", "energy"}: raise T.ToolError("bad body")
        sc = self._scn({k: p.get(k) for k in ("jurisdiction", "assumptions", "component", "location", "override")}); used, geo = self.policy(sc["jurisdiction"], sc["location"], sc["override"])
        facts = self._facts(p.get("facts")); en = self._energy(p["energy"]) if p.get("energy") is not None else None
        cq = PL.consequences(p["before"], sc["assumptions"], p.get("jurisdiction_before"), used) if p.get("before") is not None else None
        touched = {i["id"] for v in (cq or {}).get("touched", {}).values() for i in v}
        pk = PL.packet(self.ctx, used, sc["assumptions"], sc["component"], sc["location"], geo, facts=facts, energy=en, touched=touched); out = dict(packet=pk, markdown=PL.to_markdown(pk), jurisdiction_used=used, jurisdiction_basis=(geo or {}).get("basis", "chosen_without_location"))
        if cq is not None: out["consequences"] = cq
        return out
    def component_intel(self, p):
        if not isinstance(p, dict) or set(p) - {"component", "jurisdiction", "assumptions", "location", "override", "before"}: raise T.ToolError("bad body")
        sc = self._scn({k: p.get(k) for k in ("jurisdiction", "assumptions", "location", "override")}); comp = T._s(p.get("component"), "component", 40)
        sc["component"] = comp; used, geo = self.policy(sc["jurisdiction"], sc["location"], sc["override"])
        b = SH.build(self.ctx, used, sc["assumptions"], comp, sc["location"], geo); out = CO.component_intel(b, comp)
        if p.get("before") is not None: out["impact"] = CO.impact(self.ctx, used, p["before"], sc["assumptions"], comp, comp, None, geo)
        return out
    def impact(self, p):
        if not isinstance(p, dict) or set(p) - {"jurisdiction", "location", "override", "before", "after", "jurisdiction_before", "energy_before", "energy_after"}: raise T.ToolError("bad body")
        base = self._scn({k: p.get(k) for k in ("jurisdiction", "location", "override")}); used, geo = self.policy(base["jurisdiction"], base["location"], base["override"])
        b0 = SH.build(self.ctx, used, p.get("before"), None, base["location"], geo); b1 = SH.build(self.ctx, used, p.get("after"), None, base["location"], geo)
        r = DI.run(self.ctx, b0, b1, p.get("before"), p.get("after"), p.get("jurisdiction_before"), base["location"], geo=geo); md, ht, out = DI.to_markdown(r), DI.to_html(r), {}
        if p.get("energy_after") is not None:
            ea = self._energy(p["energy_after"]); out["energy"] = dict(after=ea); md += "\n\n" + EN.to_markdown(ea) + "\n"
            if p.get("energy_before") is not None:
                eb = self._energy(p["energy_before"]); c = EN.compare(eb["peak"], ea["peak"]); out["energy"].update(before=eb, compare=c)
                md += f"\n**Estimated peak change:** {c['before_kw']:,.0f} kW to {c['after_kw']:,.0f} kW ({c['delta_kw']:+,.0f} kW" + ("" if c["percent"] is None else f", {c['percent']:+.0f}%") + "). Estimate under stated assumptions, not verified capacity.\n"
            ht = ht.replace("</body>", EN.to_html(ea) + "</body>", 1) if "</body>" in ht else ht + EN.to_html(ea)
        return dict(impact=r, markdown=md, html=ht, csv=DI.to_csv(r), geojson=SH.to_geojson(b1, self.ctx), **out)
    def intel(self, p):
        if not isinstance(p, dict) or set(p) - {"jurisdiction", "location", "override", "before", "after", "jurisdiction_before"}: raise T.ToolError("bad body")
        base = self._scn({k: p.get(k) for k in ("jurisdiction", "location", "override")}); used, geo = self.policy(base["jurisdiction"], base["location"], base["override"])
        b0 = SH.build(self.ctx, used, p.get("before"), None, base["location"], geo); b1 = SH.build(self.ctx, used, p.get("after"), None, base["location"], geo)
        r = DI.run(self.ctx, b0, b1, p.get("before"), p.get("after"), p.get("jurisdiction_before"), base["location"], geo=geo); aff = [f["issue_id"] for f in r["findings"]]
        ev = INTEL.evidence_rows(self.ctx, b1)
        return dict(graph=INTEL.graph(self.ctx, b1, geo, aff), compare=dict(INTEL.compare(b0, b1, r), before=I.assumptions(p.get("before")), after=I.assumptions(p.get("after"))), evidence=ev, dashboard=INTEL.dashboard(b1, ev, geo),
                    reinvestigation=r.get("reinvestigation"), jurisdiction=used, limits="Recorded-item views only; no scores, impacts or findings are generated.")
    def regulatory(self, p):
        if not isinstance(p, dict) or set(p) - {"jurisdiction", "location", "override", "assumptions"}: raise T.ToolError("bad body")
        base = self._scn({k: p.get(k) for k in ("jurisdiction", "location", "override")}); used, geo = self.policy(base["jurisdiction"], base["location"], base["override"])
        b = SH.build(self.ctx, used, p.get("assumptions"), None, base["location"], geo); r = DI.regulatory_change(self.ctx, b, used, geo)
        return dict(regulatory=r, markdown=DI.reg_markdown(r))
    def store(self, owner=None):
        """Investigation store. LAB_STORE=gcs:bucket/prefix -> Cloud Storage. With LAB_PUBLIC=1 every visitor gets a private namespace (random HttpOnly cookie), so judges never see each other's data."""
        if not hasattr(self, "_base"): self._base = SG.make_store(CO, INV_DIR)
        if _os.environ.get("LAB_PUBLIC") != "1": return self._base
        if not owner: raise T.ToolError("no visitor namespace (cookies required)")
        return CO.Store(backend=CO.Scoped(self._base.backend, owner, int(_os.environ.get("LAB_MAX_INV_PER_VISITOR", "20"))))
    def inv_save(self, p, owner=None):
        sc = self._scn(p); b = self.build_scn(sc); sc = dict(sc, resolved_jurisdiction=b["jurisdiction"], jurisdiction_basis=(b.get("geography") or {}).get("jurisdiction_basis"))
        ue = p.get("ui_energy")
        if ue is not None:
            if not isinstance(ue, dict) or len(ue) > 20 or any((not isinstance(k, str)) or len(k) > 30 or not isinstance(v, (int, float, bool)) for k, v in ue.items()): raise T.ToolError("ui_energy must be a small object of numbers and booleans")
            sc = dict(sc, ui_energy=dict(ue))
        us = p.get("ui_stress")
        if us is not None:   # the Investigate form's own inputs, so a reopened project is the project that was saved
            ok = {"grid_mw", "arrival_interval_min", "max_delay_min", "policy", "demand_mix"}
            if not isinstance(us, dict) or set(us) - ok or any((k in ("policy", "demand_mix") and not (isinstance(v, str) and re.fullmatch(r"[a-z_]{1,30}", v))) or (k not in ("policy", "demand_mix") and not (v == "" or (isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e9))) for k, v in us.items()): raise T.ToolError("ui_stress must hold only grid_mw, arrival_interval_min, max_delay_min (numbers or blank) and policy (a name)")
            sc = dict(sc, ui_stress=dict(us))
        st = self.store(owner); d = st.save(p.get("name"), sc, b["sha256"], CO.register(b))
        if sc.get("override"): d = st.note(d["id"], "jurisdiction_override", dict(b["geography"]["override"] or {}, jurisdiction_used=b["jurisdiction"]))
        return d
    def inv_op(self, op, p, owner=None):
        st = self.store(owner)
        if op == "list": return dict(investigations=st.list())
        if op == "open": d = st.load(p.get("id")); return dict(investigation=d, audit_verified=st.verify(p.get("id")))
        if op == "review": st.review(p.get("id"), p.get("action_id"), p.get("status"), p.get("review"), p.get("note", ""), p.get("reviewer", "")); return dict(investigation=st.load(p.get("id")), audit_verified=st.verify(p.get("id")))
        if op == "compare": return CO.compare(self.ctx, st.load(p.get("a")), st.load(p.get("b")), self.build_scn)
        raise T.ToolError("unknown operation")
    def page(self, doc, page, q=None):
        """Public page view: a short window of the page (centred on the cited passage when q is given), the official source link and the rights status. Full text never leaves here (see lab/rights.py)."""
        T.run_tool(self.ctx, "read_page", dict(doc_id=doc, page=page)); txt, trunc = RT.window(self.state.page[(doc, page)], q, doc_id=doc); i = RT.info(doc) or {}
        return dict(doc_id=doc, page=page, text=txt, truncated=trunc, excerpt_limit_chars=RT.cap(doc), rights_status=i.get("status", "unknown: excerpts only"), official_source=i.get("source_url") or None, publisher=i.get("publisher"), version=i.get("version"),
                    note="Short excerpt under the project's publisher-rights policy. Open the official source for the full text.")
    def stress(self, body):
        """Bounded stress test (Evolution Engine). Simulation only: no model, no network, no spend. Limits: payload validated by the adapter, <= STRESS_MAX_RUNS simulation runs and
        STRESS_MAX_SECONDS wall clock per request, at most STRESS_CONCURRENCY at once (others get 429), results cached by input digest. AEROCIVIC_STRESS=0 switches it off."""
        from experimental.lab.evo import adapter as AD, loop as EL, view as EV, robustness as RB
        from lab import decision_bridge as DB
        if _os.environ.get("AEROCIVIC_STRESS") == "0": raise T.ToolError("stress testing is switched off")
        try: spec, interp = AD.build_spec(body)
        except AD.InputError as e:
            if not e.missing: raise T.ToolError(str(e))
            return dict(status="needs_input", missing=list(e.missing), error=str(e))
        key = spec.digest() + "|" + EL.engine_digest()[:16] + "|" + EV.VERSION_TAG + "|" + DB.DECISION_TAG   # engine or view change => different identity => no stale cache hit
        with _STRESS_LOCK:
            hit = _STRESS_CACHE.get(key)
            if hit is not None: return dict(hit, cached=True)
            flight = _STRESS_FLIGHT.get(key); leader = flight is None
            if leader: flight = _STRESS_FLIGHT[key] = _th.Event()
        if not leader:   # identical request already running: wait for it instead of computing twice (single flight)
            flight.wait(float(_os.environ.get("STRESS_MAX_SECONDS", "15")) + 5)
            hit = _STRESS_CACHE.get(key)
            if hit is not None: return dict(hit, cached=True)
            raise Busy("the identical investigation did not finish; try again")
        try:
            if not _STRESS_SEM.acquire(blocking=False): raise Busy("the investigation limit for this server is reached; try again in a few seconds")
            try:
                bud = EL.Budget(max_runs=int(_os.environ.get("STRESS_MAX_RUNS", "12000")), max_seconds=float(_os.environ.get("STRESS_MAX_SECONDS", "15")))
                try: rep = EL.run_loop(spec, ledger={}, budget=bud); rob = RB.run(spec, rep, bud)   # robustness: training conditions only; stops itself at the limit without losing the result
                except EL.BudgetExceeded as e: raise T.ToolError(f"investigation stopped by its limit ({e}); no result is reported because the validation did not finish. Reduce the number of aircraft or conditions")
            finally: _STRESS_SEM.release()
            res = dict(status="ok", cached=False, summary=EV.summarize(rep, interp), progress=list(rep.events)); dv = DB.decision_view(spec, rep, rob); res["summary"]["decision"] = dv; res["summary"]["passport_items"] = EV.passport_items(res["summary"])
            try:
                from lab import counterfactual as CF; res["summary"]["capacity"] = CF.throughput_bounds(interp, search_bounds=spec.bounds)   # closed-form bottleneck explanation (P2, bug e1/e2)
            except (KeyError, TypeError, ZeroDivisionError): pass   # decision claims are added when the Passport is built (answer.passport), not stored twice
            with _STRESS_LOCK:
                while len(_STRESS_CACHE) >= 64: _STRESS_CACHE.pop(next(iter(_STRESS_CACHE)))
                _STRESS_CACHE[key] = res
            return res
        finally:
            with _STRESS_LOCK: _STRESS_FLIGHT.pop(key, None)
            flight.set()
    def whatif_ops(self, body):
        """Operational what-if: your design against one change on identical training conditions and seeds. Never applies the change, never uses held-out conditions. Shares the stress switch and limits."""
        from experimental.lab.evo import adapter as AD, loop as EL, whatif_ops as WO
        if _os.environ.get("AEROCIVIC_STRESS") == "0": raise T.ToolError("stress testing is switched off")
        if not _STRESS_SEM.acquire(blocking=False): raise Busy("the investigation limit for this server is reached; try again in a few seconds")
        try:
            try: return WO.run(body, EL.Budget(max_runs=int(_os.environ.get("STRESS_MAX_RUNS", "12000")), max_seconds=float(_os.environ.get("STRESS_MAX_SECONDS", "15"))))
            except AD.InputError as e: raise T.ToolError(str(e))
            except EL.BudgetExceeded as e: raise T.ToolError(f"what-if stopped by its limit ({e})")
        finally: _STRESS_SEM.release()
    def counterfactual(self, question, assumptions, energy=None, stress=None):
        """Baseline versus proposed equipment named in the question (lab/counterfactual.py): energy arithmetic for both, and a paired simulation on training conditions when inputs are complete.
        Shares the stress switch, limits and concurrency. Never applies the change."""
        from lab import counterfactual as CF
        from experimental.lab.evo import loop as EL
        if CF.parse(question, assumptions) is None: return None
        if _os.environ.get("AEROCIVIC_STRESS") == "0": return CF.build(question, assumptions, energy, stress, budget=None)
        if not _STRESS_SEM.acquire(blocking=False): raise Busy("the investigation limit for this server is reached; try again in a few seconds")
        try:
            try: return CF.build(question, assumptions, energy, stress, budget=EL.Budget(max_runs=int(_os.environ.get("STRESS_MAX_RUNS", "12000")), max_seconds=float(_os.environ.get("STRESS_MAX_SECONDS", "15"))))
            except EL.BudgetExceeded as e: return dict(kind="counterfactual", status="interrupted", message=f"stopped by its limit ({e}); no partial numbers are reported")
        finally: _STRESS_SEM.release()
    def mobility(self, body):
        """Ground-first mobility comparison (generalized cost, budget eligibility, crossover, lifecycle, break-even). Pure calculation on entered or labelled synthetic journeys."""
        from lab import decision_bridge as DB
        try: return DB.mobility(body)
        except (ValueError, TypeError) as e: raise T.ToolError(str(e))
    def journey_reversal(self, body):
        """Ground versus air journey comparison from user-entered journeys (every value is a user assumption). Pure calculation."""
        from lab import decision_bridge as DB
        if not isinstance(body, dict) or set(body) - {"ground", "air", "value_of_time"}: raise T.ToolError("body must be {ground, air, value_of_time}")
        try: return DB.journey_reversal(ground=body.get("ground"), air=body.get("air"), value_of_time=body.get("value_of_time"))
        except (ValueError, TypeError) as e: raise T.ToolError(str(e))
    def playback(self, body):
        """Replay ONE simulated run step by step (simulation only: no model, no network, no spend). One engine run, so far cheaper than a stress test; shares the stress switch."""
        from experimental.lab.evo import adapter as AD, playback as PB
        if _os.environ.get("AEROCIVIC_STRESS") == "0": raise T.ToolError("simulation is switched off")
        try: return PB.replay(body)
        except AD.InputError as e: raise T.ToolError(str(e))
    @property
    def egress(self):
        if not hasattr(self, "_eg"): self._eg = RT.Egress(self.state.page)
        return self._eg

def handler(lab, hosts):
    class H(BaseHTTPRequestHandler):
        server_version = "AeroCivicLab"; protocol_version = "HTTP/1.1"; timeout = 30
        def log_message(self, *a): pass
        def _throttled(self, kind="geo", env="LAB_GEO_PER_MIN", default=60):
            """Public mode: per-client, per-kind request limit per minute (default 60 for publisher-backed GIS requests; the stress simulation has its own tighter LAB_STRESS_PER_MIN).
            The client is the LAST X-Forwarded-For entry (the one the Google front end appended); earlier entries are client-supplied and ignored, so a header cannot dodge the limit.
            State is per process: the deploy script keeps one instance for exactly that reason (see docs/RELEASE_RUNBOOK.md)."""
            if _os.environ.get("LAB_PUBLIC") != "1": return False
            xff = [x.strip() for x in (self.headers.get("X-Forwarded-For") or "").split(",") if x.strip()]
            ip = xff[-1] if xff else self.client_address[0]; now = time.time(); q = _HITS.setdefault((kind, ip), [])
            q[:] = [t for t in q if now - t < 60]
            if len(_HITS) > 5000: _HITS.clear()
            if len(q) >= int(_os.environ.get(env, str(default))): return True
            q.append(now); return False
        def _owner(self):
            """Visitor namespace id from the lab_owner cookie (public mode only). A new random cookie is issued if absent; only its SHA-256 is used as the key."""
            if _os.environ.get("LAB_PUBLIC") != "1": return None
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "lab_owner" and 16 <= len(v) <= 64 and v.replace("-", "").replace("_", "").isalnum(): return _hl.sha256(v.encode()).hexdigest()[:20]
            tok = _sec.token_urlsafe(24); self._newcookie = tok; return _hl.sha256(tok.encode()).hexdigest()[:20]
        def _send(self, code, body, ctype="application/json; charset=utf-8", cache="no-store", etag=None):
            if isinstance(body, (dict, list)): body = json.dumps(lab.egress.clip(body)).encode()
            elif isinstance(body, str): body = body.encode()
            enc = None
            if etag and self.headers.get("If-None-Match") == etag: code, body = 304, b""
            elif len(body) > 1024 and COMPRESSIBLE(ctype) and "gzip" in (self.headers.get("Accept-Encoding") or ""):
                body = (GZ.get(etag) if etag else None) or gzip.compress(body, 3); enc = "gzip"
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.send_header("Content-Security-Policy", CSP)
            if getattr(self, "_newcookie", None): self.send_header("Set-Cookie", f"lab_owner={self._newcookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000" + ("; Secure" if (self.headers.get("X-Forwarded-Proto") == "https") else ""))
            if _os.environ.get("LAB_LOG") == "json": print(json.dumps(dict(ts=round(time.time(), 3), method=self.command, path=urlparse(self.path).path[:120], status=code, bytes=len(body))), flush=True)
            self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer"); self.send_header("Cache-Control", cache); self.send_header("Vary", "Accept-Encoding")
            if enc: self.send_header("Content-Encoding", enc)
            if etag: self.send_header("ETag", etag)
            self.end_headers()
            if self.command != "HEAD": self.wfile.write(body)
        def _file(self, fp, ctype, cache):
            """Static/data file: ETag from mtime+size, gzip memoised per version, cache policy by kind."""
            st = fp.stat(); etag = '"%x-%x"' % (st.st_mtime_ns, st.st_size)
            if etag not in GZ and st.st_size > 1024 and COMPRESSIBLE(ctype): GZ[etag] = gzip.compress(fp.read_bytes(), 6)
            return self._send(200, b"" if self.headers.get("If-None-Match") == etag else fp.read_bytes(), ctype, cache, etag)
        def _host_ok(self):
            h = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
            return h in hosts or any(x.startswith(".") and (h.endswith(x) or h == x[1:]) for x in hosts)
        def do_GET(self):
            if urlparse(self.path).path == "/healthz": return self._send(200, dict(ok=True, build=lab.build(), store=(_os.environ.get("LAB_STORE") or "local").split(":")[0], public=_os.environ.get("LAB_PUBLIC") == "1"))
            if not self._host_ok(): return self._send(403, dict(error="host not allowed"))
            u = urlparse(self.path); path = u.path
            try:
                if path == "/api/lab/status": return self._send(200, lab.status())
                if path in ("/api/lab/basemap", "/api/lab/overlay", "/api/lab/legend") and self._throttled(): return self._send(429, dict(error="rate limit: try again in a minute"))
                if path == "/api/lab/basemap":
                    k = (parse_qs(u.query).get("kind") or [""])[0]; f = lab.geo.boundaries.root / f"fl_{k}.geojson" if k in ("counties", "places") else None
                    return self._file(f, "application/geo+json", "public, max-age=3600") if f and f.exists() else self._send(404, dict(error="boundary file not loaded; run scripts/fetch_geo.py"))
                if path in ("/api/lab/overlay", "/api/lab/legend"):
                    q = {k: v[0] for k, v in parse_qs(u.query).items()}
                    try:
                        if path.endswith("legend"): return self._send(200, lab.geo.facts.legend(q.get("layer", "")))
                        r = lab.geo.facts.overlay(q.get("layer", ""), [float(x) for x in q.get("bbox", "").split(",")], int(q.get("w", 512)), int(q.get("h", 512)))
                    except ValueError: return self._send(400, dict(error="bad parameters"))
                    return self._send(200, r["png"], "image/png", cache="public, max-age=3600") if r["status"] == "ok" else self._send(404 if r["status"] in ("not_loaded", "not_supported") else 502 if r["status"] == "unavailable" else 400, dict(status=r["status"], message=r.get("message"), reason=r.get("reason")))
                if path == "/api/lab/sources": return self._send(200, dict(retrieved_on=SH.RETRIEVED, sources=[SH._src_view(i) for i in SH.SRC], tiers="identified = located, not ingested"), cache="no-cache")
                if path == "/api/lab/page":
                    q = parse_qs(u.query); return self._send(200, lab.page((q.get("doc") or [""])[0], int((q.get("page") or ["0"])[0]), (q.get("q") or [None])[0]))
                if path.startswith("/tiles/naip/"):
                    try: z, y, x = (int(v) for v in path[12:].split("/"))
                    except ValueError: return self._send(404, dict(error="not found"))
                    r = lab.tiles.get(z, x, y)
                    return self._send(200, r[1], r[0], cache="public, max-age=86400") if r else self._send(404, dict(error="no tile (offline fallback imagery is used)"))
                if path.startswith("/data/"):
                    n = path[6:]; f = DATA_OK.get(n)
                    if not f: return self._send(404, dict(error="not found"))
                    fp = HERE / "data" / f; return self._file(fp, MIME.get(fp.suffix, "application/json"), "no-cache") if fp.exists() else self._send(404, dict(error="not built: run experimental/scripts/build_all.py"))
                rel = "index.html" if path in ("/", "") else path.lstrip("/"); fp = (HERE / "web" / rel).resolve()
                if HERE / "web" not in fp.parents or not fp.is_file(): return self._send(404, dict(error="not found"))
                return self._file(fp, MIME.get(fp.suffix.lower(), "application/octet-stream"), "public, max-age=86400" if rel.startswith(("vendor/", "assets/")) else "no-cache")
            except (T.ToolError, ValueError) as e: return self._send(400, dict(error=str(e)))
            except Exception: return self._send(500, dict(error="internal error"))
        def do_POST(self):
            if not self._host_ok(): return self._send(403, dict(error="host not allowed"))
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json": return self._send(415, dict(error="Content-Type must be application/json"))
            try: n = int(self.headers.get("Content-Length") or 0)
            except ValueError: n = -1
            if not (1 <= n <= MAX_BODY): return self._send(413, dict(error=f"body must be 1..{MAX_BODY} bytes"))
            try:
                body = json.loads(self.rfile.read(n)); path = urlparse(self.path).path
                if path == "/api/lab/answer":
                    if self._throttled(): return self._send(429, dict(error="rate limit: try again in a minute"))
                    an = lab.analyzer(); xff = [x.strip() for x in (self.headers.get("X-Forwarded-For") or "").split(",") if x.strip()]
                    ip = xff[-1] if (an is not None and an.cfg.trust_xff and xff) else self.client_address[0]
                    return self._send(200, lab.answer(body, ip, self.headers.get("X-AeroCivic-Code") or ""))
                if path == "/api/lab/interpret":
                    if self._throttled("interpret", "LAB_INTERPRET_PER_MIN", 6): return self._send(429, dict(error="rate limit: try again in a minute"))
                    an = lab.analyzer(); xff = [x.strip() for x in (self.headers.get("X-Forwarded-For") or "").split(",") if x.strip()]
                    ip = xff[-1] if (an is not None and an.cfg.trust_xff and xff) else self.client_address[0]
                    return self._send(200, lab.interpret_mission(body, ip, self.headers.get("X-AeroCivic-Code") or ""))
                if path == "/api/lab/stress":
                    if self._throttled("stress", "LAB_STRESS_PER_MIN", 6): return self._send(429, dict(error="rate limit: try again in a minute"))
                    return self._send(200, lab.stress(body))
                if path == "/api/lab/whatif_ops":
                    if self._throttled("stress", "LAB_STRESS_PER_MIN", 6): return self._send(429, dict(error="rate limit: try again in a minute"))
                    return self._send(200, lab.whatif_ops(body))
                if path == "/api/lab/journey_reversal": return self._send(200, lab.journey_reversal(body))
                if path == "/api/lab/mobility": return self._send(200, lab.mobility(body))
                if path == "/api/lab/playback":
                    if self._throttled("playback", "LAB_PLAYBACK_PER_MIN", 30): return self._send(429, dict(error="rate limit: try again in a minute"))
                    return self._send(200, lab.playback(body))
                if path == "/api/lab/investigate": return self._send(200, lab.investigate(body))
                if path == "/api/lab/whatif": return self._send(200, lab.whatif(body))
                if path == "/api/lab/component": return self._send(200, lab.component(body))
                if path == "/api/lab/nasa_coverage": return self._send(200, KB.nasa_coverage([i["id"] for i in SH.ISSUES]))
                if path == "/api/lab/energy": return self._send(200, lab.energy(body))
                if path == "/api/lab/brief": return self._send(200, lab.brief(body))
                if path == "/api/lab/component_intel": return self._send(200, lab.component_intel(body))
                if path == "/api/lab/regulatory_change": return self._send(200, lab.regulatory(body))
                if path == "/api/lab/intel": return self._send(200, lab.intel(body))
                if path == "/api/lab/impact": return self._send(200, lab.impact(body))
                if path == "/api/lab/resolve" and body.get("facts") and self._throttled(): return self._send(429, dict(error="rate limit: try again in a minute"))
                if path == "/api/lab/resolve": return self._send(200, lab.resolve(body))
                if path == "/api/lab/obstacles":
                    if self._throttled(): return self._send(429, dict(error="rate limit: try again in a minute"))
                    return self._send(200, lab.obstacles(body))
                if path == "/api/lab/coordination": return self._send(200, lab.coordination(body))
                if path == "/api/lab/planning": return self._send(200, lab.planning(body))
                if path == "/api/lab/investigations/save": return self._send(200, lab.inv_save(body, self._owner()))
                if path.startswith("/api/lab/investigations/"): return self._send(200, lab.inv_op(path.rsplit("/", 1)[1], body, self._owner()))
                return self._send(404, dict(error="not found"))
            except Busy as e: return self._send(429, dict(error=str(e)))
            except (T.ToolError, ValueError) as e: return self._send(400, dict(error=str(e)))
            except Exception: return self._send(500, dict(error="internal error"))
    return H

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8091); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--cloud", action="store_true", help="Cloud Run mode: bind 0.0.0.0 on $PORT, allow LAB_ALLOWED_HOSTS, per-visitor investigation namespaces, JSON logs"); ap.add_argument("--allow-network-bind", action="store_true"); ap.add_argument("--require-langgraph", action="store_true", help="exit with a clear message unless the real LangGraph is importable in this Python"); ap.add_argument("--geo-live", action="store_true", help="allow per-point queries of public GIS services (FEMA, USFWS, FAA, Census); results are cached in experimental/cache/geo"); ap.add_argument("--naip", action="store_true", help="allow this server to fetch USGS imagery tiles (public domain) and cache them in experimental/cache/naip; default: serve cached tiles only"); a = ap.parse_args(argv)
    hosts = {"127.0.0.1", "localhost"}
    if a.cloud or _os.environ.get("PORT"):
        a.host = "0.0.0.0"; a.allow_network_bind = True; a.port = int(_os.environ.get("PORT", a.port)); hosts |= {x.strip().lower() for x in _os.environ.get("LAB_ALLOWED_HOSTS", ".run.app").split(",") if x.strip()}; _os.environ.setdefault("LAB_PUBLIC", "1"); _os.environ.setdefault("LAB_LOG", "json")
    if a.host not in ("127.0.0.1", "localhost") and not a.allow_network_bind: sys.exit("refusing non-loopback bind without --allow-network-bind")
    if a.require_langgraph and E.ENGINE != "langgraph": sys.exit(f"LangGraph is not importable in {sys.executable}. Start with your project venv: .venv/bin/python -m experimental.lab_server --require-langgraph")
    lab = Lab(naip_live=a.naip, geo_live=a.geo_live); srv = ThreadingHTTPServer((a.host, a.port), handler(lab, hosts)); print(f"AeroCivic Lab (experimental, offline) on http://{a.host}:{a.port}/  engine={E.ENGINE}"); srv.serve_forever()
if __name__ == "__main__": main()
