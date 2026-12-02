# AeroCivic UX redesign (2026-11-28)

Presentation layer only. Backend, APIs, Cesium models, LangGraph, validators, GIS, CSP unchanged.

## Changed files
- `web/shell.js` (new) and `web/shell.css` (new, scoped to `body.ux2`)
- `web/index.html`: two lines (stylesheet + script)
- Earlier same-day fixes: `web/workbench.js` (zoom, component list, inspect exit)

## Flow
Welcome (sentence + 3 tasks + saved projects) -> 1 Explore (map, jurisdiction, public-layer facts) -> 2 Plan (pads, charging, terminal, 3D, layout comparison) -> 3 Understand (plain summary, four perspectives, open questions, actions, ask, save). One primary button per stage; one Export menu (7 formats); one Advanced menu (14 legacy views in a drawer).

## Feature mapping
| Legacy | Now |
|---|---|
| 5 top tabs | stepper; advanced views under Advanced |
| Layers/legend panels | "Map layers" / "Legend" map buttons |
| Place/site panel | Plan controls; "Site details" in Advanced |
| Stakeholders/brief | Understand tabs + Export |
| Evidence, graph, trace, scenarios, coverage, what-if, corpus, demo | Advanced drawer |
| Investigate | "Ask about this plan" (deterministic, no model) |
| Export buttons | Export menu |

## Honesty rules kept
Analysis steps shown are real calls with measured time; summary is labelled as written by the app from recorded counts; "no AI model used" badge; no compliance/approval finding.

## Measured (developer test only, not independent usability testing)
Visible interactive controls: classic landing 36 -> Explore 19 / Plan 30 / Understand 30 (Welcome fewer). Scripted path: sentence+Enter, Plan CTA, Analyze CTA, Export = 4 actions vs ~8-9 classic. Analyze step 0.26 s locally (offline data). FPS not measured (Browser pane hidden); needs visible pane.

## Remaining issues
Plan "Landing pads" label wraps; initial Lakeland imagery loads flat; small-viewport facts panel height; no independent user testing; keyword parser only.

## Rollback
Open with `?classic=1`, or delete the `shell.css`/`shell.js` lines in `web/index.html`.
