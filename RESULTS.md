# Results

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
- Recall cannot reach 1.0 against this outline. A fire perimeter is the
  outer edge of the fire and contains unburned patches and surviving
  buildings.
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
