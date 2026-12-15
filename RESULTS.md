# Results

A note on words, added 15 December 2026. Sections written before that date
count "passes". Those counts are satellite scenes: one image tile from one
overflight. Where two tiles overlap a site, one overflight gives two scenes.
The Eaton Fire's 532 scenes fall on 211 dates and Tuapse's 345 on 186. At
the other sites each date gave one scene. Scenes are also filtered once
before any pixel is read: a scene whose whole tile is rated 50% cloud or
more is not requested.

Runs on 14 December 2026. For Alabuga and Yelabuga:
`python run.py <site> 2019-04-01 2026-11-30`, before state April 2019 to
October 2020, after state the latest six clear months, winter months
skipped. The fire site is described in its own section below.

| Site | Role | Area (ha) | Passes read | Monthly pictures | Flagged (ha) | Flagged (%) |
|---|---|---|---|---|---|---|
| Alabuga zone | monitored | 8,037 | 588 | 54 | 436.6 | 5.43 |
| Yelabuga town | no-change control | 1,729 | 309 | 54 | 1.7 | 0.10 |
| Palisades Fire | civilian check with ground truth | 34,014 | 172 | 43 | 6,890.6 | 20.26 |

## Civilian check with ground truth: Palisades Fire

Run of `python run.py palisades_fire 2022-01-01 2025-07-31`. Before state:
January 2022 to December 2024. After state: February to July 2025. 172
passes read, 43 monthly pictures, all months used (no snow).

Ground truth is the official perimeter from the National Interagency Fire
Center (incident 2025-CALFD-000738, 23,448 acres, discovered 7 January 2025,
perimeter current on 21 January 2025). Every pixel of the 34,014 hectare
site is scored as inside or outside that outline.

**Corrected scores (repaired outline, 9,487 hectares on the grid against
9,489.1 officially reported):**

| Setting | Precision | Recall | F1 | False positive rate | Hits dated January 2025 | Hits dated January or February |
|---|---|---|---|---|---|---|
| Default (cropland filter on) | 0.982 | 0.264 | 0.417 | 0.19% | 76% | 95% |
| Cropland filter off | 0.960 | 0.697 | 0.807 | 1.14% | 57% | 71% |

**Original scores (outline as downloaded, superseded, kept for the record):**

| Setting | Precision | Recall | F1 | False positive rate | Hits dated January 2025 | Hits dated January or February |
|---|---|---|---|---|---|---|
| Default (cropland filter on), first run | 0.983 | 0.261 | 0.413 | 0.18% | 76% | 95% |
| Cropland filter off, second run | 0.960 | 0.689 | 0.802 | 1.12% | 57% | 71% |

Why the scores were corrected: the perimeter as downloaded was invalid
geometry. The ArcGIS GeoJSON export wrote two unburned islands inside the
fire (73.1 and 49.2 hectares) as separate polygons on top of the main one,
where they should be holes cut out of it. The scoring mask filled them in
and covered 9,609 hectares, 1.3% more than the official 9,489. An
independent review caught this. `truth/repair_perimeter.py` rebuilds the
outline with the islands as holes, the file as downloaded is kept beside the
repaired one, the scorer now stops if the outline's area is more than 1%
off the official figure, and six tests in `tests/test_truth.py` cover the
fault. The detector's change map did not change, only what it is scored
against. To reproduce the default row, set `cropland_filter` to true for the
site in `sites.json`.

What this shows:

- The first run used the settings tuned on Alabuga and missed three quarters
  of the burn. The cause was the cropland filter. It drops any pixel that
  still turns green, and burned hillsides regrow within months. The filter
  is right next to farmland and wrong for fire.
- The second run turned that one filter off for this site. That choice was
  made after seeing the first result, so the second row is not a blind
  score. No threshold was changed.
- Almost everything flagged is inside the official outline (precision 0.96).
- The detector did flag part of the two unburned islands as changed: the
  correction moved about 5 hectares from hits to false alarms.
- A fire perimeter is the outer edge of the fire and can enclose unburned
  patches and surviving buildings, so some of the missing recall may be
  ground that did not burn. That share has not been measured. (Corrected 15
  December 2026: this line used to say recall cannot reach 1.0 against the
  outline. That was wrong as stated. A detector that flagged every pixel
  inside the outline would score recall 1.0.)
- Dating is weaker on fire than the area score. 29% of correctly flagged
  pixels are dated late, mostly to June 2025. Spring regrowth pulls those
  pixels back toward their before state, and they cross over again when the
  hills dry out in summer. The dating rule assumes a change that stays put.

## Milestone 1 criteria

1. **No-change control: pass.** 0.10% flagged against a bar of 1%. The 1.7
   hectares sit in four small blobs at the edges of the town. They have not
   been checked on the ground, so they may be real small building work or
   false alarms. This is one control site in one climate. It does not show
   how the detector behaves in desert, on coasts or in cities that are
   growing.
