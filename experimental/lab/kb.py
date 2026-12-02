"""Small structured knowledge bases (data/kb/*.json): planning questions and the NASA category coverage checklist. Counts and mappings only; no scores, no compliance finding."""
import json
from pathlib import Path
DIR = Path(__file__).resolve().parents[1] / "data" / "kb"
def load(name):
    with open(DIR / f"{name}.json", encoding="utf-8") as f: return json.load(f)
def planning_questions(): return load("fdot_guidebook_questions")
def nasa_considerations(): return load("nasa_considerations")
def nasa_coverage(issue_ids):
    """Which of NASA's 18 groupings our current issue list touches (mapping in data/kb/nasa_to_planning_map.json). Interpretation of ours, not NASA's. Category names are verified from the paper's text; the individual items are approximate OCR and are not used here."""
    m = load("nasa_to_planning_map"); n = load("nasa_considerations"); touched = {}
    for e in m["mapping"]:
        for i in e["maps_to_issue_ids"]:
            if i in issue_ids: touched.setdefault(e["category"], []).append(i)
    cats = [e["category"] for e in m["mapping"]]
    return dict(categories=[dict(category=c, issues=touched.get(c, []), covered=c in touched, mapped_to_any_question=bool(next(e for e in m["mapping"] if e["category"] == c)["maps_to_issue_ids"])) for c in cats], uncovered=[c for c in cats if c not in touched],
                no_planning_question=m["unmapped"], basis="interpretation: our own issue-to-category mapping; counts only; research considerations, not regulations", status=n["status"], items_status="ocr_approximate", source=n["title"])
def questions_markdown(q=None):
    q = q or planning_questions(); L = ["## Planning questions to consider (seeded from the FDOT guidebook's local-government checklist topics)", ""] + [f"- {x['q']}" for x in q["questions"]]
    L += ["", f"Source: {q['source']['title']}, {q['source']['date']}, {', '.join(q['source']['sections'])}. Question wording is ours; {q['verification']}"]
    return "\n".join(L)
def questions_html(q=None):
    import html
    q = q or planning_questions(); return "<section class='questions'><h2>Planning questions to consider</h2><ul>" + "".join(f"<li>{html.escape(x['q'])}</li>" for x in q["questions"]) + f"</ul><p>Source: {html.escape(q['source']['title'])}, {html.escape(q['source']['date'])}. Question wording is ours; {html.escape(q['verification'])}</p></section>"

def projects(): return load("aam_projects")
def aircraft(): return load("aircraft_charging")
def datasets(): return load("dataset_inventory")
def comparable_projects(jurisdiction=None, limit=5):
    """Deterministic retrieval of documented projects: same-state first, then others. No ranking by 'similarity' and no inferred causes."""
    ents = projects()["entries"]; fl = {"Lakeland", "Orlando", "Palm Beach", "Polk", "Orange", "SunTrax"}
    order = ["built_demonstration", "under_construction", "local_approval", "planning_study", "task_force", "delayed_or_dropped", "application_unsuccessful", "stakeholder_process"]
    def key(e): return (0 if "Florida" in e["location"] else 1, order.index(e["type"]) if e["type"] in order else 99, e["id"])
    out = sorted(ents, key=key)[:limit]
    return [dict(id=e["id"], name=e["name"], location=e["location"], type=e["type"], status=e["status"], challenges=e["documented_challenges"], outcome=e["outcome"], sources=[dict(title=s["title"], url=s["url"], date=s["date"], primary=s["primary"]) for s in e["sources"]], missing=e["missing"]) for e in out]
def projects_markdown(items):
    L = ["## Documented comparable projects (from cited sources; no causes inferred)", ""]
    for p in items:
        L.append(f"- **{p['name']}** ({p['location']}, {p['type'].replace('_', ' ')}): {p['status']}" + ("" if not p["challenges"] else " Documented challenges: " + " ".join(p["challenges"])))
        L.append("  Sources: " + "; ".join(f"{s['title']} ({s['date']}{'' if s['primary'] else ', secondary'})" for s in p["sources"]))
    L += ["", "This list is a seed, not a census. No rejected or cancelled siting decision has been verified yet."]
    return "\n".join(L)

def projects_html(items):
    import html
    return "<section class='projects'><h2>Documented comparable projects</h2><ul>" + "".join(f"<li><b>{html.escape(p['name'])}</b> ({html.escape(p['location'])}): {html.escape(p['status'])}</li>" for p in items) + "</ul><p>From cited sources; no causes are inferred. This list is a seed, not a census.</p></section>"
