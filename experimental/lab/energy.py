"""Deterministic vertiport energy arithmetic (no model). Power (kW) is not energy (kWh).
Every figure is a stated-assumption calculation, NOT a verified site capacity or engineering design."""
from __future__ import annotations

NOTE = ("Illustrative maximum simultaneous loads from the inputs given. Not verified site capacity, not an engineered "
        "design; the serving utility determines available capacity and connection requirements.")

def _pos(x, name):
    if x is None or x < 0: raise ValueError(f"{name} must be a non-negative number")
    return float(x)

def peak_kw(chargers, kw_each, simultaneous=None, other_loads_kw=None):
    """Peak aircraft charging kW = simultaneous chargers x rating. Defaults to all chargers simultaneous."""
    n = int(_pos(chargers, "chargers")); s = n if simultaneous is None else min(n, int(_pos(simultaneous, "simultaneous")))
    air = s * _pos(kw_each, "kw_each"); other = {k: _pos(v, k) for k, v in (other_loads_kw or {}).items()}
    total = air + sum(other.values())
    return {"aircraft_charging_kw": air, "other_loads_kw": other, "total_peak_kw": total,
            "total_peak_mw": round(total / 1000, 4), "simultaneous_chargers": s, "assumption": "all counted loads at peak at once", "note": NOTE}

def balance(chargers, kw_each, grid_kw, bess_kw=0.0, kwh_per_charge=None, simultaneous=None):
    """Instantaneous energy balance of the charging bay: demand if every simultaneous charger runs at its rating vs the power available (grid + storage discharge).
    Deterministic arithmetic on stated assumptions; the serving utility decides real capacity. Acceptance fixture: 2 chargers x 450 kW = 900 kW demand against a 600 kW supply ->
    600 kW delivered, 300 kW (33.3%) shortfall, each charger throttled to 300 kW, so a 250 kWh charge takes 50.0 min instead of 33.3 min."""
    n = int(_pos(chargers, "chargers")); s = n if simultaneous is None else min(n, int(_pos(simultaneous, "simultaneous"))); kw = _pos(kw_each, "kw_each")
    demand = s * kw; supply = _pos(grid_kw, "grid_kw") + _pos(bess_kw, "bess_kw"); delivered = min(demand, supply); short = demand - delivered
    per = delivered / s if s else 0.0
    out = dict(demand_kw=demand, supply_kw=supply, delivered_kw=delivered, shortfall_kw=short, shortfall_percent=round(short / demand * 100, 1) if demand else 0.0,
               per_charger_kw=round(per, 1), limited_by="supply" if short > 1e-9 else "chargers", basis="simultaneous chargers x rating vs grid + storage discharge power; instantaneous, ignores queueing")
    if kwh_per_charge and per > 0 and kw > 0:
        out["charge_minutes_rated"] = round(float(kwh_per_charge) / kw * 60, 1); out["charge_minutes_limited"] = round(float(kwh_per_charge) / per * 60, 1)
    out["note"] = NOTE
    return out

def throughput_fixture(available_kw, flights_per_hour=12.0, kwh_per_flight=60.0, utilization=0.80):
    """SIMPLIFIED energy-limited throughput fixture (HYPOTHETICAL assumptions; it does not replace the operational simulator).
    required power = demand x energy / utilization; energy-limited throughput = available power x utilization / energy.
    Fixture: 12 flights/h, 60 kWh/flight, utilization 0.80 -> 900 kW needed; at 900 kW available: shortfall 0, 12 flights/h; at 600 kW: shortfall 300 kW, 8 flights/h."""
    d, e, u, p = _pos(flights_per_hour, "flights_per_hour"), _pos(kwh_per_flight, "kwh_per_flight"), float(utilization), _pos(available_kw, "available_kw")
    if not 0 < u <= 1 or e <= 0: raise ValueError("utilization must be in (0, 1] and energy per flight positive")
    req = d * e / u; thr = p * u / e
    return dict(label="HYPOTHETICAL simplified fixture (not the operational simulator)", assumptions=dict(demand_flights_per_hour=d, kwh_per_flight=e, utilization=u),
                required_kw=round(req, 3), available_kw=p, shortfall_kw=round(max(0.0, req - p), 3), throughput_flights_per_hour=round(thr, 3), unconstrained_throughput_flights_per_hour=round(thr, 3),
                meets_demand=p + 1e-9 >= req, note="Throughput is shown uncapped (it can exceed demand when power is abundant); it describes what the power can support, not what will happen.")

