"""Answer-first summary for Ask AeroCivic (bug e5-e9): what was computed, what it implies, what inputs are missing, what regulatory text is missing, and
whether a model was involved — four separate states, never folded into one 'evidence gap'. Built only from results already in the answer; adds no facts."""
from __future__ import annotations
from pathlib import Path

PAD_NOTE = ("In this simulation an aircraft charges while it occupies a pad, and the pad stays occupied for the charge plus the turnaround. "
            "So no more aircraft can charge at once than there are pads. Separate off-pad charging positions are not modelled (the simulator is frozen; changing this needs an owner decision).")

LABEL = dict(grid_mw="assumed available grid capacity (MW)", kwh_per_charge="energy per aircraft charge (kWh)", arrival_interval_min="arrival interval (min)", max_delay_min="acceptable delay (min)")
def _lab(m): return LABEL.get(m, m)

def _f(x, nd=0):
    try: return f"{float(x):,.{nd}f}"
    except (TypeError, ValueError): return "n/a"

def _rate(v):
    return f"{v[0]} of {v[1]}" if isinstance(v, (list, tuple)) and len(v) >= 2 else "n/a"

def _regulatory(out):
    if not (Path(__file__).resolve().parents[2] / "results" / "passages.jsonl").is_file():   # optional corpus not installed (sanitized release)
        return dict(state="evidence_unavailable", text="The regulatory evidence corpus is not installed in this deployment, so no captured regulatory text can be searched or cited and no local requirement is reported. This is a limitation of the deployment, not a finding about any place. The calculations are unaffected.")
    inv = out.get("investigation") or {}; gaps = inv.get("gaps") or out.get("gaps") or []; codes = {g.get("code") for g in gaps}
    if codes & {"jurisdiction_not_covered", "no_documents_captured", "coverage_not_captured"} or out.get("status") == "evidence_gap" and not inv:
        j = (out.get("scenario") or {}).get("jurisdiction") or next((g.get("jurisdiction") for g in gaps if g.get("jurisdiction")), None)
        return dict(state="not_covered", text=f"No local code text was captured for {j or 'this place'}, so no local requirement is reported; federal or state guidance is guidance, not the local requirement. The calculations are unaffected.")
    if inv.get("status") == "evidence_found": return dict(state="found", text=f"{len(inv.get('evidence_pages') or [])} page(s) of captured local regulatory text matched; open them below. Nothing here says a project is allowed, suitable, safe or approved.")
    return dict(state="no_match", text="Captured local documents exist for this place, but no page matched this question, so no local requirement is reported; federal or state guidance is guidance, not the local requirement. The calculations are unaffected.")

def _provider(out):
    s = out.get("synthesis") or {}; st = s.get("status")
    if st == "live_generated": return dict(state="live", text=f"Model-written points were added by {s.get('provider')} and checked against these results.")
    if st == "unavailable": return dict(state="unavailable", text="The model provider did not answer (" + str(s.get("reason") or "unknown") + "). Every number here is deterministic and unaffected.")
    return dict(state="off", text="No model was used. Every number here comes from deterministic calculation or simulation.")

def _missing(out):
    miss = []; eng = out.get("engineering") or {}; e = eng.get("energy") or {}
    for m in e.get("missing") or []:
        if m.startswith(("solar", "battery storage")): continue   # optional features the person did not switch on are not missing inputs
        miss.append(m)
    ss = eng.get("stress_state") or {}
    if ss.get("status") == "needs_input": miss += [f"simulation: {_lab(m)}" for m in ss.get("missing") or []]
    cf = out.get("counterfactual") or {}; sim = cf.get("simulation") or {}
    if sim.get("status") == "needs_input": miss += [f"simulation: {_lab(m)}" for m in sim.get("missing") or []]
    return list(dict.fromkeys(miss))

