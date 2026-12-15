"""Score a change map against a ground-truth outline.

Used on validation sites where an official source has mapped what changed.
Every pixel in the site is one of four cases: flagged and inside the outline
(hit), flagged and outside (false alarm), inside but not flagged (miss), or
neither.
"""
import json
from collections import Counter

import numpy as np
from rasterio.features import rasterize
from rasterio.warp import transform_geom


def mask_from_features(features, grid):
    """Burn GeoJSON features onto the site grid as True and False."""
    shapes = [transform_geom("EPSG:4326", grid["crs"], f["geometry"]) for f in features]
    if not shapes:
        return np.zeros((grid["height"], grid["width"]), bool)
    return rasterize(shapes, out_shape=(grid["height"], grid["width"]),
                     transform=grid["transform"]).astype(bool)


def truth_mask(path, grid):
    """Burn the outline in a GeoJSON file onto the site grid as True and False."""
    return mask_from_features(json.load(open(path))["features"], grid)


def scores(flagged, truth):
    """Precision, recall, F1 and false positive rate for two boolean maps."""
    hits = int((flagged & truth).sum())
    false_alarms = int((flagged & ~truth).sum())
    misses = int((~flagged & truth).sum())
    quiet = int((~flagged & ~truth).sum())
    precision = hits / (hits + false_alarms) if hits + false_alarms else 0.0
    recall = hits / (hits + misses) if hits + misses else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 3),   # of what was flagged, how much is real
        "recall": round(recall, 3),         # of what is real, how much was flagged
        "f1": round(f1, 3),
        "false_positive_rate": round(false_alarms / (false_alarms + quiet), 4),
        "hit_hectares": round(hits * 0.01, 1),
        "false_alarm_hectares": round(false_alarms * 0.01, 1),
        "missed_hectares": round(misses * 0.01, 1),
    }


def check_area(truth, official_hectares, tolerance=0.01):
    """Stop if the outline's area on the grid is not the officially reported area.

    A wrong area means the outline file is broken (for example, holes filled
    in), and every score computed from it would be wrong too.
    """
    hectares = float(truth.sum()) * 0.01
    if abs(hectares - official_hectares) > tolerance * official_hectares:
        raise ValueError(f"truth outline covers {hectares:.0f} ha but the official "
                         f"figure is {official_hectares:.0f} ha; check the outline file")
    return hectares


def against_truth(first, months, grid, site):
    """Score the change map for a site that has a truth outline.

    The site names when the change really happened in one of two ways:
    truth_month (one month, as for a fire) or truth_window (first and last
    month, as for construction known only by the year it finished).
    """
    truth = truth_mask(site["truth"], grid)
    truth_hectares = check_area(truth, site["truth_hectares"])
    flagged = first >= 0
    # Ground inside some other mapped change is real change that is not this
    # site's, so it is left out of the score.
    scored = ~truth_mask(site["truth_exclude"], grid) if "truth_exclude" in site else np.ones_like(truth)
    result = scores(flagged[scored], truth[scored])
    result["truth_hectares_on_grid"] = round(truth_hectares, 1)
    result["truth_hectares_official"] = site["truth_hectares"]
    result["left_out_hectares"] = round(float((~scored).sum()) * 0.01, 1)
    # Of the correctly flagged pixels, which month did the detector date them to?
    dated = Counter(months[t] for t in first[flagged & truth & scored])
    total = sum(dated.values())
    if "truth_month" in site:
        result["truth_month"] = site["truth_month"]
        result["hits_dated_to_truth_month"] = round(dated[site["truth_month"]] / total, 3) if total else 0.0
    if "truth_window" in site:
        start, end = site["truth_window"]
        inside = sum(n for month, n in dated.items() if start <= month <= end)
        result["truth_window"] = site["truth_window"]
        result["hits_dated_in_truth_window"] = round(inside / total, 3) if total else 0.0
    result["hits_by_month"] = {m: round(n * 0.01, 1) for m, n in sorted(dated.items())}
    return result