2. **Known change: partly met.** The detector flags the building rows inside
   the zone and the large construction site south of the highway, and most
   of the flagged area begins in 2025 and 2026, as the cited reporting
   describes. It misses part of the southern site, where the land was
   already bare or ploughed in the before period. Facility-by-facility date
   checks against the published construction windows have not been done.
3. **Scene IDs listed: pass.** See `out/<site>/summary.json`.
4. **Tests: pass.** Thirteen of thirteen.

# Milestone 2

The evaluation protocol is in `docs/M2_PROTOCOL.md` and was frozen in commit
d7fc9fb, before any detector was run on the OSCD test pairs or on the Eaton
Fire site. Everything below follows it. Raw numbers are in `out/m2/`.

**Outcome: the baseline ships alone. The network is a negative result.** It
wins on the benchmark it was trained for and loses clearly on this project's
task. Both halves are reported.

## Comparison A: OSCD test pairs (the network's home ground)

Ten test cities, all pixels counted together.

| Method | Precision | Recall | F1 | False positive rate |
|---|---|---|---|---|
| Network | 0.355 | 0.408 | 0.380 | 4.05% |
| Baseline, pair mode | 0.058 | 0.063 | 0.060 | 5.61% |

Settings, fixed before the test pairs were opened: the network is the epoch
4 weights with decision threshold 0.9 (F1 0.48 on the two held-back
training cities); the baseline's threshold is 0.35 with no blob filter (F1
0.094 on the 14 training pairs).

What this shows:

- The network beats the cut-down baseline by a wide margin here. The pair
  mode baseline is close to useless on OSCD: the two pictures of a pair are
  taken in different seasons, so vegetation indices shift almost everywhere,
  and without a history it cannot tell season from change.
- The network's own score is modest. The OSCD authors report F1 0.579 for
  this design with all 13 bands and 0.489 with three (Daudt, Le Saux and
  Boulch 2018, Table 1). This run reaches 0.380 with six bands, a smaller
  version of the design (860,849 weights), 50 epochs on four processor cores and no
  tuning beyond the frozen protocol.
- Training did not go well and that is left as it happened: the best score
  on the held-back cities came at epoch 4 of 50 and never improved, while
  the training loss kept falling. The best threshold also sat at the top
  of the allowed range (0.9). Both point to a network that fits its
  training cities more than it learns change in general.

Per city:

| City | Network F1 | Baseline pair mode F1 |
|---|---|---|
| brasilia | 0.441 | 0.049 |
| montpellier | 0.758 | 0.064 |
| norcia | 0.106 | 0.014 |
| rio | 0.398 | 0.192 |
| saclay_w | 0.062 | 0.012 |
| valencia | 0.050 | 0.010 |
| dubai | 0.334 | 0.016 |
| lasvegas | 0.658 | 0.062 |
| milano | 0.475 | 0.156 |
| chongqing | 0.333 | 0.277 |

## Comparison B: this project's sites (the baseline's home ground)

The full baseline reads the monthly series. The network is given the
baseline's own before and after median pictures.

| Site | Method | Precision | Recall | F1 | False positive rate | Share of site flagged |
|---|---|---|---|---|---|---|
| Eaton Fire (blind) | Full baseline | 0.992 | 0.700 | 0.821 | 0.12% | 12.45% |
| Eaton Fire (blind) | Network | 0.849 | 0.089 | 0.161 | 0.34% | 1.85% |
| Palisades Fire (not blind for the baseline) | Full baseline | 0.960 | 0.697 | 0.807 | 1.14% | 20.26% |
| Palisades Fire (not blind for the baseline) | Network | 0.851 | 0.094 | 0.170 | 0.64% | 3.09% |
| Yelabuga town (no-change control) | Full baseline | | | | | 0.10% |
| Yelabuga town (no-change control) | Network | | | | | 0.65% |

Decision rule, applied as frozen:

1. Network F1 at the Eaton Fire higher than the full baseline's? No:
   0.161 against 0.821.
2. Network flags no larger a share of the control? No: 0.65% against
   0.10%.

Both fail, so the baseline ships alone.

What this shows:

- At the blind site the full baseline held up: precision 0.992, recall
  0.700, F1 0.821, with the Palisades settings unchanged. Of its correct
  pixels, 71.5% carry an estimated change month of January 2025, the month
  of the confirmed event date, and 89% carry January or February.
- The network finds about 9% of each burn. What it does flag is mostly
  right (precision about 0.85). It was trained on urban growth, and a burn
  scar is not what its training data calls change. On the Eaton map its
  hits are scattered patches of burned hillside along the foot of the
  mountains. It flags almost nothing in the burned streets of Altadena, so
  it is not simply picking out destroyed buildings.
- The Eaton site is in the same region and the same week as Palisades. It
  shows the settings carry to new ground. It does not show they carry to
  another climate or season.

## Reflectance gap test

One clear pass before each fire and one after, each read as Level-1C (top of
atmosphere, like OSCD) and as Level-2A (surface reflectance, like the
monitor).

