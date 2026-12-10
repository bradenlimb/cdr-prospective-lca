# Reproducibility workflow and open-repository manifest

## Status

> **Update 2026-11-16.** Most cleanup items below are done: the repository is in
> git, runs as shipped (`config.py`), and a full rerun on the analysis Mac
> reproduced every output exactly. Scripts were renumbered in run order
> (01–07; see README "Complete execution order", which is authoritative).
> Remaining release items: making the repository public and the Zenodo DOI.
>
> **Update 2026-11-19 (decision 37, closes Q5).** ecoinvent-derived files are not
> published. They are git-ignored, removed from the public history, and given to
> reviewers in a confidential workbook written by 07. README "Data and licensing"
> lists them and the scripts that regenerate them. Sections 4 and the licensing
> check below are kept as the audit record.
>
> **Update 2026-11-19 (decisions 39 and 40).** Fossil post-combustion capture
> (PCCC) and the industrial liquid-CO₂ mineralization case were removed from the
> study, the SI and the code (04c is deleted; 'Natural Gas Turbine' and 'Liquid CO2'
> are no longer linked inputs, leaving 21). No CDR result changed. Figure 1 is now
> drawn in draw.io (`Publication/Figures/Figure 1 - system boundaries.drawio`) and
> exported by hand; `Plotting/fig1_system_boundaries.py` was retired. Sections below that describe the
> original working directory are kept as the audit record.

This document maps the current prospective LCA workflow and identifies the files required to publish a transparent, reproducible code and data repository.

**Do not publish the current working directory unchanged.** The scientific dependency chain is identifiable, but the current folder still contains test configurations, a hard-coded premise credential, licensed ecoinvent files, obsolete outputs, temporary files, absolute local paths, and manually finished figures.

The target public repository should support two levels of reproduction:

1. **Figure and table reproduction without an ecoinvent license** using frozen, distributable derived results.
2. **Full LCA reproduction from licensed source data** for users who have their own ecoinvent 3.9.1 cutoff license and premise access.

## Scientific configuration to lock

- Brightway project: `PLCA_Project`
- Base database: `ecoinvent391_cutoff`
- ecoinvent version: **3.9.1 cutoff**
- Prospective model: **IMAGE through premise**
- Pathways:
  - `SSP2-Base`
  - `SSP2-RCP26`
  - `SSP2-RCP19`
- Years:
  - 2020
  - 2030
  - 2040
  - 2050
- LCIA: TRACI 2.1 midpoint methods
- Custom climate method: TRACI GWP100 excluding non-fossil CO₂
- Functional unit: **1 metric tonne gross atmospheric CO₂ removed and durably stored**
- Main CDR configurations:
  - Biomass Burial
  - Carbon Mineralization
  - DAC (Electric Grid)
  - DAC (Natural Gas)
  - DAC (Renewable + Storage)
  - Enhanced Rock Weathering
- PCCC: removed from the study (not CDR; decision 39)
- Primary carbon-mineralization case:
  - grid-DAC atmospheric CO₂ supply;
  - substitution-based system expansion;
  - 100% displacement of `market for nickel, class 1`;
  - 50% and 0% displacement retained as SI cases.

## Current software versions observed

The current `plca` environment contains:

- Python environment audited: local Conda environment named `plca`
- Python 3.11 family environment
- `brightway2==2.4.7`
- `bw2data==4.4.4`
- `bw2calc==2.0.2`
- `bw2io==0.9.9`
- `premise==2.2.9`
- `pandas==2.2.3`
- `numpy==1.26.4`
- `openpyxl==3.1.5`
- `matplotlib==3.7.1`
- `IPython==8.30.0`
- `tqdm==4.67.1`
- `peewee==3.17.6` (bw2data 4.4.4 does not work with peewee 4)

`bw2data`, `bw2calc`, `bw2io` and `premise` were installed from PyPI on top of the
conda `brightway2` metapackage; `environment.yml` does the same in its `pip:` section.

Observed R packages include:

