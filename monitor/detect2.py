"""Revised detector (V2): the same per-pixel rule as detect.py with three changes.

The first construction test (RESULTS.md) showed why detect.py missed two
solar farms, and each change answers one cause.

1. Like is compared with like. The before state and the normal swing are
   taken from the reference months that fall in the same calendar months as
   the latest pictures. On farmland the swing between winter and summer was
   as large as the change, and it no longer counts as noise.
2. The smallest shift that counts is lower (0.05, was 0.15), and the shift
   must stand further clear of the pixel's normal swing (3.5 times, was 3).
   Desert barely swings at all, so a small shift there is a real one. A
   fifth measure is added, the logarithm of near-infrared brightness, which
   drops sharply when vegetation is covered.
3. The cropland filter asks a different question. It used to drop any pixel
   that still turned green. It now drops a pixel only if it turns green and
   gets as green as it used to, so a field stays a field, while panels over
   grass and burnt hillsides that are regrowing are kept. One setting now
   serves every site, where detect.py needed the filter switched off at
   fire sites.

All numbers were chosen on sites whose scores were already known (the two
solar farms of the first test, the two fires, the control). None was chosen
on a test site of docs/M4_COMPARISON_PROTOCOL.md.
"""
import warnings

import numpy as np
from scipy import ndimage

from monitor.detect import NDVI, NIR, crossing_month, drop_small, indices, nanmedian

MIN_SHIFT = np.array([0.05, 0.05, 0.05, 0.05, 0.25])   # four ratio indices, then log near-infrared
K = 3.5              # the shift must be this many times the pixel's normal swing
GREEN = 0.45         # NDVI above which a pixel counts as turning green
SAME_GREEN = 0.05    # "as green as it used to": within this of its old peak


def measures(img):
    """(6, H, W) reflectance -> (5, H, W): the four indices of detect.py and log near-infrared."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.concatenate([indices(img), np.log(img[NIR])[None]])


def changed_pixels(series, matched, recent):
    """series: (T, 5, H, W). matched: reference months in the calendar months of the recent ones."""
    before = nanmedian(series[matched])
    after = nanmedian(series[recent])
    spread = 1.4826 * nanmedian(np.abs(series[matched] - before))
    shift = np.abs(after - before)
    moved = ((shift > MIN_SHIFT[:, None, None]) & (shift > K * spread)).any(axis=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        greenest_now = np.nanmax(series[recent, NDVI], axis=0)
        greenest_then = np.nanmax(series[matched, NDVI], axis=0)
    still_a_field = (greenest_now >= GREEN) & (greenest_now >= greenest_then - SAME_GREEN)
    return moved & ~still_a_field, before, after


def detect(composites, months, reference_months, recent_count=6, min_pixels=30, strip=200):
    """Same inputs and output as detect.detect, without the cropland switch."""
    reference = np.array([m in reference_months for m in months])
    recent = np.arange(len(months)) >= len(months) - recent_count
    calendar = np.array([m[5:] for m in months])
    matched = reference & np.isin(calendar, calendar[recent])
    if matched.sum() < 4:          # too few like-for-like months: fall back to the whole reference period
        matched = reference
    height, width = composites[0].shape[1:]
    changed = np.zeros((height, width), bool)
    first = np.full((height, width), -1)
    for top in range(0, height, strip):
        rows = slice(top, top + strip)
        series = np.stack([measures(c[:, rows].astype("float32")) for c in composites])
        changed[rows], before, after = changed_pixels(series, matched, recent)
        first[rows] = crossing_month(series, before, after)
    changed = ndimage.binary_opening(changed, np.ones((2, 2)))
    changed = drop_small(changed, min_pixels)
    first[~changed] = -1
    first[reference[first] & (first >= 0)] = -1
    return first
