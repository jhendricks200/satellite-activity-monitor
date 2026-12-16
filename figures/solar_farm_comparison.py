"""One picture for a post: the original detector and Prithvi 100M on one held-out solar farm.

    python -m figures.solar_farm_comparison <out.png>

Four panels at one Sentinel-2 pixel per picture pixel, so nothing is
resampled or smoothed: before, after, and the after picture with each
version's flagged pixels in red and the scored outline in white. The flag
maps are the ones compare_construction.py saved in out/m4/ and the scores
are read from out/m4/track_s.json. The two scenes are single overflights
read onto the site grid with nearest-pixel placement (red, green, blue as
stored, divided by 10,000) and kept in data/figures/.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pystac_client import Client
from rasterio.enums import Resampling

from monitor import imagery, score

KEY = "solar_test_east_2"
MATH, PRITHVI = "V1, cropland filter off", "V4 Prithvi 100M"
MAPS = {MATH: "V1_off", PRITHVI: "V4_Prithvi_100M"}
SCENES = {"before": "S2B_15STT_20190711_1_L2A", "after": "S2C_15STT_20250724_0_L2A"}   # the clearest July overflights
CACHE = Path("data/figures")
CROP = (4, 964, 54, 714)                      # rows and columns of the site grid shown in every panel
WIDTH, HEIGHT, GAP, TOP = 2880, 1620, 48, 372
PAPER, INK, SOFT, RED = (15, 17, 20), (242, 242, 238), (165, 170, 176), (255, 48, 48)
FONTS = "/usr/share/fonts/opentype/inter/"


def font(weight, size):
    path = Path(FONTS) / f"Inter-{weight}.otf"
    return ImageFont.truetype(str(path), size) if path.is_file() else ImageFont.load_default(size=size)


def scene(name, grid):
    """Red, green and blue of one overflight on the site grid, and the time it was taken. Read once, then kept."""
    path = CACHE / f"{KEY}_{name}.npy"
    item = next(Client.open(imagery.CATALOG).search(collections=["sentinel-2-l2a"], ids=[SCENES[name]]).items())
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(path, np.stack([imagery.read_band(item.assets[band].href, grid, Resampling.nearest) for band in ("red", "green", "blue")]))
    return np.load(path).astype("float32"), item.datetime


def true_colour(dn):
    """Red, green, blue reflectance to a picture. One fixed stretch for every panel."""
    return (np.clip(dn[:, CROP[0]:CROP[1], CROP[2]:CROP[3]] / 10000 / 0.20, 0, 1) ** (1 / 1.5) * 255).transpose(1, 2, 0)


def edge(mask):
    """The pixels just inside and just outside the outline: a line two pixels thick."""
    grown, shrunk = mask.copy(), mask.copy()
    for axis in (0, 1):
        for step in (1, -1):
            grown |= np.roll(mask, step, axis)
            shrunk &= np.roll(mask, step, axis)
    return grown & ~shrunk


def main(out):
    site = json.loads(Path("comparison_sites.json").read_text())[KEY]
    results = json.loads(Path("out/m4/track_s.json").read_text())
    farm, pooled = results["farms"][KEY]["versions"], results["all_four_farms"]
    grid = imagery.site_grid(site)
    outlines = json.load(open(site["truth"]))["features"]
    truth = score.mask_from_features([f for f in outlines if f["properties"]["own"]], grid)
    cut = lambda a: a[CROP[0]:CROP[1], CROP[2]:CROP[3]]
    (before, taken_before), (after, taken_after) = scene("before", grid), scene("after", grid)
    before, after = true_colour(before), true_colour(after)

    panels = [before, after]
    for version in (MATH, PRITHVI):
        flagged = cut(np.load(f"out/m4/{KEY}_{MAPS[version]}.npy"))
        picture = after.copy()
        picture[flagged] = 0.42 * picture[flagged] + 0.58 * np.array(RED)
        picture[cut(edge(truth))] = 255
        panels.append(picture)

    day = lambda taken: f"{taken.day} {taken:%B %Y}"
    line = lambda v: f"F1 {farm[v]['f1']:.3f} here  ·  {pooled[v]['f1']:.3f} across all four farms"
    found = lambda v: (f"Found {farm[v]['hit_hectares']:.0f} of {farm[v]['hit_hectares'] + farm[v]['missed_hectares']:.0f} ha"
                       f"  ·  {farm[v]['false_alarm_hectares']:.0f} ha flagged outside")
    heads = [("Before", ""), ("After", ""), ("Math detector", line(MATH)), ("Fine-tuned Prithvi 100M", line(PRITHVI))]
    notes = [f"Sentinel-2, {day(taken_before)}", f"Sentinel-2, {day(taken_after)}", found(MATH), found(PRITHVI)]

    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(canvas)
    wide, tall = CROP[3] - CROP[2], CROP[1] - CROP[0]
    draw.text((GAP, 44), "One solar farm, two change detectors", font=font("Bold", 64), fill=INK)
    draw.text((GAP, 132), f"{site['name'].replace(', TX', ', Texas')}. A held-out test farm: neither detector was trained or tuned on it.",
              font=font("Regular", 34), fill=SOFT)
    x = GAP
    draw.rectangle((x, 196, x + 34, 230), fill=tuple(int(0.58 * c + 0.42 * 90) for c in RED))
    draw.text((x + 50, 192), "flagged as changed", font=font("Medium", 32), fill=INK)
    x += 50 + int(draw.textlength("flagged as changed", font=font("Medium", 32))) + 56
    draw.rectangle((x, 196, x + 34, 230), outline=(255, 255, 255), width=3)
    draw.text((x + 50, 192), "what was really built: the mapped panel area (USGS and Berkeley Lab solar database)", font=font("Medium", 32), fill=INK)
    for i, (picture, (head, sub), note) in enumerate(zip(panels, heads, notes)):
        left = GAP + i * (wide + GAP)
        draw.text((left, TOP - 104), head, font=font("Bold", 46), fill=INK)
        draw.text((left, TOP - 46), sub, font=font("Medium", 30), fill=INK)
        canvas.paste(Image.fromarray(picture.astype("uint8")), (left, TOP))
        draw.text((left, TOP + tall + 16), note, font=font("Regular", 30), fill=SOFT)
    bar = GAP + 24, TOP + tall - 36                     # 200 pixels of 10 m
    draw.rectangle((bar[0] - 12, bar[1] - 44, bar[0] + 212, bar[1] + 14), fill=PAPER)
    draw.rectangle((bar[0], bar[1], bar[0] + 200, bar[1] + 5), fill=INK)
    draw.text((bar[0], bar[1] - 38), "2 km", font=font("Medium", 28), fill=INK)
    foot = ("Sentinel-2 L2A at 10 m, one picture pixel per satellite pixel, the same crop and colour stretch in every panel. "
            "Contains modified Copernicus Sentinel data 2019 and 2025.")
    foot2 = (f"Math detector: the original per-pixel rule on {results['farms'][KEY]['months_used']} monthly pictures, in its better-scoring setting. "
             "Prithvi-EO-2.0 100M: fine-tuned on 24 other solar farms. F1 under a protocol frozen before the test farms were opened.")
    draw.text((GAP, HEIGHT - 150), foot, font=font("Regular", 27), fill=SOFT)
    draw.text((GAP, HEIGHT - 108), foot2, font=font("Regular", 27), fill=SOFT)
    canvas.save(out, optimize=True)
    print("wrote", out, canvas.size, {v: (farm[v]["f1"], pooled[v]["f1"]) for v in (MATH, PRITHVI)}, notes)


if __name__ == "__main__":
    main(*sys.argv[1:])
