# Positioning against the spatial forest planning review

Source: Baskent, E.Z., Borges, J.G., Kašpar, J. (2024). *An Updated Review of Spatial Forest
Planning: Approaches, Techniques, Challenges, and Future Directions.* Current Forestry Reports
10:299–321. doi:10.1007/s40725-024-00222-8. Local copy: `tmp/s40725-024-00222-8.pdf`.

Date: 2026-12-14. Scope: the fire-related material this review cites, and where the TSA 23
fuel-mitigation work sits relative to it.

## What the review is

A worldwide review of spatial forest planning over two decades, covering solution techniques
(exact and heuristic), spatial constraints, ecosystem services in objectives, and future
directions. It reports the share of the literature addressing each service; **regulating
services — wildfire and wind damage — appear in 7.54%** of the reviewed references, against
33.33% for biodiversity and 7.11% for carbon.

Its fire content is concentrated in one section ("Regulating Services (Forest Fire and Wind)")
and in the future-directions list, where it argues that spatial models "should fully incorporate
the catastrophic and spatially-contagious effects of natural disturbances such as wildfire" and
proposes a **fire-smart landscape pattern** — optimal layout of fuel breaks plus fire-resistant
stands arranged with other forest area.

## The fire-related work it cites

Verification status matters here: four of these were read at source, two are known only through
the review's summary, and that is stated rather than smoothed over.

| ref | work | what it does | status |
| --- | --- | --- | --- |
| [7] | Acuna, Palma, Cui, Martell, Weintraub (2010) *Integrated spatial fire and forest management planning*, Can J For Res 40(12):2370–83 | Fire occurrence, suppression and spread models plus a fire protection value model, coupled to a spatially explicit harvest schedule; reports +8.1% NPV over traditional planning | review summary |
| [8] | Minas, Hearne, Martell (2014) *A spatial optimization model for multi-period landscape level fuel management to mitigate wildfire impacts*, EJOR 232(2):412–22 | Multi-period landscape-level fuel management as a spatial optimisation problem | review summary |
| [9] | Ferreira, Nascimento, Constantino, Marques, Martins, Borges (2023) *Integrating wildfire resistance and environmental concerns…*, Front For Glob Change 6:1177698 | MIP with a wildfire resistance index (stand flammability corrected by neighbour resistance and spread probability), ARM/path adjacency with minimal unfeasible clusters, opening-size cap, even flow, erosion, biodiversity, NPV | **read at source** |
| [97] | Troncoso, Weintraub, Martell (2016) *Development of a threat index to manage timber production on flammable forest landscapes…*, INFOR 54(3):262–81 | Stand-level fire threat index in the objective of a MIP that maximises expected harvested volume under adjacency constraints; **accelerates harvest of high-risk stands** so they are less likely to burn before harvest | **abstract read at source** |
| [98] | Altamimi, Lagoa, Borges, McDill, Andriotis, Papakonstantinou (2022) *Large-scale wildfire mitigation through deep reinforcement learning*, Front For Glob Change 5:734330 | Spatial Markov decision process solved by deep RL because exact MDP solution does not scale with stand count | **abstract read at source** |
| [99] | Belavenutti, Ager, Day, Chung (2023) *Multi-objective scheduling of fuel treatments to implement a linear fuel break network*, Fire 6(1):1 | 520,000 ha forest, 3,315 km fuel-break network, 22,166 treatment units; hazard = P(flame length > 1.25 m) × annual burn probability from FSim; 13 scenarios; multi-criteria project sequencing | **read at source** |
| [47],[48] | Lohmander et al. (2022); Mohammadi et al. (2022) | Future fire activity as a function of climate and attack time (Czech Republic) | review summary |
| [73],[76],[93] | Zeng et al. (2007, 2010); Fustel et al. (2021) | Wind-damage risk management by spatial optimisation — the closest analogue to the fire work | review summary |

### What the two source-verified papers actually show

**Ferreira et al. (2023)** — the most directly comparable modelling effort. 14,765 ha, 1,345
stands, a 90-year horizon in nine 10-year periods, 26,514 prescriptions crossed with five
fuel-treatment periodicities (132,570 stand-level options). Maximising wildfire resistance drove
NPV to **−46.75 M€**; demanding a minimum resistance level instead kept NPV positive and still
improved volume, cork and biodiversity. Adding opening-size constraints multiplied the
constraint count 43–54×, required 43,793 minimal unfeasible clusters in one subregion and over
100,000 in the other, forced the region to be **split in two**, left stands on an implicit "do
nothing" prescription, and pushed solve times to 27,109 s. The authors note that combining
wildfire risk with adjacency constraints has rarely been attempted.

**Belavenutti et al. (2023)** — the closest analogue to our trade-off result. Net revenue ranged
**USD 3,495–6,642 per hectare** across 13 scenarios, and **prioritising wildfire hazard reduced
net revenue and harvested timber**. A multi-objective (goal-programming) compromise was near
optimal for all three objectives at once. Projects of 300 ha ± 10% were the most efficient
implementation scale. Their hazard metric is explicitly spread-derived: flame-length probability
from FSim multiplied by annual burn probability.

