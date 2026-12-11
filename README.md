# Prospective life-cycle assessment of carbon dioxide removal technologies

Reproducible Python and R workflow for comparing the prospective environmental
performance of carbon dioxide removal (CDR) technologies under alternative
future energy-system pathways.

This repository contains the foreground inventories, prospective LCA workflow,
uncertainty analysis, plotting code, frozen publication results, and detailed
provenance needed to reproduce the accompanying manuscript analysis.

> **Licensed data are not included.** The ecoinvent licence does not allow
> ecoinvent database values to be redistributed, so this repository (including
> its history) contains no ecoinvent-derived values: no background impact
> factors, supplier exchanges, dataset documentation or sampled background
> draws. Those files were provided to the journal's reviewers in a confidential
> workbook only. Licensed users regenerate them with scripts 01–04f (see
> [Data and licensing](#data-and-licensing)). A complete database-level rerun
> requires the user's own licensed ecoinvent 3.9.1 cutoff datasets and an
> encryption key for the standard IAM scenarios distributed with `premise`.

> **Correction, 2026-11-16 (functional-unit denominators).** In
> `_Technology Values All.xlsx` (sheet `Use`, column `CO2 Removal (tCO2e)`), the
> enhanced rock weathering and biomass burial rows previously divided by gross removal
> *minus* a static 2020 emission estimate. Both now use gross removal, consistent with
> the functional unit: ERW = 10,907.4 t equilibrium uptake (`'AIST EWR Conference'!T9`);
> biomass burial = 413,370.8 t buried CO2 × 0.9 retained-carbon fraction
> (`'Biomass Burial'!N30*Q36`). All ERW results scale by 0.8786 and all biomass results
> by 1.0616; DAC and mineralization are unchanged. A full rerun of 04 through 07 and
> the figures on 2026-11-16, including `06a_monte_carlo_analysis.py` with the background
> library regenerated from ecoinvent, reproduced every output exactly.

## Study overview

The analysis compares six CDR configurations using a common functional unit:

> **1 metric tonne of gross atmospheric CO₂ removed and durably stored**

Technologies included in the main comparison:

- Biomass Burial
- Carbon Mineralization
- DAC (Electric Grid)
- DAC (Natural Gas)
- DAC (Renewable + Storage)
- Enhanced Rock Weathering

Only carbon dioxide removal is assessed. Fossil post-combustion capture and an
industrial liquid-CO₂ supply for mineralization were evaluated in earlier
drafts and removed, because neither is carbon removal.

The prospective analysis evaluates 2020, 2030, 2040, and 2050 under three
IMAGE pathways implemented with `premise`:

- SSP2-Base (business-as-usual SSP2 baseline without new climate policy,
  roughly 6.5 W m⁻² by 2100, close to RCP6.0; Riahi et al. 2017)
- SSP2-RCP2.6
- SSP2-RCP1.9

The background system uses ecoinvent 3.9.1 cutoff and TRACI 2.1 midpoint
impact methods. The principal climate indicator excludes non-fossil CO₂ from
the characterization factors to prevent biogenic carbon from being counted as
a fossil emission.

## Publication figures

| Figure | File in `Publication/Figures/` | Made with |
|---|---|---|
| 1 System boundaries | `Figure 1 - system boundaries.drawio` (source) and `.png` | Drawn in draw.io and exported by hand. Pathway colors follow Figure 2 (RColorBrewer Set1: DAC #377EB8, biomass #4DAF4A, CMME #FF7F00, ERW #F781BF). |
| 2 Prospective climate impacts | `Figure 2 - Combined Figure with Labels USE.png` | `Plotting/fig2_prospective_trajectories.R`, labels in PowerPoint (`.pptx` alongside) |
| 3 Foreground contributions | `Figure 3 - foreground contribution analysis.png` | `Plotting/fig3_foreground_contributions.R` |
| 4 Sensitivity | `Figure 4 - Sensitivity Figure USE.png` | `Plotting/fig4_tornado_sensitivity.R`, labels in PowerPoint (`.pptx` alongside) |
| 5 Monte Carlo uncertainty | `Figure 5 - Monte Carlo uncertainty.png` | `Plotting/fig5_monte_carlo_violin.R` |
| S Mineralization nickel cases | `Figure S - Carbon mineralization scenarios.png` | `05c_mineralization_scenarios.py` |

### Prospective climate impacts

![Prospective climate impacts](Publication/Figures/Figure%202%20-%20Combined%20Figure%20with%20Labels%20USE.png)

### Foreground contribution analysis

![Foreground contribution analysis](Publication/Figures/Figure%203%20-%20foreground%20contribution%20analysis.png)

### Foreground sensitivity analysis

![Foreground sensitivity analysis](Publication/Figures/Figure%204%20-%20Sensitivity%20Figure%20USE.png)

### Monte Carlo uncertainty analysis

![Monte Carlo uncertainty analysis](Publication/Figures/Figure%205%20-%20Monte%20Carlo%20uncertainty.png)

## Reproducibility levels

The repository supports two reproduction paths.

### 1. Figure-only reproduction

This path regenerates the script-produced versions of Figures 2–5 and the
public Supporting Information workbook (`07`) from the frozen, aggregated result
tables included in the repository, and runs the tests. It does not require an
ecoinvent license, a premise key, or a Brightway database. `bash run_all.sh`
detects that the ecoinvent-derived factors are absent and skips 05a, 05b and
06a; the tests that rebuild the model are skipped for the same reason.

Requirements:

- Python with `matplotlib`
- R with the packages listed in [`R_PACKAGES.txt`](R_PACKAGES.txt)

Run from the repository root:

```bash
bash run_figures.sh
```

Outputs are written to [`Publication/Figures/`](Publication/Figures/).

Figures 2 and 4 received final layout adjustments in PowerPoint. Their editable
PowerPoint sources are included alongside the script-generated PNG and PDF
files so that the final composites remain transparent.

### 2. Full database-level reproduction

This path recreates the Brightway project, imports ecoinvent, generates all 12
prospective databases, extracts background factors, recalculates every
technology, performs sensitivity and Monte Carlo analyses, and regenerates the
figures.

It requires:

- a licensed copy of **ecoinvent 3.9.1 cutoff** in ecoSpold02 format (steps
  01–04f regenerate the ecoinvent-derived files listed under
  [Data and licensing](#data-and-licensing), which 05a, 05b and 06a read);
- access to the standard IAM scenario files distributed with `premise`;
- Python and R environments matching the repository specifications.

## Obtaining a premise scenario key

The standard IAM scenario files used by `premise` are encrypted. The official
[`polca/premise` repository](https://github.com/polca/premise) instructs users
to request an encryption key from the developers by emailing
[`romain.sacchi@psi.ch`](mailto:romain.sacchi@psi.ch).

The key is not included in this repository. After receiving it, store it in a
local `.env` file as described below. Never commit or upload that file.

## Installation

### Python environment

Create the pinned Conda environment:

```bash
conda env create -f environment.yml
conda activate plca-reproduction
```

The 12 prospective databases were generated with **premise 2.2.9**. premise's own
change reports from each database build (2025-07-02, 07-03, 07-08 and 07-24) record
`premise 2.2.9`; see [`data/premise_provenance.csv`](data/premise_provenance.csv).
Earlier drafts that cited premise 2.0.2 were mistaken (bw2calc is 2.0.2).

### R environment

R 4.3.3. The exact package versions used for the figures, with all dependencies,
are pinned in [`renv.lock`](renv.lock) (direct dependencies are listed in
[`R_PACKAGES.txt`](R_PACKAGES.txt)). To install them:

```bash
Rscript -e 'install.packages("renv"); renv::restore(lockfile = "renv.lock")'
```

## Local configuration and credential security

Copy the example environment file:

```bash
cp config.example.env .env
```

Edit `.env` locally:

```dotenv
ECOINVENT_391_PATH=/absolute/path/to/ecoinvent_3.9.1_cutoff_ecoSpold02/datasets
PREMISE_KEY=your-key-provided-by-the-premise-developers
```

The analysis scripts load these values with `python-dotenv`. The repository's
`.gitignore` excludes `.env`, licensed ecoinvent directories, Brightway
databases, caches, and common temporary files.

Before pushing to GitHub, confirm that `.env` is not tracked:

```bash
git status --short
git check-ignore -v .env
```

If a real key has ever been committed, deleting the file is insufficient:
rotate the key and remove it from the repository history before publishing.

## Complete execution order

All paths and scenario settings live in [`config.py`](config.py) and are anchored to
the repository folder, so the scripts can be started from any working directory.

One command runs steps C–E below (and B with `--brightway`), then the tests:

```bash
bash run_all.sh                     # 05a -> 07, figures, tests
bash run_all.sh --brightway         # also re-extract background factors (04a-04f)
bash run_all.sh --force-background  # also regenerate the Monte Carlo background library
```

### A. Create the background databases

```bash
python 01_import_ecoinvent.py
python 02_create_climate_method.py
python 03_generate_premise_databases.py
```

These commands create:

- the `PLCA_Project` Brightway project;
- the `ecoinvent391_cutoff` base database;
- the custom TRACI climate method;
- 12 IMAGE/premise databases covering three pathways and four years.

### B. Extract background factors and constructed services

```bash
python 04a_extract_background_factors.py
python 04b_extract_nickel_factors.py
python 04d_build_co2_transport_storage.py
python 04e_build_renewable_storage.py
python 04f_export_background_metadata.py
```

These scripts extract the ecoinvent-linked TRACI factors, class 1 nickel
factors, CO₂ pipeline transport, injection and storage factors,
renewable-electricity-plus-storage factors, and the background-activity
provenance used by the SI and the Monte Carlo analysis.

### C. Calculate central results and deterministic sensitivity cases

05a and 05b share their model code in [`plca_helpers.py`](plca_helpers.py).

```bash
python 05a_technology_calculations.py
python 05b_sensitivity_calculations.py
python 05c_mineralization_scenarios.py
```

The main carbon-mineralization case uses grid-DAC atmospheric CO₂ and 100%
substitution of class 1 nickel. The 50% and 0% nickel displacement cases are
exported for the Supporting Information.

### D. Run the uncertainty analysis

```bash
python 06a_monte_carlo_analysis.py \
  --iterations 10000 \
  --background-draws 500 \
  --workers 4 \
  --force-background
```

The Monte Carlo analysis combines:

- triangular foreground parameter distributions;
- joint native ecoinvent 3.9.1 background draws;
- deterministic pathway- and year-specific premise central factors;
- sampled CO₂ pipeline distance;
- sampled renewable-storage efficiency and lifetime.

The fixed random seed is `20261103`. The run is deterministic: on 2026-11-16 a
from-scratch run (`--force-background`, 4 workers) regenerated a background
library byte-identical to the published one and reproduced every Monte Carlo
output to floating-point precision (about 6 minutes for the background draws on
an Apple-silicon Mac). Without `--force-background`, 06a reuses a local
`outputs/monte_carlo_analysis/native_background_library.csv.gz` if one exists.
That library is ecoinvent-derived and not distributed, so a licensed user's
first run needs `--force-background`. `python validate_package.py`
checks the 2020 SSP2-RCP2.6 medians against the frozen values.

### E. Generate figures, build the Supporting Information, and validate

```bash
python 06b_erw_timing_sensitivity.py
python 07_build_supporting_information.py
bash run_figures.sh
python validate_package.py
```

`06b` rescales the 2020 SSP2-RCP2.6 ERW Monte Carlo draws to tonnes actually
removed after 5–100 years for three weathering rates (SI ERW timing table).

For a faster Monte Carlo test before the publication run:

```bash
python 06a_monte_carlo_analysis.py \
  --iterations 1000 \
  --background-draws 50 \
  --workers 4
```

## Workflow map

```text
Licensed ecoinvent 3.9.1 cutoff
              │
              ▼
01   Import base database
02   Custom TRACI climate method (no non-fossil CO₂)
03   Generate 12 IMAGE/premise databases (premise 2.2.9)
              │
              ▼
04a  Background TRACI factors per unit input
04b  + class 1 nickel factors
04d  CO₂ 200 km pipeline, injection and storage (no initial compression)
04e  PV + LFP storage electricity
04f  Background-activity provenance
              │
              ▼
05a  Central results ──────────── Figure 2, Figure 3
05b  ±20% sensitivity ─────────── Figure 4
05c  Mineralization SI cases ──── Figure S
06a  Monte Carlo ──────────────── Figure 5
06b  ERW timing cases
              │
              ▼
07   Supporting Information workbook
```

## Repository structure

```text
.
├── 01–03_*.py                        Brightway project, climate method, premise databases
├── 04a, 04b, 04d–04f_*.py            Background factors, constructed services, provenance
├── 05a–05c_*.py                      Deterministic results, sensitivity, mineralization SI cases
├── 06a/06b_*.py                      Monte Carlo and ERW timing
├── 07_build_supporting_information.py SI workbook from outputs
├── config.py                         Paths and settings shared by every script
├── plca_helpers.py                   Model code shared by 05a and 05b
├── tests/                            pytest checks (python -m pytest)
├── _Technology Values All.xlsx       Foreground inventory workbook
├── data/                             Literature-comparison sheet, background identifiers, premise provenance
├── Plotting/                          Figure scripts (fig2–fig5) and aggregated plot data
├── export/                            Constructed factors and scenario exports
├── outputs/                           Monte Carlo inputs and frozen results
├── Publication/Figures/              Final figures and editable composites
├── environment.yml                   Python environment specification
├── R_PACKAGES.txt                    R dependency versions
├── config.example.env                Local configuration template
├── run_all.sh                        Whole pipeline (05a -> 07, figures, tests)
├── run_figures.sh                    Figure-only reproduction entry point
├── renv.lock                         Pinned R package versions
├── validate_package.py               Structural validation checks
├── FILE_MANIFEST.tsv                 File inventory and byte counts
├── SHA256SUMS.txt                     Integrity checksums
└── REPRODUCIBILITY_WORKFLOW.md        Detailed audit and dependency guide
```

## Key methodological assumptions

- Functional unit: 1 t gross atmospheric CO₂ removed and durably stored.
- Background database: ecoinvent 3.9.1 cutoff.
- Prospective framework: IMAGE scenarios implemented through `premise`.
- Geographic framing: U.S.-specific foreground study with global or regional
  ecoinvent datasets where a U.S.-specific dataset was unavailable.
- DAC transport and storage: 200 km dense-phase pipeline, booster, injection
  and geological storage. Initial compression is not added because Keith et
  al. (2018) deliver CO₂ at 15 MPa (decision 42).
- DAC energy: 5.25 GJ natural gas (LHV) and 366 kWh electricity per t
  atmospheric CO₂ captured (Keith et al. 2018). The gas is linked to ecoinvent
  furnace heat at 0.967 MJ heat per MJ gas, and 0.316 t of combustion CO₂ per t
  is co-captured (decision 43).
- Biomass burial: the feedstock is a perennial grass represented by the ecoinvent
  `miscanthus production` activity (per kg dry matter), chosen because ecoinvent
  has a cultivation dataset for it. The carbon fraction (0.451) is the mean of the
  measured miscanthus (0.445) and lowland switchgrass (0.457) values, which bound
  its Monte Carlo range (decision 41).
- Natural-gas DAC: combustion CO₂ captured within the DAC plant; total stored
  CO₂ therefore exceeds the gross atmospheric CO₂ captured.
- Renewable DAC: U.S.-SERC PV with LFP battery storage supplying the full
  daily load (best-case annual energy balance; no curtailment), while retaining
  natural-gas process heat. This is a best case: curtailment,
  multi-day and seasonal shortfalls, backup supply and storage balance-of-system
  are not modeled (decision 36).
- Carbon mineralization CO₂ source: grid-DAC in the primary case.
- Carbon mineralization coproduct: system-expansion credit for displaced
  `market for nickel, class 1` production.
- Foreground sensitivity: one-at-a-time ±20% perturbations.
- Uncertainty: 10,000 combined Monte Carlo iterations with 5th–95th percentile
  reporting.

## Data and licensing

### Included

- foreground inventory workbook;
- approved foreground uncertainty ranges;
- aggregated results of the study's own product systems (TRACI results,
  contributions, sensitivity, Monte Carlo results and draws);
- identifiers of every linked background activity (names, reference products,
  geographies, units, ecoinvent UUIDs and the premise scenario mapping) in
  `data/background_identifiers/`;
- the public Supporting Information workbook;
- publication figures and editable composite files.

### Not included: ecoinvent-derived values

The ecoinvent licence allows publishing LCIA results of one's own product systems
but not disaggregated database values. These files are therefore git-ignored,
were never part of the public history, and exist only on the licensed analysis
machine. They were provided to the reviewers of the manuscript in a confidential
workbook (`Publication/Limb et al - Reviewer-Only Background Data
(Confidential).xlsx`, written by 07 when the files are present; not
redistributed). Licensed users regenerate them as follows:

| File | Contents | Regenerate with |
|---|---|---|
| `data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx` | TRACI factors per unit of each background input, 13 databases | 04a, 04b |
| `export/background_activity_metadata/` | activity metadata, impact factors, supplier exchanges, dataset documentation | 04b, 04f |
| `export/co2_transport_storage_traci.csv` | CO₂ transport and storage factors | 04d |
| `export/co2_transport_storage_stages.csv` | CO₂ transport and storage GWP by stage (read by 06a) | 04d |
| `export/renewable_storage_traci.csv`, `export/renewable_storage_components_gwp.csv` | PV with LFP storage factors | 04e |
| `Plotting/plot_long_traci_by_input.xlsx` | background factors per input (reference copy) | 05a |
| `outputs/monte_carlo_analysis/native_background_library.csv.gz`, `cts_distance_factors.csv` | native ecoinvent Monte Carlo draws and CTS distance factors | 06a `--force-background` |

In `_Technology Values All.xlsx`, the old 'EcoInvent TRACI GWP Values' rows on the
source sheets (and the 'GWP Totals' formulas built on them) are left blank for the
same reason. The model reads only the 'Use' sheet and the foreground quantities, so
every result is unaffected.

Also not included: raw ecoinvent ecoSpold datasets, Brightway database files
and caches, premise encryption keys, local `.env` files, and copyrighted
literature PDFs.

## Validation

The packaged figure workflow and structural validator were run successfully
before archive creation. `validate_package.py` checks, among other things:

- the presence of all required frozen result files;
- the six main CDR configurations;
- the expected four years and SSP2-RCP2.6 contribution cases;
- 10,000 Monte Carlo draws per main technology;
- the fixed random seed and uncertainty metadata;
- the frozen 2020 SSP2-RCP2.6 Monte Carlo medians (0.001 kg tolerance).

Unit tests (functional-unit denominators, model helpers, frozen results, SI
builder) run with:

```bash
python -m pytest -q
```

The public archive also includes [`SHA256SUMS.txt`](SHA256SUMS.txt) for file
integrity checking.

## Detailed documentation

See [`REPRODUCIBILITY_WORKFLOW.md`](REPRODUCIBILITY_WORKFLOW.md) for:

- the complete source and output manifest;
- dependency relationships;
- expected intermediate files;
- licensing review items;
- known reproducibility gaps;
- publication-release checklist.

## Citation

If you use this repository, cite the accompanying manuscript and this archived
release:

Limb, B. J.; Rustandi, R. A.; Morimoto, S.; Ghaderi, S.; Zhang, W.; Quinn, J. C.
Prospective life cycle assessment of four carbon dioxide removal pathways: code
and data (v1.0.0). Zenodo, 2026.
[doi:10.5281/zenodo.25099618](https://doi.org/10.5281/zenodo.25099618)

The manuscript is under review at *Environmental Science & Technology*; its
citation will be added here after publication.

The prospective background databases were generated with `premise`. Please
also cite the `premise` software and its associated scientific publication as
requested by the [`premise` developers](https://github.com/polca/premise).

## Acknowledgments

This workflow builds on:

- [Brightway](https://docs.brightway.dev/)
- [premise](https://github.com/polca/premise)
- [ecoinvent](https://ecoinvent.org/)
- [TRACI](https://www.epa.gov/chemical-research/tool-reduction-and-assessment-chemicals-and-other-environmental-impacts-traci)

## References

| Source | Used for | Where in code |
|---|---|---|
| Wernet, G. et al. (2016). The ecoinvent database version 3 (part I). *Int. J. LCA* 21, 1218–1230. [doi:10.1007/s11367-016-1087-8](https://doi.org/10.1007/s11367-016-1087-8) | Background database (ecoinvent 3.9.1 cutoff) | 01, 04a–04f |
| Mutel, C. (2017). Brightway: an open source framework for life cycle assessment. *JOSS* 2, 236. [doi:10.21105/joss.00236](https://doi.org/10.21105/joss.00236) | LCA calculations | 01–04f, 06a |
| Sacchi, R. et al. (2022). premise. *Renew. Sustain. Energy Rev.* 160, 112311. [doi:10.1016/j.rser.2022.112311](https://doi.org/10.1016/j.rser.2022.112311) | Prospective databases (premise 2.2.9, IMAGE) | 03 |
| Bare, J. (2011). TRACI 2.0. *Clean Technol. Environ. Policy* 13, 687–696. [doi:10.1007/s10098-010-0338-9](https://doi.org/10.1007/s10098-010-0338-9) | Impact assessment (TRACI 2.1 midpoints) | 02, 04a–04e |
| Keith, D. W. et al. (2018). A process for capturing CO₂ from the atmosphere. *Joule* 2, 1573–1594. [doi:10.1016/j.joule.2018.05.006](https://doi.org/10.1016/j.joule.2018.05.006) | DAC energy: 5.25 GJ gas (LHV) + 366 kWh per t CO₂, CO₂ delivered at 15 MPa | `_Technology Values All.xlsx` (DAC sheets), 07 |
| Nöhl, J. et al. (2025). Onshore dense-phase CO₂ pipeline inventory (10 Mt/yr), supplementary data. | 150 km pipeline extension | 04d |
| NREL (2024). Annual Technology Baseline, utility-scale battery storage. | 85% round-trip efficiency, 15-yr life, 1 cycle/day | 04e, 06a |
| Ghaderi, S. et al. (2026). Integrated green mechano-chemical assisted recovery of nickel with carbon mineralization of olivine. *Minerals Engineering*. [doi:10.1016/j.mineng.2026.110230](https://doi.org/10.1016/j.mineng.2026.110230) | Mineralization inventory, 2.32 kg Ni per t olivine | `_Technology Values All.xlsx`, plca_helpers, 06a |
| Sanchez, D. L. et al. (2025). *RSC Sustainability* 3, 1424–1433. [doi:10.1039/D4SU00552J](https://doi.org/10.1039/D4SU00552J) | "CO₂ removal efficiency" metric | 07 |

Sources for each foreground inventory value are on the source sheets of
`_Technology Values All.xlsx` and in the SI.

## Release status

This repository is a reproducibility package that accompanies the manuscript
resubmission. Version 1.0.0 was archived on Zenodo on 2026-12-11
([doi:10.5281/zenodo.25099618](https://doi.org/10.5281/zenodo.25099618)). The
premise version (2.2.9) and the licenses (MIT code, CC BY 4.0 data) are settled,
and ecoinvent-derived files are not published (decision 37).
