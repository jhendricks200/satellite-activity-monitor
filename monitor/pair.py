"""Baseline, pair mode: the baseline detector cut down to two pictures.

The full baseline reads a pixel's monthly history. A benchmark that supplies
only a before picture and an after picture leaves just its first test: has
any index shifted by more than a threshold? There is no history, so there
is no spread test, no cropland filter and no dating.
"""
import warnings

import numpy as np

from monitor.detect import indices, drop_small


def pair_mode(before, after, threshold, min_pixels):
    """(6, H, W) before and after pictures -> boolean change map."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        shift = np.abs(indices(after) - indices(before))
        changed = np.nan_to_num(shift, nan=0.0).max(axis=0) > threshold
    return drop_small(changed, min_pixels) if min_pixels else changed


def pair_mode2(before, after, threshold, min_pixels):
    """The revised detector (detect2.py) cut down to two pictures.

    Its five measures are kept: the four indices and log near-infrared, whose
    smallest shift is five times that of an index, as in detect2.py (0.25
    against 0.05). The like-for-like months, the swing test and the field
    filter all need a history, so they are gone.
    """
    from monitor.detect2 import measures
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        shift = np.nan_to_num(np.abs(measures(after) - measures(before)), nan=0.0, posinf=0.0, neginf=0.0)
        changed = (shift[:4].max(axis=0) > threshold) | (shift[4] > 5 * threshold)
    return drop_small(changed, min_pixels) if min_pixels else changed
