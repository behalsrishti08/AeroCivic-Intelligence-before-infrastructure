"""Charted class airspace at a point, read correctly (bug e5). Mirror of web/airspace.js; see the comment there. The FAA layer returns every class area whose
footprint contains the point at any altitude (Class A, 18,000 ft MSL to FL600, contains every point in the contiguous US). Report what starts at the surface,
list higher floors, and never present Class A as the airspace of a surface site. Not for navigation."""
from __future__ import annotations

def _ft(v, uom):
    try: n = float(v)
    except (TypeError, ValueError): return None
    if n < 0: return None                       # -9998 = up to the overlying airspace
    return n * 100 if str(uom or "FT").upper() == "FL" else n

def interpret(attrs):
    L = []
    for a in attrs or []:
        c = str(a.get("CLASS") or a.get("AIRSPACE_CLASS") or "").strip().upper()[:2]; f = _ft(a.get("LOWER_VAL"), a.get("LOWER_UOM"))
        if c and f is not None: L.append(dict(cls=c, name=a.get("NAME") or a.get("LOCAL_TYPE"), floor=f, ceil=_ft(a.get("UPPER_VAL"), a.get("UPPER_UOM"))))
    L.sort(key=lambda x: (x["floor"], x["cls"]))
    surf = [x for x in L if x["floor"] == 0]; low = [x for x in L if 0 < x["floor"] < 18000]; high = [x for x in L if x["floor"] >= 18000]
    s0 = surf[0] if surf else None; l0 = low[0] if low else None
    return dict(surface_class=s0["cls"] if s0 else None, lowest_class=(s0 or l0 or {}).get("cls"), lowest_floor_ft=(s0 or l0 or {}).get("floor"),
                high_only=not surf and not low and bool(high), layers=L)
