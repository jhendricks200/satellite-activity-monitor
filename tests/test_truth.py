"""The truth outline must be valid and must cover the officially reported area.

Regression tests for a real fault: the fire perimeter as downloaded held the
unburned islands as separate polygons on top of the main one, so the scoring
mask covered 9,609 hectares where the official figure is 9,489.
"""
import json
from pathlib import Path

import numpy as np
import pytest
import rasterio
from shapely.geometry import MultiPolygon, Polygon, mapping, shape

from monitor import imagery, score
from truth.repair_perimeter import repair

ROOT = Path(__file__).parent.parent
SITE = json.loads((ROOT / "sites.json").read_text())["palisades_fire"]


def square(x0, y0, size):
    return Polygon([(x0, y0), (x0 + size, y0), (x0 + size, y0 + size), (x0, y0 + size)])


def test_repair_turns_a_nested_polygon_into_a_hole():
    nested = MultiPolygon([square(0, 0, 10), square(4, 4, 2)])   # small square lies inside the big one
    assert not nested.is_valid
    fixed = repair(nested)
    assert fixed.is_valid
    assert fixed.area == 100 - 4


def test_repair_leaves_separate_polygons_alone():
    apart = MultiPolygon([square(0, 0, 10), square(20, 20, 2)])
    assert repair(apart).area == 100 + 4


def test_mask_leaves_holes_empty(tmp_path):
    """A hole in the outline must come out as False in the scoring mask."""
    outline = repair(MultiPolygon([square(0, 0, 100), square(40, 40, 20)]))
    path = tmp_path / "outline.geojson"
    path.write_text(json.dumps({"features": [{"geometry": mapping(outline)}]}))
    grid = {"crs": "EPSG:4326", "height": 100, "width": 100,
            "transform": rasterio.transform.from_origin(0, 100, 1, 1)}
    mask = score.truth_mask(path, grid)
    assert mask.sum() == 100 * 100 - 20 * 20
    assert not mask[50, 50]


def test_palisades_outline_is_valid_geometry():
    for feature in json.loads((ROOT / SITE["truth"]).read_text())["features"]:
        assert shape(feature["geometry"]).is_valid


def test_palisades_mask_matches_official_area():
    mask = score.truth_mask(ROOT / SITE["truth"], imagery.site_grid(SITE))
    hectares = mask.sum() * 0.01
    assert hectares == pytest.approx(SITE["truth_hectares"], rel=0.005)


def test_downloaded_outline_is_caught_by_the_area_check():
    """The unrepaired file must fail loudly, never score quietly."""
    mask = score.truth_mask(ROOT / "truth/palisades_perimeter_as_downloaded.geojson", imagery.site_grid(SITE))
    with pytest.raises(ValueError):
        score.check_area(mask, SITE["truth_hectares"])


def test_eaton_outline_is_valid_and_matches_official_area():
    site = json.loads((ROOT / "sites.json").read_text())["eaton_fire"]
    for feature in json.loads((ROOT / site["truth"]).read_text())["features"]:
        assert shape(feature["geometry"]).is_valid
    mask = score.truth_mask(ROOT / site["truth"], imagery.site_grid(site))
    assert mask.sum() * 0.01 == pytest.approx(site["truth_hectares"], rel=0.005)


def test_other_mapped_change_is_left_out_and_window_dating(tmp_path):
    """A second outline is left out of the score, and hits are checked against a date window."""
    import json
    import rasterio
    from monitor import score

    grid = {"crs": "EPSG:32614", "transform": rasterio.transform.from_origin(500000, 3400100, 10, 10),
            "width": 10, "height": 10}

    def square(left, bottom, right, top):   # in grid metres, written as longitude and latitude
        from rasterio.warp import transform
        xs, ys = transform(grid["crs"], "EPSG:4326",
                           [left, right, right, left, left], [bottom, bottom, top, top, bottom])
        return {"type": "Feature", "properties": {},
                "geometry": {"type": "Polygon", "coordinates": [list(map(list, zip(xs, ys)))]}}

    def save(name, feature):
        path = tmp_path / name
        path.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
        return str(path)

    # Truth is the left half (50 pixels). Another mapped change fills the right three columns.
    site = {"truth": save("truth.geojson", square(500000, 3400000, 500050, 3400100)),
            "truth_exclude": save("other.geojson", square(500070, 3400000, 500100, 3400100)),
            "truth_hectares": 0.5, "truth_window": ["2022-01", "2022-12"]}
    months = ["2021-06", "2022-06", "2023-06"]
    first = np.full((10, 10), -1)
    first[:, :3] = 1      # 30 hits dated inside the window
    first[:, 3:5] = 2     # 20 hits dated after it
    first[:, 7:] = 2      # flagged inside the other outline: must not count as false alarms
    result = score.against_truth(first, months, grid, site)
    assert result["precision"] == 1.0 and result["recall"] == 1.0
    assert result["left_out_hectares"] == 0.3
    assert result["hits_dated_in_truth_window"] == 0.6
