"""Developer-facing findings: for each significant fact, what we found, why it matters, what it could affect, what to do next, who to coordinate with (with prepared questions),
and what is known versus not. Deterministic: facts come from tools and datasets, narrative comes from authored templates whose claims are labelled documented / hypothesis / unknown.
No risk scores, no costs, no durations and no approval predictions. Priority uses the transparent rules in RULES. Offline; no model call."""
import math
DOMAINS = ["FAA airspace and obstacles", "Zoning and land use", "Electricity and charging", "Approvals", "Stakeholder coordination", "Environmental conditions", "Emergency response and safety",
           "Transportation and accessibility", "Construction, materials and labor", "Procurement and infrastructure", "Commercial feasibility"]
RULES = ["1. Findings tied to a documented bottleneck (a source says it commonly delays projects) come first.",
         "2. Then findings touched by the change you just made (pads, chargers, terminal, aircraft, location).",
         "3. Then findings where this location's data shows something to look at (obstacle records, flood or wetland mapping, no captured local code).",
         "4. Then findings with more unanswered questions.",
         "5. Ties keep a fixed domain order. There is no numeric score."]
FDOT_BASE_KW = 1000
def _kind(label, value, kind, note=""): return dict(label=label, value=value, kind=kind, note=note)
def _imp(area, text, basis="hypothesis", src=None): return dict(area=area, text=text, basis=basis, src=src)
def _hav(lat1, lon1, lat2, lon2):
    p = math.pi / 180; a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2; return 12742000 * math.asin(math.sqrt(a))
def obstacle_facts(loc, radius_m=3000):
    """Deterministic read of the FAA DOF cache: counts by verification status, nearest, tallest, distances. A record is not a survey; absence is not clearance."""
    from . import dof as DOF
    r = DOF.query(loc["lat"], loc["lon"], radius_m=radius_m, limit=2000)
    if r is None: return dict(status="not_loaded")
    hits = r["hits"]; ver = [h for h in hits if str(h.get("status")).lower().startswith(("verified", "o"))]; tall = sorted(hits, key=lambda h: -(h["agl_ft"] or 0)); near = sorted(hits, key=lambda h: h["distance_m"])
    w = lambda m: sum(1 for h in hits if h["distance_m"] <= m)
    slim = lambda h: {k: h.get(k) for k in ("number", "type", "agl_ft", "amsl_ft", "status", "distance_m", "lighting", "vertical_accuracy")}
    return dict(status="ok" if hits else "none_at_point", radius_m=radius_m, count=len(hits), verified=len(ver), unverified=len(hits) - len(ver), within_500=w(500), within_1000=w(1000), vintage=r["vintage"], tallest=slim(tall[0]) if tall else None, nearest=slim(near[0]) if near else None,
                types=sorted({h["type"] for h in hits if h.get("type")})[:6])
def _cite(cons, ids):
    out = []
    for c in cons:
        if c["id"] in ids: out += [dict(src=e["src"], where=e["where"], title=e["title"], tier=e["tier"], says=e["says"], url=e.get("url")) for e in c["evidence"]]
    seen = set(); res = []
    for e in out:
        k = (e["src"], e["where"])
        if k not in seen: seen.add(k); res.append(e)
    return res
