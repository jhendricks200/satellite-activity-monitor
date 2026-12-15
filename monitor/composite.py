"""Turn individual scenes into one clear picture per month.

A monthly composite is the per-pixel median of every clear view taken that
month. Clouds and shadows were already set to NaN, so they drop out.
"""
import warnings
import numpy as np


def month_key(item):
    return item.datetime.strftime("%Y-%m")


def monthly_composites(scenes_by_month):
    """{month: [scene arrays]} -> {month: median array}. Months with no scenes are left out."""
    out = {}
    for month, scenes in sorted(scenes_by_month.items()):
        if not scenes:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN pixels stay NaN
            # One band at a time, so the working copy stays small on large sites.
            bands = [np.nanmedian(np.stack([s[b] for s in scenes]), axis=0) for b in range(scenes[0].shape[0])]
        out[month] = np.stack(bands)
    return out