| Site | Method | Level-1C F1 | Level-2A F1 | Change |
|---|---|---|---|---|
| Palisades Fire | Network | 0.198 | 0.106 | -0.092 |
| Palisades Fire | Baseline, pair mode | 0.814 | 0.701 | -0.113 |
| Eaton Fire | Network | 0.228 | 0.111 | -0.117 |
| Eaton Fire | Baseline, pair mode | 0.621 | 0.693 | +0.072 |

Passes used: Palisades S2A_11SLT_20250102_0_L2A and S2B_11SLT_20250308_0_L2A;
Eaton S2B_11SLT_20241218_0_L2A and S2C_11SLT_20250303_0_L2A. All four were
fully clear over the site. Precision, recall and false positive rates for
every cell are in `out/m2/reflectance_gap.json`.

Median reflectance over the Palisades site, before pass, Level-1C against
Level-2A: blue 0.099 against 0.024, red 0.060 against 0.040,
near-infrared 0.136 against 0.149, shortwave infrared 0.126 against
0.141. The gap is large in the visible bands, where the atmosphere
scatters most, and small in the infrared.

What this shows:

- For the network the gap is real and it hurts: F1 falls by about half at
  both sites when it is fed surface reflectance in place of the
  top-of-atmosphere imagery it was trained on (0.198 to 0.106 and 0.228 to
  0.111). Both scores are low either way, so the gap is not what decides
  comparison B.
- For the index baseline the sign differs by site (down 0.113 at Palisades,
  up 0.072 at Eaton), so two sites give no general answer. The Palisades
  drop has a specific cause: with surface reflectance, 3,227 of its 3,745
  false-alarm hectares lie on open ocean, where reflectance is near zero and
  index ratios swing on noise. The full baseline does not show this,
  because its spread test absorbs noisy pixels.
- This is two sites, two passes each, one kind of change. It measures the
  gap for fire scars in southern California in winter and nothing wider.

## Changes made after seeing scores

No setting was changed after its score was seen. The network's weights,
both methods' thresholds, the site settings and the decision rule were all
fixed before the scores they produced.

Things done after the protocol was frozen, for the record:

- After the reflectance gap scores were seen, one extra count was run to
  explain the Palisades result: how many false-alarm hectares lie on water.
  It changes no score and is reported above.
- Before the Eaton site was scored, the code that reads and combines passes
  was changed to use less memory (16-bit scenes, medians one band at a
  time, fewer months read at once on large sites). The first Eaton run had
  been stopped by the machine for lack of memory before producing any
  result. Monthly pictures built earlier for other sites were not rebuilt.
- The protocol does not name a source for Level-1C imagery. Google's public
  Sentinel-2 bucket was used, because the Level-1C bucket behind Earth
  Search charges the reader.

# Milestone 3

## Second monitored site: Tuapse oil refinery

A monitored site, so there is no ground truth and no score. Published
reporting (Militarnyi, 30 April 2026; UNITED24 Media, 26 April 2026) dates
drone strikes on the refinery to 16, 20 and 28 April 2026 and says more than
half of its storage tanks were destroyed or damaged. Those dates are
reported by the outlets from commercial imagery and open-source analysts.
The months below are this detector's estimates.

| Run | Monthly pictures | Flagged | Dated April 2026 | Dated January 2026 | Dated January 2024 |
|---|---|---|---|---|---|
| First run, winter months left out (the default) | 35 | 8.3 ha (0.59%) | 4.4 ha | none (winter not used) | none (winter not used) |
| Second run, every month used | 53 | 6.3 ha (0.45%) | 2.2 ha | 0.5 ha | 1.1 ha |

The site's bounding box is 1,400 hectares and takes in the refinery, the
port and part of the town. The largest flagged patch is a tank farm in the
southern half of the refinery that turns from white tanks to black ground.

Setting changed after seeing a result: the first run used the default that
leaves out November to March, which exists for snow at Alabuga. With it, any
change between November and April is dated to April, so an April estimate
could not be told apart from a winter one. Tuapse is on the Black Sea coast
and its winter pictures are usable, so `skip_months` was set to empty for
this site and the run repeated. Both runs are in the table. The site shows
the second.

What this does and does not show. The estimated month of the largest patch
agrees with the month of the reported strikes. That is one agreement at one
site and it is not a score. The flagged patch is smaller than the area that
looks burned in the pictures, and the smaller January 2024 and January 2026
patches have not been checked against anything.

## Third monitored site: Shahroud missile production site (a miss)

Published analysis (Foreign Policy Research Institute, 14 October 2026;
Associated Press, 24 September 2025) describes strikes on this site in
October 2024, June 2025 and during the war that began on 28 February 2026,
repairs after the June 2025 strikes, and tunnel digging since autumn 2024.
The bounding box is the OpenStreetMap outline of the Shahroud space base.

Settings were written down before the run: reference period January 2022
to December 2023 (before the first reported strike), every month used
(desert, and snow pixels are already removed by the cloud layer), all other
settings at their defaults.

| Monthly pictures | Scenes used | Site | Flagged |
|---|---|---|---|
| 59 | 589 | 13,614 ha | 0 ha |

