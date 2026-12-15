"""Construction comparison: V1, V2 and Prithvi, scored as docs/M4_COMPARISON_PROTOCOL.md says.

    python compare_construction.py guard      # fires and control (seen sites)
    python compare_construction.py track_b    # OSCD test cities
    python compare_construction.py track_s    # the four unseen solar farms

Every version's code, settings, weights and threshold are fixed before
track_s is run, because that is the first time a test farm is opened.
Writes out/m4/<part>.json with scores and the seconds each version took.
"""
import hashlib
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import torch

import run
from compare_oscd import pooled
from compare_sites import SITES as GUARD_SITES, median_picture
from monitor import detect, detect2, oscd, score
from monitor.pair import pair_mode2
from monitor.prithvi import ChangeNet, probability_map
from train_prithvi import summer_picture

OUT = Path("out/m4")
FULL = ("2019-01-01", "2025-10-31")
# Sizes that have been trained, and what the protocol calls them. Larger ones are added only by the escalation rule.
PRITHVI = {"tiny": "V3 Prithvi tiny", "100M": "V4 Prithvi 100M"}


def timed(function):
    started = time.time()
    return function(), round(time.time() - started, 1)


def prithvi(size, track):
    """A fine-tuned model, its threshold and a fingerprint of its weights file."""
    path = Path("models") / f"prithvi_{size}_{track}.pt"
    model = ChangeNet(size)
    model.load_state_dict(torch.load(path, weights_only=True))
    log = json.loads(path.with_suffix(".json").read_text())
    return model, log["threshold"], hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def reference_months(site, months):
    return [m for m in months if site["reference"][0] <= m <= site["reference"][1]]


def guard():
    """Fires and control. Prithvi is given the before and after median pictures, as the network was in Milestone 2."""
    sites = json.loads(Path("sites.json").read_text())
    models = {f"{PRITHVI[size]} (solar weights)": prithvi(size, "solar") for size in PRITHVI}
    result = {}
    for key, window in GUARD_SITES.items():
        site = sites[key]
        months, stack, _, grid = run.load_composites(key, site, *window)
        reference = np.array([site["reference"][0] <= m <= site["reference"][1] for m in months])
        recent = np.arange(len(months)) >= len(months) - 6
        maps = {"V1": timed(lambda: detect.detect(stack, months, reference_months(site, months),
                                                  site.get("cropland_filter", True)) >= 0),
                "V2": timed(lambda: detect2.detect(stack, months, reference_months(site, months)) >= 0)}
        before, after = median_picture(stack, reference), median_picture(stack, recent)
        for name, (model, threshold, _) in models.items():
            maps[name] = timed(lambda: probability_map(model, before, after) > threshold)
        result[key] = {}
        for name, (flagged, seconds) in maps.items():
            entry = {"flagged_percent": round(100 * float(flagged.mean()), 2), "seconds": seconds}
            if "truth" in site:
                entry.update(score.scores(flagged, score.truth_mask(site["truth"], grid)))
            result[key][name] = entry
            print(key, name, entry, flush=True)
    return result


def track_b():
    """OSCD test cities. V1's pair mode score and the Milestone 2 network's are read from out/m2, not rerun."""
    settings = json.loads((OUT / "pair_mode2_settings.json").read_text())
    methods = {"V2 pair mode": lambda b, a: pair_mode2(b, a, settings["threshold"], settings["min_pixels"])}
    fingerprints = {}
    for size in PRITHVI:
        for track, label in (("oscd", PRITHVI[size]), ("solar", f"{PRITHVI[size]} (solar weights, cross check)")):
            model, threshold, fingerprints[label] = prithvi(size, track)
            methods[label] = lambda b, a, model=model, threshold=threshold: probability_map(model, b, a) > threshold
    maps, truths, seconds = {name: [] for name in methods}, [], {name: 0.0 for name in methods}
    result = {name: {"cities": {}} for name in methods}
    for city in oscd.cities("test"):
        before, after, truth = oscd.load_pair(city, "test")
        truths.append(truth)
        for name, method in methods.items():
            flagged, took = timed(lambda: method(before, after))
            maps[name].append(flagged)
            seconds[name] += took
            result[name]["cities"][city] = score.scores(flagged, truth)
    for name in methods:
        result[name]["all_test_pixels"] = pooled(maps[name], truths)
        result[name]["seconds_for_ten_cities"] = round(seconds[name], 1)
        print(name, result[name]["all_test_pixels"], flush=True)
    earlier = json.loads(Path("out/m2/comparison_a.json").read_text())
    result["V1 pair mode (Milestone 2)"] = {"all_test_pixels": earlier["baseline_pair_mode"]["all_test_pixels"]}
    result["Small network (Milestone 2)"] = {"all_test_pixels": earlier["network"]["all_test_pixels"]}
    result["settings"] = {"V2 pair mode": settings, "weights_fingerprints": fingerprints}
    return result


