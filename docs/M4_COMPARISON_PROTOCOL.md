# Construction comparison protocol

Frozen on 15 December 2026 (UTC). The commit that adds this file is the
record of that. It was written after the first construction test
(`docs/M3_CONSTRUCTION_PROTOCOL.md`, results in `RESULTS.md`), in which the
detector found 0.4% of one solar farm and none of another. Nothing below
has been run. No site named by the rules below has been chosen or looked
at, and no imagery for one has been read.

Anything changed after a score on an unseen site has been seen is listed in
`RESULTS.md` with the score that prompted it. Every result is published as
measured, including failures. Earlier results stay as they are.

## The question

Does a more complex method find construction that the simple detector
misses, and is the gain worth its cost in computing?

## Versions

| Version | What it is |
|---|---|
| V1 | The detector as it stands (`monitor/detect.py` at commit 34471ef) |
| V2 | A revised mathematical detector, still a per-pixel rule with no training |
| V3 | Prithvi-EO-2.0 tiny (about 5 million weights), fine-tuned on this machine's processors |
| V4 | Prithvi-EO-2.0 100M, fine-tuned on this machine, only if the escalation rule below is met |
| V5 | Prithvi-EO-2.0 300M, fine-tuned on a graphics card, only if the escalation rule is met and John approves the Colab run |

Prithvi-EO-2.0 is the pretrained model published by IBM, NASA and the
Jülich Supercomputing Centre under the Apache 2.0 licence
(`huggingface.co/ibm-nasa-geospatial`). Two known mismatches are accepted
and stated: it was pretrained on 30 metre imagery and is given this
project's 10 metre pictures, and its fourth band was narrow near-infrared
where this project reads the broad near-infrared band.

## Two tracks, reported separately

Solar farms and conventional building construction are different kinds of
change. Their results are never pooled or averaged together.

### Track S: solar farm construction

Ground truth: the U.S. Large-Scale Solar Photovoltaic Database, version
4.0. It records where panels are and the year a facility began operating.
It does not record when building started or finished, so this track makes
no claim about dating beyond the window check below.

A facility is all records that share one `eia_id`, and its area is the sum
of their `p_area`. Candidates are `p_type` greenfield, `p_sys_type` ground,
`p_agrivolt` non-agrivoltaic. East means the centre is east of 100 degrees
west. West means at or west of it.

Sites, chosen by `truth/pick_comparison.py` from the database fields alone:

- **Seen sites (development):** Orion II and Gemini, from the first test.
  Their scores are known, so they may be used to design V2 and they are
  never reported as a test of V2 or V3.
- **Unseen test sites:** among facilities with `p_year` 2024, the second
  and third largest east and the second and third largest west. Four farms.
  An outline whose area on the grid is more than 1% off its `p_area` is
  replaced by the next largest in its group, and that is recorded.
- **Training and validation farms for Prithvi:** facilities with `p_year`
  2021 to 2024, leaving out the seen and test sites and any facility whose
  centre is within 20 km of one. The 16 largest east and the 16 largest
  west. In each group, every fourth by size (ranks 4, 8, 12, 16) is a
  validation farm. That gives 24 training farms and 8 validation farms. A
  farm whose outline area on the grid is more than 2% off is dropped and
  not replaced.
- Every site's bounding box is its outline bounds plus 1 km on every side.

No imagery of a test site is read until the code and settings of V2 and
the weights and threshold of V3 are committed. The commit is the record.

What each version is given at a test site:

- V1 and V2: monthly pictures from January 2019 to October 2025, before
  period January 2019 to December 2020, every month used, exactly as in the
  first test. V1 is run in both of its configurations (cropland filter on
  and off). V2 has one configuration.
- V3 to V5: two pictures made from the same monthly pictures. Before is the
  median of June to September 2019. After is the median of June to
  September 2025.

Training labels for Prithvi: a pixel is changed if it lies in any outline
with `p_year` 2021 to 2024 and unchanged if it lies in none or in one with
`p_year` 2018 or earlier. Pixels in outlines with `p_year` 2019, 2020 or
2025 are left out of training and scoring, because the two pictures cannot
say which side of the change they fall on. Training farms use the same two
pictures, built the same way.

