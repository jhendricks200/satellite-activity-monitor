# Facility Change Monitor

Watches strategic facilities on free Sentinel-2 satellite imagery and finds
the month each change on the ground began.

Imagery shows change on the ground. It does not show intent. What a facility
is comes from the published reporting cited for each site in `sites.json`.

### What the imagery can and cannot resolve

Sentinel-2 does not record every band at the same detail. The blue, green,
red and near-infrared bands are 10 m a pixel. The two shortwave infrared
bands and the cloud classification layer are 20 m a pixel. This project
resamples everything onto one 10 m grid so the bands line up, and resampling
adds no detail. In practice:

- The true-colour pictures and the vegetation index are real 10 m data.
- The built-up, bare-soil and burn indices use shortwave infrared, so their
  real detail is 20 m, and so is the edge of every cloud mask.
- The smallest change reported is 0.3 hectares, about 30 pixels at 10 m or
  8 pixels at 20 m. Large buildings, earthworks and burn scars are visible.
  Vehicles, equipment and small structures are not.

## How it works

1. **Find the scenes.** `monitor/imagery.py` searches the free Earth Search
   catalogue (Element 84, Sentinel-2 L2A on AWS) for scenes over the site. A
   scene is one image tile from one overflight. Where two tiles overlap a
   site, one overflight gives two scenes, so scene counts are larger than
   the number of acquisition dates. Scenes whose whole tile is rated 50%
   cloud or more are left out at this step.
2. **Keep only clear pixels.** Each scene carries a scene classification
   layer. Pixels classed as cloud, cloud shadow, cirrus, snow or no data are
   dropped pixel by pixel, because a tile rated 3% cloudy can still have a
   cloud over the site. A scene with less than a tenth of the site clear is
   dropped.
3. **One picture per month.** `monitor/composite.py` takes the median of the
   clear views in each month. November to March are skipped by default
   because snow hides the ground at Alabuga. A site can turn that off.
4. **Compare each pixel's start with its end.** `monitor/detect.py` turns
   each month into four indices (vegetation, built-up, bare soil, burn). A
   pixel's before state is its median over a reference period and its after
   state is its median over the latest six months. It has changed when an
   index moved by more than 0.15 and by more than three times that pixel's
   normal swing in the reference period (a robust spread, the median
   absolute deviation). Pixels that still turn green in season are filtered
   out as cropland, unless a site turns that off. The change is dated to
   the month the pixel crossed halfway to its after state and stayed there.
   Blobs under 0.3 hectares are dropped.
5. **Pictures and a summary.** `run.py` writes a before and after view, a map
   coloured by the year each change began, and `summary.json` listing the
   scene IDs behind every month so each result can be checked in the
   Copernicus Browser.
6. **Score against ground truth where it exists.** `monitor/score.py`
   compares the change map with an official outline and reports precision,
   recall, F1 and false positive rate. It first checks that the outline
   covers the officially reported area and stops if it does not.

The month the detector assigns to a change is an estimated change month. It
comes from imagery alone. A confirmed event date comes from an official
record and exists only for validation sites. The two are kept apart
everywhere in the outputs.

## Sites

`sites.json` holds three kinds of site. Monitored sites are the strategic
facilities the product is about. A no-change control is a settled town on
the same satellite scenes, used to put a ceiling on false alarms: what is
flagged there is either a false alarm or real change nobody has checked. A validation site
is a civilian event with official ground truth, used to put numbers on the
detector, because nobody publishes ground truth for the strategic sites.

## Run it

    pip install -r requirements.txt
    python run.py alabuga 2019-04-01 2026-11-30
    python run.py yelabuga_control 2019-04-01 2026-11-30
    python run.py palisades_fire 2022-01-01 2025-07-31
    python -m pytest -q

## Acceptance criteria

Results are recorded in `RESULTS.md`. Each milestone is judged on numbers
fixed before the run.

**Milestone 1, baseline detector**

1. No-change control: on a settled town seen on the same satellite passes as
   a monitored site, the detector flags under 1% of the area.
2. Known change: on Alabuga, the detector flags the construction that
   published reporting describes, and every dated facility that can be
   located falls in a change blob whose first month lies inside the
   published construction window. (Open: the published reports give no
   coordinates, so facilities must first be located from their figures.)
3. Every month in `summary.json` lists the scene IDs it was built from.
4. Tests pass.

