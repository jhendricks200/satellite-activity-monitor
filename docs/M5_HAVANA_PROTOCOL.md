# Havana single-scene test protocol

Frozen on 28 December 2026 (UTC). The commit that adds this file, pushed to
GitHub, is the record of that. The same commit adds `havana_test.py`,
`truth/havana/zones.geojson`, `truth/havana/water.npy` and
`truth/havana/prepared.json`. None of them is edited afterwards.

Every result is published as measured, including a blank one. If something
has to change after the post-strike scene has been read, it is listed in
`RESULTS.md` with the reason and the result that prompted it.

## What was known at the freeze

This is not a blind test of whether damage exists. United States strikes hit
a naval shipyard in Casablanca, on the eastern side of Havana Bay, in the
early morning of December 28. Before this file was written, AP ground photos
of damage at the yard were already published, and news reports citing United
States officials said four warehouse units were hit. Reports describe a
collapsed building, a damaged perimeter wall and smoke.

What was not available is the Sentinel-2 scene of 28 December. By the
satellite's repeat pattern the overflight itself was due at about 16:07 to
16:17 UTC, so it had probably happened. At 16:51 UTC neither the
Copernicus catalogue nor Earth Search listed any scene of this tile sensed
on 28 December. The detectors, zones and rules were fixed without it.

Pre-strike scenes were read before the freeze, on purpose, to measure how
much the detectors flag at this yard when nothing has happened. Those numbers
are below. No detector setting was changed because of them. They did prompt
one addition, the second before picture.

## The question

After a strike on a few buildings, does a free 10 metre satellite picture and
this project's existing detector show a change at the yard that stands out
from ordinary harbour noise? And does the detector's 0.3 hectare floor hide it?

Sentinel-2 is the only sensor tested. NASA FIRMS thermal detections may get
one sentence of context and carry no weight in any result.

## Scenes

All are Sentinel-2 L2A, tile T17QLF, relative orbit R097, read from Earth
Search by `monitor/imagery.py`.

| Role | Scene |
|---|---|
| After | First scene sensed from 28 December 2026 that passes the gate below |
| Before, pair A | `S2B_17QLF_20261223_0_L2A`, the last scene before the strike |
| Before, pair B | `S2C_17QLF_20261208_0_L2A`, the last scene with no cloud over the yard |
| Historical baseline | 23 monthly pictures, June 2024 to May 2026, from 102 scenes listed in `prepared.json` |

Copernicus names of the two before scenes:

- `S2B_MSIL2A_20261223T160659_N0513_R097_T17QLF_20261223T193525.SAFE`
- `S2C_MSIL2A_20261208T160641_N0513_R097_T17QLF_20261208T193556.SAFE`

Pair B exists because the 23 December scene has thin cloud over part of the
yard that the scene classification does not mark. Against 18 December, a pair
with no strike in it, 23 December flags 14.38% of the yard. Pair A is the
closest in time and pair B is the cleaner picture. Both are reported side by
side. Neither is dropped or promoted after the result.

## Zones

The grid is 294 by 290 pixels of 10 metres in EPSG:32617, from the box
-82.3510, 23.1305, -82.3225, 23.1565 (west, south, east, north).

| Zone | Rule | Land |
|---|---|---|
| Target | The polygon named "Base Granma" in OpenStreetMap, way 340046736, version 8 of 19 March 2023 | 15.85 ha |
| Adjoining yard | "Empresa Nacional de Astilleros" (Caribbean Drydock Company), way 319616797, version 9 of 16 July 2026 | 15.04 ha |
| Guard strip | Within 100 m of the target. Not scored, because homes near the yard were reported damaged | |
| Control | From 100 m to 1 km from the target, without the adjoining yard | 292.96 ha |

Version 8 of the target is used because version 9 was saved on 28 December
2026, after the strike. It differs by one added corner.

The two yards share a fence, and at least one news report treats them as the
same place. The adjoining yard is therefore reported in its own row. It never
counts as target and never counts as a false alarm.

The control takes in the rest of Casablanca, port land across the bay and
part of the refinery. Change there is treated as false alarm: ships, cranes,
containers, cloud edges and ordinary activity.

**Water rule.** A pixel is water if NDWI, (green - near-infrared) / (green +
near-infrared), is above zero in the median of the 23 baseline months. One
pixel is added all round, diagonals included. The mask is saved in
`water.npy` and is not recomputed from the after scene. Land and water are
always reported separately. Only land counts toward a signal. Flagged water
in the control (210.05 ha) is the measure of ships and water glare.

The mask is applied when results are counted, not before detection, because
the detectors run unmodified on the whole grid. A blob that crosses the
shoreline is therefore sized as one blob by the floor.

## Cloud and smoke gate

The share of target polygon pixels whose scene classification (SCL) is
0, 1, 3, 7, 8, 9, 10 or 11 must be **10% or less**. That is no data,
saturated, cloud shadow, unclassified, cloud, cirrus and snow. Whole-tile
cloud cover is ignored.

- If 28 December fails, nothing is run on it. The script moves to the next
  pass, and the next, in date order. The first pass that meets the rule is
  the after scene. On the repeat pattern those are expected on 30 December,
  2, 7 and 9 January.
- If no scene sensed by 11 January 2027 passes, the test ends with no result
  and that is published.
- Nobody may waive a failure or reject a pass by looking at the picture.
- Every scene checked is logged with its SCL counts in `gate_log.json`.
- A later pass gives clean-up and repairs time to change the yard. If one is
  used, the write-up says how many days after the strike it was taken.

SCL has no smoke class. Thick smoke may be marked as cloud and masked, and
thin smoke or haze may not be marked at all. Median blue reflectance is
recorded as a haze indicator. No rule uses it.

