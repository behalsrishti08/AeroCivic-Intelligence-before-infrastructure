"""Cross-Stakeholder Planning Intelligence (lab). One conceptual project, four perspectives (SunTrax, FAA, FDOT, local government/industry).
Evidence tiers, never blended:  captured (pages in the local corpus) | identified (official source located, NOT ingested) | missing | assumption | proposed_capability.
It lists dependencies, unresolved questions and potential interactions to reconcile. It makes no suitability, approval, compliance, safety or endorsement finding,
and it implies no partnership with any agency. Source facts below are short paraphrases of what the cited official page says, checked on RETRIEVED."""
from pathlib import Path
import csv, hashlib, html, io, json
from . import tools as T, frontier as FR, infra as I

RETRIEVED = "2026-11-27"
ROLES = {
    "suntrax": ("SunTrax (research and innovation)", "Research and testing dependencies: what testing could inform, and what a siting decision would still need from testing."),
    "faa": ("FAA (aviation guidance and oversight)", "Federal aviation guidance and notice considerations that a landing-area proposal may touch."),
    "fdot": ("FDOT (transportation planning)", "State transportation planning and how a landing area connects to the wider network."),
    "local": ("Local government and industry", "Land use, utilities, access, community and accessibility considerations under local code."),
}
def S(id, who, publisher, title, url, fact, note="", authority="", applies="Florida", version="", reuse="not verified: confirm terms before ingesting", read="located by web search; full document not ingested or read end to end", status="current", relations=None):
    return dict(id=id, stakeholder=who, publisher=publisher, title=title, url=url, retrieved_on=RETRIEVED, tier="identified", fact=fact, authority=authority, applies_to=applies, version=version, reuse=reuse,
                ingested=False, verification=read, note=note, status=status, relations=list(relations or []))
