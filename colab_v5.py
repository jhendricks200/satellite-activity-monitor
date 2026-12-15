"""Train and score one Prithvi size from a bundle of finished pictures.

    python colab_v5.py <bundle folder> <output folder> [size]

Written for V5 of docs/M4_COMPARISON_PROTOCOL.md: Prithvi-EO-2.0 300M on a
graphics card, from the command line (docs/V5_RUN.md) or in Google Colab. Same data, labels and recipe as the smaller
versions: the training loop is train_prithvi.main and the pictures are the
ones colab_bundle.py packed. Writes both sets of weights, their training
logs, the flag maps and v5_results.json into the output folder. A track
whose training log is already complete there is not trained again, so a
run that was cut off can be started again.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

import train_prithvi
from monitor import score
from monitor.prithvi import ChangeNet, probability_map

DEVICE = train_prithvi.DEVICE


def group(bundle, name):
    """One group of sites from the bundle: (name, role, arrays) for each, checked against the packed fingerprints."""
    listed = json.loads((bundle / "manifest.json").read_text())["groups"][name]
    for index, entry in enumerate(listed):
        arrays = {kind: np.load(bundle / name / f"{index}_{kind}.npy") for kind in entry["arrays"]}
        for kind, fingerprint in entry["arrays"].items():
            if hashlib.sha256(np.ascontiguousarray(arrays[kind]).tobytes()).hexdigest() != fingerprint:
                raise ValueError(f"{name} {entry['name']} {kind} is not the array that was packed")
        yield entry["name"], entry["role"], arrays


def train(bundle, out, track, size):
    """Fine-tune on one track unless a finished log is already in the output folder. Returns the log."""
    log_path = out / f"prithvi_{size}_{track}.json"
    if log_path.exists() and len(json.loads(log_path.read_text())["epochs"]) == train_prithvi.EPOCHS:
        print(track, "already trained, not repeated", flush=True)
    else:
        source = lambda track: ((role, a["before"], a["after"], a["label"]) for _, role, a in group(bundle, f"train_{track}"))
        train_prithvi.main(track, size, source, out)
    return json.loads(log_path.read_text())


def trained(out, size, track):
    """A fine-tuned model, its threshold and the fingerprint of its weights file."""
    path = out / f"prithvi_{size}_{track}.pt"
    model = ChangeNet(size)
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    threshold = json.loads(path.with_suffix(".json").read_text())["threshold"]
    return model.to(DEVICE), threshold, hashlib.sha256(path.read_bytes()).hexdigest()


def flag(model, threshold, arrays):
    """The change map for one site and the seconds it took."""
    started = time.time()
    flagged = probability_map(model, arrays["before"], arrays["after"]) > threshold
    return flagged, round(time.time() - started, 1)


def score_all(bundle, out, size):
    """Every score compare_construction.py gives a Prithvi version: both tracks, both cross checks, the guard sites."""
    models = {track: trained(out, size, track) for track in ("solar", "oscd")}
    result = {"weights_sha256": {track: models[track][2] for track in models},
              "track_s": {"farms": {}}, "track_b": {"cities": {}}, "guard": {}}
    maps = {}
    for part, test, own, mask in (("track_s", "test_solar", "solar", "scored"), ("track_b", "test_oscd", "oscd", None)):
        pool = {}
        for name, label, arrays in group(bundle, test):
            keep = arrays[mask] if mask else np.ones(arrays["truth"].shape, bool)   # farms leave other farms' outlines out
            site = {"name": label} if part == "track_s" else {}
            for track, (model, threshold, _) in models.items():
                version = "own weights" if track == own else "other track's weights, cross check"
                flagged, seconds = flag(model, threshold, arrays)
                site[version] = {**score.scores(flagged[keep], arrays["truth"][keep]), "seconds": seconds}
                pool.setdefault(version, []).append((flagged[keep], arrays["truth"][keep]))
                maps[f"{name}_{track}"] = flagged
                print(part, name, version, site[version], flush=True)
            result[part]["farms" if part == "track_s" else "cities"][name] = site
        result[part]["all_test_pixels"] = {version: score.scores(np.concatenate([f for f, _ in pairs]), np.concatenate([t for _, t in pairs]))
                                           for version, pairs in pool.items()}
        print(part, "ALL", result[part]["all_test_pixels"], flush=True)
    model, threshold, _ = models["solar"]     # the guard sites are given to the solar weights, as for the smaller versions
    for name, _, arrays in group(bundle, "guard"):
        flagged, seconds = flag(model, threshold, arrays)
        entry = {"flagged_percent": round(100 * float(flagged.mean()), 2), "seconds": seconds}
        if "truth" in arrays:
            entry.update(score.scores(flagged, arrays["truth"]))
        result["guard"][name] = entry
        maps[f"{name}_solar"] = flagged
        print("guard", name, entry, flush=True)
    np.savez_compressed(out / f"flag_maps_{size}.npz", **maps)
    return result


def main(bundle, out, size="300M"):
    bundle, out = Path(bundle), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    machine = {"cuda": lambda: torch.cuda.get_device_name(0), "mps": lambda: "Apple graphics chip", "cpu": lambda: "processors only"}
    result = {"size": size, "device": machine[DEVICE](),
              "torch": torch.__version__, "shortened_arithmetic_tf32": torch.backends.cudnn.allow_tf32 or torch.backends.cuda.matmul.allow_tf32, "bundle_commit": json.loads((bundle / "manifest.json").read_text())["commit"]}
    result["training"] = {track: train(bundle, out, track, size) for track in ("solar", "oscd")}
    result.update(score_all(bundle, out, size))
    if DEVICE == "cuda":
        result["peak_graphics_memory_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1)
    (out / "v5_results.json").write_text(json.dumps(result, indent=1))
    print("wrote", out / "v5_results.json")


if __name__ == "__main__":
    main(*sys.argv[1:])