## Code run, with no tuning

Both detectors are imported from this repository at commit d32cadb and are
not edited.

| Test | Call | Settings |
|---|---|---|
| Pair A, pair B | `monitor.pair.pair_mode(before, after, 0.15, floor)` | Floor on: 30 pixels. Floor off: 0 |
| History | `monitor.detect.changed_pixels(series, reference, recent)` | min_shift 0.15, k 3.0, cropland filter on, max_green 0.45, all defaults |

Three facts about these settings are stated in the write-up:

- **0.15 is the full detector's threshold.** The published OSCD pair test
  used 0.35 with no floor, chosen on that benchmark. 0.15 is the setting
  under test here. The 0.35 setting is run as a secondary row.
- **The history test uses one scene as its after state.** The full detector,
  `detect.detect`, uses the median of the last six months. A single scene
  carries haze and glare that a median removes, so this is a harder use than
  the one the detector was validated on. `changed_pixels` accepts it without
  a code change. `recent` marks only the after scene, and nothing is dated.
- **`changed_pixels` has no floor of its own.** The floor is applied as
  `detect.detect` applies it: a 2 by 2 opening, then `drop_small` at 30
  pixels. Floor on is both steps. Floor off is the opening alone. The output
  before either step is saved as `history_raw`.

Thirty pixels is 0.3 hectares, or 3,000 square metres of joined change. A
single warehouse can be smaller than that.

## Quiet days

The same code was run on all 28 scenes from 1 June to 23 December 2026 that
pass the gate, giving 28 history runs and 27 pairs of neighbouring scenes.
None of these scenes is in the historical baseline. Share of target land
flagged with no strike:

| Configuration | Median day | Highest day | Highest, hectares |
|---|---|---|---|
| Pair, floor on | 0.13% | 14.38% | 2.28 |
| Pair, floor off | 1.70% | 21.51% | 3.41 |
| Pair at 0.35, no floor | 0.00% | 2.78% | 0.44 |
| History, floor on | 0.00% | 2.15% | 0.34 |
| History, floor off | 0.00% | 7.51% | 1.19 |
| History, raw | 0.26% | 11.48% | 1.82 |

The pair test's highest days both come from thin cloud in December. It needs
more than 2.28 hectares of flagged land to clear its own noise with the floor
on. The history test with the floor on needs more than 0.34.

## What counts as a signal

For each configuration, a signal is recorded only if **both** hold:

1. the flagged share of target land is above the highest quiet day, and
2. it is above the flagged share of control land in the same run.

Shares are taken over pixels that were clear in the pictures compared. If
less than 50% of control land was clear, no signal is declared either way.
The number of quiet days at or above the result is always reported.

**Headline results:** pair A, pair B and history, each with the floor on.
Floor off is the ablation, reported beside each. The 0.35 pair and the raw
history output are secondary. No configuration is named best afterwards.

A signal means the yard changed more than usual. It does not mean the flagged
pixels are damage. That needs the grading step.

## Grading, and the hold on publishing

Nothing is published on johnh.ai until independent sub-metre imagery of the
yard after the strike is public.

- Each building with visible damage in that imagery is outlined in
  `truth/havana/damage.geojson`, with an `id` and the image source. The
  outlines are drawn without the detector's masks on screen and are committed
  before `grade` is run.
- `grade` scores every configuration with `monitor/score.py` over clear land
  in both yards: precision, recall, F1, and hectares hit, missed and falsely
  flagged. Damage outside the yards is not scored.
- A damaged building counts as found if at least 25% of its scored pixels are
  flagged.
- AP ground photos may be used to help identify a building. They do not
  define an outline.

## How to run it

Python 3.12 or later with `requirements.txt` installed, from the repository
root, with network access. No login is needed.

    python havana_test.py run

Before a usable scene is listed, this prints that nothing has passed the
gate and stops. Run it again later. Earth Search listed the 18 and 23
December scenes at 21:10 and 20:43 UTC on the day they were taken. Once the
test completes it refuses to run a second time.

When the outlines exist:

    python havana_test.py grade truth/havana/damage.geojson

`python havana_test.py prepare` made the water mask, the quiet-day numbers and
the scene list. It was run before the freeze and is not run again.

## Saved outputs

Everything in `out/havana/` is committed as written, before any write-up.

| File | Holds |
|---|---|
| `gate_log.json` | Every post-strike scene checked: scene IDs, time sensed, SCL counts, pass or fail |
| `result.json` | Copernicus and Earth Search IDs, pixels in each zone, pixels clear, pixels and hectares flagged, quiet-day comparison, signal, commit, code fingerprints, library versions |
| `<configuration>.npy`, `.png` | The change mask, and the same mask drawn on the after picture |
| `after_bands.npy`, `*_before_bands.npy` | The six bands as read |
| `after_scl.npy`, `*_before_scl.npy` | The scene classification |
| `grade.json` | Scores, once outlines exist |

`result.json` also records whether the baseline rebuilt from the archive
matches the fingerprint taken at the freeze. A mismatch is reported and does
not stop the run.

## What this cannot show

- One yard, one strike and probably one scene. It says nothing about how
  often the method would work elsewhere.
- At 10 metres, with shortwave infrared at 20, a hole in a roof or a burned
  interior under a standing roof may leave no trace.
- The detector sees change, and cannot tell strike damage from a moved ship,
  cleared rubble or new containers.
- A blank result means this method did not separate the yard from its noise.
  It is not evidence that the yard was undamaged.

Zone outlines: OpenStreetMap contributors, Open Database License. Imagery:
contains modified Copernicus Sentinel data 2024 to 2027.
