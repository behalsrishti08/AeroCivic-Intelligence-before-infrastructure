# Performance: measured (localhost, built-in browser, MacBook Air-class laptop not separately measured)
| Metric | Before | After | How measured |
|---|---|---|---|
| Bytes per cold load | 10.6 MB | 2.79 MB (-74%) | resource transfer sizes, server-side counters |
| Bytes per warm load | not recorded | 4 KB, 37 of 38 requests cached or 304 | same |
| Interactive (warm, localhost) | not recorded | 506 ms (performance mark `aerocivic-interactive`) | in-page mark |
| Search | not recorded | 0.3 to 1.4 ms | in-page timing |
| CPU per frame / redraw | not recorded | 2.5 ms / 6 ms | in-page timing |
What changed: gzip with ETag/304 for static and dynamic responses, lazy data (coverage, graph, traces, frontier), idle prefetch, Cesium request-render mode, resolution cap (min(dpr,1.5)), no skybox, deduplicated and atomically cached imagery tiles.
Not measured (honest gaps): sustained FPS (the pane throttles rendering when hidden), tile latency and regional-transition timings, a fresh cold re-measure after the skybox removal, and Cloud Run. Cloud Run implications by design only: static files are cacheable and gzip-compressed, the lab server is local-only and production is untouched.