SOURCES = [
    S("faa-eb105a", "faa", "FAA Office of Airports", "Engineering Brief 105A, Vertiport Design (supplement to AC 150/5390-2D)", "https://www.faa.gov/airports/engineering/engineering_briefs/eb_105a_vertiports",
      "Gives design guidance for public and private vertiports, including new sites and modification of existing landing facilities, and treats vertiports as a type of heliport.", version="dated 2024-12-27 (current FAA guidance as of 2026-11-27)", status="current",
      relations=[dict(type="would_be_superseded_by", target="faa-ac-150-5390-4", in_force=True, note="Remains the current guidance until a FINAL AC is published; the draft is not a requirement.")]),
    S("faa-ac-150-5390-4", "faa", "FAA Office of Airports", "DRAFT Advisory Circular 150/5390-4, Vertical Flight Aircraft Infrastructure Design", "https://www.faa.gov/regulations_policies/advisory_circulars/index.cfm/go/document.information/documentID/1045778",
      "A DRAFT circular dated 2026-10-22 that, once finalized and published, would cancel AC 150/5390-2D (Heliport Design, 2023-01-05) and Engineering Brief 105A (2024-12-27). Not a requirement while a draft.",
      note="Comment deadline 2027-01-11 and a virtual industry day on 2026-11-10 (10:00-13:30 ET) are stated on the FAA AAM infrastructure page (airports/new_entrants/aam_infrastructure, last updated 2026-10-23), read 2026-11-28. The final publication date is not stated. Page status field reads Active but the document is labelled draft.", authority="FAA draft guidance (not binding)", version="draft issued 2026-10-22", status="draft",
      relations=[dict(type="would_supersede", target="faa-eb105a", in_force=False, note="only upon final publication"), dict(type="would_supersede", target="AC 150/5390-2D (Heliport Design, 2023-01-05; not separately registered)", in_force=False, note="only upon final publication")]),
    S("faa-7460", "faa", "FAA", "Form 7460-1, Notice of Proposed Construction or Alteration (14 CFR Part 77)", "https://www.faa.gov/documentLibrary/media/Form/FAA_7460-1.pdf",
      "Part 77 notice is filed on this form; the quoted regulation text calls for submission at least 45 days before the start of construction or the date a permit application is filed."),
    S("faa-forms", "faa", "FAA Airport Engineering", "Airport Engineering, Design and Construction: forms index", "https://www.faa.gov/airports/engineering/",
      "Lists Form 7460-1 (Part 77 airspace notice) and Form 7480-1, the Notice of Landing Area Proposal under 14 CFR Part 157."),
    S("faa-7480-instr", "faa", "State DOT copy of FAA Form 7480-1 instructions", "FAA Form 7480-1 instructions (hosted by Nevada DOT)", "https://dot.nv.gov/home/showpublisheddocument/6816/636253456882830000",
      "Form instructions say Part 157 requires advance notice (the copy states at least 90 days) and define an airport for this purpose to include a vertiport.", note="SECONDARY copy hosted by a state agency. Confirm the current form on faa.gov."),
    S("faa-pham-11-2", "faa", "FAA Air Traffic Publications", "Evaluating Aeronautical Effect, new airport proposals", "https://www.faa.gov/air_traffic/publications/atpubs/pham_html/chap11_section_2.html",
      "FAA's initial review of a new-airport proposal includes conformance with agency design criteria and identifying objects that exceed Part 77 obstruction criteria."),
    S("fl-332-15", "fdot", "Florida Legislature", "Florida Statutes s. 332.15, Advanced air mobility", "https://flsenate.gov/Laws/Statutes/2026/Chapter332/All",
      "Directs FDOT to address vertiports and AAM in the statewide aviation system plan, designate an AAM subject-matter expert as a resource for local jurisdictions, review airport hazard zone regulations, and coordinate on an AAM system plan (the 2026 edition adds incorporating that plan into the statewide aviation system plan).", version="2026 Florida Statutes (history: s. 21, ch. 2025-155); previously registered from the 2025 edition",
      note="2026-session AAM bills (HB 1093 / SB 1362) propose a new s. 332.15(5) and a vertiport definition in s. 330.412; a law-firm alert (Holland & Knight, 2026-04-23) says new legislation takes effect 2026-07-01, but the 2026 statute edition index shows no s. 330.412. Whether those bills were enacted, and the session-law text, is NOT confirmed: check the Laws of Florida.", relations=[dict(type="previous_edition", target="2025 Florida Statutes s. 332.15", in_force=False, note="superseded by the 2026 edition; text differs in subsection (4)")]),
    S("fdot-aam", "fdot", "FDOT Aviation Office", "Advanced Air Mobility (resources page)", "https://fdot.gov/aviation/advanced-air-mobility",
      "Hosts an AAM Advisory Committee, recommended standards, a roadmap report and a Local Government AAM Toolkit."),
    S("fdot-tabletop", "fdot", "FDOT", "News release, AAM tabletop exercises on land-use considerations (17 Jun 2024)", "https://fdot.gov/info/co/news/2024/06172024",
      "FDOT ran tabletop exercises on land-use considerations for integrating AAM and said the insight would feed its AAM planning."),
    S("suntrax-fdot", "suntrax", "FDOT", "News release, SunTrax (10 Aug 2026)", "https://www.fdot.gov/info/co/news/2026/08102026",
      "Describes SunTrax as a 775-acre campus in Polk County on the I-4 corridor, expanded to include SunTrax Air for AAM, with the nation's first dedicated AAM Aerial Test Track and test flights expected by end of year."),
    S("suntrax-usdot", "suntrax", "US Department of Transportation", "Secretary tours SunTrax (Aug 2026)", "https://www.transportation.gov/briefing-room/driving-news-trumps-transportation-secretary-sean-p-duffy-tours-suntrax-highlight-how",
      "Says SunTrax is developed and operated by FDOT, has a 212-acre aviation testing campus, and that its AAM testing is enabled through FAA's eVTOL Integration Pilot Program (FDOT one of eight selected projects)."),
]
SOURCES += [
    S("fdot-site-approval", "fdot", "FDOT Aviation Office", "Establishing a New Airport, Heliport, or Seaplane Base (steps)", "https://www.fdot.gov/aviation/establishinganewairportheliportorseaplanebase",
      "Describes the order for a new airport: local zoning approval (or confirmation it does not apply), FAA Form 7480-1 with a favorable determination, an FDOT airport site approval application, a 21-day public notice window with a hearing right, validity of the order for two years, then licensing or registration.",
      note="Page has no last-updated date (footer 2022) and its body covers airports only; whether every step applies to a vertiport must be confirmed with FDOT.", authority="state agency guidance", version="undated (footer 1996-2022)", read="page read through a summarising fetch tool on 2026-11-27; not a verbatim capture"),
    S("fl-330-30", "fdot", "Florida Legislature", "Florida Statutes s. 330.30, Approval of airport sites; registration, certification, and licensure of airports", "https://flsenate.gov/Laws/Statutes/2026/Chapter330",
      "Requires the owner or lessee of a proposed airport to obtain FDOT site approval before site acquisition or construction. 2024 bills (HB 981 / SB 1362) proposed adding vertiport definitions and a vertiport subsection; whether that text is in force was NOT confirmed.",
      note="Verify the current text of s. 330.27 and s. 330.30 for vertiport wording before relying on this.", authority="Florida statute", version="2026 Florida Statutes (section title in the 2026 index adds 'certification'); previously registered from the 2025 edition; text not re-read", relations=[dict(type="previous_edition", target="2025 Florida Statutes s. 330.30", in_force=False, note="title differs; compare text before relying")]),
    S("fac-14-60-005", "fdot", "Florida Department of State / FDOT", "Fla. Admin. Code r. 14-60.005, Airport Site Approval", "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-14-60-005",
      "Requires a site approval order from FDOT before a new airport is established and lists the supporting documentation, including property rights and notices.", note="Cornell LII copy; the official text is on flrules.org.", authority="Florida administrative rule", version="not confirmed"),
    S("faa-counsel-2020", "faa", "FAA Office of the Chief Counsel", "Legal interpretation letter, Miami heliport (1 Dec 2020)", "https://www.faa.gov/media/10986",
      "Concludes that Florida's requirements are preempted as applied to air traffic patterns, including a requirement for signed agreements from nearby airports, while noting states may still use land-use controls.", note="A legal interpretation of one dispute, not a rule. Whether it applies to a vertiport, or whether Florida later changed its rule, is not established here.", authority="FAA legal interpretation", version="1 Dec 2020", applies="United States", reuse="US government work; confirm", read="page read through a summarising fetch tool on 2026-11-27; not a verbatim capture"),
    S("fdot-landuse-guidebook", "fdot", "FDOT Aviation Office", "AAM Land Use Compatibility and Site Approval Guidebook (Sept 2024)", "https://fdot.gov/aviation/advanced-air-mobility",
      "Listed on FDOT's AAM page as a resource for local governments on land-use compatibility and site approval. FDOT described the guidebook as built from its tabletop exercises.", note="Listed but not opened here; direct PDF was not retrievable in this session.", authority="state agency guidance", version="Sept 2024"),
    S("fdot-business-plan", "fdot", "FDOT Aviation Office", "AAM Business Plan (Nov 2025)", "https://fdot.gov/aviation/advanced-air-mobility", "Listed on FDOT's AAM page as an AAM planning document (November 2025).", note="Listed but not opened here.", authority="state agency plan", version="Nov 2025"),
    S("orlando-aam", "local", "City of Orlando", "Advanced Air Mobility (Future-Ready City page) and tabletop materials", "https://www.orlando.gov/Our-Government/Future-Ready-City/Advanced-Air-Mobility",
      "Says a vertiport workshop with federal, state and local partners will inform new vertiport standards in the city's land development code.", authority="local government page", applies="Orlando", version="undated"),
    S("orlando-ldc", "local", "City of Orlando", "Orlando Land Development Code, Chapters 58-68 (incl. s. 58.204 airport zoning height regulations)", "https://www.orlando.gov/Planning",
      "The city's zoning code; its airport zoning height regulations apply to land within the city except property of the aviation authority, per a third-party mirror's excerpt.", note="Official text is on Municode; the mirror site seen in search is not an authority and was not used as a source of record.", authority="local code", applies="Orlando", version="not confirmed"),
    S("lakeland-ldc", "local", "City of Lakeland", "Lakeland Land Development Code (hosted on Municode)", "https://lakelandgov.net/departments/community-economic-development/land-development-code/",
      "The city links its electronic code on Municode and advises requesting a zoning verification before relying on it for a legal decision.", note="Municode terms of use apply to any bulk copy; confirm before ingesting.", authority="local code", applies="Lakeland", version="not confirmed"),
    S("lakeland-comp-plan", "local", "City of Lakeland", "Comprehensive Plan (effective 20 Jan 2026, Ord. 6132)", "https://www.lakelandgov.net/media/22876/comp-plan_effective-01-20-26_ord-6132__.pdf",
      "The city's adopted comprehensive plan, which sets policy that its land development code must be consistent with.", authority="local plan", applies="Lakeland", version="effective 2026-01-20"),
    S("palm-beach-uldc-art4", "local", "Palm Beach County Planning, Zoning and Building", "Unified Land Development Code, Article 4 Use Regulations (Supplement 32, printed 10/25), which classifies 'Heliport or Vertiport' as a use", "https://pbc.gov/uldc/pdf/Article4.pdf",
      "The county's official code PDF carries a use classification titled 'Heliport or Vertiport'. A copy of the code attached to a Loxahatchee Groves agenda (Supplement 32, printed 08/24, Article 4 p.135) describes conditional-use and permitted-by-right treatment tied to a 1,000-foot distance from residential uses; that excerpt is a secondary copy and the official PDF has not been read here.", note="Check the exact section and page in the official PDF before relying on it. Search result excerpts are not evidence of the current text.", authority="local code", applies="Palm Beach County", version="Supplement 32, printed 10/25 (per the PDF header seen in search results)"),
    S("palm-beach-uldc-art16", "local", "Palm Beach County Planning, Zoning and Building", "Unified Land Development Code, Article 16 Airport Regulations (airport zones; includes a Heliport/Vertiport section)", "https://discover.pbc.gov/pzb/zoning/Pages/ULDC.aspx",
      "The county's ULDC index lists Article 16, Airport Regulations; an older Loxahatchee Groves supplement of Article 16 lists a 'Heliport/Vertiports' item. Current text not read here.", authority="local code", applies="Palm Beach County", version="current edition not confirmed"),
    S("orlando-aam-env-memo", "local", "City of Orlando", "Advanced Air Mobility Transportation Plan: Transportation and Environmental Considerations and Opportunities Report (Feb 2021)", "https://orlando.gov/files/sharedassets/public/v/1/initiatives/future-ready/aam-transportation-environmental-tech-memo.pdf",
      "A city technical report prepared for the Orlando AAM Transportation Plan. The city's AAM page says its tabletop exercise will inform new vertiport standards in the land development code; no adopted standard was confirmed here.", authority="city plan support document", applies="Orlando", version="February 2021"),
    S("orange-aam-feasibility-2026", "local", "Orange County Government", "Orange County AAM Feasibility Study: Feasibility Analysis and Recommendations Technical Memorandum (June 2026)", "https://www.orangecountyfl.net/Portals/0/Library/Innovation/docs/AAM%20Recommendations%20Report%20v4%20clean.pdf",
      "A county study whose map list distinguishes vertiport suitability under the county code in effect from a pending-resolution scenario. Contents not read end to end here.", authority="county study", applies="Orange County", version="June 2026 (file name says v4 clean; confirm it is the final version)"),
    S("polk-ldc", "local", "Polk County Land Development Division", "Polk County Land Development Code (unincorporated Polk County, which includes the SunTrax area)", "https://www.polkfl.gov/?p=376",
      "The county's Land Development Division administers the code; its contact page says the code is updated twice a year and that the posted copy may lag recent changes.", note="Official copy: confirm the current edition with the Land Development Division. Older chapter PDFs and third-party mirrors (e.g. zoneomics) exist and are NOT authorities. Heliport provisions are not yet read.", authority="local code", applies="Polk County", version="not confirmed"),
]
for _s in SOURCES:
    if _s["id"] == "faa-eb105a":
        _s.update(version="memorandum dated 27 Dec 2024; revision of EB 105 (21 Sep 2022)", authority="FAA engineering brief", applies="United States", read="page read through a summarising fetch tool on 2026-11-27; not a verbatim capture",
                  note="The page presents it as current, non-binding guidance that conformity with is voluntary, expected to be cancelled when a vertiport advisory circular is published.")
    if _s["id"] == "faa-forms": _s["note"] = "The page does not state an advance-notice period; the 45-day and 90-day figures come from the form documents (see those sources)."
    for k, v in (("authority", "federal"), ("version", "")):
        _s.setdefault(k, v)
