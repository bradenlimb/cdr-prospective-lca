#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04a_extract_background_factors.py

Background TRACI factors per unit of each foreground input, for the base
ecoinvent database and all 12 premise databases.

WHAT IT DOES
    For each model input (INPUTS below) it finds one ecoinvent activity by
    name, reference product and location, runs a 1-unit LCA in every database
    with the nine TRACI 2.1 midpoint methods plus the custom climate method
    from 02, and stores the scores. One sheet per input, one row per database.
    The foreground calculation (05a) multiplies these factors by the
    foreground quantities, so no foreground model lives in Brightway.

PIPELINE POSITION
    After 03. Then 04b (adds the nickel sheet), 04d-04f, 05a.

INPUTS
    Brightway project 'PLCA_Project' (base + 12 premise databases, custom method).
OUTPUT
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx
    (derived from ecoinvent; redistribution under review, Q5).

CHOICES TO KNOW ABOUT (see also the SI background-activity table and 04f)
    'Global warming' = the custom method without non-fossil CO2 (decision 10);
        'Global warming (Brightway)' keeps the standard TRACI value for reference.
    'Mining' uses 'iron ore mine operation, 46% Fe' (GLO) as the proxy for
        olivine mining and comminution.
    'Electricity Mix' is the U.S.-SERC high-voltage production mix.
    'Industrial CO2' is not an ecoinvent activity: a fixed 0.5 kg CO2e/kg legacy
        placeholder. The workbook keeps an 'Industrial CO2 (kg)' column (the
        mineralization CO2 requirement, which plca_helpers moves to the DAC CO2
        supply), so the sheet must exist, but no modeled case uses its factor.
    'Natural Gas Turbine' (fossil PCCC) and 'Liquid CO2' (industrial liquid-CO2
        mineralization case) were removed on 2026-11-19 (decisions 39 and 40).

USAGE
    python 04a_extract_background_factors.py                                # all inputs
    python 04a_extract_background_factors.py --only "Biomass Cultivation"   # one input

REFERENCES
    Bare, J. (2011). TRACI 2.0. Clean Technol. Environ. Policy 13, 687-696.
        https://doi.org/10.1007/s10098-010-0338-9