The detector flagged nothing, although the monthly pictures show new
buildings, roads and graded ground in the built-up part of the site.

One diagnostic was run afterwards to explain the result. It changes no
setting. In the built-up part (400 by 500 pixels), 230 pixels (2.3
hectares) passed the pixel test, in fragments that were all below the 0.3
hectare minimum once isolated pixels were removed. Over the same area the
plain brightness of the ground changed by more than 20% on about 81
hectares. The four indices are ratios between bands. Bare ground turning
into concrete, roads or spoil changes how bright a pixel is far more than
it changes those ratios.

What this shows: the baseline detector does not work for construction on
bare desert. Its measured results so far are for burn scars in chaparral
and for a no-change town in a temperate climate, and its one large
construction site (Alabuga) was farmland and forest before it was built on.
No threshold was changed to rescue this site. A brightness measure would be
a change to the detector and would need its own frozen protocol and a
rescore of every site.

## Construction validation: two solar farms (a miss)

This is the first test of the detector against independent ground truth for
construction. The protocol is `docs/M3_CONSTRUCTION_PROTOCOL.md`. It was
committed (df0cdcc) before the truth data was downloaded and before any
imagery for these sites was read.

Ground truth is the U.S. Large-Scale Solar Photovoltaic Database, version
4.0 (14 April 2026, U.S. Geological Survey and Lawrence Berkeley National
Laboratory), which maps the panel arrays of each facility and gives the
year it began operating. `truth/pick_solar.py` applies the protocol's rule:
of 647 records that began operating in 2024, 590 facilities are greenfield,
ground mounted and not agrivoltaic. The largest east of 100 degrees west is
Orion II Solar Project in Milam County, Texas (1,148.3 hectares). The
largest at or west of it is Gemini Solar in Clark County, Nevada (1,880.2
hectares). No other mapped solar farm falls inside either bounding box.

Settings, all from the protocol: imagery January 2019 to October 2025,
before period January 2019 to December 2020, every month used (both sites
are south of 40 degrees north), all other settings at their defaults. Each
site was scored twice, as the protocol says: with the cropland filter on
(the headline, the detector as it runs at the monitored sites) and with it
off (secondary, as at the fire sites).

| Site | Cropland filter | Precision | Recall | F1 | False alarms | Found | Flagged outside | Missed |
|---|---|---|---|---|---|---|---|---|
| Orion II, Texas | on (headline) | 0.614 | 0.004 | 0.007 | 0.02% | 4.1 ha | 2.6 ha | 1,144.3 ha |
| Orion II, Texas | off | 0.121 | 0.007 | 0.014 | 0.44% | 8.5 ha | 61.2 ha | 1,139.9 ha |
| Gemini, Nevada | on (headline) | 0 | 0 | 0 | 0.01% | 0.0 ha | 0.5 ha | 1,881.0 ha |
| Gemini, Nevada | off | 0 | 0 | 0 | 0.01% | 0.0 ha | 0.5 ha | 1,881.0 ha |

Orion II used 80 monthly pictures from 572 scenes. Gemini used 82 monthly
pictures from 711 scenes.

The detector missed almost all of both farms. It also flagged very little
outside them, so the failure is a miss and the false alarm rate stays low.

Dating consistency. The protocol counts a correct pixel as consistent when
its estimated month falls between January 2022 and December 2024. At Orion
II that is 96% of the 4.1 hectares found with the filter on (by year: 0.3 ha
in 2022, 2.1 in 2023, 1.6 in 2024, 0.2 in 2025) and 78% of the 8.5 hectares
found with it off. With under 1% of the farm found, this is too little
ground to be a dating result. Gemini has no correct pixels to date.

Protocol note. The Gemini outline as published has a ring that crosses
itself, and the even-odd repair the protocol names refuses it. The
protocol's test for an outline is its area on the grid against the official
area, and Gemini passes that without repair: 1,881.0 hectares on the grid
against 1,880.2 official (0.04% off). Orion II is 1,148.4 against 1,148.3.
The facility was therefore kept and the next largest was not substituted.

The outlines were checked by eye against the July 2025 pictures. They sit
on the visible panel arrays at both sites, so the miss is not a
misalignment.

One diagnostic was run afterwards to explain the result. It changes no
setting.

| Inside the outline | Orion II, Texas | Gemini, Nevada |
|---|---|---|
| Median shift: NDVI, NDBI, BSI, NBR | 0.09, 0.19, 0.12, 0.12 | 0.03, 0.09, 0.06, 0.07 |
| Pixels shifting more than 0.15 on NDBI | 62% | 0% |
| Pixels passing the full pixel test on any index | 2.4% | 0% |
| Median spread in the before period: NDVI, NDBI, BSI, NBR | 0.17, 0.15, 0.13, 0.19 | not needed |
| Median change in brightness | 20% darker | 5% darker |
| Pixels more than 20% darker | 52% | 0.4% |

