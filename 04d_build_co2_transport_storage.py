#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04d_build_co2_transport_storage.py

TRACI factors per kg CO2 for 200 km dense-phase pipeline transport, injection
and geological storage (decisions 14 and 42), for every premise database.

WHAT IT DOES
    premise provides a USA 'carbon dioxide compression, transport and storage'
    activity (Qiu et al. 2022, after Koornneef et al. 2008): compression to
    11 MPa, a 50 km pipeline, a booster to 15 MPa and a 3 km injection well.
    Keith et al. (2018) already deliver the captured CO2 at 15 MPa (their
    366 kWh includes the compressor), so the initial compression is
    subtracted from the premise activity (decision 42): its compression-facility
    exchanges and the compression electricity except an injection-booster share.
    The study assumes 200 km, so the remaining 150 km are added from the Nöhl
    et al. (2025) inventory for a 10 Mt CO2/yr onshore dense-phase pipeline
    (electricity, reinforcing steel, pipe drawing, sand, pumps, and CO2 leakage),
    converted from per t.km to per kg CO2. Each demand vector is one LCA per
    database.

PIPELINE POSITION
    After 03. 04f, 05a and 06a read the output (06a also derives the per-km
    slope for its 50/200/500 km distance distribution from it).

INPUT
    Brightway project 'PLCA_Project' (12 premise databases, custom method).
OUTPUT
    export/co2_transport_storage_traci.csv   TRACI factors per kg CO2 stored;
        the base-ecoinvent row copies SSP2-Base 2020 (the published convention).
    export/co2_transport_storage_stages.csv  GWP per kg CO2 by stage (premise
        activity, initial compression removed, premise part kept, 150 km
        increment, total); 06a reads the premise part kept as its 50 km factor.

REFERENCES
    Keith, D. W. et al. (2018). Joule 2, 1573-1594 (Table 2: 5.25 GJ gas and
        366 kWh per t atmospheric CO2 with CO2 delivered at 15 MPa).
        https://doi.org/10.1016/j.joule.2018.05.006
    Qiu, Y. et al. (2022). Nat. Commun. 13, 3635 (premise CTS inventory, after
        Koornneef, J. et al. 2008, Int. J. Greenh. Gas Control 2, 448-467).
        https://doi.org/10.1038/s41467-022-31146-1
    Nöhl, J. et al. (2025). Supplementary inventory for an onshore 10 Mt/yr
        dense-phase CO2 pipeline (constants below are copied from it).
    Bare, J. (2011). TRACI 2.0. https://doi.org/10.1007/s10098-010-0338-9