SRC = {s["id"]: s for s in SOURCES}
# Issues: who is involved, which sources ground them, what local code terms to look up, what is open. Authored by us as prompts for a planner; NOT a statement of what applies.
ISSUES = [
    dict(id="airspace-notice", issue="Airspace notice for the structures and aircraft operations", who=["faa", "local"], components=["pad", "terminal", "charging"], src=["faa-7460", "faa-pham-11-2"], local=["height", "lighting", "airport", "obstruction"],
         open=["Which structures, heights and locations would require a Part 77 notice, and with what lead time?", "Does local code reference or require the federal notice?"],
         tension="Local height and lighting provisions are written independently of the federal notice process; whether they align is not established by any captured source.",
         actions=["Read the retrieved local pages on height and airport compatibility.", "Identify the Part 77 criteria that apply to the real site once it exists (not to this conceptual one).", "Ask the FAA Airports district office how it would treat a proposal of this kind."]),
    dict(id="landing-area-notice", issue="Notice of a new landing area (heliport or vertiport)", who=["faa", "fdot", "local"], components=["pad"], src=["faa-forms", "faa-7480-instr", "faa-pham-11-2"], local=["heliport", "vertiport", "landing"],
         open=["Which notice applies to a private-use vertiport and when must it be filed?", "Does Florida add its own siting or licensing step that must be reconciled with local land-use approval? (not established here)"],
         tension="A federal notice, any state step and local land-use approval may run in parallel with different timing; the order of dependencies is not established by captured sources.",
         actions=["Confirm the current Form 7480-1 and its lead time on faa.gov (the instruction text found is a state-hosted copy).", "Ask the FDOT AAM subject-matter expert (s. 332.15(2)) whether a state step applies."]),
    dict(id="state-site-approval", issue="Florida site approval sequenced with local zoning and the FAA landing-area notice", who=["fdot", "faa", "local"], components=["pad", "terminal"], src=["fdot-site-approval", "fl-330-30", "fac-14-60-005", "faa-counsel-2020", "faa-forms"], local=["zoning", "approval", "notice", "heliport", "hearing"],
         open=["Does the FDOT airport site-approval sequence apply unchanged to a vertiport, and which statute text is in force?", "Which step must come first locally: zoning approval, the FAA notice or the FDOT application?", "Is the 2020 FAA interpretation on state air-traffic-pattern requirements still the operative view for vertiports?"],
         tension="FDOT's page puts local zoning, the FAA Form 7480-1 determination and FDOT site approval in one sequence, so each approval depends on the others' timing. Separately, an FAA Chief Counsel letter says Florida's air-traffic-pattern requirement is preempted, which is a documented federal-state tension.",
         actions=["Ask FDOT's AAM subject-matter expert (s. 332.15(2)) to confirm the sequence for a vertiport.", "Read the current s. 330.27 and s. 330.30 text and rule 14-60.005 for vertiport wording.", "Ask the local planning department when zoning confirmation is required relative to the FAA and FDOT steps."]),
    dict(id="design-criteria", issue="Vertiport design criteria versus the assumed aircraft and pads", who=["faa", "suntrax", "local"], components=["pad", "evtol"], src=["faa-eb105a", "faa-ac-150-5390-4", "suntrax-fdot"], local=["heliport", "landing", "dimension", "setback"],
         open=["Which design criteria apply to the assumed aircraft class and number of pads?", "What test data from AAM test operations could inform dimensions, and is any of it public?"],
         tension="The illustrative pad and aircraft sizes here are size classes, not design values; local dimensional provisions (if any) and federal guidance may use different bases.",
         actions=["Read EB 105A in full (it is in the lab corpus; the public corpus may not include it) and cite pages, not summaries.", "Ask SunTrax whether any test findings relevant to pad size or approach paths are publishable."]),
    dict(id="land-use", issue="Land-use classification and where a vertiport would be allowed", who=["local", "fdot"], components=["pad", "terminal"], src=["fl-332-15", "fdot-tabletop", "fdot-landuse-guidebook", "orlando-aam", "orlando-ldc", "lakeland-ldc", "polk-ldc"], local=["zoning", "district", "permitted", "conditional", "heliport"],
         open=["How does the local code classify vertiports, and in which districts?", "Which approval pathway (permitted, conditional, other) would apply?"],
         tension="State planning is encouraging AAM integration while local code may not yet define vertiports; a gap between them is itself a planning dependency.",
         actions=["Read the retrieved zoning pages and the uncaptured provisions they cite.", "Use the FDOT Local Government AAM Toolkit as a checklist for local code gaps (after reading it)."]),
    dict(id="hazard-zones", issue="Airport hazard zones and airport compatibility near the site", who=["fdot", "local", "faa"], components=["pad", "evtol"], src=["fl-332-15", "faa-pham-11-2", "orlando-ldc"], local=["airport", "hazard", "compatibility", "height"],
         open=["Which airports or heliports are near the conceptual location, and which hazard-zone rules reference them?", "Has FDOT's review of airport hazard zone regulations produced guidance?"],
         tension="Hazard-zone rules sit with state and local bodies while obstruction criteria sit with the FAA; the inventory gives distances only, not a finding.",
         actions=["Use the nearest-facilities list as a starting point only.", "Capture the local airport-compatibility articles and the state hazard-zone statute."]),
    dict(id="noise-environment", issue="Noise and environmental considerations", who=["local", "faa", "suntrax"], components=["evtol", "pad"], src=["suntrax-usdot"], local=["noise", "environmental", "sound", "stormwater"],
         open=["Which noise or environmental provisions apply, and is any federal environmental review expected?", "Will AAM test operations produce measured noise data usable for planning?"],
         tension="Local noise provisions may predate eVTOL; measured eVTOL noise data from testing is not in the corpus.",
         actions=["Read the retrieved noise pages.", "Ask SunTrax about publishable noise measurements."]),
    dict(id="power-charging", issue="Electrical service and charging", who=["local", "suntrax"], components=["charging", "electrical", "bess", "solar"], src=[], local=["electrical", "charging", "utility", "fire", "battery"],
         open=["What utility capacity and approvals would charging need?", "Which building and fire provisions govern battery charging?"],
         tension="No official source on charging infrastructure is captured or identified yet.",
         actions=["Identify the utility and fire authorities for the real site.", "Add electrical, fire and utility sources to the corpus."]),
    dict(id="ground-access", issue="Ground access, parking and connection to the road network", who=["fdot", "local"], components=["ground_access", "terminal"], src=["fdot-aam", "fdot-business-plan"], local=["access", "parking", "traffic", "driveway", "road"],
         open=["Which road authority would review access, and what local access standards apply?", "How would passengers connect to existing transit?"],
         tension="State roads, county roads and local site-access standards are separate authorities; none is captured for this conceptual location.",
         actions=["Identify the road authority at the real site.", "Capture the local access and parking provisions."]),
    dict(id="accessibility-community", issue="Accessibility and community engagement", who=["local", "fdot"], components=["terminal", "ground_access"], src=["fdot-aam"], local=["accessible", "accessibility", "public", "hearing", "notice"],
         open=["Which accessibility requirements apply to a passenger terminal and approach?", "What public engagement does the approval pathway require?"],
         tension="FDOT lists public-engagement material for local governments, but no accessibility source is captured here.",
         actions=["Read the FDOT public-engagement materials listed on its AAM page.", "Add accessibility sources to the corpus."]),
    dict(id="research-handoff", issue="Research and test results feeding planning decisions", who=["suntrax", "fdot", "faa"], components=["evtol", "pad"], src=["suntrax-fdot", "suntrax-usdot"], local=[],
         open=["Which test results will be public, and in what form can a planner cite them?", "Who coordinates between test outcomes and the guidance documents?"],
         tension="Test findings and regulatory guidance move on different schedules; no captured source links them.",
         actions=["Ask FDOT and SunTrax how results will be published.", "Treat any future AeroCivic ingestion of test reports as a proposed capability, not an existing one."]),
]
PROPOSED = {"power-charging": "Utility and fire data layers", "design-criteria": "Search and citation over FAA EB 105A", "research-handoff": "Ingest published SunTrax test reports", "accessibility-community": "Accessibility sources in the corpus"}
INGESTED = {}   # source_id -> manifest, filled by Lab at start-up from experimental/corpus (empty by default)
def _src_view(i):
    s = SRC[i]; g = INGESTED.get(i); return dict(id=i, stakeholder=s["stakeholder"], title=s["title"], publisher=s["publisher"], url=s["url"], fact=s["fact"], tier="captured" if g else "identified", ingested=bool(g), doc_id=g["doc_id"] if g else None, pages=g["pages"] if g else None, page_basis=g["page_basis"] if g else None, note=s["note"] or None, authority=s["authority"], applies_to=s["applies_to"], version=s["version"], reuse=s["reuse"], verification=s["verification"], status=s.get("status", "current"), relations=s.get("relations", []))
