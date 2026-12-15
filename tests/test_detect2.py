"""The revised detector's three changes, each on made-up pixels."""
import numpy as np

from monitor import detect, detect2
from monitor.prithvi import CHIP, tile_starts

MONTHS = [f"{year}-{month:02d}" for year in (2019, 2020, 2021, 2022) for month in range(1, 13)]
REFERENCE = [m for m in MONTHS if m < "2021"]
BLOCK = (slice(0, 8), slice(0, 8))        # big enough to survive the smallest-patch rule


def pictures(nir_by_month, red=0.10):
    """Monthly pictures of a 12 by 12 site. nir_by_month: function of the month label -> near-infrared in the block."""
    stack = np.full((len(MONTHS), 6, 12, 12), 0.20, "float32")
    stack[:, detect.RED] = red
    for t, month in enumerate(MONTHS):
        stack[t, detect.NIR][BLOCK] = nir_by_month(month)
    return stack


def flagged(stack, version):
    if version == 1:
        return detect.detect(stack, MONTHS, REFERENCE, cropland_filter=False, min_pixels=30) >= 0
    return detect2.detect(stack, MONTHS, REFERENCE, min_pixels=30) >= 0


def test_small_steady_shift_on_quiet_ground_is_found_by_v2_only():
    # Desert: near-infrared drops from 0.20 to 0.17 for good in 2022, with no seasonal swing.
    stack = pictures(lambda month: 0.17 if month >= "2022" else 0.20)
    assert not flagged(stack, 1).any()            # every index moves less than V1's 0.15
    assert flagged(stack, 2)[BLOCK].all()
    assert not flagged(stack, 2)[9:, 9:].any()


def test_seasonal_swing_does_not_hide_a_change_in_v2():
    # Pasture: bright in summer, dull in winter, every year. In 2022 the summers go dull too.
    def nir(month):
        summer = month[5:] in ("05", "06", "07", "08", "09", "10")
        if month >= "2022":
            return 0.22
        return 0.45 if summer else 0.20
    stack = pictures(nir)
    assert not flagged(stack, 1).any()            # the winter to summer swing counts as noise in V1
    assert flagged(stack, 2)[BLOCK].all()


def test_a_field_that_gets_as_green_as_before_is_not_flagged():
    # A crop field whose peak moves around but is as high as ever.
    def nir(month):
        peak = {"2019": "07", "2020": "08", "2021": "07", "2022": "09"}[month[:4]]
        return 0.60 if month[5:] == peak else 0.25
    assert not flagged(pictures(nir), 2).any()


def test_tiles_cover_the_whole_side():
    for length in (224, 300, 449, 1107):
        starts = tile_starts(length, CHIP // 2)
        covered = np.zeros(length, bool)
        for start in starts:
            assert 0 <= start and start + CHIP <= length
            covered[start:start + CHIP] = True
        assert covered.all()