"""

#%% Imports and settings ---------------------------------------------------------
from pathlib import Path

import pandas as pd
from bw2calc import LCA
from bw2data import Database, Method, methods, projects


from config import CTS_FACTORS, CTS_STAGES

PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]
OUTPUT = CTS_FACTORS

MAIN_DISTANCE_KM = 200.0
PREMISE_DISTANCE_KM = 50.0
ADDITIONAL_DISTANCE_KM = MAIN_DISTANCE_KM - PREMISE_DISTANCE_KM

# Nöhl et al. (2025) supplementary inventory: onshore dense-phase pipeline,
# 10 Mt CO2/y, per tonne CO2 transported over one kilometre. The leakage term
# (kg CO2 per t.km) is added directly to the climate score in main().
PIPELINE_ELECTRICITY_KWH_PER_TKM = 0.00981004661950147
REINFORCING_STEEL_KG_PER_TKM = 0.000223226168783023
PIPE_DRAWING_KG_PER_TKM = 0.000223226168783023
SAND_KG_PER_TKM = 0.004909989118295266
PUMP_UNIT_PER_TKM = 1.272577654044919e-09
CO2_LEAKAGE_KG_PER_TKM = 0.00019

# Initial compression inside the premise activity, per kg CO2 stored, from the
# exchanges labelled 'compression facility' and 'operation' in premise's
# lci-carbon-capture.xlsx (decision 42). The operation electricity (0.118 kWh)
# compresses to 11 MPa and boosts to 15 MPa at the well; the booster share is
# kept, estimated as dense-phase pumping from 11 to 15 MPa:
# dP * v / eta = 4e6 Pa / 850 kg m-3 / 0.75 = 6,275 J/kg = 0.00175 kWh/kg.
PREMISE_COMPRESSION_ELECTRICITY_KWH = 0.118
INJECTION_BOOSTER_KWH = 0.00175
COMPRESSION_FACILITY = {   # premise input name -> amount per kg CO2
    "market for concrete, normal strength": 1e-9,
    "market for copper, cathode": 1e-7,
    "market for steel, low-alloyed": 1e-6,
    "market for polyethylene, low density, granulate": 3e-7,
    "market for diesel, burned in diesel-electric generating set, 10MW": 3.2e-5,
    "market group for electricity, medium voltage": 1e-6,
}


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


#%% Activities and the 150 km demand vector --------------------------------------
def scenario_database_names():
    for pathway in PATHWAYS:
        for year in YEARS:
            yield f"{BASE_DATABASE}_{pathway}_{year}"


def one_activity(database_name, name, reference_product, location):
    matches = [
        activity
        for activity in Database(database_name)
        if activity.get("name") == name
        and activity.get("reference product") == reference_product
        and activity.get("location") == location
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one match for {(name, reference_product, location)} "
            f"in {database_name}; found {len(matches)}"
        )
    return matches[0]


def build_demand(database_name):
    stored = one_activity(
        database_name,
        "carbon dioxide compression, transport and storage",
        "carbon dioxide, stored",
        "USA",
    )
    electricity = one_activity(
        database_name,
        "market group for electricity, medium voltage",
        "electricity, medium voltage",
        "USA",
    )
    reinforcing_steel = one_activity(
        database_name,
        "market for reinforcing steel",
        "reinforcing steel",
        "GLO",
    )
    pipe_drawing = one_activity(
        database_name,
        "market for drawing of pipe, steel",
        "drawing of pipe, steel",
        "GLO",
    )
    sand = one_activity(database_name, "market for sand", "sand", "RoW")
    pump = one_activity(
        database_name,
        "water pump production, 22kW",
        "water pump, 22kW",
        "GLO",
    )

    # Initial compression to subtract (decision 42), linked to the same
    # suppliers the premise activity uses.
    premise_inputs = {exc.input["name"]: exc.input for exc in stored.technosphere()}
    compression = {premise_inputs[name]: amount for name, amount in COMPRESSION_FACILITY.items()}
    compression[premise_inputs["market group for electricity, medium voltage"]] += (
        PREMISE_COMPRESSION_ELECTRICITY_KWH - INJECTION_BOOSTER_KWH
    )

    # Convert the Nöhl inventory from per t.km to per kg CO2 for the additional
    # distance beyond the 50 km already embedded in the premise activity.
    scale = ADDITIONAL_DISTANCE_KM / 1000.0
    increment = {
        electricity: PIPELINE_ELECTRICITY_KWH_PER_TKM * scale,
        reinforcing_steel: REINFORCING_STEEL_KG_PER_TKM * scale,
        pipe_drawing: PIPE_DRAWING_KG_PER_TKM * scale,
        sand: SAND_KG_PER_TKM * scale,
        pump: PUMP_UNIT_PER_TKM * scale,
    }
    return stored, compression, increment


def combine(*parts):
    """Sum demand dicts (activity -> amount); signs are kept."""
    total = {}
    for sign, part in parts:
        for activity, amount in part.items():
            total[activity.id] = total.get(activity.id, 0.0) + sign * amount
    return total


#%% One LCA per database, all TRACI methods ------------------------------------------
def main():
    projects.set_current(PROJECT)
    traci_methods = [method for method in methods if method[0] == "TRACI v2.1"]
    custom_gwp = (
        "TRACI v2.1 (no CO2 non-fossil)",
        "climate change",
        "global warming potential (GWP100)",
    )
    traci_methods.append(custom_gwp)

    rows = {}
    stage_rows = []
    leakage = CO2_LEAKAGE_KG_PER_TKM * ADDITIONAL_DISTANCE_KM / 1000.0
    for database_name in scenario_database_names():
        stored, compression, increment = build_demand(database_name)
        demand = combine((1, {stored: 1.0}), (-1, compression), (1, increment))
        row = {}
        lca = LCA(demand, method=traci_methods[0])
        lca.lci()
        for method_index, method in enumerate(traci_methods):
            if method_index:
                lca.switch_method(method)
            lca.lcia()
            if method == custom_gwp:
                output_name = "Global warming (EcoInvent)"
            else:
                output_name = TRACI_NAMES[method[1]]
            score = float(lca.score)
            if method[1] == "climate change":
                score += leakage
            row[output_name] = score
        row["Global warming"] = row["Global warming (EcoInvent)"]
        rows[database_name] = row

        # Climate score of each stage (custom GWP) for 06a and the reviewer workbook.
        lca.switch_method(custom_gwp)
        stage = {}
        for label, part in [
            ("Premise activity, whole (kg CO2e/kg)", combine((1, {stored: 1.0}))),
            ("Initial compression removed (kg CO2e/kg)", combine((1, compression))),
            ("Premise part kept (kg CO2e/kg)", combine((1, {stored: 1.0}), (-1, compression))),
            ("150 km increment excl. leakage (kg CO2e/kg)", combine((1, increment))),
        ]:
            lca.redo_lci(part)
            lca.lcia()
            stage[label] = float(lca.score)
        stage["150 km leakage (kg CO2e/kg)"] = leakage
        stage["Total used (kg CO2e/kg)"] = row["Global warming"]
        stage_rows.append({"Database": database_name, **stage})

    # The submitted workflow treats the default database as a 2020 reference.
    rows[BASE_DATABASE] = rows[f"{BASE_DATABASE}_SSP2-Base_2020"].copy()
    output = pd.DataFrame.from_dict(rows, orient="index")
    output.index.name = "Area"
    output = output.sort_index()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT)
    print(f"Wrote {OUTPUT} with {len(output)} scenario rows.")
    pd.DataFrame(stage_rows).to_csv(CTS_STAGES, index=False)
    print(f"Wrote {CTS_STAGES}.")


if __name__ == "__main__":
    main()
