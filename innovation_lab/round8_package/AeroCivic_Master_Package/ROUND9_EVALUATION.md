# Round 9 | Professional usefulness evaluation (protocol, not results)
Compare manual documents/maps/calculations, standalone Gemini with equivalent available evidence, and AeroCivic. Freeze tasks and scoring before testing; use matched tasks and counterbalanced order where human participants available. Record model/version, evidence access, time limits, prompts, costs and failures. Do not claim human usefulness from automated proxy tests. If no professionals available, label internal task benchmark and request expert review later.

| Role | Task | Required evidence / success |
|---|---|---|
| FAA | Inspect obstacles and change location or design; ask what needs review | Correct scoped obstacle data, height datum, source, guidance applicability and abstention; no clearance approval |
| FDOT | Compare grid/storage changes and operational alternatives | Correct units, dependency impacts, matched comparison, reliability and actionable review |
| SunTrax | Investigate combined disruption and generate physical test hypothesis | Reproducible conditions, policy comparison, failure boundary, seeds, limitations |
| Industry/local | Compare smaller storage against reference and ask about site requirements | Trade-offs, jurisdiction-specific evidence or explicit gap, no invented savings or permits |

For each role use at least two free-text questions and one scenario change. Include unsupported jurisdiction, irrelevant citation, conflicting evidence, invalid inputs and unavailable provider. Gold answer key from source passages and deterministic calculation, independent reviewer where possible. Score 0/1/2 (absent/wrong, partial, correct) for accuracy, evidence support, completeness, limitations/abstention, alternatives, stakeholder dependencies, reproducibility and actionability. Record elapsed seconds, completion and errors separately. Do not hide failed tasks. Report per-task results and uncertainty; no statistical superiority claim from small convenience sample.

CSV schema: task_id,role,method,participant_or_proxy,order,scenario_hash,model_version,source_ids,elapsed_seconds,accuracy,evidence,completeness,abstention,alternatives,dependencies,reproducibility,actionability,completed,error,cost_usd,reviewer,notes. Keep raw outputs and reviewer evidence. Separate usability feedback from technical correctness. No real judge feedback has been collected in this package.
