# Handoff: TSA 23 fuel-mitigation scheduling model

Status as of **2026-12-01**. This is the entry point for anyone picking the work up. It states
what the model currently says, what it used to say and no longer does, what is still open, and
how to reproduce each number.

## What this is

A WS4 model of the 100 Mile House Timber Supply Area (TSA 23) used to schedule fuel mitigation
concurrently with a timber supply programme, under a fire-hazard objective. 102,128 blocks,
988,816 ha, ten-year horizon.

## Current results

| what | value | where |
| --- | --- | --- |
| Harvest level (published AAC) | 1,000,000 m3/yr from Nov 2018, so **10,000,000 m3** per decade | 2013 determination, `23ts13ra.pdf` p.30 |
| **Least-cost mitigation plan** | **$124,969,268** | `planning/concurrent_harvest.md` |
| Harvest achieved | 10,000,112 m3, zero penalty, hard floor | `runtime/ws4/cost_all_years_minw/chunk-5` |
| HFI at year 4 | 20,687,348,404 (3.29% below untreated; target was 0.66%) | same |
| Hazard | at or below the untreated baseline **in every year** (no regression in 10/10) | `scripts/hazard_by_year.py` |
| Treatments | 12,609 blocks: 9,782 clearcuts, 2,827 fuel breaks | same |
| Decomposition | mitigation adds **1.7058 pp** of HFI reduction for the spend, $732,614 per 0.01% | `scripts/decompose_mitigation.py` |
| **Hazard response curve** | **~$55M per percentage point** of allowed hazard headroom, linear to 2%, slack by 4% ($0) | `planning/concurrent_harvest.md` |
| **HFI target is slack** | removing it entirely changes spend by 0.71%, inside tolerance | `config/hfi_cost_with_harvest_hfi_baseline.yaml` |
| Treatment economics | FB $7,500/ha, 3.10 HFI per dollar; FT 0.29; FT+SF 1.28 | `planning/treatment_effect.md` |
| Green-up (documented rule) | **does not bind**: 12.02% below green-up against a 35% cap | `planning/spatial_constraints.md` |
| Landscape-unit cap | **0 of 20** evaluable LUs exceed 35%; worst Loon 32.8% | same |
| WUI share of spend | 21.4% of spend in 23.4% of the land base — proportional, not targeted | `planning/wui_audit.md` |
| Interface under the plan | **above its own baseline in 10/10 years**, worst +0.089% | `planning/wui_programme.md` |
| Closing that gap | **+$3.45M** (50 fuel breaks), 2.8% of the plan | same |
| WUI-only programme | $6,881,326 standalone, 5.8% of the AAC | same |

**The mechanism, in one sentence:** a clearcut lowers HFI by ~20,900 per hectare and *raises*
hazard by 1.00; a fuel break lowers HFI slightly more and *lowers* hazard by 0.95. Every dollar
in the plan is buying the hazard sign, which is why the per-year hazard rule — not the HFI
target — sets the price.

## Superseded — do not quote

| figure | why it is dead |
| --- | --- |
| $23.25M least-cost | Hazard was bounded at year 4 only; the plan regressed up to 3.5% above baseline in years 5–10. |
| $127,114,771 | Converged under a **soft** harvest floor (`max_weight` set, `min_weight` not) and a different seed. Superseded by $124,969,268. |
| "$30.3M compliant spatial schedule" | Built on an invented 3-year green-up interval and a 40 ha opening cap. Both wrong; see below. |
| 40 ha opening cap, 3-year green-up | 60 ha for this district (FPPR s.64(1)(b) Column 2) and a 3 m height (~17 yr) area cap, not a time interval. |
| "SF is inert" | My test applied SF to untreated blocks; it has no chain there. It works after thinning. |
| "1 of 35 LUs over the cap" | Measured on LUs the model covers 2.5% of. 0 of 20 evaluable units are over. |
| "19 of 30 LUs over the scenic cap" | Flat 10% is the 2001 rule; the 2012 limits are class-specific, and the model lacks the viewscape denominator. |

## Open gaps

1. **Opening size.** 54 blocks are individually larger than the 60 ha cap, so no schedule that
   cuts them complies. Needs real cutblock geometry (`Cut_Block_all_BC.zip`, FAIB catalogue on
   the FTP) rather than another parameter.
2. **Scenic VQO test not computable.** The model holds 14.6% of the scenic area and none of the
   non-THLB forest that the TSR counted toward the visual-quality denominator.
3. **WUI-weighted objective.** Would need WUI as a stratum in the compiled dataset — a rebuild
   through TIPSY/Patchworks, not a target edit. The interface check above is the evidence it is
   worth doing.
4. **Subzone matching.** The matched WUI test controls AU and age decade but not biogeoclimatic
   subzone, site position or retention.

## Reproduce

```bash
# headline least-cost plan (5 chunks, ~25 min)
python scripts/hfi_converge.py --dataset runtime/ws4/compiled_hfi_v4 \
  --targets config/hfi_cost_with_harvest_all_years.yaml \
  --initial <seed>.csv --chunk-iterations 120000 --chunk-time 00:04:00 \
  --window 5 --tolerance 1e-2 --max-chunks 12 --track spend --out runtime/ws4/cost_all_years_minw

# per-year hazard check (exits non-zero on any regression)
python scripts/hazard_by_year.py --baseline runtime/ws4/hfi_v3_baseline/account_values.csv \
  --run runtime/ws4/cost_all_years_minw/chunk-5 --dataset runtime/ws4/compiled_hfi_v4

# decomposition, hazard response curve, treatment test, WUI audit and programme
python scripts/decompose_mitigation.py ...
python scripts/hazard_response_report.py ...
python scripts/treatment_effect_test.py ...
python scripts/wui_audit.py ...
python scripts/build_wui_submodel.py ... && python scripts/interface_hazard_check.py ...
```

