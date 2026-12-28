# Havana follow-up test protocol

Frozen by the commit that adds this file, pushed to GitHub before any
Sentinel-2 scene of the yard sensed on or after 30 December 2026 is listed.
The same commit adds `havana_followup.py`. Neither is edited afterwards.

This is a second test, prompted by the result of the first
(`docs/M5_HAVANA_PROTOCOL.md`, outputs in `out/havana/`). It does not replace
that result. Both are published, whatever this one shows.

## Why there is a second test

The first test ran on the scene of 28 December 2026. The yard was 0% masked,
so it passed the gate, but only 33% to 47% of control land was clear in the
pictures compared. The rules need 50%, so no signal was declared in any
configuration. With the floor on, the control was also flagged more than the
yard:

| Configuration, floor on | Yard | Control |
|---|---|---|
| Pair A, 23 December before | 41.70% | 47.00% |
| Pair B, 8 December before | 20.82% | 42.82% |
| History | 13.38% | 15.32% |

The gate looked at cloud over the yard and not over the control. That was a
gap in the design.

## What was known when this was written

Everything listed in the first protocol, plus the 28 December scene and all of
its results. The person writing the rule has therefore seen a post-strike
picture of this yard. The changes are the control-zone gate and which results
are headlines. Both follow from cloud over the control and not from what was
flagged inside the yard.

## The new gate

A scene is used as the after picture only if **both** hold, counting the same
SCL classes as before (0, 1, 3, 7, 8, 9, 10, 11):

| Zone | Largest masked share | Status |
|---|---|---|
| Target polygon | 10% | Unchanged from the first test |
| Control zone, land and water | 15% | New |

Of 50 scenes from 1 June to 23 December 2026, 28 meet the first limit and 23
meet both. The 28 December scene had 45.16% of the control masked and would
have failed.

The first scene from 30 December 2026 that meets both is used. On the repeat
pattern, passes are expected on 30 December and 2, 7 and 9 January. If none
sensed by 11 January 2027 meets both, the test ends with no result and that is
published. Nobody may waive a failure or reject a pass by looking at the
picture. Every scene checked is logged.

## How the gate affects each test

The gate looks at the after scene only. The first test's separate rule still
applies to each configuration: if less than 50% of control land is clear in
**every** picture that configuration compares, no signal is declared either
way. The before pictures differ:

| Test | Control masked in its before picture | Control land clear, best case | Worst case after passing the gate | Can it be reported? |
|---|---|---|---|---|
| Pair A, 23 December | 43.72% | 57.4% | 31.6% | Only if the after scene is nearly clear where 23 December was clear |
| Pair B, 8 December | 0.00% | 100% | 74.2% | Always |
| History | None. The baseline is a median of 23 months | 100% | 74.2% | Always |

The worst case puts every masked control pixel on land that was clear in the
before picture.

- **Headline results:** pair B and history, each with the floor on.
- **Pair A is still run and reported**, with the same settings, for continuity
  with the first test. It is not a headline here, because its own before
  picture is too cloudy for the control to be dependable. If it falls below
  50% it is reported as "not reportable". If it does not, its result is given
  as secondary. It cannot overturn or support a headline.
- The gate is not loosened to rescue pair A, and 23 December is not swapped
  for another scene.

This choice was made before any scene from 30 December onward was available.

## What stays the same

`havana_followup.py` picks the scene and hands it to the frozen
`havana_test.py`. The detectors, the 0.15 threshold, the 0.3 hectare floor on
and off, the secondary rows, the zones, the water mask, the historical
baseline, both before pictures, the quiet-day numbers, both signal conditions,
the 50% clear-control rule and the scoring are the first protocol's,
unchanged. Nothing in `out/havana/` is written to. This test writes only to
`out/havana_followup/`.

## Keeping the grading blind

- Damage outlines are drawn from independent post-strike sub-metre imagery and
  committed as `truth/havana/damage.geojson` before `grade` is run on either
  test. One set of outlines grades both.
- Whoever draws them, person or AI tool, is given the sub-metre imagery and
  `truth/havana/zones.geojson` only. Until that commit they are not shown
  `out/havana/`, `out/havana_followup/`, any picture or figure made from
  them, or a description of where pixels were flagged.
- They also make no comparison graphics from the detector's output before that
  commit.
- The outputs are public in this repository, so this rests on the instructions
  given and not on access control. Each outline records its image source and
  who drew it. If the person or tool had already seen a mask, the write-up
  says so.

## What this cannot show

The limits in the first protocol apply, and three more:

- **It is a second try.** Two chances to find a signal are more likely to
  produce one by luck than one chance. The write-up reports both tests
  together and says which came first.
- **The yard may have changed since the strike.** Clearing rubble, moved
  ships and repairs also count as change. The write-up gives the number of
  days between the strike and the scene.
- **Thin cloud can still get through.** The scene classification misses some
  of it, as it did on 23 and 28 December. The new gate makes this less likely
  and does not rule it out.

## How to run it

    python havana_followup.py run

It stops without a result until a scene passes, and refuses to run twice.
When building outlines from independent sub-metre imagery are committed:

    python havana_followup.py grade truth/havana/damage.geojson

Everything in `out/havana_followup/` is committed as written, before any
write-up. The files are those of the first test plus
`followup_gate_log.json`, which holds every scene checked against both rules.
Nothing is published on johnh.ai until the sub-metre imagery is public.
