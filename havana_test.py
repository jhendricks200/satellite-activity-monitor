"""Run the frozen Havana single-scene test. Follows docs/M5_HAVANA_PROTOCOL.md.

    python havana_test.py prepare   # before the freeze: water mask, history, quiet days
    python havana_test.py run       # after the 28 December scene publishes
    python havana_test.py grade truth/havana/damage.geojson   # when outlines exist

The detectors are imported from monitor/pair.py and monitor/detect.py and are
not changed. Every number the test depends on is in the block below. Do not
edit this file after the commit that adds it.
"""
import hashlib
import json
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
import scipy
from PIL import Image
from rasterio.enums import Resampling
from scipy import ndimage

import run
from monitor import detect, imagery, render, score
from monitor.pair import pair_mode

# ---- Frozen settings ------------------------------------------------------
SITE = {
    "name": "Base Granma shipyard, Casablanca, Havana",
    "lon": -82.337, "lat": 23.1435,
    "bbox": [-82.3510, 23.1305, -82.3225, 23.1565],
    "skip_months": [],
}
ZONES = Path("truth/havana/zones.geojson")
REFERENCE = ("2024-06-01", "2026-05-31")     # monthly pictures, the historical baseline
BEFORE = {                                   # the pair test's before pictures, both reported
    "pair": "S2B_17QLF_20261223_0_L2A",      # last scene before the strike, thin cloud over the yard
    "clearpair": "S2C_17QLF_20261208_0_L2A", # last scene with no cloud over the yard
}
AFTER_FROM, AFTER_TO = "2026-12-28", "2027-01-11"
QUIET = ("2026-06-01", "2026-12-23")         # pre-strike scenes that measure noise
THRESHOLD = 0.15                             # pair_mode threshold, and changed_pixels min_shift
K = 3.0                                      # changed_pixels default
MAX_GREEN = 0.45                             # changed_pixels default
CROPLAND_FILTER = True                       # changed_pixels default
FLOOR = 30                                   # pixels, 0.3 ha, the default in detect.detect
REFERENCE_PAIR_SETTING = 0.35                # published OSCD pair setting, no floor; secondary row
GATE_SCL = imagery.BAD_SCL + [7]             # 7 is "unclassified", where thin smoke can land
MAX_BAD_TARGET = 0.10                        # abort above this share of the target polygon
MIN_CLEAR_CONTROL = 0.50                     # below this the control figure is not reported
CONTROL_RADIUS, GUARD = 100, 10              # pixels: 1 km control buffer, 100 m guard strip
WATER_EDGE = 1                               # pixels added around water
FOUND_SHARE = 0.25                           # share of a damaged building's pixels, for grading
# ---------------------------------------------------------------------------

PREPARED = Path("truth/havana")
OUT = Path("out/havana")
CROSS = np.ones((3, 3), bool)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def hectares(mask):
    return round(float(mask.sum()) * 0.01, 2)


def zone_masks(grid):
    features = json.loads(ZONES.read_text())["features"]
    pick = {f["properties"]["zone"]: score.mask_from_features([f], grid) for f in features}
    target = pick["target"]
    yard = pick["adjoining_yard"] & ~target
    # Straight-line distance from the target polygon, in pixels.
    away = ndimage.distance_transform_edt(~target)
    control = (away > GUARD) & (away <= CONTROL_RADIUS) & ~yard
    return {"target": target, "adjoining_yard": yard, "control": control}


def water_from(stack):
    """Water where the median NDWI of the reference months is above zero, plus one pixel."""
    green = detect.nanmedian(stack[:, detect.GREEN].astype("float32"))
    nir = detect.nanmedian(stack[:, detect.NIR].astype("float32"))
    water = detect.ratio(green, nir) > 0
    return ndimage.binary_dilation(water, CROSS, iterations=WATER_EDGE)


def history(grid):
    months, stack, used, _ = run.load_composites("havana", SITE, *REFERENCE)
    return months, stack, used


