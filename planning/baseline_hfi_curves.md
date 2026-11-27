# Baseline HFI curves per TSA23 analysis unit

Status: implemented; curves generated for all 45 AUs at p90 weather.
Date: 2026-11-27.
Scripts: `scripts/build_au_attribute_curves.py`, `scripts/baseline_hfi_curves.py`.
Tests: `tests/test_baseline_hfi_curves.py` (25 passing).

## The question

Chapter 2 needs a baseline head-fire-intensity (HFI) curve per TSA23 analysis
unit: HFI against stand age for an untreated stand, so the estate model can value
a fuel treatment as the difference between treated and baseline curves over time.

The method is the one specified in the 2026-11 Basecamp thread:

1. Take the stand attributes that form the input vector of the HFI function.
2. Find the age `a_ss` at which that vector first reaches an approximately steady
   state.
3. Compute `HFI_ss = HFI(a_ss)` and hold HFI constant past it.
4. Assume HFI = 0 at age 0 and connect `(0, 0)` to `(a_ss, HFI_ss)` with a step
   function. FBP returns integer kW/m, so the straight line is approximated by
   `HFI_ss + 1` equal-age, unit-height steps.

## Why the input vector is (CFL, SFC, CBH)

The first attempt fitted HFI against height and crown closure and produced a flat
curve. That is not a fitting failure: **FBP head-fire intensity is invariant to
crown closure for every fuel type in TSA23** (measured: CC 1% and CC 95% both give
2972 kW/m for C7 at p90). Crown closure enters only the C6 branch of
`cffdrs/rate_of_spread.py`, and TSA23 carries C2/C3/C7/M2 with no C6.

HFI responds to crown base height, and more strongly to crown fuel load and
surface fuel consumption:

| lever (C7, CC 45, p90) | range | HFI range (kW/m) | response |
| --- | --- | --- | ---: |
| CBH | 0.1 - 18 m | 3103 - 2845 | -8% |
| CFL | 0.2 - 1.8 kg/m2 | 2895 - 3301 | +14% |
| SFC | 0.5 - 3.0 kg/m2 | `test_hfi_responds_to_surface_fuel_consumption` | +5% or more |

CFL matters more for other types: C2 goes 12,990 -> 19,640 kW/m (+51%) over the
same CFL range.

So the age-bearing variables are made explicit rather than inherited from height.

## What was implemented

### 1. Density and diameter carried through the TIPSY extract

The instance's `data/tipsy_curves_tsa23.csv` has `DBHq` and `TPH` null in all
1,620 rows, because the BatchTIPSY run was made without an indicator bank. BTC
supports them; the run is cheap (16 s):

```bash
femic tipsy run-btc data/03_input-tsa23.csv --mode TSR \
    --indicator-bank stand-structure-basic --copy-install \
    --output-csv runtime/tipsy/04_output-tsa23_struct.csv
```

That produced 469 columns including `SPH000_<age>`, `DBHg000_<age>` and
`BasalArea000_<age>`. `scripts/build_au_attribute_curves.py` turns it into
`runtime/fire/au_attribute_curves.csv`: 1,620 rows, 45 AUs, ages 0-350,
**zero nulls** in `sph`, `dbh_cm` and `ba_m2ha`.

### 2. SFC(a) and CFL(a) instead of fuel-type defaults

`cffdrs` computes SFC internally and offers no override, so the script evaluates
the same FBP equations through `_hfi_with_sfc`, which takes an explicit SFC. A
parity test asserts this path reproduces `fbp()` exactly (rel 1e-9) when the FBP
default SFC is supplied, so the custom path cannot drift from the reference.

- **SFC(a) = SFC_mature(fuel type, FFMC, BUI) x (1 - exp(-age / tau))**
  Surface fuel accumulates from litterfall and decays, with `tau = 20 yr` by
  default (`--sfc-tau`). The mature value is FBP's own surface fuel consumption,
  so moisture dependence stays with FBP and only the age scaling is ours.
