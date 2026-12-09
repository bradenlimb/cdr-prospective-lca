#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
06a_monte_carlo_analysis.py

Monte Carlo uncertainty analysis (decisions 21 and 22): 10,000 draws for every
technology, pathway and year, summarized as median and 5th-95th percentiles.

The analysis combines:

1. Joint native ecoinvent 3.9.1 uncertainty draws for the background unit
   activities used by the foreground models;
2. The approved triangular foreground distributions; and
3. Deterministic premise scenario/year changes in the central background
   impact factors.

The premise-generated databases contain malformed uncertainty records and can
produce singular technosphere matrices when sampled directly. Therefore, a
joint library of valid native draws is generated from the unmodified base
ecoinvent 3.9.1 cutoff database. Complete rows from this library are
bootstrapped into 10,000 combined draws and scaled to each premise
scenario/year central impact factor. This preserves cross-input background
correlation while avoiding duplicate blanket uncertainty multipliers.

PIPELINE POSITION
    After 04f (activity mapping) and 04d/04e. It does not read 05a's outputs;
    technology_scores() re-expresses the 05a model per FU for each draw.
    Before 06b and 07; Figure 5 reads the 2020 draws.

INPUTS (paths in config.py)
    _Technology Values All.xlsx ('Use' sheet; central foreground quantities)
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx
    export/background_activity_metadata/all_background_metadata.json   (04f)
    export/co2_transport_storage_traci.csv                             (04d)
    export/co2_transport_storage_stages.csv (premise 50 km part)       (04d)
    export/renewable_storage_components_gwp.csv                        (04e)
    outputs/monte_carlo_analysis/native_background_library.csv.gz
        (reused unless --force-background; regenerating it takes ~6 min)
    Brightway project 'PLCA_Project' (base ecoinvent, only when
        regenerating the library)

OUTPUTS (outputs/monte_carlo_analysis/)
    monte_carlo_summary.csv, monte_carlo_convergence.csv,
    monte_carlo_draws_2020_rcp26.csv.gz, cts_distance_factors.csv,
    monte_carlo_metadata.json, monte_carlo_intervals_2020.png,
    monte_carlo_distributions_2020.png

USAGE
    python 06a_monte_carlo_analysis.py                       # publication settings
    python 06a_monte_carlo_analysis.py --force-background    # also regenerate library
    python 06a_monte_carlo_analysis.py --iterations 1000 --background-draws 50   # quick test

REPRODUCIBILITY
    Deterministic for the fixed seed. On 2026-11-16 a --force-background run
    regenerated a library byte-identical to the published one and reproduced
    every output to floating-point precision.