def read(item, grid):
    """Scene classification and six bands on the grid. Unclear pixels are NaN."""
    scl = imagery.read_band(item.assets["scl"].href, grid, Resampling.nearest)
    bands = imagery.read_scene(item, grid, min_clear=0.0)
    return scl, bands.astype("float32")


def gate(scl, target):
    return float(np.isin(scl, GATE_SCL)[target].mean())


def maps_pair(before, after, label="pair"):
    return {
        f"{label}_floor_on": pair_mode(before, after, THRESHOLD, FLOOR),
        f"{label}_floor_off": pair_mode(before, after, THRESHOLD, 0),
        f"{label}_reference_setting": pair_mode(before, after, REFERENCE_PAIR_SETTING, 0),
    }


def maps_history(reference_indices, after):
    series = np.concatenate([reference_indices, detect.indices(after)[None]])
    recent = np.arange(len(series)) == len(series) - 1
    raw, _, _ = detect.changed_pixels(series, ~recent, recent, CROPLAND_FILTER, THRESHOLD, K, MAX_GREEN)
    # The same two clean-up steps, in the same order, as detect.detect.
    opened = ndimage.binary_opening(raw, np.ones((2, 2)))
    return {
        "history_floor_on": detect.drop_small(opened, FLOOR),
        "history_floor_off": opened,
        "history_raw": raw,
    }


def measure(flagged, seen, zones, water):
    """Flagged area by zone, over pixels that were clear in the pictures compared."""
    out = {}
    for name, zone in zones.items():
        for ground, where in (("land", zone & ~water), ("water", zone & water)):
            clear = where & seen
            out[f"{name}_{ground}"] = {
                "pixels": int(where.sum()),
                "pixels_seen": int(clear.sum()),
                "pixels_flagged": int((flagged & clear).sum()),
                "hectares_flagged": hectares(flagged & clear),
                "percent_flagged": round(100 * float((flagged & clear).sum()) / clear.sum(), 2) if clear.any() else None,
            }
    return out


def seen_in(*pictures):
    return ~np.any([np.isnan(p).any(axis=0) for p in pictures], axis=0)


def scene_record(item, scl, picture, zones, water):
    return {
        "earth_search_id": item.id,
        "copernicus_product": item.properties.get("s2:product_uri"),
        "sensed": item.datetime.isoformat(),
        "listed": item.properties.get("created"),
        "tile_cloud_percent": item.properties.get("eo:cloud_cover"),
        "bad_share": {k: round(gate(scl, z), 4) for k, z in zones.items()},
        # Haze indicator, reported only. No rule uses it. Thin cloud raises blue.
        "median_blue": {k: round(float(np.nanmedian(picture[detect.BLUE][zones[k] & ~water])), 4)
                        if (~np.isnan(picture[detect.BLUE][zones[k] & ~water])).any() else None
                        for k in ("target", "control")},
        "target_scl_counts": {str(k): v for k, v in sorted(Counter(scl[zones["target"]].tolist()).items())},
    }


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + "\n")