"""

#%% Imports and settings ---------------------------------------------------------
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import pandas as pd
from brightway2 import Database, LCA, Method, methods, projects
from tqdm import tqdm


from config import TRACI_WORKBOOK

PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
OUTPUT = TRACI_WORKBOOK
PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]
CUSTOM_GWP = (
    "TRACI v2.1 (no CO2 non-fossil)",
    "climate change",
    "global warming potential (GWP100)",
)

# Model input -> (activity name, reference product, location) in ecoinvent 3.9.1.
INPUTS = {
    "Natural Gas": ("market for natural gas, high pressure", "natural gas, high pressure", "RoW"),
    "Natural Gas Heat": ("heat production, natural gas, at industrial furnace low-NOx >100kW", "heat, district or industrial, natural gas", "RoW"),
    "Natural Gas Electricity": ("electricity production, natural gas, combined cycle power plant", "electricity, high voltage", "US-WECC"),
    "Mining": ("iron ore mine operation, 46% Fe", "iron ore, crude ore, 46% Fe", "GLO"),
    "H2SO4": ("sulfuric acid production", "sulfuric acid", "RoW"),
    "NaOH": ("sodium hydroxide to generic market for neutralising agent", "neutralising agent, sodium hydroxide-equivalent", "GLO"),
    "Glycine": ("market for glycine", "glycine", "GLO"),
    "Transport": ("transport, freight, lorry, all sizes, EURO6 to generic market for transport, freight, lorry, unspecified", "transport, freight, lorry, unspecified", "RoW"),
    "Land Use Change": ("market for land use change, annual crop", "land use change, annual crop", "US"),
    "Excavation": ("market for excavation, hydraulic digger", "excavation, hydraulic digger", "GLO"),
    "Plastic Sheets": ("market for extrusion of plastic sheets and thermoforming, inline", "extrusion of plastic sheets and thermoforming, inline", "GLO"),
    "Electricity Mix SERC": ("electricity, high voltage, production mix", "electricity, high voltage", "US-SERC"),
    "Electricity Mix WECC": ("electricity, high voltage, production mix", "electricity, high voltage", "US-WECC"),
    "Electricity Mix TRE": ("electricity, high voltage, production mix", "electricity, high voltage", "US-TRE"),
    "Electricity Mix": ("electricity, high voltage, production mix", "electricity, high voltage", "US-SERC"),
    "Ammonium Nitrate": ("market for ammonium nitrate", "ammonium nitrate", "RoW"),
    "Diesel": ("market for diesel, low-sulfur", "diesel, low-sulfur", "RoW"),
    "Diesel Combustion": ("diesel, burned in agricultural machinery", "diesel, burned in agricultural machinery", "GLO"),
    "Spreading": ("fertilising, by broadcaster", "fertilising, by broadcaster", "RoW"),
    # Q18 (2026-11-16): cultivation and harvest of the buried biomass, per kg dry
    # matter (fertiliser, field operations, harvest, field N2O). The feedstock is
    # miscanthus; its carbon fraction (0.451) is the mean of measured miscanthus
    # (0.445) and lowland switchgrass (0.457) values. Biogenic uptake ('Carbon dioxide, in air') has no TRACI factor,
    # so the stored carbon is not counted twice.
    "Biomass Cultivation": ("miscanthus production", "miscanthus, chopped", "RoW"),
}

# Brightway TRACI v2.1 category -> column name used throughout the model.
TRACI_NAMES = {
    "acidification": "Acidification",
    "human toxicity: carcinogenic": "Carcinogenics",
    "ecotoxicity: freshwater": "Ecotoxicity",
    "eutrophication": "Eutrophication",
    "climate change": "Global warming (Brightway)",
    "human toxicity: non-carcinogenic": "Non carcinogenics",
    "ozone depletion": "Ozone depletion",
    "photochemical oxidant formation": "Smog",
    "particulate matter formation": "Respiratory effects",
}


#%% Helpers --------------------------------------------------------------------------
def database_names():
    yield BASE_DATABASE
    for pathway, year in itertools.product(PATHWAYS, YEARS):
        yield f"{BASE_DATABASE}_{pathway}_{year}"


def find_unique(database_name, selector):
    name, product, location = selector
    matches = [
        activity
        for activity in Database(database_name)
        if activity.get("name") == name
        and activity.get("reference product") == product
        and activity.get("location") == location
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one match for {selector} in {database_name}; "
            f"found {len(matches)}"
        )
    return matches[0]


#%% Extract the factors ----------------------------------------------------------------
def main(only=None):
    """Extract factors for every input, or only for `only` (merged into the
    existing workbook, which keeps all other sheets exactly as they are)."""
    projects.set_current(PROJECT)
    selected = {k: v for k, v in INPUTS.items() if not only or k in only}
    if only and set(only) - set(INPUTS):
        raise ValueError(f"Unknown inputs: {sorted(set(only) - set(INPUTS))}")
    traci_methods = [method for method in methods if method[0] == "TRACI v2.1"]
    if CUSTOM_GWP not in methods:
        raise RuntimeError("Run 02_create_climate_method.py before factor extraction")
    traci_methods.append(CUSTOM_GWP)

    frames = {}
    tasks = list(itertools.product(selected.items(), database_names(), traci_methods))
    for (model_input, selector), database_name, method in tqdm(tasks, desc="TRACI factors"):
        activity = find_unique(database_name, selector)
        lca = LCA({activity: 1}, method=method)
        lca.lci()
        lca.lcia()
        column = (
            "Global warming (EcoInvent)"
            if method == CUSTOM_GWP
            else TRACI_NAMES[method[1]]
        )
        frames.setdefault(model_input, pd.DataFrame()).loc[database_name, column] = float(lca.score)

    # The calculations use the custom climate factor as the central GWP value.
    for frame in frames.values():
        frame["Global warming"] = frame["Global warming (EcoInvent)"]
        frame.index.name = "Area"

    if only:
        # Keep every existing sheet (including 04b's nickel sheet) and add or
        # replace only the selected inputs.
        existing = pd.read_excel(OUTPUT, sheet_name=None, index_col=0)
        existing.update(frames)
        frames = existing
        with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
            for sheet_name, frame in frames.items():
                frame.to_excel(writer, sheet_name=sheet_name)
        print(f"Updated {sorted(selected)} in {OUTPUT}")
        return

    # Legacy placeholder (see the docstring): 50% of supplied industrial CO2
    # counted as an uncaptured direct emission. No modeled case uses it.
    industrial = pd.DataFrame(index=list(database_names()), columns=next(iter(frames.values())).columns, data=0.0)
    industrial.index.name = "Area"
    industrial["Global warming"] = 0.5
    frames["Industrial CO2"] = industrial

    # The output folder is git-ignored (decision 37), so it does not exist in a
    # fresh clone; create it before writing.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        for sheet_name, frame in frames.items():
            frame.to_excel(writer, sheet_name=sheet_name)
    print(f"Wrote {OUTPUT} with {len(frames)} input sheets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", metavar="INPUT",
                        help="extract only these inputs and merge them into the existing workbook "
                             "(e.g. --only \"Biomass Cultivation\"); a full run rewrites the workbook "
                             "and must be followed by 04b")
    main(parser.parse_args().only)
