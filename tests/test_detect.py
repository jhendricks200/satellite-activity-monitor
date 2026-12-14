import numpy as np

from monitor import detect, composite


def field(T=16, H=20, W=20, seed=0):
    """A vegetated scene with a little noise: NIR high, red low."""
    rng = np.random.default_rng(seed)
    img = np.zeros((T, 6, H, W), np.float32)
    img[:, :] = np.array([0.04, 0.07, 0.05, 0.35, 0.18, 0.09])[None, :, None, None]
    return img + rng.normal(0, 0.005, img.shape).astype(np.float32)


def months(T):
    return [f"{2020 + m // 12}-{m % 12 + 1:02d}" for m in range(T)]


def build_roof(img, t, rows, cols):
    """From month t onward, turn a patch into a bright roof (low NIR, high SWIR)."""
    img[t:, :, rows, cols] = np.array([0.20, 0.22, 0.24, 0.26, 0.32, 0.28])[None, :, None, None]


def test_lasting_change_is_found_and_dated():
    img = field()
    build_roof(img, 7, slice(5, 15), slice(5, 15))
    m = months(16)
    first = detect.detect(img, m, m[:5])
    assert (first[5:15, 5:15] == 7).all()
    assert (first[:5] == -1).all()


def test_one_month_blip_is_ignored():
    img = field()
    img[8, :, 5:15, 5:15] = np.array([0.20, 0.22, 0.24, 0.26, 0.32, 0.28])[:, None, None]  # one month only
    m = months(16)
    first = detect.detect(img, m, m[:5])
    assert (first == -1).all()


def test_small_blob_is_dropped():
    img = field()
    build_roof(img, 7, slice(2, 5), slice(2, 5))  # 9 pixels, under the 30 pixel floor
    m = months(16)
    first = detect.detect(img, m, m[:5])
    assert (first == -1).all()


def test_cloud_gap_does_not_break_a_run():
    img = field()
    build_roof(img, 7, slice(5, 15), slice(5, 15))
    img[8, :, 5:15, 5:15] = np.nan  # month 8 unseen
    m = months(16)
    first = detect.detect(img, m, m[:5])
    assert (first[5:15, 5:15] == 7).all()


def test_composite_ignores_clouds():
    a = np.ones((6, 2, 2), np.float32)
    b = np.full((6, 2, 2), np.nan, np.float32)  # fully clouded pass
    c = np.full((6, 2, 2), 3, np.float32)
    out = composite.monthly_composites({"2024-06": [a, b, c]})["2024-06"]
    assert np.allclose(out, 2)


def test_cropland_is_ignored():
    """A field that is ploughed some months and green in others is not a change."""
    img = field()
    bare = np.array([0.08, 0.10, 0.13, 0.20, 0.30, 0.26])[:, None, None]
    img[6:, :, 5:15, 5:15] = bare
    img[13, :, 5:15, 5:15] = field(1)[0, :, 5:15, 5:15]  # greens up again in the last season
    m = months(16)
    first = detect.detect(img, m, m[:5])
    assert (first == -1).all()


def test_scores_count_hits_misses_and_false_alarms():
    from monitor import score
    truth = np.zeros((10, 10), bool); truth[:5] = True        # 50 real pixels
    flagged = np.zeros((10, 10), bool); flagged[:4] = True     # 40 hits
    flagged[9, :5] = True                                      # 5 false alarms
    s = score.scores(flagged, truth)
    assert s["precision"] == round(40 / 45, 3)
    assert s["recall"] == 0.8
    assert s["false_positive_rate"] == 0.1
