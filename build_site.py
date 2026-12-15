"""Build the website's pictures and data from the monitor's results.

    python build_site.py

Reads the monthly pictures in data/ (built by run.py), reruns the selected
detector on them, and writes site/img/ and site/data.json. The page itself
(site/index.html, style.css, app.js) is written by hand and only reads
data.json.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

import run
from monitor import detect, render, score

SITE = Path("site")
NEW = (255, 222, 54, 235)      # change that began since the previous frame: highlighter yellow
EARLIER = (95, 205, 228, 170)  # change that began before that: pale blue
OUTLINE = (255, 255, 255, 255)
MAX_WIDTH = 1400               # wider pictures are shrunk to this for the web
MIN_WIDTH = 700                # narrower pictures are enlarged by a whole number to reach this

WINDOWS = {  # site -> the run window used for it
    "alabuga": ("2019-04-01", "2026-11-30"),
    "yelabuga_control": ("2019-04-01", "2026-11-30"),
    "palisades_fire": ("2022-01-01", "2025-07-31"),
    "eaton_fire": ("2022-01-01", "2025-07-31"),
    "tuapse_refinery": ("2022-04-01", "2026-11-30"),
    "shahroud_missile": ("2022-01-01", "2026-11-30"),
    "solar_orion": ("2019-01-01", "2025-10-31"),
    "solar_gemini": ("2019-01-01", "2025-10-31"),
}
# Validation sites, in the order of their tabs.
CHECKED = ["eaton_fire", "palisades_fire", "yelabuga_control", "solar_orion", "solar_gemini"]
# Validation sites whose two pictures are chosen by hand: the same summer month before and after.
CHECK_PICTURES = {
    "solar_orion": {"before": "2020-07", "after": "2025-07"},
    "solar_gemini": {"before": "2020-07", "after": "2025-07", "gain": 2.3},
}
# Monitored sites: the earlier picture, and the later pictures to step through.
MONITORED = {
    # One July at a time (the only month fully clear every year), then the latest month.
    "alabuga": {"before": "2020-07",
                "frames": ["2021-07", "2022-07", "2023-07", "2024-07", "2025-07", "2026-07", "2026-10"]},
    # Two summers, then the month before and the month after the reported April 2026 strikes.
    "tuapse_refinery": {"before": "2023-07",
                        "frames": ["2024-07", "2025-07", "2026-03", "2026-05", "2026-07", "2026-10"]},
    # Pictures either side of the June 2025 strikes and of the war that began on 28 February 2026.
    # The site is 12 km wide, so the pictures show only the built-up part: rows and columns of the grid.
    "shahroud_missile": {"before": "2023-07",
                         "frames": ["2024-07", "2025-05", "2025-10", "2026-02", "2026-05", "2026-10"],
                         "window": (slice(100, 500), slice(200, 700)), "gain": 2.3},
}


def web_size(width, height):
    """The size a picture is saved at: shrunk if very wide, enlarged if small."""
    if width > MAX_WIDTH:
        return MAX_WIDTH, round(height * MAX_WIDTH / width)
    factor = -(-MIN_WIDTH // width) if width < MIN_WIDTH else 1   # rounds up
    return width * factor, height * factor


def save_picture(composite, path, gain=3.5):
    """gain brightens the picture. Bright desert needs less of it than forest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.fromarray(render.true_colour(composite.astype("float32"), gain))
    image.resize(web_size(*image.size), Image.LANCZOS).save(path, quality=88)
    return str(path.relative_to(SITE))


def save_overlay(layers, shape, path):
    """layers: list of (boolean mask, RGBA colour), painted in order onto a see-through picture."""
    rgba = np.zeros(shape + (4,), np.uint8)
    for mask, colour in layers:
        rgba[mask] = colour
    image = Image.fromarray(rgba)
    image.resize(web_size(*image.size), Image.NEAREST).save(path, optimize=True)
    return str(path.relative_to(SITE))


def outline(mask, width=4):
    return mask & ~ndimage.binary_erosion(mask, iterations=width)


def load(key, sites):
    site = sites[key]
    months, stack, scenes, grid = run.load_composites(key, site, *WINDOWS[key])
    reference = [m for m in months if site["reference"][0] <= m <= site["reference"][1]]
    first = detect.detect(stack, months, reference, site.get("cropland_filter", True))
    return site, months, stack, scenes, grid, first


def base_entry(key, site, months, scenes, first):
    return {
        "key": key, "name": site["name"], "what": site["what"], "sources": site["sources"],
        "site_hectares": round(first.size * 0.01),
        "flagged_hectares": round(float((first >= 0).sum()) * 0.01, 1),
        "flagged_percent": round(100 * float((first >= 0).mean()), 2),
        "months_used": len(months),
        # A scene is one image tile from one overflight. Where tiles overlap, one overflight
        # gives two scenes, so the count of distinct dates is given as well.
        "scenes_used": sum(len(ids) for ids in scenes.values()),
        "dates_used": len({scene_id.split("_")[2] for ids in scenes.values() for scene_id in ids}),
        "first_month": months[0], "last_month": months[-1],
        "size": list(web_size(first.shape[1], first.shape[0])),
        # run.py leaves out the snow months unless the site says otherwise
        "skips_winter": site.get("skip_months") != [],
    }