The civilian validation site was added after these criteria were written, so
it has no pass bar. Its scores are reported as measured.

**Milestone 2, learned detector** (full frozen protocol: `docs/M2_PROTOCOL.md`)

The two detectors want different inputs. The baseline reads a pixel's whole
history, month after month. The network reads two pictures. OSCD supplies
only pairs of pictures, so on OSCD the baseline cannot run as built: there
is no history to measure a pixel's normal swing, no recent season for the
cropland filter and nothing to date. A single headline number from OSCD
would therefore favour the network. The comparison is split in two, and
each part says who is at a disadvantage.

*Comparison A, on OSCD (the network's home ground).* Ten test pairs, scored
pixel by pixel: precision, recall, F1 and false positive rate.

- The network is trained on the 14 training pairs.
- The baseline runs in pair mode: picture one is the before state, picture
  two is the after state, and a pixel is changed when any index shifts by
  more than a threshold. This is the baseline's first test only, with the
  history-based tests removed, and it is reported under the name "baseline,
  pair mode" so it is not mistaken for the full detector.
- Both methods may use the 14 training pairs to set their numbers (the
  network its weights, the baseline its one threshold). Neither sees the ten
  test pairs until the final score.
- Both use the same six bands the monitor reads. OSCD is top-of-atmosphere
  imagery and the monitor reads surface reflectance, which is a known gap
  between the benchmark and the product.

*Comparison B, on this project's sites (the baseline's home ground).* Both
methods produce a change map for the same site and the same period, scored
against the same truth.

- The baseline runs in full, on the monthly series.
- The network is given the baseline's own before and after pictures: the
  median of the reference months and the median of the latest months.
- Scored on: the no-change control (percent flagged), and a new validation
  site with official ground truth that is chosen and frozen before either
  method is run on it. The Palisades Fire is reported too, but it is not a
  blind test for the baseline, because the cropland filter setting was
  chosen after seeing its first score.
- The network is out of its training range here, since OSCD is labelled
  mostly for urban growth.

*Decision rule.* What ships is decided by comparison B, because that is the
product's task: the network ships only if it beats the full baseline on F1
at the new validation site and does not flag more of the control.
Comparison A is published as a benchmark figure whichever way it falls. If
the baseline wins B, that result is published and the baseline ships alone.

What the benchmark can and cannot show: OSCD is 24 Sentinel-2 image pairs
(14 for training, 10 for testing), labelled mostly for urban growth. A score
on it measures skill at urban change. It says nothing reliable about fire
damage, demolition or earthworks, and it will not be presented as if it did.

## Status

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

Milestone 3 is in progress: the website. `build_site.py` reruns the detector
on the cached monthly pictures and writes the pictures and `site/data.json`.
The page itself is three plain files with no libraries: `site/index.html`
(the text), `site/style.css` (the look) and `site/app.js` (fills the page
from `data.json`).

    python run.py tuapse_refinery 2022-04-01 2026-11-30
    python run.py shahroud_missile 2022-01-01 2026-11-30
    python build_site.py                       # after every run.py command and construction_check.py
    python -m http.server 8000 --directory site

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
    python comparison_data.py training                 # then: validation
    python train_prithvi.py solar tiny                 # then: oscd tiny
    python comparison_data.py test                     # only after every version is committed
    python compare_construction.py track_s             # also: track_b, guard

The Prithvi model and its weights are downloaded from Hugging Face into
`data/prithvi/` on first use. The fine-tuned weights are not in the
repository. Their fingerprints are in `models/prithvi_*.json`.

The 100M version was run next under the protocol's escalation rule (0.906
on the farms, 0.470 on the cities). The 300M version needs a graphics card:

    python colab_bundle.py      # packs the finished pictures and the code it needs into two zips

`docs/V5_RUN.md` gives the steps to run `colab_v5.py` on them from the
command line, with the same training loop. `notebooks/prithvi_300M_colab.ipynb`
does the same in Google Colab.

It was run on 15 December on a rented NVIDIA L4 and scored 0.848 on the
farms and 0.330 on the cities, below the 100M version on both. The tiny
version, trained again on the same card with the same data and seed, scored
0.901 and 0.259 against 0.830 and 0.399 on processors, so one training run
moves the score about as much as model size does. `RESULTS.md` has both runs
and what can and cannot be concluded. The returned files are in `out/m4/v5/`
and `out/m4/v5_tiny_on_card/`.
