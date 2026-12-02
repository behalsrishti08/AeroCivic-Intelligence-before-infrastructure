"""City labels DERIVED from the inventory: mean location of the facilities the dataset assigns to each city. This is NOT a gazetteer and NOT a city boundary or centre.
Status is derived_measurement; it exists to orient the viewer."""
from collections import defaultdict
def build(inv, top=60):
    d = defaultdict(list)
    for f in inv.get("features", []):
        pr = f["properties"]; c = (pr.get("city") or "").strip()
        if c and pr.get("feature_status") == "verified_geographic": d[c.title()].append(f["geometry"]["coordinates"])
    rows = [dict(name=k, lon=round(sum(p[0] for p in v) / len(v), 4), lat=round(sum(p[1] for p in v) / len(v), 4), facilities=len(v)) for k, v in d.items()]
    rows.sort(key=lambda r: (-r["facilities"], r["name"]))
    return dict(kind="derived_city_labels", feature_status="derived_measurement", cities_total=len(rows), labels=rows[:top],
                method="Mean of the locations of facilities that the cited dataset assigns to the city. Not a boundary or an official city centre.",
                label="DERIVED: label position is an average of facility locations, not an official city centre.")
