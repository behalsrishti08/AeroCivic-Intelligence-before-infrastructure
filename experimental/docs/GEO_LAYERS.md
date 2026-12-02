# Geographic jurisdiction resolution and map-fact layers

**Rule:** a located project's jurisdiction comes from boundary data (point-in-polygon), never from the nearest city centre or a dropdown default. If boundary data is missing the app says "unresolved" and retrieves no local code. Choosing a different jurisdiction needs a written reason (8+ characters); the brief, the saved investigation's hash-chained audit trail and the exports all record it. Evidence from one jurisdiction is never substituted for another: a resolved jurisdiction with no captured code (for example Polk County, Lakeland, Orlando today) produces an explicit evidence gap.

**Boundaries** (`scripts/fetch_geo.py`, you run it; no network in Claude's workspace): U.S. Census TIGERweb Florida counties (67 expected, checked) and incorporated places. Public domain. Distinguishes municipal from unincorporated areas (a point in a county but in no place polygon). Simplified about 55 m, recorded in the file's provenance. Limits: Census vintage; annexations since then are missing; Census place limits are not a city's own legal boundary record.

| Layer | Publisher | Feeds issue rows | Stakeholders | Reuse / limits | Status |
|---|---|---|---|---|---|
| Flood hazard zones (NFHL) | FEMA | hazard-zones, land-use | local, FDOT | US government data; FIRM panels govern; not a flood determination | queryable lazily with `--geo-live`; layer id discovered at first query; URL located by search 2026-11-27, unverified |
| National Wetlands Inventory | USFWS | hazard-zones, noise-environment | local, FDOT | public; coarse aerial mapping; not a wetland delineation | same |
| Class airspace | FAA AIS open data hub | airspace-notice, design-criteria | FAA, SunTrax | check hub terms; not for navigation; does not say a 7460-1 is or is not needed | hub located; exact service path UNVERIFIED |
| Block-group population and housing (2020) | Census TIGERweb | accessibility-community, noise-environment, ground-access | local, FDOT | public domain; says nothing about exposure near an operation | layer name unverified |
| Primary roads within 500 m | Census TIGERweb | ground-access | FDOT, local | public domain; no capacity or access-permit judgement | layer name unverified |
| Aviation facilities | FAA NTAD (already in the inventory, 940 features) | all aviation rows via nearest-facility geometry | all | verified records keep provenance | integrated |
| Future land use / zoning | each county and city | land-use | local | no single statewide authority found; not guessed | identified, NOT integrated (gap) |
| FDOT aviation facility/airspace data | FDOT | state-site-approval | FDOT | not found as a public point layer | identified, NOT integrated (gap) |

**Performance design:** nothing is queried until you ask. Boundary lookups use a grid index (microseconds). Each layer is one small point request, run in parallel, cached on disk by layer and rounded coordinate with the retrieval date; the brief reads cached facts only, so building it never waits on a network. Failures and timeouts are shown as gaps, not as "nothing there".

**Connected to:** the Stakeholders tab (geography card, map-fact card, per-issue "map fact" rows), the exported brief (HTML/Markdown/JSON), the coordination register and saved investigations (override events), and the agent tool `geo_context` (cached facts only; no network from inside the agent).

**What none of this means:** proximity or a layer value is not a suitability, compliance or safety finding. "No feature at this point" is a fact about one layer, not evidence of absence.

**To enable:** `python3 experimental/scripts/fetch_geo.py` then `python3 experimental/scripts/fetch_geo.py --check` (shows which point layers answer), then start the server with `--geo-live` and use "Query public layers for this point".
