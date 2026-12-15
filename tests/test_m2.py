import numpy as np
import torch

from monitor.network import SiamDiff, predict, standardise
from monitor.pair import pair_mode

VEGETATION = np.array([0.04, 0.07, 0.05, 0.35, 0.18, 0.09], "float32")[:, None, None]
ROOF = np.array([0.20, 0.22, 0.24, 0.26, 0.32, 0.28], "float32")[:, None, None]


def test_pair_mode_flags_only_what_changed():
    before = np.tile(VEGETATION, (1, 40, 40))
    after = before.copy()
    after[:, 10:20, 10:20] = ROOF
    flagged = pair_mode(before, after, threshold=0.15, min_pixels=0)
    assert flagged[10:20, 10:20].all()
    assert flagged.sum() == 100


def test_pair_mode_ignores_unseen_pixels():
    before = np.tile(VEGETATION, (1, 40, 40))
    after = before.copy()
    after[:, :5] = np.nan
    assert not pair_mode(before, after, threshold=0.15, min_pixels=0).any()


def test_network_returns_one_probability_per_pixel_for_any_size():
    torch.manual_seed(0)
    before = np.random.default_rng(0).random((6, 37, 50), dtype="float32")   # sides not divisible by 16
    probability = predict(SiamDiff(), before, before + 0.1)
    assert probability.shape == (37, 50)
    assert (probability >= 0).all() and (probability <= 1).all()


def test_standardise_centres_each_band_and_zeroes_unseen_pixels():
    picture = np.random.default_rng(0).random((6, 20, 20), dtype="float32")
    picture[:, 0, 0] = np.nan
    out = standardise(picture)
    assert out[:, 0, 0].tolist() == [0.0] * 6
    assert abs(out[:, 1:, :].mean()) < 0.01