def _acts(it, ev, jurisdiction):
    """With zero captured local pages, 'read the retrieved pages' is meaningless: ask for acquisition instead."""
    if ev: return list(it["actions"])
    out = []
    for a in it["actions"]:
        a = f"Obtain the current {jurisdiction} code text for this topic from the jurisdiction's official source and ingest it (no local pages are captured, so there is nothing to read yet)." if a.startswith("Read the retrieved") else a
        if a not in out: out.append(a)
    return out
CORE = {"airspace-notice": {"obstruction", "height", "lighting"}, "landing-area-notice": {"heliport", "vertiport"}, "state-site-approval": {"heliport", "zoning"}, "design-criteria": {"heliport", "setback", "dimension"}, "land-use": {"zoning", "heliport", "district"},
        "hazard-zones": {"hazard", "compatibility"}, "noise-environment": {"noise", "stormwater", "environmental"}, "power-charging": {"charging", "battery", "electrical"}, "ground-access": {"driveway", "traffic", "access"}, "accessibility-community": {"accessible", "accessibility"}}
def _links():
    try: return json.loads((Path(__file__).parent / "evidence_links.json").read_text())["links"]
    except Exception: return []
def classify(ctx, jurisdiction, issue_id, hit):
    """Relevance of a keyword-retrieved page to an issue. 'supporting' ONLY through a reviewed link whose anchor is still on the page; 'contextual' = at least three distinct issue terms including an issue-specific core term (still not verified as supporting); otherwise 'keyword_match' (matched words only; not evidence for the issue)."""
    terms = set(hit.get("matched_terms") or [])
    if (ctx.state.page.get((hit["doc_id"], hit["page"])) or "").count("....") >= 3: return "keyword_match", "A table of contents or index page. It lists headings and is not evidence for the issue."
    for l in _links():
        if l["doc_id"] == hit["doc_id"] and l["page"] == hit["page"] and issue_id in l["issues"]:
            txt = " ".join((ctx.state.page.get((hit["doc_id"], hit["page"])) or "").split())
            if l["anchor"].lower() in txt.lower(): return "supporting", l["claim"]
    if len(terms) >= 3 and terms & CORE.get(issue_id, set()): return "contextual", "Several of this issue's terms appear on the page, including an issue-specific one. A person must read it to decide whether it applies."
    return "keyword_match", "Only generic words matched. This page is not shown as evidence for the issue."
