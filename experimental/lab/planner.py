"""Planners choose the next tool. The model-driven one (LLMPlanner) gets a bounded prompt and must answer one JSON object; anything else is rejected.
MockPlanner replays a fixed script for offline tests. No planner here makes a network call; LLMPlanner takes an injected `llm(prompt)->(text, cost_usd)`."""
import hashlib, json, re
from .tools import TOOLS

PLANNER_VERSION = "P-lab-0.1"
def _ctx_line(c):
    if not c: return ""
    return ("Planning context (CONCEPTUAL, not a real or proposed site; treat as a thinking aid only): "
            + json.dumps({k: c[k] for k in ("location", "component", "assumptions") if k in c}, ensure_ascii=False)[:700] + "\n")
def prompt_for(view):
    tools = "\n".join(f"- {n}({t['args']}): {t['doc']}" for n, t in TOOLS.items())
    obs = json.dumps(view["observations"][-4:], ensure_ascii=False)[:3500]
    return (f"You choose ONE next tool for a planning-evidence investigator. You never decide whether any site, use or project is allowed, suitable, safe or compliant.\n"
            f"Question: {view['question']}\nJurisdiction: {view['jurisdiction']}\nStep {view['step']} of {view['max_steps']}.\n"
            f"{_ctx_line(view.get('context'))}"
            f"Known gaps so far: {json.dumps(view['gaps'])[:600]}\nRecent observations (JSON): {obs}\n"
            f"Tools:\n{tools}\n"
            "Rules: search before reading; if a search finds nothing, try topic_terms and search again with different words; check_coverage to see whether documents exist; "
            "call finish when you have pages to cite or when evidence is missing.\n"
            'Reply with exactly one JSON object: {"tool": "<name>", "args": {...}, "rationale": "<one sentence>"}')

def prompt_hash(): return hashlib.sha256(prompt_for(dict(question="", jurisdiction="", step=0, max_steps=0, gaps=[], observations=[])).encode()).hexdigest()[:12]