- `readxl==1.4.3`
- `ggplot2==3.5.2`
- `dplyr==1.1.4`
- `RColorBrewer==1.1.3`
- `patchwork==1.2.0`
- `magick==2.8.7`
- `tibble==3.2.1`
- `tidyr==1.3.1`
- `stringr==1.5.1`
- `forcats==1.0.0`
- `cowplot==1.1.3`
- `scales==1.3.0`
- `readr==2.1.5`

### premise version (resolved 2026-11-16)

The 12 prospective databases were generated with **premise 2.2.9**. All four
premise change reports written during the database builds (2025-07-02, 07-03,
07-08, 07-24) record `Library version 2.2.9`, premise 2.2.9 is the only premise
installed on the analysis machine (pip, 2025-06-17), and the databases'
Brightway timestamps match the report dates. See `data/premise_provenance.csv`.
The manuscript's earlier "premise 2.0.2" was an error (bw2calc is 2.0.2).

# Files to include in the public repository

## 1. Core Python source files

These scripts constitute the main computational chain and should be included after the cleanup items below are completed.

### Brightway and prospective database setup

- `01_import_ecoinvent.py`
  - Imports licensed ecoinvent cutoff ecoSpold datasets into Brightway.
  - Must be changed back from the active 3.12 test configuration to ecoinvent 3.9.1.
- `02_create_climate_method.py`
  - Creates the TRACI climate method excluding non-fossil CO₂.
- `03_generate_premise_databases.py`
  - Creates the 12 IMAGE/premise scenario-year databases.
  - Must be changed back from the active 3.12/3.11 test configuration to 3.9.1.
  - Must read the premise key from an environment variable rather than source code.

### Background LCIA factor extraction

- `04a_extract_background_factors.py`
  - Intended to extract all background TRACI factors.
  - Must be refactored before publication; the current active configuration extracts only a small combustion subset.
- `04b_extract_nickel_factors.py`
  - Adds the prospective `market for nickel, class 1` factors and exports nickel metadata.
- `04f_export_background_metadata.py`
  - Exports activity names, reference products, locations, UUIDs, suppliers, documentation, and impact factors.
- `04d_build_co2_transport_storage.py`
  - Builds the 200 km pipeline transport, injection and storage factors (premise activity without its initial compression, decision 42) and a per-stage GWP table.
- `04e_build_renewable_storage.py`
  - Builds the PV-plus-LFP-storage electricity factors and assumptions.

### Technology calculations

- `05a_technology_calculations.py`
  - Runs the deterministic technology calculations.
  - Generates the central result and contribution tables used by Figures 2 and 3.
- `05b_sensitivity_calculations.py`
  - Generates the ±20% foreground sensitivity cases used by Figure 4.
- `05c_mineralization_scenarios.py`
  - Exports the 100%, 50%, and 0% nickel displacement cases.
- `06a_monte_carlo_analysis.py`
  - Runs the approved 10,000-iteration combined foreground/background uncertainty analysis.
  - Generates the Monte Carlo summary, convergence checks, draw file, metadata, and intermediate figures.

## 2. Plotting source files

Include:

- `Plotting/fig2_prospective_trajectories.R`
  - Generates the prospective GWP trajectories underlying Figure 2.
- `Plotting/fig3_foreground_contributions.R`
  - Generates Figure 3, the foreground contribution analysis.
- `Plotting/fig4_tornado_sensitivity.R`
  - Generates the normalized Figure 4 tornado plot and editable panel files.
- `Plotting/fig5_monte_carlo_violin.R`
  - Generates Figure 5 from the 2020 SSP2-RCP2.6 Monte Carlo draws.
- `Publication/Figures/Figure 1 - system boundaries.drawio`
  - Figure 1 source, drawn in draw.io and exported by hand (no script).

Optional/legacy plotting scripts should be moved to an archive or omitted from the release:

- `Plotting/03a_tornado_plot_file_generator.py`
  - Not required by the current Figure 4 script, which reads the sensitivity workbook directly.
- `Plotting/05_revised_manuscript_figures.R`
  - Earlier combined plotting workflow; retain only if it is intentionally supported and produces a documented output.