def prepare():
    grid = imagery.site_grid(SITE)
    zones = zone_masks(grid)
    months, stack, used = history(grid)
    water = water_from(stack)
    np.save(PREPARED / "water.npy", water)
    reference_indices = np.stack([detect.indices(m.astype("float32")) for m in stack])

    # Quiet days: every pre-strike scene that passes the same gate.
    quiet, previous, skipped = [], None, []
    for item in imagery.find_scenes(SITE, *QUIET, max_cloud=101):
        scl, picture = read(item, grid)
        record = scene_record(item, scl, picture, zones, water)
        if record["bad_share"]["target"] > MAX_BAD_TARGET:
            skipped.append(record)
            continue
        entry = {"scene": record, "history": {}, "pair": {}}
        for name, m in maps_history(reference_indices, picture).items():
            entry["history"][name] = measure(m, seen_in(picture), zones, water)
        if previous is not None:
            entry["pair_before"] = previous[0]
            for name, m in maps_pair(previous[1], picture).items():
                entry["pair"][name] = measure(m, seen_in(previous[1], picture), zones, water)
        previous = (item.id, picture)
        quiet.append(entry)
        print(item.id, "used", flush=True)

    highest = {}
    for kind in ("history", "pair"):
        names = {n for q in quiet for n in q[kind]}
        for name in sorted(names):
            highest[name] = max(q[kind][name]["target_land"]["percent_flagged"] for q in quiet if q[kind])
    save_json(PREPARED / "prepared.json", {
        "grid": {"crs": grid["crs"], "transform": list(grid["transform"])[:6], "width": grid["width"], "height": grid["height"]},
        "zones_sha256": sha(ZONES),
        "water_sha256": array_sha(water),
        "zone_hectares": {f"{k}_{g}": hectares(z & (water if g == "water" else ~water))
                          for k, z in zones.items() for g in ("land", "water")},
        "reference_months": months,
        "reference_scenes": used,
        "reference_stack_sha256": array_sha(stack),
        "quiet_highest_target_land_percent": highest,
        "quiet_days": quiet,
        "quiet_skipped": skipped,
    })
    print(json.dumps(highest, indent=1))


def picture_with(flagged, picture, zones):
    base = np.array(render.true_colour(picture))
    base[flagged] = (230, 40, 40)
    edge = zones["target"] & ~ndimage.binary_erosion(zones["target"])
    base[edge] = (255, 220, 0)
    image = Image.fromarray(base)
    return image.resize((image.width * 3, image.height * 3), Image.NEAREST)


