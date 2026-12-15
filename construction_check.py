"""Construction validation: score the detector against official solar farm outlines.

    python construction_check.py

Follows docs/M3_CONSTRUCTION_PROTOCOL.md. Each site is scored twice: with the
cropland filter on (the headline, the detector as it runs at Alabuga) and
with it off (secondary, as at the fire sites). Both were decided before
either was run. Writes out/construction/results.json.
"""
import json
from pathlib import Path

import numpy as np

import run
from monitor import detect, score

WINDOW = ("2019-01-01", "2025-10-31")
SITES = ["solar_orion", "solar_gemini"]


def main():
    sites = json.loads(Path("sites.json").read_text())
    out = Path("out/construction")
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    for key in SITES:
        site = sites[key]
        months, stack, scenes, grid = run.load_composites(key, site, *WINDOW)
        reference = [m for m in months if site["reference"][0] <= m <= site["reference"][1]]
        result[key] = {"months_used": len(months), "scenes_used": sum(map(len, scenes.values())),
                       "site_hectares": round(grid["width"] * grid["height"] * 0.01)}
        for label, cropland_filter in (("headline_filter_on", True), ("secondary_filter_off", False)):
            first = detect.detect(stack, months, reference, cropland_filter)
            entry = score.against_truth(first, months, grid, site)
            entry["flagged_hectares"] = round(float((first >= 0).sum()) * 0.01, 1)
            # Hectares of correct pixels by the year the detector dates them to.
            by_year = {}
            for month, hectares in entry.pop("hits_by_month").items():
                by_year[month[:4]] = round(by_year.get(month[:4], 0) + hectares, 1)
            entry["hits_by_year"] = by_year
            result[key][label] = entry
            np.save(out / f"{key}_{label}.npy", first)
            print(key, label, entry, flush=True)
    (out / "results.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
