"""Read the OSCD benchmark: pairs of Sentinel-2 pictures with hand-drawn change masks.

Expected layout under data/oscd/ (the three zip files from the OSCD authors,
unpacked and renamed): images/, train_labels/, test_labels/.
"""
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path("data/oscd")
BAND_FILES = ["B02", "B03", "B04", "B08", "B11", "B12"]  # same six bands, same order, as the monitor
HELD_BACK = ["nantes", "hongkong"]                        # training cities used only to choose settings


def cities(split):
    """City names in the authors' own split: 'train' (14) or 'test' (10)."""
    return (ROOT / "images" / f"{split}.txt").read_text().strip().split(",")


def read_picture(folder):
    bands = [rasterio.open(folder / f"{b}.tif").read(1) for b in BAND_FILES]
    return np.stack(bands).astype("float32") / 10000.0


def load_pair(city, split):
    """Return before (6, H, W), after (6, H, W) and the change mask (H, W) as booleans."""
    before = read_picture(ROOT / "images" / city / "imgs_1_rect")
    after = read_picture(ROOT / "images" / city / "imgs_2_rect")
    label = rasterio.open(ROOT / f"{split}_labels" / city / "cm" / f"{city}-cm.tif").read(1)
    return before, after, label == 2   # in the label files 1 is no change and 2 is change
