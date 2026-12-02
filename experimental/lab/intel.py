"""Intelligence workbench views built ONLY from existing results (briefs, impact runs, traces, geo facts). No new analysis, no scores, no model calls.
Everything here reorganises recorded facts for display: graph (location -> geographic facts -> evidence -> components -> stakeholders -> conflicts -> actions), scenario comparison, evidence viewer rows, dashboard counts."""
import re
from . import stakeholders as SH, coordination as CO, decision_impact as DI
COLS = ["location", "geo_fact", "issue", "evidence", "component", "stakeholder", "conflict", "action"]
def _q(ctx, e):
    """Exact supporting excerpt: a substring of the captured page text around the first matched term. Verified to occur in the page; not a legal reading."""
    t = re.sub(r"\s+", " ", ctx.state.page.get((e["doc_id"], e["page"]), "")); terms = sorted([x for x in e.get("matched_terms", []) if x], key=lambda x: (-len(x), x))   # longest (most specific) matched term first
    for term in terms:
        i = t.lower().find(term.lower())
        if i >= 0: s = max(0, i - 120); q = t[s:i + 200].strip(); return dict(text=q, verified_in_page=q in t, page_chars=len(t), matched_term=term)
    q = t[:240].strip(); return dict(text=q, verified_in_page=bool(q) and q in t, page_chars=len(t), matched_term=None)
def evidence_rows(ctx, b):
    rows = []
    for r in b["matrix"]:
        for e in r["captured_evidence"]:
            rows.append(dict(id=f"pg:{e['doc_id']}:{e['page']}", kind="local_code_page", issue_id=r["id"], issue=r["issue"], authority="local code (captured)", jurisdiction=b["jurisdiction"], doc_id=e["doc_id"], page=e["page"], quote=_q(ctx, e), retrieval="captured and readable",
                             status="current (as captured; edition not verified)", version="as captured", review="not reviewed by a human", components=r["components"], graph_node=f"ev:{r['id']}"))
        for s in r["identified_sources"] + r["official_captured"] + r["draft_guidance"]:
            rows.append(dict(id=f"src:{s['id']}", kind="official_source", issue_id=r["id"], issue=r["issue"], authority=f"{s['publisher']} ({s['authority']})", jurisdiction=s["applies_to"], doc_id=s.get("doc_id"), page=None, quote=None,
                             retrieval="captured" if s["ingested"] else "identified only: text not read by the tool", status=s.get("status") or "current", version=s.get("version"), url=s["url"], relations=s.get("relations"), review="not reviewed by a human",
                             components=r["components"], graph_node=f"ev:{r['id']}"))
    seen = set(); out = []
    for x in rows:
        k = (x["id"], x["issue_id"])
        if k not in seen: seen.add(k); out.append(x)
    return out
def graph(ctx, b, geo, affected_issues=()):
    nodes, edges = [], []; N = lambda i, kind, label, **d: nodes.append(dict(id=i, kind=kind, label=label, affected=(d.pop("affected", False)), detail=d))
    loc = (geo or {}).get("resolution") or {}; pt = loc.get("point") or {}
    N("loc", "location", f"{loc.get('applicable_local') or b['jurisdiction']}" + (" (unincorporated)" if loc.get("unincorporated") else ""), point=pt, status=loc.get("status", "no point"), basis=(geo or {}).get("basis"), note="Conceptual point; jurisdiction from boundary data or audited override.")
    facts = {f["layer"]: f for r in b["matrix"] for f in r.get("geographic_facts", [])}
    for lid, f in facts.items():
        N("gf:" + lid, "geo_fact", f["title"] if "title" in f else lid, status=f["status"], attributes=f.get("attributes"), limits=f.get("limits"), scope=f.get("scope", "point"))
        edges.append(dict(source="loc", target="gf:" + lid, relation="point_query_at", basis="derived"))
    aff = set(affected_issues); comps = {}; stk = {}
    for r in b["matrix"]:
        N("is:" + r["id"], "issue", r["issue"], affected=r["id"] in aff, unresolved=len(r["unresolved_questions"]), captured=len(r["captured_evidence"]), identified=len(r["identified_sources"]), missing=len(r["missing_evidence"]))
        for f in r.get("geographic_facts", []): edges.append(dict(source="gf:" + f["layer"], target="is:" + r["id"], relation="informs", basis="derived"))
        if not r.get("geographic_facts"): edges.append(dict(source="loc", target="is:" + r["id"], relation="jurisdiction_context", basis="derived"))
        n = len(r["captured_evidence"]) + len(r["identified_sources"]) + len(r["official_captured"]) + len(r["draft_guidance"])
        N("ev:" + r["id"], "evidence", f"{n} source(s)/page(s)", issue=r["id"], captured=len(r["captured_evidence"]), identified=len(r["identified_sources"]), draft=len(r["draft_guidance"]), gap=n == 0, affected=r["id"] in aff)
        edges.append(dict(source="is:" + r["id"], target="ev:" + r["id"], relation="supported_by" if n else "evidence_gap", basis="derived"))
        for c in r["components"]: comps.setdefault(c, []).append(r["id"])
        for s in r["stakeholders"]: stk.setdefault(s, []).append(r["id"])
    for c, ids in comps.items():
        N("co:" + c, "component", c.replace("_", " "), affected=any(i in aff for i in ids), note="conceptual component")
        edges += [dict(source="is:" + i, target="co:" + c, relation="concerns", basis="derived") for i in ids]
    for s, ids in stk.items():
        N("st:" + s, "stakeholder", SH.ROLES[s][0], affected=any(i in aff for i in ids)); edges += [dict(source="co:" + c, target="st:" + s, relation="stakeholder_depends_on", basis="derived") for c in comps if any(i in comps[c] and i in ids for i in ids)][:0]
        edges += [dict(source="is:" + i, target="st:" + s, relation="involves", basis="derived") for i in ids]
    for cf in CO.conflicts(b):
        N("cf:" + cf["id"], "conflict", cf["text"][:90], status=cf["status"], basis=cf["basis"], affected=any(i in aff for i in cf["issues"])); edges += [dict(source="is:" + i, target="cf:" + cf["id"], relation="potential_conflict", basis=cf["basis"]) for i in cf["issues"]]
    for k, a in enumerate(CO.register(b)[:40]):
        N(f"ac:{k}", "action", a["action"][:90], issue=a["issue_id"], category=a.get("category"), affected=a["issue_id"] in aff); edges.append(dict(source="is:" + a["issue_id"], target=f"ac:{k}", relation="next_action", basis="derived"))
    ok = {n["id"] for n in nodes}; edges = [e for e in edges if e["source"] in ok and e["target"] in ok]
    return dict(nodes=nodes, edges=edges, columns=COLS, reading="Edges are structural links between recorded items. Hypothesis-basis edges are prompts, not findings. No edge states that anything is required, allowed or safe.")
