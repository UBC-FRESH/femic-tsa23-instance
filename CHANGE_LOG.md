# Change Log

## 2026-12-01 — 1437 fuel-mitigation scheduling: converged price, hazard rule, spatial and WUI results

- **Least-cost plan at the published AAC**: $124,969,268, harvest 10,000,112 m3, HFI 3.29% below
  untreated, hazard at or below the untreated baseline in all ten years, 12,609 treatments
  (9,782 CC, 2,827 FB). Run `runtime/ws4/cost_all_years_minw`, converged in 5 chunks
  (window 5.7e-3).
- **Harvest floor was soft in every earlier objective**: WS4 prices floors with `min_weight`
  and ceilings with `max_weight`, both defaulting to 1.0. Both are now 1e5 on the band; a
  same-seed A/B shows hardening it costs +0.04%.
- **Hazard bounded every year**, not at year 4. The single-year bound had hidden a regression of
  up to 3.5% above baseline in years 5-10. `scripts/hazard_by_year.py` exits non-zero on any
  regression.
- **HFI target is slack**: removing it changes spend by 0.71%, inside the convergence tolerance.
- **Hazard response curve**: ~$5.5M per 0.1 point of allowed headroom ($55M per percentage
  point), linear to 2%, then the constraint goes slack and the programme costs nothing at 4% headroom.
- **Treatment mechanism**: FB $7,500/ha for 3.10 HFI per dollar; FT 0.29; FT+SF 1.28. The fuel
  break's value is the hazard sign, not intensity: CC +1.00/ha, FB -0.95/ha.
- **Spatial rules, documented**: green-up is a 3 m height condition (~17 yr, 35% area cap), not a
  3-year interval; the model sits at 12.02% against that cap. Opening size is 60 ha for this
  district; 54 blocks exceed it individually, a model-granularity limit.
- **WUI**: 21.4% of spend in 23.4% of the land base; matched-pair test shows the interface is
  ~22% less responsive per hectare, not a composition artefact; standalone interface programme
  $6,881,326; the landscape plan leaves the interface 0.089% above its own baseline, and closing
  that costs +$3.45M.
- **New tooling**: `hazard_by_year.py`, `decompose_by_year.py`, `hazard_response_report.py`,
  `treatment_effect_test.py`, `build_landscape_attributes.py`, `greenup_area_check.py`,
  `scenic_vqo_check.py`, `wui_audit.py`, `wui_matched_test.py`, `build_wui_submodel.py`,
  `interface_hazard_check.py`, `spatial_check.py`, `spatial_witness.py`,
  `spatial_repair_schedule.py`, `hfi_converge.py` (spatial flags, `--track spatial`).
- **Corrections recorded, not deleted**: the 40 ha / 3-year parameterisation, the "SF is inert"
  claim, the per-LU breach at 2.5% coverage, and the "$127.1M" soft-floor result are all marked
  superseded with their evidence.
- Verification: `python -m pytest tests/ -q` -> **113 passed, 1 skipped**; ruff clean on every
  file touched.

## 2026-11-28 — WS4 relative age adjustment landed; FT benefit corrected by 7.6x

- **Fixed upstream as `UBC-FRESH/ws4#1437`** (branch `fix/1437-relative-age-adjustment`):
  `treatments` carries a `relative` column, `adjust`/`offset` are parsed, relative offset 0
  preserves age, absolute offset 0 still resets it, and older datasets default to absolute.
  Dashboard **GREEN** on all seven gates in WS4.
- **The reduction account now reconciles exactly.** FT residual `0.00` at every period, and the
  account is non-zero (29.1e6 kW/m-ha at offset 0). FB, being absolute, still carries no
  reduction account by design.
- **FT's measured benefit falls from 1.065% to 0.139%** of landscape HFI — a factor of 7.6. The
  larger figure was an artefact of the age reset: the treated track was restarting at age 0.
  FB is unchanged at 0.259% because it resets age either way.