FOREGROUND DISTRIBUTIONS (triangular min / mode / max; decision 22)
    +/-20 % around the central value for every foreground quantity marked pm20.
    CO2 pipeline distance 50 / 200 / 500 km (decision 14).
    PV + LFP round-trip efficiency 0.80 / 0.85 / 0.90 and battery life
        10 / 15 / 20 years (decision 16).
    (A former PCCC energy-scale draw, 0.8 / 1.0 / 1.2, is still drawn and
        discarded so every later draw keeps its place in the random stream;
        PCCC was removed from the study on 2026-11-19, decision 39.)
    Nickel yield 1.856 / 2.32 / 2.784 kg per t olivine (decision 12; Ghaderi
        et al. 2026, https://doi.org/10.1016/j.mineng.2026.110230).
    Biomass carbon fraction 0.4449 / 0.45095 / 0.457 kg C per kg dry biomass and
        retained-carbon fraction 0.80 / 0.90 / 1.00 (decision 18).
    Biomass cultivation and harvest (kg dry biomass per FU) +/-20 % (Q18,
        added 2026-11-16).

DAC HEAT AND CO2 TRANSPORT (2026-11-20)
    DAC natural gas is Keith et al. (2018) gas input (LHV), converted to furnace
    heat with plca_helpers.DAC_HEAT_PER_MJ_GAS (decision 43). The CO2 transport
    and storage service excludes initial compression (decision 42; 04d). The
    sampled background multiplier for natural-gas heat applies to the upstream
    (non-combustion) part of the heat factor only; the direct combustion CO2 is
    fixed and co-captured (decision 44). Until 2026-11-20 the multiplier scaled
    the whole factor before the fixed CO2 was subtracted, which widened the DAC
    and CMME intervals and gave negative 5th percentiles for 2050 grid and
    renewable DAC.
"""

#%% Imports and settings ---------------------------------------------------------
from __future__ import annotations

import argparse
import gzip
import json
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from time import perf_counter

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from bw2calc import MultiLCA
from bw2data import Database, get_multilca_data_objs, projects


from config import (PROJECT, BASE_DATABASE, PATHWAYS, YEARS, SEED, TRACI_WORKBOOK,
                    TECH_WORKBOOK, METADATA_JSON, CTS_FACTORS, CTS_STAGES, RENEWABLE_COMPONENTS,
                    MC_DIR, MC_BACKGROUND_LIBRARY, MC_ITERATIONS, MC_BACKGROUND_DRAWS)
# Same constants as the deterministic model (decisions 15 and 43).
from plca_helpers import DAC_HEAT_PER_MJ_GAS, NG_COMBUSTION_CO2_KG_PER_MJ

METHOD = (
    "TRACI v2.1 (no CO2 non-fossil)",
    "climate change",
    "global warming potential (GWP100)",
)
ITERATIONS = MC_ITERATIONS
BACKGROUND_DRAWS = MC_BACKGROUND_DRAWS

FACTOR_WORKBOOK = TRACI_WORKBOOK
OUTPUT_DIR = MC_DIR
BACKGROUND_LIBRARY = MC_BACKGROUND_LIBRARY
PUBLISHED_CHUNK_ORDER = (1, 0, 3, 2)  # 0-based worker indices; see generate_background_library

# Background inputs whose native ecoinvent uncertainty is sampled jointly.
BACKGROUND_INPUTS = [
    "Natural Gas Heat",
    "Natural Gas Electricity",
    "Electricity Mix",
    "Mining",
    "Glycine",
    "Nickel, class 1",
    "Transport",
    "Land Use Change",
    "Excavation",
    "Plastic Sheets",
    "Diesel Combustion",
    "Spreading",
    "Solar PV Electricity",
    "LFP Battery",
    "Biomass Cultivation",  # Q18, added 2026-11-16 (kept last: see generate_background_library)
]

# Inputs not in 04f's mapping, located directly (the PV and LFP activities of 04e).
SPECIAL_BACKGROUND_ACTIVITIES = {
    "Solar PV Electricity": (
        "electricity production, photovoltaic, 570kWp open ground installation, multi-Si",
        "electricity, low voltage",
        "US-SERC",
    ),
    "LFP Battery": (
        "market for battery, Li-ion, LFP, rechargeable, prismatic",
        "battery, Li-ion, LFP, rechargeable, prismatic",
        "GLO",
    ),
}

MAIN_TECHNOLOGIES = [
    "DAC (Natural Gas)",
    "DAC (Electric Grid)",
    "DAC (Renewable + Storage)",
    "Carbon Mineralization",
    "Biomass Burial",
    "Enhanced Rock Weathering",
]


#%% Native ecoinvent background library ---------------------------------------------
def triangular(rng: np.random.Generator, low: float, mode: float, high: float, n: int):
    return rng.triangular(low, mode, high, n)


def database_activity_mapping(database_name: str) -> dict[str, int]:
    """Return Brightway product ids for required model inputs."""
    with METADATA_JSON.open() as stream:
        metadata = json.load(stream)
    metadata_inputs = [
        model_input
        for model_input in BACKGROUND_INPUTS
        if model_input not in SPECIAL_BACKGROUND_ACTIVITIES
    ]
    records = [
        row
        for row in metadata["scenario_activities"]
        if row["Database"] == database_name and row["Model input"] in metadata_inputs
    ]
    mapping = {}
    db = Database(database_name)
    for model_input in BACKGROUND_INPUTS:
        if model_input in SPECIAL_BACKGROUND_ACTIVITIES:
            name, reference_product, location = SPECIAL_BACKGROUND_ACTIVITIES[model_input]
            activities = [
                act
                for act in db
                if act.get("name") == name
                and act.get("reference product") == reference_product
                and act.get("location") == location
            ]
            if len(activities) != 1:
                raise ValueError(
                    f"Expected one activity for {model_input} in {database_name}; "
                    f"found {len(activities)}"
                )
            mapping[model_input] = activities[0].id
            continue
        matches = [row for row in records if row["Model input"] == model_input]
        if len(matches) != 1:
            raise ValueError(f"Expected one mapping for {model_input} in {database_name}; found {len(matches)}")
        row = matches[0]
        activities = [
            act
            for act in db
            if act.get("name") == row["Activity name"]
            and act.get("reference product") == row["Reference product"]
            and act.get("location") == row["Geography"]
        ]
        if len(activities) != 1:
            raise ValueError(f"Expected one activity for {model_input}; found {len(activities)}")
        mapping[model_input] = activities[0].id
    return mapping


def _background_worker(draws: int, seed: int) -> list[dict]:
    """Generate exact joint native-background draws in a worker process."""
    projects.set_current(PROJECT)
    mapping = database_activity_mapping(BASE_DATABASE)
    demands = {name: {product_id: 1.0} for name, product_id in mapping.items()}
    config = {"impact_categories": [METHOD]}
    data_objs = get_multilca_data_objs(demands, config)
    mlca = MultiLCA(
        demands,
        config,
        data_objs,
        use_distributions=True,
        seed_override=seed,
    )
    mlca.lci()
    mlca.lcia()

    rows = []
    attempts = 0
    while len(rows) < draws:
        attempts += 1
        if attempts > draws * 1.5 + 50:
            raise RuntimeError(f"Too many rejected background draws: {len(rows)} of {draws}")
        if attempts > 1:
            next(mlca)
        scores = {name: float(mlca.scores[(METHOD, name)]) for name in BACKGROUND_INPUTS}
        values = np.fromiter(scores.values(), dtype=float)
        if np.isfinite(values).all():
            rows.append(scores)
    return rows


def generate_background_library(draws: int, workers: int, force: bool) -> pd.DataFrame:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if BACKGROUND_LIBRARY.exists() and not force:
        cached = pd.read_csv(BACKGROUND_LIBRARY)
        if len(cached) >= draws and set(BACKGROUND_INPUTS).issubset(cached.columns):
            print(f"Using {draws} cached native-background draws from {BACKGROUND_LIBRARY}", flush=True)
            return cached.iloc[:draws].copy()

    workers = max(1, min(workers, draws))
    chunk_sizes = [draws // workers] * workers
    for index in range(draws % workers):
        chunk_sizes[index] += 1

    print(
        f"Generating {draws} exact joint ecoinvent background draws with {workers} workers...",
        flush=True,
    )
    started = perf_counter()
    chunks: dict[int, list[dict]] = {}
    context = mp.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=context) as executor:
        futures = {
            executor.submit(_background_worker, size, SEED + 100_003 * idx): (idx, size)
            for idx, size in enumerate(chunk_sizes)
            if size
        }
        for future in as_completed(futures):
            idx, size = futures[future]
            chunks[idx] = future.result()
            print(
                f"  background worker {idx + 1} complete: {size} draws; "
                f"total {sum(len(c) for c in chunks.values())}/{draws}",
                flush=True,
            )
    # Concatenate worker chunks in a fixed order. The published run (2025-11-03)
    # appended chunks in completion order, which happened to be workers 2, 1, 4, 3.
    # Each worker's draws are fully determined by its seed, so pinning that order
    # makes a regeneration with 4 workers reproduce the published library, and
    # therefore the published Monte Carlo results, exactly (verified 2026-11-16).
    order = PUBLISHED_CHUNK_ORDER if sorted(chunks) == sorted(PUBLISHED_CHUNK_ORDER) else sorted(chunks)
    rows = [row for idx in order for row in chunks[idx]]
    frame = pd.DataFrame(rows, columns=BACKGROUND_INPUTS)
    frame.to_csv(BACKGROUND_LIBRARY, index=False, compression="gzip")
    print(f"Background library complete in {(perf_counter() - started) / 60:.1f} minutes.", flush=True)
    return frame


#%% Central factors and foreground distributions --------------------------------------
def load_factor_tables() -> dict[str, pd.Series]:
    workbook = pd.read_excel(FACTOR_WORKBOOK, sheet_name=None, index_col=0)
    factors = {}
    for model_input in [
        value for value in BACKGROUND_INPUTS if value not in SPECIAL_BACKGROUND_ACTIVITIES
    ]:
        frame = workbook[model_input]
        column = "Global warming" if "Global warming" in frame.columns else "Global warming (EcoInvent)"
        factors[model_input] = frame[column].astype(float)
    renewable_components = pd.read_csv(RENEWABLE_COMPONENTS, index_col=0)
    for model_input in SPECIAL_BACKGROUND_ACTIVITIES:
        factors[model_input] = renewable_components[model_input].astype(float)
    return factors


def scenario_database_names() -> list[str]:
    return [f"{BASE_DATABASE}_{pathway}_{year}" for pathway in PATHWAYS for year in YEARS]


def premise_cts_50km_factor(database_name: str) -> float:
    """GWP per kg stored of the premise 50 km CTS activity without its initial
    compression (decision 42), as computed by 04d."""
    stages = pd.read_csv(CTS_STAGES, index_col="Database")
    return float(stages.loc[database_name, "Premise part kept (kg CO2e/kg)"])


def technology_central_values() -> dict:
    tech = pd.read_excel(TECH_WORKBOOK, sheet_name="Use", index_col=0)
    removal = "CO2 Removal (tCO2e)"

    def normalized(technology: str, column: str) -> float:
        return float(tech.loc[technology, column] / tech.loc[technology, removal])

    cmme_raw = pd.read_excel(
        TECH_WORKBOOK, sheet_name="Mineralization - VT Direct V2", index_col=0
    )
    allocation = float(
        cmme_raw.loc["Totals Economic Allocation", "Mining (kg)"]
        / cmme_raw.loc["Totals", "Mining (kg)"]
    )
    cmme = tech.loc["Carbon Mineralization"].copy() / allocation
    cmme_removal = float(tech.loc["Carbon Mineralization", removal])

    return {
        # Workbook MJ gas (LHV) -> MJ furnace heat (decision 43).
        "dac_ng_heat": normalized("DAC (Natural Gas)", "Natural Gas Heat (MJ)") * DAC_HEAT_PER_MJ_GAS,
        "dac_ng_electricity": normalized("DAC (Natural Gas)", "Natural Gas Electricity (kWh)"),
        "dac_grid_heat": normalized("DAC (Electric Grid)", "Natural Gas Heat (MJ)") * DAC_HEAT_PER_MJ_GAS,
        "dac_grid_electricity": normalized("DAC (Electric Grid)", "Electricity Mix (kWh)"),
        "dac_renew_heat": normalized("DAC (Electric Grid)", "Natural Gas Heat (MJ)") * DAC_HEAT_PER_MJ_GAS,
        "dac_renew_electricity": normalized("DAC (Electric Grid)", "Electricity Mix (kWh)"),
        "cmme_olivine": float(cmme["Mining (kg)"] / cmme_removal),
        "cmme_glycine": float(cmme["Glycine (kg)"] / cmme_removal),
        "cmme_electricity": float(cmme["Electricity Mix (kWh)"] / cmme_removal),
        "cmme_co2": float(cmme["Industrial CO2 (kg)"] / cmme_removal),
        "biomass_transport": normalized("Biomass Burial", "Transport (t*km)"),
        "biomass_land": normalized("Biomass Burial", "Land Use Change (ha)"),
        "biomass_excavation": normalized("Biomass Burial", "Excavation (m3)"),
        "biomass_plastic": normalized("Biomass Burial", "Plastic Sheets (kg)"),
        "biomass_electricity": normalized("Biomass Burial", "Electricity Mix (kWh)"),
        "biomass_cultivation": normalized("Biomass Burial", "Biomass Cultivation (kg)"),
        "erw_olivine": normalized("Enhanced Rock Weathering", "Mining (kg)"),
        "erw_transport": normalized("Enhanced Rock Weathering", "Transport (t*km)"),
        "erw_electricity": normalized("Enhanced Rock Weathering", "Electricity Mix (kWh)"),
        "erw_diesel": normalized("Enhanced Rock Weathering", "Diesel Combustion (MJ)"),
        "erw_spreading": normalized("Enhanced Rock Weathering", "Spreading (ha)"),
    }


def foreground_draws(n: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(SEED)
    c = technology_central_values()

    def pm20(key: str):
        mode = c[key]
        return triangular(rng, mode * 0.8, mode, mode * 1.2, n)

    draws = {}
    # Order matters: every entry consumes the shared random stream in turn.
    draws.update({
        "cts_distance": triangular(rng, 50, 200, 500, n),
        "dac_ng_heat": pm20("dac_ng_heat"),
        "dac_ng_electricity": pm20("dac_ng_electricity"),
        "dac_grid_heat": pm20("dac_grid_heat"),
        "dac_grid_electricity": pm20("dac_grid_electricity"),
        "dac_renew_heat": pm20("dac_renew_heat"),
        "dac_renew_electricity": pm20("dac_renew_electricity"),
        "renewable_round_trip_efficiency": triangular(rng, 0.80, 0.85, 0.90, n),
        "renewable_battery_lifetime_years": triangular(rng, 10.0, 15.0, 20.0, n),
    })
    # Former PCCC energy scale (decision 39): drawn and discarded so that every
    # later draw, and therefore every CDR result, is exactly as published.
    triangular(rng, 0.8, 1.0, 1.2, n)
    draws.update({
        "cmme_olivine": pm20("cmme_olivine"),
        "cmme_glycine": pm20("cmme_glycine"),
        "cmme_electricity": pm20("cmme_electricity"),
        "nickel_yield": triangular(rng, 1.856, 2.32, 2.784, n),
        "biomass_carbon_fraction": triangular(rng, 0.4449, 0.45095, 0.457, n),
        "biomass_retention": triangular(rng, 0.8, 0.9, 1.0, n),
        "biomass_transport": pm20("biomass_transport"),
        "biomass_land": pm20("biomass_land"),
        "biomass_excavation": pm20("biomass_excavation"),
        "biomass_plastic": pm20("biomass_plastic"),
        "biomass_electricity": pm20("biomass_electricity"),
        "erw_olivine": pm20("erw_olivine"),
        "erw_transport": pm20("erw_transport"),
        "erw_electricity": pm20("erw_electricity"),
        "erw_diesel": pm20("erw_diesel"),
        "erw_spreading": pm20("erw_spreading"),
        # Added last (Q18) so the draws above keep their place in the RNG stream.
        "biomass_cultivation": pm20("biomass_cultivation"),
    })
    return draws


#%% Combine background and foreground draws ------------------------------------------
def bootstrap_background(
    library: pd.DataFrame, factors: dict[str, pd.Series], n: int
) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(SEED + 1)
    indices = rng.integers(0, len(library), size=n)
    sampled = library.iloc[indices].reset_index(drop=True)
    multipliers = {}
    for model_input in BACKGROUND_INPUTS:
        median = float(library[model_input].median())
        if not np.isfinite(median) or median == 0:
            raise ValueError(f"Invalid background median for {model_input}: {median}")
        multipliers[model_input] = sampled[model_input].to_numpy(float) / median
    return multipliers


def technology_scores(
    database_name: str,
    n: int,
    fg: dict[str, np.ndarray],
    bg_mult: dict[str, np.ndarray],
    factors: dict[str, pd.Series],
    cts_50: float,
    cts_200: float,
) -> dict[str, np.ndarray]:
    central = technology_central_values()

    def f(model_input: str):
        return float(factors[model_input].loc[database_name]) * bg_mult[model_input]

    ng_electricity = f("Natural Gas Electricity")
    grid = f("Electricity Mix")
    mining = f("Mining")
    glycine = f("Glycine")
    nickel = f("Nickel, class 1")
    transport = f("Transport")
    land = f("Land Use Change")
    excavation = f("Excavation")
    plastic = f("Plastic Sheets")
    diesel = f("Diesel Combustion")
    spreading = f("Spreading")
    solar_pv = f("Solar PV Electricity")
    lfp_battery = f("LFP Battery")
    cultivation = f("Biomass Cultivation")

    cts_slope = (cts_200 - cts_50) / 150.0
    cts_per_kg = cts_50 + (fg["cts_distance"] - 50.0) * cts_slope
    cts_per_tonne = cts_per_kg * 1000.0
    # Upstream (non-combustion) burden of furnace heat. The sampled multiplier
    # applies to this part only; the direct combustion CO2 is fixed and
    # co-captured (decision 44).
    heat_without_vented_co2 = (
        float(factors["Natural Gas Heat"].loc[database_name]) - NG_COMBUSTION_CO2_KG_PER_MJ
    ) * bg_mult["Natural Gas Heat"]

    scores = {}
    scores["DAC (Natural Gas)"] = (
        fg["dac_ng_heat"] * heat_without_vented_co2
        + fg["dac_ng_electricity"] * ng_electricity
        + cts_per_tonne
        + fg["dac_ng_heat"] * NG_COMBUSTION_CO2_KG_PER_MJ * cts_per_kg
    )
    scores["DAC (Electric Grid)"] = (
        fg["dac_grid_heat"] * heat_without_vented_co2
        + fg["dac_grid_electricity"] * grid
        + cts_per_tonne
        + fg["dac_grid_heat"] * NG_COMBUSTION_CO2_KG_PER_MJ * cts_per_kg
    )
    # LFP pack mass per delivered kWh: 203 kg per 23.5 kWh pack (ecoinvent LFP
    # pack, see 04e) amortized over lifetime throughput at one cycle per day.
    renewable_battery_kg_per_kwh = (
        (203.0 / 23.5)
        / (
            fg["renewable_battery_lifetime_years"]
            * 365.0
            * fg["renewable_round_trip_efficiency"]
        )
    )
    renewable_electricity = (
        solar_pv / fg["renewable_round_trip_efficiency"]
        + lfp_battery * renewable_battery_kg_per_kwh
    )
    scores["DAC (Renewable + Storage)"] = (
        fg["dac_renew_heat"] * heat_without_vented_co2
        + fg["dac_renew_electricity"] * renewable_electricity
        + cts_per_tonne
        + fg["dac_renew_heat"] * NG_COMBUSTION_CO2_KG_PER_MJ * cts_per_kg
    )

    dac_supply_factor_per_kg = (
        fg["dac_grid_heat"] / 1000.0
        * (
            heat_without_vented_co2
            + NG_COMBUSTION_CO2_KG_PER_MJ * cts_per_kg
        )
        + fg["dac_grid_electricity"] / 1000.0 * grid
    )
    cmme_common = (
        fg["cmme_olivine"] * mining
        + fg["cmme_glycine"] * glycine
        + fg["cmme_electricity"] * grid
        + central["cmme_co2"] * dac_supply_factor_per_kg
    )
    avoided_nickel = fg["cmme_olivine"] / 1000.0 * fg["nickel_yield"] * nickel
    scores["Carbon Mineralization"] = cmme_common - avoided_nickel
    scores["Carbon Mineralization - 50% Ni displacement (SI)"] = (
        cmme_common - 0.5 * avoided_nickel
    )
    scores["Carbon Mineralization - 0% Ni displacement (SI)"] = cmme_common

    # The central biomass denominator is gross buried CO2 x 0.9 retention
    # (decision 32), so impacts per FU scale inversely with the sampled carbon
    # fraction and retention relative to their central values.
    biomass_carbon_scale = (0.45095 * 0.9) / (
        fg["biomass_carbon_fraction"] * fg["biomass_retention"]
    )
    scores["Biomass Burial"] = biomass_carbon_scale * (
        fg["biomass_transport"] * transport
        + fg["biomass_land"] * land
        + fg["biomass_excavation"] * excavation
        + fg["biomass_plastic"] * plastic
        + fg["biomass_electricity"] * grid
        + fg["biomass_cultivation"] * cultivation
    )
    scores["Enhanced Rock Weathering"] = (
        fg["erw_olivine"] * mining
        + fg["erw_transport"] * transport
        + fg["erw_electricity"] * grid
        + fg["erw_diesel"] * diesel
        + fg["erw_spreading"] * spreading
    )
    return scores


#%% Summaries and diagnostic figures --------------------------------------------------
def summarize_draws(
    database_name: str, scores: dict[str, np.ndarray], n: int
) -> tuple[list[dict], list[dict]]:
    pathway, year = database_name.replace(f"{BASE_DATABASE}_", "").rsplit("_", 1)
    summary = []
    convergence = []
    for technology, values in scores.items():
        values = np.asarray(values, dtype=float)
        net_fraction = 1.0 - values / 1000.0
        summary.append(
            {
                "Database": database_name,
                "Scenario": pathway,
                "Year": int(year),
                "Technology": technology,
                "Iterations": n,
                "Mean GWP": float(np.mean(values)),
                "Median GWP": float(np.median(values)),
                "GWP p05": float(np.quantile(values, 0.05)),
                "GWP p95": float(np.quantile(values, 0.95)),
                "GWP standard deviation": float(np.std(values, ddof=1)),
                "Probability lifecycle GHG < gross CO2": float(np.mean(values < 1000.0)),
                "Median net removal fraction": float(np.median(net_fraction)),
                "Net removal fraction p05": float(np.quantile(net_fraction, 0.05)),
                "Net removal fraction p95": float(np.quantile(net_fraction, 0.95)),
            }
        )
        for count in [1000, 5000, n]:
            if count > n:
                continue
            sample = values[:count]
            convergence.append(
                {
                    "Database": database_name,
                    "Scenario": pathway,
                    "Year": int(year),
                    "Technology": technology,
                    "Iterations": count,
                    "Median GWP": float(np.median(sample)),
                    "GWP p05": float(np.quantile(sample, 0.05)),
                    "GWP p95": float(np.quantile(sample, 0.95)),
                }
            )
    return summary, convergence


def make_figures(current_draws: pd.DataFrame, summary: pd.DataFrame):
    colors = {
        "Biomass Burial": "#4DAF4A",
        "Carbon Mineralization": "#FF7F00",
        "DAC (Electric Grid)": "#377EB8",
        "DAC (Natural Gas)": "#E41A1C",
        "DAC (Renewable + Storage)": "#A65628",
        "Enhanced Rock Weathering": "#984EA3",
    }
    ordered = MAIN_TECHNOLOGIES
    display_labels = {tech: tech for tech in ordered}

    fig, ax = plt.subplots(figsize=(9.2, 5.4))
    current_summary = summary[
        (summary["Scenario"] == "SSP2-RCP26")
        & (summary["Year"] == 2020)
        & summary["Technology"].isin(ordered)
    ].set_index("Technology").loc[ordered]
    y = np.arange(len(ordered))
    med = current_summary["Median GWP"].to_numpy()
    lo = current_summary["GWP p05"].to_numpy()
    hi = current_summary["GWP p95"].to_numpy()
    for idx, tech in enumerate(ordered):
        ax.errorbar(
            med[idx], y[idx], xerr=[[med[idx] - lo[idx]], [hi[idx] - med[idx]]],
            fmt="o", markersize=7, capsize=4, color=colors[tech], linewidth=2,
        )
    ax.axvline(1000, color="black", linestyle="--", linewidth=1, label="Net-removal threshold")
    ax.set_yticks(y, [display_labels[tech] for tech in ordered])
    ax.invert_yaxis()
    ax.set_xlabel("Lifecycle GHG emissions (kg CO2e/t CO2 removed)")
    ax.set_title("Monte Carlo median and 90% uncertainty interval (2020 RCP2.6)")
    ax.grid(axis="x", alpha=0.25)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "monte_carlo_intervals_2020.png", dpi=300)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    arrays = [
        current_draws.loc[current_draws["Technology"] == tech, "GWP"].to_numpy()
        for tech in ordered
    ]
    violin = ax.violinplot(arrays, showmeans=False, showmedians=True, showextrema=False)
    for body, tech in zip(violin["bodies"], ordered):
        body.set_facecolor(colors[tech])
        body.set_edgecolor("black")
        body.set_alpha(0.65)
    violin["cmedians"].set_color("black")
    ax.axhline(1000, color="black", linestyle="--", linewidth=1)
    ax.set_xticks(
        np.arange(1, len(ordered) + 1),
        [display_labels[tech] for tech in ordered],
        rotation=22,
        ha="right",
    )
    ax.set_ylabel("Lifecycle GHG emissions (kg CO2e/t CO2 removed or captured and stored)")
    ax.set_title("Monte Carlo distributions (2020 RCP2.6)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "monte_carlo_distributions_2020.png", dpi=300)
    plt.close(fig)


#%% Main -------------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=ITERATIONS)
    parser.add_argument("--background-draws", type=int, default=BACKGROUND_DRAWS)
    parser.add_argument("--workers", type=int, default=min(4, mp.cpu_count()))
    parser.add_argument("--force-background", action="store_true")
    args = parser.parse_args()

    if args.iterations < 1000:
        print("Warning: fewer than 1,000 combined iterations; intended only for testing.", flush=True)
    projects.set_current(PROJECT)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    library = generate_background_library(
        args.background_draws, args.workers, args.force_background
    )
    factor_tables = load_factor_tables()
    fg = foreground_draws(args.iterations)
    bg_mult = bootstrap_background(library, factor_tables, args.iterations)
    cts_200_table = pd.read_csv(CTS_FACTORS, index_col=0)["Global warming"].astype(float)

    summary_rows = []
    convergence_rows = []
    current_rows = []
    cts_rows = []
    for database_name in scenario_database_names():
        print(f"Combining draws for {database_name}...", flush=True)
        cts_50 = premise_cts_50km_factor(database_name)
        cts_200 = float(cts_200_table.loc[database_name])
        cts_rows.append(
            {
                "Database": database_name,
                "CTS 50 km kg CO2e/kg": cts_50,
                "CTS 200 km kg CO2e/kg": cts_200,
                "Increment kg CO2e/kg/km": (cts_200 - cts_50) / 150.0,
            }
        )
        scores = technology_scores(
            database_name,
            args.iterations,
            fg,
            bg_mult,
            factor_tables,
            cts_50,
            cts_200,
        )
        summary, convergence = summarize_draws(database_name, scores, args.iterations)
        summary_rows.extend(summary)
        convergence_rows.extend(convergence)
        if database_name == f"{BASE_DATABASE}_SSP2-RCP26_2020":
            for technology, values in scores.items():
                current_rows.extend(
                    {"Iteration": idx + 1, "Technology": technology, "GWP": float(value)}
                    for idx, value in enumerate(values)
                )

    summary_frame = pd.DataFrame(summary_rows)
    convergence_frame = pd.DataFrame(convergence_rows)
    current_frame = pd.DataFrame(current_rows)
    cts_frame = pd.DataFrame(cts_rows)

    summary_frame.to_csv(OUTPUT_DIR / "monte_carlo_summary.csv", index=False)
    convergence_frame.to_csv(OUTPUT_DIR / "monte_carlo_convergence.csv", index=False)
    current_frame.to_csv(
        OUTPUT_DIR / "monte_carlo_draws_2020_rcp26.csv.gz",
        index=False,
        compression="gzip",
    )
    cts_frame.to_csv(OUTPUT_DIR / "cts_distance_factors.csv", index=False)
    make_figures(current_frame, summary_frame)

    metadata = {
        "iterations": args.iterations,
        "background_native_draws": len(library),
        "random_seed": SEED,
        "functional_unit": "1 metric tonne gross atmospheric CO2 removed and durably stored",
        "dac_combustion_co2_accounting": (
            "Direct fossil CO2 from natural-gas process heat is co-captured. It is removed "
            "from the heat activity's direct GWP and receives the same sampled transport and "
            "storage service. The background multiplier for heat applies to the upstream part "
            "only (decision 44). DAC gas (Keith et al. 2018, LHV) is linked at 0.967 MJ furnace "
            "heat per MJ gas (decision 43). Total stored CO2 therefore exceeds atmospheric CO2 captured, "
            "while net removal is atmospheric capture minus residual lifecycle GHG emissions."
        ),
        "interval": "5th to 95th percentile",
        "background_method": (
            "Joint native ecoinvent 3.9.1 cutoff draws were bootstrapped as complete rows "
            "and scaled to premise scenario/year deterministic central factors."
        ),
        "premise_uncertainty_issue": (
            "Direct sampling was not used because each premise database contains 151 malformed "
            "triangular uncertainty records and yielded singular technosphere matrices."
        ),
        "cts_uncertainty": (
            "CO2 pipeline distance sampled triangularly at 50/200/500 km; premise 50 km "
            "pipeline/booster/injection inventory (initial compression excluded, decision 42) "
            "and scenario-specific per-km slope held deterministic."
        ),
        "renewable_storage_case": (
            "Grid-DAC electricity demand supplied by U.S.-SERC PV (570 kWp open-ground multi-Si) "
            "with LFP battery storage supplying the full daily load (best-case annual energy "
            "balance; no curtailment). Round-trip efficiency sampled triangularly at "
            "80/85/90%; battery lifetime sampled at 10/15/20 years; one cycle per day; "
            "natural-gas process heat retained."
        ),
        "scenario_handling": "Each pathway and year calculated separately; discrete SI cases retained.",
    }
    with (OUTPUT_DIR / "monte_carlo_metadata.json").open("w") as stream:
        json.dump(metadata, stream, indent=2)
    print(f"Wrote Monte Carlo outputs to {OUTPUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
