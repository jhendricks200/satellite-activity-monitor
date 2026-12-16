"""Build the Scarlet comparison from two public Sentinel-2A rasters and the saved test grid.

Run from the repository root with python build_scarlet.py. The July 6 observations
provide visual context only. The solar model used the summer composites.
"""
import json
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.vrt import WarpedVRT

from monitor import imagery, score

ROOT = Path(__file__).resolve().parent
KEY = "solar_test_west_1"
OUTPUT = ROOT / "site/img/scarlet"
CATALOG = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/10/S/GF"
SCENES = {2019: "S2A_10SGF_20190706_1_L2A", 2025: "S2A_10SGF_20250706_0_L2A"}
# The colour classes are mutually exclusive. Other farms are transparent.
HIT, FALSE_ALARM, MISS = (44, 191, 243, 191), (255, 191, 56, 222), (255, 255, 255, 216)


def test_layer(site, grid):
    features = json.loads((ROOT / site["truth"]).read_text())["features"]
    truth = score.mask_from_features([f for f in features if f["properties"]["own"]], grid)
    other = score.mask_from_features([f for f in features if not f["properties"]["own"]], grid)
    keep = truth | ~other
    with np.load(ROOT / "out/m4/v5/flag_maps_300M.npz") as maps:
        prediction = maps[KEY + "_solar"].astype(bool)
    results = json.loads((ROOT / "out/m4/v5/v5_results.json").read_text())
    expected = results["track_s"]["farms"][KEY]["own weights"]
    for field, value in score.scores(prediction[keep], truth[keep]).items():
        if value != expected[field]:
            raise ValueError(f"Scarlet {field}: got {value}, expected {expected[field]}")
    layer = np.zeros(truth.shape + (4,), dtype=np.uint8)
    layer[truth & prediction] = HIT
    layer[~truth & prediction & keep] = FALSE_ALARM
    layer[truth & ~prediction] = MISS
    return layer


def main():
    site = json.loads((ROOT / "comparison_sites.json").read_text())[KEY]
    grid = imagery.site_grid(site)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(test_layer(site, grid)).save(OUTPUT / "scored.png", optimize=True)
    for year, scene in SCENES.items():
        url = f"{CATALOG}/{year}/7/{scene}/TCI.tif"
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(url) as src:
            with WarpedVRT(src, **grid) as vrt:
                rgb = vrt.read([1, 2, 3])
        if not rgb.any(axis=0).all():
            raise ValueError(f"Missing data in {scene}")
        Image.fromarray(rgb.transpose(1, 2, 0)).save(OUTPUT / f"{year}.jpg", quality=94)


if __name__ == "__main__":
    main()