- `feature.HFIReduction` is re-enabled for the age-preserving states (FT, SF) in
  `scripts/add_hfi_feature.py`; the full ordering of levers is unchanged (FT 8.8% at the
  steady state, SF 75.6%, FB 91.5% per treated hectare).
- Verified twice: on a hand-migrated copy of `compiled_sf`, and then on `runtime/ws4/compiled_sf_v3`,
  rebuilt from `output/patchworks_ft/forestmodel.xml` through `build → economics → FB → hazard → SF`.
  `compiled_sf_v3` carries `relative = 1` for FT and SF, `0` for CC and FB, passes
  `ws4 validate`, and reproduces the same result: FT residual `0.00`, FT drop 0.139%, FB 0.259%.

## 2026-11-27 — Treatment-state HFI curves and the WS4 objective gradient

- **Post-treatment curves added.** `scripts/treatment_hfi_curves.py` emits HFI per AU, state
  and age for baseline, FT30-60, SF30-60, fuel break and clearcut: 45 AUs x 11 states x 40 ages.
  Ramp geometry is fitted once on the baseline and shared, so a treatment changes the plateau
  rather than adding fitting noise to the delta.
- **Effect sizes, median at the baseline steady state (p90):** FT30 4.4%, FT40 5.9%, FT50 7.4%,
  FT60 8.8%, SF50 75.6%, fuel break 91.5%. Thinning is a weak HFI lever because surface fuel
  dominates total fuel consumption; the clearcut is hotter early (+420 kW/m at age 1) as it
  should be.
- **Compiled into the model.** `scripts/add_hfi_feature.py` attaches
  `feature.HeadFireIntensity` to all 258,825 tracks (471 distinct AU-state curves).
- **Gradient measured end to end.** Simulating three schedules over 50 years: the FT schedule
  moves landscape HFI by 1.065% and the FB schedule by 0.259% at offset 0, with distinct decay
  signatures (FT 1.065% -> 0.920% as stands regrow; FB flat at ~0.26%). The objective now has
  contrast in treatment type, area and timing.
- **Static reduction account rejected on evidence.** The treated track resets its age at
  treatment, so a baseline-minus-state curve at a common age under-reported the simulated drop
  by 5.4e7 kW/m-ha with a time-varying residual. Only the absolute account is compiled; a
  reduction metric must be computed per schedule.
- **Root cause of the reconciliation failure identified: WS4 does not implement relative age
  adjustment.** The ForestModel XML requests `adjust="R"` for FT, but `forest_model_xml.py` never
  parses `adjust`, `compiler.py` hard-codes `offset=0`, the `treatments` schema has no relative
  column, `sim/engine.py` sets the offset absolutely, and `Treatment.reset_offset` is declared but
  unused. Every compiled treatment therefore resets age to 0, FT included, which is why the static
  reduction account could not reconcile (FT residual 2.2e8, FB 5.4e7). Fix belongs in WS4; recorded
  in `planning/treatment_hfi_curves.md`.
- Other open items: the `ft30..60` labels versus the config's 0.35/0.45/0.55 removal fractions, and
  the mismatch between persistent curve effects and the 20 yr hazard window.

## 2026-11-27 — Baseline HFI curves: density carried through TIPSY, SFC(a)/CFL(a), HFI-based steady state

- **Density and diameter restored to the data chain.** The BatchTIPSY run was made without an
  indicator bank, so `DBHq` and `TPH` were null in all 1,620 AU-age rows and no HFI curve
  could respond to stand development. Re-ran BTC with `stand-structure-basic` (469 columns,
  incl. `SPH000`, `DBHg000`, `BasalArea000`); `scripts/build_au_attribute_curves.py` folds it
  into `runtime/fire/au_attribute_curves.csv` with zero nulls.
- **Measured why the first HFI attempt was flat.** FBP HFI is invariant to crown closure for
  C2/C3/C7/M2 (CC enters only the C6 branch of `cffdrs/rate_of_spread.py`); CC 1% and 95% give
  identical HFI. HFI responds to CBH, CFL and SFC, so those are the age-bearing inputs.
