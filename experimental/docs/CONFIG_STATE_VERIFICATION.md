# Configuration-state fixes: verification record (2026-11-28)

Scope: free checks only. No paid calls, no deployment, no APPROVAL.json, no frozen artifacts touched.

## Root causes (for presentation / master docs)
1. "Pads 3->1 changed chargers 4->6": NOT an app bug. Pads and chargers are independent; the 6 came from a test script clicking "more charging units". The real defect: starter cards, typed requests and saved projects inherited leftover state from earlier sessions.
2. Start button: `setPoint` returned early for an unchanged point, so nothing happened. Fixed in `ask()` / `openSaved`; "N landing pads" parse fixed; visible status and error states added.
3. Obstacle count differences (57 vs 103): different query scopes (point / area / layout envelope; 1500 m vs 3000 m). Now one default (3000 m) with the scope labelled in the UI. True tallest height reported by the layer.
4. Coverage counters / ingestion recommendations: derived from the frozen Palm Beach index; scope note added instead of regenerating frozen data.

## Architecture rationale
- One scenario state (S.assume, S.energy, S.manual) reset through a single `resetScenario(assume, energy)`; every surface (Explore, Plan, Understand, findings, dependency map, electricity, 3D, exports) reads it.
- Explicit starter defaults make scenarios reproducible. Saved projects store `ui_energy` and restore exactly.
- Charging-only demand is labelled separately from total facility demand.
- Differences from legitimate scope are explained, not forced to match.
- Findings use written priority rules, no numeric risk score; no compliance/approval determinations.

## Actual results
| Check | Result |
|---|---|
| Desktop 1440x900 layout | PASS (no horizontal scroll, CTA visible) |
| Tablet 768x1024 layout | PASS (no horizontal scroll, panel stacked) |
| Mobile | PARTIAL: browser pane floors width at 521 px even when 375 requested; no overflow at 521. Genuine 375 px NOT verified. iframe workaround blocked by CSP frame-ancestors 'none' (kept; not weakened). |
| Starter defaults, independent controls, cross-surface consistency | PASS in browser (earlier run, old server) and Python tests |
| Regression suite | PASS (47 planning tests, 17 energy, 7 kb, 17 wb_core, 38 live-analysis, 5 frontend-backend, 18 D9) |
| Frozen hashes | 6/6 OK |
| Server restart | NOT DONE: sandbox cannot reach the Mac; computer use was declined |
| Explore obstacle-scope label, charging-only wording, total demand (live) | NOT browser-verified (needs restarted server); Python tests pass |
| Save/reopen with non-default energy (live) | NOT browser-verified; Python round-trip test passes |
| mac_verify.sh | NOT RUN (must run on the Mac) |