def build_monitored(key, sites):
    site, months, stack, scenes, grid, first = load(key, sites)
    folder = SITE / "img" / key
    entry = base_entry(key, site, months, scenes, first)
    before = MONITORED[key]["before"]
    # The part of the site the pictures show. Numbers always cover the whole site.
    rows, columns = MONITORED[key].get("window", (slice(None), slice(None)))
    shown = first[rows, columns]
    gain = MONITORED[key].get("gain", 3.5)
    entry["size"] = list(web_size(shown.shape[1], shown.shape[0]))
    entry["before"] = {"month": before,
                       "image": save_picture(stack[months.index(before)][:, rows, columns], folder / "before.jpg", gain)}
    entry["frames"] = []
    previous = months.index(site["reference"][1]) if site["reference"][1] in months else 0
    for month in MONITORED[key]["frames"]:
        t = months.index(month)
        new = (shown > previous) & (shown <= t)
        earlier = (shown >= 0) & (shown <= previous)
        entry["frames"].append({
            "month": month,
            "image": save_picture(stack[t][:, rows, columns], folder / f"{month}.jpg", gain),
            "overlay": save_overlay([(earlier, EARLIER), (new, NEW)], shown.shape, folder / f"{month}_change.png"),
            "hectares_so_far": round(float(((first >= 0) & (first <= t)).sum()) * 0.01, 1),
            "scenes": scenes[month],
        })
        previous = t
    # Hectares by estimated change month, for the timeline. Months with no change are kept as zero.
    reference_end = site["reference"][1]
    entry["timeline"] = [{"month": m, "hectares": round(float((first == t).sum()) * 0.01, 1)}
                         for t, m in enumerate(months) if m > reference_end]
    return entry


def build_checked(key, sites):
    """A validation or control site: one before picture, one after, what was flagged, and the truth."""
    site, months, stack, scenes, grid, first = load(key, sites)
    folder = SITE / "img" / key
    pictures = CHECK_PICTURES.get(key, {})
    last_reference = site["reference"][1] if site["reference"][1] in months else [m for m in months if m <= site["reference"][1]][-1]
    before_month, after_month = pictures.get("before", last_reference), pictures.get("after", months[-1])
    gain = pictures.get("gain", 3.5)
    entry = base_entry(key, site, months, scenes, first)
    entry["before"] = {"month": before_month,
                       "image": save_picture(stack[months.index(before_month)], folder / "before.jpg", gain)}
    entry["after"] = {"month": after_month,
                      "image": save_picture(stack[months.index(after_month)], folder / "after.jpg", gain)}
    entry["flagged"] = save_overlay([(first >= 0, NEW)], first.shape, folder / "flagged.png")
    if "truth" in site:
        truth = score.truth_mask(site["truth"], grid)
        score.check_area(truth, site["truth_hectares"])
        entry["perimeter"] = save_overlay([(outline(truth), OUTLINE)], first.shape, folder / "perimeter.png")
        entry["truth_check"] = score.against_truth(first, months, grid, site)
    return entry


def main():
    sites = json.loads(Path("sites.json").read_text())
    data = {
        "monitored": [build_monitored(key, sites) for key in MONITORED],
        "checked": [build_checked(k, sites) for k in CHECKED],
        # Written by construction_check.py: both solar sites, with the cropland filter on and off.
        "construction": json.loads(Path("out/construction/results.json").read_text()),
        # Written by compare_construction.py and train_prithvi.py: three versions on unseen sites.
        "versions": {
            "solar": json.loads(Path("out/m4/track_s.json").read_text()),
            "cities": json.loads(Path("out/m4/track_b.json").read_text()),
            "guard": json.loads(Path("out/m4/guard.json").read_text()),
            "speed": json.loads(Path("out/m4/speed.json").read_text()),
            "training": {size: {track: {k: v for k, v in json.loads(Path(f"models/prithvi_{size}_{track}.json").read_text()).items()
                                        if k != "epochs"} for track in ("solar", "oscd")} for size in ("tiny", "100M")},
            # Written by colab_v5.py on a rented graphics card: the largest size, and the smallest trained again there.
            "on_card": {name: {k: v for k, v in json.loads(Path(f"out/m4/{folder}/v5_results.json").read_text()).items() if k != "training"}
                        | {"training_seconds": {t: log["training_seconds"] for t, log in
                                                json.loads(Path(f"out/m4/{folder}/v5_results.json").read_text())["training"].items()}}
                        for name, folder in (("300M", "v5"), ("tiny", "v5_tiny_on_card"))},
        },
        "comparison_a": json.loads(Path("out/m2/comparison_a.json").read_text()),
        "comparison_b": json.loads(Path("out/m2/comparison_b.json").read_text()),
        "reflectance_gap": json.loads(Path("out/m2/reflectance_gap.json").read_text()),
    }
    (SITE / "data.json").write_text(json.dumps(data, indent=1))
    print("wrote", SITE / "data.json")


if __name__ == "__main__":
    main()