def _counterfactual(cf):
    cur, pro = cf.get("current") or {}, cf.get("proposed") or {}; rows, imp, nxt = [], [], []
    ch = ", ".join(f"{k.replace('_', ' ')} {cur.get(k)} → {v}" for k, v in (cf.get("changes") or {}).items())
    en = cf.get("energy") or {}; e0, e1 = en.get("current") or {}, en.get("proposed") or {}
    head = [f"Proposed change: {ch} (not applied to your scenario)."]
    if e0 and e1:
        rows.append(dict(metric="Installed charger capacity = hypothetical load if every charger ran at rated power at once", current=_f(e0.get("peak_kw")), proposed=_f(e1.get("peak_kw")), unit="kW", basis="calculated"))
        rows.append(dict(metric="Above FDOT's 1 MW per-vertiport planning figure", current="yes" if e0.get("exceeds_fdot_1mw") else "no", proposed="yes" if e1.get("exceeds_fdot_1mw") else "no", unit="", basis="calculated"))
        head.append(f"Peak charging demand rises from {_f(e0.get('peak_kw'))} kW to {_f(e1.get('peak_kw'))} kW ({'+' if en.get('delta_peak_kw', 0) >= 0 else ''}{_f(en.get('delta_peak_kw'))} kW) if every charger draws at once.")
        if e1.get("exceeds_fdot_1mw") and not e0.get("exceeds_fdot_1mw"): imp.append("The proposed equipment crosses FDOT's 1 MW planning figure: the serving utility must confirm available capacity before this is a realistic design.")
        nxt.append("Ask the serving utility what capacity is available at the site (only the utility can state it).")
    sim = cf.get("simulation") or {}
    if sim.get("status") == "ok":
        a, b = sim["current"], sim["proposed"]
        rows += [dict(metric="Simulation runs meeting your delay rule", current=f"{a['passed']} of {a['runs']}", proposed=f"{b['passed']} of {b['runs']}", unit="runs", basis="simulated"),
                 dict(metric="  normal day (no outage)", current=_rate(a.get("normal_day")), proposed=_rate(b.get("normal_day")), unit="runs", basis="simulated"),
                 dict(metric="  with a grid outage", current=_rate(a.get("with_outage")), proposed=_rate(b.get("with_outage")), unit="runs", basis="simulated"),
                 dict(metric="Worst completion delay", current=_f(a["worst_delay_min"], 1), proposed=_f(b["worst_delay_min"], 1), unit="min", basis="simulated"),
                 dict(metric="Worst wait before charging starts", current=_f(a["worst_initial_wait_min"], 1), proposed=_f(b["worst_initial_wait_min"], 1), unit="min", basis="simulated")]
        pk = sim.get("peak_draw") or {}
        if pk.get("current") and pk.get("proposed"):
            rows.append(dict(metric="Actual simulated peak charging draw (" + pk["label"] + ")", current=_f(pk["current"]["peak_kw"]), proposed=_f(pk["proposed"]["peak_kw"]), unit="kW", basis="simulated"))
            rows.append(dict(metric="  aircraft charging at the same moment (most)", current=str(pk["current"]["max_charging_at_once"]), proposed=str(pk["proposed"]["max_charging_at_once"]), unit="aircraft", basis="simulated"))
            if pk["proposed"]["peak_kw"] < 0.6 * (e1.get("peak_kw") or 1e18): imp.append(f"Installed capacity is {_f(e1.get('peak_kw'))} kW, but the simulation never drew more than {_f(pk['proposed']['peak_kw'])} kW: charging happens on pads, so pads (and the grid) limit how many chargers are actually used.")
        same = a["passed"] == b["passed"] and a["worst_delay_min"] == b["worst_delay_min"]
        head.append(("In the simulation the change makes no measurable difference: " if same else "In the simulation ") + f"{b['passed']} of {b['runs']} runs meet your rule with the proposed equipment versus {a['passed']} of {a['runs']} now (same conditions and seeds).")
        bd = (sim.get("bounds") or {}); b0, b1 = bd.get("current") or {}, bd.get("proposed") or {}
        if b1:
            NAME = dict(pads="pads", chargers="chargers", grid="grid capacity")
            for k in ("pads", "chargers", "grid"):
                rows.append(dict(metric=f"Capacity limit set by {NAME[k]}", current=_f(b0.get("capacity_per_hour", {}).get(k), 1), proposed=_f(b1["capacity_per_hour"][k], 1), unit="aircraft/h", basis="calculated"))
            rows.append(dict(metric="Arrivals to serve (design day)", current=_f(b1["demand_per_hour"], 1), proposed=_f(b1["demand_per_hour"], 1), unit="aircraft/h", basis="calculated"))
            if not b1["keeps_up"]:
                head.append(f"The binding limit is {NAME[b1['binding']]}: {_f(b1['capacity_per_hour'][b1['binding']], 1)} aircraft per hour against {_f(b1['demand_per_hour'], 1)} arriving, so queues grow through the day whatever the scheduling policy.")
                imp.append(f"Bottleneck: {NAME[b1['binding']]}. Each aircraft occupies a pad for about {_f(b1['pad_occupancy_min'])} min ({_f(b1['charge_min'])} min charging + turnaround)." if b1["binding"] == "pads" else f"Bottleneck: {NAME[b1['binding']]} ({_f(b1['capacity_per_hour'][b1['binding']], 1)} aircraft/h against {_f(b1['demand_per_hour'], 1)} arriving).")
                also = [f"{NAME[k]} ({_f(v, 1)}/h)" for k, v in b1["capacity_per_hour"].items() if k != b1["binding"] and v < b1["demand_per_hour"]]
                if also: imp.append("Also below the arrival rate, so fixing the first limit alone will not be enough: " + ", ".join(also) + ".")
        p = sim.get("paired") or {}
        if p.get("only_current"): imp.append(f"{p['only_current']} run(s) that pass now fail with the proposed equipment; check them before relying on the change.")
        pads = (sim.get("pads") or [None, None])[1]; chg = (sim.get("chargers") or [None, None])[1]
        if pads is not None and chg is not None and chg > pads:
            imp.append(f"With {pads} pad(s), at most {pads} aircraft can charge at once in this model, so {chg - pads} of the {chg} chargers cannot be used at the same time. Pads, not chargers, limit throughput here.")
            nxt.append(f"Test more pads (Improve → what-if) or a joint change of pads and chargers; chargers alone are capped by the pad count.")
        if b["passed"] < b["runs"]: nxt.append("Run Investigate on the proposed configuration to see which conditions still fail and why.")
        elif b["passed"] == b["runs"]: imp.append("Every training run meets your rule with the proposed equipment. This is not yet validated: Investigate re-checks it once on held-out conditions.")
    elif sim.get("status") == "needs_input":
        head.append("The operational effect (delays and missed departures) cannot be simulated yet: " + "; ".join(_lab(m) for m in sim.get("missing") or []) + " missing.")
        nxt.append("Enter the missing simulation inputs in Investigate (" + ", ".join(_lab(m) for m in sim.get("missing") or []) + "), then ask again.")
    elif sim.get("message"): head.append("Simulation not run: " + sim["message"] + ".")
    return " ".join(head), rows, imp, nxt