At Orion II the land was fields and pasture. Most pixels moved by more than
the 0.15 minimum on at least one index, but the detector also requires the
shift to be three times the pixel's own spread in the before period, and
farmland swings through the seasons by about as much as the panels changed
it. Of the few pixels that passed, the cropland filter then removed about
three in five. At Gemini the panels went onto bare desert and no index
moved by 0.15 anywhere inside the outline.

What this shows. The baseline detector does not find solar farm
construction, on farmland or on desert. Together with Shahroud, it has now
missed construction at three sites. The rule that keeps false
alarms low on farmland (a shift must be three times a pixel's seasonal
swing) is the same rule that hides slow or moderate change there. At the
monitored sites, a flagged area is more likely to understate change than to
overstate it, and unflagged ground has not been shown to be unchanged. That
last sentence is an inference from the validation sites and is labelled as
one on the page.

No threshold was changed after these scores were seen. Two farms, one kind
of construction, one country: the result does not say how the detector does
on buildings going up on vegetated land, which is what most of the flagged
area at Alabuga looks like. A brightness measure or a seasonal model would
be a change to the detector and would need its own frozen protocol, fresh
blind sites (these two have now been seen) and a rescore of every site.

# Milestone 4: does a more complex method earn its cost?

The protocol is `docs/M4_COMPARISON_PROTOCOL.md`, frozen in commit a4d8f60
before anything was run. Every version's code, settings, weights and
threshold were committed in 5b0a472, before any imagery of the four test
farms was read. Raw numbers are in `out/m4/`. Earlier results above are
unchanged.

| Version | What it is | Weights | Training |
|---|---|---|---|
| V1 | The detector as it stood (`monitor/detect.py`) | none | none |
| V2 | Revised mathematical detector (`monitor/detect2.py`) | none | none |
| V3 | Prithvi-EO-2.0 tiny, fine-tuned (`monitor/prithvi.py`) | 6.4 million | about 10 minutes a track |

## Track S: solar farm construction, four unseen farms

Sites were picked by `truth/pick_comparison.py` from the database fields:
the second and third largest farms of 2024 on each side of 100 degrees
west. All four outlines passed the 1% area check.

**Headline, F1 over all pixels of the four farms together:**

| Version | Precision | Recall | F1 | False alarms | Found | Flagged outside | Missed |
|---|---|---|---|---|---|---|---|
| V1, cropland filter on | 0.525 | 0.060 | 0.108 | 0.91% | 250 ha | 226 ha | 3,894 ha |
| V1, cropland filter off | 0.330 | 0.163 | 0.218 | 5.53% | 676 ha | 1,371 ha | 3,468 ha |
| V2 | 0.512 | 0.244 | 0.330 | 3.88% | 1,011 ha | 962 ha | 3,134 ha |
| V3, Prithvi tiny | 0.791 | 0.873 | **0.830** | 3.85% | 3,616 ha | 954 ha | 528 ha |
| Cross check: Prithvi tiny trained on OSCD | 0.003 | 0.000 | 0.000 | 0.35% | 0 ha | 87 ha | 4,144 ha |

F1 per farm:

| Farm | Area | V1 on | V1 off | V2 | V3 |
|---|---|---|---|---|---|
| Orion III, Milam County, Texas | 1,104 ha | 0.001 | 0.253 | 0.068 | 0.884 |
| Mockingbird, Lamar County, Texas | 961 ha | 0.000 | 0.027 | 0.192 | 0.806 |
| Scarlet, Fresno County, California | 1,062 ha | 0.318 | 0.317 | 0.622 | 0.729 |
| Hecate Frye, Swisher County, Texas | 1,014 ha | 0.028 | 0.217 | 0.072 | 0.927 |

What this shows:

- Prithvi tiny finds 87% of the built area on farms it has never seen.
  The mathematical detectors find 6% to 24%.
- V2 beats V1 on the headline, and beats V1 as it runs at the monitored
  sites (filter on) at every farm. It is uneven: most of its gain comes
  from Scarlet, and V1 with the filter off beats it at two of the four
  farms. The revision fixed desert (Gemini went from 0 to 0.93 during
  design) far more than it fixed farmland.
- At Scarlet both V2 and V3 flag about 700 hectares outside the outline
  (false alarm rates of 25% and 22%). V3's are whole blocks next to the
  farm with the same tone as the panel arrays. Whether they are later
  phases not yet in the database or changed farmland has not been checked,
  so they are counted as false alarms. Another 519 hectares inside other
  facilities' outlines were left out of scoring there, as the protocol
  says.
- Orion III is in the same county as Orion II, which was used to design
  V2. The rule picked it. It is unseen ground, and it is the farm where V2
  does worst.
- A network trained on city change (the cross check) finds no solar farms
  at all.

Dating consistency, the share of correct pixels dated between January 2022
and December 2024: V2 0.69, 0.97, 0.83 and 0.78 at the four farms. V1 with
the filter off: 0.04, 0.09, 0.44 and 0.03. The database gives only the
year a farm began operating, so this is a consistency check and no more.
Prithvi compares two pictures and gives no date.

