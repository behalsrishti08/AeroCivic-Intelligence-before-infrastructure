# Evaluation plan and budget proposal (nothing here has been run with a model)

## Principles
Gold labels are pending and are never created by Claude. Until independent human labels exist we report only (a) structural validation, (b) descriptive behaviour, (c) cost and latency. No accuracy figure is produced.

## Systems compared
| ID | System | Model calls | Status |
|---|---|---|---|
| S0 | Model-only (no retrieval) | 1 | Not built; prompt to be written |
| S1 | Conventional RAG (same retrieval, plain-answer prompt) | 1 | Not built |
| S2 | Existing AeroCivic C-v0.2 (frozen prompt 88607d9a79a4) | 1-2 | Built, saved Dev-10 run is incomplete (8 of 10 not finished) |
| S3 | Agentic AeroCivic, model-driven planner | about 5 | Structure built; planner not run |
| S3b | Agentic AeroCivic, deterministic planner | 0 | Built and tested |
| S4 | Retrieval-only references (saved A, B2) | 0 | Saved |

## Metrics (all computed by code from stored outputs)
Structural: citation validity (Q-v1), wording flags (K-v2), unresolved cross-references (X-v1). Behavioural: abstention on uncaptured jurisdictions, unsupported-claim rate as flagged by validators (not a truth measure), steps, calls, tokens, cost, latency, determinism of replay. Human: none exists. Semantic entailment remains "not_checked". A hallucination in the sense of a false statement CANNOT be measured without human labels; do not claim it.

## Offline result already produced (no model, $0)
`experimental/data/offline_eval.json`: on the 30 preset questions, both the single-search baseline and the heuristic agent report an evidence gap for all 20 uncaptured-jurisdiction questions and return pages for all 10 captured ones. The heuristic agent takes 2.0 steps on average vs 1.0. Page overlap with saved hybrid retrieval B2 is low (0.0 to 0.43 on the 10 captured questions): the lab's keyword search differs from the evaluated hybrid retrieval. This is descriptive, not accuracy, and it means the agent should use hybrid retrieval before any claim of equivalence to the evaluated system.

## Budget proposal (estimates from one real call plus assumptions)
Real anchor: Stage 1 PBC-03 on gemini-3.5-flash-lite used 6,046 input and 1,703 output tokens. List prices in our presets: flash-lite 0.33 in / 2.75 out per million tokens; 3.8 Flash 1.65 / 8.25.
Assumed token shapes (ASSUMPTIONS, not measured): model-only 600/1500; plain RAG 6000/600; agentic = 4 planner calls of 1500/150 plus the extraction call.

| Stage | Scope | Estimated cost | Proposed hard cap |
|---|---|---|---|
| A | 10 dev questions x S0,S1,S2,S3 once, flash-lite | $0.25 | $0.50 |
| B | Stage A repeated 3 times for variance | $0.75 (about $0.97 with a 1.3 retry margin) | $1.50 |
| C | Same 10 questions x 4 systems once on 3.8 Flash | $0.91 | $1.50 |
| Total | | about $1.9 estimated | $3.50 |
All paid calls go through the L-v1 ledger (reserve worst case first); every stage starts with a dry run printing the plan, and nothing runs without your approval. Production's $1/day cap is separate.
Before any model run we must write S0/S1 prompts and the model-driven planner prompt, freeze their hashes, and commit them to the log; the C-v0.2 prompt stays unchanged.
