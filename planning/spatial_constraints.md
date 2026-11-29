# Spatial constraints in TSA 23: what the documents say, and what I got wrong

Status: **the 40 ha / 3-year parameterisation used earlier in this file was wrong and is
retracted.** The documented rules are re-measured below.
Date: 2026-11-29.

## Correction

Two parameters in the earlier work were invented rather than sourced, and both were wrong:

| what I ran | what the documents say | source |
| --- | --- | --- |
| green-up = 3 years between adjacent cuts | green-up is a **3 m height** condition, estimated at **~17 years** (14-20 by landscape unit), enforced as an **area cap of 35% of the multiple-use zone** below green-up | 2001 TSA 23 Analysis Report p.21 and s.5.3 |
| maximum opening 40 ha | **60 ha** for the 100 Mile House Forest District | FPPR s.64(1)(b), Column 2 |

The 3-year interval was wrong in kind, not just in magnitude: BC does not require three years
between adjacent cuts, it requires the *regenerating stand to reach 3 metres* before the
adjacent area is harvested, and the TSR approximated the timber-supply effect of that with an
area cap. A per-pair interval is a different, much stricter constraint.

Everything in this file that reports a "$30.3M compliant schedule", a hazard conflict, or an
infeasible opening rule was measured under the invented parameters. Those numbers are
superseded and must not be quoted.

## The documented rules

**Green-up.** 2001 TSA 23 Analysis Report, p.21:

> Cutblock adjacency and green-up — in the 100 Mile House TSA, approval of harvesting
> activities is contingent on previously harvested stands reaching a desired condition, or
> green-up (three metres in height for multiple use areas), before adjacent stands may be
> harvested. ... These guidelines were modelled by limiting the area within the multiple use
> zones that does not meet green-up conditions to a maximum of 35%.

Same report, s.5.3:

> no more than 35% of the timber harvesting land base within each landscape unit (LU) could be
> less than 3 metres in height ... in the Bridge Creek LU, stands are greened-up on average by
> age 14 years, whereas in the Hendrix Lake LU stands are not greened-up until age 20 years ...
> achieving a green-up height of 3 metres requires approximately 17 years on average (varies
> from 14 to 20 years depending on the LU) in the 100 Mile House TSA.

The multiple-use zone is 56% of the timber harvesting land base (same section). Scenic areas
carry a stricter 10% cap on young stands below green-up (p.21).

**The MPB exemption.** 2006 AAC Rationale:

> For the general IRM zone, a 3-metre green-up was modelled except for MPB impacted stands
> projected to be 50 percent or greater dead by volume where the green-up constraint was not in
> effect.

That matters for this TSA: the 2013 rationale reports that 90% of the harvest volume came from
stands with 70% or more pine, and the 2006 determination turned green-up off for stands at
least 50% dead by volume. For most of the salvage-era harvest, the constraint was not in effect.

**Opening size.** FPPR s.64(1):

> (a) 40 hectares, for the areas described in the Forest Regions and Districts Regulation that
> are listed in Column 1, and (b) 60 hectares, for the areas described in ... Column 2

The Column 2 list includes "Southern Interior Forest Region — 100 Mile House Forest District".
The 100 Mile House Sustainable Resource Management Plan also contemplates blocks larger than
the 60 ha default in places, so 60 ha is a default, not an absolute.

## What this changes: green-up does not bind

Measured on the converged least-cost plan (`runtime/ws4/cost_harvest2/chunk-12`, harvest
10,098,099 m3, HFI 21.2499e9, hazard 996,232) with `scripts/greenup_area_check.py`, which
computes the area below the green-up age by year from the block ages and the schedule:

| green-up age | peak share of THLB below green-up | as a share of the multiple-use zone (56% of THLB) | 35% cap |
| ---: | ---: | ---: | :---: |
| 14 yr (Bridge Creek) | 8.80% | 15.7% | within |
| 17 yr (average) | 12.02% | 21.5% | within |
| 20 yr (Hendrix Lake) | 14.17% | 25.3% | within |