def daily_energy_kwh(flights_per_day, kwh_per_charge, charging_efficiency=0.9):
    """Grid energy (kWh/day) to recharge after each flight; losses = delivered / efficiency."""
    eff = _pos(charging_efficiency, "charging_efficiency")
    if not 0 < eff <= 1: raise ValueError("charging_efficiency must be in (0, 1]")
    delivered = _pos(flights_per_day, "flights_per_day") * _pos(kwh_per_charge, "kwh_per_charge")
    return {"delivered_kwh": delivered, "grid_kwh": round(delivered / eff, 2), "efficiency": eff, "note": NOTE}

def compare(before, after):
    """Change in aircraft charging peak between two peak_kw results."""
    b, a = before["total_peak_kw"], after["total_peak_kw"]
    return {"before_kw": b, "after_kw": a, "delta_kw": a - b, "percent": None if b == 0 else round((a - b) / b * 100, 1)}

# FDOT AAM Business Plan (Nov 2025). Table "Assumed Power Requirements for 2-Charger Vertiport" (no table number printed), section AAM SYSTEM ELEMENTS,
# printed on the spread marked "21 22" (single page not distinguishable from the text read; PDF index not verified). The rating of each eVTOL charger is NOT stated;
# 350 kW each is our inference from "2 simultaneous = 700 kW". 1 MW sentence: "Power Requirements for Vertiports" subsection, same spread.
REFERENCE_SOURCE = dict(title="Advanced Air Mobility Business Plan: Florida's Aerial Highway Network (FDOT AAM Business Plan; NOT the Land Use Compatibility and Site Approval Guidebook)", publisher="Florida Department of Transportation", date="November 2025",
    table="Assumed Power Requirements for 2-Charger Vertiport", section="AAM SYSTEM ELEMENTS", printed_page="the table sits between the printed spread markers \"19 20\" and \"21 22\"; the single page is not distinguishable from the text",
    url="https://fdotwww.blob.core.windows.net/sitefinity/docs/default-source/aviation/aam/fdot-aam-business-plan-_nov_2025_final.pdf",
    verified="2026-11-28: title page, table title, all nine rows and the 1,223 kW total re-read from the PDF text and the rows re-added (3+30+132+700+5+10+10+135+198 = 1,223). The eVTOL line is 700 kW for two simultaneous chargers; the source states no per-charger rating (350 kW each is our inference). The source says actual needs depend on manufacturer specifications and owner/operator needs.")
FDOT_PLANNING_BASELINE_KW = 1000   # "At least 1 megawatt power supply (and potentially higher) should be planned for vertiports." A planning statement, not a requirement.
ANCILLARY_REFERENCE_KW = dict(airside_lighting=3, landside_lighting=5, hvac=10, building=10)   # same table; example values, not site data
FDOT_REFERENCE = {"airside_lighting": 3, "support_vehicle_L2": 30, "support_vehicle_DCFC": 132, "landside_lighting": 5,
                  "hvac": 10, "building": 10, "car_L2": 135, "car_DCFC": 198}
FDOT_REFERENCE_TOTAL_KW = 1223
def fdot_reference():
    r = peak_kw(2, 350, other_loads_kw=FDOT_REFERENCE); oth = round(sum(FDOT_REFERENCE.values()), 3)
    r["layers"] = dict(charging_demand_kw=r["aircraft_charging_kw"], other_loads_kw=oth, illustrative_facility_demand_kw=r["total_peak_kw"], utility_capacity_kw=None,
                       utility_capacity_status="unknown: only the serving utility can state available capacity; no value is assumed",
                       statement="FDOT Business Plan reference scenario: 700 kW aircraft charging (two simultaneous chargers) + 523 kW other loads = 1,223 kW illustrative facility demand. The 1,223 kW is an example from the document, not a requirement or a site result.")
    return r