def build(out):
    """Return the answer-first block for a lab_answer dict (call after synthesis and counterfactual are attached)."""
    cf = out.get("counterfactual"); reg, prov, miss = _regulatory(out), _provider(out), _missing(out)
    if cf and cf.get("kind") == "counterfactual" and cf.get("changes"):
        head, rows, imp, nxt = _counterfactual(cf); kind = "counterfactual"
        if any("pads" in m for m in imp) or (cf.get("current") or {}).get("pads") == 1: note = PAD_NOTE
        else: note = None
    else:
        kind, rows, imp, nxt, note = "evidence", [], [], [], None; eng = out.get("engineering") or {}; e = eng.get("energy") or {}; parts = []
        if e.get("peak"): parts.append(f"Estimated peak charging demand is {_f(e['peak'].get('total_peak_kw'))} kW with {(e.get('inputs') or {}).get('chargers')} chargers drawing at once.")
        tf = [t.get("tool") for t in (out.get("investigation") or {}).get("tool_findings") or []]
        if tf: parts.append("Deterministic tools ran: " + ", ".join(dict.fromkeys(tf)) + ".")
        parts.append(reg["text"])
        head = " ".join(parts)
    for x in ((out.get("decision") or {}).get("coordination") or {}).get("next_actions") or []:
        if len(nxt) >= 5: break
        nxt.append(x.get("action"))
    return dict(kind=kind, headline=head, comparison=rows, implications=imp, missing_inputs=miss, regulatory=reg, provider=prov, next_actions=[n for n in nxt if n][:6], model_note=note,
                basis="built from the calculated, simulated and retrieved results in this answer; no model wrote it")
