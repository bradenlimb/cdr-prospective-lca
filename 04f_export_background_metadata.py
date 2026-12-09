#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04f_export_background_metadata.py

Provenance for every ecoinvent activity linked to a model input: name,
reference product, location, unit, code and description in every database,
plus the factors used (decision 24, background provenance and SI disclosure).

WHY
    Reviewers asked which background datasets stand behind each input and how
    they change across scenarios. 06a also uses the activity mapping in the
    JSON to find the same activities in base ecoinvent for its native
    uncertainty draws. Nothing here changes a result.

PIPELINE POSITION
    After 04a, 04b and 04d (it reads their outputs). Before 06a and 07.
    (Was 03d before 2026-11-16; it ran after 05 in the old order.)

INPUTS
    Brightway project 'PLCA_Project'
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx
    _Technology Values All.xlsx
    export/co2_transport_storage_traci.csv
OUTPUT
    export/background_activity_metadata/all_background_metadata.json
"""

#%% Imports and settings ---------------------------------------------------------
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from bw2data import Database, projects


from config import TRACI_WORKBOOK, TECH_WORKBOOK, METADATA_JSON, CTS_FACTORS
from plca_helpers import DAC_GAS_COLUMN, DAC_HEAT_PER_MJ_GAS

PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
RAW_FACTORS = TRACI_WORKBOOK
TECHNOLOGY_VALUES = TECH_WORKBOOK
OUTPUT = METADATA_JSON

PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]


# Model input -> (activity name, reference product, location), as in 04a.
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
    "Nickel, class 1": ("market for nickel, class 1", "nickel, class 1", "GLO"),
    "Biomass Cultivation": ("miscanthus production", "miscanthus, chopped", "RoW"),  # Q18
}


#%% Helpers --------------------------------------------------------------------------
def database_names():
    yield BASE_DATABASE
    for pathway in PATHWAYS:
        for year in YEARS:
            yield f"{BASE_DATABASE}_{pathway}_{year}"


def scenario_fields(database_name: str):
    if database_name == BASE_DATABASE:
        return "Default", 0
    parts = database_name.split("_")
    return parts[2], int(parts[3])


def find_activity(database_name: str, selector):
    name, reference_product, location = selector
    matches = [
        activity
        for activity in Database(database_name)
        if activity.get("name") == name
        and activity.get("reference product") == reference_product
        and activity.get("location") == location
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one match for {selector} in {database_name}; found {len(matches)}"
        )
    return matches[0]


def clean(value):
    if value is None:
        return ""
    return value


#%% Build and write the metadata --------------------------------------------------------
def main():
    projects.set_current(PROJECT)
    base_rows = []
    scenario_rows = []
    supplier_rows = []
    base_activities = {
        model_input: find_activity(BASE_DATABASE, selector)
        for model_input, selector in INPUTS.items()
    }

    for model_input, selector in INPUTS.items():
        base_activity = base_activities[model_input]
        duplicate_note = (
            "Same US-SERC activity as Electricity Mix SERC; retained because the model uses both labels."
            if model_input == "Electricity Mix"
            else ""
        )
        base_rows.append(
            {
                "Model input": model_input,
                "Activity name": base_activity.get("name"),
                "Reference product": base_activity.get("reference product"),
                "Geography": base_activity.get("location"),
                "Unit": base_activity.get("unit"),
                "Brightway code": base_activity.get("code"),
                "ecoinvent activity UUID": clean(base_activity.get("activity")),
                "ecoinvent product UUID": clean(base_activity.get("flow")),
                "EcoSpold filename": clean(base_activity.get("filename")),
                "Classifications": repr(base_activity.get("classifications", [])),
                "Note": duplicate_note,
            }
        )

        for exchange in base_activity.technosphere():
            supplier = exchange.input
            supplier_rows.append(
                {
                    "Model input": model_input,
                    "Exchange amount": float(exchange.get("amount", 0)),
                    "Exchange unit": supplier.get("unit"),
                    "Supplier activity": supplier.get("name"),
                    "Supplier product": supplier.get("reference product"),
                    "Supplier geography": supplier.get("location"),
                    "Supplier Brightway code": supplier.get("code"),
                    "Supplier ecoinvent activity UUID": clean(supplier.get("activity")),
                    "Supplier ecoinvent product UUID": clean(supplier.get("flow")),
                }
            )

        for database_name in database_names():
            activity = Database(database_name).get(base_activity.get("code"))
            if (
                activity.get("name"),
                activity.get("reference product"),
                activity.get("location"),
            ) != selector:
                raise ValueError(
                    f"Activity code changed meaning in {database_name}: {activity}"
                )
            scenario, year = scenario_fields(database_name)
            scenario_rows.append(
                {
                    "Model input": model_input,
                    "Database": database_name,
                    "Scenario": scenario,
                    "Year": year,
                    "Activity name": activity.get("name"),
                    "Reference product": activity.get("reference product"),
                    "Geography": activity.get("location"),
                    "Unit": activity.get("unit"),
                    "Brightway code": activity.get("code"),
                    "ecoinvent activity UUID": clean(activity.get("activity")),
                    "ecoinvent product UUID": clean(activity.get("flow")),
                }
            )

    # Store full ecoinvent documentation once per distinct base activity UUID.
    documentation_rows = []
    seen_activity_uuids = set()
    for model_input, activity in base_activities.items():
        activity_uuid = clean(activity.get("activity"))
        if activity_uuid in seen_activity_uuids:
            continue
        seen_activity_uuids.add(activity_uuid)
        documentation_rows.append(
            {
                "Model input": model_input,
                "Activity name": activity.get("name"),
                "Geography": activity.get("location"),
                "ecoinvent activity UUID": activity_uuid,
                "Dataset documentation": clean(activity.get("comment")),
            }
        )

    raw_sheets = pd.read_excel(RAW_FACTORS, sheet_name=None, index_col=0)
    impact_rows = []
    for model_input in INPUTS:
        factors = raw_sheets[model_input]
        for database_name, row in factors.iterrows():
            scenario, year = scenario_fields(database_name)
            output = {
                "Model input": model_input,
                "Database": database_name,
                "Scenario": scenario,
                "Year": year,
            }
            output.update({column: float(value) for column, value in row.items()})
            impact_rows.append(output)

    # Add the constructed dense-pipeline transport, injection and storage
    # service used for DAC (initial compression excluded, decision 42).
    cts_factors = pd.read_csv(CTS_FACTORS, index_col=0)
    for database_name, row in cts_factors.iterrows():
        scenario, year = scenario_fields(database_name)
        output = {
            "Model input": "CO2 Transport and Storage",
            "Database": database_name,
            "Scenario": scenario,
            "Year": year,
        }
        output.update({column: float(value) for column, value in row.items()})
        impact_rows.append(output)

    cts_selector = (
        "carbon dioxide compression, transport and storage",
        "carbon dioxide, stored",
        "USA",
    )
    for database_name in list(database_names())[1:]:
        activity = find_activity(database_name, cts_selector)
        scenario, year = scenario_fields(database_name)
        scenario_rows.append(
            {
                "Model input": "CO2 Transport and Storage",
                "Database": database_name,
                "Scenario": scenario,
                "Year": year,
                "Activity name": activity.get("name"),
                "Reference product": activity.get("reference product"),
                "Geography": activity.get("location"),
                "Unit": activity.get("unit"),
                "Brightway code": activity.get("code"),
                "ecoinvent activity UUID": clean(activity.get("activity")),
                "ecoinvent product UUID": clean(activity.get("flow")),
            }
        )

    # Reproduce the modular DAC supply factors used by the main CMME case.
    technology_values = pd.read_excel(TECHNOLOGY_VALUES, sheet_name="Use", index_col=0)
    dac_row = technology_values.loc["DAC (Electric Grid)"]
    dac_removal_kg = float(dac_row["CO2 Removal (tCO2e)"]) * 1000
    for database_name in raw_sheets["Electricity Mix"].index:
        scenario, year = scenario_fields(database_name)
        output = {
            "Model input": "DAC CO2 supply",
            "Database": database_name,
            "Scenario": scenario,
            "Year": year,
        }
        for impact in raw_sheets["Electricity Mix"].columns:
            total = 0.0
            for foreground_column, amount in dac_row.items():
                if foreground_column == "CO2 Removal (tCO2e)" or amount == 0:
                    continue
                factor_name = foreground_column.split(" (")[0]
                if foreground_column == DAC_GAS_COLUMN:
                    amount = float(amount) * DAC_HEAT_PER_MJ_GAS   # MJ gas -> MJ heat (decision 43)
                total += float(raw_sheets[factor_name].loc[database_name, impact]) * float(amount)
            output[impact] = total / dac_removal_kg
        impact_rows.append(output)

    constructed_rows = [
        {
            "Model input": "DAC CO2 supply",
            "Status": "Active main CDR case",
            "Source": "Constructed foreground composite",
            "Definition": "Impacts of the DAC (Electric Grid) foreground inventory divided by gross atmospheric CO2 captured. Includes natural-gas heat and scenario-specific grid electricity across all TRACI categories. Carbon removal is credited only after permanent mineralization.",
        },
        {
            "Model input": "Industrial CO2",
            "Status": "Inactive legacy proxy",
            "Source": "Manual study assumption",
            "Definition": "Legacy factor of 0.5 kg CO2e per kg CO2 with other TRACI categories set to zero. Retained in the raw-factor workbook for reproducibility but not used in the current Carbon Mineralization case.",
        },
        {
            "Model input": "CO2 Transport and Storage",
            "Status": "Active for DAC",
            "Source": "premise USA storage activity plus Nöhl et al. (2025)",
            "Definition": "200 km onshore dense-phase pipeline transport, injection and geological storage. The premise activity supplies an embedded 50 km pipeline, a booster to 15 MPa and a 3 km injection well; its initial compression is excluded because Keith et al. (2018) deliver CO2 at 15 MPa (decision 42). The remaining 150 km uses the 10 Mt/y dense-pipeline inventory reported by Nöhl et al. Carbon mineralization is modeled as co-located with DAC and stores its atmospheric CO2 in mineral products, so this service is applied only to the co-captured combustion CO2 of its DAC supply.",
        },
    ]

    payload = {
        "metadata": {
            "title": "ecoinvent 3.9.1 background activities",
            "brightway_project": PROJECT,
            "base_database": BASE_DATABASE,
            "system_model": "cutoff",
            "premise_pathways": PATHWAYS,
            "years": YEARS,
            "ecoinvent_linked_model_inputs": len(INPUTS),
            "distinct_base_activities": len(seen_activity_uuids),
        },
        "activities": base_rows,
        "scenario_activities": scenario_rows,
        "direct_suppliers": supplier_rows,
        "impact_factors": impact_rows,
        "documentation": documentation_rows,
        "constructed_inputs": constructed_rows,
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote metadata for {len(INPUTS)} linked inputs to {OUTPUT}.")


if __name__ == "__main__":
    main()
