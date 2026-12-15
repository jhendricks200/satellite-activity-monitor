"""Reflectance gap test: does it matter that OSCD is top-of-atmosphere imagery?

    python reflectance_gap.py

Follows docs/M2_PROTOCOL.md. For each fire site, one pass before the fire
and one after are read twice: as Level-1C (top of atmosphere, what OSCD and
so the network's training data are) and as Level-2A (surface reflectance,
what the monitor reads). Both methods run on both versions and are scored
against the official perimeter. The difference in score is the measured
cost of the gap.

Level-2A comes from Earth Search, as everywhere else in this project.
Level-1C comes from Google's public Sentinel-2 bucket, because the Level-1C
bucket behind Earth Search charges the reader.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote

import numpy as np
from rasterio.enums import Resampling

from compare_oscd import load_network
from monitor import imagery, score
from monitor.network import predict
from monitor.pair import pair_mode

BUCKET = "gcp-public-data-sentinel-2"
L1C_FILES = {"blue": "B02", "green": "B03", "red": "B04", "nir": "B08", "swir16": "B11", "swir22": "B12"}
WINDOWS = {"before": ("2024-12-08", "2025-01-06"),   # the 30 days before 7 January 2025
           "after": ("2025-01-21", "2025-03-08")}    # days 14 to 60 after it


def clearest_pass(site, grid, start, end):
    """The Level-2A scene in the window with the most clear pixels over the site."""
    best, best_clear = None, -1.0
    for item in imagery.find_scenes(site, start, end, max_cloud=101):
        scl = imagery.read_band(item.assets["scl"].href, grid, Resampling.nearest)
        clear = float((~np.isin(scl, imagery.BAD_SCL)).mean())
        if clear > best_clear:
            best, best_clear = item, clear
    return best, best_clear


def l1c_band_urls(item):
    """Find the Level-1C files in Google's bucket for the same satellite, tile and day."""
    satellite, tile, day = item.id.split("_")[:3]            # for example S2A, 11SLT, 20250112
    folder = f"tiles/{tile[:2]}/{tile[2]}/{tile[3:]}/"
    listing = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?fields=items/name&prefix="
    names = [o["name"] for o in json.load(urlopen(listing + quote(f"{folder}{satellite}_MSIL1C_{day}"))).get("items", [])]
    return {band: next(f"/vsicurl/https://storage.googleapis.com/{BUCKET}/{n}" for n in names
                       if n.endswith(f"_{code}.jp2")) for band, code in L1C_FILES.items()}


def read_l1c(item, grid, clear):
    """The same pass as Level-1C reflectance on the site grid, masked like the Level-2A read."""
    urls = l1c_band_urls(item)
    with ThreadPoolExecutor(len(imagery.BANDS)) as pool:
        bands = pool.map(lambda b: imagery.read_band(urls[b], grid, Resampling.bilinear), imagery.BANDS)
        stack = np.stack([band.astype("float32") for band in bands])
    stack = (stack - 1000.0) / 10000.0   # products from 2022 on store reflectance x 10,000 plus 1,000
    stack[:, ~clear] = np.nan
    return stack


def main():
    model, network = load_network()
    baseline = json.loads(Path("out/m2/comparison_a.json").read_text())["baseline_pair_mode"]["settings"]
    sites = json.loads(Path("sites.json").read_text())
    result = {}
    for key in ("palisades_fire", "eaton_fire"):
        site = sites[key]
        grid = imagery.site_grid(site)
        truth = score.truth_mask(site["truth"], grid)
        score.check_area(truth, site["truth_hectares"])
        result[key] = {"passes": {}, "band_medians": {}, "scores": {}}

        pictures = {"l1c": {}, "l2a": {}}
        for when, (start, end) in WINDOWS.items():
            item, clear_share = clearest_pass(site, grid, start, end)
            result[key]["passes"][when] = {"scene": item.id, "clear_share": round(clear_share, 3)}
            l2a = imagery.read_scene(item, grid).astype("float32")
            pictures["l2a"][when] = l2a
            pictures["l1c"][when] = read_l1c(item, grid, ~np.isnan(l2a[0]))
            print(key, when, item.id, round(clear_share, 3), flush=True)

        # Pixels unseen on either date are left out of the scoring.
        seen = ~np.isnan(pictures["l2a"]["before"][0]) & ~np.isnan(pictures["l2a"]["after"][0])
        for level in ("l1c", "l2a"):
            before, after = pictures[level]["before"], pictures[level]["after"]
            result[key]["band_medians"][level] = {
                when: {b: round(float(np.nanmedian(pictures[level][when][i])), 4) for i, b in enumerate(imagery.BANDS)}
                for when in WINDOWS}
            maps = {"network": predict(model, before, after) > network["threshold"],
                    "baseline_pair_mode": pair_mode(before, after, baseline["threshold"], baseline["min_pixels"])}
            for method, flagged in maps.items():
                result[key]["scores"][f"{method}_{level}"] = score.scores(flagged[seen], truth[seen])
                print(key, method, level, result[key]["scores"][f"{method}_{level}"], flush=True)

    Path("out/m2/reflectance_gap.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
