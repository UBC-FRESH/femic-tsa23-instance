# What each treatment actually does

Status: measured. SF works only after thinning, and the thinned package is dominated.
Date: 2026-11-30.
Script: `scripts/treatment_effect_test.py`. Output: `runtime/ws4/treatment_effect.csv`.

## Why this test exists

The optimiser never selects thinning (FT) or surface fuel (SF); every dollar goes to fuel breaks
(FB). That is either a dominance result or a broken mechanism, and the difference matters: the
whole thesis result is "mitigation is fuel breaks". The optimiser never choosing FT/SF is not
evidence that they are ineffective — it could be that they are never evaluated.

## Method

Each treatment is applied to 300 blocks that are **eligible for it**, and compared with the same
class of blocks left untreated. Eligibility comes from the compiled dataset's treatment table,
not from assumption:

| treatment | age window in `treatments.parquet` | age semantics |
| --- | --- | --- |
| CC | 50-160 | absolute (age resets) |
| FB | 50-160 | absolute |
| FT | 30-60 | relative (age preserved) |
| SF | 0-10 | relative |

Effects are reported per **treated** hectare, taking the area from the model's own
`product.Treated.managed.*` account rather than the sampled area, because FB carries a clearcut
chain and records clearcut area, and an inert treatment records nothing. HFI and hazard are read
at year 4 against an untreated simulation of the same landscape.

## Result

Effects are per **treated** hectare, against the same blocks untreated.

| treatment | treated ha | cost | $/treated ha | HFI change /ha | hazard change /ha | HFI per dollar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CC (clearcut) | 1,243.8 | $0 | 0 | **-20,946** | **+1.00** | — |
| FB (fuel break) | 1,243.8 | $9,328,221 | 7,500 | **-23,238** | **-0.95** | **3.10** |
| FT (thinning) | 2,181.2 | $21,811,795 | 10,000 | -2,940 | -0.01 | **0.29** |
| FT then SF | 2,181.2 | $29,991,217 | 13,750 | **-17,628** | -0.01 | **1.28** |

**FB minus CC — the break's own contribution:** HFI **-2,292** per treated hectare, hazard
**-1.95** per treated hectare, at **$7,500** per treated hectare.

**SF's own marginal effect, over thinning alone:** HFI **-14,688** per treated hectare for
**+$3,750** per hectare, i.e. **3.92 HFI per dollar** — the best of any treatment in the model.

## Verdict

**SF is not inert. An earlier version of this document said it was, and that was my test
error.** SF has no chain from an untreated stand: the treatment table's SF rows have sources
`baseline_ftXX` and `cc_pl_ftXX` only, so SF applies to a *thinned* stand within 0-10 relative
years of the thinning. Applying SF to an untreated block is correctly ignored by the simulator,
which is what I mistook for a broken mechanism. Tested on a thinned stand it reduces HFI by a
further 14,688 per hectare.

**FT and the FT+SF package are dominated by FB, and the reason is FT's cost.** FT alone is weak
(-2,940 HFI/ha) and expensive ($10,000/ha): 0.29 HFI per dollar. Adding SF rescues the package
to -17,628 HFI/ha, but at $13,750/ha it still returns 1.28 HFI per dollar against FB's 3.10 —
**2.4 times worse**. For the thinned package to compete with a fuel break it would have to cost
**$5,687/ha instead of $13,750/ha**, about 59% less. So SF's absence from the optimal schedule
is an economic consequence of thinning's cost, not a defect: if thinning were cheaper, surface
fuel would enter the solution behind it.

**The mechanism is hazard, not intensity.** A clearcut cuts HFI by 20,946 per hectare and raises
hazard by 1.00. A fuel break cuts HFI slightly more (-23,238) and **lowers** hazard by 0.95.
Neither thinning nor the thinned package moves hazard at all (-0.01). So every dollar in the
$125M result is buying the hazard sign, and only the fuel break sells it.

## Caveats

- One random sample per treatment (300 blocks, seed 7), not a stratified design across fuel
  types. The direction is unambiguous, the magnitudes are indicative.
- `CC` and `FB` carry the same clearcut chain, so their HFI difference is small and the break's
  own effect is the increment reported above, not the difference between "cut" and "not cut".
- SF records no treated-area account of its own (`product.Treated.managed.*` has CC and FT only),
  so its effect is measured through the HFI difference between FT and FT+SF, not through a
  treated-area ledger.
- Costs are the model's accounts, which have no clearcut cost; CC is free by construction and
  cannot be compared to FB on a cost basis at all.
