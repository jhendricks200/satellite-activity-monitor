# Milestone 2 evaluation protocol

Frozen on 15 December 2026 (UTC), before any detector was run on the OSCD
test pairs or on the Eaton Fire site. The commit that adds this file is the
record of that. Anything changed after a score has been seen is listed in
`RESULTS.md` under "Changes made after seeing scores", with the score that
prompted it. Results that go against the network, or against the baseline,
are published as measured.

## Words used

- **Estimated change month**: the month the detector assigns to a change. It
  is an estimate from imagery.
- **Confirmed event date**: a date from an official record, such as a fire's
  discovery time. Only validation sites have one.

The two are never merged. Monitored sites have estimated months only.

## Data

- OSCD: 24 Sentinel-2 pairs, split by its authors into 14 training cities
  (`train.txt`) and 10 test cities (`test.txt`). The split is used as given.
- Bands: the six the monitor reads (B02, B03, B04, B08, B11, B12), from the
  10 m resampled images. Reflectance is the stored number divided by 10,000.
- Two training cities, nantes and hongkong, are held back from training and
  used to choose settings. The 10 test cities are scored once, at the end.

## The two methods

**Network.** A small Siamese network (the FC-Siam-diff design from the OSCD
authors' paper, Daudt et al. 2018): one encoder applied to both pictures
with shared weights, and a decoder that receives the difference between the
two sets of features. Trained from scratch on the 12 remaining training
cities: 96 by 96 pixel patches, flips and quarter turns, class-weighted
loss, Adam, learning rate 0.001, 50 epochs, random seed 0. The epoch kept
and the decision threshold (from 0.1 to 0.9 in steps of 0.1) are the ones
with the best F1 on the two held-back cities.

**Baseline, pair mode.** Picture one is the before state and picture two is
the after state. A pixel is changed when any of the four indices shifts by
more than a threshold. The threshold (0.05 to 0.40 in steps of 0.05) and
the smallest blob kept (0 or 30 pixels) are the ones with the best F1 on
the 14 training pairs. This is the full baseline's first test alone. It has
no history, so it has no spread test, no cropland filter and no dating.

## Comparison A: OSCD test pairs

Precision, recall, F1 and false positive rate for each method, counted over
all pixels of the 10 test pairs together, plus a table per city. This is the
network's home ground, and the baseline is cut down to fit it.

## Comparison B: this project's sites

Both methods produce a change map for the same site and period.

- The baseline runs in full on the monthly series, with each site's
  settings from `sites.json`.
- The network is given the baseline's own before and after pictures: the
  median of the reference months and the median of the latest six months.
  The network weights and threshold are the ones fixed in comparison A. The
  full baseline's last step (drop blobs under 30 pixels) is applied to
  neither more nor less than the baseline: the network's map is scored as it
  comes out.
- Sites: the no-change control (percent of area flagged), the Eaton Fire
  (blind, scored against the official perimeter), and the Palisades Fire
  (reported, but not blind for the baseline, whose cropland filter setting
  was chosen there after a first score).
- The Eaton site uses the Palisades settings unchanged: same reference
  period, same run window (2022-01-01 to 2025-07-31), cropland filter off.
  Its limit: same region and same week as Palisades, so it tests whether the
  settings carry to new ground, not to a new climate or season.

This is the baseline's home ground. The network is out of its training
range, because OSCD is labelled mostly for urban growth and its imagery is
top-of-atmosphere.

## Decision rule

The network ships only if both hold:

1. Its F1 at the Eaton Fire is higher than the full baseline's.
2. It flags no larger a share of the no-change control than the baseline.

Otherwise the baseline ships alone and the network's result is published as
a negative result. Comparison A is published either way and does not decide.

## Reflectance gap test

OSCD pictures are top-of-atmosphere (Level-1C). The monitor reads surface
reflectance (Level-2A). To measure what that costs:

- Sites: Palisades Fire and Eaton Fire.
- For each site, one before pass and one after pass: the pass with the most
  clear pixels over the site in the 30 days before 7 January 2025, and in
  days 14 to 60 after it. Clear pixels come from the Level-2A scene
  classification of the same pass.
- The same two passes are read twice, once as Level-1C and once as
  Level-2A. Level-1C numbers from 2022 onward carry an offset of 1,000,
  which is removed, so both are reflectance on the same scale.
- The network and the pair-mode baseline each run on both versions and are
  scored against the official perimeter. The measured impact is the change
  in precision, recall and F1 between the two versions, per method and per
  site. The median reflectance of each band in both versions is reported
  beside it.

## Carried over from milestone 1

The construction dating criterion (facility-by-facility check of estimated
change months at Alabuga against published construction windows) stays
marked partly met.