The unharvested landscape already sits at 11.63% of THLB below green-up age 17 at year 0
(8.52% at age 14, 13.89% at age 20), so harvesting at AAC adds **+0.39 points** to the
at-risk share at age 17, and +0.28 points at both age 14 and age 20. **Under the documented rule, the least-cost plan is compliant with roughly
13 points of headroom, and green-up is not the binding constraint on fuel mitigation.**

So the earlier conclusion — that spatial rules make mitigation expensive or infeasible — is an
artefact of the 3-year interval I invented. It does not survive.

## What still binds: opening size, and only through block granularity

At the documented 60 ha cap, on the same schedule:

```
openings over 60.0 ha: 62 | excess 1,712.9 ha
```

and 54 of the 12,424 scheduled blocks are individually larger than 60 ha (4,708 ha). No
schedule can cut a 190 ha block as a single opening under a 60 ha cap, so the residual is a
statement about the model's spatial unit, not about the harvest plan: either those WS4 blocks
are aggregates of several cutblocks, or they must be split before the rule can be applied.
At the wrong 40 ha cap the same measure is 188 openings and 3,960 ha of excess.

Unlike green-up, this one is not resolved by better parameters; it needs sub-block geometry.

## Limitations of the corrected check

- **No zone mapping.** CCLUP zoning (multiple-use, scenic, outside) is not in the dataset, so
  the share is computed on the whole timber harvesting land base and then expressed against the
  multiple-use zone using the TSR's 56% figure. A landscape-unit-level check, which is how the
  TSR applied it, is not possible without the LU and zone overlays.
- **No mortality attribute.** The MPB exemption cannot be applied, so no stand is exempted,
  which makes the check conservative — the true at-risk share is lower.
- **Age is the model's age.** Green-up age is a height proxy; the model has no height, only
  age, so 14/17/20 years stand in for 3 m.


## Landscape attributes: LU, CCLUP zone, scenic, MDW, pine composition

**What "block" means here, because it was ambiguous in an earlier draft of this file.** A block
is the *model's* spatial unit: one polygon in the Patchworks fragments shapefile, one row per
`BLOCK`, 102,128 of them for 988,816 ha. It is not a forest inventory polygon and it is not a
legal cutblock. The compiled WS4 dataset splits each block into two track rows
(`blocks.parquet`: 168,405 rows for 102,128 blocks), so "block" in the simulator and "block" in
the shapefile are the same object; the fragments table is the finer split.

A VRI polygon is the *inventory's* unit, with its own identifiers (`FEATURE_ID`,
`POLYGON_ID`) and its own boundaries. The two coverage sets do not align, so a block can
straddle several VRI polygons, and 35.8% of blocks (27.7% of the area) have no VRI polygon over
them at all — measured by area intersection, not by centroid, and unchanged by the choice
(34.2% by centroid). Those blocks get no mortality value and are treated as not exempt, which
makes the cap check stricter rather than looser.

Because blocks straddle inventory polygons, the VRI attributes are joined by **area-weighted
intersection**: each block's pine share and dead share is the overlap-area-weighted mean over
the VRI polygons it covers, not the value at its centroid. Centroid lookup had been used in the
previous commit and is wrong for exactly this reason.


`scripts/build_landscape_attributes.py` joins the authoritative layers to every block:
`WHSE_LAND_USE_PLANNING.RMP_LANDSCAPE_UNIT_SVW` for landscape units, the non-legal planning
layer's "CCLUP Zones and Subunits - updated 2003" objective for zone and subunit, the legal
plan's "Scenic Areas" objective, `WHSE_WILDLIFE_MANAGEMENT.WCP_UNGULATE_WINTER_RANGE_SP` for
mule deer winter range, and the local VRI species composition for pine share.

```
blocks 102,128 | 988,816 ha
landscape units 35 | unmatched 0
cclup zones 21 | subzones 15
scenic 12.7% of blocks | mule deer WR 10.9%
multiple-use (no scenic, no MDW) 79.4% of blocks, 73.3% of area
pine share mean 0.272 | >=70% pine 19,539 blocks
```

