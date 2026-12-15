"""Pack what a machine with a graphics card needs to train and score a larger Prithvi.

    python colab_bundle.py        # writes out/colab/fcm_v5_bundle_1.zip and _2.zip

For V5 of docs/M4_COMPARISON_PROTOCOL.md. This repository is private and
its pictures are not in git, so the Colab notebook is handed two zips. They
hold the finished pictures, which are the same arrays the smaller
versions were trained and scored on, and the few code files that
colab_v5.py runs. A fingerprint of every array goes into manifest.json
so the other machine can check that nothing changed on the way.
"""
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

import numpy as np

import run
import train_prithvi
from compare_sites import SITES as GUARD_SITES, median_picture
from monitor import imagery, oscd, score

OUT = Path("out/colab")
CODE = ["monitor/__init__.py", "monitor/prithvi.py", "monitor/score.py", "train_prithvi.py", "colab_v5.py",
        "docs/M4_COMPARISON_PROTOCOL.md"]


def training(track):
    """Training and validation pictures, in the order train_prithvi reads them."""
    return [(f"{track}_{i:02d}", role, {"before": before, "after": after, "label": label})
            for i, (role, before, after, label) in enumerate(train_prithvi.pictures(track))]


def test_farms():
    """The four test farms, with the outline and the pixels that are scored, as compare_construction.py makes them."""
    sites = {k: s for k, s in json.loads(Path("comparison_sites.json").read_text()).items() if s["role"] == "test"}
    out = []
    for key, site in sites.items():
        grid = imagery.site_grid(site)
        outlines = json.load(open(site["truth"]))["features"]
        truth = score.mask_from_features([f for f in outlines if f["properties"]["own"]], grid)
        score.check_area(truth, site["truth_hectares"])
        scored = ~(score.mask_from_features([f for f in outlines if not f["properties"]["own"]], grid) & ~truth)
        out.append((key, site["name"], {"before": train_prithvi.summer_picture(key, 2019),
                                        "after": train_prithvi.summer_picture(key, 2025),
                                        "truth": truth, "scored": scored}))
    return out


def test_cities():
    out = []
    for city in oscd.cities("test"):
        before, after, truth = oscd.load_pair(city, "test")
        out.append((city, "test", {"before": before, "after": after, "truth": truth}))
    return out


def guard_sites():
    """Fires and control: the median before and after pictures the smaller versions were given."""
    sites = json.loads(Path("sites.json").read_text())
    out = []
    for key, window in GUARD_SITES.items():
        site = sites[key]
        months, stack, _, grid = run.load_composites(key, site, *window)
        reference = np.array([site["reference"][0] <= m <= site["reference"][1] for m in months])
        recent = np.arange(len(months)) >= len(months) - 6
        arrays = {"before": median_picture(stack, reference), "after": median_picture(stack, recent)}
        if "truth" in site:
            arrays["truth"] = score.truth_mask(site["truth"], grid)
        out.append((key, "guard", arrays))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    groups = {"train_solar": lambda: training("solar"), "train_oscd": lambda: training("oscd"),
              "test_solar": test_farms, "test_oscd": test_cities, "guard": guard_sites}
    manifest = {"commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
                "groups": {}}
    for group, make in groups.items():
        (OUT / "bundle" / group).mkdir(parents=True, exist_ok=True)
        manifest["groups"][group] = []
        for index, (name, role, pictures) in enumerate(make()):
            entry = {"name": name, "role": role, "arrays": {}}
            for kind, array in pictures.items():
                np.save(OUT / "bundle" / group / f"{index}_{kind}.npy", array)
                entry["arrays"][kind] = hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()
            manifest["groups"][group].append(entry)
        print(group, len(manifest["groups"][group]), "sites", flush=True)
    (OUT / "bundle" / "manifest.json").write_text(json.dumps(manifest, indent=1))
    zip_up(list(groups))


def zip_up(groups):
    """Two zips of about 300 MB each, which move more easily than one. bzip2 packs these pictures a third smaller than plain zip."""
    members = {"fcm_v5_bundle_1.zip": [OUT / "bundle" / groups[0]],
               "fcm_v5_bundle_2.zip": [OUT / "bundle" / group for group in groups[1:]] + [OUT / "bundle" / "manifest.json"]}
    for name, paths in members.items():
        with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_BZIP2) as bundle:
            for path in paths:
                for file in sorted(path.rglob("*.npy")) if path.is_dir() else [path]:
                    bundle.write(file, file.relative_to(OUT))
            if name.endswith("2.zip"):
                for path in CODE:
                    bundle.write(path, path)
        print("wrote", OUT / name, round((OUT / name).stat().st_size / 1e6), "MB")


if __name__ == "__main__":
    main()
