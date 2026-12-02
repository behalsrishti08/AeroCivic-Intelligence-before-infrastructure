"""SunTrax research-campaign reading of a plain-language question. PURE and deterministic: parameters come ONLY from the question text; the energy balance is the existing
simplified fixture (lab.energy.throughput_fixture). Verified facility facts are limited to what SunTrax's public pages state (captured 2026-12-02); everything else is a labelled hypothesis or a research gap."""
import re
from . import energy as EN

SOURCES = {"research": "https://suntraxfl.com/suntrax-air/research-areas/", "infrastructure": "https://suntraxfl.com/suntrax-air/next-generation-infrastructure/", "eipp": "https://suntraxfl.com/suntrax-air/eipp/"}
VERIFIED = [  # (statement, source key): only what the public pages state
    ("FDOT identified five priority research areas: airspace integration, air traffic control integration, cyber security, equipment and technology testing, and pilot/maintainer training and workforce.", "research"),
    ("Infrastructure named: an AAM aerial test track (about one mile), multiple vertiports (an elevated vertiport is planned), brand-agnostic high-speed charging stations with 100 ft x 100 ft charging pads, a turf runway, test aprons and maintenance hangars.", "infrastructure"),
    ("Florida (FDOT) was selected in March 2026 as one of eight applicants for the federal eVTOL and AAM Integration Pilot Program (eIPP).", "eipp")]
NOT_STATED = ["Available electrical power or grid capacity (the infrastructure page does not mention power supply)", "Charging power ratings for the charging stations", "Number, size or completion date of vertiports", "Any approved experiment, traffic demand or operating limit"]
NOT_MODELLED = ["Air traffic control integration", "Airspace integration", "Cyber security", "Pilot and maintainer training", "Battery storage (not modelled in the simplified fixture)", "Air-ground co-simulation", "Separate charging stands (documented model limitation; proposed experiment E1)"]
_N = r"(\d+(?:\.\d+)?)"

def applies(q): return bool(re.search(r"sun\s?trax", q or "", re.I))

def from_question(q):
    if not applies(q): return None
    fl = re.search(_N + r"\s*flights?\s*(?:per|/|an?)\s*hour", q, re.I); kwh = re.search(_N + r"\s*kwh", q, re.I); ut = re.search(_N + r"\s*%", q)
    kws = [float(m.group(1)) for m in re.finditer(_N + r"\s*kw\b", q, re.I)]
    if not (fl and kwh and ut and len(kws) >= 2):
        return dict(kind="suntrax_mission", status="needs_inputs", location=dict(name="SunTrax", lat=28.10376, lon=-81.88522, basis="named in the question"), verified=[dict(text=t, source=SOURCES[s]) for t, s in VERIFIED],
                    headline="SunTrax recognised as the mission location. To calculate an energy balance, state flights per hour, kWh per flight, charging utilization (%) and the available power before and after the drop (kW); none is assumed.",
                    not_stated=NOT_STATED, not_modelled=NOT_MODELLED)
    d, e, u, p0, p1 = float(fl.group(1)), float(kwh.group(1)), float(ut.group(1)) / 100.0, kws[0], kws[1]
    base, low = EN.throughput_fixture(p0, d, e, u), EN.throughput_fixture(p1, d, e, u)
    pct = lambda r: round(100 * (1 - r["throughput_flights_per_hour"] / d)) if r["throughput_flights_per_hour"] < d else 0
    head = (f"With the hypothetical inputs you gave, {d:g} flights/h needs {base['required_kw']:g} kW. At {p0:g} kW there is no energy shortfall; at {p1:g} kW the shortfall is {low['shortfall_kw']:g} kW and the power supports about {low['throughput_flights_per_hour']:g} flights/h ({pct(low)}% below demand)."
            if low["shortfall_kw"] > 0 else f"With the hypothetical inputs you gave, {d:g} flights/h needs {base['required_kw']:g} kW, and {p1:g} kW still covers it.")
    short = low["shortfall_kw"] > 0
    alts = [dict(option="Add landing pads", effect="Does not change the energy balance in this simplified model. Whether pads limit throughput is a separate question for the full simulator (Investigate), which models pads, chargers and power together."),
            dict(option="Increase charging capacity / available power", effect=(f"The only lever that raises the energy-limited rate: it needs about {low['required_kw']:g} kW available. Whether SunTrax can supply that is not stated in any verified source, so it is an open question for the utility and facility owner." if short else "Not needed for the energy balance at the stated power.")),
            dict(option="Change aircraft scheduling", effect=(f"Cannot create energy. Lowering demand to about {low['throughput_flights_per_hour']:g} flights/h matches supply; spreading flights helps peaks, which this average-power fixture does not model." if short else "Not needed for the energy balance at the stated power."))]
    return dict(kind="suntrax_mission", status="calculated", location=dict(name="SunTrax", lat=28.10376, lon=-81.88522, basis="named in the question; Polk County"),
                objectives=["Evaluate simultaneous electric aircraft operations", "Evaluate high-speed charging", "Inform future vertiport capacity"],
                scenario=dict(flights_per_hour=d, kwh_per_flight=e, utilization=u, available_kw=p0, reduced_kw=p1, input_class="hypothetical, from your question"),
                energy_balance=dict(at_available=base, at_reduced=low), headline=head, alternatives=alts, shortfall=short,
                next_investigation=("Confirm the real available power at the SunTrax service point (experiment E6/E2), then run the full simulation at the reduced power to see whether pads or chargers bind first." if short else "Run the full simulation to check pads and chargers."),
                verified=[dict(text=t, source=SOURCES[s]) for t, s in VERIFIED], not_stated=NOT_STATED, not_modelled=NOT_MODELLED,
                determination="Simplified fixture arithmetic on hypothetical inputs from the question. Not a SunTrax capacity statement, demand forecast, safety conclusion or recommendation to build.")