## Files modified this pass
- `experimental/scripts/restart_lab.command` (new helper: stops only a lab_server on :8091, starts a fresh one; local only)
- `experimental/docs/CONFIG_STATE_VERIFICATION.md` (this file)
Earlier passes: lab/findings.py, lab/planning.py, lab/tools.py, lab/agent.py, lab/planner.py, lab/dof.py, lab/geo.py, lab_server.py, web/shell.js, web/shell.css, web/planning_ui.js, web/workbench.js, web/index.html, tests/test_planning.py, tests/dom_planning.js, scripts/mac_verify.sh, docs/*.

## To finish (on the Mac)
1. `bash experimental/scripts/restart_lab.command` (or stop the old server and run `.venv/bin/python experimental/lab_server.py`), hard-refresh.
2. `bash experimental/scripts/mac_verify.sh`
3. Tell Claude to re-run the browser checks above.
4. Genuine 375 px: Chrome DevTools device toolbar at 375 wide.

---
## Update 2026-11-28 ~17:50 ET: post-restart verification attempt

**Finding: the server answering on 127.0.0.1:8091 is still running OLD Python code.** The restart did not take effect.

Evidence:
- `POST /api/lab/planning` returns the electricity headline "About 700 kW estimated peak demand if all 2 charger(s) run at once..." That string no longer exists in any `.py` source; current `lab/findings.py` (saved 15:27 ET) says "...of aircraft charging demand (charging only)...". It exists only in a stale compiled file.
- The Mac's `lab/__pycache__/*.cpython-314.pyc` was last written 15:16 ET, before the 15:27 source edits. A freshly started server would have recompiled them. None did after the 17:45 ET restart.
- Likely cause: the old process still holds port 8091 and the new one failed to bind (or was started from a different folder). Not observable from the sandbox.

What is verified now (client-side, new static JS, old server):
- Explore obstacle text: "5 FAA-recorded obstacles within 3000 m; tallest 89 ft above ground at 2963 m" (3,000 m scope shown).
- SunTrax 4/8 starter: S.assume = {pads 4, charging_units 8, terminal true}; Understand header "about 2.8 MW aircraft charging demand (charging only)" (client-built).
- Frozen hashes 6/6.

NOT verified (blocked by stale server): server-side charging-only findings wording, total facility demand line in findings/markdown, saved-project restore of `ui_energy`, 3,000 m radius in exported packet, exports consistency, mac_verify.sh results (no output file saved; not provided), genuine 375 px (pane floor is 521 px), presentation screenshots (the browser tool returns images but cannot write files; capture after restart with Cmd+Shift+4).

Fix: on the Mac run `lsof -ti tcp:8091` and, if a PID is listed, stop that process, then `bash experimental/scripts/restart_lab.command`; confirm the terminal prints "Starting lab server" with no "Address already in use".

---
## Update 2026-11-28 ~18:05 ET: verification on the CURRENT backend

Backend check: `POST /api/lab/planning` now returns "About 700 kW of aircraft charging demand (charging only)..." plus a "Total facility demand (charging plus other counted loads)" line, and the markdown contains "charging only". The restarted server runs current code.

Verified in the real browser (Chrome pane on 127.0.0.1:8091), SunTrax 4 pads / 8 chargers starter, then non-default energy (500 kW chargers, FDOT ancillary loads on, 20 kW L2, 40 flights/day, solar and battery shown):
| Check | Result |
|---|---|
| Explore obstacle scope | PASS: "5 FAA-recorded obstacles within 3000 m; tallest 89 ft above ground at 2963 m"; same string in the findings (packet export) |
| Charging-only vs total facility demand | PASS: header "about 4 MW aircraft charging demand (charging only), 4 MW total facility demand"; findings "About 4,000 kW of aircraft charging demand (charging only)..."; energy export aircraft_charging_kw 4000, total_peak_kw 4048 |
| Pad/charger independence | PASS: pads 4 to 1 and 1 to 3 left chargers at 8 and energy settings unchanged |
| Save and reopen | PASS: saved "stageS-verify nondefault" (3 pads, 8 chargers, non-default energy); after full page reload and reopening, assumptions and all 13 energy fields were identical; findings text identical |
| Starter defaults | PASS for Four-pad Lakeland (4 pads, 2 chargers) on the live server; the other three starters were verified earlier with the same unchanged client code |
| Cross-surface agreement | PASS: header, dependency map ("3 pads, 8 charging units"), 3D pad count, findings, energy JSON export, planning packet markdown/JSON all agree |
| Exports | PASS: planning packet markdown contains charging-only and total-facility wording, 3000 m scope and the 3-pad scenario; JSON packets contain 11 findings |
| Regression | PASS: test_cloud 5, test_energy 17, test_kb 7, test_planning 47, wb_core 17, live-analysis 38, frontend-backend 5, D9 18 |
| Frozen hashes | 6/6 OK |

Remaining limitations:
- Rounding: the UI shows both charging-only and total as "4 MW" when they differ by 48 kW (4,000 vs 4,048 kW). The exact values are in findings and exports. Not changed (no new features requested).
- `/tmp/aerocivic_mac_verify.log` is on the Mac and not visible to the sandbox; not reviewed. Copy it into the repo to have it reviewed.
- Genuine 375 px not verifiable in this pane (floor 521 px); use Chrome DevTools at 375.
- Presentation screenshots cannot be written to disk by the browser tool; capture manually (Cmd+Shift+4). The dependency map, planning workspace, energy and findings views render correctly on screen.

---
## Final Mac verification (2026-11-29 ~00:50 ET) and Stage S assessment: GO

mac_verify.sh output saved at `experimental/results/aerocivic_mac_verify.log` (Mac, Python 3.14.7, LangGraph 1.2.24).
- GCP project `aerocivic` ACTIVE; preflight OK incl. Vertex lists `gemini-3.5-flash-lite` (metadata only). Billing linked, 6 APIs enabled.
- Real LangGraph executes `obstacles_near`, `nearest_facilities`, `energy_estimate`, `development_findings`, `planning_considerations` on the SunTrax question (status `evidence_gap`, as expected offline).
- Stage S dry run: `nothing_was_called: true`, max 4 calls, cap $0.05, estimate $0.01, no approval file present.
- Offline suite: all green except two Mac-environment items, both explained:
  1. D9 17/18 with system `python3`: `ModuleNotFoundError: openpyxl`. Re-run with `.venv/bin/python`: **18/18**.
  2. `test_models` 5/6: `site_context_p1` generated vs saved differ in 116 of 48,393 floats, max abs difference 2.8e-17 (rounding residue ~1.4e-16 vs ~1.7e-16 where the true value is 0; different libm trig rounding). Cosmetic and geometry-neutral; the test demands exact text equality. Not fixed (test file left unchanged).
- Frozen hashes 6/6.

Open, non-blocking: genuine 375 px check (Chrome DevTools), presentation screenshots (manual), UI rounds charging-only and total to the same "4 MW" when they differ by 48 kW (exact values in findings/exports), `test_models` tolerance.

---
## Discrepancy investigation (2026-11-29 ~01:30 ET) after the first Mac run: root causes and resolutions

| # | Discrepancy | Root cause (evidence) | Resolution |
|---|---|---|---|
| 1 | LangGraph trace hashes != stored shim reference (10 entries) | **Stale reference, not a regression.** `data/langgraph_reference.json` was written 2026-11-27 02:55 UTC (9 questions) before later corpus ingestion, tool and stakeholder-issue changes; one question (`state-site-approval`) did not exist then (hence `None`). Recomputing the shim traces today gives hashes **identical to the Mac's real-LangGraph hashes for all 10 questions** (same nodes, tools, input/output SHA-256, errors, order). | Reference regenerated with the documented shim procedure (`langgraph_check.py`); old file kept as `data/langgraph_reference.stale_2026-11-27.json`. No real-LangGraph hash was edited; the new reference equals what real LangGraph produced. Re-run on the Mac to confirm "identical: True". |
| 2 | `test_models` 1/6 | `test_generated_decor_is_deterministic...` requires byte-identical regeneration. Mac vs generator differed in 116 of 48,393 floats, max diff 2.8e-17: trig rounding residue (~1e-16, true value 0) differs between libm implementations. | Fixed at the source: `make_models.py` `_add` snaps |v| < 1e-9 to 0.0. Assertion unchanged (still exact equality). Assets regenerated (6 non-frozen files; max coordinate change 4.7e-15 m, geometry identical); test passes 6/6 in the sandbox. **Needs a Mac re-run to confirm.** |
| 3 | D9 17/18 (was 18/18) | `bundle_is_reproducible...` needs `openpyxl`; the suite ran D9 with system `python3` (no openpyxl). With `.venv/bin/python`: 18/18 (confirmed on the Mac). | `run_all_tests.sh` now uses the project venv when it runs (else python3). |
| 4 | SunTrax offline status `evidence_gap` | By definition in `agent.py`: status is `evidence_found` only if document pages were retrieved. The offline HeuristicPlanner ran 5 deterministic tools (obstacles_near, nearest_facilities, energy_estimate, development_findings, planning_considerations; no errors) and retrieved 0 captured-document pages (Polk County local code is not in the corpus; `gaps` empty). So the status is accurate and means "no document evidence", not "tools failed". | Wording clarified in the verification output. |
| 5 | Model configuration | `aerocivic/live.py` (adapter default), `deploy/cloudrun_deploy.sh`, `live_smoke.py` docs, `docs/STAGE_S_COMMANDS.md`: all `gemini-3.5-flash-lite`. **`deploy/preflight_vertex.sh` defaults to `gemini-2.5-flash`, which the repo itself lists as retired (RETIRED_MODELS; deploy comment: retired 2026-10-20).** Also the dry-run label and `live_smoke.py` docstring say "Palm Beach question" while the actual question is the SunTrax/Polk one. | `mac_verify.sh` now exports `VERTEX_MODEL=gemini-3.5-flash-lite` by default. `deploy/` and the eval-gate label left untouched (deployment/hashed config; recommend fixing the preflight default and label after Stage S). |
| 6 | Verification reliability | Piping through `tail` hid live output; gcloud org-policies call could block on a hidden prompt; no timeouts; failures not propagated; system python used. | `mac_verify.sh` rewritten: modes `offline`/`cloud`/`all`; per-step time limits (perl alarm; macOS has no `timeout`); stdin closed; `CLOUDSDK_CORE_DISABLE_PROMPTS=1`; `PING=no`; live output plus full log per mode; summary table; non-zero exit on failure or timeout. `run_all_tests.sh` now exits non-zero on any failure or hash count != 6. Verified in the sandbox: failure propagates (O3 correctly failed without real LangGraph) and the alarm path returns 142. |
| 7 | FAA-7460 ingestion skip | `REUSE_REVIEWED.json` does not exist; `test_ingest` reports "SKIPPED faa-7460: reuse terms not reviewed"; `when_approved.sh` skips any id not in that list. Nothing in this pass writes it. | Preserved. |

Evidence after changes (sandbox): full offline suite passes with exit 0 (test_models 6/6, D9 18/18, planning 47/47), frozen hashes 6/6. Stage S still needs: your Mac re-run of `mac_verify.sh offline` (expect `identical to shim: True`, `test_models` 6/6), then your own APPROVAL.json.

Files changed in this pass: `experimental/scripts/make_models.py`, 6 files in `experimental/web/assets/` (regenerated), `experimental/data/langgraph_reference.json` (+ `.stale_2026-11-27.json` backup), `experimental/scripts/run_all_tests.sh`, `experimental/scripts/mac_verify.sh`, `experimental/docs/STAGE_S_COMMANDS.md`, this file. A stray sandbox log `results/aerocivic_mac_verify_offline.log` (from my sandbox test, where O3 correctly failed for lack of real LangGraph) will be overwritten by your Mac run.

---
## Mac confirmation (2026-11-29 01:00-01:03 ET): all discrepancies resolved. Stage S assessment: GO

`mac_verify.sh offline` on the Mac (Python 3.14.7, LangGraph 1.2.24): ALL STEPS PASSED.
- O1: real LangGraph "trace hashes identical to shim: True" (regenerated reference matches real LangGraph for all 10 questions).
- O2/O3: LangGraph runs `obstacles_near`; the SunTrax question executes obstacles_near, nearest_facilities, energy_estimate, development_findings, planning_considerations; status `evidence_gap` = 0 document pages (expected).
- O4: full suite green, including `test_models` 6/6 (float-residue fix confirmed on macOS) and D9 18/18; frozen hashes 6/6; FAA-7460 still SKIPPED (reuse terms not reviewed).
- O5: Stage S dry run `nothing_was_called: true`, cap $0.05, estimate $0.01, no approval file.

`mac_verify.sh cloud`: ALL STEPS PASSED. Project `aerocivic` ACTIVE; billing linked; 6 APIs enabled; Vertex lists `gemini-3.5-flash-lite` (metadata only); PING=no.

Remaining (non-blocking): genuine 375 px check (Chrome DevTools), presentation screenshots (manual), UI rounds charging-only and total demand to the same "4 MW" when they differ by 48 kW (exact values in findings/exports), `deploy/preflight_vertex.sh` default model still the retired `gemini-2.5-flash` and the dry-run label says "Palm Beach" (both left unchanged; fix after Stage S). Next step belongs to the project owner: write `experimental/APPROVAL.json` and follow `docs/STAGE_S_COMMANDS.md`.