def _absent(c, pairs):
    """Name only the inputs that are actually absent, so an entered value is never reported as missing (bug e9: 250 kWh entered, still listed)."""
    names = [label for k, label in pairs if not c.get(k)]
    return " and ".join(names) if names else "nothing further"

def plan(cfg=None):
    """High-level deterministic energy sketch from stated inputs. Every field not supplied stays None with a reason; nothing is invented."""
    c = dict(cfg or {}); allowed = {"chargers", "charger_kw", "simultaneous", "terminal", "reference_ancillary", "ev_l2_kw", "ev_dcfc_kw", "flights_per_day", "kwh_per_charge",
        "efficiency", "grid_mw", "turnaround_min", "operating_hours", "solar_kwp", "peak_sun_hours", "bess_kw", "bess_kwh", "aircraft"}
    bad = set(c) - allowed
    if bad: raise ValueError("unknown energy input: " + ", ".join(sorted(bad)))
    n = int(c.get("chargers", 2)); kw = float(c.get("charger_kw", 350)); n = int(_pos(n, "chargers"))
    if n > 24 or kw > 5000: raise ValueError("chargers must be <= 24 and charger_kw <= 5000")
    other = {}
    if c.get("reference_ancillary"): other.update({k: v for k, v in ANCILLARY_REFERENCE_KW.items()})
    for k, name in (("ev_l2_kw", "ground_vehicle_L2"), ("ev_dcfc_kw", "ground_vehicle_DCFC")):
        if c.get(k): other[name] = _pos(c[k], k)
    pk = peak_kw(n, kw, c.get("simultaneous"), other)
    missing = []
    out = dict(inputs=dict(chargers=n, charger_kw=kw, simultaneous=pk["simultaneous_chargers"], aircraft=c.get("aircraft") or None), peak=pk, power_vs_energy="kW is instantaneous power; kWh is energy over time. Peak kW below is NOT daily kWh.")
    out["fdot_planning_baseline"] = dict(kw=FDOT_PLANNING_BASELINE_KW, exceeds=pk["total_peak_kw"] > FDOT_PLANNING_BASELINE_KW,
        meaning="FDOT's plan says at least 1 MW (and potentially higher) should be planned for vertiports. A planning statement, not a requirement and not a utility determination.", source=REFERENCE_SOURCE["title"] + ", " + REFERENCE_SOURCE["date"])
    if c.get("flights_per_day") and c.get("kwh_per_charge"):
        out["daily_energy"] = daily_energy_kwh(c["flights_per_day"], c["kwh_per_charge"], c.get("efficiency", 0.9))
    else: out["daily_energy"] = None; missing.append("daily energy (kWh): needs " + _absent(c, (("flights_per_day", "flights per day"), ("kwh_per_charge", "kWh per charge for a specific aircraft"))) + "; none assumed")
    if c.get("turnaround_min") and c.get("operating_hours"):
        slots = int(pk["simultaneous_chargers"] * _pos(c["operating_hours"], "operating_hours") * 60 // _pos(c["turnaround_min"], "turnaround_min"))
        out["charging_capacity"] = dict(charge_events_per_day=slots, basis="simultaneous chargers x operating minutes / turnaround minutes; ignores queueing, aircraft availability and grid limits")
    else: out["charging_capacity"] = None; missing.append("charging capacity: needs " + _absent(c, (("turnaround_min", "turnaround minutes"), ("operating_hours", "operating hours"))))
    if c.get("solar_kwp") and c.get("peak_sun_hours"):
        out["solar"] = dict(nameplate_kwp=_pos(c["solar_kwp"], "solar_kwp"), kwh_per_day=round(c["solar_kwp"] * c["peak_sun_hours"] * 0.8, 1), basis="kWp x peak sun hours (user-supplied) x 0.8 system factor (stated assumption). Not a PVWatts/NSRDB result.")
    else: out["solar"] = None; missing.append("solar generation: needs " + _absent(c, (("solar_kwp", "kWp"), ("peak_sun_hours", "site peak sun hours"))) + "; no irradiance dataset is loaded")
    if c.get("bess_kw") and c.get("bess_kwh"):
        sh = min(_pos(c["bess_kw"], "bess_kw"), pk["total_peak_kw"]); out["battery_storage"] = dict(power_kw=c["bess_kw"], energy_kwh=c["bess_kwh"], offsettable_peak_kw_upper_bound=sh, hours_at_that_power=round(c["bess_kwh"] / sh, 2) if sh else None,
            basis="upper bound if fully charged before the peak; real reduction depends on the schedule, which is not modelled")
    else: out["battery_storage"] = None; missing.append("battery storage effect: needs " + _absent(c, (("bess_kw", "storage power (kW)"), ("bess_kwh", "energy (kWh)"))))
    if c.get("grid_mw") is not None and c.get("grid_mw") != "":
        out["balance"] = balance(n, kw, _pos(c["grid_mw"], "grid_mw") * 1000, c.get("bess_kw") or 0.0, c.get("kwh_per_charge"), c.get("simultaneous"))
    out["missing"] = missing
    out["grid"] = dict(status="not_verified", statement="Estimated demand only. Public maps of lines and substations do not show available capacity; the serving utility determines capacity and connection. A nearby substation does not show sufficient capacity.")
    out["stakeholders"] = [
        dict(name="Electric utility provider", basis="hypothesis", topics=[f"Service request for an estimated peak of {pk['total_peak_kw']:,.0f} kW ({pk['total_peak_mw']} MW) at the stated assumptions", "Available capacity and upgrade timeline at the site", "Transformer and metering arrangements; whether storage or load management could reduce the requested peak"]),
        dict(name="Aircraft manufacturer / operator", basis="hypothesis", topics=[f"Which aircraft accept a {kw:,.0f} kW charger, and with which connector/standard", "Per-charge energy and turnaround for the intended aircraft", "Operator charging schedule (drives simultaneity)"]),
        dict(name="Fire / emergency services", basis="hypothesis", topics=["Lithium-ion battery incident protocols for charging and storage areas"])]
    out["note"] = NOTE; out["source"] = REFERENCE_SOURCE
    return out

def to_markdown(r):
    p = r["peak"]; L = ["## Estimated electricity demand (deterministic arithmetic, not verified capacity)", "",
        f"- Aircraft chargers: {r['inputs']['chargers']} x {r['inputs']['charger_kw']:,.0f} kW, {r['inputs']['simultaneous']} simultaneous = {p['aircraft_charging_kw']:,.0f} kW",
        f"- Other counted loads: " + (", ".join(f"{k} {v:,.0f} kW" for k, v in p["other_loads_kw"].items()) or "none entered"),
        f"- **Estimated peak: {p['total_peak_kw']:,.0f} kW ({p['total_peak_mw']} MW)**, assuming everything counted peaks at once",
        f"- FDOT planning baseline (at least 1 MW, {r['fdot_planning_baseline']['source']}): {'exceeded' if r['fdot_planning_baseline']['exceeds'] else 'not exceeded'} by this estimate. A planning statement, not a requirement."]
    if r["daily_energy"]: L.append(f"- Daily energy: {r['daily_energy']['delivered_kwh']:,.0f} kWh delivered, about {r['daily_energy']['grid_kwh']:,.0f} kWh from the grid at {r['daily_energy']['efficiency']:.0%} efficiency")
    for k, t in (("charging_capacity", "Charging capacity"), ("solar", "Solar"), ("battery_storage", "Battery storage")):
        if r[k]: L.append(f"- {t}: " + "; ".join(f"{a} {b}" for a, b in r[k].items()))
    L += ["", "**Not calculated (missing inputs):**"] + [f"- {m}" for m in r["missing"]] + ["", "**Contextual stakeholders to consult (investigation topics, not participants):**"]
    for s in r["stakeholders"]: L.append(f"- {s['name']}: " + "; ".join(s["topics"]))
    L += ["", f"{r['grid']['statement']}", "", f"Reference scenario: {r['source']['title']} ({r['source']['date']}), table \"{r['source']['table']}\", section {r['source']['section']}, {r['source']['printed_page']}. {r['source']['verified']}."]
    return "\n".join(L)

def to_html(r):
    import html
    return "<section class='energy'>" + "".join(f"<p>{html.escape(l[2:] if l.startswith('- ') else l).replace('**','')}</p>" if not l.startswith("## ") else f"<h2>{html.escape(l[3:])}</h2>" for l in to_markdown(r).split("\n") if l.strip()) + "</section>"