**The multiple-use zone is defined the way the 2001 analysis defines it** (Table A-2): "areas
in the timber harvesting land base not in any other zone", with the CCLUP resource management
zones recorded as "for reporting purposes only", so they do not exclude land. Reconstructed
from scenic and mule-deer layers it is **73.3% of the area against the TSR's 56.4%**. The gap
is not explained away: community watersheds, selection-harvesting and pulpwood-agreement zones
are not in the layers fetched, and the scenic and MDW boundaries have changed since 2001. The
reconstruction is therefore a *superset* of the TSR's multiple-use zone, which makes the cap
check below conservative.

**Mortality is measured, not proxied.** The VRI R layer carried by
`WHSE_FOREST_VEGETATION.VEG_COMP_LYR_R1_POLY` publishes dead volume per hectare alongside live
volume, so the attribute the 2006 exemption actually names — "50 percent or greater dead by
volume" — can be computed directly:

```
dead_share = DEAD_STAND_VOLUME_175 / (DEAD_STAND_VOLUME_175 + LIVE_STAND_VOLUME_175)
```

147,908 VRI polygons were pulled for the TSA envelope with only the fields needed and joined by
area-weighted intersection. Result: mean dead share 0.083, **3,161 blocks at or above 50%
dead**, on a 64.2% block match (68.0% of the area). The remaining blocks carry no mortality
value and are treated as not exempt.

This replaces the pine-share proxy used in the previous commit, and the proxy was badly wrong:
of 19,286 blocks with ≥70% pine, only **506** are actually ≥50% dead by volume; the rest were
exempted on pine alone, and a smaller set is dead without being pine-leading.

## The cap check, per landscape unit

`scripts/greenup_area_check.py --attributes ... --zone-column multiple_use --group-column
landscape_unit` computes, for each LU and year, the share of the zone below green-up age 17 and
compares it with the 35% cap.

| exemption basis | groups over cap | worst |
| --- | ---: | --- |
| none | **1 of 35** | Lower Bonaparte, 53.6% in year 7 |
| pine share ≥ 70% (the proxy I used first) | 0 of 35 | Chimney, 33.7% |
| **dead by volume ≥ 50% (measured)** | **1 of 35** | Lower Bonaparte, 53.6% in year 7 |
| scenic areas at a flat 10% cap | 19 of 30 | Moffat, 46.4% at year 0 |

The middle row is the trap this correction exposes: exempting on pine share turns a breach into
apparent compliance. With mortality measured, the least-cost plan exceeds the 35% cap in one
landscape unit, and Lower Bonaparte is small — a 1,531 ha zone, so the excess is a handful of
blocks that a scheduler could move rather than a structural conflict.

So under the documented rule the least-cost plan breaches the cap in exactly one landscape
unit, and removing the MPB-exempt stands takes even that away. Several LUs sit at 20-30% before
any harvest at all — Loon 30.0%, Deadman 27.1%, Bonaparte Lake 26.3% at year 0 — so the cap is
close to binding on the existing age structure, not only on the plan.

The scenic row is **not** a valid finding and is reported only to show why: the 10% figure is
the 2001 report's simplification, while the VQO thresholds in the 2012 data package vary by
class (R 2.5, PR 7.5, M 20), and the baseline already exceeds a flat 10% almost everywhere.
Testing scenic areas properly needs the VQO class per polygon, which is a separate join.

## What survives from the earlier work

The tooling is sound and is kept, because the constraints themselves are real even where my
parameters were not: `scripts/spatial_check.py` (independent verifier, cross-checked against
`ws4.patch.constraints.spatial_penalty`), `scripts/spatial_witness.py` and
`scripts/spatial_repair_schedule.py` (constructive feasibility), and the measured fact that the
optimiser's spatial evaluator runs **1,854 iterations per 4 minutes against 120,000 without
spatial rules** — a 65x slowdown that is a property of the tool, not of the parameter values.

## Next

- Obtain the CCLUP zone and landscape-unit overlays to check the 35% cap where the TSR checked
  it, and a mortality attribute to apply the MPB exemption.
- Treat opening size as a geometry problem on sub-block units, not as a block-level cap.
- Do not carry any 40 ha / 3-year result forward.
