Hi Jamie — this replaces the October handoff. The model now produces a defensible price for fuel
mitigation under an AAC-scale harvest programme, and a number of earlier figures are superseded.
Start with **`HANDOFF.md`** in the repo; this message is the short version.

## The headline

At the published AAC (1,000,000 m3/yr from November 2018, so **10,000,000 m3 per decade**),
holding fuel hazard at or below the untreated baseline **in every year** costs **$124,969,268**,
harvests 10,000,112 m3, and reaches HFI 3.29% below the untreated landscape. 12,609 treatments:
9,782 clearcuts and 2,827 fuel breaks.

The mechanism is one sentence: a clearcut lowers HFI by about 20,900 per hectare but **raises**
hazard by 1.00 per hectare; a fuel break lowers HFI slightly more and **lowers** hazard by 0.95.
Every dollar in the plan buys the hazard sign, not fire intensity.

## What changed since October, and what it costs

| October | Now | Why |
| --- | --- | --- |
| $23.25M "least cost" | **$124,969,268** | The old objective bounded hazard at **year 4 only**; that plan ran up to 3.5% *above* baseline in years 5–10. |
| hazard at one year | hazard **every year** | Untreated baseline is not flat: 1,015,743 in year 1 falling to 988,816 by year 10. |
| 0.66% HFI target central | HFI target is **slack** | Removing it entirely changes spend by 0.71%, inside the convergence tolerance. |
| — | **~$55M per percentage point** of allowed hazard headroom | Linear to 2%, then the constraint goes slack and the programme costs nothing at 4%. |

So the sentence for the thesis is not "0.66% HFI reduction costs $125M". It is "holding hazard at
baseline in every year costs $125M and delivers 3.3% HFI reduction as a by-product".

## Three corrections you should know I made

- **The harvest floor was soft in every earlier objective.** WS4 prices floors with `min_weight`
  and ceilings with `max_weight`, both defaulting to 1.0; I had only ever set the ceiling. Every
  earlier run could trade cubic metres for dollars. Fixed, and a same-seed A/B shows hardening it
  costs +0.04%.
- **My "40 ha / 3-year green-up" scenario was invented.** The documents say 60 ha for this district
  (FPPR s.64(1)(b), Column 2) and green-up is a **3 m height condition (~17 years)** enforced as a
  35% area cap, not a time interval between adjacent cuts. Under the real rule, green-up does not
  bind: the model sits at 12.02% against the 35% cap.
- **"SF is inert" was my test error.** Surface fuel has no chain from an untreated stand; it is a
  post-thinning treatment. It works, and its own marginal cost-effectiveness (3.92 HFI per dollar)
  is the best in the model — it is the thinned *package* that is dominated.

## Where the spatial and interface work landed

- **Landscape-unit cap:** 0 of 20 evaluable units exceed 35% (worst: Loon, 32.8%). Units the model
  covers less than half of are reported as not evaluable, not as compliant.
- **Opening size:** 54 blocks are individually larger than the 60 ha cap, so no schedule that cuts
  them complies. That is a model-granularity limit; the fix is real cutblock geometry.
- **Scenic VQO:** the test is not computable — the model holds 14.6% of the scenic area and none of
  the non-THLB forest the TSR counted toward the visual-quality denominator.
- **WUI:** 21.4% of spend falls in 23.4% of the land base — proportional, not targeted. The
  interface is ~22% less responsive per hectare, and that survives matching on AU and age.
  A standalone interface programme costs **$6.88M**; the landscape plan leaves the interface
  0.089% above its own baseline in all ten years, and **+$3.45M** closes that gap.

## What I would do next

1. Real cutblock geometry to settle opening size (`Cut_Block_all_BC.zip`, FAIB catalogue).
2. The scenic viewscape denominator, if you want a VQO result at all.
3. A WUI-weighted objective — needs the dataset rebuilt with WUI as a stratum, which is a real
   rebuild rather than a target edit. The interface check above is the argument for doing it.

What I would **not** do: keep grinding the +2% hazard point. It has had three stages and is still
drifting; it is reported as a ceiling and the curve's shape does not depend on it.

## How to check any number

`HANDOFF.md` maps each result to its run directory; `planning/convergence.md` records every run
with its criterion, chunk count and truncation status; `report_targets.csv` in each run carries the
achieved values and penalties. Tests: `python -m pytest tests/ -q` → **113 passed, 1 skipped**.

Nothing here is a finished paper, and the choices about what the thesis claims are yours.
