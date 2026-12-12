# Config index — what is authoritative, and what was scaffolding

Several objective files in this directory were written to answer a question or to test a
mechanism, and some of them encode a **$100M treatment budget split** (FT $50M / FB $25M /
SF $25M). That split was invented to work around WS4 having no combined cost account. It is
not a project constraint and must not be quoted as one.

## Authoritative

| file | what it is |
| --- | --- |
| `hfi_response_curve.yaml` | The response curve. Two bounds only: HFI at the target year, and hazard no worse than the untreated baseline. **No budget, no yield floor, no cost weight.** Spend is measured after the fact. Use this for any "what does a reduction cost" claim. |
| `hfi_with_harvest.yaml` | Fuel mitigation scheduled concurrently with a harvest program. Harvest floor = the published AAC for the decade (10,000,000 m3, 2013 determination). No cost term, so its spend is an upper bound. |
| `hfi_cost_with_harvest_hfi_baseline.yaml` | The HFI-slack test: identical to the every-year objective but HFI bounded at the untreated baseline, i.e. no reduction required. Removing the HFI requirement changes the spend by 0.71%, inside the convergence tolerance, so the HFI target is slack. |
| `hfi_cost_with_harvest_all_years_softfloor.yaml` | A/B control for the hard-floor run: identical except the harvest floor is soft (`min_weight: 1.0`). Same seed, so the spend difference is attributable to the weight alone. |
| `hfi_cost_with_harvest_all_years.yaml` | The same cost pass with hazard bounded in **every** year at that year's untreated baseline, instead of year 4 only. This is the one to quote for the price of mitigation: the single-year version understates it about 5.5x. |
| `hfi_cost_with_harvest.yaml` | The least-cost version of the same: harvest **banded** at the AAC (10.0-10.1M m3) so free clearcutting cannot substitute for paid mitigation, fire bounds held, spend minimised at weight 1. This is the one to quote for "what does mitigation cost under an AAC obligation". |
| `harvest_only.yaml` | Harvest floor alone, used as a control. Report as a control, not as a mitigation result — with only a floor the search still buys thinning, so it does not isolate harvesting. |

## Experiments, kept for provenance

| file | why it exists | why not to quote it |
| --- | --- | --- |
| `hfi_hazard_objective.yaml` | first objective with a hazard bound | carries the invented budget split |
| `hfi_full_objective.yaml` | full-treatment converged run | carries the invented budget split |
| `hfi_fb_objective.yaml` | CC/FB-scoped run, pre-fix | invented budget **and** a scoped dataset |
| `hfi_aspirational.yaml` | feature-only convergence demo | no cost handling at all |
| `hfi_maxmitigation.yaml`, `hfi_maxmitigation_w2.yaml` | tried to maximise reduction against the invented budget | weight-tuning artefacts; `_w2` still overspent |
| `hfi_mincost_objective.yaml`, `hfi_mincost_control.yaml`, `hfi_mincost_horizon.yaml` | tried to minimise cost | the first two predate the product-pricing fix; the third exposed the accounting-window defect |
| `hfi_cost_curve.yaml` | lexicographic cost minimisation under a 1e5 weight ladder | the weight ladder is scaffolding; the bounds came out 0.0007% violated |
| `harvest_hfi_objective.yaml`, `harvest_hfi_nohazard.yaml` | disposal-versus-slash pair | the yield floor (200,000) is invented |

`planning/convergence.md`, `planning/hfi_objective.md` and `planning/harvest_coupling.md`
carry the measured results and the caveats for each of these.

## Rule

If a number depends on a budget, a yield floor, a target margin, or a weight ladder, say so
in the sentence that quotes it. Those are choices, not findings.
