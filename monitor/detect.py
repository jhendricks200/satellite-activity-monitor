"""Baseline change detector: compare each pixel's start state with its end state.

Each month becomes four spectral indices per pixel. A pixel's "before" state
is its median over a reference period and its "after" state is its median
over the most recent months. A pixel has changed when the two differ by more
than a fixed amount and by more than the pixel's own normal month-to-month
swing. Cropland is filtered out because it still turns green every season.
The change is dated to the month the pixel crossed from nearer its before
state to nearer its after state, and stayed there.
"""
import warnings
import numpy as np
from scipy import ndimage

BLUE, GREEN, RED, NIR, SWIR1, SWIR2 = range(6)
NDVI = 0  # position of the vegetation index in the stack below


def ratio(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return (a - b) / (a + b)


def indices(img):
    """(6, H, W) reflectance -> (4, H, W) indices.

    NDVI  vegetation (falls when land is cleared)
    NDBI  built-up (rises with roofs and concrete)
    BSI   bare soil (rises with earthworks)
    NBR   burn ratio (falls after fire)
    """
    ndvi = ratio(img[NIR], img[RED])
    ndbi = ratio(img[SWIR1], img[NIR])
    bsi = ratio(img[SWIR1] + img[RED], img[NIR] + img[BLUE])
    nbr = ratio(img[NIR], img[SWIR2])
    return np.stack([ndvi, ndbi, bsi, nbr])


def nanmedian(a, axis=0):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN pixels stay NaN
        return np.nanmedian(a, axis=axis)


def changed_pixels(series, reference, recent, cropland_filter=True, min_shift=0.15, k=3.0, max_green=0.45):
    """Which pixels ended up in a different state from where they started.

    series: (T, 4, H, W) index values per month
    reference, recent: boolean (T,) marking the before and after months
    Returns the mask plus the before and after states, (4, H, W) each.
    """
    before = nanmedian(series[reference])
    after = nanmedian(series[recent])
    # Normal swing of each index during the reference period (robust spread).
    spread = 1.4826 * nanmedian(np.abs(series[reference] - before))
    shift = np.abs(after - before)
    moved = ((shift > min_shift) & (shift > k * spread)).any(axis=0)
    if not cropland_filter:
        return moved, before, after
    # Cropland and meadow still turn green at some point in the season.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        greenest = np.nanmax(series[recent, NDVI], axis=0)
    return moved & (greenest < max_green), before, after


def crossing_month(series, before, after, stay=0.9):
    """Index of the month each pixel moved to its after state for good.

    progress is 0 at the before state and 1 at the after state. A month
    counts as "after" when progress is past 0.5. The crossing is the first
    month from which at least `stay` of all later clear months are "after".
    """
    step = after - before                                            # (4, H, W)
    length = (step ** 2).sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        progress = ((series - before) * step).sum(axis=1) / length   # (T, H, W)
    valid = ~np.isnan(progress)
    is_after = np.where(valid, progress > 0.5, False)
    # Counting backward from the last month: clear months and "after" months.
    later_valid = np.cumsum(valid[::-1], axis=0)[::-1]
    later_after = np.cumsum(is_after[::-1], axis=0)[::-1]
    settled = is_after & (later_after >= stay * later_valid)
    return np.where(settled.any(axis=0), settled.argmax(axis=0), -1)


def drop_small(mask, min_pixels):
    """Keep only connected blobs of at least min_pixels."""
    labels, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    return mask & ~np.isin(labels, np.nonzero(sizes < min_pixels)[0] + 1)


def detect(composites, months, reference_months, cropland_filter=True, recent_count=6, min_pixels=30, strip=200):
    """Run the detector.

    composites: (T, 6, H, W) monthly reflectance, NaN where unseen
    months: list of T "YYYY-MM" labels
    reference_months: the labels that define the before state
    cropland_filter: drop pixels that still turn green in the latest months.
        Right for construction sites next to farmland. Wrong for burn scars,
        which regrow within months, so fire sites turn it off.
    recent_count: how many of the latest months define the after state
    min_pixels: smallest change blob kept (30 pixels = 0.3 hectares)

    Returns first (H, W): index into months of the change, or -1 for no change.
    """
    reference = np.array([m in reference_months for m in months])
    recent = np.arange(len(months)) >= len(months) - recent_count
    height, width = composites[0].shape[1:]
    changed = np.zeros((height, width), bool)
    first = np.full((height, width), -1)
    # Every pixel is judged on its own, so the picture is worked through in
    # strips of rows to keep memory small on large sites.
    for top in range(0, height, strip):
        rows = slice(top, top + strip)
        series = np.stack([indices(c[:, rows].astype("float32")) for c in composites])
        changed[rows], before, after = changed_pixels(series, reference, recent, cropland_filter)
        first[rows] = crossing_month(series, before, after)
    # Close pinholes, then drop specks.
    changed = ndimage.binary_opening(changed, np.ones((2, 2)))
    changed = drop_small(changed, min_pixels)
    first[~changed] = -1
    first[reference[first] & (first >= 0)] = -1  # "changed" inside the reference period is noise
    return first
