"""Comparison B: the full baseline against the network on this project's sites.

    python compare_sites.py

Follows docs/M2_PROTOCOL.md. Both methods map change for the same site and
period. The baseline reads the monthly series. The network is given the
baseline's own before and after pictures: the median of the reference
months and the median of the latest six months. Needs the monthly pictures
that run.py has already built in data/.
"""
import json
from pathlib import Path

import numpy as np

import run
from compare_oscd import load_network
from monitor import detect, score
from monitor.network import predict

SITES = {  # site -> the run window used for it
    "yelabuga_control": ("2019-04-01", "2026-11-30"),
    "eaton_fire": ("2022-01-01", "2025-07-31"),
    "palisades_fire": ("2022-01-01", "2025-07-31"),
}


def median_picture(stack, chosen):
    """Median of the chosen months, one band at a time to keep memory small."""
    return np.stack([detect.nanmedian(stack[chosen, band].astype("float32")) for band in range(stack.shape[1])])


def main():
    model, network = load_network()
    sites = json.loads(Path("sites.json").read_text())
    result = {}
    for key, (start, end) in SITES.items():
        site = sites[key]
        months, stack, _, grid = run.load_composites(key, site, start, end)
        reference = np.array([site["reference"][0] <= m <= site["reference"][1] for m in months])
        recent = np.arange(len(months)) >= len(months) - 6

        maps = {
            "baseline_full": detect.detect(stack, months, [m for m, r in zip(months, reference) if r],
                                           site.get("cropland_filter", True)) >= 0,
            "network": predict(model, median_picture(stack, reference), median_picture(stack, recent))
                       > network["threshold"],
        }
        result[key] = {}
        for method, flagged in maps.items():
            entry = {"flagged_percent": round(100 * float(flagged.mean()), 2)}
            if "truth" in site:
                truth = score.truth_mask(site["truth"], grid)
                score.check_area(truth, site["truth_hectares"])
                entry.update(score.scores(flagged, truth))
            result[key][method] = entry
            print(key, method, entry, flush=True)
            np.save(Path("out/m2") / f"{key}_{method}.npy", flagged)

    Path("out/m2/comparison_b.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    Path("out/m2").mkdir(parents=True, exist_ok=True)
    main()