class PlannerError(ValueError): pass
def parse_decision(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m: raise PlannerError("no JSON object in planner output")
    try: d = json.loads(m.group(0))
    except Exception as e: raise PlannerError(f"invalid JSON: {e}")
    if not isinstance(d, dict) or set(d) - {"tool", "args", "rationale"}: raise PlannerError("unexpected keys")
    if d.get("tool") not in TOOLS: raise PlannerError("tool not in allow-list")
    if not isinstance(d.get("args", {}), dict): raise PlannerError("args must be an object")
    if not isinstance(d.get("rationale", ""), str): raise PlannerError("rationale must be text")
    return dict(tool=d["tool"], args=d.get("args", {}), rationale=d.get("rationale", "")[:240])

def classify_error(e):
    """Provider failure vs guard refusal vs bad planner output. Existing PlannerError messages are unchanged."""
    c = getattr(e, "error_class", None)
    if c: return c
    return "invalid_planner_output" if isinstance(e, PlannerError) else "planner_exception"

class LLMPlanner:
    is_llm = True
    def __init__(self, llm): self.llm = llm; self.last_cost = 0.0; self.last_prompt_sha = None; self.last_info = {}; self.last_error_class = None
    def _info(self): g = getattr(self.llm, "__self__", None); return dict(getattr(g, "last", None) or {})
    def __call__(self, view):
        p = prompt_for(view); self.last_prompt_sha = hashlib.sha256(p.encode()).hexdigest()[:16]
        self.last_cost = 0.0; self.last_info = {}; self.last_error_class = None   # per-call state: never carry a previous call's cost into this event
        try: text, cost = self.llm(p)
        except Exception as e:
            self.last_info = self._info(); self.last_cost = float(self.last_info.get("cost_usd", 0.0) or 0.0); self.last_error_class = classify_error(e); raise
        self.last_cost = float(cost or 0.0); self.last_info = self._info()
        try: return parse_decision(text)
        except Exception as e: self.last_error_class = classify_error(e); raise

class HybridPlanner:
    """Gemini chooses each next tool (through the guarded analyzer: ledger, caps, kill switch). If a call is refused, fails or returns an invalid choice, THIS run continues on the deterministic
    HeuristicPlanner and says so (degraded). Tools, validation and calculations are identical either way; the model never computes a number."""
    def __init__(self, llm, fallback=None):
        self.llm_planner = LLMPlanner(llm); self.fallback = fallback or HeuristicPlanner()
        self.is_llm = True; self.degraded = None; self.last_cost = 0.0; self.last_prompt_sha = None; self.last_info = {}; self.last_error_class = None; self.llm_steps = 0; self.total_cost = 0.0
    def __call__(self, view):
        if self.degraded is None:
            try:
                d = self.llm_planner(view); self.last_cost = self.llm_planner.last_cost; self.total_cost += self.last_cost; self.last_prompt_sha = self.llm_planner.last_prompt_sha; self.last_info = self.llm_planner.last_info; self.llm_steps += 1
                self.last_error_class = None; self.is_llm = True; return d
            except Exception as e:
                self.degraded = dict(reason=classify_error(e), detail=str(e)[:140]); self.total_cost += self.llm_planner.last_cost
        self.is_llm = False; self.last_cost = 0.0; self.last_prompt_sha = None; self.last_info = {}
        return self.fallback(view)
    def mode(self):
        if self.llm_steps and not self.degraded: return dict(kind="gemini_tools", label="Gemini chose the tools; deterministic tools ran them", llm_steps=self.llm_steps, cost_upper_bound_usd=round(self.total_cost, 6))
        if self.llm_steps: return dict(kind="gemini_then_offline", label="Gemini chose some tools, then the run continued offline", llm_steps=self.llm_steps, degraded=self.degraded, cost_upper_bound_usd=round(self.total_cost, 6))
        return dict(kind="offline_fallback", label="Offline fallback: deterministic planner (live AI was refused or failed)", degraded=self.degraded, cost_upper_bound_usd=round(self.total_cost, 6))

class MockPlanner:
    """Replays decisions (dicts or raw strings). Offline test double; its trace rows are marked llm_call=false, planner_kind=mock."""
    is_llm = False; last_cost = 0.0; last_prompt_sha = None
    def __init__(self, script): self.script = list(script); self.i = 0
    def __call__(self, view):
        if self.i >= len(self.script): return dict(tool="finish", args={"reason": "script exhausted"}, rationale="mock script ended")
        d = self.script[self.i]; self.i += 1
        return parse_decision(d if isinstance(d, str) else json.dumps(d))

_NUM_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
def proposed_count(q, what, base=None):
    """'install 8 chargers' -> 8; 'add 2 more chargers' -> base + 2 (relative only when a baseline is known); otherwise None. what: 'chargers' | 'pads'."""
    noun = r"(?:charg(?:er|ers|ing units?|ing points?|ing stations?)|plugs?)" if what == "chargers" else r"(?:pads?|landing pads?|fatos?|tlofs?)"
    m = re.search(r"\b(\d{1,2}|" + "|".join(_NUM_WORDS) + r")\s+(more\s+|additional\s+|extra\s+)?(?:new\s+|total\s+)?(?:aircraft\s+|ev\s+)?" + noun + r"\b", q.lower())
    if not m: return None
    n = int(m.group(1)) if m.group(1).isdigit() else _NUM_WORDS[m.group(1)]
    if m.group(2):
        if base is None: return None
        n = int(base) + n
    return n if 1 <= n <= 24 else None

class RulePlanner:
    """Deterministic baseline (no model): search once with the question, then finish. Used as the 'existing AeroCivic retrieval' comparator."""
    is_llm = False; last_cost = 0.0; last_prompt_sha = None
    def __call__(self, view):
        if view["step"] == 1: return dict(tool="search_pages", args=dict(jurisdiction=view["jurisdiction"], query=view["question"], k=5), rationale="baseline single search")
        return dict(tool="finish", args={"reason": "baseline done"}, rationale="baseline")

_STOP = set("the and for are what how does can should this that with from into about when where which who why would could have has not any our your there their they them will than then also been being were was its it's".split())

class HeuristicPlanner:
    """Deterministic conditional planner (no model): search -> if thin, widen with topic terms and search again -> inspect cross-references -> finish.
    It exercises the same tools, trace and graph as the model-driven planner and is the offline stand-in; it is NOT model-driven and the UI says so."""
    is_llm = False; last_cost = 0.0; last_prompt_sha = None
    def __call__(self, view):
        obs, j, q = view["observations"], view["jurisdiction"], view["question"]
        tools = [o.get("tool") for o in obs]; searches = [o for o in obs if o.get("tool") == "search_pages" and "result" in o]
        ctx = view.get("context") or {}
        if ctx.get("location") and re.search(r"obstacle|obstruction|tower|crane|part 77|part77|\bdof\b|height|how tall|\btall\b|structure|notice|how high|elevation", q.lower()) and "obstacles_near" not in tools:
            return dict(tool="obstacles_near", args=dict(lat=ctx["location"]["lat"], lon=ctx["location"]["lon"], radius_m=3000, k=5), rationale="the question concerns FAA-recorded obstacles near the conceptual location (data vintage reported; not a clearance finding)")
        if ctx.get("location") and "nearest_facilities" not in tools:
            return dict(tool="nearest_facilities", args=dict(lat=ctx["location"]["lat"], lon=ctx["location"]["lon"], k=3), rationale="measure nearest known facilities for the conceptual location (geometry only)")
        qq = q.lower()
        if re.search(r"\broad|traffic|interchange|highway|\bramp|right-of-way|\bfdot\b|access route|ingress|egress", qq) and "official_sources" not in tools:
            return dict(tool="official_sources", args=dict(stakeholder="fdot", query=q[:190]), rationale="the question concerns roads, traffic or access: list the identified FDOT sources (identified, not ingested)")
        if re.search(r"charg|electric|power|\bkw\b|\bmw\b|grid|utility|energy|battery", qq):
            e = ctx.get("energy") or {}; base_n = int(e.get("chargers") or (ctx.get("assumptions") or {}).get("charging_units") or 2); kw = float(e.get("charger_kw", 350))
            prop = proposed_count(q, "chargers", base_n); ran = [o.get("args", {}).get("chargers") for o in obs if o.get("tool") == "energy_estimate"]
            if prop is not None and prop != base_n and prop not in ran:
                return dict(tool="energy_estimate", args=dict(chargers=prop, charger_kw=kw), rationale=f"the question proposes {prop} chargers: compute the proposed configuration (the baseline of {base_n} is computed next)")
            if base_n not in ran and 1 <= base_n <= 24:
                return dict(tool="energy_estimate", args=dict(chargers=base_n, charger_kw=kw), rationale="the question concerns charging or power: compute the deterministic estimate (no model)" if prop is None or prop == base_n else f"compute the current configuration ({base_n} chargers) for comparison with the proposed {prop}")
        if re.search(r"draft|ac 150|eb 105|current guidance|supersed", qq) and "regulatory_status" not in tools:
            return dict(tool="regulatory_status", args={}, rationale="the question concerns current versus draft FAA guidance")
        if re.search(r"why .*matter|what should|next step|priorit|overlook|actionable|developer|what could affect|who should|implication", qq) and "development_findings" not in tools:
            a = ctx.get("assumptions") or {}; l = ctx.get("location") or {}; args = dict(jurisdiction=j, pads=int(a.get("pads", 1)), charging_units=int(a.get("charging_units", 2)), terminal=bool(a.get("terminal", True)))
            if l.get("lat") is not None: args.update(lat=l["lat"], lon=l["lon"])
            return dict(tool="development_findings", args=args, rationale="the question asks what matters, what to do next or whom to ask: use the deterministic prioritized findings")
        if re.search(r"delay|bottleneck|prerequisite|first|before we|what.*overlook|who to (contact|talk)|insurance|financ|lease|hurricane|flood|stormwater|wetland|fire|security|cyber", qq) and "planning_considerations" not in tools:
            a = ctx.get("assumptions") or {}; return dict(tool="planning_considerations", args=dict(pads=int(a.get("pads", 1)), charging_units=int(a.get("charging_units", 2)), terminal=bool(a.get("terminal", True))), rationale="the question concerns planning-phase considerations, delays or who to coordinate with: use the authored map (basis-labelled, no estimates)")
        if re.search(r"stakeholder|depend|who must|coordinat|conflict|responsib", qq) and "stakeholder_dependencies" not in tools:
            return dict(tool="stakeholder_dependencies", args=dict(jurisdiction=j, pads=int((ctx.get("assumptions") or {}).get("pads", 1))), rationale="the question concerns who depends on whom")
        if re.search(r"project|lesson|comparable|similar|precedent|example", qq) and "comparable_projects" not in tools:
            return dict(tool="comparable_projects", args=dict(jurisdiction=j), rationale="the question asks for documented comparable projects")
        if any(o.get("tool") == "search_pages" and "error" in o for o in obs):
            return dict(tool="finish", args=dict(reason="the search arguments were rejected; repeating the same call cannot succeed"), rationale="invalid arguments are reported once (no redundant retries)")
        if not searches:
            extra = " ".join(__import__("experimental.lab.infra", fromlist=["COMPONENTS"]).COMPONENTS[ctx["component"]]["terms"][:3]) if ctx.get("component") else ""
            kw = " ".join(w for w in re.findall(r"[a-z0-9\-]+", qq) if len(w) > 2 and w not in _STOP) or q
            return dict(tool="search_pages", args=dict(jurisdiction=j, query=(kw + " " + extra).strip()[:290], k=5), rationale="initial keyword search" + (" widened with the selected component's terms" if extra else ""))
        last = searches[-1]["result"]
        if last["state"] == "jurisdiction_not_covered": return dict(tool="finish", args=dict(reason="no captured documents for this jurisdiction; searching again cannot help"), rationale="missing document coverage is reported once as a gap (no redundant retries)")
        thin = last["state"] != "ok" or len(last["results"]) < 2
        if thin and last["state"] == "no_documents_captured": return dict(tool="check_coverage", args=dict(jurisdiction=j, topic="Definitions"), rationale="confirm that no documents are captured") if "check_coverage" not in tools else dict(tool="finish", args=dict(reason="no documents captured"), rationale="evidence gap")
        if thin and "topic_terms" not in tools:
            key = next((k for k in __import__("experimental.lab.tools", fromlist=["TOPIC_TERMS"]).TOPIC_TERMS if any(w in q.lower() for w in k.split())), "definitions")
            return dict(tool="topic_terms", args=dict(topic=key), rationale="search was thin; look up related terms")
        if thin and "topic_terms" in tools and len(searches) < 2:
            terms = [o for o in obs if o.get("tool") == "topic_terms"][-1]["result"]["terms"] or q.split()
            return dict(tool="search_pages", args=dict(jurisdiction=j, query=" ".join(terms[:5]), k=5), rationale="re-search with widened terms")
        if not thin and "list_xrefs" not in tools:
            top = last["results"][0]; return dict(tool="list_xrefs", args=dict(doc_id=top["doc_id"], page=top["page"]), rationale="check whether the top page points to uncaptured provisions")
        return dict(tool="finish", args=dict(reason="done"), rationale="enough information gathered or nothing more to try")