def track_s():
    """The four unseen solar farms."""
    sites = {k: s for k, s in json.loads(Path("comparison_sites.json").read_text()).items() if s["role"] == "test"}
    models, fingerprints = {}, {}
    for size in PRITHVI:
        for track, label in (("solar", PRITHVI[size]), ("oscd", f"{PRITHVI[size]} (OSCD weights, cross check)")):
            models[label] = prithvi(size, track)
            fingerprints[label] = models[label][2]
    result, pool = {"farms": {}}, {}
    for key, site in sites.items():
        months, stack, scenes, grid = run.load_composites(key, site, *FULL)
        reference = reference_months(site, months)
        outlines = json.load(open(site["truth"]))["features"]
        truth = score.mask_from_features([f for f in outlines if f["properties"]["own"]], grid)
        score.check_area(truth, site["truth_hectares"])
        # Other mapped solar farms inside the box are real change that is not this farm's: left out.
        scored = ~(score.mask_from_features([f for f in outlines if not f["properties"]["own"]], grid) & ~truth)
        firsts = {"V1, cropland filter on": timed(lambda: detect.detect(stack, months, reference, True)),
                  "V1, cropland filter off": timed(lambda: detect.detect(stack, months, reference, False)),
                  "V2": timed(lambda: detect2.detect(stack, months, reference))}
        maps = {name: (first >= 0, seconds) for name, (first, seconds) in firsts.items()}
        before, after = summer_picture(key, 2019), summer_picture(key, 2025)
        for name, (model, threshold, _) in models.items():
            maps[name] = timed(lambda: probability_map(model, before, after) > threshold)
        farm = {"name": site["name"], "outline_hectares": site["truth_hectares"], "site_hectares": round(truth.size * 0.01),
                "left_out_hectares": round(float((~scored).sum()) * 0.01, 1),
                "months_used": len(months), "scenes_used": sum(map(len, scenes.values())), "versions": {}}
        for name, (flagged, seconds) in maps.items():
            entry = score.scores(flagged[scored], truth[scored])
            entry["seconds"] = seconds
            if name in firsts:     # the share of correct pixels dated inside January 2022 to December 2024
                dated = [months[t] for t in firsts[name][0][flagged & truth & scored]]
                entry["hits_dated_2022_to_2024"] = round(sum("2022-01" <= m <= "2024-12" for m in dated) / len(dated), 3) if dated else None
            farm["versions"][name] = entry
            pool.setdefault(name, []).append((flagged[scored], truth[scored]))
            np.save(OUT / f"{key}_{name.split(',')[0].split(' (')[0].replace(' ', '_')}{'_off' if 'off' in name else ''}{'_cross' if 'cross' in name else ''}.npy", flagged)
            print(key, name, entry, flush=True)
        result["farms"][key] = farm
    result["all_four_farms"] = {name: score.scores(np.concatenate([f for f, _ in pairs]), np.concatenate([t for _, t in pairs]))
                                for name, pairs in pool.items()}
    result["weights_fingerprints"] = fingerprints
    for name, entry in result["all_four_farms"].items():
        print("ALL FOUR", name, entry, flush=True)
    return result


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(4)
    part = sys.argv[1]
    result = {"guard": guard, "track_b": track_b, "track_s": track_s}[part]()
    result["peak_memory_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1)
    (OUT / f"{part}.json").write_text(json.dumps(result, indent=1))
