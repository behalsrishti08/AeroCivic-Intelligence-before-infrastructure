"""Evidence knowledge graph from structural sources only (bundle, passages, X-v1 index). No AI-derived edges."""
import hashlib, json, re
from .provenance import sha256_obj
def build(bundle, passages, xidx):
    nodes, edges, seen = [], [], set()
    def node(i, kind, label, **kw):
        if i in seen: return
        seen.add(i); nodes.append(dict(id=i, kind=kind, label=label, **kw))
    def edge(a, b, kind, **kw): edges.append(dict(source=a, target=b, kind=kind, **kw))
    for j in bundle["jurisdictions"]: node("j:" + j["name"], "jurisdiction", j["display"], status=j.get("status"), coverage_text=j.get("status_text"))
    docs = bundle["knowledge_base"]["documents"] + bundle["knowledge_base"]["planned"]
    for d in docs:
        node("d:" + d["doc_id"], "document", d["title"], status=d.get("status"), authority_type=d.get("authority_type"))
        jn = next((j for j in bundle["jurisdictions"] if j["name"] == d["jurisdiction"]), None)
        if jn: edge("j:" + jn["name"], "d:" + d["doc_id"], "has_document", status=d.get("status"))
        for g in (d.get("coverage") or {}).get("known_gaps", []):
            gid = "g:" + hashlib.sha256(g["item"].encode()).hexdigest()[:10]; node(gid, "known_gap", g["item"], why=g["why"]); edge("d:" + d["doc_id"], gid, "references_uncaptured")
    for p in passages:
        pid = f"p:{p['doc_id']}:{p['page']}"; node(pid, "page", f"{p['doc_id']} p.{p['page']}", sha256=p["sha256"]); edge("d:" + p["doc_id"], pid, "contains")
    for r in xidx["refs"]:
        t = "x:" + re.sub(r"\W+", "_", r["target"]).lower(); node(t, "reference_target", r["target"], availability=r["availability"])
        edge(f"p:{r['doc_id']}:{r['page']}", t, "cross_references", exact=r["exact"], availability=r["availability"])
    topics = {q["topic"] for q in bundle["questions"] if q.get("topic")}
    for t in sorted(topics): node("t:" + t, "topic", t)
    for q in bundle["questions"]:
        if not q.get("topic") or q["id"] not in bundle["results"]: continue
        for sysid in ("A", "B2"):
            for h in (bundle["results"][q["id"]].get(sysid) or {}).get("hits", []):
                pid = f"p:{h['doc_id']}:{h['page']}"
                if pid in seen: edge(pid, "t:" + q["topic"], "retrieved_for_topic", system=sysid, question=q["id"])
    g = dict(graph_version="graph-0.1", nodes=nodes, edges=edges, derived="structural only (bundle, passages, X-v1 regex index, saved retrieval hits); no AI-derived edges",
             x1_completeness="not claimed")
    g["sha256"] = sha256_obj(dict(n=nodes, e=edges)); return g
def validate(g):
    ids = {n["id"] for n in g["nodes"]}; bad = [e for e in g["edges"] if e["source"] not in ids or e["target"] not in ids]
    dup = len(ids) != len(g["nodes"]); return dict(ok=not bad and not dup, dangling_edges=len(bad), duplicate_nodes=dup, nodes=len(g["nodes"]), edges=len(g["edges"]))
