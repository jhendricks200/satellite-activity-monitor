"""Train the Siamese network on the OSCD training cities.

    python train.py

Follows docs/M2_PROTOCOL.md: 12 training cities, two more held back to pick
the epoch and the decision threshold, 96 pixel patches with flips and
quarter turns, class-weighted loss, Adam, 50 epochs, seed 0. Writes
models/network.pt and models/network.json. Never opens the test cities.
"""
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from monitor import oscd, score
from monitor.network import SiamDiff, standardise, predict

PATCH, PATCHES_PER_EPOCH, BATCH, EPOCHS = 96, 640, 32, 50
THRESHOLDS = [round(0.1 * i, 1) for i in range(1, 10)]


def random_patch(rng, before, after, label):
    """Cut the same random square from both pictures and the mask, then flip and turn it."""
    h, w = label.shape
    top, left = rng.integers(0, h - PATCH), rng.integers(0, w - PATCH)
    cut = [x[..., top:top + PATCH, left:left + PATCH] for x in (before, after, label)]
    if rng.random() < 0.5:
        cut = [np.flip(x, axis=-1) for x in cut]
    turns = rng.integers(0, 4)
    return [np.rot90(x, turns, axes=(-2, -1)).copy() for x in cut]


def main():
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    train_cities = [c for c in oscd.cities("train") if c not in oscd.HELD_BACK]
    train = [oscd.load_pair(c, "train") for c in train_cities]
    train = [(standardise(a), standardise(b), y) for a, b, y in train]
    held = [oscd.load_pair(c, "train") for c in oscd.HELD_BACK]

    # Changed pixels are about 2% of the data, so they are weighted up in the loss.
    changed = sum(y.sum() for _, _, y in train)
    total = sum(y.size for _, _, y in train)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor((total - changed) / changed))
    # Larger cities are sampled more often, in proportion to their area.
    odds = np.array([y.size for _, _, y in train]) / total

    model = SiamDiff()
    optimiser = torch.optim.Adam(model.parameters(), lr=0.001)
    best = {"f1": -1.0}
    for epoch in range(1, EPOCHS + 1):
        model.train()
        losses = []
        for _ in range(PATCHES_PER_EPOCH // BATCH):
            picks = [random_patch(rng, *train[i]) for i in rng.choice(len(train), BATCH, p=odds)]
            a, b, y = (torch.from_numpy(np.stack(x)) for x in zip(*picks))
            loss = loss_fn(model(a, b), y.float())
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
            losses.append(loss.item())

        # Score the two held-back cities at every threshold; keep the best epoch.
        probabilities = [predict(model, a, b) for a, b, _ in held]
        truth = np.concatenate([y.ravel() for _, _, y in held])
        for threshold in THRESHOLDS:
            flagged = np.concatenate([p.ravel() > threshold for p in probabilities])
            f1 = score.scores(flagged, truth)["f1"]
            if f1 > best["f1"]:
                best = {"f1": f1, "epoch": epoch, "threshold": threshold}
                Path("models").mkdir(exist_ok=True)
                torch.save(model.state_dict(), "models/network.pt")
        print(f"epoch {epoch}: loss {np.mean(losses):.3f}, best so far {best}", flush=True)

    best["trained_on"] = train_cities
    best["held_back"] = oscd.HELD_BACK
    Path("models/network.json").write_text(json.dumps(best, indent=1))


if __name__ == "__main__":
    main()
