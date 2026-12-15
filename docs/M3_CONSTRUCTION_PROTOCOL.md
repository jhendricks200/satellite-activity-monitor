# Construction validation protocol

Frozen on 15 December 2026 (UTC), before the ground truth database was
downloaded in full, before any site was chosen and before any imagery of a
candidate site was read. The commit that adds this file is the record of
that. Anything changed after a score has been seen is listed in `RESULTS.md`
with the score that prompted it. Results are published as measured,
whichever way they fall.

## Why

Construction is what the monitor is for, and its accuracy on construction
has no number. The wildfire scores do not carry over. This test puts a
number on one kind of civilian construction that has independent,
official ground truth.

## Ground truth

The United States Large-Scale Solar Photovoltaic Database (USPVDB), from
the U.S. Geological Survey and Lawrence Berkeley National Laboratory,
downloaded from `energy.usgs.gov/uspvdb`. Each facility has outlines of its
panel arrays, digitised by the publishers from aerial imagery, the outline
area (`p_area`), and the year it began operating (`p_year`).

A large solar farm is ground that was cleared and covered with structures.
It is one kind of construction. It is not a building, and the score will
not be presented as a score for buildings.

## Which sites

Chosen by rule from the database fields alone, so that no site is picked
because its pictures look good.

- Candidates: `p_year` 2024, `p_type` greenfield, `p_sys_type` ground,
  `p_agrivolt` non-agrivoltaic. If fewer than 50 records have `p_year` 2024,
  2023 is used instead and that is recorded.
- A facility is all records that share one `eia_id`. Its area is the sum of
  their `p_area`.
- Site A, farmland and humid country: the facility with the largest area
  whose centre is east of 100 degrees west.
- Site B, the arid West: the facility with the largest area whose centre is
  at or west of 100 degrees west.
- Both are run and both are reported. Site B is expected to be hard: the
  detector already missed construction on bare desert at Shahroud.
- An outline is checked with shapely and against its `p_area`. An invalid
  outline is repaired with the even-odd rule in `truth/repair_perimeter.py`.
  If the area on the grid is still more than 1% off, the facility is
  replaced by the next largest in its group and the replacement is recorded.

## Settings

Fixed here, before any run.

- Bounding box: the facility's outline bounds plus 1 km on every side.
- Imagery: 1 January 2019 to 31 October 2025.
- Before state: January 2019 to December 2020. After state: the latest six
  monthly pictures.
- Months used: November to March are skipped if the site's centre is north
  of 40 degrees north, as at Alabuga. Otherwise every month is used.
- Headline configuration: the detector exactly as it runs at Alabuga, with
  the cropland filter on.
- Secondary configuration, reported beside the headline and labelled as
  secondary: the cropland filter off, as at the fire sites. Grass grows
  between panel rows, so the filter may remove real change. Reporting both
  was decided here, before either was run.
- Every other setting is the default in `monitor/detect.py`.

## Scoring

- Truth: pixels inside the facility's outlines.
- Left out of scoring: pixels inside the outline of any other facility in
  the database that falls in the bounding box, because change there is real
  and is not this facility's.
- Reported: precision, recall, F1, false positive rate, and hectares hit,
  missed and falsely flagged.
- Reading the numbers: recall is the share of the panel area the detector
  flagged. Precision counts every flagged pixel outside the outlines as
  false, including real change such as access roads, substations and work
  yards, so it is a floor.
- Dating: the database gives the year a facility began operating, not when
  work started. For correctly flagged pixels, the share whose estimated
  month falls between January two years before `p_year` and December of
  `p_year` is reported, with a table of hectares by estimated year. This is
  a consistency check and is not a date score.
- There is no pass bar. The scores are reported as measured, on the website
  scorecard and in `RESULTS.md`.
