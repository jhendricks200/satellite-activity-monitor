"""The path a graphics-card machine uses: pictures handed over in a bundle instead of read from data/."""
import hashlib
import json

import numpy as np
import pytest

import colab_v5
import train_prithvi


def fake_site(role, changed):
    before = np.full((6, 448, 448), 0.1, "float32")
    label = np.full((448, 448), changed, "uint8")
    return role, before, before + 0.1, label


def test_load_cuts_chips_from_any_source():
    source = lambda track: iter([fake_site("training", 1), fake_site("validation", 0)])
    train, valid = train_prithvi.load("solar", source)
    assert train[0].shape == (4, 6, 224, 224) and valid[2].shape == (4, 224, 224)     # 448 px is two chips a side
    assert len(train_prithvi.load("oscd", source)[0][0]) == 9                           # city chips overlap by half


def test_bundle_arrays_are_checked_against_their_fingerprints(tmp_path):
    array = np.arange(12, dtype="float32").reshape(3, 4)
    (tmp_path / "guard").mkdir()
    np.save(tmp_path / "guard" / "0_before.npy", array)
    entry = {"name": "site", "role": "guard", "arrays": {"before": hashlib.sha256(array.tobytes()).hexdigest()}}
    (tmp_path / "manifest.json").write_text(json.dumps({"commit": "x", "groups": {"guard": [entry]}}))
    assert next(colab_v5.group(tmp_path, "guard"))[2]["before"].shape == (3, 4)
    np.save(tmp_path / "guard" / "0_before.npy", array + 1)
    with pytest.raises(ValueError):
        next(colab_v5.group(tmp_path, "guard"))