## Track B: building construction, OSCD test cities

F1 over all pixels of the 10 test cities together.

| Version | Precision | Recall | F1 | False alarms |
|---|---|---|---|---|
| V1, pair mode (Milestone 2, not rerun) | 0.058 | 0.063 | 0.060 | 5.61% |
| V2, pair mode | 0.058 | 0.064 | 0.061 | 5.61% |
| Small network (Milestone 2, not rerun) | 0.355 | 0.408 | 0.380 | 4.05% |
| V3, Prithvi tiny | 0.707 | 0.278 | **0.399** | 0.63% |
| Cross check: Prithvi tiny trained on solar farms | 0.252 | 0.473 | 0.329 | 7.64% |

V2's pair mode threshold was chosen on the 14 training cities (0.35, no
blob filter, F1 0.096 there). Prithvi tiny kept the weights of pass 19 with
threshold 0.8 (F1 0.51 on the two held-back cities).

What this shows: the revised measures add nothing when there are only two
pictures, because V2's gains come from the history. Prithvi tiny edges the
Milestone 2 network (0.399 against 0.380) with far fewer false alarms and
lower recall. It is still well short of the 0.579 the benchmark's authors
report. Solar and building results are separate tests and are not
averaged.

## Guard sites: fires and control

| Site | V1 | V2 | V3, Prithvi tiny (solar weights) |
|---|---|---|---|
| Eaton Fire, F1 | 0.821 | 0.800 | 0.002 |
| Palisades Fire, F1 | 0.807 | 0.763 | 0.012 |
| Yelabuga control, area flagged | 0.10% | 0.40% | 0.01% |

V2 needs no per-site switch: V1's 0.821 and 0.807 are with the cropland
filter turned off by hand at the fire sites. Prithvi trained on solar farms
does not see burn scars at all.

## Selection rule, applied as written

- **V2 meets the rule to replace V1.** Headline 0.330 against the better V1
  configuration's 0.218 (needed: at least 0.05 above). Eaton 0.800 (floor
  0.771), Palisades 0.763 (floor 0.757), control 0.40% (bar 1%). The
  Palisades margin is thin, and V2 flags four times as much of the control
  as V1.
- **Prithvi tiny wins Track S and fails the guard**, so under the rule it
  is a specialist for solar farms and is not used at the monitored sites.
- **Decision, 15 December 2026: V1 stays at the monitored sites for now.**
  V2 met the rule on the pooled number, but its gain depends on one farm
  (Scarlet 0.622; the other three 0.068, 0.192 and 0.072), while Prithvi
  was consistent (0.729 to 0.927). The rule allowed the switch and did not
  require it. The comparison is published as measured and the decision
  waits for the Prithvi 100M result.

## Cost

Measured on this project's cloud machine: four processor cores, no
graphics card. No money was spent and no Colab was set up.

| | V1 | V2 | V3, Prithvi tiny | Prithvi 100M |
|---|---|---|---|---|
| Weights | none | none | 6,390,459 | 88,984,251 |
| Download | none | none | 129 MB | 455 MB |
| Training, Track S | none | none | 634 s (20 passes, 393 chips) | see below |
| Training, Track B | none | none | 577 s (20 passes, 409 chips) | see below |
| One training step, 8 chips | | | 0.59 s | 5.74 s |
| Scoring one test farm | 5 to 14 s | 5 to 12 s | 0.6 to 1.7 s | |
| Pictures it needs per farm | 79 to 82 monthly | 79 to 82 monthly | 8 monthly | 8 monthly |
| Reading that imagery | 3 to 5 minutes a farm | same | about 40 s a farm | |
| Peak memory in the test run | 3.3 GB for the whole run | | | |

Prithvi tiny is the cheapest version to run once trained, because it needs
two summer pictures where the mathematical detectors need the whole
history. Its cost is the labelled data: 24 farms with official outlines.
There is no such set for missile plants or refineries.

## Design record for V2

V2 was designed on sites whose scores were already known: Orion II, Gemini,
the two fires, the control, and the monitored sites for the area flagged.
What was tried, in order:

1. Comparing like calendar months and adding candidate measures. Overall
   brightness was tried and dropped: at Gemini the desert outside the farm
   changed in brightness as much as the farm did. Log near-infrared
   separated panels from pasture at Orion II.
2. Smallest shift 0.05 or 0.08 for the indices, 0.15, 0.25 or none for log
   near-infrared, swing factor 3, 3.5, 4 or 5, with and without the old
   cropland filter, with and without subtracting the site-wide median
   shift. Subtracting the median was dropped because it cost 0.09 F1 at
   Palisades, where a large share of the site burned.
3. A filter that drops a pixel only if it turns green and gets as green as
   it used to, within 0.05, 0.10, 0.15 or 0.20.

