"""Check a truth outline and repair nested polygons.

    python truth/repair_perimeter.py truth/palisades_perimeter_as_downloaded.geojson truth/palisades_perimeter.geojson

The fire perimeter was downloaded from an ArcGIS service as GeoJSON. That
export wrote the unburned islands inside the fire as separate polygons lying
on top of the main one, where GeoJSON expects them as holes cut out of it.
Software that fills every polygon then counts the islands as burned.

The repair uses the even-odd rule: a point inside an odd number of outlines
is inside the fire, a point inside an even number is outside. Folding the
polygons together with symmetric difference does exactly that.
"""
import json
import sys
from functools import reduce

from shapely.geometry import mapping, shape
from shapely.validation import explain_validity


def repair(geometry):
    """Return a valid geometry in which nested polygons have become holes."""
    parts = list(getattr(geometry, "geoms", [geometry]))
    for part in parts:
        if not part.is_valid:
            raise ValueError(f"a single polygon is itself broken: {explain_validity(part)}")
    return reduce(lambda a, b: a.symmetric_difference(b), parts)


def main(source, target):
    collection = json.load(open(source))
    for feature in collection["features"]:
        before = shape(feature["geometry"])
        print("as downloaded:", "valid" if before.is_valid else explain_validity(before))
        after = repair(before)
        holes = sum(len(p.interiors) for p in getattr(after, "geoms", [after]))
        print(f"repaired: valid={after.is_valid}, holes={holes}")
        feature["geometry"] = mapping(after)
    json.dump(collection, open(target, "w"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