def compare(b0, b1, r, before=None, after=None):
    ids0 = {r_["id"]: r_ for r_ in b0["matrix"]}; new_ev, unresolved = [], []
    for row in b1["matrix"]:
        o = ids0.get(row["id"]); old_missing = {m["what"] for m in (o or {}).get("missing_evidence", [])}; old_q = set((o or {}).get("unresolved_questions", []))
        new_ev += [dict(issue=row["issue"], need=m["what"]) for m in row["missing_evidence"] if m["what"] not in old_missing]
        unresolved += [dict(issue=row["issue"], question=q) for q in row["unresolved_questions"] if q not in old_q]
    return dict(changed=[dict(key=c["key"], before=c["from_"], after=c["to"]) for c in r["changed"]],
                affected_issues=[dict(issue_id=f["issue_id"], issue=f["issue"], stakeholders=f["stakeholders"], basis=f["basis"], why=f["why_it_matters"], new_questions=f.get("new_questions", [])) for f in r["findings"]],
                new_evidence_requirements=new_ev, unresolved_dependencies=unresolved, conflicts=[dict(id=c["id"], text=c["text"], basis=c["basis"], status=c["status"]) for c in r["conflicts"]], next_actions=[a["action"] for a in r["action_register"]][:12],
                note="Differences in recorded evidence needs and prompts only. No impact magnitude, engineering result or regulatory finding is computed.")
def dashboard(b, ev, geo, review=None):
    rows = b["matrix"]; per = {k: dict(name=SH.ROLES[k][0], issues=sum(1 for r in rows if k in r["stakeholders"]), captured=sum(len(r["captured_evidence"]) for r in rows if k in r["stakeholders"]), identified=sum(len(r["identified_sources"]) for r in rows if k in r["stakeholders"]),
                                missing=sum(len(r["missing_evidence"]) for r in rows if k in r["stakeholders"]), open=sum(len(r["unresolved_questions"]) for r in rows if k in r["stakeholders"])) for k in SH.ROLES}
    facts = {f["layer"]: f["status"] for r in rows for f in r.get("geographic_facts", [])}; gs = {}
    for s in facts.values(): gs[s] = gs.get(s, 0) + 1
    return dict(perspectives=per, evidence=dict(captured_pages=sum(1 for e in ev if e["kind"] == "local_code_page"), identified_sources=sum(1 for e in ev if e["kind"] == "official_source" and not e["retrieval"].startswith("captured")),
                captured_sources=sum(1 for e in ev if e["kind"] == "official_source" and e["retrieval"] == "captured"), draft_guidance=sum(1 for e in ev if e["status"] == "draft"), issues_without_evidence=[r["issue"] for r in rows if not (r["captured_evidence"] or r["identified_sources"] or r["official_captured"])]),
                geography=dict(jurisdiction=b["jurisdiction"], basis=(geo or {}).get("basis"), layer_status_counts=gs, point_only=True), unresolved_questions=sum(len(r["unresolved_questions"]) for r in rows), review=review or dict(human_reviewed=0, total=len(ev)),
                note="Counts of recorded items only. There is no readiness, safety, suitability or compliance score.")