def build(ctx, jurisdiction, assume=None, component=None, location=None, geo=None):
    """geo (optional) = dict(resolution, basis, override, facts) already checked by the server's jurisdiction policy. Without it the jurisdiction must be one the corpus knows."""
    if geo is None and jurisdiction not in ctx.state.known_j: raise T.ToolError("unknown jurisdiction")
    if not isinstance(jurisdiction, str) or not (1 <= len(jurisdiction) <= 60): raise T.ToolError("bad jurisdiction")
    asm = I.assumptions(assume)
    if component is not None and component not in I.COMPONENTS: raise T.ToolError("unknown component")
    rows = []
    for it in ISSUES:
        ev, missing, states, kwm = [], [], None, []
        if it["local"]:
            r = T.run_tool(ctx, "search_pages", dict(jurisdiction=jurisdiction, query=" ".join(it["local"]), k=4)) if jurisdiction in ctx.state.known_j else dict(state="no_documents_captured", results=[]); states = r["state"]
            allhits = []
            for x in r["results"]:
                rel, note = classify(ctx, jurisdiction, it["id"], x); allhits.append(dict(doc_id=x["doc_id"], page=x["page"], matched_terms=x["matched_terms"][:4], tier="captured", relevance=rel, relevance_note=note))
            ev = [e for e in allhits if e["relevance"] != "keyword_match"]; kwm = [e for e in allhits if e["relevance"] == "keyword_match"]
            if r["state"] != "ok": missing.append(dict(what=f"No captured local documents for {jurisdiction} ({r['state']})", tier="missing"))
            else:
                fr = FR.for_pages(ctx.xidx(), [(e["doc_id"], e["page"]) for e in ev])
                for t in (fr or {}).get("read_next", [])[:4]: missing.append(dict(what=f"{t['target']} ({t['tier']}) is cited by retrieved pages but not captured", tier="missing"))
        views = [_src_view(i) for i in it["src"] if SRC[i]["applies_to"] in ("Florida", "United States", jurisdiction)]
        draft = [v for v in views if v["status"] == "draft"]; views = [v for v in views if v["status"] != "draft"]
        ident = [v for v in views if not v["ingested"]]; official = [v for v in views if v["ingested"]]
        if not ident and not ev: missing.append(dict(what="No official source captured or identified for this issue", tier="missing"))
        assumed = [dict(what=f"{k} = {asm[k]} (scenario input)", tier="assumption") for k in ("aircraft_class", "pads", "charging_units", "terminal") if (k == "aircraft_class" and "evtol" in it["components"]) or (k == "pads" and "pad" in it["components"]) or (k == "charging_units" and "charging" in it["components"]) or (k == "terminal" and "terminal" in it["components"])]
        inter = [dict(text=it["tension"], tier="potential_interaction", status="to reconcile; not a finding")]
        if ev and any(m["tier"] == "missing" for m in missing): inter.append(dict(text="Captured local pages depend on provisions that are not captured, so the local picture is incomplete.", tier="potential_interaction", status="to reconcile; not a finding"))
        if component and component in it["components"]: inter.append(dict(text=f"Selected component ({I.COMPONENTS[component]['label']}) is relevant to this issue.", tier="context", status="user selection"))
        prop = [dict(what=PROPOSED[it["id"]], tier="proposed_capability", status="not built")] if it["id"] in PROPOSED else []
        rows.append(dict(id=it["id"], issue=it["issue"], stakeholders=it["who"], components=it["components"], captured_evidence=ev, keyword_matches=kwm, identified_sources=ident, draft_guidance=draft, official_captured=official, missing_evidence=missing, assumptions=assumed,
                         unresolved_questions=it["open"], geographic_facts=[f for f in (geo or {}).get("facts", []) if it["id"] in f.get("issues", [])], potential_interactions=inter, proposed_capabilities=prop, next_actions=_acts(it, ev, jurisdiction), local_search_state=states))
    persp = {}
    for k, (name, role) in ROLES.items():
        mine = [r for r in rows if k in r["stakeholders"]]
        persp[k] = dict(name=name, focus=role, issues=[r["id"] for r in mine], sources=sorted({s["id"] for r in mine for s in r["identified_sources"] if s["stakeholder"] == k}),
                        captured_pages=sum(len(r["captured_evidence"]) for r in mine), missing_items=sum(len(r["missing_evidence"]) for r in mine), open_questions=sum(len(r["unresolved_questions"]) for r in mine))
    body = dict(kind="cross_stakeholder_brief", brief_version="xs-0.1", generated_by="AeroCivic lab (offline, deterministic retrieval; no model call)", jurisdiction=jurisdiction, geography=(dict(resolution=geo["resolution"], jurisdiction_basis=geo["basis"], override=geo.get("override"), facts_note="Map facts at one point from public layers. They are not suitability, compliance or safety findings; a missing fact is a gap.") if geo else None), location=location, component=component, assumptions=asm,
                conceptual=True, label="CONCEPTUAL. Not a real, proposed or approved site.", perspectives=persp, matrix=rows,
                summary=dict(issues=len(rows), captured_pages=sum(len(r["captured_evidence"]) for r in rows), supporting_pages=sum(1 for r in rows for e in r["captured_evidence"] if e["relevance"] == "supporting"), contextual_pages=sum(1 for r in rows for e in r["captured_evidence"] if e["relevance"] == "contextual"), keyword_only_pages=sum(len(r["keyword_matches"]) for r in rows), identified_sources=len({s["id"] for r in rows for s in r["identified_sources"]}), missing_items=sum(len(r["missing_evidence"]) for r in rows), potential_interactions=sum(1 for r in rows for p in r["potential_interactions"] if p["tier"] == "potential_interaction")),
                tiers={"captured": "a retrieved local page that is supporting (reviewed link) or contextual (several issue terms; a person must read it); keyword-only matches are listed separately and are not evidence", "identified": "official source located on " + RETRIEVED + "; not ingested, not read end to end", "missing": "needed or cited but not captured", "assumption": "scenario input chosen by the user", "proposed_capability": "AeroCivic capability that does not exist yet"},
                determination="none: no suitability, approval, compliance, engineering or safety finding is made. No agency has reviewed or endorsed this brief. A human planner decides.",
                limitations=["Issue list is authored by the AeroCivic team as prompts, not a legal checklist.", "Local evidence covers only the captured corpus (currently one document: Palm Beach County Article 4); other jurisdictions show gaps.", "Official sources were located by search; their full text is not in the corpus.", "Semantic entailment: not_checked. No independent human evaluation exists.", "The jurisdiction is chosen by the user; the map does not test boundaries."], human_reviewed=False)
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body
def to_csv(b):
    o = io.StringIO(); w = csv.writer(o); w.writerow(["issue", "stakeholders", "captured_evidence", "identified_official_sources", "missing_evidence", "assumptions", "unresolved_questions", "potential_interactions_to_reconcile", "next_actions"])
    for r in b["matrix"]:
        w.writerow([r["issue"], "; ".join(r["stakeholders"]), "; ".join(f"{e['doc_id']} p{e['page']}" for e in r["captured_evidence"]), "; ".join(s["id"] for s in r["identified_sources"]),
                    "; ".join(m["what"] for m in r["missing_evidence"]), "; ".join(a["what"] for a in r["assumptions"]), " | ".join(r["unresolved_questions"]), " | ".join(p["text"] for p in r["potential_interactions"] if p["tier"] == "potential_interaction"), " | ".join(r["next_actions"])])
    return o.getvalue()
