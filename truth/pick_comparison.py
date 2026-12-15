"""Pick the sites for the construction comparison by the frozen rule.

    python -m truth.pick_comparison path/to/uspvdb.geojson

The rule is in docs/M4_COMPARISON_PROTOCOL.md. Uses the database fields and
the outlines only. No imagery is read. Writes comparison_sites.json (one
entry per site, in the same form as sites.json, plus its role) and one
GeoJSON file per site under truth/comparison/ holding every mapped solar
outline inside the site's box, each with the year it began operating and
whether it belongs to the site's own facility.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from shapely.geometry import box, shape
from shapely.ops import unary_union

from monitor import imagery, score

SEEN = {66941: "solar_orion", 63352: "solar_gemini"}   # the two farms of the first test
KEEP_AWAY_KM = 20
OUT = Path("truth/comparison")


def facilities(features, years):
    """eia_id -> records, for facilities that pass the rule and began operating in the given years."""
    groups = defaultdict(list)
    for feature in features:
        p = feature["properties"]
        if (p["p_year"] in years and p["p_type"] == "greenfield"
                and p["p_sys_type"] == "ground" and p["p_agrivolt"] == "non-agrivoltaic"):
            groups[p["eia_id"]].append(feature)
    return groups


def centre(records):
    n = len(records)
    return (sum(r["properties"]["xlong"] for r in records) / n, sum(r["properties"]["ylat"] for r in records) / n)


def area(records):
    return sum(r["properties"]["p_area"] for r in records) / 10000   # hectares


def ranked(groups, east):
    side = {k: v for k, v in groups.items() if (centre(v)[0] > -100) == east}
    return sorted(side.items(), key=lambda kv: -area(kv[1]))


def km_between(a, b):
    mean_lat = math.radians((a[1] + b[1]) / 2)
    return 111.32 * math.hypot((a[0] - b[0]) * math.cos(mean_lat), a[1] - b[1])


def site_entry(key, role, eia_id, records, features):
    """The site in sites.json form, and its outline file. Returns None if the outline fails the area check."""
    lon, lat = centre(records)
    west, south, east, north = unary_union([shape(r["geometry"]) for r in records]).bounds
    dlat, dlon = 1 / 111.32, 1 / (111.32 * math.cos(math.radians(lat)))
    bbox = [round(west - dlon, 4), round(south - dlat, 4), round(east + dlon, 4), round(north + dlat, 4)]
    props = records[0]["properties"]
    site = {"name": f"{props['p_name']}, {props['p_county']} County, {props['p_state']}", "role": role,
            "eia_id": eia_id, "p_year": props["p_year"], "lon": round(lon, 4), "lat": round(lat, 4), "bbox": bbox,
            "reference": ["2019-01", "2020-12"], "skip_months": [],
            "truth": str(OUT / f"{key}.geojson"), "truth_hectares": round(area(records), 1),
            "truth_window": ["2022-01", "2024-12"]}
    # Every mapped outline that touches the box, the site's own and anyone else's.
    inside = [f for f in features if shape(f["geometry"]).intersects(box(*bbox))]
    out = [{"type": "Feature", "geometry": f["geometry"],
            "properties": {"own": f["properties"]["eia_id"] == eia_id, "p_year": f["properties"]["p_year"],
                           "eia_id": f["properties"]["eia_id"], "p_area": f["properties"]["p_area"]}} for f in inside]
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump({"type": "FeatureCollection", "features": out}, open(site["truth"], "w"))
    # The area check, on the grid the imagery will use.
    own = {"type": "FeatureCollection", "features": [f for f in out if f["properties"]["own"]]}
    on_grid = score.mask_from_features(own["features"], imagery.site_grid(site)).sum() * 0.01
    site["truth_hectares_on_grid"] = round(float(on_grid), 1)
    return site, abs(on_grid - area(records)) / area(records)


def main(path):
    features = json.load(open(path))["features"]
    sites, taken = {}, []            # taken: centres of the seen and test sites

    year_2024 = facilities(features, {2024})
    for eia_id in SEEN:
        taken.append(centre(year_2024[eia_id]))
    for east in (True, False):
        chosen = 0
        for rank, (eia_id, records) in enumerate(ranked(year_2024, east), start=1):
            if rank == 1:
                assert eia_id in SEEN, "the largest on each side is a seen site"
                continue
            key = f"solar_test_{'east' if east else 'west'}_{chosen + 1}"
            site, off = site_entry(key, "test", eia_id, records, features)
            if off > 0.01:
                print(f"rank {rank} {site['name']}: outline {off:.1%} off its area, replaced by the next largest")
                continue
            sites[key] = site
            taken.append(centre(records))
            chosen += 1
            print(f"{key}: rank {rank}, {site['name']}, {site['truth_hectares']} ha")
            if chosen == 2:
                break

    years = facilities(features, {2021, 2022, 2023, 2024})
    for east in (True, False):
        side = "east" if east else "west"
        far = [(k, v) for k, v in ranked(years, east)
               if all(km_between(centre(v), t) > KEEP_AWAY_KM for t in taken)]
        for rank, (eia_id, records) in enumerate(far[:16], start=1):
            role = "validation" if rank % 4 == 0 else "training"
            key = f"solar_{role[:5]}_{side}_{rank:02d}"
            site, off = site_entry(key, role, eia_id, records, features)
            if off > 0.02:
                print(f"{key} {site['name']}: outline {off:.1%} off its area, dropped")
                Path(site["truth"]).unlink()
                continue
            sites[key] = site
    roles = defaultdict(int)
    for site in sites.values():
        roles[site["role"]] += 1
    print(dict(roles), "total hectares of training farms:",
          round(sum(s["truth_hectares"] for s in sites.values() if s["role"] == "training")))
    Path("comparison_sites.json").write_text(json.dumps(sites, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