Chosen: 0.05 and 0.25, factor 3.5, greenness within 0.05. A factor of 3
scored higher at Orion II (0.40 against 0.29) but flagged 0.73% of the
control against 0.40%, so the stricter one was kept. On the seen sites the
final V2 scores Orion II 0.287, Gemini 0.931 (`out/m4/v2_seen_sites.json`).
It would flag 788 hectares at Alabuga (V1: 437), 40.5 at Tuapse (V1: 6.3)
and 8.1 at Shahroud (V1: 0). None of those has ground truth.

## Protocol notes

- The Prithvi weights are not in the repository (26 MB each). Their
  SHA-256 fingerprints, kept pass and threshold were committed in
  `models/prithvi_tiny_*.json` before the test farms were read.
- The escalation rule's condition for Prithvi 100M was met on both tracks.
  Its results are in the next section.
- The limits in the protocol stand. Four farms and ten cities are small
  tests. A network trained on solar outlines learns solar farms. Neither
  track is a score for a monitored site.

## V4: Prithvi 100M

Run because the escalation rule's condition was met (V3 was well above the
mathematical detectors on both tracks). Same data, labels and recipe as V3,
on the same machine. Its weights' fingerprints, kept pass and threshold were
committed (ad2e620, 98393dc) before it was scored. The test farms had been
scored once already by V1 to V3, and nothing was adjusted in between. The
first run's files are kept in `out/m4/first_run/`, and the rerun reproduces
every earlier number exactly.

| | V3, Prithvi tiny | V4, Prithvi 100M |
|---|---|---|
| Weights | 6.4 million | 89.0 million |
| Training, Track S | 634 s | 5,558 s (93 minutes) |
| Training, Track B | 577 s | 5,593 s (93 minutes) |
| Validation F1, Track S (8 farms) | 0.892 | 0.907 |
| Validation F1, Track B (2 cities) | 0.510 | 0.550 |
| **Track S headline, four unseen farms** | 0.830 | **0.906** |
| Orion III, Mockingbird, Scarlet, Hecate Frye | 0.884, 0.806, 0.729, 0.927 | 0.920, 0.934, 0.832, 0.953 |
| Track S precision and recall | 0.791 and 0.873 | 0.869 and 0.947 |
| Track S false alarms | 3.85% | 2.39% |
| **Track B headline, 10 test cities** | 0.399 | **0.470** |
| Track B precision and recall | 0.707 and 0.278 | 0.684 and 0.358 |
| Eaton Fire, solar weights | 0.002 | 0.148 |
| Palisades Fire, solar weights | 0.012 | 0.273 |
| Control flagged, solar weights | 0.01% | 0.00% |
| Cross check: solar weights on the cities | 0.329 | 0.086 |
| Cross check: city weights on the farms | 0.000 | 0.022 |
| Scoring one test farm | 0.6 to 2.2 s | 5.7 to 18.7 s |
| Fine-tuned weights file | 26 MB | 357 MB |

What this shows:

- Fourteen times the weights and nine times the training time bought 0.076
  F1 on solar farms and 0.071 on city building change. It is better at
  every one of the four farms, and it halves the flags outside the outline
  at Scarlet (382 hectares against 672).
- It is still a specialist. Trained on solar farms it scores 0.148 and
  0.273 at the fires, far below the mathematical detectors, so it fails the
  guard as V3 did. The larger model is also more narrowly tuned: its solar
  weights score 0.086 on the cities, where the small model's scored 0.329.
- Track B remains short of the 0.579 the benchmark's authors report.

Escalation: V4 beats V3 by more than 0.05 on both tracks, which is the
written condition for V5 (Prithvi 300M). That run needs a graphics card.
John approved it on 15 December 2026 on the condition that the rule was
met. No money has been spent so far.

## V5: Prithvi 300M, how it was prepared

The 300M model has 307.5 million weights. On this project's four processors
one training step of eight chips takes 20 seconds (5.7 for the 100M model)
and peaks at 11.2 GB of memory, so a track would take more than five hours.
The protocol sends this size to a graphics card. John runs it from the
command line with `docs/V5_RUN.md` (a Colab notebook that does the same is
in `notebooks/`).

Changes made to the code after V4 was scored, so that it can run there:

- `train_prithvi.py` and `monitor/prithvi.py` move the model and each batch
  to a graphics card when the machine has one. On processors nothing
  changes.
- `train_prithvi.py` takes its training pictures from a source that can be
  swapped. `colab_bundle.py` packs the finished pictures (the arrays V3 and
  V4 were trained and scored on, at full precision, each with a SHA-256
  fingerprint) and the few code files into two zips, because the repository
  is private and the pictures are not in git. `colab_v5.py` trains and
  scores from them and refuses an array whose fingerprint differs.
- The same code uses the graphics chip in an Apple computer when there is
  no NVIDIA card. This path was added without a machine to try it on, so
  the run sheet starts with the small model as a check.
- TF32 is switched off in `train_prithvi.py`. Newer NVIDIA cards use it by
  default in convolutions, which shortens the arithmetic. With it off every
  machine works in plain 32-bit numbers, as the processors did for V3 and
  V4. On processors and on older cards the line does nothing. The results
  file records the setting.
- The model download is written in pieces under a temporary name and waits
  when Hugging Face turns a request away.

