"""Pick the two construction validation sites from the USPVDB by the frozen rule.

    python -m truth.pick_solar path/to/uspvdb.geojson

The rule is in docs/M3_CONSTRUCTION_PROTOCOL.md: facilities that began
operating in 2024, greenfield, ground-mounted, not agrivoltaic. A facility
is every record with the same eia_id. Site A is the largest facility east of
100 degrees west, site B the largest at or west of it. Writes one GeoJSON
file per site with the facility's outlines.
"""
import json
import sys
from collections import defaultdict

from shapely.geometry import box, shape
from shapely.ops import unary_union

YEAR = 2024
MARGIN_DEGREES = 0.05   # only used to gather neighbours; the 1 km bounding box is set in sites.json


def candidates(features):
    """Group the records that pass the rule into facilities: eia_id -> list of records."""
    groups = defaultdict(list)
    for feature in features:
        p = feature["properties"]
        if (p["p_year"] == YEAR and p["p_type"] == "greenfield"
                and p["p_sys_type"] == "ground" and p["p_agrivolt"] == "non-agrivoltaic"):
            groups[p["eia_id"]].append(feature)
    return groups


def largest(groups, east):
    """The facility with the largest summed p_area on one side of 100 degrees west."""
    def centre_lon(records):
        return sum(r["properties"]["xlong"] for r in records) / len(records)
    side = {k: v for k, v in groups.items() if (centre_lon(v) > -100) == east}
    ranked = sorted(side.items(), key=lambda kv: -sum(r["properties"]["p_area"] for r in kv[1]))
    return ranked


def write(path, features):
    json.dump({"type": "FeatureCollection", "features": features}, open(path, "w"))


def main(path):
    features = json.load(open(path))["features"]
    groups = candidates(features)
    year_count = sum(f["properties"]["p_year"] == YEAR for f in features)
    print(f"{year_count} records with p_year {YEAR}; {len(groups)} facilities pass the rule")
    for label, east in (("a", True), ("b", False)):
        ranked = largest(groups, east)
        eia_id, records = ranked[0]
        props = records[0]["properties"]
        area = sum(r["properties"]["p_area"] for r in records)
        outline = unary_union([shape(r["geometry"]) for r in records])
        west, south, east_, north = outline.bounds
        print(f"site {label}: {props['p_name']} ({props['p_county']} County, {props['p_state']}), eia_id {eia_id}, "
              f"{len(records)} records, {area / 10000:.1f} ha, valid: {all(shape(r['geometry']).is_valid for r in records)}, "
              f"bounds {west:.4f} {south:.4f} {east_:.4f} {north:.4f}")
        print("   runners-up:", [(v[0]["properties"]["p_name"], round(sum(r["properties"]["p_area"] for r in v) / 10000))
                                 for _, v in ranked[1:4]])
        write(f"truth/solar_{label}_outline.geojson", records)
        # Other facilities near this one, whatever their year, would be real change that is not
        # this facility's. They are listed so their outlines can be left out of scoring if any
        # falls inside the site's bounding box. (None did: see RESULTS.md.)
        near = box(west - MARGIN_DEGREES, south - MARGIN_DEGREES, east_ + MARGIN_DEGREES, north + MARGIN_DEGREES)
        others = [f for f in features if f["properties"]["eia_id"] != eia_id and shape(f["geometry"]).intersects(near)]
        print("   other facilities within about 5 km:", [f["properties"]["p_name"] for f in others])


if __name__ == "__main__":
    main(sys.argv[1])
