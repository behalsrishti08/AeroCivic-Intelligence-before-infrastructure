# Final integration: rubric audit, adoption workflows, GCP plan
Weights of the "70-point" rubric are not stated in our sources; the seven criteria are scored 0-10 here only as our own readiness estimate where noted (none).

## A. Rubric audit (strength / missing proof / highest-impact next step)
| Criterion | Demonstrated | Missing proof | Highest-impact improvement |
|---|---|---|---|
| Demo video | Scripted flow runs in a real browser: place point -> Polk County -> 1->4 pads -> impact brief -> exports -> audit | recording; real evidence pages (corpus empty); screenshots on disk | Ingest Polk + FAA docs, then record one take of the 8-step workflow |
| Live presentation/Q&A | honest-limits, competitor table with sources, VAMOS full-paper comparison | rehearsal; answers for "why not just RAG" backed by a number | Run the controlled comparison after approval; quote only measured structural results |
| Technical feasibility | real LangGraph, point-in-polygon, gated Vertex adapter, 18 suites, frozen hashes, 4 browser-found defects fixed | live Gemini run; live GIS responses; ingestion | Stage S run (<=$0.05) + `fetch_geo.py --check` |
| Theme objectives | Florida AAM planning evidence across SunTrax/FAA/FDOT/local; jurisdiction integrity; current-vs-draft FAA tracking | local code for Polk/Lakeland/Orlando | Ingest Polk LDC heliport provisions (the demo location) |
| Usability/UI | 3D inspection, component intelligence, impact + regulatory buttons, 9+2 exports | usability test with a planner; before/after side-by-side view; map basemap blur | Add a two-column before/after view of the impact result (data already returned) |
| Creativity/innovation | change ripple across 4 stakeholders; gap-first geography; draft-vs-current separation | independent confirmation that the combination is novel | Present as complementary to VAMOS!/ArcGIS Urban, not "first" |
| Future work/scalability | per-jurisdiction corpora, lazy cached GIS, pilot criteria, GCP plan below | cloud measurements | Cloud Run cold-start and cost measurement after approval |

## B. Scenarios (both implemented and tested offline)
1. **Infrastructure expansion** (1->4 pads): `Run decision impact brief` / `/api/lab/impact`. Per issue: what changed, why, who investigates, supports (source ids/pages), unresolved dependencies, next actions, review flags.
2. **Regulatory change**: `Compare current vs draft guidance` / `/api/lab/regulatory_change`. Relationship-level only (EB 105A current; draft AC 150/5390-4 not a requirement). No provision comparison until both texts are ingested.

## C. Workflows (illustrative; no partnership or adoption implied)
- **Local planner / developer:** place concept site -> confirm jurisdiction -> run impact for a pad change -> take the action register to a pre-application meeting.
- **FDOT aviation staff:** see which site-approval questions a change touches and which sources are not yet read.
- **FAA-facing reviewer:** see the documented sequence and which items rely on guidance under revision.
- **SunTrax-type test site:** record assumptions and see which stakeholders' questions change; publishability questions stay with SunTrax.
Value claim to test in a pilot (unmeasured): less duplicated cross-reading of the same sources by each office.

## D. Unified GCP plan (proposal; nothing deployed; needs approval)
| Piece | Service | Notes |
|---|---|---|
| Lab app (stdlib server) | Cloud Run (new service, separate from production) | min instances 0; strict CSP unchanged; same container pattern as production |
| Gemini | Vertex AI, existing gated adapter | approval file + per-stage cap; no retries; redacted tokens |
| LangGraph | in the same container | pin langgraph version; Python 3.12 image |
| Evidence corpus | Cloud Storage bucket (private, versioned) + manifest | provenance/reuse note per document; read at startup, cached |
| GIS layers | public ArcGIS REST services queried lazily; cache in the bucket or container disk | respect service terms; failure shows "unavailable" |
| Investigations + audit | Firestore (or a bucket of JSON files) | hash chain already verifies; add authenticated user ids before multi-user use (today actor is "local user (unauthenticated)") |
| Access | IAP or Cloud Run auth | required before storing anything non-public |
| Cost controls | budget alert, Vertex cap file, `--max-instances` | measure cold start and cost before any claim |
Open: auth model, corpus licensing for hosted copies (current corpus is private working copies; hosting needs reuse review).

## E. Consolidated actions for you (one block)
```
# 1. restart lab with live GIS, then in the UI click "Query public layers"
.venv/bin/python -m experimental.lab_server --naip --geo-live --require-langgraph
python3 experimental/scripts/fetch_geo.py --check
# 2. ingest (review each reuse note first)
python3 experimental/scripts/fetch_official.py --list
python3 experimental/scripts/fetch_official.py --only faa-eb105a
python3 experimental/scripts/fetch_official.py --local ~/Downloads/polk_ldc.pdf --source-id polk-ldc --doc-id polk_ldc --scope local --jurisdiction "Polk County" --version "<edition on file>"
# 3. Stage S (<= $0.05) only if you approve
export VERTEX_PROJECT=<id> VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token)
echo '{"approved_by":"<you>","stage":"S","max_usd":0.05,"date":"2026-11-27"}' > experimental/APPROVAL.json
.venv/bin/python experimental/scripts/live_smoke.py --run
```