Scoring at the test sites, as in the first test: pixel by pixel against the
facility's outline, with other facilities' outlines inside the box left out.
Reported per farm and over all four farms' pixels together: precision,
recall, F1, false positive rate, and hectares found, missed and flagged
outside. For V1 and V2, the share of correct pixels dated between January
2022 and December 2024 is reported as a consistency check only.

**Headline number for Track S: F1 over all pixels of the four unseen farms
together.**

### Track B: conventional building construction

Ground truth: the OSCD benchmark, 24 pairs of Sentinel-2 pictures of
cities, labelled by its authors for urban change. The split is the
benchmark's own and the same as in Milestone 2: 14 training cities, of
which Nantes and Hong Kong are held back to choose settings, and 10 test
cities. The benchmark gives two pictures per city and no history.

- V1: the pair mode result already recorded in Milestone 2 (F1 0.060). It
  is not rerun.
- V2: the revised measures cut down to two pictures, threshold chosen on
  the 14 training cities, as V1's was.
- V3 to V5: fine-tuned on the 12 training cities, settings chosen on the
  two held back.
- The small network from Milestone 2 (F1 0.380) stays in the table for
  reference. It is not retrained.

**Headline number for Track B: F1 over all pixels of the 10 test cities
together.** The limits recorded in Milestone 2 still apply: 24 pairs,
mostly urban growth, top-of-atmosphere pictures.

### Cross checks, secondary

Reported, and decided here so they are not chosen afterwards: the Prithvi
weights trained on solar farms scored on the OSCD test cities, and the
weights trained on OSCD scored on the four unseen farms.

## Guard sites

A version can only become the monitor's selected method if it also holds
up on the sites already measured. Each version that reaches the test is
run on the Eaton Fire, the Palisades Fire and the Yelabuga control. V2
reads the monthly pictures. Prithvi versions are given the baseline's own
before and after median pictures, as the network was in Milestone 2. These
sites are no longer blind for anyone.

## Selection rule

Written before any score exists.

- **V2 replaces V1 at the monitored sites only if** its Track S headline F1
  is at least 0.05 above the better of V1's two configurations, its F1 is
  no more than 0.05 below V1's at each fire (0.821 at Eaton, 0.807 at
  Palisades), and it flags less than 1% of the control.
- **A Prithvi version replaces the mathematical detector only if** its
  Track S headline F1 is at least 0.05 above the better of V1 and V2 and it
  meets the same fire and control conditions.
- A version that wins a track and fails the guard is reported as a
  specialist and is not used at the monitored sites.
- If nothing meets the rule, V1 stays and the miss stays on the page.

## Escalation rule

- V4 is run only if V3's headline F1 on either track is no more than 0.05
  below the best mathematical version on that track.
- V5 is run only if V4's headline F1 beats V3's by at least 0.05 on either
  track, and John approves, because it needs a graphics card that this
  project does not have.
- A larger version is trained with the same data, labels and recipe as V3.
  Every version that is run is reported. No table picks the best of them
  after the fact.

## Prithvi recipe

Fixed here. Anything adjusted on the validation farms or held-back cities
is recorded in `RESULTS.md`. Nothing is adjusted on a test site.

- Input: two pictures, six bands, in chips of 224 by 224 pixels, scaled as
  the model's published configuration expects.
- A small decoder on top of the pretrained encoder turns its output for the
  two pictures into a change map. The encoder is trained too, at a tenth of
  the decoder's learning rate.
- Up to 20 passes over the training chips, with flips and quarter turns.
  The weights kept are those with the best F1 on the validation farms
  (Track S) or held-back cities (Track B). The decision threshold is chosen
  there too.

## Cost, reported for every version

Number of weights, size of the download, time to train, time to score one
site, the processors and memory used, and any money spent. No money is to
be spent and no Colab is set up unless the escalation rule calls for V5 and
John approves.

## What this cannot show

- Four solar farms and ten cities are small tests.
- A network trained on solar farm outlines learns solar farms. Track S says
  nothing about buildings, and neither track says how a version does at a
  missile plant or a refinery. The monitored sites still have no ground
  truth.
- Solar outlines mark panels at the date of the publisher's imagery. Ground
  cleared for a farm and not yet covered counts as unchanged.
