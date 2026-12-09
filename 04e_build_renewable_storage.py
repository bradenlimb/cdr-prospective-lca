#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04e_build_renewable_storage.py

TRACI factors per kWh delivered by solar PV plus LFP battery storage, for the
'DAC (Renewable + Storage)' configuration (decision 16).

PIPELINE POSITION
    After 03. 05a reads the factors; 06a reads the component GWP file.

INPUT
    Brightway project 'PLCA_Project' (base + 12 premise databases).
OUTPUTS
    export/renewable_storage_traci.csv            TRACI factors per delivered kWh
    export/renewable_storage_components_gwp.csv   GWP of 1 kWh PV and 1 kg LFP pack
                                                  (06a re-combines them per draw)
    export/renewable_storage_assumptions.csv      the constants below

ASSUMPTIONS AND SOURCES (unchanged from the published run)

The screening case supplies one kWh of electricity to the DAC plant from
U.S.-SERC PV with LFP battery storage supplying the full daily load (best-case
annual energy balance; no curtailment). PV is the U.S.-SERC 570 kWp open-ground
multi-Si activity. Storage assumptions follow the NREL 2024 ATB representative
utility-scale configuration: 85% round-trip efficiency, 15-year lifetime, and
one full cycle per day. This is a best case (decision 36):
curtailment, multi-day and seasonal shortfalls, backup supply and storage
balance-of-system are not modeled. The ecoinvent LFP battery pack contains
203 kg for 23.5 kWh of gross energy capacity.

The factor includes:
  * 1 / 0.85 kWh of PV generation per delivered kWh; and
  * amortized LFP battery production per delivered lifetime throughput.

The PV activity includes its own inverter. The LFP dataset represents a
battery pack and does not include a separate stationary balance-of-system
inventory; this limitation is documented for the manuscript/SI.