## Where our work sits

| dimension | this project | the cited literature |
| --- | --- | --- |
| Scale | 988,816 ha, 102,128 blocks, 10-year horizon | Ferreira: 14,765 ha, 1,345 stands. Belavenutti: 520,000 ha, 22,166 units |
| Method | Simulated annealing with goal-programming weights, converged under a declared windowed criterion | Exact MIP with ARM/path formulations at small scale; DRL for scale; the review concludes heuristics remain dominant for large real-world multi-service problems |
| Fire metric | Static per-treatment-state HFI and hazard accounts from FBP curves | Spread- and ignition-derived: FSim flame-length probability × burn probability [99]; resistance indices corrected by neighbour spread [9]; occurrence/suppression/spread models [7] |
| Adjacency | Used as a harvest constraint (green-up, opening size), verified independently | Used both as a harvest constraint and as the mechanism by which fire risk is represented [9] |
| Objective form | Hazard bounded against the untreated baseline **in every year**, spend minimised, harvest floor hard | Fire index in the objective [97]; minimum resistance per period [9]; fire protection value in NPV [7] |
| Trade-off quantification | A **price curve**: ~$55M per percentage point of allowed hazard headroom, slack by 4% | Point results: NPV −46.75 M€ when maximising resistance [9]; revenue $3,495–6,642/ha with hazard priority reducing it [99] |
| Cost of mitigation | $124,969,268 to hold hazard at baseline under an AAC-scale harvest programme, decomposed against a within-schedule counterfactual | Costs appear inside NPV or net revenue; none of the cited works isolate the marginal cost of a hazard constraint under a binding timber obligation |
| Values at risk | Audited: 21.4% of spend in 23.4% of the land base; interface 22% less responsive per hectare after matching; interface left 0.089% above its own baseline; top-up priced at +$3.45M | Fuel-break network siting is the explicit objective [99]; the review's "fire-smart landscape pattern" is a stated future direction |
| Uncertainty | Convergence criteria, A/B controls, coverage checks — but **no uncertainty analysis** | The review names uncertainty analysis as an outstanding gap |

## What we can claim, and what we must not

**Supportable.** A measured price for holding an every-year hazard no-regression bound under a
published AAC harvest obligation, at a scale where exact methods are demonstrably impractical
(Ferreira's 14,765 ha model needed decomposition and hours of solve time). A treatment-mechanism
result that explains the cost: a clearcut cuts HFI by ~20,900/ha and raises hazard by 1.00/ha,
while a fuel break cuts HFI slightly more and lowers hazard by 0.95/ha, so the money buys the
hazard sign rather than fire intensity. A values-at-risk audit showing the objective is
spatially indifferent, with a matched-pair control and a priced top-up. Compliance with the
documented rules (FPPR 60 ha opening cap; 3 m green-up enforced as a 35% area cap) checked
independently.

**Not supportable.** That our hazard account is a fire-risk metric in the sense the literature
uses — it contains no spread, ignition or suppression model. That our adjacency relationships
carry fire information; they are harvest constraints. That the ~$55M per percentage point price
transfers to a spread-derived risk metric. That the WUI findings imply anything about fuel-break
network design.

## The gap that is closest to closing

The repository already carries a spread-derived, weather-ladder-averaged **per-block burn
probability** for all 102,128 blocks:

```
runtime/fire/burn_probability_mean.json   scenarios 10, ignitions 200, wind 225 deg,
                                          treatment "none", burn_probability: 102,128 blocks
```

That is the same family of quantity Belavenutti et al. use (flame-length probability × burn
probability from FSim), and it exists here already. What is missing is the coupling: the
mitigation objective still optimises an unweighted aggregate hazard account.

The cheapest defensible step is to **weight the hazard account by untreated burn probability**,
producing a risk-weighted hazard, and re-run the headline plan. That would (a) move our fire
metric toward the literature's, (b) test whether the WUI and interface findings survive a
spread-derived weighting, and (c) keep the price-curve machinery intact. It does not require
re-running a spread model per candidate schedule, which is the expensive version of this idea.

## Recommended next moves, in order

1. **Weight the hazard account by burn probability** and re-run the headline plan and the
   interface check. Cheap, uses existing artefacts, closes the largest gap to the literature.
2. **Add the six references above to the thesis** with the positioning table, and state the
   fire-metric limitation explicitly in the methods.
3. **Uncertainty analysis**, which the review names as a gap and we do not have: at minimum,
   sensitivity of the price to the hazard baseline definition and to treatment cost assumptions.
4. **Opening size with real cutblock geometry** (already queued), which the review treats as an
   operational-constraint question rather than a modelling nicety.

## What the review does not settle for us

It does not evaluate whether an every-year no-regression constraint is a sensible policy
objective, and none of the cited works report a price curve for relaxing a hazard bound. That
comparison is ours to make, and it is the contribution this project can defend: the literature
establishes that fire protection is expensive and that exact methods do not scale, while this
work prices the constraint at landscape scale and shows where the money goes.
