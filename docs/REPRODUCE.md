# Reproduce the experiments

The [README](../README.md) covers the local viewer and offline tests.
Use a separate checkout with the same Python setup for new experiments.
Run from the repository root. Several scripts overwrite tracked scores,
logs, weights and images. Keep the original checkout for comparison.

## Inputs and order

1. For the fire and control comparisons, cache monthly imagery using
   the windows below. These commands read public Earth Search imagery
   over the network. Start with Eaton to check one civilian example.

       python run.py eaton_fire 2022-01-01 2025-07-31
       python run.py palisades_fire 2022-01-01 2025-07-31
       python run.py yelabuga_control 2019-04-01 2026-11-30

2. For OSCD, get the three archives from the [authors](https://rcdaudt.github.io/oscd/).
   Rename the extracted directories so these paths exist. Replace CITY with
   each city name and keep the supplied training and test splits.

       data/oscd/images/train.txt
       data/oscd/images/test.txt
       data/oscd/images/CITY/imgs_1_rect/B02.tif
       data/oscd/images/CITY/imgs_2_rect/B02.tif
       data/oscd/train_labels/CITY/cm/CITY-cm.tif
       data/oscd/test_labels/CITY/cm/CITY-cm.tif

3. The repository includes solar site selections and outlines. Skip both
   selection scripts unless checking the selection rule against USPVDB
   v4.0. For the full site build, also run the Alabuga and remaining site
   commands below, then the construction check, then the site builder.

       python run.py alabuga 2019-04-01 2026-11-30

## Experiment record and commands

Milestone 1 is done: data pipeline and baseline detector on one monitored
site, a no-change control and a civilian validation site.

Milestone 2 is done, and its answer is no: the learned detector does not
ship. Trained on OSCD, it beat a cut-down baseline on the OSCD test pairs
(F1 0.380 against 0.060) and lost to the full baseline on this project's
task (F1 0.161 against 0.821 at a blind wildfire site, with more false
alarms on the no-change control). The baseline ships alone. Details,
including the measured cost of the top-of-atmosphere gap, are in
`RESULTS.md`.

    python train.py              # train the network on OSCD (needs data/oscd)
    python compare_oscd.py       # comparison A
    python compare_sites.py      # comparison B
    python reflectance_gap.py    # reflectance gap test

Milestone 3 added the website. `build_site.py` reruns the detector
on the cached monthly pictures and writes the pictures and `site/data.json`.
The page itself is three plain files with no libraries: `site/index.html`
(the text), `site/style.css` (the look) and `site/app.js` (fills the page
from `data.json`).

    python run.py tuapse_refinery 2022-04-01 2026-11-30
    python run.py shahroud_missile 2022-01-01 2026-11-30

The page puts the scorecard up front and keeps three things apart: wildfire
validation, which the detector passes; a construction test on two solar
farms, which it fails; and construction and strike damage at the monitored
sites, which has no number.

A second monitored site, the Tuapse oil refinery, was added during this
milestone. Its numbers and the one setting chosen after a first run are in
`RESULTS.md`.

A third, the Shahroud missile production site in Iran, is a recorded miss:
the detector flagged nothing on bare desert where the pictures show new
buildings. It stays on the page as a known limit.

Construction was then tested against independent ground truth: two solar
farms from the U.S. Large-Scale Solar Photovoltaic Database, picked by a
rule that was committed first (`docs/M3_CONSTRUCTION_PROTOCOL.md`). The
detector found 0.4% of one and none of the other. The result is in
`RESULTS.md` and on the scorecard, and no setting was changed.

    python -m truth.pick_solar <uspvdb.geojson>   # applies the site rule
    python run.py solar_orion 2019-01-01 2025-10-31
    python run.py solar_gemini 2019-01-01 2025-10-31
    python construction_check.py                  # scores both, filter on and off
    python build_site.py                          # rebuild from all eight site caches

Milestone 4 then asked whether a more complex method earns its cost, under
`docs/M4_COMPARISON_PROTOCOL.md`. Three versions were committed before four
unseen solar farms were opened: the detector as it stood, a revised
detector (`monitor/detect2.py`, still a per-pixel rule) and Prithvi-EO-2.0
in its smallest size, a pretrained model from IBM, NASA and Jülich,
fine-tuned for about ten minutes on four processor cores
(`monitor/prithvi.py`). F1 over the four farms: 0.218, 0.330 and 0.830. On
the OSCD city benchmark: 0.060, 0.061 and 0.399. Prithvi trained on solar
farms finds no burn scars, so it is a specialist. The revised detector
meets the written rule to replace the original at the monitored sites, but
its gain came mostly from one farm, so the original stays there for now.
Everything is in `RESULTS.md`.

    python -m truth.pick_comparison <uspvdb.geojson>   # test, training and validation farms by rule
    python comparison_data.py training
    python comparison_data.py validation
    python train_prithvi.py solar tiny
    python train_prithvi.py oscd tiny
    python train_prithvi.py solar 100M
    python train_prithvi.py oscd 100M
    python comparison_data.py test                     # only after every version is committed
    python compare_construction.py track_s
    python compare_construction.py track_b
    python compare_construction.py guard

The Prithvi model and its weights are downloaded from Hugging Face into
`data/prithvi/` on first use. The fine-tuned weights are not in the
repository. Their fingerprints are in `models/prithvi_*.json`.

The 100M version was run next under the protocol's escalation rule (0.906
on the farms, 0.470 on the cities). The 300M version needs a graphics card:

    python colab_bundle.py      # packs the finished pictures and the code it needs into two zips

[The V5 run sheet](V5_RUN.md) gives the steps to run `colab_v5.py` on them from the
command line, with the same training loop. `notebooks/prithvi_300M_colab.ipynb`
records the historical Colab workflow. Its original bundle checksums will reject new bundles.

It was run on 15 December on a rented NVIDIA L4 and scored 0.848 on the
farms and 0.330 on the cities, below the 100M version on both. The tiny
version, trained again on the same card with the same data and seed, scored
0.901 and 0.259 against 0.830 and 0.399 on processors, so one training run
moves the score about as much as model size does. `RESULTS.md` has both runs
and what can and cannot be concluded. The returned files are in `out/m4/v5/`
and `out/m4/v5_tiny_on_card/`.

## Reproduction limits

New runs fetch configuration, Python source and pretrained weights from
the revisions in [the loader](../monitor/prithvi.py). It checks SHA-256
before using downloaded or cached files. A mismatch stops the run. Keep
old caches separate if comparing model revisions. The pins establish a
reference for future runs. The original upstream revisions were not recorded.
Source catalogs, hardware and library versions can also change results.

## Commit ids

Commit messages were cleaned before this repository was published, which
changed every commit id. The ids cited in `RESULTS.md` and the protocols
are the public ones. Run outputs under `out/` and `site/data.json` keep the
ids they were written with during development: `b048c66` is `9c6dcd6` here
and `366f015` is `c308180`. The Milestone 2 protocol commit `d7fc9fb` was
folded into the Milestone 2 merge and has no separate commit here.