- **CFL(a) = CFL_mature(fuel type) x (BA(a) / BA_ref) ^ exponent**
  Crown fuel load in kg/m2, anchored to the FBP tabular default (Table 7,
  FCFDG 1992), scaled by basal area against a cohort-wide reference
  (`BA_ref = 30.2 m2/ha`, the median of each AU's maximum basal area).
  `exponent = 1` by default (`--cfl-exponent`). Held in `(0, 2]` because
  `cffdrs` silently replaces anything outside that range with the default.

  The reference matters. Normalising each AU by its *own* maximum (an earlier
  version, still available as `--cfl-ba-reference au-max`) makes every AU of a
  fuel type converge on the tabular value, so the curves collapse to one curve
  per fuel type: HFI spread within a type was 1.4-2.9% while basal area varied by
  50-160%, and the HFI-BA correlation had no consistent sign (-0.64 to +0.69).
  Against the cohort reference, HFI spread is 4.7-24% and the correlation is
  0.97-1.00 within every fuel type.
- **CBH(a) = max(0.1, 0.15 x height(a))**

### 3. Steady state chosen on HFI response

`--steady-on hfi` (default) finds the first age after which HFI stays within
`--hfi-tolerance` (default 2%) of its value at the last modelled age.
`--steady-on attributes` keeps the earlier structural definition for comparison.

The choice matters, so it is reported rather than buried:

| HFI tolerance | median `a_ss` (yr) | min | max |
| --- | ---: | ---: | ---: |
| 0.2% | 330 | 180 | 340 |
| 0.5% | 280 | 120 | 320 |
| 1% | 140 | 90 | 290 |
| **2% (default)** | **110** | **80** | **210** |
| 5% | 80 | 70 | 120 |
| 10% | 70 | 60 | 90 |

### 4. Ramp shape fitted, not assumed straight

The step curve connects `(0, 0)` to `(a_ss, HFI_ss)` in unit-height steps. The
original construction used equal age lengths, i.e. a straight line. The raw curve
is convex, because surface fuel accumulates exponentially, so the straight ramp
cut under it badly. The default is now a **normalised saturating ramp**:

```
shape(a) = (1 - exp(-a/tau_hfi)) / (1 - exp(-a_ss/tau_hfi))
HFI_step(a) = ceil(HFI_ss * shape(a))          # 1 kW/m steps of unequal age length
```

Normalising keeps the anchor: the ramp lands exactly on `HFI_ss` at `a_ss`.
`tau_hfi` is fitted per AU by least-squares (golden-section on log tau) against
the raw FBP curve over `0 < age <= a_ss`, and both `tau` and the fit `R2` are
written to the summary. `--ramp linear` reproduces the straight-line variant.

Fitted timescales and fit quality (45 AUs, p90):

| fuel type | median `tau_hfi` (yr) | median `R2` | `R2` range |
| --- | ---: | ---: | --- |
| C2 | 27.7 | 0.998 | 0.979-1.000 |
| C3 | 31.6 | 0.997 | 0.979-1.000 |
| C7 | 24.4 | 0.999 | 0.986-1.000 |
| M2 | 25.0 | 1.000 | 0.996-1.000 |

The fitted timescales sit near the 20 yr surface-fuel accumulation constant used
for `SFC(a)`, which is a useful internal consistency check: the ramp is recovering
the accumulation dynamics rather than an arbitrary shape.

Step-versus-raw error, median across 45 AUs:

| metric | linear ramp | saturating ramp |
| --- | ---: | ---: |
| age 20 | -65% | -1% |
| age 50 | -44% | +1% |
| worst point | -72% | -5% |
| mean absolute percentage error | 37.7% | **1.1%** |

## Results (p90 weather, 45 AUs)

| fuel type | AUs | median `a_ss` (yr) | `a_ss` range | `HFI_ss` median (kW/m) | `HFI_ss` range |
| --- | ---: | ---: | --- | ---: | --- |
| C2 (spruce/balsam) | 13 | 110 | 80-170 | 48,077 | 46,967-52,634 |
| C3 (pine) | 13 | 110 | 90-210 | 36,541 | 32,865-40,752 |
| C7 (Douglas-fir) | 12 | 105 | 80-120 | 10,642 | 10,369-10,860 |
| M2 (mixedwood) | 7 | 90 | 90-150 | 16,554 | 15,882-16,678 |

Example trajectory, AU 2301000 (IDF_FDI, C7):

| age | height (m) | BA (m2/ha) | CFL (kg/m2) | SFC (kg/m2) | HFI raw | HFI step |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0.0 | 0.0 | 0.001 | 0.000 | 0 | 0 |
| 20 | 4.8 | 0.4 | 0.007 | 2.018 | 6,073 | 5,955 |
| 60 | 14.8 | 8.7 | 0.144 | 3.034 | 9,486 | 9,609 |
| 120 | 22.2 | 18.7 | 0.310 | 3.185 | 10,369 | 10,369 |
| 350 | 27.7 | 22.0 | 0.364 | 3.193 | 10,523 | 10,369 |

Every AU now has a monotone rising HFI curve that plateaus, instead of the
near-flat curve produced by height and crown closure alone.

The step curve now follows the raw curve closely (MAPE 1.1%, worst point -5%);
the straight-line variant it replaced is kept for comparison and is off by 38% on
average. See section 4 above for the construction and the fit statistics.

## Caveats

- **Fuel type is constant over age.** A 2 m stand carries the mature AU fuel type
  (C7, C2, ...), which is why HFI is already thousands of kW/m by age 10. FBP
  defines no seral fuel types for C2/C7/M2; only pine has C5/C4/C3. A seral fuel
  typing is the obvious next refinement and would mainly change young-stand SFC.
- **`tau = 20 yr` for surface-fuel accumulation, and `exponent = 1` for the CFL
  scaling, are assumptions**, not calibrated values. They are the parameters to own
  for a sensitivity run; both are CLI options. (The ramp's `tau_hfi` is *fitted*,
  not assumed, and its value is reported per AU.)
- **The CFL basal-area anchor is a modelling choice.** The default
  (`cohort-median`, BA_ref = 30.2 m2/ha) is the only variant that produces genuinely
  per-AU curves; `--cfl-ba-reference au-max` reproduces the earlier collapsed
  variant for comparison. Neither is calibrated against measured crown biomass.
- **`cbh = 0.15 x height`** is inherited from `fbp_stand_curves.py` with no
  provenance yet.
- **p90 weather only.** HFI magnitudes are large because p90 is an extreme
  fire-weather day; the proposal's stated focus is the relative accuracy between
  curves, not the absolute value.
- The `cffdrs` path uses private helpers (`_rate_of_spread_extended`,
  `_total_fuel_consumption`). The parity test is what makes that safe; if cffdrs
  changes, the test fails first.
- These curves supersede the `hfi` column of `fbp_stand_curves.csv` for the
  baseline question. `add_cfb_feature.py` and the spread model still read the old
  table and are unchanged by this work.

## Reproduce

```bash
python scripts/build_au_attribute_curves.py --out runtime/fire/au_attribute_curves.csv
python scripts/baseline_hfi_curves.py --scenario p90 --steady-on hfi \
    --out runtime/fire/baseline_hfi_curves.csv \
    --summary runtime/fire/baseline_hfi_summary.csv \
    --plot runtime/fire/baseline_hfi_curves.png
# comparison: the straight-line ramp that the saturating fit replaced
python scripts/baseline_hfi_curves.py --scenario p90 --ramp linear \
    --out runtime/fire/baseline_hfi_curves_linear.csv \
    --summary runtime/fire/baseline_hfi_summary_linear.csv
python -m pytest tests/test_baseline_hfi_curves.py -q
```
