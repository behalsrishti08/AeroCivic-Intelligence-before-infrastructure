# Acceptance protocol v2 — schedule-span-aware finish limit

**Status:** opt-in amendment (`stress.protocol = "v2"`). Default remains **v1**; v1 code path, spec digests, frozen hashes and historical results are unchanged (`protocol` is omitted from `ScenarioSpec.to_dict()` when `"v1"`).

## What the v1 finish limit measures
`finish_limit = ceil((23·I + 10 + charge + delay + 30)/5)·5`, with `I` the *nominal* arrival interval. It is an absolute clock time from the start of the wave. It bundles two things: the length of the arrival schedule (`23·I`, 24 aircraft) and a service allowance (`10 + charge + delay + 30`) for the last aircraft after it arrives.

## The problem
A condition with a longer interval (`I' = m·I`, m>1, i.e. lighter demand) delivers the last aircraft `23·(I'−I)` minutes later. Even if every aircraft is served with zero delay, `finish ≈ 23·I' + charge + 10` exceeds a limit built from `23·I`. The rule therefore fails lighter demand by construction, whenever `23·(m−1)·I` exceeds the slack in the limit (about ≥18 min intervals at m=1.3). Per-aircraft delay and wait limits (45 min) were already satisfied in these cases.

## Definition v2
Finish is measured as **time beyond the arrival-schedule span** (recovery after the final arrival): `finish_v2 = finish − max(0, (aircraft−1)·(I_c − I_nominal))`, where `I_nominal` is the largest training interval and `I_c` the condition's interval (including any declared surge stressor). Then `finish_v2 ≤ finish_limit` as before.
- Equal to v1 at the nominal interval; unchanged for shorter intervals (heavier demand gets no credit and no extra penalty).
- Never stricter than v1 (`v1_only = 0` on every compared run).
- Wait, completion-delay, all-complete, SoC and power checks are untouched.
- The credit is derived from the schedule span only; no threshold was fitted to make configurations pass.

Reported `finish_min` under v2 is the adjusted value; label results with `protocol`.

## Comparison (diagnostic)
`python3 -m experimental.scripts.protocol_compare` — 400 runs, fresh seeds 300–304 (not training 0–4, not held-out 100–104), intervals 6/12/18/20 min, arrival scale 0.6/0.75/1.0/1.3/1.6, with and without outage, 4×4 and 8×8 pads/chargers. Output: `docs/evidence/protocol_v2_compare.json`.
Result: v1 pass 232/400, v2 pass 350/400, **v2-only 118, v1-only 0**. All v2-only cases are lighter-demand runs (scale ≥1.3, plus 1.6 at 6 min) whose worst completion delay is ≤19.2 min.

## Caveats
- The held-out conditions already inspected (including the 1.3× case) are **diagnostic**; they are not re-run as fresh validation. Fresh independent cases are the seeds above.
- Results must be labelled original (v1) or amended (v2); never mixed in one table.
- A reviewed engineering criterion is still needed to adopt v2 as the default.

## Review notes: exact equation and interpretation
**Equation.** With `n` aircraft, nominal interval `I_nom` (the largest training interval) and a condition's effective interval `I_c`:
`credit = max(0, (n−1)·(I_c − I_nom))`, `finish_v2 = finish − credit`, pass iff `finish_v2 ≤ L` where `L` is the unchanged v1 limit `ceil((23·I_nom + 10 + charge + delay + 30)/5)·5` (n = 24).
Equivalent form: `finish ≤ L + credit`. Per-aircraft wait, completion-delay, completeness, SoC and power checks are untouched.

**Absolute deadline vs schedule-relative recovery objective.** v1 is an *absolute* deadline: "all aircraft done by clock minute L", which silently assumes the nominal schedule. A *schedule-relative recovery objective* says "the last aircraft is done within R minutes after it arrives", with `R = L − 23·I_nom` (charge time, turnaround, allowed delay, margin). v2 applies that second reading only where the schedule is longer than nominal.

**Why one-sided, not fully scenario-relative.** A fully relative deadline `L_c = (n−1)·I_c + R` would also *lower* the limit for heavier demand (`I_c < I_nom`). That would reject runs v1 accepts, re-grade the frozen training conditions and change the meaning of every historical result, which is a different amendment from the defect found (lighter demand failing by construction). The one-sided form is the minimal correction: identical to v1 at and below the nominal interval, relaxed only above it. Its cost: it is not symmetric, and heavier-demand conditions keep the more lenient absolute limit. Whether a symmetric rule is wanted is an engineering decision for the owner; the default stays v1.

**Reading the comparison.** The 29.5-point pass-rate difference (232/400 → 350/400) comes from changed evaluation criteria on the same simulated runs (v1-only passes: 0). It is not an improvement in infrastructure performance, and v1/v2 results must never be shown in one table as if comparable. The UI labels amended results.

**Demonstration under v2 (diagnostic).** Scenario found after probing about a dozen configurations (so not independent validation): arrivals every 20 min, 2 pads, 2 chargers, 8 MW assumed grid, 250 kWh. v1: best alternative met the rule in 15/20 held-out runs. v2: "3 pads, 3 chargers" met it in 20/20 (operational minimum viable option, cost 84.5 hypothetical units; engineering and evidence gates not established, so strict MVI stays empty); decision fragility "fragile" (0 of 3 tougher tests met). Cost reversal not applicable (one qualifying option).
