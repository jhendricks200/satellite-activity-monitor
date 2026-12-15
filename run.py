"""Run the monitor for one site.

    python run.py alabuga 2019-04-01 2026-11-30

Steps: find every Sentinel-2 pass, read the clear pixels, build monthly
composites (cached in data/), run the change detector, write pictures and a
JSON summary to out/<site>/.
"""
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import os

import numpy as np
from monitor import imagery, composite, detect, render, score

# Read cloud files without listing their folders or signing requests.
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("AWS_NO_SIGN_REQUEST", "YES")

SNOW_MONTHS = ["11", "12", "01", "02", "03"]  # skipped unless a site says otherwise: snow hides the ground


def load_composites(key, site, start, end):
    cache = Path("data") / key / "composites"
    cache.mkdir(parents=True, exist_ok=True)
    grid = imagery.site_grid(site)
    scenes = imagery.find_scenes(site, start, end)
    skip = site.get("skip_months", SNOW_MONTHS)
    by_month = defaultdict(list)
    for item in scenes:
        if item.datetime.strftime("%m") not in skip:
            by_month[composite.month_key(item)].append(item)
    print(f"{len(scenes)} passes found, {sum(map(len, by_month.values()))} in months used")

    def build_month(month, items):
        """Read one month's passes and save its composite. Returns the scene IDs used."""
        path, ids_path = cache / f"{month}.npy", cache / f"{month}.json"
        if path.exists():
            return json.loads(ids_path.read_text())
        kept = []
        for item in items:
            array = imagery.read_scene(item, grid)
            if array is not None:
                kept.append((item.id, array))
        print(f"{month}: {len(kept)} of {len(items)} passes clear enough", flush=True)
        if not kept:
            return None
        month_img = composite.monthly_composites({month: [a for _, a in kept]})[month]
        np.save(path, month_img.astype(np.float16))
        ids = [i for i, _ in kept]
        ids_path.write_text(json.dumps(ids))
        return ids

    # Months are independent, so several are read at once: fewer on large
    # sites, where each month holds more in memory.
    workers = max(2, min(12, 10_000_000 // (grid["width"] * grid["height"])))
    with ThreadPoolExecutor(workers) as pool:
        results = pool.map(lambda kv: (kv[0], build_month(*kv)), sorted(by_month.items()))
    used = {month: ids for month, ids in results if ids}

    months = sorted(used)
    stack = np.stack([np.load(cache / f"{m}.npy") for m in months])  # kept as 16-bit floats to save memory
    return months, stack, used, grid


def main(key, start, end):
    site = json.loads(Path("sites.json").read_text())[key]
    months, stack, scene_ids, grid = load_composites(key, site, start, end)
    ref_from, ref_to = site["reference"]
    reference = [m for m in months if ref_from <= m <= ref_to]
    first = detect.detect(stack, months, reference, site.get("cropland_filter", True))

    out = Path("out") / key
    out.mkdir(parents=True, exist_ok=True)
    before = render.true_colour(stack[months.index(reference[-1])])
    after = render.true_colour(stack[-1])
    scale = 2 if after.shape[1] < 1500 else 1  # small sites are enlarged for viewing
    render.side_by_side(before, after, reference[-1], months[-1], scale).save(out / "before_after.jpg", quality=90)
    title = f"{site['name']}. Change since {reference[-1]}, coloured by the year it began. Sentinel-2, {months[-1]}."
    render.with_legend(render.change_overlay(after, first, months), title, scale).save(out / "change_map.jpg", quality=90)

    hectares = defaultdict(float)
    for t in np.unique(first[first >= 0]):
        hectares[months[t]] = float((first == t).sum()) * 0.01  # 10 m pixel = 0.01 ha
    summary = {
        "site": key,
        "months_used": len(months),
        "reference": reference,
        "changed_hectares_by_first_month": dict(sorted(hectares.items())),
        "changed_hectares_total": round(sum(hectares.values()), 1),
        "site_hectares": round(first.size * 0.01, 1),
        "changed_percent": round(100 * float((first >= 0).mean()), 2),
        "scenes_by_month": scene_ids,
    }
    if "truth" in site:
        summary["truth_check"] = score.against_truth(first, months, grid, site)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "scenes_by_month"}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
