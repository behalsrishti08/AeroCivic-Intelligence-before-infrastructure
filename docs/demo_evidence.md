# Demo evidence (real Palm Beach Article 4, SHA-256 `3fc05580…b951`; no gold labels; descriptive only)

Generated from `results/run_A.json`, `run_B.json`, `run_B_paraphrase.json`. The labels below are system outputs, not verified answers. Snippets are short extracts from the county's published code.

## PBC-04: Permitted vs conditional use: both systems agree on page 135 first; B also returns pages with no spec term.

Frozen B query: *whether a heliport or vertiport is a permitted use, conditional use, or special exception*

**A** label `Found`
- p.135 [exact-term] "…entary Use Standards for Specific Uses 1. Airport a. Definition Any facility designed to accommodate landing or take-off operations of aircraft. 2. Heliport or Vertiport a. Definition A facility designed to accommodate h…"
- p.136 [related-term] "…l buildings, structures, and aircraft parked onshore shall be located a minimum distance from all property lines of at least 50 feet. g. Landing Operations All aircraft landings shall be performed under Visual Flying Rul…"
- p.133 [exact-term] "…- - A - - - - - - - - - - - A A A Airport 1 - - - - - - - - - A A A - - A - A - - - - - - - - - - - - - - - - - - - - - - - - - A A A A - A - - - A - - D D P D Heliport 2 - - - - - - A - - A A A - - A A A - - - - - - - -…"
- p.130 [related-term] "…ility shall be prohibited in the LSA except for use by schools or located in the United Technologies Corporation Protection Overlay or the North County General Aviation Facility. b) If a package treatment facility is pro…"

**B** label `Found`
- p.135 [exact-term] bm25 rank 1, dense rank 1; "…entary Use Standards for Specific Uses 1. Airport a. Definition Any facility designed to accommodate landing or take-off operations of aircraft. 2. Heliport or Vertiport a. Definition A facility designed to accommodate h…"
- p.75 [no spec term (retrieved only)] bm25 rank 3, dense rank 5; "…3. Entertainment, Indoor a. Definition An establishment offering recreational opportunities or games of skill to the general public for a fee in a wholly enclosed building. b. Typical Uses Indoor Ent…"
- p.5 [no spec term (retrieved only)] bm25 rank 2, dense rank 7; "…5. Electric Transmission Substation ................................................................................................... 122 6. Landfill or Incinerator ................................…"
- p.133 [exact-term] bm25 rank 11, dense rank 3; table-like, check original PDF; "…- - A - - - - - - - - - - - A A A Airport 1 - - - - - - - - - A A A - - A - A - - - - - - - - - - - - - - - - - - - - - - - - - A A A A - A - - - A - - D D P D Heliport 2 - - - - - - A - - A A A - - A A A - - - - - - - -…"
- p.105 [no spec term (retrieved only)] bm25 rank 15, dense rank 6; "…(2) Permanent Green Market Subject to DRO approval. An Open Flea Market may be permitted in conjunction with a Green Market. The Open Flea Market shall be limited to ten percent of the total square f…"

B with paraphrased query (*whether a landing pad for rotorcraft is allowed outright or only with extra permission*): pages [135, 136, 73, 133, 5], label `Found`

## PBC-05: Approval procedure: B's top 5 contains 4 pages without a spec term (shown, never counted as evidence).

Frozen B query: *public hearing or special approval procedure required for a heliport or vertiport*

**A** label `Found`
- p.135 [exact-term] "…entary Use Standards for Specific Uses 1. Airport a. Definition Any facility designed to accommodate landing or take-off operations of aircraft. 2. Heliport or Vertiport a. Definition A facility designed to accommodate h…"
- p.136 [related-term] "…l buildings, structures, and aircraft parked onshore shall be located a minimum distance from all property lines of at least 50 feet. g. Landing Operations All aircraft landings shall be performed under Visual Flying Rul…"
- p.133 [exact-term] "…- - A - - - - - - - - - - - A A A Airport 1 - - - - - - - - - A A A - - A - A - - - - - - - - - - - - - - - - - - - - - - - - - A A A A - A - - - A - - D D P D Heliport 2 - - - - - - A - - A A A - - A A A - - - - - - - -…"

