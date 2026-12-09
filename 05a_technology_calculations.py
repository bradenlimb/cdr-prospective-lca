#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
05a_technology_calculations.py

Central deterministic results: every TRACI 2.1 midpoint category for each CDR
configuration, in every background database, per
functional unit (1 t gross atmospheric CO2 removed and durably stored).

WHAT IT DOES
    1. Builds the model inputs (plca_helpers.build_model_inputs): workbook
       inventories plus renewable+storage DAC, CO2 transport and storage,
       combustion-CO2 co-capture, DAC CO2 supply for mineralization, and the
       mineralization nickel credit.
    2. For each technology, sums quantity x background factor over all inputs
       and divides by gross CO2 removed (plca_helpers.technology_results).
    3. Writes the results in long format for R (Figures 2 and 3) and the SI.

PIPELINE POSITION
    After 04a-04f (background factors and constructed services).
    Before 05b, 05c, 06a and 07.

INPUTS (paths in config.py)
    _Technology Values All.xlsx                       foreground inventories ('Use')
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx
                                                      background factors per unit input
    export/renewable_storage_traci.csv                from 04e
    export/co2_transport_storage_traci.csv            from 04d

OUTPUTS
    Plotting/plot_long_traci_by_tech.xlsx       one sheet per impact/metric; Figure 2 and 07
    outputs/lci_contributions_all_impacts.csv   input contributions, all impacts/scenarios; 07
    Plotting/lci_contributions_long.csv         GWP / SSP2-RCP2.6 / six CDR subset; Figure 3
    Plotting/plot_long_traci_by_input.xlsx      background factors per unit input (reference)

Runs top to bottom from a terminal, or cell by cell (#%%) in Spyder.
Rewritten 2026-11-16 around plca_helpers.py; outputs verified identical to the
published run (tag rerun-verified-2026-11-16).
"""

#%% Imports -----------------------------------------------------------------------
from config import reset_ipython_namespace
reset_ipython_namespace()  # clears variables in Spyder; no-op in a terminal

import pandas as pd

from config import (CDR_TECHNOLOGIES, CONTRIB_ALL, CONTRIB_FIGURE3, TRACI_BY_INPUT,
                    TRACI_BY_TECH)
from plca_helpers import (add_scenario_columns, build_model_inputs, progress,
                          technology_results, traci_long_by_technology, write_sheets)

#%% Build the model inputs ------------------------------------------------------------
# Main cases only (the SI mineralization variants are run in 05b).
dict_traci, df_tech, tech_list, lca_list = build_model_inputs(include_si_cases=False)

#%% Calculate every technology in every database --------------------------------------
dict_tech_out = {}            # technology -> impacts per FU (rows = databases)
dict_tech_scenario_out = {}   # technology -> {database: input contributions per FU}
for tech in progress(tech_list):
    dict_tech_out[tech], dict_tech_scenario_out[tech] = technology_results(
        tech, dict_traci, df_tech, lca_list, storage_columns=True
    )

#%% Input contributions in long format (Figure 3 and SI) ------------------------------
rows = []
for tech, scenario_dict in dict_tech_scenario_out.items():
    meta = dict_tech_out[tech][["Scenario", "Year", "Plotting"]]
    for database, df_lci in scenario_dict.items():
        df_tmp = df_lci.reset_index()
        idx_col = df_lci.index.name or df_tmp.columns[0]
        df_long = df_tmp.melt(
            id_vars=idx_col,
            value_vars=[c for c in df_tmp.columns if c != idx_col],
            var_name="Impact",
            value_name="Value",
        ).rename(columns={idx_col: "LCI"})
        df_long["Technology"] = tech
        df_long["Scenario"] = meta.loc[database, "Scenario"]
        df_long["Scenario_full"] = database
        df_long["Year"] = meta.loc[database, "Year"]
        df_long["Plotting"] = meta.loc[database, "Plotting"]
        rows.append(df_long)

contributions = pd.concat(rows, ignore_index=True)[
    ["Technology", "Scenario", "Scenario_full", "Year", "Plotting", "LCI", "Impact", "Value"]
]
# Drop the undated base-ecoinvent rows; keep all impacts, scenarios and technologies.
contributions = contributions[contributions["Scenario"] != "Default"].reset_index(drop=True)
CONTRIB_ALL.parent.mkdir(parents=True, exist_ok=True)
contributions.to_csv(CONTRIB_ALL, index=False)

# Figure 3 subset: climate only, SSP2-RCP2.6, the six CDR configurations.
contributions[
    (contributions["Impact"] == "Global warming")
    & (contributions["Scenario"] == "SSP2-RCP26")
    & (contributions["Technology"].isin(CDR_TECHNOLOGIES))
].to_csv(CONTRIB_FIGURE3, index=False)
print(f"Wrote {CONTRIB_ALL} and {CONTRIB_FIGURE3}")

#%% Results by technology (Figure 2 and SI) ---------------------------------------------
write_sheets(traci_long_by_technology(dict_tech_out), TRACI_BY_TECH)
print(f"Wrote {TRACI_BY_TECH}")

#%% Background factors per unit of each input (reference workbook) ----------------------
# One sheet per impact; 'Technology' holds the input name so the file has the
# same layout as the by-technology workbook. Electricity is shown per MWh.
inputs_std = {}
for sheet_name, df in dict_traci.items():
    if not isinstance(df, pd.DataFrame) or df.empty:
        continue
    df = df.copy()
    if df.shape[0] > 1:
        df.iloc[0, :] = df.iloc[1, :]   # base-ecoinvent row shown with 2020 values
    if "Scenario" not in df.columns:
        df["Scenario"] = pd.NA
    if "Year" not in df.columns:
        df["Year"] = pd.NA
    add_scenario_columns(df)
    inputs_std[sheet_name] = df

impact_names = sorted({c for df in inputs_std.values() for c in df.columns
                       if c not in ("Scenario", "Year", "Plotting", "Area")})
base_meta = next(iter(inputs_std.values()))[["Scenario", "Year", "Plotting"]].copy()

by_input = {}
for impact in impact_names:
    wide = base_meta.copy()
    for name, df_in in inputs_std.items():
        wide[name] = df_in[impact] if impact in df_in.columns else pd.NA
    long = wide.melt(
        id_vars=["Scenario", "Year", "Plotting"],
        value_vars=[c for c in wide.columns if c not in ("Scenario", "Year", "Plotting", "Area")],
        var_name="Technology",
        value_name="Value",
    )
    long.loc[long["Technology"] == "Electricity Mix", "Value"] *= 1000   # per MWh
    by_input[impact] = long

write_sheets(by_input, TRACI_BY_INPUT)
print(f"Wrote {TRACI_BY_INPUT}")
