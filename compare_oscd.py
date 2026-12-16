"""Comparison A: network against "baseline, pair mode" on the OSCD test pairs.

    python compare_oscd.py

Follows docs/M2_PROTOCOL.md. The baseline's threshold and smallest blob are
chosen on the 14 training pairs. The network's weights and threshold come
from train.py. Then both are scored once on the 10 test pairs.
"""
import json
from pathlib import Path

import numpy as np
import torch

from monitor import oscd, score
from monitor.network import SiamDiff, predict
from monitor.pair import pair_mode

THRESHOLDS = [round(0.05 * i, 2) for i in range(1, 9)]   # 0.05 to 0.40
MIN_PIXELS = [0, 30]


def pooled(flag_maps, truth_maps):
    """Scores counted over all pixels of all cities together."""
    return score.scores(np.concatenate([f.ravel() for f in flag_maps]),
                        np.concatenate([t.ravel() for t in truth_maps]))


def tune_baseline(pairs):
    """Pick the threshold and smallest blob with the best pooled F1 on the training pairs."""
    best = {"f1": -1.0}
    for threshold in THRESHOLDS:
        for min_pixels in MIN_PIXELS:
            maps = [pair_mode(a, b, threshold, min_pixels) for a, b, _ in pairs]
            f1 = pooled(maps, [y for _, _, y in pairs])["f1"]
            if f1 > best["f1"]:
                best = {"f1": f1, "threshold": threshold, "min_pixels": min_pixels}
    return best


def load_network():
    settings = json.loads(Path("models/network.json").read_text())
    model = SiamDiff()
    model.load_state_dict(torch.load("models/network.pt", map_location="cpu", weights_only=True))
    return model, settings


def main():
    baseline = tune_baseline([oscd.load_pair(c, "train") for c in oscd.cities("train")])
    model, network = load_network()
    print("baseline settings from training pairs:", baseline)
    print("network settings from held-back cities:", network)

    result = {"baseline_pair_mode": {"settings": baseline, "cities": {}},
              "network": {"settings": network, "cities": {}}}
    maps = {"baseline_pair_mode": [], "network": []}
    truths = []
    for city in oscd.cities("test"):
        before, after, truth = oscd.load_pair(city, "test")
        truths.append(truth)
        maps["baseline_pair_mode"].append(pair_mode(before, after, baseline["threshold"], baseline["min_pixels"]))
        maps["network"].append(predict(model, before, after) > network["threshold"])
        for method in maps:
            result[method]["cities"][city] = score.scores(maps[method][-1], truth)
    for method in maps:
        result[method]["all_test_pixels"] = pooled(maps[method], truths)
        print(method, result[method]["all_test_pixels"])

    Path("out/m2").mkdir(parents=True, exist_ok=True)
    Path("out/m2/comparison_a.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