Tests: `PYTHONPATH=src python -m pytest tests/ -q` → **113 passed, 1 skipped** (the skip is the
WS4 cross-check, which needs the WS4 virtualenv).

## Evidence bundle

`runtime/` is gitignored, so the runs behind every figure above ship as a release asset:

```bash
gh release download data-2026-12-13 --pattern 'evidence-2026-12-13.tar.gz*'
sha256sum -c evidence-2026-12-13.tar.gz.sha256
tar -xzf evidence-2026-12-13.tar.gz -C runtime/
```

21 items, 173 MB staged, 46 MB compressed: the datasets (`compiled_hfi_v4`,
`compiled_hifi_wui`, the untreated baseline, the touching topology, the WUI buffers, the block
landscape attributes) and eight runs reduced to their final chunk — the least-cost plan, the
HFI-slack test, the floor-weight A/B, four hazard-ladder points and the WUI-only programme.
`EVIDENCE.md` inside the archive maps each item to what it evidences; `manifest.json` carries a
SHA-256 for every file.

**Coverage is derived, not remembered.** `scripts/check_bundle_coverage.py` greps every
`runtime/ws4/...` reference out of `HANDOFF.md` and `planning/*.md`, classifies it as a run,
dataset or artefact, and fails if an entry is neither bundled nor listed in the exclusions
below. It currently reports **50 cited entries, 0 gaps**. An earlier version of the exclusion
list was written from memory and missed `cost_harvest` and `cost_hfi_baseline`; the checker is
what caught that.

**Verified in a clean clone with independent tooling.** A fresh `git clone`, the bundle, and a
**fresh virtualenv with `ws4` 0.2.0 installed from GitHub** — not the producing machine's
interpreters — reproduce the headline hazard table (`no regression in any of 10 years`) and the
decomposition (`+1.7058 pp for $124,969,268`). An earlier version of this claim was true of the
data but not of the tooling, and has been corrected.

Rebuild the bundle after new runs with `scripts/package_evidence.py`.

**Not in the bundle, and why.** Derived by `scripts/check_bundle_coverage.py`, which greps every
`runtime/ws4/...` reference out of `HANDOFF.md` and `planning/*.md` and fails if an entry is
neither bundled nor listed here.

- **Intermediate stages of this phase, continued into a bundled stage:** `cost_all_years`,
  `cost_all_years2`, `cost_harvest2`, `cost_hfi_baseline`, `headroom_0p005`, `headroom_0p01`,
  `headroom_0p02`, `headroom_0p02_b`, `headroom_0p02_c`, `wui_only`, `wui_only_b`, `spatial_a`.
  `cost_hfi_baseline` is the soft-floor stage that seeded the bundled hard-floor run.
- **This phase's superseded evidence:** `decomp_b` (the two-run decomposition that failed as a
  control), `lower2_21250000000` (a lower-bracket point from the soft-floor era), `compiled_hfi_v3`
  (superseded by `compiled_hfi_v4`).
- **Inputs, not evidence:** `risk_opt_noCC_seeded` (a seed directory named by reproduce commands).
- **Pre-phase material, cited by documents that predate this phase:** `_superseded_dup_product_rows`,
  `compiled_fb`, `compiled_fb_haz`, `compiled_ft_econ`, `compiled_hfi`, `compiled_sf`,
  `compiled_sf_bc`, `compiled_sf_risk_bc`, `ft_cap_new`, `ft_v2_seeded`, `ft_v2_unseeded`,
  `greedy_hazard`, `harvest_coupled`, `harvest_nohazard`, `hfi_final_ft`, `hfi_frontier.csv`,
  `hfi_opt`, `hfi_opt_sim`, `seed_as_cc.csv`, `seed_as_cc_sim`, `seed_as_fb.csv`, `seed_as_fb_sim`.
  Those live in `planning/abatement_curve.md`, `planning/bridge_experiment_log.md`,
  `planning/harvest_coupling.md`, `planning/next-steps-queue.md`, `planning/paper2_evidence_log.md`
  and `planning/treatment_hfi_curves.md`; they are not part of the current claims and were not
  produced by this phase.

## Repository map

| file | answers |
| --- | --- |
| `planning/concurrent_harvest.md` | the least-cost result, decomposition, hazard response curve |
| `planning/convergence.md` | every run record, criterion, chunk counts, what converged |
| `planning/hfi_objective.md` | the HFI response curve, scoped to an HFI-only world |
| `planning/treatment_effect.md` | what each treatment does and what it costs |
| `planning/spatial_constraints.md` | green-up, opening size, LU cap, what the documents say |
| `planning/wui_audit.md` | where the spend lands; matched-pair test |
| `planning/wui_programme.md` | the interface's own price, and whether the plan protects it |
| `config/README.md` | which objective files are authoritative and which are scaffolding |

## Known defects and where they are recorded

- WS4 prices floors with `min_weight`, ceilings with `max_weight`; both default to 1.0. Every
  objective before 2026-11-30 set only `max_weight`, so the AAC floor was tradeable.
- The convergence rule divided by a zero mean and returned infinity; an all-zero-spend schedule
  (the +4% hazard point) could never converge. Fixed and tested.
- `issue #55` was filed against a model bug that turned out to be a test error; closed with the
  evidence.
