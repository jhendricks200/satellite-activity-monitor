"""Fine-tune Prithvi-EO-2.0 to map change between two pictures.

    python train_prithvi.py solar tiny     # Track S: solar farms
    python train_prithvi.py oscd tiny      # Track B: OSCD cities

Follows the recipe in docs/M4_COMPARISON_PROTOCOL.md. Trains on the
training farms (or cities), keeps the weights with the best F1 on the
validation farms (or the two held-back cities) and chooses the decision
threshold there. Never opens a test site. Writes models/prithvi_<size>_<track>.pt
and a log beside it with the time taken.
"""
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import torch

from monitor.prithvi import CHIP, ChangeNet, tile_starts

EPOCHS, BATCH = 20, 8
# A graphics card if the machine has one: an NVIDIA card, or the graphics chip in an Apple computer.
DEVICE = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
# Newer NVIDIA cards would otherwise shorten the arithmetic in convolutions (TF32). Off, so every machine
# works in plain 32-bit numbers as the processors did for the smaller versions.
torch.backends.cudnn.allow_tf32 = False
torch.backends.cuda.matmul.allow_tf32 = False
IGNORE = 255
THRESHOLDS = [round(0.1 * i, 1) for i in range(1, 10)]


def summer_picture(key, year):
    """Median of the June to September monthly pictures of one year. (6, H, W)."""
    months = [np.load(f"data/{key}/composites/{year}-{m:02d}.npy").astype("float32")
              for m in (6, 7, 8, 9) if Path(f"data/{key}/composites/{year}-{m:02d}.npy").exists()]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(np.stack(months), axis=0)


def solar_site(key, site):
    """Before picture, after picture and label map for one farm. Label: 1 changed, 0 unchanged, 255 left out."""
    from monitor import imagery, score     # read here so a machine that is handed finished pictures needs neither
    before, after = summer_picture(key, 2019), summer_picture(key, 2025)
    grid = imagery.site_grid(site)
    outlines = json.load(open(site["truth"]))["features"]
    built = [f for f in outlines if 2021 <= f["properties"]["p_year"] <= 2024]
    unsure = [f for f in outlines if f["properties"]["p_year"] in (2019, 2020, 2025)]
    label = score.mask_from_features(built, grid).astype("uint8")
    label[score.mask_from_features(unsure, grid)] = IGNORE
    label[np.isnan(before).any(axis=0) | np.isnan(after).any(axis=0)] = IGNORE
    return before, after, label


def chips(before, after, label, step):
    """Cut one site into 224 pixel chips."""
    out = []
    for top in tile_starts(label.shape[0], step):
        for left in tile_starts(label.shape[1], step):
            window = (slice(top, top + CHIP), slice(left, left + CHIP))
            if (label[window] != IGNORE).mean() > 0.5:
                out.append((np.nan_to_num(before[:, window[0], window[1]]),
                            np.nan_to_num(after[:, window[0], window[1]]), label[window]))
    return out


def pictures(track):
    """Every training and validation site of a track, one at a time: role, before, after, label."""
    if track == "solar":
        sites = json.loads(Path("comparison_sites.json").read_text())
        for key, site in sites.items():
            if site["role"] in ("training", "validation"):
                yield (site["role"], *solar_site(key, site))
    else:
        from monitor import oscd
        for city in oscd.cities("train"):
            before, after, changed = oscd.load_pair(city, "train")
            yield ("validation" if city in oscd.HELD_BACK else "training", before, after, changed.astype("uint8"))


def load(track, source=pictures):
    """Training chips and validation chips for a track. City training chips overlap by half, the rest do not."""
    train, valid = [], []
    for role, before, after, label in source(track):
        if role == "training":
            train += chips(before, after, label, step=CHIP if track == "solar" else CHIP // 2)
        else:
            valid += chips(before, after, label, step=CHIP)
    stack = lambda items: [torch.from_numpy(np.stack([item[i] for item in items])) for i in range(3)]
    return stack(train), stack(valid)


def turned(before, after, label):
    """A random flip and quarter turn, the same for all three."""
    k, flip = int(torch.randint(4, ())), bool(torch.randint(2, ()))
    out = [torch.rot90(x, k, dims=(-2, -1)) for x in (before, after, label)]
    return [torch.flip(x, dims=(-1,)) for x in out] if flip else out


def scores_on(model, data):
    """The model's change score for every validation pixel, and the labels."""
    model.eval()
    with torch.no_grad():
        out = [torch.sigmoid(model(data[0][i:i + 16].float().to(DEVICE), data[1][i:i + 16].float().to(DEVICE))).cpu()
               for i in range(0, len(data[0]), 16)]
    return torch.cat(out), data[2]


def best_threshold(probability, label):
    keep = label != IGNORE
    truth, best = label[keep] == 1, (0.0, 0.5)
    for threshold in THRESHOLDS:
        flagged = probability[keep] > threshold
        hits = int((flagged & truth).sum())
        f1 = 2 * hits / max(int(flagged.sum()) + int(truth.sum()), 1)
        best = max(best, (f1, threshold))
    return best


def main(track, size="tiny", source=pictures, folder="models"):
    torch.manual_seed(0)
    torch.set_num_threads(4)
    train, valid = load(track, source)
    model = ChangeNet(size).to(DEVICE)
    optimiser = torch.optim.AdamW([{"params": model.decoder.parameters(), "lr": 1e-3},
                                   {"params": model.encoder.parameters(), "lr": 1e-4}], weight_decay=0.01)
    seen = train[2] != IGNORE
    share = float((train[2][seen] == 1).float().mean())
    # Changed pixels are the minority, so each counts for more, up to five times.
    loss_of = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(min((1 - share) / share, 5.0)), reduction="none").to(DEVICE)
    log = {"track": track, "size": size, "device": DEVICE, "training_chips": len(train[0]), "validation_chips": len(valid[0]),
           "changed_share_of_training_pixels": round(share, 3),
           "weights": sum(p.numel() for p in model.parameters()), "epochs": []}
    print(log, flush=True)
    path = Path(folder) / f"prithvi_{size}_{track}.pt"
    best, started = -1.0, time.time()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        order, total = torch.randperm(len(train[0])), 0.0
        for start in range(0, len(order), BATCH):
            pick = order[start:start + BATCH]
            before, after, label = (x.to(DEVICE) for x in turned(train[0][pick].float(), train[1][pick].float(), train[2][pick]))
            keep = label != IGNORE
            loss = loss_of(model(before, after), (label == 1).float())[keep].mean()
            optimiser.zero_grad()
            loss.backward()
            optimiser.step()
            total += loss.item() * len(pick)
        f1, threshold = best_threshold(*scores_on(model, valid))
        log["epochs"].append({"epoch": epoch, "loss": round(total / len(order), 4), "validation_f1": round(f1, 3),
                              "threshold": threshold, "seconds_so_far": round(time.time() - started)})
        print(log["epochs"][-1], flush=True)
        if f1 > best:
            best = f1
            torch.save(model.state_dict(), path)
            log.update(kept_epoch=epoch, validation_f1=round(f1, 3), threshold=threshold)
        log["training_seconds"] = round(time.time() - started)
        path.with_suffix(".json").write_text(json.dumps(log, indent=1))
    return log


if __name__ == "__main__":
    main(*sys.argv[1:])
