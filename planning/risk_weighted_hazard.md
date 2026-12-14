# S1: a burn-probability-weighted hazard account

Status: measured. The two fire metrics are **not substitutes**, and the choice moves the price by
more than a factor of two.
Date: 2026-12-14.
Dataset: `runtime/ws4/compiled_hfi_v4_risk` (and `compiled_hfi_wui_risk`).
Objective: `config/hfi_cost_with_harvest_risk_weighted.yaml`.
Runs: `runtime/ws4/cost_risk_weighted` (12 chunks), `_b` (12), `_c` (12) — 36 chunks, not converged.

## Why

The objective optimised an **unweighted** aggregate hazard account. The work this project is
positioned against derives fire quantities from spread and ignition — Belavenutti et al. (2023)
use flame-length probability from FSim multiplied by annual burn probability. The weight already
existed here: `runtime/fire/burn_probability_mean.json` holds a weather-ladder-averaged per-block
burn probability for all 102,128 blocks (10 scenarios, 200 ignitions, wind 225°, untreated
spread).

## Method

WS4 evaluates an account as a sum over fragments of area x curve(age), and a curve is per
**track**. Burn probability is per **block**, and blocks inside a track differ, so a per-track
weight would discard most of the signal: the median within-track standard deviation of burn
probability is 0.0080 against a between-track standard deviation of 0.0120, and 61.4% of the area
sits in multi-block tracks.

`scripts/build_risk_weighted_dataset.py` therefore re-stratifies the dataset by burn-probability
class (5 quantile classes) and adds `feature.FuelHazard.RiskWeighted`, whose curve is the original
hazard curve scaled by the group's area-weighted mean burn probability:

```
tracks 258,825 -> 355,192      features 6,173,240 -> 8,808,605
curves 87,903 -> 1,467,009     products 6,270,311 -> 8,581,505
treatments 368,932 -> 506,272
```

Treatment chains are closed transitively, so a target track with no fragments of its own is still
created — without that, a treatment would be dropped silently rather than raise. Tests pin it.

### The re-stratification changes nothing else

| check | accounts compared | worst relative difference |
| --- | ---: | ---: |
| untreated landscape | 160 | **0.000e+00** |
| headline plan | 191 | **0.000e+00** |

`product.Yield.managed.Total` is 10,000,111.8 on both datasets and `product.FuelBreakCost`
124,969,268.2 on both, to the cent.

## The objective

Identical to the headline objective — same hard harvest band, same HFI bound at 21.25e9, same
cost accounts — except the per-year hazard bound applies to `feature.FuelHazard.RiskWeighted` at
that account's own untreated baseline (19,176.68 in year 1 falling to 18,621.87 in year 10).

## Result: the metrics are not substitutes

| plan | spend | on its own metric | on the other metric |
| --- | ---: | --- | --- |
| unweighted (headline) | $124,969,268 | at or below baseline in all 10 years | **0.05–0.14% above** the weighted baseline |
| risk-weighted | $42,591,488 *(36 chunks, ceiling)* | at or below in 9 years, 0.12 units over in one | **0.9–1.7% above** the unweighted baseline |

Year by year for the risk-weighted plan:

| year | weighted ratio | unweighted ratio |
| ---: | ---: | ---: |
| 1 | 0.99999 | 1.00927 |
| 4 | 1.00000 | 1.01617 |
| 7 | 0.99992 | 1.01615 |
| 10 | 1.00001 | 1.01471 |

The risk-weighted plan harvests 10,000,194 m3 (zero penalty), reaches HFI 20,817,809,707, and
schedules 8,985 treatments: 8,059 clearcuts, 925 fuel breaks, 1 thinning. It has **not converged**
after three stages — spend was still falling about 1% per chunk at the 36-chunk mark, window range
3.6e-2 against a 1e-2 tolerance — so $42.6M is a ceiling, and the unweighted plan's $124,969,268
is a converged number.

## Why the weighted constraint is cheaper

The weighting concentrates the constraint on stands where fire is likely, so the optimiser can
leave low-burn-probability area alone; the unweighted aggregate bound treats every hectare
equally and demands treatment everywhere. The risk-weighted plan uses 925 fuel breaks against the
unweighted plan's 2,827.

This is the opposite of what I expected when S1 was proposed: I assumed a spread-derived weight
would make the constraint harder. It makes it cheaper, and it moves compliance away from the
landscape-average hazard.

## The interface result gets worse, not better

| plan | spend inside the interface | interface vs its own baseline, weighted | unweighted |
| --- | ---: | ---: | ---: |
| unweighted (headline) | $26,684,508 | 10 of 10 years above, worst 1.001184 | 10 of 10 above, worst 1.000892 |
| risk-weighted | **$3,962,186** | 10 of 10 years above, worst **1.009344** | 10 of 10 above, worst **1.023851** |

The risk-weighted plan spends almost seven times less inside the interface and leaves it 0.9–2.4%
above its own baseline, against 0.09% for the unweighted plan. **Optimising a burn-probability-weighted
hazard does not protect values at risk; it protects the places fire is likely to start.** That is
a substantive result for the thesis and it is measured on both metrics.

## Which claims survive

- **Survives:** the treatment mechanism (a clearcut raises hazard, a fuel break lowers it), the
  finding that the objective is indifferent to values at risk, and the fact that holding a hazard
  bound under an AAC harvest obligation is expensive.
- **Does not survive unchanged:** the headline price. $124,969,268 is the price of an *unweighted*
  bound; the same rule on a spread-weighted account costs at most $42.6M and leaves the
  landscape-average hazard 0.9–1.7% above baseline.
- **New:** the metric choice is itself a policy choice, with a price and a distributional
  consequence, and the two metrics cannot be traded off against each other.

## Caveats

- The burn probability is for the **untreated** landscape, so it is a static weight, not a
  treatment-dependent risk. A treatment-dependent weight would need a spread run per candidate
  schedule, which is the expensive version of this idea.
- Within a class the weight is the group mean, so the account is a five-level approximation of a
  per-block weight.
- The risk-weighted plan is a ceiling (36 chunks, still descending), and its own report shows one
  year 0.12 units over its bound — the small bound-for-spend trade the earlier cost passes also
  showed.
- The unweighted plan's small weighted excess (0.05–0.14%) and the weighted plan's large
  unweighted excess (0.9–1.7%) are not symmetric in kind: the first is a rounding-scale
  difference on a constraint it was not optimised for, the second is a structural trade.