def to_markdown(b):
    L = [f"# Cross-Stakeholder Planning Brief (CONCEPTUAL)", "", f"**{b['label']}** Jurisdiction chosen by the user: {b['jurisdiction']}. Assumptions: {json.dumps(b['assumptions'])}.", "", f"> {b['determination']}", "",
         "Evidence tiers: " + "; ".join(f"**{k}**: {v}" for k, v in b["tiers"].items()), "", "## Four perspectives"]
    for k, p in b["perspectives"].items(): L.append(f"- **{p['name']}**: {p['focus']} ({len(p['issues'])} issues, {p['captured_pages']} captured pages, {p['missing_items']} missing items, {p['open_questions']} open questions)")
    g = b.get("geography")
    if g:
        r0 = g["resolution"]; L += ["", "## Geography (resolved from boundary data; not a finding)", f"- Resolution: {r0['status']}; county: {r0.get('county')}; municipality: {r0.get('municipality') or ('none (unincorporated)' if r0.get('unincorporated') else 'unknown')}; basis: {g['jurisdiction_basis']}."]
        if g.get("override"): L.append(f"- MANUAL OVERRIDE: jurisdiction set to {b['jurisdiction']} although the point resolves to {r0.get('applicable_local')}. Reason given: {g['override']['reason']}.")
        for f in b["matrix"][0:0]: pass
    L += ["", "## Dependency matrix"]
    for r in b["matrix"]:
        L += ["", f"### {r['issue']}", f"Stakeholders: {', '.join(ROLES[s][0] for s in r['stakeholders'])}", "",
              "**Captured evidence (local corpus):** " + ("; ".join(f"{e['doc_id']} p.{e['page']} ({', '.join(e['matched_terms'])})" for e in r["captured_evidence"]) or "none"),
              "**Official sources identified (not ingested):** " + ("; ".join(f"[{s['id']}]({s['url']}) - {s['fact']}" + (f" ({s['note']})" if s["note"] else "") for s in r["identified_sources"]) or "none"),
              ("**DRAFT guidance (not a requirement; would change current guidance only if finalized):** " + "; ".join(f"[{s['id']}]({s['url']}) - {s['fact']} Version: {s['version']}." for s in r.get("draft_guidance", []))) if r.get("draft_guidance") else "",
              "**Missing evidence:** " + ("; ".join(m["what"] for m in r["missing_evidence"]) or "none recorded"),
              "**Map facts at this point:** " + ("; ".join(f"{x['title']}: {x['status']}" + (f" {json.dumps(x['attributes'][0])}" if x.get("attributes") else "") for x in r.get("geographic_facts", [])) or "none loaded"),
              "**Assumptions:** " + ("; ".join(a["what"] for a in r["assumptions"]) or "none"),
              "**Unresolved questions:** " + " / ".join(r["unresolved_questions"]),
              "**Potential interactions to reconcile (not findings):** " + " / ".join(p["text"] for p in r["potential_interactions"] if p["tier"] == "potential_interaction"),
              "**Proposed AeroCivic capability (not built):** " + ("; ".join(p["what"] for p in r["proposed_capabilities"]) or "none"),
              "**Suggested next actions:** " + " / ".join(r["next_actions"])]
    L += ["", "## Limitations"] + [f"- {x}" for x in b["limitations"]] + ["", f"Brief content hash: {b['sha256']}"]
    return "\n".join(L) + "\n"