- `Plotting ACLCA/`
  - Separate or legacy ACLCA work; omit unless it is described as an independent analysis.

## 3. Foreground source data to include

### Required computational input

- `_Technology Values All.xlsx`
  - Contains the foreground inventories and calculation sheets for DAC, carbon mineralization, biomass burial, and ERW (older PCCC sheets remain for provenance but are not modeled).
  - At minimum retain the `Use` sheet and the source calculation sheets needed to derive it.
  - Before release, remove obsolete sheets if they are not needed and document every retained sheet.
  - Check for external workbook links and replace them with documented internal values or source files.

### Required uncertainty specification

- `outputs/monte_carlo_parameter_approval/Monte_Carlo_Parameter_Ranges.xlsx`
  - Records approved foreground ranges, discrete cases, rationale, and Monte Carlo decisions.
  - Move to a stable source-data path such as `data/foreground/monte_carlo_parameter_ranges.xlsx`.

### Required source-assumption tables

The following information is currently embedded in code and should also be exported to transparent CSV files under `data/assumptions/`:

- CO₂ pipeline inventory per tonne-kilometre from Nöhl et al. (2025):
  - electricity;
  - reinforcing steel;
  - pipe drawing;
  - sand;
  - pump;
  - leakage.
- Renewable storage assumptions:
  - PV activity selector;
  - battery activity selector;
  - storage supplies the full daily load (best-case annual energy balance; no curtailment);
  - 85% central round-trip efficiency;
  - 15-year central lifetime;
  - one cycle per day;
  - battery mass and capacity.
- Natural-gas combustion CO₂ factor:
  - `0.0622222222222222 kg CO₂/MJ` of furnace heat.
- DAC gas to heat conversion (decision 43):
  - `1 / (0.028727445 m³/MJ × 36 MJ/m³) = 0.967 MJ heat per MJ gas`.
- Nickel yield:
  - `2.32 kg Ni/t olivine` central value.

Do not redistribute copyrighted papers or supplementary files unless their licenses allow it. Cite the Nöhl study and publish only the numeric input table and derivation needed for the model.

## 4. Derived data to include for figure-only reproduction

These files allow users to recreate the figures without an ecoinvent license. Include frozen copies in a `results/` or `data/derived/` directory, subject to an ecoinvent licensing review.

- `Plotting/plot_long_traci_by_tech.xlsx`
- `Plotting/lci_contributions_long.csv`
- `Plotting/plot_long_traci_by_tech_sensistivity.xlsx`
  - Correct the filename typo to `plot_long_traci_by_tech_sensitivity.xlsx` and update all scripts.
