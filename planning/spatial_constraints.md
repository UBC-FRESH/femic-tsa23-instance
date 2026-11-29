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

**What "block" means here.** A block is the model's spatial unit: one polygon in the
Patchworks fragments shapefile, one row per `BLOCK`, 102,128 of them for 988,816 ha. It is not
a legal cutblock. The compiled WS4 dataset splits each block into two track rows
(`blocks.parquet`: 168,405 rows for 102,128 blocks), so the simulator's block and the
shapefile's block are the same object.

**A block is made of VRI.** `build_fragments_geodataframe` in FEMIC reads a VRI checkpoint and
emits one fragment per retained polygon, so each fragment is a **subset of one VRI polygon**
and the join to the inventory is by containment, not by centroid or by an area overlay. That
was tested rather than assumed:

```
checkpoint8 area 988,816 ha | fragments area 988,816 ha
fragments 102,128 | sjoin rows 102,128 | inside exactly one checkpoint polygon 102,128
AU agreement between fragment and matched polygon: 1.0
```

So VRI coverage of the blocks is **100% by construction**, as the data model requires.

An earlier draft of this file reported "35.8% of blocks have no VRI polygon". That was my own
error twice over: I queried a different VRI vintage through a WFS that silently capped responses
at 10,000 features per tile (`totalFeatures` 22,108 vs 10,000 returned, and worse elsewhere),
then interpreted the missing features as missing coverage. It was not coverage. It was my
truncated download.

**Mortality is measured from the same checkpoint the fragments came from.** The checkpoint
carries VRI's dead and live volume fields, so

```
dead_share = DEAD_STAND_VOLUME_175 / (DEAD_STAND_VOLUME_175 + LIVE_STAND_VOLUME_175)
```

is computed on the very polygon each block is built from, which is the variable the 2006
exemption names ("50 percent or greater dead by volume"). Result: mean dead share 0.081,
**4,550 blocks at or above 50% dead**, mean pine share 0.272 with 19,408 blocks at or above 70%
pine. No block is unmatched, so no stand is silently treated as not exempt.

Landscape-unit, CCLUP-zone, scenic and MDW flags are joined at the block **centroid**, which is
adequate for layers whose polygons are much larger than a block but is an approximation and is
recorded as one.

## The cap check, per landscape unit — and the coverage trap

`scripts/greenup_area_check.py --attributes ... --zone-column multiple_use --group-column
landscape_unit` computes, for each LU and year, the share of the zone below green-up age 17
against the 35% cap.

The first version of this check included **every** landscape unit and reported one breach:
Lower Bonaparte at 53.6%. That was wrong, and the reason matters. Model blocks cover only part
of each LU polygon, and the coverage varies enormously:

```
LU coverage (model block area / LU polygon area): median 68%, min 0%, max 88%
LUs with less than 10% coverage: 12 of 35
Lower Bonaparte: 1,537 ha of blocks inside a 60,691 ha LU -- 2.5% coverage
```

A share computed on 2.5% of a landscape unit is a share of a sliver, not a LU-level result. On
that LU the model also shows **862 ha (56.3%) already below green-up at year 0**, before any
harvest: the breach is inherited from the initial age structure, not caused by the plan, and the
plan reduces it to 38.8% by year 10.

Restricting to the landscape units the model actually represents (≥50% coverage), on the
converged every-year schedule:

| exemption basis | groups | over the 35% cap | worst |
| --- | ---: | ---: | ---: |
| none | 20 | **0** | Loon, 32.79% |
| MPB-exempt stands removed (measured mortality) | 20 | **0** | Loon, 32.90% |

**Under the documented rule, the least-cost plan is compliant in every landscape unit the model
can evaluate**, with 2.2 points of headroom at the worst one. The fifteen units below 50%
coverage are reported as not evaluable rather than as compliant.

## Scenic areas: the test is not computable from this model

The VQO limits are class-specific, not a flat 10%. Table 24 of the 2012 TSA 23 TSR Data Package
gives the maximum allowable disturbance by class, with a 3 m green-up height throughout:

| class | limit |
| --- | ---: |
| THLB | 33% |
| VQO P | 0.5% |
| VQO R | 2.5% |
| VQO PR | 7.5% |
| VQO M | 20% |

The 2001 analysis instead assigned every scenic area partial retention and a flat 10%, which is
where my earlier figure came from. Applying Table 24 to the 253 scenic polygons with a VQO class
gives 96 over their limit — but that number is meaningless, because:

```
scenic area in the layer: 398,289 ha
model blocks inside scenic areas: 57,974 ha (14.6%)
VQO polygons with less than half their area covered by model blocks: 98.7%
median coverage of a VQO polygon: 0.0%
```

The TSR counted productive forest **outside** the THLB toward the visual-quality requirement
(Table 24, last column: 100%). The model carries no such area, so its denominator is a small
fraction of the viewscape and every share is inflated — 96 of 253 "breaches" is an artefact of
that, not a finding. **A valid VQO test needs the forested area of each viewscape, which this
model does not have.**

## What survives from the earlier work

The tooling is sound and is kept, because the constraints themselves are real even where my
parameters were not: `scripts/spatial_check.py` (independent verifier, cross-checked against
`ws4.patch.constraints.spatial_penalty`), `scripts/spatial_witness.py` and
`scripts/spatial_repair_schedule.py` (constructive feasibility), and the measured fact that the
optimiser's spatial evaluator runs **1,854 iterations per 4 minutes against 120,000 without
spatial rules** — a 65x slowdown that is a property of the tool, not of the parameter values.

## Next

- **Opening size** is the one spatial constraint still unresolved: 54 blocks are individually
  larger than the 60 ha cap, so no schedule that cuts them can comply. The fix is real cutblock
  geometry (`Cut_Block_all_BC.zip`, 562 MB, in the FAIB data catalogue on the FTP), which maps
  model blocks to actual openings. Until then the opening rule is a model-granularity finding,
  not a plan finding.
- **Scenic areas** need the forested area of each viewscape (including non-THLB) before any VQO
  share can be computed. Not a parameter fix; a data gap.
- Do not carry any 40 ha / 3-year result forward, and do not quote a per-LU share for a unit
  with low model coverage.
