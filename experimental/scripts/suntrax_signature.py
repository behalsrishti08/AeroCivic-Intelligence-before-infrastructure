"""Signature scenario (offline, deterministic, no model): SunTrax-area conceptual vertiport, 1-4 pads x 2-8 chargers.
  python3 experimental/scripts/suntrax_signature.py     -> results/suntrax_signature_scenario.json and .md
Combines: geographic evidence (geo layers, nearest facilities, FAA DOF obstacles with vintage), FAA EB 105A guidance, FDOT workflow and checklist, NASA considerations (research, not regulation),
energy arithmetic (two charger-rating assumptions, both labelled), and stakeholder dependencies. Polk County local code is NOT captured, so nothing here is a local-code finding or a compliance statement."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import tools as T, energy as EN, kb as KB
LOC = dict(lat=28.10376, lon=-81.88522); PADS = (1, 2, 3, 4); CHARGERS = (2, 4, 6, 8)
RATINGS = {"350 kW each (our inference from FDOT's 700 kW for two simultaneous chargers; FDOT states no per-charger rating)": 350.0, "320 kW each (BETA Charge Cube manufacturer specification table; not necessarily the aircraft used)": 320.0}
def build(lab=None):
    lab = lab or L.Lab(); c = lab.ctx; R = lambda n, **a: T.run_tool(c, n, a)
    geo = R("geo_context", **LOC); near = R("nearest_facilities", **LOC, k=3); obs = R("obstacles_near", **LOC, radius_m=3000, k=5)
    energy = []
    for pads in PADS:
        for ch in CHARGERS:
            row = dict(pads=pads, chargers=ch)
            for label, kw in RATINGS.items():
                pk = EN.peak_kw(ch, kw, simultaneous=min(ch, 2 * pads) if False else ch, other_loads_kw=EN.FDOT_REFERENCE)   # all chargers simultaneously: an upper bound, not a prediction
                row[label.split(" ")[0] + "_kW_each"] = dict(charging_demand_kw=pk["aircraft_charging_kw"], other_loads_kw=round(sum(EN.FDOT_REFERENCE.values()), 1), illustrative_facility_demand_kw=pk["total_peak_kw"])
            energy.append(row)
    deps = {p: R("stakeholder_dependencies", jurisdiction="Polk County" if "Polk County" in c.state.known_j else "Palm Beach", pads=p) if True else None for p in PADS} if False else {}
    for p in PADS:
        try: deps[p] = R("stakeholder_dependencies", jurisdiction="Palm Beach", pads=p)
        except Exception as e: deps[p] = dict(error=str(e)[:100])
    imp = lab.impact(dict(jurisdiction="Polk County", location=LOC, before=dict(pads=1), after=dict(pads=4)))["impact"]
    touched = sorted({i for f in imp["findings"] for i in [f.get("issue_id") or f.get("id")] if i}); issue_ids = [r["id"] for r in lab.brief(dict(jurisdiction="Polk County", location=LOC, assumptions=dict(pads=4)))["brief"]["matrix"]]
    nasa = KB.nasa_coverage(issue_ids); chk = json.loads((ROOT / "experimental/data/kb/fdot_local_checklist.json").read_text()); eb = json.loads((ROOT / "experimental/data/kb/eb105a_criteria.json").read_text())
    return dict(kind="suntrax_signature_scenario_offline", conceptual=True, location=LOC, grid=dict(pads=list(PADS), chargers=list(CHARGERS)),
        geographic=dict(geo_layers=[{k: l.get(k) for k in ("layer", "status", "message") if k in l} for l in (geo.get("layers") or geo.get("results") or [])][:12] if isinstance(geo, dict) else str(geo)[:200], nearest=near, obstacles=obs),
        faa_guidance=dict(source=eb["source"], binding_status=eb["binding_status"], criteria=eb["criteria"], reg_status=R("regulatory_status")),
        fdot_planning=dict(workflow="data/kb/fdot_workflow_map.json", checklist_items=len(chk["items"]), checklist_for_pads=[i["paraphrase"] for i in chk["items"] if set(i["issue_ids"]) & {"design-criteria", "airspace-notice", "power-charging", "ground-access"}]),
        nasa=dict(status=nasa["status"], items_status=nasa["items_status"], categories_touched=[c["category"] for c in nasa["categories"] if c["covered"]], no_planning_question=nasa["no_planning_question"]),
        energy=dict(rows=energy, note="Pad count does not change the energy arithmetic here; charger count and rating do. The dependency rule table is jurisdiction-independent (Palm Beach is used only to call the tool; Polk has no captured documents). All chargers at once = upper bound; other loads are FDOT's 2-charger example (523 kW), NOT scaled to this site. Charging demand, illustrative facility demand and utility capacity (unknown) are separate.", utility_capacity_kw=None),
        dependencies={str(p): dict(counts=d.get("counts"), tensions=[t["id"] for t in d.get("tensions", [])]) for p, d in deps.items()},
        local_code=dict(jurisdiction="Polk County", pages_captured=sum(1 for k in lab.state.page if k[0] in lab.state.docs_for("Polk County")) if "Polk County" in lab.state.known_j else 0, statement="no local code captured: no local finding possible"),
        determination="none")
def md(S):
    o = [f"# SunTrax signature scenario (CONCEPTUAL; no compliance, suitability or safety finding)", "", f"Point {S['location']}. Polk County local code pages captured: **{S['local_code']['pages_captured']}**.", "", "## Energy (kW), pads 1-4 x chargers 2-8, both rating assumptions", "| pads | chargers | charging @350 | facility @350 | charging @320 | facility @320 |", "|---|---|---|---|---|---|"]
    for r in S["energy"]["rows"]: a, b = r["350_kW_each"], r["320_kW_each"]; o.append(f"| {r['pads']} | {r['chargers']} | {a['charging_demand_kw']:.0f} | {a['illustrative_facility_demand_kw']:.0f} | {b['charging_demand_kw']:.0f} | {b['illustrative_facility_demand_kw']:.0f} |")
    o += ["", S["energy"]["note"], "", "## Obstacles (FAA DOF, 3 km)", f"{S['geographic']['obstacles']['count']} records; vintage {S['geographic']['obstacles']['vintage']['data_currency']}; not a clearance finding.", "", "## FAA EB 105A (guidance, voluntary)", *[f"- {c['element']}: {c['value']} (PDF p{c['pdf_page']})" for c in S["faa_guidance"]["criteria"]], "", "## FDOT checklist questions relevant to pads and chargers", *[f"- {q}" for q in S["fdot_planning"]["checklist_for_pads"]], "", "## NASA groupings touched (research considerations)", ", ".join(S["nasa"]["categories_touched"]), "", "## Stakeholder dependencies by pad count", *[f"- {p} pad(s): {d['counts']}" for p, d in S["dependencies"].items()]]
    return "\n".join(o) + "\n"
if __name__ == "__main__":
    S = build(); (ROOT / "experimental/results/suntrax_signature_scenario.json").write_text(json.dumps(S, indent=1)); (ROOT / "experimental/results/suntrax_signature_scenario.md").write_text(md(S)); print(md(S)[:2400])
