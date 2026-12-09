#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04b_extract_nickel_factors.py

Add the 'Nickel, class 1' sheet to the background factor workbook: TRACI
factors per kg of ecoinvent 'market for nickel, class 1' (GLO) in every
database. 05a uses it for the mineralization nickel credit (decision 12).

WHY A SEPARATE STEP
    The nickel credit was added during the 2026 revision, after 04a had been
    run. The activity is selected by its exact Brightway code (checked by
    name) rather than by name search, because the class 1 market is the
    product the recovered nickel is meant to displace (decision 12).

PIPELINE POSITION
    After 04a (it rewrites 04a's workbook with the extra sheet).

INPUTS
    Brightway project 'PLCA_Project'; the workbook written by 04a.
OUTPUTS
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx
        (sheet 'Nickel, class 1' added or replaced)
    export/background_activity_metadata/nickel_class_1.csv (activity metadata)

REFERENCES
    Bare, J. (2011). TRACI 2.0. Clean Technol. Environ. Policy 13, 687-696.
        https://doi.org/10.1007/s10098-010-0338-9
    Ghaderi, S. et al. (2026). Minerals Engineering.
        https://doi.org/10.1016/j.mineng.2026.110230 (nickel yield, used in 05a)
"""

#%% Imports and settings ---------------------------------------------------------
from pathlib import Path

import pandas as pd
from bw2calc import LCA
from bw2data import Database, methods, projects


from config import TRACI_WORKBOOK, METADATA_DIR

PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
ACTIVITY_CODE = "4347b9665d0aea69c7956fa09ac8db07"
OUTPUT_SHEET = "Nickel, class 1"
OUTPUT_WORKBOOK = TRACI_WORKBOOK
METADATA_OUTPUT = METADATA_DIR / "nickel_class_1.csv"

IMAGE_PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]

TRACI_NAMING = {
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


#%% Calculate the factors -----------------------------------------------------------
def database_names():
    yield BASE_DATABASE
    for pathway in IMAGE_PATHWAYS:
        for year in YEARS:
            yield f"{BASE_DATABASE}_{pathway}_{year}"


def calculate_factors():
    traci_methods = [method for method in methods if method[0] == "TRACI v2.1"]
    custom_gwp = (
        "TRACI v2.1 (no CO2 non-fossil)",
        "climate change",
        "global warming potential (GWP100)",
    )
    if custom_gwp not in methods:
        raise KeyError(
            "The custom TRACI method excluding non-fossil CO2 is missing. "
            "Run 02_create_climate_method.py first."
        )
    traci_methods.append(custom_gwp)

    factor_rows = {}
    metadata_rows = []

    for database_name in database_names():
        activity = Database(database_name).get(ACTIVITY_CODE)
        if activity.get("name") != "market for nickel, class 1":
            raise ValueError(f"Unexpected activity for {database_name}: {activity}")

        row = {}
        for method in traci_methods:
            lca = LCA({activity: 1}, method=method)
            lca.lci()
            lca.lcia()

            if method[0] == "TRACI v2.1 (no CO2 non-fossil)":
                column = "Global warming (EcoInvent)"
            else:
                column = TRACI_NAMING[method[1]]
            row[column] = lca.score

        # The study's reported GWP uses the custom method that excludes
        # non-fossil carbon dioxide.
        row["Global warming"] = row["Global warming (EcoInvent)"]
        factor_rows[database_name] = row

        metadata_rows.append(
            {
                "database": database_name,
                "activity_name": activity.get("name"),
                "reference_product": activity.get("reference product"),
                "location": activity.get("location"),
                "unit": activity.get("unit"),
                "activity_code": activity.get("code"),
                "classifications": repr(activity.get("classifications")),
                "comment": activity.get("comment"),
            }
        )

    factors = pd.DataFrame.from_dict(factor_rows, orient="index")
    factors.index.name = "Area"
    metadata = pd.DataFrame(metadata_rows)
    return factors, metadata


#%% Rewrite the workbook with the nickel sheet --------------------------------------
def main():
    projects.set_current(PROJECT)
    factors, metadata = calculate_factors()

    if not OUTPUT_WORKBOOK.exists():
        raise FileNotFoundError(OUTPUT_WORKBOOK)

    # The historical workbook contains cached formulas in its final GWP
    # column. Appending with openpyxl clears those cached values. Read the
    # displayed numeric values and rebuild the workbook as stable raw tables.
    existing_sheets = pd.read_excel(
        OUTPUT_WORKBOOK,
        sheet_name=None,
        index_col=0,
    )
    existing_sheets.pop(OUTPUT_SHEET, None)

    temporary_workbook = OUTPUT_WORKBOOK.with_suffix(".nickel-update.xlsx")
    with pd.ExcelWriter(temporary_workbook, engine="openpyxl") as writer:
        for sheet_name, dataframe in existing_sheets.items():
            dataframe.to_excel(writer, sheet_name=sheet_name)
        factors.to_excel(writer, sheet_name=OUTPUT_SHEET)
    temporary_workbook.replace(OUTPUT_WORKBOOK)

    METADATA_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    metadata.to_csv(METADATA_OUTPUT, index=False)

    print(f"Updated {OUTPUT_WORKBOOK} with sheet '{OUTPUT_SHEET}'.")
    print(f"Wrote activity metadata to {METADATA_OUTPUT}.")


if __name__ == "__main__":
    main()