Every delivered kWh is assumed to pass through the battery, so PV generation
is 1 / round-trip efficiency per delivered kWh (conservative). Battery mass per
delivered kWh = pack mass / pack capacity / lifetime throughput, where lifetime
throughput per kWh of capacity = years x 365 x cycles per day x round-trip
efficiency. The Monte Carlo (06a) samples efficiency 0.80/0.85/0.90 and lifetime
10/15/20 years around these central values.
"""

#%% Imports, assumptions and activities ------------------------------------------
from pathlib import Path

import pandas as pd
from bw2calc import LCA
from bw2data import Database, methods, projects


from config import RENEWABLE_TRACI, RENEWABLE_COMPONENTS, RENEWABLE_ASSUMPTIONS

PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]

OUTPUT = RENEWABLE_TRACI
COMPONENT_OUTPUT = RENEWABLE_COMPONENTS
ASSUMPTIONS_OUTPUT = RENEWABLE_ASSUMPTIONS

ROUND_TRIP_EFFICIENCY = 0.85
BATTERY_LIFETIME_YEARS = 15.0
CYCLES_PER_DAY = 1.0
BATTERY_PACK_MASS_KG = 203.0
BATTERY_PACK_CAPACITY_KWH = 23.5

PV_KWH_PER_DELIVERED_KWH = 1.0 / ROUND_TRIP_EFFICIENCY
BATTERY_KG_PER_DELIVERED_KWH = (
    BATTERY_PACK_MASS_KG
    / BATTERY_PACK_CAPACITY_KWH
    / (BATTERY_LIFETIME_YEARS * 365.0 * CYCLES_PER_DAY * ROUND_TRIP_EFFICIENCY)
)

PV_SPEC = (
    "electricity production, photovoltaic, 570kWp open ground installation, multi-Si",
    "electricity, low voltage",
    "US-SERC",
)
BATTERY_SPEC = (
    "market for battery, Li-ion, LFP, rechargeable, prismatic",
    "battery, Li-ion, LFP, rechargeable, prismatic",
    "GLO",
)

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
    for pathway in PATHWAYS:
        for year in YEARS:
            yield f"{BASE_DATABASE}_{pathway}_{year}"


def one_activity(database_name, spec):
    matches = [
        activity
        for activity in Database(database_name)
        if activity.get("name") == spec[0]
        and activity.get("reference product") == spec[1]
        and activity.get("location") == spec[2]
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one {spec} in {database_name}; found {len(matches)}")
    return matches[0]


def activity_scores(activity, traci_methods, custom_gwp):
    lca = LCA({activity: 1.0}, method=traci_methods[0])
    lca.lci()
    row = {}
    for index, method in enumerate(traci_methods):
        if index:
            lca.switch_method(method)
        lca.lcia()
        output_name = (
            "Global warming (EcoInvent)"
            if method == custom_gwp
            else TRACI_NAMES[method[1]]
        )
        row[output_name] = float(lca.score)
    row["Global warming"] = row["Global warming (EcoInvent)"]
    return row


#%% Calculate and write the factors ---------------------------------------------------
def main():
    projects.set_current(PROJECT)
    traci_methods = [method for method in methods if method[0] == "TRACI v2.1"]
    custom_gwp = (
        "TRACI v2.1 (no CO2 non-fossil)",
        "climate change",
        "global warming potential (GWP100)",
    )
    traci_methods.append(custom_gwp)

    composite_rows = {}
    component_rows = {}
    for database_name in database_names():
        pv = one_activity(database_name, PV_SPEC)
        battery = one_activity(database_name, BATTERY_SPEC)
        pv_scores = activity_scores(pv, traci_methods, custom_gwp)
        battery_scores = activity_scores(battery, traci_methods, custom_gwp)
        composite_rows[database_name] = {
            impact: PV_KWH_PER_DELIVERED_KWH * pv_scores[impact]
            + BATTERY_KG_PER_DELIVERED_KWH * battery_scores[impact]
            for impact in pv_scores
        }
        component_rows[database_name] = {
            "Solar PV Electricity": pv_scores["Global warming"],
            "LFP Battery": battery_scores["Global warming"],
            "Renewable Electricity + Storage": composite_rows[database_name]["Global warming"],
        }

    composite = pd.DataFrame.from_dict(composite_rows, orient="index").sort_index()
    composite.index.name = "Area"
    components = pd.DataFrame.from_dict(component_rows, orient="index").sort_index()
    components.index.name = "Area"

    assumptions = pd.DataFrame(
        [
            ["PV activity", PV_SPEC[0], PV_SPEC[2]],
            ["Battery activity", BATTERY_SPEC[0], BATTERY_SPEC[2]],
            ["Round-trip efficiency", ROUND_TRIP_EFFICIENCY, "fraction"],
            ["Battery lifetime", BATTERY_LIFETIME_YEARS, "years"],
            ["Cycling frequency", CYCLES_PER_DAY, "cycles/day"],
            ["Battery pack mass", BATTERY_PACK_MASS_KG, "kg"],
            ["Battery pack gross energy", BATTERY_PACK_CAPACITY_KWH, "kWh"],
            ["PV input per delivered electricity", PV_KWH_PER_DELIVERED_KWH, "kWh/kWh"],
            ["Battery production per delivered electricity", BATTERY_KG_PER_DELIVERED_KWH, "kg/kWh"],
        ],
        columns=["Parameter", "Value", "Unit or geography"],
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    composite.to_csv(OUTPUT)
    components.to_csv(COMPONENT_OUTPUT)
    assumptions.to_csv(ASSUMPTIONS_OUTPUT, index=False)
    print(f"Wrote {OUTPUT} with {len(composite)} database rows.")
    print(f"Wrote {COMPONENT_OUTPUT}.")
    print(f"Wrote {ASSUMPTIONS_OUTPUT}.")
    print(f"Battery intensity: {BATTERY_KG_PER_DELIVERED_KWH:.8f} kg/kWh delivered")


if __name__ == "__main__":
    main()
