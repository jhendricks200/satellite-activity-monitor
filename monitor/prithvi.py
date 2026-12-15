"""Prithvi-EO-2.0 as a change detector: the pretrained encoder plus a small decoder.

Prithvi-EO-2.0 is a pretrained model for satellite pictures from IBM, NASA
and the Jülich Supercomputing Centre (Apache 2.0 licence). Its encoder
turns each picture into a 14 by 14 grid of feature vectors, one per 16 by
16 pixel patch. The decoder added here looks at the features of the before
picture, the after picture and their difference, and draws a change map at
full size. Both are trained, the encoder slowly.

The model definition (prithvi_mae.py) and the weights are downloaded from
Hugging Face into data/prithvi/ and are not part of this repository.
"""
import importlib.util
import json
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import torch
from torch import nn

SIZES = {  # name here -> (repository on Hugging Face, weights file)
    "tiny": ("Prithvi-EO-2.0-tiny-TL", "Prithvi_EO_V2_tiny_TL.pt"),
    "100M": ("Prithvi-EO-2.0-100M-TL", "Prithvi_EO_V2_100M_TL.pt"),
    "300M": ("Prithvi-EO-2.0-300M-TL", "Prithvi_EO_V2_300M_TL.pt"),
}
ROOT = Path("data/prithvi")
CHIP = 224     # pixels on a side, the size the model was pretrained on
PATCH = 16


def fetch(size):
    """Download the model's three files once. Returns their folder."""
    repo, weights = SIZES[size]
    folder = ROOT / size
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("config.json", "prithvi_mae.py", weights):
        if not (folder / name).exists():
            url = f"https://huggingface.co/ibm-nasa-geospatial/{repo}/resolve/main/{name}"
            request = urllib.request.Request(url, headers={"User-Agent": "facility-change-monitor/0.1"})
            for attempt in range(5):
                try:
                    # In pieces, under a temporary name: the largest weights file is 1.3 GB and a cut-off copy must not be kept.
                    with urllib.request.urlopen(request) as response, open(folder / (name + ".part"), "wb") as file:
                        shutil.copyfileobj(response, file)
                    break
                except urllib.error.HTTPError as error:     # the site turns away bursts of requests; wait and ask again
                    if error.code != 429 or attempt == 4:
                        raise
                    time.sleep(30)
            (folder / (name + ".part")).rename(folder / name)
    return folder


def load_encoder(size):
    """The pretrained encoder, set up for two pictures, and the scaling its pretraining used."""
    folder = fetch(size)
    config = json.loads((folder / "config.json").read_text())["pretrained_cfg"]
    spec = importlib.util.spec_from_file_location("prithvi_mae", folder / "prithvi_mae.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    keys = ("img_size", "patch_size", "in_chans", "embed_dim", "depth", "num_heads", "decoder_embed_dim",
            "decoder_depth", "decoder_num_heads", "mlp_ratio", "coords_encoding", "coords_scale_learn")
    model = module.PrithviMAE(num_frames=2, **{k: config[k] for k in keys})
    state = torch.load(folder / SIZES[size][1], map_location="cpu", weights_only=True)
    # Position codes are computed, not learned, and depend on the number of pictures.
    model.load_state_dict({k: v for k, v in state.items() if "pos_embed" not in k}, strict=False)
    return model.encoder, config["embed_dim"], config["mean"], config["std"]


class ChangeNet(nn.Module):
    def __init__(self, size="tiny"):
        super().__init__()
        self.encoder, width, mean, std = load_encoder(size)
        # Pretraining used reflectance times 10,000. The pictures here are reflectance from 0 to 1.
        self.register_buffer("mean", torch.tensor(mean).view(1, 6, 1, 1, 1) / 10000)
        self.register_buffer("std", torch.tensor(std).view(1, 6, 1, 1, 1) / 10000)
        layers, channels = [nn.Conv2d(3 * width, 128, 3, padding=1), nn.ReLU()], 128
        for _ in range(4):                       # four doublings: 14 -> 224 pixels
            layers += [nn.ConvTranspose2d(channels, channels // 2, 2, stride=2), nn.ReLU(),
                       nn.Conv2d(channels // 2, channels // 2, 3, padding=1), nn.ReLU()]
            channels //= 2
        self.decoder = nn.Sequential(*layers, nn.Conv2d(channels, 1, 1))

    def forward(self, before, after):
        """before, after: (B, 6, 224, 224) reflectance. Returns (B, 224, 224) scores; above 0 leans to change."""
        x = (torch.stack([before, after], dim=2) - self.mean) / self.std        # (B, 6, 2, H, W)
        tokens = self.encoder.forward_features(x)[-1][:, 1:]                      # drop the summary token
        side = before.shape[-1] // PATCH
        grid = tokens.reshape(len(x), 2, side, side, -1).permute(0, 1, 4, 2, 3)  # (B, 2, width, 14, 14)
        first, second = grid[:, 0], grid[:, 1]
        return self.decoder(torch.cat([first, second, (second - first).abs()], dim=1))[:, 0]


def tile_starts(length, step):
    """Left edges of tiles of CHIP pixels that cover a side of the picture."""
    if length <= CHIP:
        return [0]
    starts = list(range(0, length - CHIP, step))
    return starts + [length - CHIP]


def probability_map(model, before, after, step=CHIP // 2):
    """Run the model over a whole site in overlapping tiles and average. (6, H, W) each -> (H, W) from 0 to 1.

    Pixels with no clear view in either picture come back as 0.
    """
    unseen = np.isnan(before).any(axis=0) | np.isnan(after).any(axis=0)
    before, after = (torch.from_numpy(np.nan_to_num(p.astype("float32"))) for p in (before, after))
    height, width = before.shape[1:]
    total, count = np.zeros((height, width), "float32"), np.zeros((height, width), "float32")
    spots = [(top, left) for top in tile_starts(height, step) for left in tile_starts(width, step)]
    device = next(model.parameters()).device     # the processor or graphics card the model sits on
    model.eval()
    with torch.no_grad():
        for start in range(0, len(spots), 16):
            batch = spots[start:start + 16]
            cut = lambda p: torch.stack([p[:, t:t + CHIP, l:l + CHIP] for t, l in batch]).to(device)
            scores = torch.sigmoid(model(cut(before), cut(after))).cpu().numpy()
            for (top, left), score in zip(batch, scores):
                total[top:top + CHIP, left:left + CHIP] += score
                count[top:top + CHIP, left:left + CHIP] += 1
    result = total / np.maximum(count, 1)
    result[unseen] = 0
    return result