**B** label `Found`
- p.75 [no spec term (retrieved only)] bm25 rank 2, dense rank 2; "…3. Entertainment, Indoor a. Definition An establishment offering recreational opportunities or games of skill to the general public for a fee in a wholly enclosed building. b. Typical Uses Indoor Ent…"
- p.135 [exact-term] bm25 rank 1, dense rank 4; "…entary Use Standards for Specific Uses 1. Airport a. Definition Any facility designed to accommodate landing or take-off operations of aircraft. 2. Heliport or Vertiport a. Definition A facility designed to accommodate h…"
- p.172 [no spec term (retrieved only)] bm25 rank 6, dense rank 5; "…(4) In order to be exempt under this provision, the PBC Department or applicable district shall: (a) schedule and conduct a public hearing; the notice of the public hearing shall be published at leas…"
- p.190 [no spec term (retrieved only)] bm25 rank 5, dense rank 6; "…3) Art. 4.B.10.B.7.d, Performance Guarantee Requirements. 4) Art. 4.B.10.B.7.e, Maintenance and Monitoring. d. Location A Type 3 Excavation may be allowed in accordance with this Section. Mining may…"
- p.5 [no spec term (retrieved only)] bm25 rank 3, dense rank 9; "…5. Electric Transmission Substation ................................................................................................... 122 6. Landfill or Incinerator ................................…"

B with paraphrased query (*whether a neighbourhood meeting, board review or special permission is needed for an aircraft landing pad*): pages [136, 135, 122, 133, 88], label `Found`

## PBC-07: Noise: no spec-term page exists in the captured text. Both systems abstain (Needs review) because corpus coverage is not human-verified. B still returns 5 pages, none counted as evidence.

Frozen B query: *noise limits or noise compatibility rules for airports, heliports or aircraft operations*

**A** label `Needs review` (no hit, but corpus coverage is not verified, so absence is not concluded)

**B** label `Needs review` (no label evidence among retrieved pages; corpus coverage not verified, or evidence only in superseded documents)
- p.195 [no spec term (retrieved only)] bm25 rank 5, dense rank 1; "…3) Type 3B Excavation a) Restrictions in the RR and SA FLU Designation (1) Lot Size A minimum of 100 acres. (2) Maximum Surface Area The maximum excavated surface area shall be determined by the BCC.…"
- p.193 [no spec term (retrieved only)] bm25 rank 4, dense rank 2; "…b) Separation from Other Land Uses Minimum separations from protected land uses are defined in Art. 4.B.10.C.5.i, Compatibility Standards. Unless otherwise specified, separation shall be measured fro…"
- p.136 [no spec term (retrieved only)] bm25 rank 3, dense rank 3; "…3. Landing Strip a. Definition A ground facility designed to accommodate landing and take-off operations of aircraft, including facilities or structures, needed for landing strip functions. b. Access…"
- p.135 [no spec term (retrieved only)] bm25 rank 1, dense rank 7; "…B. General Transportation Standards for Aviation-Related Uses All Airports, Heliports, Landing Strips, and Seaplane Facilities not owned and operated by the State of Florida, PBC, or a Hospital shall…"
- p.122 [no spec term (retrieved only)] bm25 rank 2, dense rank 6; "…5. Electric Transmission Substation a. Definition A facility associated with the transfer of bulk electrical energy from Electric Power Plants to Electric Distribution Substations, including transmis…"

B with paraphrased query (*rules about sound levels or noise from aircraft landing areas*): pages [136, 193, 135, 133, 122], label `Needs review`

---
# Sprint C demo evidence (2026-11-23)
- **Interface:** `review_palm_beach.html` (private page also published for viewing). It shows the real Palm Beach A and B results; System C appears as "not run". Click a page number to read the page with matched terms highlighted.
- **What was verified about the interface:** its script was run in Node against a stand-in DOM on the real data (question list of 30, all three columns, document-version table, coverage warning) and on a synthetic fixture with a mock System C column (rejected citation, applicability, "no keyword on page" tags). It has not been looked at in a real browser by me.
- **Safety evidence you can show:** `test_system_c.py` (13 tests) and `test_system_b.py` (7 tests). Each test name states the behaviour: fabricated quote rejected, citation to a page that was not retrieved rejected, malformed model output -> Needs review, no key in outputs, no silent embedder fallback.
- **Not demonstrable yet:** any real LLM answer, neural-embedder retrieval, Lakeland or Orlando results.
