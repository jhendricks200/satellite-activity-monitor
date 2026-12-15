"""The learned detector: a small Siamese network that compares two pictures.

Design: FC-Siam-diff, from the OSCD authors (Daudt, Le Saux and Boulch,
2018). "Siamese" means one encoder with one set of weights reads both
pictures, so both are described in the same terms. The decoder then works
from the difference between the two descriptions at every scale and outputs,
for each pixel, a score for "changed".
"""
import numpy as np
import torch
from torch import nn


def block(channels_in, channels_out, convs):
    """A run of 3x3 convolutions, each followed by normalisation and ReLU."""
    layers = []
    for i in range(convs):
        layers += [nn.Conv2d(channels_in if i == 0 else channels_out, channels_out, 3, padding=1),
                   nn.BatchNorm2d(channels_out), nn.ReLU(inplace=True)]
    return nn.Sequential(*layers)


class SiamDiff(nn.Module):
    def __init__(self, bands=6):
        super().__init__()
        # Encoder: four stages, each halving the picture and doubling the features.
        self.down = nn.ModuleList([block(bands, 16, 2), block(16, 32, 2), block(32, 64, 3), block(64, 128, 3)])
        self.pool = nn.MaxPool2d(2)
        # Decoder: four stages back up to full size. Each takes the upsampled
        # features joined with the before/after difference at that scale.
        self.up = nn.ModuleList([nn.ConvTranspose2d(c, c, 2, stride=2) for c in (128, 64, 32, 16)])
        self.merge = nn.ModuleList([block(256, 64, 3), block(128, 32, 3), block(64, 16, 2), block(32, 16, 1)])
        self.out = nn.Conv2d(16, 1, 3, padding=1)

    def encode(self, x):
        features = []
        for stage in self.down:
            x = stage(x)
            features.append(x)   # kept before pooling, for the decoder
            x = self.pool(x)
        return x, features

    def forward(self, before, after):
        _, f_before = self.encode(before)
        x, f_after = self.encode(after)
        for up, merge, a, b in zip(self.up, self.merge, reversed(f_before), reversed(f_after)):
            x = merge(torch.cat([up(x), torch.abs(a - b)], dim=1))
        return self.out(x)[:, 0]   # one score per pixel; above 0 leans "changed"


def standardise(picture):
    """Rescale each band of one picture to mean 0 and spread 1. Unseen pixels become 0.

    Done per picture, as in the OSCD authors' code, so that overall brightness
    differences between two dates or two processing levels matter less.
    """
    mean = np.nanmean(picture, axis=(1, 2), keepdims=True)
    spread = np.nanstd(picture, axis=(1, 2), keepdims=True)
    return np.nan_to_num((picture - mean) / spread, nan=0.0).astype("float32")


def predict(model, before, after):
    """(6, H, W) before and after pictures -> (H, W) probability of change."""
    h, w = before.shape[1:]
    pad = ((0, 0), (0, -h % 16), (0, -w % 16))   # the network needs sides divisible by 16
    a = torch.from_numpy(np.pad(standardise(before), pad, mode="reflect"))[None]
    b = torch.from_numpy(np.pad(standardise(after), pad, mode="reflect"))[None]
    model.eval()
    with torch.no_grad():
        return torch.sigmoid(model(a, b))[0, :h, :w].numpy()