Check that these changes alter nothing: `colab_v5.py` was run from the
unpacked bundle with the tiny model on this machine. Both training logs match
V3's pass for pass, both weights files have the same SHA-256 as V3's, and
every Track S, Track B, cross check and guard score equals the V3 figure
above. The recipe, the labels and the thresholds' procedure are untouched.

What a graphics card changes: its arithmetic differs in the last digits
from a processor's, so a V5 run cannot be reproduced bit for bit the way
the processor runs can. The results file records the card, the library
version, the seconds, the peak memory and the weights' fingerprints.

## V5: Prithvi 300M, the result

Run once on 15 December 2026 on a rented NVIDIA L4 graphics card in Google
Colab, by a coding agent on John's computer following `docs/V5_RUN.md`,
with the code at commit b048c66 and the bundled pictures. TF32 was off.
Peak card memory was 10.3 GB. The run used 2.05 compute units of an
existing subscription and no new money. The files that came back are in
`out/m4/v5/`. The weights (1.2 GB each) stay on John's computer, with
their fingerprints in the results file.

| | V3, tiny | V4, 100M | V5, 300M |
|---|---|---|---|
| Weights | 6.4 million | 89.0 million | 307.5 million |
| Machine | 4 processors | 4 processors | NVIDIA L4 |
| Training, Track S and Track B | 634 s, 577 s | 5,558 s, 5,593 s | 957 s, 920 s |
| Kept pass and validation F1, Track S | 20, 0.892 | 20, 0.907 | 18, 0.857 |
| Kept pass and validation F1, Track B | 19, 0.510 | 17, 0.550 | 13, 0.499 |
| **Track S headline, four unseen farms** | 0.830 | 0.906 | **0.848** |
| Orion III, Mockingbird, Scarlet, Hecate Frye | 0.884, 0.806, 0.729, 0.927 | 0.920, 0.934, 0.832, 0.953 | 0.875, 0.864, 0.796, 0.870 |
| Track S precision and recall | 0.791 and 0.873 | 0.869 and 0.947 | 0.825 and 0.873 |
| **Track B headline, 10 test cities** | 0.399 | 0.470 | **0.330** |
| Track B precision and recall | 0.707 and 0.278 | 0.684 and 0.358 | 0.642 and 0.222 |
| Eaton Fire, solar weights | 0.002 | 0.148 | 0.002 |
| Palisades Fire, solar weights | 0.012 | 0.273 | 0.002 |
| Control flagged, solar weights | 0.01% | 0.00% | 0.32% |
| Cross check: solar weights on the cities | 0.329 | 0.086 | 0.045 |
| Cross check: city weights on the farms | 0.000 | 0.022 | 0.069 |

By the written rule V5 is a specialist like the others: it fails the fire
guard. It scored below V4 on both tracks. Its validation F1 fell to 0.339
at pass 9 on Track S and recovered, so its training was less steady than
the smaller sizes'.

## How much one training run varies

Before the 300M run, the run sheet had the tiny model trained on the same
card as a check of the path. Same code, same pictures, same starting seed
as V3. The files are in `out/m4/v5_tiny_on_card/`.

| Tiny model | On 4 processors (V3) | On the L4 card |
|---|---|---|
| Track S, four unseen farms | 0.830 | 0.901 |
| Track B, 10 test cities | 0.399 | 0.259 |
| Kept pass, Track S and Track B | 20 and 19 | 20 and 6 |
| Eaton Fire, Palisades Fire | 0.002, 0.012 | 0.000, 0.000 |

The agent's checks, kept in that folder, locate the difference in
training. One forward pass differs by 3e-08 between the two machines. The
first pass's training loss differs by 8e-05. The same saved weights give
the same flag for every one of 18.8 million pixels on either machine.
Small differences in arithmetic order grow over 20 passes into a different
set of weights. On Track B the choice of pass also rests on 21 validation
chips: pass 6 was kept over pass 19 by 0.004 of validation F1.

What this means for the comparison:

- One training run moves the headline by about 0.07 on Track S and 0.14 on
  Track B with nothing changed but the machine. The gaps between sizes
  (0.076 and 0.071 from V3 to V4, and V5 below V4) are no larger than
  that. The escalation rule's bar of 0.05 was met as written, but with one
  run per size it could not tell a better model from a luckier run. No
  size is shown to be better than another, and V5's lower score is not
  shown to be caused by its size.
- What holds in all four Prithvi runs: 0.83 to 0.91 on the unseen solar
  farms against 0.218 and 0.330 for the two detectors, and almost nothing
  found at either fire.
- On Track B the four Prithvi runs span 0.259 to 0.470 around the
  Milestone 2 network's 0.380. Prithvi is not shown to beat it.
- The protocol should have fixed several seeds per version. It did not,
  and no further training is planned for now.

Checked here after the files came back: the code on John's computer had
the same SHA-256 as the repository's, and rescoring the returned flag maps
against the truth arrays in the bundle reproduces every Track S, Track B
and guard figure in both results files.

