#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
config.py

Shared settings for every Python script in this repository.

WHY THIS FILE EXISTS
    Before 2026-11-16 each script hard-coded its own file names, relative to
    whatever folder it happened to be started from. Some scripts looked for the
    background-factor workbook in the repository root while the package stored
    it under data/, so the repository did not run as shipped. Every script now
    imports its paths and scenario settings from here, and all paths are
    anchored to the folder that holds this file, so scripts run from any
    working directory.

WHAT TO EDIT
    Nothing, for a normal rerun. Licensed inputs (the ecoinvent 3.9.1 dataset
    folder and the premise key) are read from a local .env file instead; see
    config.example.env.
"""

from pathlib import Path

#%% Repository layout -----------------------------------------------------------
ROOT = Path(__file__).resolve().parent

DATA_DIR = ROOT / "data"
EXPORT_DIR = ROOT / "export"
PLOTTING_DIR = ROOT / "Plotting"
OUTPUTS_DIR = ROOT / "outputs"
PUBLICATION_DIR = ROOT / "Publication"
FIGURES_DIR = PUBLICATION_DIR / "Figures"

#%% Inputs ----------------------------------------------------------------------
# Foreground inventories ('Use' sheet = per-technology input quantities and the
# gross-removal denominator 'CO2 Removal (tCO2e)'; other sheets = sources).
TECH_WORKBOOK = ROOT / "_Technology Values All.xlsx"

# Background TRACI factors per unit of each foreground input, one sheet per
# input, one row per Brightway database (written by 04a and 04b). Derived from
# licensed ecoinvent data, so it is git-ignored and not published (decision 37);
# licensed users regenerate it with 01-04b.
TRACI_WORKBOOK = DATA_DIR / "derived_licensing_review" / "Brightway_TRACI-Raw_full_technologies_use.xlsx"

# Constructed background services (written by 04d and 04e).
CTS_FACTORS = EXPORT_DIR / "co2_transport_storage_traci.csv"
CTS_STAGES = EXPORT_DIR / "co2_transport_storage_stages.csv"   # GWP by stage; 06a reads it
RENEWABLE_TRACI = EXPORT_DIR / "renewable_storage_traci.csv"
RENEWABLE_COMPONENTS = EXPORT_DIR / "renewable_storage_components_gwp.csv"
RENEWABLE_ASSUMPTIONS = EXPORT_DIR / "renewable_storage_assumptions.csv"

# Background activity metadata (written by 04b and 04f; read by 06a and 07).
METADATA_DIR = EXPORT_DIR / "background_activity_metadata"
METADATA_JSON = METADATA_DIR / "all_background_metadata.json"

#%% Outputs ---------------------------------------------------------------------
# 05a (central deterministic results)
TRACI_BY_TECH = PLOTTING_DIR / "plot_long_traci_by_tech.xlsx"
TRACI_BY_INPUT = PLOTTING_DIR / "plot_long_traci_by_input.xlsx"
CONTRIB_ALL = OUTPUTS_DIR / "lci_contributions_all_impacts.csv"   # all impacts, scenarios, technologies
CONTRIB_FIGURE3 = PLOTTING_DIR / "lci_contributions_long.csv"     # GWP, SSP2-RCP2.6, six CDR configurations

# 05b (one-at-a-time +/-20 % sensitivity)
TRACI_BY_TECH_SENS = PLOTTING_DIR / "plot_long_traci_by_tech_sensitivity.xlsx"

# 05c (mineralization SI cases)
CM_SCENARIOS_JSON = EXPORT_DIR / "carbon_mineralization_scenarios.json"

# 06a (Monte Carlo) and 06b (ERW timing)
MC_DIR = OUTPUTS_DIR / "monte_carlo_analysis"
MC_BACKGROUND_LIBRARY = MC_DIR / "native_background_library.csv.gz"
MC_DRAWS_2020_RCP26 = MC_DIR / "monte_carlo_draws_2020_rcp26.csv.gz"
ERW_TIMING = MC_DIR / "erw_timing_sensitivity_2020_RCP26.csv"
MC_CTS_DISTANCE = MC_DIR / "cts_distance_factors.csv"

# 07 (Supporting Information)
SI_PUBLIC = PUBLICATION_DIR / "Limb et al - Supplementary Information.xlsx"
SI_CONFIDENTIAL = PUBLICATION_DIR / "Limb et al - Reviewer-Only Background Data (Confidential).xlsx"

#%% ecoinvent-derived files (decision 37) ----------------------------------------
# These contain ecoinvent database values (per-activity impact factors, supplier
# exchanges, dataset documentation, sampled background draws). The ecoinvent
# licence does not allow publishing them, so they are git-ignored, kept only on
# the licensed analysis machine, and given to reviewers in SI_CONFIDENTIAL.
# Licensed users regenerate them with 01-04f (and 05a, 06a for the last three).
ECOINVENT_DERIVED = [
    TRACI_WORKBOOK,
    METADATA_DIR,
    CTS_FACTORS,
    CTS_STAGES,
    RENEWABLE_TRACI,
    RENEWABLE_COMPONENTS,
    TRACI_BY_INPUT,
    MC_BACKGROUND_LIBRARY,
    MC_CTS_DISTANCE,
    SI_CONFIDENTIAL,
]
# Inputs that 05a/05b need to rebuild the model (absent in a public clone).
MODEL_INPUTS = [TRACI_WORKBOOK, CTS_FACTORS, RENEWABLE_TRACI]
MODEL_INPUTS_PRESENT = all(path.exists() for path in MODEL_INPUTS)

#%% Brightway and scenario settings --------------------------------------------
PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]   # IMAGE pathways via premise 2.2.9
YEARS = [2020, 2030, 2040, 2050]

# The six CDR configurations (the only technologies reported; decision 39).
CDR_TECHNOLOGIES = [
    "Biomass Burial",
    "Carbon Mineralization",
    "DAC (Electric Grid)",
    "DAC (Natural Gas)",
    "DAC (Renewable + Storage)",
    "Enhanced Rock Weathering",
]

#%% Monte Carlo settings (decision 21) ------------------------------------------
SEED = 20261103
MC_ITERATIONS = 10_000
MC_BACKGROUND_DRAWS = 500


def reset_ipython_namespace() -> None:
    """Clear variables when a script is run cell by cell in Spyder/IPython.

    Does nothing in a plain terminal run, so IPython is not a hard dependency.
    """
    try:
        from IPython import get_ipython
    except ImportError:
        return
    shell = get_ipython()
    if shell is not None:
        shell.run_line_magic("reset", "-sf")
