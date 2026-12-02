# Basemap options (researched 2026-11-28; NOT integrated)
Goal: a clean vector basemap at statewide zoom, aerial imagery at site level, with attribution kept visible. Today the lab uses CesiumJS with vendored assets, a strict CSP, USGS aerial imagery and an illustrative architectural surface.

| Option | What it is | Licence / terms (from the publishers' pages) | Fit and caveats |
|---|---|---|---|
| MapLibre GL JS + OpenFreeMap styles | Open-source vector renderer; free hosted OpenMapTiles-schema tiles | OpenFreeMap code is MIT; data is OpenStreetMap; attribution to OpenMapTiles and OpenStreetMap is required (MapLibre adds it automatically). The hosted service is provided as-is and may change or stop. | Quickest clean statewide map. A hosted dependency is a risk for a demo; self-hosting the OpenFreeMap stack is possible. Needs a second renderer beside Cesium (CesiumJS does not draw vector tiles) and CSP changes for tile, font and sprite hosts. |
| MapLibre + Protomaps PMTiles | One static OSM-derived file read with HTTP range requests; can be self-hosted | Protomaps code is BSD-3; the tiles are an ODbL Produced Work, so a visible "© OpenStreetMap" is required; Natural Earth parts need no corner attribution. A full planet file is about 120 GB; regional extracts are far smaller. | Best offline and self-hosting story; a Florida extract is small enough to ship. Needs a build step and a host that supports range requests. |
| OSM raster tiles (tile.openstreetmap.org) | The community's own raster tiles | OSM states it cannot provide a free-of-charge tile service for third parties and its tile usage policy must be followed. | Not suitable for a public product or heavy demo use. |
| Keep Cesium and style a flat architectural surface | Current approach | No new licence. | Cheapest; statewide view stays simple, but there are no roads or labels beyond ours. |

**ODbL in one line:** attribution to OpenStreetMap is mandatory and visible; a map image is a Produced Work you may license as you like, but derived databases are share-alike.
**Recommendation (for you to decide):** Protomaps with a Florida extract, rendered by MapLibre in a statewide view that hands off to the existing Cesium site view, with an attribution line always on screen. Do this after the evidence and Gemini work; it adds a renderer and a data build. No library was installed.