- **CFL(a) and SFC(a) implemented, plus a per-AU collapse found and fixed.** First cut normalised
  CFL by each AU's own maximum basal area; every AU of a fuel type then converged on the tabular
  default (HFI spread 1.4-2.9% while BA varied 50-160%, HFI-BA correlation -0.64 to +0.69). The
  default is now a cohort-wide BA reference (30.2 m2/ha): spread 4.7-24%, correlation 0.97-1.00.
  `--cfl-ba-reference au-max` reproduces the collapsed variant for comparison.
- **Steady state chosen on HFI response.** `--steady-on hfi` (default, 2% tolerance). Median
  `a_ss` falls from 330 yr at 0.2% tolerance to 70 yr at 10%, so the tolerance is now a
  reported choice rather than a fixed percentage. Median `a_ss` = 110 yr at the default.
- **Curves generated for all 45 AUs** at p90 weather; every AU now has a monotone rising HFI
  curve that plateaus. Median `a_ss` = 110 yr (range 80-210); `HFI_ss` medians 48.1k (C2),
  36.5k (C3), 10.6k (C7), 16.6k (M2) kW/m.
- **Ramp shape fitted instead of assumed linear.** `--ramp saturating` (default) fits
  `HFI_ss x (1 - exp(-a/tau_hfi)) / (1 - exp(-a_ss/tau_hfi))` per AU by least squares and
  quantises it to 1 kW/m steps of unequal age length; `--ramp linear` keeps the old straight
  line. Fitted `tau_hfi` median 27.5 yr (23.7-34.0), fit `R2` median 0.998 (min 0.979).
  Step-versus-raw error falls from 37.7% MAPE to 1.1%, and from -65% to -1% at age 20.
- **The plateau can sit slightly above the raw tail** (median +1.7%, worst +2.0%) where HFI
  peaks then declines as basal area falls after self-thinning. That is the 2% tolerance
  working as specified, not a defect.
- **Method and caveats** recorded in `planning/baseline_hfi_curves.md`: constant fuel type over
  age, uncalibrated `tau` and CFL exponent, and the single-weather caveat.

## 2026-10-21 — Hazard account completed, treatments fixed, cost-effectiveness bounded

- **FT hazard rule fixed.** It matched `cc_pl_ct*`, which never occurs in this model; 57,732
  thinned tracks read baseline and FT carried zero hazard benefit. Now 0.4 (E13, `#10`).
- **Clearcut slash spike added.** `cc_pl` = 2.0 for three years, decaying to 1.0 by year ten
  (20,530 tracks). Parameters and their provenance are in
  `planning/literature_slash_hazard.md` (E14).
- **Spread model reads the hazard feature.** `--hazard-dataset` replaces the flat multiplier;
  gated on reproducing the published run exactly (E15). Slash sensitivity holds the ranking
  in 12 of 12 parameter combinations (E16).
- **FB and SF produced nothing.** Their products were written on the destination track while
  WS4 resolves products by `(source track, treatment)`. Both treatments applied with no
  accounting and no warning. Fixed, verified per hectare (E18, `#18`).
- **Hazard objective measured.** Baseline 992,334 at year 4; $100M buys 1.91%; the 2.25%
  target needs about $118M (E17, E19, E20).
- **Cost-effectiveness bounded.** Fuel break $5,263 per hazard-hectare, FT+SF $28,750,
  thinning $33,333. A fuel break stops being cheapest only when its hazard exceeds 0.85
  (`planning/hazard_cost_effectiveness.md`).
- **Literature mapped.** Citation graph over the thesis bibliography: 187 of 257 entries
  resolved, 7,834 nodes (`planning/literature_graph_summary.md`).
- **TSR corpus documented.** 42 TSAs, 677 documents, cycles 1994-2024; TSA23's 18 documents
  across four cycles are complete, and the extraction output is documented as an index.

## 2026-10-20 — Working instance, corrected datasets, published docs

- `requirements.txt` replaced the submodule placeholder with the real analysis stack;
  `cffdrs` is pinned to a git commit because it is not on PyPI.
