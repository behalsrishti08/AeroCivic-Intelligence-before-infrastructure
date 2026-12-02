/* Charted class airspace at a point, read correctly (bug e5). The FAA layer returns EVERY class area whose footprint contains the point, at any altitude:
   the nationwide Class A (18,000 ft MSL to FL600) contains every point in the contiguous US, and Class B shelves or Class E transition areas may start
   hundreds or thousands of feet up. Reporting the first feature returned ("Class A") is wrong for a surface vertiport. Rule: report what starts at the
   surface; list the layers above with their published floor; Class A is high-altitude only. Mirrors lab/airspace.py (tests compare both). Not for navigation. */
(function (root) {
  "use strict";
  const pick = (o, ks) => { for (const k of ks) if (o && o[k] != null && o[k] !== "") return o[k]; return null; };
  function ft(v, uom) { if (v == null || v === "") return null; const n = +v; if (!isFinite(n) || n < 0) return null; return String(uom || "FT").toUpperCase() === "FL" ? n * 100 : n; }   /* -9998: "up to the overlying airspace" */
  const fmt = n => n == null ? "the overlying airspace" : n >= 18000 && n % 100 === 0 && n > 18000 ? "FL" + n / 100 : n.toLocaleString("en-US") + " ft";
  function interpret(attrs) {
    const L = (attrs || []).map(a => ({ cls: String(pick(a, ["CLASS", "AIRSPACE_CLASS"]) || "").trim().toUpperCase().slice(0, 2), name: pick(a, ["NAME", "LOCAL_TYPE"]), floor: ft(pick(a, ["LOWER_VAL"]), pick(a, ["LOWER_UOM"])), ceil: ft(pick(a, ["UPPER_VAL"]), pick(a, ["UPPER_UOM"])) }))
      .filter(x => x.cls && x.floor != null).sort((a, b) => a.floor - b.floor || a.cls.localeCompare(b.cls));
    const txt = x => `Class ${x.cls}${x.name ? " (" + x.name + ")" : ""} from ${x.floor === 0 ? "the surface" : fmt(x.floor)} to ${fmt(x.ceil)}`;
    const surf = L.filter(x => x.floor === 0), low = L.filter(x => x.floor > 0 && x.floor < 18000), high = L.filter(x => x.floor >= 18000);
    const parts = [];
    if (surf.length) parts.push("At the surface: " + surf.map(txt).join("; ") + ".");
    else parts.push("No Class B, C, D or E area starting at the surface is charted at this point in the FAA layer.");
    if (low.length) parts.push("Above the point: " + low.map(txt).join("; ") + ".");
    if (high.length) parts.push("Class A (18,000 ft MSL and above) covers the whole contiguous US; it does not govern low-altitude vertiport operations.");
    parts.push("Altitudes as published by the FAA service (MSL or AGL is not stated by the layer). Not for navigation; airspace authorisation and 7460-1 notice are separate questions.");
    const s0 = surf[0], l0 = low[0];
    return { surface_class: s0 ? s0.cls : null, surface_name: s0 ? s0.name : null, lowest_class: (s0 || l0 || {}).cls || null, lowest_floor_ft: (s0 || l0) ? (s0 || l0).floor : null,
      high_only: !surf.length && !low.length && high.length > 0, layers: L, summary: parts.join(" "), short: s0 ? `Class ${s0.cls} at the surface` : l0 ? `Class ${l0.cls} from ${fmt(l0.floor)}` : high.length ? "Class A only (18,000 ft+, not applicable)" : "none charted" };
  }
  const api = { interpret };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.AeroAirspace = api;
})(typeof window !== "undefined" ? window : this);