- `Plotting/plot_long_traci_by_input.xlsx`
- `outputs/monte_carlo_analysis/monte_carlo_draws_2020_rcp26.csv.gz`
- `outputs/monte_carlo_analysis/monte_carlo_summary.csv`
- `outputs/monte_carlo_analysis/monte_carlo_convergence.csv`
- `outputs/monte_carlo_analysis/cts_distance_factors.csv`
- `outputs/monte_carlo_analysis/monte_carlo_metadata.json`
- `export/carbon_mineralization_scenarios.json`
- `export/renewable_storage_assumptions.csv`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 4 - plotted sensitivity values.csv`

### Licensing check

Before publishing activity-specific LCIA factors or sampled background libraries, confirm that the proposed files comply with the ecoinvent license. In particular, review:

- `Brightway_TRACI-Raw_full_technologies_use.xlsx`
- `outputs/monte_carlo_analysis/native_background_library.csv.gz`
- `export/background_activity_metadata/all_background_metadata.json`
- `Publication/V1.5 ES&T Feedback/SI - ecoinvent 3.9.1 background activities.xlsx`

These contain activity-level derived information. They are not raw ecoSpold datasets, but their redistribution should still be checked against the applicable ecoinvent terms.

If they cannot be distributed, provide:

- scripts that regenerate them for licensed users;
- non-sensitive aggregated technology results for figure reproduction; and
- activity names, reference products, locations, and UUIDs to support user-side linking.

## 5. Final results and figures to include

Include the final publication figures as frozen outputs:

- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 1 - system boundaries.png`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 1 - system boundaries.pdf`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 1 - system boundaries.svg`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 2 - Combined Figure with Labels USE.png`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 3 - foreground contribution analysis.png`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 3 - foreground contribution analysis.pdf`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 4 - Sensitivity Figure USE.png`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 5 - Monte Carlo uncertainty.png`
- `Publication/V1.5 ES&T Feedback/Figures Revised/Figure 5 - Monte Carlo uncertainty.pdf`

### Manual post-processing disclosure

The exact final versions of Figures 2 and 4 currently contain manual PowerPoint finishing:

- Figure 2 source: `Figure 2 - Combined Figure with Labels.pptx`
- Figure 4 source: `Figure 4 - Sensitivity Figure.pptx`

For exact figure reproducibility, choose one of the following before publication:

1. Modify the R scripts so they generate the final `USE.png` files exactly; **preferred**.
2. Include the editable PowerPoint source files and document every manual assembly/export step.

Do not claim that the exact final figures are generated entirely by R unless the manual steps are removed.

## 6. Supporting Information outputs

Include as frozen publication outputs:

- `Publication/V1.5 ES&T Feedback/Limb et al - Supplementary Information - Revised.xlsx`
- The final clean and tracked manuscripts if the repository is intended to archive the publication package.

### Current reproducibility gap

No source-controlled script currently assembles the exact revised SI workbook from the JSON, CSV, foreground workbook, and Monte Carlo results. Add an SI builder script before claiming that the complete SI is reproducible. The builder should:

- start from a documented template or create the workbook programmatically;
- populate foreground inventories;
- populate background activity mappings;
- populate all scenario-year TRACI results;
- populate Monte Carlo ranges and summaries;
- populate carbon-mineralization scenario tables;
- preserve formulas, units, citations, and formatting; and
- validate all expected sheets and row counts.

## 7. Repository infrastructure files that must be created

Status 2026-11-16: all of these now exist (`README.md`, `LICENSE`, `LICENSE-DATA.md`, `CITATION.cff`, `.gitignore`, `environment.yml`, `renv.lock`, `config.py` + `config.example.env`, `run_all.sh`, `tests/`). The original checklist is kept below for reference.

- `README.md`
  - project purpose;
  - scientific scope;
  - licensed-data requirements;
  - quick-start commands;
  - expected outputs;
  - citation.
- `LICENSE`
  - choose a code license, e.g. MIT or BSD-3-Clause;
  - data may require a separate license statement.
- `CITATION.cff`
- `.gitignore`
- `environment.yml`
  - exact Python, Brightway, premise, pandas, NumPy, and openpyxl versions.
- `renv.lock`
  - exact R and package versions.
- `config.example.yml`
  - Brightway project name;
  - ecoinvent dataset path;
  - base database name;
  - pathways and years;
  - output locations;
  - no credentials.
- `run_all.py`, `Makefile`, or `Snakefile`
  - orchestrate the complete dependency chain;
  - stop on errors;
  - verify expected outputs.
- `tests/`
  - activity selectors resolve uniquely;
  - all 13 databases exist;
  - all expected impact sheets exist;
  - technology results have expected row counts;
  - no PCCC or liquid-CO₂ case is modeled;
  - no result has the wrong functional-unit scale;
  - Monte Carlo output has expected draw counts;
  - final summary values match a frozen tolerance file.
- `CHANGELOG.md`
- `data/README.md`
  - provenance and licensing for every input and derived file.
- `results/README.md`
  - map every output to its generating script.

# Files that must not be published

Exclude:

- `Ecoinvent Databases/`
  - licensed raw ecoSpold data must not be redistributed.
- Brightway project databases, caches, and user-specific data directories.
- premise decryption/API keys.
- The key currently embedded in `03_generate_premise_databases.py` and `From David Q/premise_db_creator.py`.
- `.DS_Store`
- `~$*.xlsx` and `~$*.docx`
- `__pycache__/`
- temporary render, inspection, and validation files.
- personal literature PDFs unless redistribution is permitted.
- old manuscript drafts not intended for the archival release.
- `Other Brightway_TRACI Outputs/` unless selected files are explicitly documented as versioned comparisons.
- obsolete or test scripts such as `brightway_test.py`, old calculation scripts, and unmaintained experiments.

## Credential warning

A premise key is currently stored directly in:

- `03_generate_premise_databases.py`
- `From David Q/premise_db_creator.py`

Before publishing:

1. Remove the key from all tracked and untracked source files.
2. Rotate or revoke the exposed key.
3. Load the replacement from an environment variable such as `PREMISE_KEY`.
4. Scan git history and the release archive for the old credential.
5. Add `.env` to `.gitignore`.

# Required code cleanup before a clean rerun

## `01_import_ecoinvent.py`

The original working-directory version imported ecoinvent 3.12 as
`ecoinvent312_cutoff`. The staged public version has been changed to:

- input: user-configured ecoinvent 3.9.1 cutoff ecoSpold dataset directory;
- output database: `ecoinvent391_cutoff`;
- no hard-coded local data path beyond a configuration file or CLI argument.

## `03_generate_premise_databases.py`

The original working-directory version used:

- `ecoinvent312_cutoff`;
- `source_version="3.11"`;
- a hard-coded premise key.

The staged public version now uses the intended study configuration:

- `ecoinvent391_cutoff`;
- `source_version="3.9.1"` or the exact premise-compatible value required by the locked premise version;
- `system_model="cutoff"`;
- `keep_source_db_uncertainty=True`;
- key from `PREMISE_KEY`;
- plain Python execution without required IPython state.

## `04a_extract_background_factors.py`

The current active dictionary contains only four inputs and `run_type='combustion'`. It cannot regenerate `Brightway_TRACI-Raw_full_technologies_use.xlsx` as presently committed.

Refactor it to use one declarative activity mapping containing all required inputs:

- Natural Gas
- Natural Gas Heat
- Natural Gas Electricity
- Natural Gas Turbine
- Mining
- H2SO4
- NaOH
- Glycine
- Transport
- Land Use Change
- Excavation
- Plastic Sheets
- Electricity Mix SERC
- Electricity Mix WECC
- Electricity Mix TRE
- Electricity Mix
- Ammonium Nitrate
- Diesel
- Diesel Combustion
- Spreading

Then run `04b_extract_nickel_factors.py` to add:

- Nickel, class 1

The mapping in `04f_export_background_metadata.py` can be used as the authoritative starting point so factor extraction and metadata export do not drift.

## IPython-only startup calls

Remove or guard `get_ipython().run_line_magic(...)` in scripts intended for batch use. A public workflow must run with ordinary `python script.py` commands.

## File paths and naming

- Replace absolute paths with `Path(__file__).resolve()`-based roots.
- Rename `plot_long_traci_by_tech_sensistivity.xlsx` to `plot_long_traci_by_tech_sensitivity.xlsx`.
- Rename scripts with spaces.
- Remove the need to edit `run_type`, active dictionaries, or scenario variables manually before execution.
- Prefer CLI arguments or one configuration file.

# Text flow: exact order to regenerate the analysis

The sequence below is the intended dependency chain after the cleanup above.

## Stage 0 — Obtain licensed inputs and create environments

User-supplied licensed input:

- ecoinvent 3.9.1 cutoff ecoSpold02 datasets.

Repository-supplied inputs:

- cleaned foreground workbook;
- source-assumption CSV files;
- environment lock files;
- configuration example.

Commands should eventually look like:

```bash
conda env create -f environment.yml
conda activate plca
Rscript -e 'renv::restore(lockfile = "renv.lock")'
cp config.example.yml config.yml
cp config.example.env .env
# Edit `.env` locally; it is excluded from version control and release archives.
```

Expected state:

- Python and R dependencies are installed.
- `config.yml` points to the user's licensed ecoinvent 3.9.1 dataset directory.

## Stage 1 — Initialize Brightway and import ecoinvent 3.9.1

Run:

```bash
python 01_import_ecoinvent.py --config config.yml
```

Required actions:

1. Select or create `PLCA_Project`.
2. Run the standard Brightway setup if the project is new so biosphere flows and LCIA methods exist.
3. Import ecoinvent 3.9.1 cutoff.
4. Write the base database as `ecoinvent391_cutoff`.

Expected output:

- Brightway database `ecoinvent391_cutoff`.

## Stage 2 — Create the custom climate method

Run:

```bash
python 02_create_climate_method.py
```

Expected output:

- `('TRACI v2.1 (no CO2 non-fossil)', 'climate change', 'global warming potential (GWP100)')`

## Stage 3 — Generate the 12 premise databases

Run:

```bash
python 03_generate_premise_databases.py --config config.yml
```

Expected Brightway databases:

- `ecoinvent391_cutoff_SSP2-Base_2020`
- `ecoinvent391_cutoff_SSP2-Base_2030`
- `ecoinvent391_cutoff_SSP2-Base_2040`
- `ecoinvent391_cutoff_SSP2-Base_2050`
- `ecoinvent391_cutoff_SSP2-RCP26_2020`
- `ecoinvent391_cutoff_SSP2-RCP26_2030`
- `ecoinvent391_cutoff_SSP2-RCP26_2040`
- `ecoinvent391_cutoff_SSP2-RCP26_2050`
- `ecoinvent391_cutoff_SSP2-RCP19_2020`
- `ecoinvent391_cutoff_SSP2-RCP19_2030`
- `ecoinvent391_cutoff_SSP2-RCP19_2040`
- `ecoinvent391_cutoff_SSP2-RCP19_2050`

Validation:

- every database exists;
- expected activity selectors resolve uniquely;
- premise logs contain no fatal errors;
- the base database remains available for native uncertainty sampling.

## Stage 4 — Extract background TRACI factors

Run the cleaned full extraction script:

```bash
python 04a_extract_background_factors.py --config config.yml
```

Expected output:

- `Brightway_TRACI-Raw_full_technologies_use.xlsx`

The workbook must contain the full required activity sheet list, not only combustion activities.

Then run:

```bash
python 04b_extract_nickel_factors.py
```

Expected outputs:

- updated `Brightway_TRACI-Raw_full_technologies_use.xlsx` with `Nickel, class 1`;
- `export/background_activity_metadata/nickel_class_1.csv`.

## Stage 5 — Build the constructed background services

Run CO₂ transport and storage:

```bash
python 04d_build_co2_transport_storage.py
```

Expected output:

- `export/co2_transport_storage_traci.csv`;
- `export/co2_transport_storage_stages.csv`.

Run renewable electricity plus storage:

```bash
python 04e_build_renewable_storage.py
```

Expected outputs:

- `export/renewable_storage_traci.csv`;
- `export/renewable_storage_components_gwp.csv`;
- `export/renewable_storage_assumptions.csv`.

## Stage 6 — Run central deterministic calculations

Inputs:

- `_Technology Values All.xlsx`;
- `Brightway_TRACI-Raw_full_technologies_use.xlsx`;
- constructed transport/storage and renewable/storage CSV files.

Run:

```bash
python 05a_technology_calculations.py
```

This stage:

- constructs DAC-derived atmospheric CO₂ supply for mineralization;
- converts DAC natural gas (LHV) to furnace heat and applies combustion CO₂ co-capture;
- adds CO₂ transport and storage;
- creates renewable-plus-storage DAC;
- restores the full mineralization process inventory;
- applies 100% class 1 nickel substitution;
- normalizes all configurations to the common functional unit;
- calculates all TRACI categories;
- exports technology and foreground-contribution results.

Expected outputs:

- `Plotting/plot_long_traci_by_tech.xlsx`
- `Plotting/lci_contributions_long.csv`
- `Plotting/plot_long_traci_by_input.xlsx`

Validation:

- main result set contains exactly six CDR configurations;
- values are in kg CO₂e/t, not t/t;
- carbon mineralization includes DAC CO₂ and the nickel credit;
- renewable-plus-storage DAC retains natural-gas heat.

## Stage 7 — Run the ±20% sensitivity calculations

Run:

```bash
python 05b_sensitivity_calculations.py
```

Expected outputs:

- `Plotting/plot_long_traci_by_tech_sensitivity.xlsx`
- updated long-format contribution file if the script is configured to write it.

Validation:

- each variant label uses `BaseTechnology__Input__±20%`;
- only foreground quantities are perturbed;
- 2020 and 2050 SSP2-RCP2.6 cases needed for Figure 4 are present;
- baseline rows remain unchanged.

## Stage 8 — Export explicit mineralization SI cases

Run:

```bash
python 05c_mineralization_scenarios.py
```

Expected outputs:

- `export/carbon_mineralization_scenarios.json`
- SI mineralization scenario figure.

Validation:

- 100%, 50%, and 0% nickel displacement are separate cases.

## Stage 9 — Export background metadata for transparency

Run after the raw factor workbook and CTS factors exist:

```bash
python 04f_export_background_metadata.py
```

Expected output:

- `export/background_activity_metadata/all_background_metadata.json`.

This step is ordered here because it reads the completed raw factor workbook, technology workbook, and CTS file even though its filename begins with `03d`.

## Stage 10 — Run Monte Carlo uncertainty analysis

For a quick validation run:

```bash
python 06a_monte_carlo_analysis.py --iterations 1000 --background-draws 50 --workers 4
```

For publication results:

```bash
python 06a_monte_carlo_analysis.py --iterations 10000 --background-draws 500 --workers 4 --force-background
```

Expected outputs under `outputs/monte_carlo_analysis/`:

- `native_background_library.csv.gz`
- `monte_carlo_summary.csv`
- `monte_carlo_convergence.csv`
- `monte_carlo_draws_2020_rcp26.csv.gz`
- `cts_distance_factors.csv`
- `monte_carlo_metadata.json`
- diagnostic PNG files.

Validation:

- 10,000 draws for every technology/scenario/year result;
- 60,000 rows for the six main 2020 SSP2-RCP2.6 configurations used in Figure 5;
- fixed seed `20261103`;
- medians and 5th–95th intervals match the frozen validation table (`validate_package.py`);
- worker chunks are concatenated in the published order (workers 2, 1, 4, 3), so a
  regeneration with `--workers 4` reproduces the published library byte for byte;
- convergence results are stable between 5,000 and 10,000 draws;
- no direct sampling of malformed premise uncertainty records;
- complete native ecoinvent background rows are bootstrapped to preserve cross-input dependence.

## Stage 11 — Generate publication figures

Figure 1 is drawn in draw.io (`Publication/Figures/Figure 1 - system boundaries.drawio`)
and exported to PNG and PDF by hand.

Run the prospective trajectories:

```bash
Rscript Plotting/fig2_prospective_trajectories.R
```

Run the contribution analysis:

```bash
Rscript Plotting/fig3_foreground_contributions.R
```

Run the tornado sensitivity figure:

```bash
Rscript Plotting/fig4_tornado_sensitivity.R
```

Run the Monte Carlo violin figure:

```bash
Rscript Plotting/fig5_monte_carlo_violin.R
```

Expected publication outputs:

- Figure 1 system boundary;
- Figure 2 prospective trajectories;
- Figure 3 foreground contributions;
- Figure 4 sensitivity;
- Figure 5 Monte Carlo uncertainty.

If manual PowerPoint assembly remains necessary for Figures 2 or 4, follow a documented post-processing checklist and export at the exact specified dimensions and resolution.

## Stage 12 — Build the SI and publication tables

Build the SI workbook from the frozen outputs (added 2026-11-16):

```bash
python 07_build_supporting_information.py
```

Inputs: `_Technology Values All.xlsx`, `Plotting/plot_long_traci_by_tech.xlsx`,
`Plotting/plot_long_traci_by_tech_sensitivity.xlsx`,
`outputs/lci_contributions_all_impacts.csv`, `export/carbon_mineralization_scenarios.json`,
`outputs/monte_carlo_analysis/*`, the approved Monte Carlo ranges and
`data/si_static_sheets.xlsx` (literature comparison and ecoinvent background documentation).

Expected output:

- `Publication/Limb et al - Supplementary Information.xlsx`

## Stage 13 — Run validation tests

Future command:

```bash
pytest -q
```

Minimum frozen 2020 SSP2-RCP2.6 Monte Carlo median checks, kg CO₂e/t
(updated 2026-11-16 after the gross-removal correction for ERW and biomass burial;
see the note at the top of the README):

- Biomass Burial: 50.7
- Enhanced Rock Weathering: 108.2
- DAC (Renewable + Storage): 180.3
- DAC (Natural Gas): 300.3
- DAC (Electric Grid): 331.5
- Carbon Mineralization: 744.5

The run is deterministic for the fixed seed; `validate_package.py` uses a 0.001 kg tolerance. Also validate the reported 5th–95th percentile intervals and net-removal probabilities.

# Compact dependency flow

```text
Licensed ecoinvent 3.9.1 ecoSpold datasets
        │
        ▼
01 import base Brightway database
        │
        ├──► custom TRACI climate method
        │
        ▼
02 create 12 IMAGE/premise scenario-year databases
        │
        ▼
03 extract all background TRACI factors
        ├──► 03b class 1 nickel factors
        ├──► 03e CO2 transport/storage factors
        └──► 03f renewable electricity/storage factors
        │
Foreground workbook + source assumption tables
        │
        ▼
04 deterministic technology calculations
        ├──► central results for Figure 2
        ├──► foreground contributions for Figure 3
        └──► multi-impact result tables
        │
        ├──► 04b ±20% sensitivity ──► Figure 4
        ├──► 05 mineralization SI cases
        ├──► 03d final background metadata export
        └──► 06 Monte Carlo ──► Figure 5
        │
        ▼
R/Python plotting scripts
        │
        ▼
Publication figures + SI builder + validation tests
```

# Recommended public repository structure

Superseded (2026-11-16). The original proposal moved scripts into `src/` and
`plotting/`; the release keeps a flat, run-ordered layout instead so existing
paths in the SI and project notes stay valid. See README "Repository structure".

# Final publication checklist

- [x] Confirm and lock the actual premise version (2.2.9; `data/premise_provenance.csv`).
- [x] Change the staged scripts 01 and 02 back to the final ecoinvent 3.9.1 configuration.
- [x] Remove the exposed premise key from the staged package. The original key must still be rotated.
- [x] Refactor the staged script 03 to extract the full activity set without manual uncommenting.
- [x] Remove IPython-only startup requirements from the staged setup and extraction scripts.
- [x] Replace absolute paths (`config.py`).
- [x] Create `environment.yml` and `renv.lock`. (Both done; `renv.lock` written 2026-11-16 from the library that produced the figures.)
- [x] Add a configuration file and orchestration command. (`config.py` and `run_all.sh`, 2026-11-16.)
- [x] Create validation tests and frozen expected summaries (`tests/`, `validate_package.py`).
- [x] Figures 2 and 4: manual PowerPoint labels, sources disclosed in `Publication/Figures/`.
- [x] Create the SI workbook builder (`07_build_supporting_information.py`).
- [ ] Review ecoinvent-derived outputs for redistribution compliance.
- [x] Exclude raw ecoinvent datasets and Brightway databases (`.gitignore`).
- [x] Add code and data licenses (MIT, CC BY 4.0).
- [ ] Run the full analysis from a clean environment into an empty output directory. (Full rerun 05a–07 + figures done in the existing `plca` env on 2026-11-16; 01–04f not rerun.)
- [x] Compare regenerated values and figures against the publication snapshot (identical, 2026-11-16).
- [ ] Archive the tested release and assign a persistent DOI.