- `docs/quickstart.rst` rewritten for the standalone repository: clone, venv, data
  bundle, verification, first analysis. The submodule/PowerShell path was stale.
- `runbooks/data-bundle.md` records what a working checkout needs and how to ship it
  (72 MB compressed, 175 MB unpacked).
- WS4 datasets recompiled without duplicate product rows; the FB/SF builders no longer
  collapse rows that differ only by treatment.
- `docs/rebuild-contract.rst` now separates the two meanings of "build": the released
data bundle (what a clone can do) and the from-source rebuild (which needs the external
BC layers plus Wine and Patchworks, and cannot run from this tree).
- Sphinx site published at https://ubc-fresh.github.io/femic-tsa23-instance/, built by
  the lab template's Pages workflow.


## 2026-07-05 — P108 Bootstrap

- Created `UBC-FRESH/femic-tsa23-instance` public repository.
- Added as submodule under parent FEMIC `external/femic-tsa23-instance`.
- Bootstrapped instance governance surfaces:
  - `README.md` — project overview, quick start, rebuild contract summary.
  - `AGENTS.md` — agent operating notes adapted from parent FEMIC conventions.
  - `ROADMAP.md` — phased roadmap from P108 bootstrap through P116 FreshForge workflow.
  - `CHANGE_LOG.md` — this file.
- Initialized directory structure:
  - `config/` — rebuild spec, TSR overlay, tipsy config placeholders.
  - `docs/` — Sphinx scaffold (conf.py, index.rst).
  - `runbooks/` — operator runbook templates.
  - `workflows/freshforge/` — FreshForge workflow graph definitions.
  - `planning/` — phase planning notes.
- Record of reference borrowing:
  - Structure/layout copied from `femic-tsa29-instance`.
  - Issue/roadmap discipline adapted from `femic-tfl6-instance`.
  - All modelling assumptions deferred to P109+; no TSA23-specific data tracked yet.

## 2026-07-08 - Reconciled P108 bootstrap roadmap status

- Updated `ROADMAP.md` Phase 0 to mark P108.4 and P108.5 complete after parent
  FEMIC issues #300 and #301 were verified closed.
- Extended the Phase 0 range from P108.2-P108.4 to P108.2-P108.5 so the
  instance roadmap matches the parent P108 bootstrap completion state.

## 2026-10-18 — P109 Source discovery and first materialization

- TSR discovery: `femic tsr fetch --tsa 23` cached 18/18 TSA23 TSR PDFs;
  `femic tsr facts-report --tsa 23` reviewed source-layer and THLB candidates
  (17 likely-useful source layers, all from the TSR 2012 Data Package).
  `femic tsr overlay-init` produced `config/tsr/overlay.yaml` with 17 adopted
  source layers (`status: proposed`).
- Source materialization: enabled the Arbutus `arbutus-s3` DataLad remote and
  materialized VRI 2024/2025, SiteProd, and the TSA boundary. VRI 2025 is the
  FEMIC-selected vintage; species composition lives in `SPECIES_CD_1..6` /
  `SPECIES_PCT_1..6` for treed polygons (`BCLCS_LEVEL_2 = 'T'`).
- Instance configuration: added `config/run_profile.tsa23.yaml`,
  `config/seral.tsa23.yaml`, `config/vdyp_fit_policy.yaml`, the canonical
  `config/rebuild.spec.yaml`, and `config/tipsy/tsa23.yaml`. The TIPSY rules are
  per-(leading-species, SI-level) from TSR 2012 Table 21 (regeneration
  assumptions) and Table 22 (genetic worth of non-pine seedlings, columns
  Fdi/Sx/Pli), with FEMIC's L/M/H mapped to TSR poor/medium/good; OAF follows
  Section 6.2.3 (OAF1 auto-derived, OAF2 0.95).
- End-to-end build: `femic run --tsa 23` completed (45 AUs; VDYP7 7.16k under
  Wine). `femic export patchworks --tsa 23` wrote `forestmodel.xml` and
  `fragments.shp` (45 AUs, 102,128 fragments, 136 curves). `ws4 build` and a
  100-year `ws4 simulate` completed on the exported model (168,405 blocks;
  1,037,011 m3 harvested in year 0).