def build(pk, facts=None, energy=None, brief_summary=None, touched=None, ob=None, prior_jur=None):
    """pk: a planning packet (already built). facts: whitelisted map-service values from the client. energy: result of lab.energy.plan. touched: ids touched by a change."""
    facts = facts or {}; touched = touched or set(); asm = pk["scenario"]["assumptions"]; loc = pk["scenario"]["location"]; inv = {x["id"]: x for x in pk["investigate"]}; jur = pk["jurisdiction"]
    reg = {c["id"]: c for c in pk["contacts"]}; pq = pk["prepared_questions"]; bott = {b["id"]: b for b in pk["delays"]["documented_bottlenecks"]}
    pads, ch, term, ac = asm["pads"], asm["charging_units"], asm["terminal"], asm.get("aircraft_class", "generic eVTOL")
    out = []
    def add(i, dom, title, headline, why, discovered, affects, steps, orgs, extra_q, known, cons, flags, extra_ev=None, down=None):
        ev = _cite(list(inv.values()), cons) + (extra_ev or [])
        qs = []
        for o in orgs:
            for q in (extra_q or {}).get(o, []): qs.append(dict(org=o, org_name=(reg.get(o) or {}).get("name") or ORG_FALLBACK.get(o, o), q=q, kind="specific to this finding"))
            for q in pq.get(o, []):
                if set(q.get("considerations", [])) & set(cons): qs.append(dict(org=o, org_name=(reg.get(o) or {}).get("name") or o, q=q["q"], kind="from planning map"))
        miss = known.get("missing", []) + [u for c in cons if c in inv for u in inv[c]["unknowns"]]
        bn = [b for c in cons for b in ([bott[c]] if c in bott else [])]
        why_rank = []
        if bn: why_rank.append("documented bottleneck: " + ", ".join(b["title"] for b in bn))
        tch = sorted(set(cons) & touched)
        if tch: why_rank.append("touched by your change: " + ", ".join(inv[c]["title"] for c in tch if c in inv))
        if flags: why_rank += flags
        if miss: why_rank.append(f"{len(set(miss))} open questions")
        out.append(dict(id=i, domain=dom, title=title, headline=headline, discovered=discovered, why=why, affects=affects, next_steps=steps, coordinate=[dict(org=o, name=(reg.get(o) or {}).get("name") or ORG_FALLBACK.get(o, o), contact_path=(reg.get(o) or {}).get("contact_path") or ORG_FALLBACK_PATH.get(o, "")) for o in orgs],
                        questions=qs, known=dict(documented=[e["says"] for e in ev][:4], data=[f"{d['label']}: {d['value']}" for d in discovered if d["kind"] == "dataset"], calculated=[f"{d['label']}: {d['value']}" for d in discovered if d["kind"] == "calculation"],
                        assumed=[f"{d['label']}: {d['value']}" for d in discovered if d["kind"] == "assumption"], implications=[a["text"] for a in affects if a["basis"] == "hypothesis"], missing=sorted(set(miss))),
                        evidence=ev, depends_on=dict(considerations=cons, downstream=down or []), bottlenecks=[b["title"] for b in bn], priority_inputs=dict(bottleneck=bool(bn), touched=bool(tch), location_signal=bool(flags), open_questions=len(set(miss))), priority_reasons=why_rank))
    # ---- 1. FAA obstacles and airspace
    if loc:
        o = ob if ob is not None else obstacle_facts(loc)
        d = [_kind("Location", f"{loc['lat']}, {loc['lon']} (conceptual point you chose, not a surveyed pad position)", "assumption"), _kind("Pads in the proposal", pads, "assumption"), _kind("Aircraft class", ac, "assumption")]
        flags = []
        if o["status"] == "ok":
            t, n = o["tallest"], o["nearest"]; d += [_kind("Search radius", f"{o['radius_m']} m around that point", "calculation"), _kind("Records found", f"{o['count']} FAA-recorded obstacles ({o['verified']} verified, {o['unverified']} unverified)", "dataset"),
                _kind("Within 500 m / 1,000 m", f"{o['within_500']} / {o['within_1000']}", "calculation"), _kind("Tallest record", f"{t['agl_ft']} ft above ground ({t['amsl_ft']} ft above sea level), {t['distance_m']} m away, {t['type']}, status {t['status']}, vertical accuracy {t['vertical_accuracy']}", "dataset"),
                _kind("Nearest record", f"{n['distance_m']} m away, {n['agl_ft']} ft above ground, {n['type']}, status {n['status']}", "dataset"), _kind("Data vintage", o["vintage"]["data_currency"].replace("CURRENCY DATE = ", "") + " (the file's currency date; newer construction may not be listed)", "dataset")]
            head = f"{o['count']} FAA-recorded obstacles within {o['radius_m']} m; tallest {t['agl_ft']} ft above ground at {t['distance_m']} m; {o['unverified']} of the {o['count']} are unverified records."; flags.append(f"{o['count']} obstacle records near this location")
        elif o["status"] == "none_at_point": d.append(_kind("Records found", f"none within {o['radius_m']} m in the FAA file (a data result, not clearance)", "dataset")); head = f"No FAA-recorded obstacles within {o['radius_m']} m in the local file. That is a data result, not an all-clear."
        else: d.append(_kind("FAA obstacle file", "not available in this environment", "unknown")); head = "The FAA obstacle file is not available here, so obstacles are an open gap, not an all-clear."
        if facts.get("airspace_summary"): d.append(_kind("Charted airspace at the point", facts["airspace_summary"], "dataset"))   # surface class first, higher floors with their altitude, Class A never presented as the site's airspace (bug e5)
        elif facts.get("airspace_class"): d.append(_kind("Controlled airspace at the surface", f"Class {facts['airspace_class']}" + (f" ({facts['airspace_name']})" if facts.get("airspace_name") else "") + " per the FAA map service as returned", "dataset"))
        if facts.get("elevation_m") is not None: d.append(_kind("Ground elevation", f"about {facts['elevation_m']} m (USGS 3DEP at the point)", "dataset"))
        add("faa-obstacles", DOMAINS[0], "Nearby FAA-recorded obstacles and airspace", head,
            "FAA's vertiport guidance uses approach and departure paths to identify the objects that need notice to, and evaluation by, the FAA, and defines an obstruction by reference to the Part 77 surfaces. Nearby tall structures are therefore one of the first things an aviation reviewer will look at when you place a pad and choose its approach directions. A record in this file is only a place to start looking.",
            d, [_imp("Facility placement and orientation", "Where the pad sits and which directions it uses for approach and departure may need to change if a recorded obstacle lies near those directions. Whether any record actually matters needs the analysis below."),
                _imp("Approach/departure assessment", "The FAA reviews the paths and the objects near them; the scope of that review depends on your pad coordinates and elevations, which this tool does not have.", "documented", "EB p11"),
                _imp("Pad and safety-area design", "EB 105A expects the landing area to be above any obstacle in the safety area that cannot be removed.", "documented", "EB p23"),
                _imp("Timeline", "FAA says vertiport airspace reviews are running longer than its roughly 90-working-day goal; no actual duration for a Florida project was found, so none is estimated here.", "documented", "FAAINF"),
                _imp("Operations", "Obstacle positions could constrain approach directions or aircraft performance margins; this depends on the aircraft manufacturer's data we do not have.")],
            ["Replace the conceptual point with the real parcel and pad coordinates and elevations.", "Decide candidate approach and departure directions with the aircraft operator or manufacturer.", "List the records that lie near those directions and check each unverified (U) record by survey or the FAA's own data.",
             "Check for taller or newer structures than the file lists (cranes, new towers, buildings under construction).", "Ask the FAA Airports District Office how it wants the notice filed (off-airport or on-airport) and what it needs from you.", "If a public-use airport is nearby, ask its sponsor about airport land-use zoning and its own obstruction surfaces."],
            ["faa_adoro", "fdot_aviation", "airport_sponsor", "oem_operator"],
            {"faa_adoro": ["The FAA obstacle file lists records near our conceptual point (tallest and nearest shown above). Which of them, if any, would you expect to examine for a pad here, and what survey accuracy do you need?", "What information do you need from us (pad coordinates, elevations, approach directions, aircraft class) to start your review?"],
             "oem_operator": [f"For a {ac} aircraft, what approach and departure paths and performance margins should we plan around so we know which nearby objects matter?"], "airport_sponsor": ["Are there airport zoning or obstruction surfaces that cover this parcel, and would our pads need coordination with the airport?"]},
            dict(missing=["Pad coordinates and elevations (the point is conceptual)", "Approach and departure directions", "Part 77 evaluation by the FAA (not performed here and not implied)", "Survey data for unverified records and anything newer than the file", "Aircraft performance data"]),
            ["obstacles-airspace", "faa-airspace-notice", "design-criteria", "surrounding-uses"], flags, down=["faa-airspace-notice", "fdot-site-approval", "m:construction"], extra_ev=[dict(src="EB", where="PDF p11", title="FAA EB 105A", tier="corpus_primary", says="Approach/departure paths are used to identify the objects where notice to and evaluation by the FAA is required; obstruction is defined by reference to Part 77 surfaces.", url=None),
            dict(src="EB", where="PDF p23", title="FAA EB 105A", tier="corpus_primary", says="The landing area should be above the level of any obstacle in the Safety Area that cannot be removed.", url=None)])
    # ---- 2. Zoning
    bs = brief_summary or {}; cap = bs.get("captured_pages", 0)
    d = [_kind("Jurisdiction used", f"{jur} ({pk['scenario'].get('jurisdiction_basis', 'resolved from the location or chosen by you')})", "dataset"), _kind("Captured pages of this jurisdiction's code", cap if brief_summary else "not computed", "dataset"), _kind("Terminal included", term, "assumption"), _kind("Pads", pads, "assumption")]
    nocode = bool(brief_summary) and cap == 0
    add("zoning-local-code", DOMAINS[1], "Local zoning and land-use rules", (f"We hold no code text for {jur}, so whether a vertiport is allowed there is unanswered." if nocode else f"{cap} captured code pages for {jur}; coverage is partial, so some provisions are still unread.") + " AeroCivic does not substitute another jurisdiction's rules.",
        "FDOT's site approval needs a local zoning determination, so zoning is an input to the state step, not a parallel nicety. If the code does not allow, or does not yet address, this use, the path may need a text amendment, conditional use or variance, each with its own public process.",
        d, [_imp("Approvals and timeline", "FDOT's application lists local zoning/land-use evidence as an input; a late or contested local decision can hold the state step.", "documented", "GB p21-22"), _imp("Design", "Height, setback, noise and hours limits in the local code, which we have not read for this place, could change pad count or placement."),
            _imp("Community process", "Public hearings are part of many local approvals; the one West Palm Beach case we found drew community concerns, but one hearing is not a pattern.", "documented", "BISNOW"), _imp("Law currency", "Florida's 2026 siting-code ideas appear only as draft text in what we read; whether any became law needs the enrolled text.", "unknown")],
        ["Obtain the current land development code and comprehensive plan for this parcel from the planning department.", "Ask for a pre-application meeting before drafting anything.", "Check for an airport overlay or Chapter 333 airport zoning on or near the parcel.", "Read the enrolled text of HB 1093 (2026) for any siting or preemption provisions."],
        ["local_planning", "fdot_aviation"], {"local_planning": [f"Is a vertiport or heliport use addressed in {jur}'s code today, and if not, which process would apply to a proposal with {pads} pad(s) and {'a passenger terminal' if term else 'no passenger terminal'}?"]},
        dict(missing=[f"Code text for {jur}" if nocode else "Provisions not yet captured", "Whether the jurisdiction amended its code for vertiports since 2024"]), ["zoning-land-use", "surrounding-uses", "law-currency", "public-engagement"], ["no captured local code"] if nocode else [], down=["fdot-site-approval", "m:construction"])
    # ---- 3. Electricity
    if ch > 0 or energy:
        ck = energy["peak"]["aircraft_charging_kw"] if energy else None; tot = energy["peak"]["total_peak_kw"] if energy else None; ckw = energy["inputs"]["charger_kw"] if energy else 350; n = energy["inputs"]["chargers"] if energy else ch
        other = (tot - ck) if energy else 0; pk_kw = ck
        d = [_kind("Charging units", n, "assumption"), _kind("Power per charger", f"{ckw} kW (an assumption; confirm with the aircraft manufacturer)", "assumption"),
             _kind("Aircraft charging demand (charging only)", f"{ck:,.0f} kW if all {n} charge at once" if ck is not None else f"{n} x {ckw} kW = {n*ckw:,} kW if all charge at once", "calculation"),
             _kind("Total facility demand (charging plus other counted loads)", (f"{tot:,.0f} kW" + (f" ({other:,.0f} kW of other loads you added)" if other else " (no other loads counted, so equal to charging only)")) if energy else "not computed", "calculation"),
             _kind("FDOT planning figure", "at least 1 MW per vertiport (a planning statement, not a requirement)", "dataset"), _kind("Serving utility and its available capacity", "unknown; no value assumed anywhere in AeroCivic", "unknown")]
        add("electricity-charging", DOMAINS[2], "Electricity and charging", f"About {pk_kw:,.0f} kW of aircraft charging demand (charging only) if all {n} charger(s) run at once; whether the grid can serve it, and when, is unknown." if pk_kw is not None else f"{n} charger(s) at {ckw} kW would draw {n*ckw:,} kW if all run at once; grid capacity is unknown.",
            "Charging load is usually the largest single driver of utility work. FDOT's guidebook says utility supply can take several years depending on the site, and FAA advises starting the utility conversation early and pursuing electrical permits in parallel with the rest. Decisions about chargers and phasing made now change what you ask the utility for.",
            d, [_imp("Utility service and design", "Service voltage, transformer and switchgear sizing and on-site space follow from the load; a larger load could mean larger upgrades. Scope is unknown until the utility responds."), _imp("Timeline", "FDOT's guidebook says supply can take several years depending on the site. No duration for a specific Florida utility was found; none is estimated.", "documented", "GB p18"),
                _imp("Costs", "Upgrade and connection costs depend on the utility's study; no Florida figure was found and none is estimated.", "unknown"), _imp("Procurement", "Equipment such as substations and charging hardware may be long-lead items; industry commentary mentions this, lead times are unknown.", "hypothesis", "ML"),
                _imp("Resilience and operations", "Whether chargers keep working in outages depends on backup or storage choices not yet made.", "hypothesis")],
            ["Identify the serving utility for the parcel and ask for its interconnection or large-load process.", "Submit an early load inquiry with chargers, kW per charger and expected simultaneity.", "Ask the aircraft manufacturer which charger standard and rating the aircraft accepts.", "Compare phased options (fewer chargers first, battery storage) against the full load, and ask the utility how each would be treated.", "Plan the electrical permit with the building department in parallel."],
            ["utility", "oem_operator", "local_building_fire", "site_owner"],
            {"utility": [f"For a site needing about {pk_kw:,.0f} kW of aircraft charging load ({n} chargers) plus ancillary load, what service voltage, capacity and study process apply at this parcel, and what do you need from us to start?" if pk_kw is not None else f"For {n} chargers at {ckw} kW, what service and study process apply at this parcel?", "Is there a queue or load-size threshold that changes the process, and can load be phased?"], "oem_operator": [f"Which charger rating and connector standard do your aircraft accept, and how many aircraft would charge at once at a {pads}-pad site?"]},
            dict(missing=["Which utility serves the parcel and its capacity", "Interconnection scope, cost and queue time", "Charger lead times", "Concurrent charging pattern (flights per day)"]), ["utility-interconnection", "charging-standards-permits", "onsite-storage", "power-continuity"], [], down=["m:construction", "m:operations"])
    # ---- 4. Approvals
    add("approvals-sequence", DOMAINS[3], "Approvals and what must happen first", "Documented order: local zoning, site control and FAA notice feed the FDOT site approval, which precedes construction; utility and permitting activities may start in parallel.",
        "Delays usually come from a missing input, not from the last step. The documented chain shows which inputs the FDOT application needs, so you can start the slowest conversations first and avoid discovering a missing prerequisite late.",
        [_kind("Gate 1 (start first)", ", ".join(inv[i]["title"] for g in pk["sequence"]["gates"][:1] for i in g["items"] if i in inv), "document"), _kind("Then", " → ".join(", ".join((inv[i]["title"] if i in inv else i) for i in g["items"]) for g in pk["sequence"]["gates"][1:]), "document"),
         _kind("FAA review", "FAA says reviews are running longer than its roughly 90-working-day goal (page updated 2026-10-23)", "dataset"), _kind("Actual Florida durations", "none found; none estimated", "unknown")],
        [_imp("Schedule", "A missing input (ownership proof, zoning determination, FAA paperwork) stalls the FDOT step.", "documented", "GB p27"), _imp("Construction", "Construction follows FDOT site approval and local building permits in the documented order.", "documented", "GB p27-29"), _imp("Design changes", "Changing pads or chargers re-opens the FAA, utility and permit items they touch (see the dependency map).", "hypothesis")],
        ["Start site control, zoning and FAA conversations first, and the utility inquiry in parallel.", "Confirm with FDOT the current application checklist and which approvals it wants before it will review.", "Write down who owns each input and what they need from you.", "Re-check the map after every change to pads or chargers."],
        ["fdot_aviation", "faa_adoro", "local_planning", "local_building_fire"], {"fdot_aviation": ["Which supporting documents will you require for a private-use vertiport like this, and in what order do you expect them to be ready?"]},
        dict(missing=["Current FDOT checklist and timelines", "Local permit sequence for this jurisdiction"]), ["fdot-site-approval", "faa-airspace-notice", "local-building-permits", "approval-ordering"], [], down=["fdot-site-approval", "m:construction", "m:operations"])
    # ---- 5. Environmental
    fz, wc = facts.get("flood_zone"), facts.get("wetlands_count"); d = []; flags = []
    if fz: d.append(_kind("FEMA flood zone at the point", f"Zone {fz} per the FEMA map service as returned (a point result, not the whole site)", "dataset")); sfha = str(fz).upper().startswith(("A", "V"))
    else: sfha = False; d.append(_kind("FEMA flood zone", "not returned for this point", "unknown"))
    if wc is not None: d.append(_kind("Mapped wetlands in range", f"{wc} National Wetlands Inventory feature(s) (a map layer, not a delineation)", "dataset"))
    else: d.append(_kind("Mapped wetlands", "not returned", "unknown"))
    if sfha: flags.append(f"flood zone {fz} (starts with A or V)")
    if wc: flags.append(f"{wc} mapped wetland feature(s)")
    add("environment-flood-wetlands", DOMAINS[5], "Flood, wetlands, stormwater and storms", ("Mapped flood zone %s and %s wetland feature(s) near the point." % (fz or "unknown", wc if wc is not None else "unknown")) + (" Zones beginning with A or V are FEMA special flood hazard areas, so ask the floodplain administrator what that means for this parcel." if sfha else ""),
        "Water decides where equipment can sit and what permits you need. Florida's Environmental Resource Permit program covers stormwater and wetlands, flood zones can set minimum building elevations and insurance terms, and hurricanes are named as a hazard for charging equipment in FDOT's plan.",
        d, [_imp("Design and construction", "Site layout, pad and equipment elevation, drainage and foundations could change if the parcel has wetlands or lies in a flood zone; the extent is unknown until delineation and an engineer's review."), _imp("Approvals and timeline", "Wetland or stormwater permits may be needed from the water management district or DEP and could run in parallel with other permits.", "documented", "ERP"),
            _imp("Costs and materials", "Flood- and storm-resistant design can change materials and costs; no figure is available or estimated.", "unknown"), _imp("Insurance and operations", "Flood and hurricane exposure may affect insurability and the ability to operate after a storm.", "hypothesis"), _imp("Hazards named by FDOT", "Hurricanes and flooding appear among the natural hazards considered for vertiport energy systems.", "documented", "BP p13")],
        ["Pull the FEMA flood map panel and base flood elevation for the actual parcel.", "Have a qualified professional delineate wetlands if mapping shows any near the pad or equipment.", "Ask the water management district whether an Environmental Resource Permit pre-application meeting is advisable.", "Ask your engineer for storm and flood design criteria for charging and electrical equipment.", "Ask your insurance broker how the flood zone affects coverage."],
        ["wmd_dep", "local_building_fire", "insurer_broker", "utility"], {"wmd_dep": ["Given the mapped wetlands and flood conditions near this parcel, which environmental resource permits would a vertiport of this footprint likely need to discuss, and what should we bring to a pre-application meeting?"], "local_building_fire": ["What minimum finished-floor or equipment elevation applies to this parcel, and does it apply to charging equipment?"]},
        dict(missing=["Parcel-level flood data and base flood elevation", "Wetland delineation", "Stormwater design", "Storm-hardening criteria", "Flood data are shown as a point result"]), ["wetlands-stormwater", "hurricane-flood", "federal-environmental-review", "power-continuity", "noise-compatibility"], flags, down=["m:construction"])
    # ---- 6. Safety
    add("safety-battery-fire", DOMAINS[6], "Emergency response and fire safety", f"{ch} charging unit(s) and {pads} pad(s) introduce battery-fire and emergency-access questions that the local fire authority will want answered early.",
        "Large lithium-ion charging systems create fire and thermal hazards, FAA's vertiport brief has fire-protection provisions, and FDOT's guidebook points to emergency response planning. Fire and emergency access are usually settled with local officials, not by the developer alone.",
        [_kind("Charging units", ch, "assumption"), _kind("Pads", pads, "assumption"), _kind("Terminal included", term, "assumption"), _kind("Local fire code and response capability for this parcel", "unknown", "unknown")],
        [_imp("Design", "Separation distances, fire protection systems and access routes may shape site layout.", "hypothesis"), _imp("Approvals", "Fire and building officials review permits; their requirements for aircraft charging are not captured here.", "documented", "GB p29"), _imp("Operations", "An emergency response plan and responder familiarity with aircraft batteries may be needed.", "hypothesis"),
            _imp("Insurance", "Underwriters may ask for fire-safety evidence.", "hypothesis", "WTW"), _imp("Costs", "Not estimated.", "unknown")],
        ["Request an early meeting with the fire marshal and the responding fire department.", "Ask which codes they will apply to aircraft charging and any on-site battery storage.", "Ask the aircraft manufacturer for hazard and emergency-response documentation.", "Include responders in the site layout review before design freeze."],
        ["emergency_services", "local_building_fire", "oem_operator", "insurer_broker"], {"emergency_services": [f"For a site with {ch} aircraft charging units, what response capability, water supply and access do you expect, and what training would you want on aircraft batteries?"]},
        dict(missing=["Local fire code treatment of aircraft charging", "Response times and capability for the parcel"]), ["battery-fire-response", "downwash-ground-risk", "site-hazard-analysis", "local-building-permits"], [], down=["local-building-permits", "m:construction"])
    # ---- 7. Transportation
    rd = facts.get("road"); aadt = facts.get("aadt"); d = [_kind("Nearest mapped road", rd or "not returned", "dataset" if rd else "unknown"), _kind("FDOT traffic count (AADT)", (f"{aadt:,}" + (f" ({facts['aadt_year']})" if facts.get("aadt_year") else "")) if aadt else "not returned", "dataset" if aadt else "unknown"), _kind("Passenger terminal included", term, "assumption")]
    add("transport-access", DOMAINS[7], "Ground access and transportation", (f"Nearest mapped road {rd}" + (f" carries about {aadt:,} vehicles a day (FDOT count)" if aadt else "") + "." if rd else "No road or traffic data returned for this point; access is an open question.") + (" A passenger terminal adds drop-off and parking questions." if term else ""),
        "Aircraft arrive by air, but people, equipment, emergency vehicles and utilities arrive by road. Access design affects site layout and what local public works and FDOT will ask about.",
        d, [_imp("Site design", "Driveway location, circulation, parking and emergency access depend on the adjoining road and parcel shape."), _imp("Approvals", "Driveway or traffic review by the road owner may be needed; thresholds are unknown.", "unknown"), _imp("Operations", "Passenger flow and last-mile connection decide whether the facility is usable by customers.", "hypothesis")],
        ["Identify the road owner (city, county or FDOT) for the frontage.", "Ask whether a traffic or access study is expected at this scale.", "Locate utilities in the right of way.", "Decide the terminal and parking program before engaging public works."],
        ["local_public_works", "fdot_aviation", "site_owner"], {"local_public_works": [f"What access and traffic review would a {pads}-pad vertiport {'with a passenger terminal ' if term else ''}need on this frontage?"]},
        dict(missing=["Road ownership and access permits", "Trip generation assumptions", "Transit or ride-hail connection"]), ["ground-access", "surrounding-uses"], [], down=["m:construction"])
    # ---- 8. Construction
    add("construction-materials-labor", DOMAINS[8], "Construction, materials and labor", "No source we hold gives materials, labor or unit costs for vertiports, so AeroCivic does not estimate them. What the design includes tells you what to ask contractors.",
        "Cost and schedule risk in construction come from structure type, electrical work and site conditions. Naming these early lets a contractor give real numbers instead of guesses.",
        [_kind("Scope drivers in your proposal", f"{pads} pad(s), {ch} charging unit(s), terminal {'yes' if term else 'no'}", "assumption"), _kind("Elevated platform (rooftop or garage)?", "not specified", "unknown"), _kind("Materials, labor, unit costs", "no sourced data; none estimated", "unknown")],
        [_imp("Design", "Ground-level versus elevated pads change structure, fall protection and loading. EB 105A expects fall protection for elevated platforms.", "documented", "EB p23"), _imp("Materials and labor", "Electrical gear, concrete or structural work and specialist trades are likely needed; quantities and availability are unknown.", "hypothesis"), _imp("Costs", "Not estimated.", "unknown"), _imp("Timeline", "Depends on permits, procurement and weather; not estimated.", "unknown")],
        ["Decide ground-level or elevated and confirm structural capacity with an engineer.", "Ask the aircraft manufacturer for design loads and pad requirements.", "Invite a design-build contractor or cost estimator to review the concept.", "Ask for budgetary quotes only after layout and electrical load are stable."],
        ["design_build", "site_owner", "oem_operator", "lender_investor"], {"design_build": [f"For {pads} pad(s) and {ch} charging units, which items are long-lead, and what site conditions would change your price or schedule?"]},
        dict(missing=["Structure type", "Materials, labor and cost data", "Contractor availability"]), ["capital-cost", "aircraft-readiness", "local-building-permits"], [], down=["m:construction"])
    # ---- 9. Procurement
    add("procurement-infrastructure", DOMAINS[9], "Procurement and long-lead infrastructure", "Chargers, electrical equipment and the aircraft itself are procurement dependencies whose lead times we could not find.",
        "If equipment arrives late or its standard changes, construction and commissioning slip even when permits are on time. Charging standards for these aircraft are still being set.",
        [_kind("Items likely to need procurement", f"{ch} charging unit(s), electrical service equipment, any storage; aircraft supply", "assumption"), _kind("Lead times", "unknown; none estimated", "unknown"), _kind("Charging standards", "being developed by standards bodies (industry reporting)", "dataset")],
        [_imp("Schedule", "Late equipment can delay commissioning.", "hypothesis", "ML"), _imp("Design", "Charger connector and rating choices affect electrical design and permits.", "documented", "NREL1"), _imp("Costs", "Not estimated.", "unknown")],
        ["Ask vendors and the utility for quoted lead times in writing.", "Confirm which charger standard the target aircraft uses before ordering.", "Keep design flexible for aircraft that are not yet certified."],
        ["utility", "oem_operator", "design_build"], {"oem_operator": ["Which aircraft will operate here, in what year, and which charger standard will they use?"]}, dict(missing=["Equipment lead times", "Aircraft availability and certification status"]), ["charging-standards-permits", "aircraft-readiness", "utility-interconnection"], [], down=["m:construction", "m:operations"])
    # ---- 10. Commercial
    add("commercial-feasibility", DOMAINS[10], "Commercial feasibility", "Demand, anchor customers, financing and insurance are unanswered; the sources we found describe the questions but give no Florida figures.",
        "A facility that cannot find an operator, financing or insurance will not be built regardless of permits. These conversations take time, and their answers can change the number of pads and chargers you should plan.",
        [_kind("Configuration being tested", f"{pads} pad(s), {ch} charging unit(s)", "assumption"), _kind("Demand, anchor operator, financing, insurance terms, capital cost", "no Florida figures found", "unknown")],
        [_imp("Phasing", "Commercial answers may favor starting smaller than the full layout; that choice changes the utility ask.", "hypothesis"), _imp("Funding", "Florida enacted vertiport funding legislation per press coverage; program terms need confirmation.", "documented_secondary", "DRONEXL"), _imp("Site control", "Lease terms and anchor commitments affect how long the site is secured.", "hypothesis"), _imp("Costs and timeline", "Not estimated.", "unknown")],
        ["Identify and speak with prospective operators and anchor customers.", "Meet an insurance broker with aviation experience early.", "Ask FDOT about funding programs and their eligibility rules.", "Build a pro forma with your own numbers; do not use AeroCivic estimates."],
        ["oem_operator", "lender_investor", "insurer_broker", "fdot_aviation", "site_owner"], {"insurer_broker": [f"What information would underwriters need for a {pads}-pad vertiport with {ch} charging units, and which hazards drive terms?"]}, dict(missing=["Demand", "Operator commitment", "Capital cost", "Financing terms", "Insurance terms"]), ["demand-business-case", "capital-cost", "financing-public-funding", "operator-anchor", "insurance-liability"], [], down=["m:construction"])
    # ---- 11. Coordination
    gate0 = [i for g in pk["sequence"]["gates"][:1] for i in g["items"] if i in inv]; early = [e for e in pk["sequence"]["start_early"]]
    top = sorted(pk["contacts"], key=lambda c: -len(c["considerations"]))[:6]
    add("stakeholder-coordination", DOMAINS[4], "Who to coordinate with, and in what order", f"{len(pk['contacts'])} organizations touch this proposal; the documented order points to starting with {', '.join(inv[i]['title'] for i in gate0[:3])}" + (" and the electric utility." if early else "."),
        "Most delay in permitting-heavy projects is waiting on someone you have not yet asked. The dependency map shows which conversations feed which approvals so you can sequence outreach.",
        [_kind("Organizations involved", len(pk["contacts"]), "calculation"), _kind("Most involved", "; ".join(f"{c['name']} ({len(c['considerations'])} items)" for c in top), "calculation"), _kind("Documented early-start guidance", "; ".join(e["note"] for e in early)[:300] or "none", "document")],
        [_imp("Schedule", "Outreach order follows documented prerequisites; dates are not estimated.", "documented", "GB p27"), _imp("Design", "Early feedback from the fire, utility and FAA offices may change layout before money is spent.", "hypothesis")],
        ["Open the dependency map and assign an owner to each Gate 1 item.", "Send the prepared questions (nothing has been sent by AeroCivic).", "Keep a log of answers and update the proposal in AeroCivic to see what changes."], [c["id"] for c in top], {}, dict(missing=["Named contacts at each organization"]), [i for i in gate0], [], down=["fdot-site-approval"])
    for f in out: f["_sort"] = (0 if f["priority_inputs"]["bottleneck"] else 1, 0 if f["priority_inputs"]["touched"] else 1, 0 if f["priority_inputs"]["location_signal"] else 1, -f["priority_inputs"]["open_questions"], DOMAINS.index(f["domain"]))
    out.sort(key=lambda f: f["_sort"])
    for i, f in enumerate(out, 1): f["rank"] = i; del f["_sort"]
    srcs = sorted({t for f in out for t in f.get("bottlenecks", [])}); nb = sum(1 for f in out if f["priority_inputs"]["bottleneck"])
    scope = dict(documented_bottleneck_sources=srcs, findings_linked=nb, findings_total=len(out), text=f"{len(srcs)} documented bottleneck source{'s' if len(srcs) != 1 else ''} in the planning map ({'; '.join(srcs) or 'none'}). Each finding that depends on one of them is marked, so {nb} of {len(out)} findings carry the mark. The mark means the finding is linked to a documented bottleneck, not that the finding is itself a separate bottleneck.")
    return dict(kind="development_findings", rules=RULES, findings=out, bottleneck_scope=scope, determination="none: these findings list what to investigate and whom to ask. They do not say anything is allowed, suitable, safe or compliant, and they predict no approval outcome. They contain no cost, schedule or risk estimates.")
ORG_FALLBACK = {"design_build": "Design-build contractor / structural and electrical engineer (to be selected)"}
ORG_FALLBACK_PATH = {"design_build": "No contact identified from sources; engage through your own procurement process."}
