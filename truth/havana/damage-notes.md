# Havana imagery review | 29 December 2026

Five Base Granma footprints show visible structural damage in the 28 December overhead imagery. Two roofs collapsed and three show partial roof damage. The five features occupy four OpenStreetMap ways because two distinct bays share one parent. No building in Caribbean Drydock could be labelled with confidence. Neither yard has complete clear coverage.

## What the labels measure

[Frozen M5](../../docs/M5_HAVANA_PROTOCOL.md) calls for the prestrike outline of each visibly damaged building. Where one mapped outline combines distinct roofs, the feature covers only the affected bay or hall. Areas measure those footprints, not the area destroyed. A new opening or a break in the roof with debris qualifies even when most of the roof survives. A tonal change alone does not. Ground reports, facade damage and shrapnel marks seen only from the ground played no role.

The frozen grader scores clear land in both yards. It has no mask for gaps in this review. A flag on an unlabelled building can count as a false positive even where the overhead imagery cannot establish its condition. Conversely, every scored pixel inside an outlined building counts as positive, including surviving roof. HAV-05 alone contributes about 74% of the outlined area before masking. Report the pixel scores with these limits and show each building by ID and `damage_class`. The grader reports IDs and uses the same 25% threshold for both classes.

## Coverage

Approximate share of each frozen zone inside each published 28 December image rectangle **before cloud and haze**. These are separate frame estimates. There is no measured clear fraction or complete inventory of intact buildings.

| Published view | Base Granma | Caribbean Drydock |
| --- | --- | --- |
| [Airbus Pléiades Neo via Reuters and Arab News](https://www.arabnews.com/world/at-least-two-buildings-destroyed-at-us-hit-havana-port-satellite-analysis-3018174), 1600 × 963 | About 97% in frame. The westernmost waterfront and pier are cut off. Cloud hides much of the southern waterfront and parts of the eastern workshops. | About 72% in frame. The east edge and part of the southeast apron are cut off. Cloud crosses the north, west and parts of the waterfront. |
| [Planet Labs PBC via The Indian Express](https://indianexpress.com/article/world/us-cuba-tensions-trump-strike-before-and-after-satellite-images-what-attack-did-to-havanas-naval-shipyard-11024901/), 800 × 800 | About 91% in frame. The western waterfront and southern pier ends are cut off. Haze obscures some northern roofs. Both collapse sites are visible. | About 35% in frame. The western strip and first dock are partly visible. Most of the east is outside the frame. Cloud covers the north. |

The [Airbus pairs via Reuters and Infobae](https://www.infobae.com/america/america-latina/2026/12/29/la-habana-antes-y-despues-asi-quedo-el-astillero-naval-cubano-tras-la-operacion-militar-estadounidense/) show roof detail on 7 and 28 December. The clear overview predates the strike. The poststrike closeups do not fill the gaps in the adjoining yard.

## Footprint decisions

| ID | Class | Prestrike geometry | Overhead evidence |
| --- | --- | --- | --- |
| HAV-01 | collapse | [427319629 v1](https://www.openstreetmap.org/way/427319629/history), 534.7 m² | Planet shows rubble replacing the long roof immediately west of the small red roof, south of the green roof. |
| HAV-02 | collapse | West bay of [1134166154 v1](https://www.openstreetmap.org/way/1134166154/history), 490.4 m² | Airbus shows debris along the former roof between the side edges. Planet confirms the loss of the roof. |
| HAV-03 | roof_damage | Middle bay of 1134166154 v1, 488.3 m² | Airbus shows a new break with bright fragments along the western side of the middle roof near midlength. Debris extends along that edge. The rest of the roof remains discernible. Planet cannot resolve the break. |
| HAV-04 | roof_damage | Northern crossbar of [1134166150 v1](https://www.openstreetmap.org/way/1134166150/history), 1,087.1 m² | Airbus shows an elongated opening with a bright irregular edge near the west end of the previously continuous roof. Planet is hazy here. The wing running south has a separate roof. |
| HAV-05 | roof_damage | Full hall, [55214700 v2](https://www.openstreetmap.org/way/55214700/history), 7,441.9 m² | At the northwest corner, the Airbus pair shows loss of a strip of pale panels with narrow dividers visible in the opening. Planet shows the same change. The isolated dark rectangle farther south and shadows by rooftop fixtures would not suffice on their own. |

**Excluded after review.** Immediately west of HAV-01, [1134166175 v1](https://www.openstreetmap.org/way/1134166175/history) has a light patch along the east side in Planet. A long roof strip remains visible. Neither an opening nor debris on the roof can be distinguished from surface variation or shadow. Cloud blocks the Airbus check. The east bay of 1134166154 shows no comparable break. Unlabelled areas remain unassessed for damage.

## Reproduction and independence

OpenAI Codex reviewed only overhead Airbus and Planet imagery for the damage decisions. The original review at repository revision 78b8aa6 used a collapse-only criterion. This revision rechecked all four exclusions against the frozen visible damage rule. The protocol text included aggregate results of the first test. Neither review used detector output directories, spatial predictions, masks or detector figures. No grading was run.

The [Planet Labs PBC release](https://pal.planet.com/portals/eoaa36em/GeneralU.S.StrikesonCuba#5c8c5771-d1a3-4628-8518-c13774630559) identifies the 24 August and 28 December scenes as 20260824_203408_ssc6 and 20261228_161649_300a. The August reference GeoTIFF has a 0.5 m grid in WGS 84 / UTM zone 17N. Poststrike comparisons used published images.

Frame estimates use the area of each transformed zone clipped to the published rectangle. The Planet similarity fit used 49 inliers. The earlier Airbus similarity fit clustered matches at one dock and missed western landmarks. An affine fit with 52 inliers across the view allows different horizontal and vertical scales. It puts the two yards at about 97% and 72% in frame, replacing the earlier near-total and 77% estimates. Registration and rounding limit precision at the crop edges.

To reproduce the frame estimates, multiply the August reference pixel column, row and a constant 1 by the following rows to obtain the published column and row. Pixel coordinates start at the upper left of the reference at easting 363017.5 m and northing 2560423.5 m.

| View | Column coefficients | Row coefficients |
| --- | --- | --- |
| Airbus | 0.821909, −0.001723, 251.654827 | −0.006799, 0.758000, −53.823923 |
| Planet | 0.618585, 0.002285, 4.824260 | −0.002285, 0.618585, 10.517385 |

Building geometry comes from the Cuba OpenStreetMap extract dated 27 December 2026 at 21:21:36 UTC. The two bays of 1134166154 each span about one quarter of the 45.9 m group width in the prestrike Airbus image. HAV-02 follows the west wall and extends 11.5 m east along the end lines. HAV-03 follows the east edge of the middle roof at the mapped recess, projected to the north wall, and extends 11.5 m west along both ends. The intervening gap of about 6.4 m is excluded. HAV-04 extends the inside corner of the L to the west wall at right angles. These internal boundaries are estimates. Roof edges can shift by several metres between views.

GeoJSON coordinates are longitude, latitude in WGS 84. Areas and distances use EPSG 32617. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0.