def execute():
    if (OUT / "result.json").exists():
        sys.exit("out/havana/result.json exists. The test runs once.")
    grid = imagery.site_grid(SITE)
    zones = zone_masks(grid)
    prepared = json.loads((PREPARED / "prepared.json").read_text())
    water = np.load(PREPARED / "water.npy")
    assert sha(ZONES) == prepared["zones_sha256"], "zones changed since the freeze"
    assert array_sha(water) == prepared["water_sha256"], "water mask changed since the freeze"

    log = []
    chosen = None
    for item in imagery.find_scenes(SITE, AFTER_FROM, AFTER_TO, max_cloud=101):
        scl, picture = read(item, grid)
        record = scene_record(item, scl, picture, zones, water)
        record["passed"] = record["bad_share"]["target"] <= MAX_BAD_TARGET
        log.append(record)
        print(item.id, "target cloud or shadow:", record["bad_share"]["target"], "passed" if record["passed"] else "FAILED, next pass")
        if record["passed"]:
            chosen = (item, scl, picture)
            break
    save_json(OUT / "gate_log.json", {"checked": datetime.now(timezone.utc).isoformat(), "scenes": log})
    if chosen is None:
        sys.exit("No post-strike scene has passed the gate yet. Nothing was run. Try after the next pass.")
    item, scl, after = chosen

    before_items = {i.id: i for i in imagery.find_scenes(SITE, "2026-12-01", "2026-12-23", max_cloud=101)}
    before, before_records = {}, {}
    for label, scene_id in BEFORE.items():
        before_scl, before[label] = read(before_items[scene_id], grid)
        before_records[label] = scene_record(before_items[scene_id], before_scl, before[label], zones, water)
        np.save(OUT / f"{label}_before_scl.npy", before_scl)
        np.save(OUT / f"{label}_before_bands.npy", before[label].astype("float16"))
    months, stack, used = history(grid)
    reference_indices = np.stack([detect.indices(m.astype("float32")) for m in stack])

    maps = maps_history(reference_indices, after)
    seen = {"history": seen_in(after)}
    for label, picture in before.items():
        maps.update(maps_pair(picture, after, label))
        seen[label] = seen_in(picture, after)
    control_land = zones["control"] & ~water
    results = {}
    for name, flagged in maps.items():
        kind = name.split("_")[0]
        table = measure(flagged, seen[kind], zones, water)
        clear_share = float((seen[kind] & control_land).sum() / control_land.sum())
        reportable = clear_share >= MIN_CLEAR_CONTROL
        target = table["target_land"]["percent_flagged"]
        control = table["control_land"]["percent_flagged"]
        same = name.replace("clearpair", "pair")  # both pairs are held to the same quiet days
        quiet = prepared["quiet_highest_target_land_percent"][same]
        days = [q[same.split("_")[0]] for q in prepared["quiet_days"] if q[same.split("_")[0]]]
        results[name] = {
            "zones": table,
            "quiet_highest_target_land_percent": quiet,
            "quiet_days_at_or_above": int(sum(d[same]["target_land"]["percent_flagged"] >= target for d in days)),
            "quiet_days": len(days),
            "control_clear_share": round(clear_share, 3),
            "control_reportable": reportable,
            "signal": bool(target > quiet and target > control) if reportable else None,
        }
        np.save(OUT / f"{name}.npy", flagged)
        picture_with(flagged, after, zones).save(OUT / f"{name}.png")
    np.save(OUT / "after_scl.npy", scl)
    np.save(OUT / "after_bands.npy", after.astype("float16"))

    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.strip()
    save_json(OUT / "result.json", {
        "ran": datetime.now(timezone.utc).isoformat(),
        "commit": commit,
        "tracked_files_changed": changed.splitlines(),
        "code_sha256": {p: sha(p) for p in ("havana_test.py", "monitor/pair.py", "monitor/detect.py", "monitor/imagery.py", "monitor/composite.py", "run.py")},
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "rasterio": rasterio.__version__},
        "before_scenes": before_records,
        "after_scene": scene_record(item, scl, after, zones, water),
        "reference_scenes_match": used == prepared["reference_scenes"],
        "reference_stack_matches": array_sha(stack) == prepared["reference_stack_sha256"],
        "results": results,
        "files_sha256": {p.name: sha(p) for p in sorted(OUT.glob("*.np[yz]"))},
    })
    for name, r in results.items():
        t, c = r["zones"]["target_land"], r["zones"]["control_land"]
        print(f"{name}: target {t['hectares_flagged']} ha ({t['percent_flagged']}%), control {c['percent_flagged']}%, "
              f"quiet-day high {r['quiet_highest_target_land_percent']}%, "
              f"quiet days at or above {r['quiet_days_at_or_above']} of {r['quiet_days']}, signal {r['signal']}")


def grade(path):
    grid = imagery.site_grid(SITE)
    zones = zone_masks(grid)
    water = np.load(PREPARED / "water.npy")
    features = json.loads(Path(path).read_text())["features"]
    damage = score.mask_from_features(features, grid)
    after = np.load(OUT / "after_bands.npy")
    seen = {"history": seen_in(after)}
    for label in BEFORE:
        seen[label] = seen_in(np.load(OUT / f"{label}_before_bands.npy"), after)
    yards = (zones["target"] | zones["adjoining_yard"]) & ~water
    out = {"outlines_sha256": sha(path), "configurations": {}}
    for name in json.loads((OUT / "result.json").read_text())["results"]:
        flagged = np.load(OUT / f"{name}.npy")
        scored = yards & seen[name.split("_")[0]]
        buildings = []
        for f in features:
            b = score.mask_from_features([f], grid) & scored
            share = float((flagged & b).sum() / b.sum()) if b.any() else None
            buildings.append({"id": f["properties"].get("id"), "pixels_scored": int(b.sum()),
                              "share_flagged": share, "found": None if share is None else share >= FOUND_SHARE})
        out["configurations"][name] = {**score.scores(flagged[scored], damage[scored]), "buildings": buildings}
    save_json(OUT / "grade.json", out)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "prepare":
        prepare()
    elif command == "run":
        execute()
    elif command == "grade":
        grade(sys.argv[2])
    else:
        sys.exit(__doc__)
