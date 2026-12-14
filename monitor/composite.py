"""Turn individual passes into one clear picture per month.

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
            out[month] = np.nanmedian(np.stack(scenes), axis=0)
    return out
