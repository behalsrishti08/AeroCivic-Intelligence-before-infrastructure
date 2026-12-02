# Real-browser acceptance (Chromium 1243 via Playwright 1.63, Cesium WebGL via SwiftShader)

Run 2026-11-29 against the lab server (local engine shim, no model calls, 573-page corpus).
Viewports: desktop 1440x900, tablet 820x1180, mobile 375x812 (mobile emulation).
Script: browser_acceptance.js; raw results: browser_results.json; screenshots in this folder.

## Passed at all three viewports
- Cesium canvas and widget render; no horizontal overflow; Ask panel opens inside the viewport.
- Scenario propagation (jurisdiction, pads, chargers, baseline) shown in the panel and used in the answer.
- Answer shows evidence labels (CALCULATED/RETRIEVED), what ran, findings, citations; citation click opens source page window (pbc_article4 p.135).
- Changing the scenario marks the answer "Out of date" and disables both Passport downloads; re-ask clears it.
- Passport Markdown download works (aerocivic_evidence_readiness_passport.md, 8537 bytes).
- SunTrax question shows "Evidence gap (abstaining)"; unknown jurisdiction shows evidence gap.
- Provider states: 429 rate-limited, 500 error, per-visitor quota, offline each show a plain message.

## Bugs found by the real browser and fixed
1. Welcome screen (z-index 50) covered the Ask button (z-index 40): Ask unreachable from first screen. Ask now z 60/61.
2. At 375px the header menus forced a 525px layout width, pushing the Ask button off-screen. Added a <=520px header rule.

## Limits of this evidence
- 429/500/quota responses were injected by request interception (UI behaviour is real, the server response is synthetic). Offline used Chromium offline mode.
- The model-synthesis path was NOT exercised against a real model (no paid calls). Model-written points are untested in a browser.
- Chromium, not Safari/Firefox; emulated mobile, not a physical device.
