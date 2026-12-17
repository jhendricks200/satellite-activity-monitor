# Satellite Activity Monitor

**[Live demo](https://satellite.johnh.ai/)** · Compare predictions on the Eaton Fire and explore satellite imagery over time.

I built a change detector for Sentinel-2 imagery and tested whether a fine-tuned
Earth observation model could replace it. **Prithvi 300M scored 0.848 F1
on four unseen solar farms. With the same solar weights, it scored 0.002
on the Eaton Fire.** The original rules scored 0.821 there.

I kept the original detector at all three monitored sites. The revised
rules passed the selection test, but most of their gain came from one farm.
None of the three sites has independent labels for measuring accuracy.
The monitor estimates when the ground changed. Imagery alone cannot establish intent.

[Results and failures](RESULTS.md) · [Selection protocol](docs/M4_COMPARISON_PROTOCOL.md) · [Data and credits](docs/SOURCES.md)

| Scarlet Solar, July 2019 | Same area, July 2025 |
| --- | --- |
| ![Fields before construction](site/img/scarlet/2019.jpg) | ![Rows of solar panels after construction](site/img/scarlet/2025.jpg) |

Contains modified Copernicus Sentinel data (2019, 2025). These single scenes
illustrate one farm. The scores below use composites.

## Run the viewer locally

From the repository root, serve the included viewer with Python 3.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open [the monitor](http://127.0.0.1:8000/). Compare dates, inspect the
prediction overlays and open Validation to see the mistakes. The viewer
works without credentials, a GPU, training data or a build step.

## What the benchmarks measure

| Method | Solar F1 | City F1 | Eaton F1 |
| --- | ---: | ---: | ---: |
| Original rules | 0.218 | 0.060 | 0.821 |
| Revised rules | 0.330 | 0.061 | 0.800 |
| Prithvi tiny, CPU | 0.830 | 0.399 | 0.002 |
| Prithvi 100M, CPU | 0.906 | 0.470 | 0.148 |
| Prithvi 300M, L4 | 0.848 | 0.330 | 0.002 |

Solar pools pixels across four held-out farms. The original rules scored
0.218 with the cropland filter off and 0.108 with it on. City uses ten OSCD test pairs
and a reduced pair mode for the rules. Each learned model uses separate
solar and city weights. Eaton tests transfer of the solar weights, with
the cropland filter disabled for the original rules.

The tiny model scored 0.901 on solar and 0.259 on cities when retrained
on the L4. That spread limits conclusions about model size.
[CPU and GPU comparison](out/m4/v5_tiny_on_card/reproducibility_notes.md)

## Verify the evidence locally

Tested on macOS arm64 with Python 3.12. Use a fresh environment from
the repository root. The commands below use a POSIX shell.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

After installation the tests run offline, including pixel comparisons of
the Eaton and Scarlet overlays against saved predictions. They do not
retrain models. The direct dependency pins describe this verification
environment. Original GPU run versions are recorded separately.

| Question | Start here |
| --- | --- |
| How is change dated? | [Detector](monitor/detect.py) and [site sources](sites.json) |
| What failed before the final runs? | [First comparison](out/m4/first_run/) and [experiment log](RESULTS.md) |
| Can I check a score? | [Scorer](monitor/score.py), [300M metrics](out/m4/v5/v5_results.json) and [overlay tests](tests/test_site.py) |
| Can I run the experiments? | [Reproduction guide](docs/REPRODUCE.md) and [300M run sheet](docs/V5_RUN.md) |

## What the imagery can and cannot resolve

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

## License

The code is released under the [MIT License](LICENSE). Imagery, reference
data, pretrained models and typefaces keep the terms of their sources,
listed in [Data and credits](docs/SOURCES.md).
