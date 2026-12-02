"""Structured synthesis with citation validation. A model (injected llm, never called here) may only turn ALREADY RETRIEVED evidence into short per-stakeholder points.
Every point must cite a captured page (with a quotation that is checked structurally by the frozen Q-v1 matcher) or an identified source id; anything else is dropped and counted.
Structural validation says nothing about meaning (semantic entailment: not_checked). The model never decides suitability, approval, compliance or safety."""
import json, re
from . import tools as T, stakeholders as SH
MAX_POINTS, MAX_TEXT = 12, 320
BANNED = re.compile(r"\b(is|are|will be|would be)\s+(compliant|approved|permitted|allowed|suitable|safe|certified)\b|\bmeets? (the )?requirements?\b|\bendorse[sd]?\b|\bin partnership with\b|\bguarantee", re.I)
def _leaves(o):
    if isinstance(o, dict):
        for v in o.values(): yield from _leaves(v)
    elif isinstance(o, (list, tuple)):
        for v in o: yield from _leaves(v)
    elif isinstance(o, (int, float, str)) and not isinstance(o, bool): yield o
def _tool_cite_ok(c, findings):
    """A tool cite must name a tool that really ran and give a value that really appears in its output (numbers compared exactly, strings by equality)."""
    r = (findings or {}).get(c.get("tool"))
    if r is None or "value" not in c: return False
    v = c["value"]
    return any((isinstance(x, (int, float)) and isinstance(v, (int, float)) and abs(x - v) < 1e-9) or (isinstance(x, str) and isinstance(v, str) and x == v) for x in _leaves(r))
def findings_map(tool_findings): return {x["tool"]: x["result"] for x in (tool_findings or []) if x.get("result") is not None}
def prompt(brief, ctx, max_chars=9000, findings=None):
    rows = []
    for r in brief["matrix"]:
        pages = [dict(doc_id=e["doc_id"], page=e["page"], text=" ".join(ctx.state.page[(e["doc_id"], e["page"])].split())[:500]) for e in r["captured_evidence"][:2]]
        rows.append(dict(issue_id=r["id"], issue=r["issue"], stakeholders=r["stakeholders"], pages=pages, sources=[dict(id=s["id"], fact=s["fact"]) for s in r["identified_sources"]], missing=[m["what"] for m in r["missing_evidence"]][:3]))
    body = json.dumps(rows, ensure_ascii=False)[:max_chars]
    tools = json.dumps({k: v for k, v in (findings or {}).items()}, ensure_ascii=False, default=str)[:3000]
    return ("You write a short briefing for a planning meeting from RETRIEVED evidence only. You never say whether any site, use or project is allowed, suitable, safe, compliant or endorsed.\n"
            "Return one JSON object {\"points\":[{\"stakeholder\":\"suntrax|faa|fdot|local\",\"text\":\"<=300 chars\",\"cites\":[{\"kind\":\"page\",\"doc_id\":..,\"page\":..,\"quote\":\"<=25 words copied from that page\"} or {\"kind\":\"source\",\"id\":..} or {\"kind\":\"tool\",\"tool\":<name from Tool results>,\"value\":<a number or string copied exactly from that tool result>}]}]}.\n"
            "Tool results are deterministic calculations and records; cite one whenever a point states a number, and say it is an estimate. Never invent a number.\n"
            "Every point needs at least one cite. Prefer pointing out what is missing or unresolved.\nEvidence (JSON): " + body + "\nTool results (JSON): " + tools)
def parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m: raise ValueError("no JSON object")
    d = json.loads(m.group(0))
    if not isinstance(d, dict) or not isinstance(d.get("points"), list): raise ValueError("missing points list")
    return d["points"][:MAX_POINTS]
def validate(points, ctx, findings=None):
    import quote_match as QM
    ok, dropped = [], []
    for p in points:
        why = None
        if not isinstance(p, dict) or p.get("stakeholder") not in SH.ROLES: why = "bad stakeholder"
        elif not isinstance(p.get("text"), str) or not (5 <= len(p["text"]) <= MAX_TEXT): why = "bad text length"
        elif BANNED.search(p["text"]): why = "determination or endorsement language"
        elif not isinstance(p.get("cites"), list) or not p["cites"]: why = "no citation"
        else:
            for c in p["cites"][:4]:
                if not isinstance(c, dict): why = "bad cite"; break
                if c.get("kind") == "source":
                    if c.get("id") not in SH.SRC: why = "unknown source id"; break
                elif c.get("kind") == "page":
                    k = (c.get("doc_id"), c.get("page"))
                    if k not in ctx.state.page: why = "page not in corpus"; break
                    r = QM.check_citation(str(c.get("quote", "")), ctx.state.page[k])
                    if r["status"] != "valid": why = "quote not found on cited page: " + str(r["why"])[:60]; break
                elif c.get("kind") == "tool":
                    if not _tool_cite_ok(c, findings): why = "tool value not found in that tool's output"; break
                else: why = "unknown cite kind"; break
        (dropped.append(dict(point=str(p)[:120], reason=why)) if why else ok.append(p))
    return dict(valid_points=ok, dropped=dropped, structural_validity_rate=round(len(ok) / max(1, len(ok) + len(dropped)), 3), semantic_entailment="not_checked", human_reviewed=False)
def synthesize(brief, ctx, llm, findings=None):
    """llm(prompt)->(text, cost_usd) is injected (Guard.llm in a paid run). Returns validated points plus what was dropped; cost is reported, never hidden."""
    text, cost = llm(prompt(brief, ctx, findings=findings))
    try: pts = parse(text)
    except Exception as e: return dict(valid_points=[], dropped=[dict(point="(whole response)", reason=f"unparseable: {e}")], structural_validity_rate=0.0, semantic_entailment="not_checked", human_reviewed=False, cost_usd=float(cost or 0))
    r = validate(pts, ctx, findings); r["cost_usd"] = float(cost or 0); return r
