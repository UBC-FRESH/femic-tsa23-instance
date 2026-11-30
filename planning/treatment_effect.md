# What each treatment actually does

Status: measured. One treatment is inert, one is dominated by an order of magnitude.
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

| treatment | treated ha | cost | $/treated ha | HFI change /ha | hazard change /ha | HFI per dollar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CC (clearcut) | 1,243.8 | $0 | 0 | **-20,946** | **+1.00** | — |
| FB (fuel break) | 1,243.8 | $9,328,221 | 7,500 | **-23,238** | **-0.95** | **3.10** |
| FT (thinning) | 2,181.2 | $21,811,795 | 10,000 | -2,940 | -0.01 | **0.29** |
| SF (surface fuel) | **0.0** | $0 | — | **0** | **0.00** | — |

**FB minus CC — the break's own contribution:** HFI **-2,292** per treated hectare, hazard
**-1.95** per treated hectare, at **$7,500** per treated hectare.

## Verdict

**SF is inert.** Applied to 300 blocks aged 1-9, it records no treated area, no cost, and no
change in HFI or hazard — a silent no-op. This is the same failure the repository recorded
before (`FB and SF treatments are silently inert when scheduled`, issue #18); FB was fixed, SF
was not. Any FT/SF result produced under this dataset is meaningless for SF, and the thesis must
say so.

**FT works, and is dominated by roughly an order of magnitude.** Thinning does thin (2,181 ha
recorded) and does reduce HFI, but it delivers 0.29 HFI per dollar against FB's 3.10 — **10.5
times less effective per dollar** — and it does essentially nothing to hazard (-0.01 against
FB's -0.95). To match FB on HFI per dollar, FT would have to cost **$948/ha instead of
$10,000/ha**, a 90% reduction. Its absence from the optimal schedule is therefore an economic
result, not a bug.

**The mechanism is hazard, not HFI.** A clearcut reduces HFI by 20,946 per hectare and raises
hazard by 1.00. A fuel break reduces HFI slightly more and **lowers** hazard by 0.95. So the
fuel break's value is not that it reduces fire intensity better than cutting — it barely does —
but that it does so without the slash penalty. Every dollar in the $125M result is buying the
hazard sign, which is exactly what the per-year hazard rule requires.

## Caveats

- One random sample per treatment (300 blocks, seed 7), not a stratified design across fuel
  types. The direction is unambiguous, the magnitudes are indicative.
- `CC` and `FB` carry the same clearcut chain, so their HFI difference is small and the break's
  own effect is the increment reported above, not the difference between "cut" and "not cut".
- Costs are the model's accounts, which have no clearcut cost; CC is free by construction and
  cannot be compared to FB on a cost basis at all.
