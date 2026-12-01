# A WUI-only mitigation programme

Status: converged. Standalone interface programme costs $6.88M, against $26.7M spent inside the
interface by the landscape-wide plan.
Date: 2026-12-01.
Sub-model: `runtime/ws4/compiled_hfi_wui`. Objective: `config/wui_only_programme.yaml`.
Runs: `runtime/ws4/wui_only` (12 chunks), `_b` (12), `_c` (8, converged).

## Question

The landscape-wide plan holds *average* hazard at its untreated baseline and spends $26.7M of
its $124.97M inside the human-interface buffer. That is not the same as "what would it cost to
protect the interface". This builds the second question as its own optimisation on the
interface's own land base.

## Method

`scripts/build_wui_submodel.py` filters the compiled dataset to the 21,719 blocks inside the
provincial human-interface buffer — 34,001 fragments, 231,217 ha, 23.4% of the model — by writing
filtered `fragments`/`blocks` tables and linking every other table. Unused tracks are never
scheduled, so no upstream TIPSY/Patchworks rebuild is needed.

The objective holds hazard at the interface's **own** untreated baseline in every year
(235,473 falling to 231,217) and HFI at year 4 at its baseline (4,102,541,558), minimising
spend. It deliberately carries **no harvest floor**: 23.4% of the land base cannot carry the
TSA-wide 10,000,000 m3, and an invented floor would be another constraint to retract.

Convergence: 32 chunks over three stages (12, 12, 8), window 5, tolerance 1e-2, track spend, no
truncated chunk. The final three chunks are identical, so this is a plateau, not fine
adjustment.

## Result

| | value |
| --- | ---: |
| spend | **$6,881,326** |
| treatments | 957 blocks: **920 clearcuts, 37 fuel breaks** |
| treated area | 6,150 ha (2.7% of the interface) |
| harvest | 580,759 m3 (5.8% of the published AAC) |
| HFI, year 4 | 4,069,691,397 (-0.80% against the interface baseline) |
| hazard | at or below the interface baseline in **all ten years** (ratio 0.9996-1.0000) |

The programme is mostly clearcutting with a small fuel-break dose. Cutting reduces HFI and
raises hazard; the 37 fuel breaks hold hazard at the bound. With no harvest obligation, the
optimiser cuts only where cutting pays for itself in HFI, which is why the volume is 5.8% of the
AAC rather than the full programme.

## Does the landscape-wide plan protect the interface?

The landscape-wide objective holds **aggregate** hazard at the TSA baseline. That is one number
over 989,000 hectares and cannot see where the hazard sits, so it can be met while a sub-area runs
above its own baseline. `scripts/interface_hazard_check.py` tests the interface directly: the
plan's WUI subset (2,492 treatments, 19.8% of the plan, $26.7M) is simulated on the WUI
sub-dataset and compared with the same sub-dataset left untreated.

| year | plan hazard | interface baseline | ratio | HFI ratio |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 235,583.5 | 235,473.0 | **1.00047** | 0.981 |
| 3 | 233,389.1 | 233,181.1 | **1.00089** | 0.969 |
| 5 | 232,002.4 | 231,806.1 | **1.00085** | 0.967 |
| 7 | 231,335.0 | 231,325.2 | **1.00004** | 0.964 |
| 10 | 231,229.8 | 231,216.7 | **1.00006** | 0.957 |

**The interface is above its own baseline in all ten years**, by 0.004% to 0.089% — small, but
consistent, and it happens while the TSA-wide bound reads as satisfied. HFI inside the interface
is 2-4% *better* than untreated, so the plan does reduce fire intensity there; the hazard deficit
is the slash the harvest creates and the aggregate rule does not repay.

### What closing the gap costs

A bounded top-up ladder (fuel breaks added inside the interface at year 0, not an optimisation):

| added blocks | worst ratio | spend inside interface | status |
| ---: | ---: | ---: | --- |
| 0 | 1.00089 | $26,684,508 | above |
| +25 | 1.00023 | $27,899,621 | above |
| +50 | 0.99901 | $30,135,640 | **at or below** |
| +100 | 0.99794 | $32,102,869 | at or below |

**About $3.45M** — 13% on what the plan already spends in the interface, 2.8% on the $125M total
— buys the interface back to its own baseline. That is roughly half the $6.88M a standalone
programme costs, because the harvest is already there and only the excess slash needs repaying.

## The comparison, and why it is not a like-for-like

| | spend inside the interface | treated area inside | harvest |
| --- | ---: | ---: | ---: |
| landscape-wide plan (marginal WUI share) | $26,684,508 | 19,871 ha | part of 10,000,112 m3 |
| standalone interface programme | **$6,881,326** | 6,150 ha | 580,759 m3 |

The standalone programme costs **3.9 times less** and treats **3.2 times less area**, while
meeting the same hazard bound. The difference is not a cheaper way to buy the same service: the
landscape-wide plan must harvest at the AAC, and harvesting creates the slash that mitigation
then has to treat. Remove the harvest obligation and most of the demand for fuel breaks
disappears with it.

So the defensible sentence is: **protecting the interface as a standalone programme costs about
$6.9M; protecting it inside an AAC-scale harvest programme costs about $26.7M, and the
difference is the slash the harvest creates.** That is the same mechanism the treatment test
found — the fuel break's job is to buy back the hazard sign of a clearcut — now priced at the
landscape scale.

## Caveats

- The standalone is **not an AAC-compliant plan**; it harvests 5.8% of the AAC and is a
  programme on a sub-landscape, not an alternative timber supply.
- The $26.7M is a **marginal contribution** (the full plan with its WUI treatments deleted and
  differenced), not an accounting total for those blocks. The two columns measure different
  constructs and are labelled as such.
- The sub-model inherits the parent dataset's treatment grammar and fuel curves; it is a land
  base filter, not a re-derivation.
- Hazard is at the bound in every year, so the programme is constrained by the hazard rule
  alone; the HFI bound is slack in it and the HFI reduction is a by-product, as in the
  landscape-wide case.
- The interface top-up is a **bounded ladder, not an optimisation**: fifty fuel breaks at year 0
  brings the interface under its baseline, and a cheaper combination may exist. It prices the
  gap, it does not minimise the price.
