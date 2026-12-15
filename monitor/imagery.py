"""Find Sentinel-2 scenes over a site and read them onto one fixed 10 m grid.

A scene is one image tile from one overflight. Two tiles can overlap a site,
so one overflight can give two scenes.

Imagery comes from the Earth Search catalog (Element 84), which serves the
Sentinel-2 L2A archive on AWS as cloud-optimised GeoTIFFs. No login is needed.

Band detail differs: blue, green, red and near-infrared are 10 m a pixel;
the two shortwave infrared bands and the scene classification are 20 m.
Everything is resampled onto one 10 m grid so the bands line up. Resampling
adds no detail, so anything built on shortwave infrared is 20 m information.
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds
from pystac_client import Client

CATALOG = "https://earth-search.aws.element84.com/v1"
BANDS = ["blue", "green", "red", "nir", "swir16", "swir22"]

# Scene classification (SCL) codes that are not a clear view of the ground:
# 0 no data, 1 saturated, 3 cloud shadow, 8 and 9 cloud, 10 cirrus, 11 snow.
BAD_SCL = [0, 1, 3, 8, 9, 10, 11]


def utm_crs(lon, lat):
    """EPSG code of the UTM zone that contains the point."""
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def site_grid(site, pixel=10):
    """A fixed grid for the site: CRS, transform, width, height."""
    crs = utm_crs(site["lon"], site["lat"])
    left, bottom, right, top = transform_bounds("EPSG:4326", crs, *site["bbox"])
    width = int((right - left) // pixel)
    height = int((top - bottom) // pixel)
    transform = rasterio.transform.from_origin(left, top, pixel, pixel)
    return {"crs": crs, "transform": transform, "width": width, "height": height}


def find_scenes(site, start, end, max_cloud=50):
    """L2A scenes over the site between two dates, oldest first.

    Scenes whose whole tile is rated max_cloud percent cloud or more are left
    out here. The rest are masked pixel by pixel in read_scene.
    """
    search = Client.open(CATALOG).search(
        collections=["sentinel-2-l2a"],
        bbox=site["bbox"],
        datetime=f"{start}/{end}",
        query={"eo:cloud_cover": {"lt": max_cloud}},
    )
    scenes = sorted(search.items(), key=lambda item: item.datetime)
    # The same scene can be listed twice when it was reprocessed; keep one.
    seen, unique = set(), []
    for item in scenes:
        key = (item.datetime.date(), item.properties["grid:code"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def read_band(href, grid, resampling):
    """Read one band file onto the site grid."""
    with rasterio.open(href) as src:
        with WarpedVRT(src, crs=grid["crs"], transform=grid["transform"],
                       width=grid["width"], height=grid["height"],
                       resampling=resampling) as vrt:
            return vrt.read(1)


def read_scene(item, grid, min_clear=0.1):
    """Return a (bands, height, width) float array with unclear pixels set to NaN.

    Reads the scene classification layer first and skips the scene if less
    than min_clear of the site is a clear view of the ground. The bar is low
    because a site near a tile edge is only partly inside each tile; the
    monthly composite stitches the parts together. Returns None
    for a skipped scene.
    """
    scl = read_band(item.assets["scl"].href, grid, Resampling.nearest)
    clear = ~np.isin(scl, BAD_SCL)
    if clear.mean() < min_clear:
        return None
    # The six band files are fetched at the same time; the wait is the network.
    with ThreadPoolExecutor(len(BANDS)) as pool:
        bands = pool.map(lambda b: read_band(item.assets[b].href, grid, Resampling.bilinear), BANDS)
        stack = np.stack([band.astype("float32") for band in bands])
    stack[:, ~clear] = np.nan
    return (stack / 10000.0).astype("float16")  # surface reflectance, 0 to 1; 16-bit to save memory