- Managed lane: BatchTIPSY (BTC) was executed on this Linux host under Wine.
  A `xvfb-run wine TIPSYbtc.exe` wrapper was set as `FEMIC_BATCHTIPSY_EXE`
  (wine-mono installed into the prefix), and `femic tipsy run-btc
  data/03_input-tsa23.csv --mode TSR` produced `data/04_output-tsa23.csv`
  (exit 0). `femic tsa post-tipsy --tsa 23` then rebuilt the bundle with
  treated/managed curves (45 AUs, 3,150 curves, 18,041 curve points). Re-export
  and a WS4 build + 100-year simulate ran green; year-0 harvest rose from
  1,037,011 m3 (untreated only) to 1,314,252 m3 with managed curves included.
- FEMIC defects found during the build (to be filed upstream): `pandas<3` pin,
  `plots/` directory not created before `savefig`, `assign_siteprod_from_raster`
  fails on an empty frame, and `--debug-rows` subsets the province-wide VRI
  before TSA/treed filtering.
- Formalized Phase 1 as parent issue #1 with child issues #2-#5 on branch
  `feature/p109-source-discovery-materialization`.

## 2026-11-02 — P123 target semantics and forest-condition card

- Added `reports/tsa23-target-semantics.md`, which interprets the unmet
  10,000,000 CAD route-build target under WS4 P86: a target maximum is a one-sided
  penalty hinge, and the lower weight (1.0) lets fuel cost (weight 10.0) dominate the
  trade-off. The note does not claim the bound is infeasible and does not change the
  target file.
- Published `reports/tsa23-forest-condition-2026.json` and `.md` as a
  `ws4.forest_condition.report.v1` card. It carries the BA-only 23.87 m2/ha indicator,
  the 8.86 m2/ha strict independent RMSE, the 14.9% coverage applicability, and an
  advisory coverage alert. It is `draft` and report-only.
- Added `tests/test_forest_condition_card.py` with five local contract checks.
- A DHI indicator is omitted because the instance has no TSA 23 DHI calculation or
  source; the WS4 P90 DHI fixture is not copied.
- Verification: `python -m pytest tests/test_forest_condition_card.py -q` -> 5 passed;
  `python -m json.tool reports/tsa23-forest-condition-2026.json` -> OK.
- Docs CI compatibility: fixed the malformed definition-list indentation in
  `docs/inv01-tsa23-inventory.rst` that produced a docutils warning. A clean
  `sphinx-build -b html docs _build/html -W` now succeeds.

## 2026-11-02 — P124 TSA 23 BA-only WS4 consumer test

- Added `scripts/verify_ba_pilot_consumer.py` and focused helper tests. The script
  maps the 25 m BA pilot to the compiled TSA 23 fragment grid, adds report-only
  `inventory_ba_*` fields to a copy of `compiled_ft_econ`, validates the copy, and
  runs a one-year 100-block FT simulation.
- Table and raster match at 2,942,755 valid cells (maximum difference 1.9e-6);
  `-9999` is treated as abstention. 2,833,996 cells match a fragment and 108,759
  (3.7%) are outside the fragment grid or on edges.
- The copy has 52,827 matched fragments and 41,719 matched blocks; the matched cell
  area is 177,124.75 ha. Matched BA mean/min/max: 23.95 / 10.73 / 42.01 m2/ha.
- `ws4 validate` passes and the simulation completes. `Simulator.from_dataset` loads
  the fragment fields; the block fields are present in the table but the simulator has
  no separate block table. The consumer reads the fields and ignores them for
  simulation semantics.
- The production dataset and all model values are unchanged. Report:
  `reports/tsa23-ba-consumer-test.md`.
- Verification: `python -m pytest tests/test_verify_ba_pilot_consumer.py -q` -> 4
  passed; ruff clean; clean `sphinx-build -b html docs _build/html -W` succeeds.