def _geo_html(b, e):
    g = b.get("geography")
    if not g: return ""
    r = g["resolution"]; t = f"<p class=t><b>Geography</b> (boundary data, not a finding): status {e(r['status'])}; county {e(str(r.get('county')))}; municipality {e(str(r.get('municipality') or ('none (unincorporated)' if r.get('unincorporated') else 'unknown')))}; jurisdiction basis {e(g['jurisdiction_basis'])}."
    if g.get("override"): t += f" <b>MANUAL OVERRIDE</b>: evidence for {e(b['jurisdiction'])} was used although the point resolves to {e(str(r.get('applicable_local')))}. Reason: {e(g['override']['reason'])}."
    return t + "</p>"
def to_html(b):
    e = html.escape; css = "body{font:14px/1.5 system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#111}table{border-collapse:collapse;width:100%;margin:8px 0}td,th{border:1px solid #bbb;padding:6px;vertical-align:top;text-align:left}th{background:#eef2f7}.c{background:#fbe8f2;border:1px solid #7a1f5c;padding:6px;border-radius:4px}.d{background:#fff8dc;border:1px solid #b08900;padding:6px;border-radius:4px}.t{font-size:12px;color:#456}@media print{.noprint{display:none}}"
    h = [f"<!doctype html><html lang=en><meta charset=utf-8><title>Cross-Stakeholder Planning Brief (conceptual)</title><style>{css}</style><h1>Cross-Stakeholder Planning Brief</h1>", f"<p class=c><strong>{e(b['label'])}</strong> Jurisdiction chosen by the user: {e(b['jurisdiction'])}. Assumptions: {e(json.dumps(b['assumptions']))}</p>", f"<p class=d>{e(b['determination'])}</p>", _geo_html(b, e),
         "<p class=t>" + " &middot; ".join(f"<b>{e(k)}</b>: {e(v)}" for k, v in b["tiers"].items()) + "</p><h2>Four perspectives</h2><table><tr><th>Perspective<th>Focus<th>Issues<th>Captured pages<th>Missing<th>Open questions</tr>"]
    for p in b["perspectives"].values(): h.append(f"<tr><td>{e(p['name'])}<td>{e(p['focus'])}<td>{len(p['issues'])}<td>{p['captured_pages']}<td>{p['missing_items']}<td>{p['open_questions']}</tr>")
    h.append("</table><h2>Dependency matrix</h2><table><tr><th>Issue and stakeholders<th>Evidence (by tier)<th>Unresolved questions<th>Potential interactions to reconcile<th>Next actions</tr>")
    for r in b["matrix"]:
        ev = "".join(f"<li><b>map fact</b> {e(x['title'])}: {e(x['status'])}{(' ' + e(json.dumps(x['attributes'][0]))) if x.get('attributes') else ''}</li>" for x in r.get("geographic_facts", [])) + "".join(f"<li><b>captured</b> {e(x['doc_id'])} p.{x['page']}</li>" for x in r["captured_evidence"]) + "".join(f"<li><b>identified</b> <a href='{e(s['url'])}'>{e(s['id'])}</a>: {e(s['fact'])}{(' <i>(' + e(s['note']) + ')</i>') if s['note'] else ''}</li>" for s in r["identified_sources"]) + "".join(f"<li><b>missing</b> {e(m['what'])}</li>" for m in r["missing_evidence"]) + "".join(f"<li><b>assumption</b> {e(a['what'])}</li>" for a in r["assumptions"]) + "".join(f"<li><b>proposed (not built)</b> {e(p['what'])}</li>" for p in r["proposed_capabilities"])
        h.append(f"<tr><td><b>{e(r['issue'])}</b><br>{e(', '.join(ROLES[s][0] for s in r['stakeholders']))}<td><ul>{ev}</ul><td><ul>{''.join('<li>' + e(q) + '</li>' for q in r['unresolved_questions'])}</ul><td><ul>{''.join('<li>' + e(p['text']) + '</li>' for p in r['potential_interactions'] if p['tier'] == 'potential_interaction')}</ul><td><ul>{''.join('<li>' + e(a) + '</li>' for a in r['next_actions'])}</ul></tr>")
    h.append("</table><h2>Limitations</h2><ul>" + "".join(f"<li>{e(x)}" for x in b["limitations"]) + f"</ul><p class=t>Brief content hash {e(b['sha256'])}. Generated offline by the AeroCivic lab; no model call.</p></html>")
    return "".join(h)

def to_geojson(b, ctx=None):
    """GeoJSON for QGIS/ArcGIS: the conceptual point (clearly labelled) plus its nearest inventory facilities (verified records keep their provenance)."""
    feats = []; loc = b.get("location")
    if loc:
        feats.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[loc["lon"], loc["lat"]]), properties=dict(name="Conceptual location", feature_status="conceptual", display_label=b["label"], jurisdiction_chosen=b["jurisdiction"], assumptions=b["assumptions"], brief_sha256=b["sha256"])))
        if ctx is not None:
            fs = [f for f in ctx.inventory if (f.get("properties") or {}).get("feature_status") == "verified_geographic"]
            from . import geometry as G
            near = G.nearest(loc["lat"], loc["lon"], fs, k=5); idx = {(f["properties"].get("ident"), f["properties"].get("name")): f for f in fs}
            for n in near:
                f = idx.get((n["ident"], n["name"]))
                if f: feats.append(dict(type="Feature", geometry=f["geometry"], properties=dict(f["properties"], distance_km_from_conceptual=n["distance_km"])))
    return dict(type="FeatureCollection", name="aerocivic_conceptual_export", features=feats, note="Conceptual point is not a real, proposed or approved site. Facility features are verified records with their own source and licence fields.")
