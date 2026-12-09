#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
05b_sensitivity_calculations.py

One-at-a-time +/-20 % sensitivity screen (decision 20) and the SI
mineralization cases (decision 13).

WHAT IT DOES
    Runs the same model as 05a (plca_helpers) for every technology, including
    two SI mineralization variants (50 % and 0 % nickel displacement). For each technology it runs a base case and, for
    every background factor sheet, a +20 % and a -20 % case in which that
    sheet's factors are scaled. Scaling the factor of one input is equivalent
    to scaling that input's contribution, so the screen shows which inputs
    drive each result (Figure 4).

    Result labels: '<technology>' for the base case and
    '<technology>__<input>__+20%' / '__-20%' for the perturbed cases.

PIPELINE POSITION
    After 05a. 05c, 07 and Figure 4 read the output.

INPUTS
    Same as 05a (paths in config.py).

OUTPUT
    Plotting/plot_long_traci_by_tech_sensitivity.xlsx   one sheet per impact/metric

Rewritten 2026-11-16 around plca_helpers.py; output verified identical to the
published run (tag rerun-verified-2026-11-16). Before that date this script
also overwrote 05a's contribution and by-input files.
"""

#%% Imports -----------------------------------------------------------------------
from config import reset_ipython_namespace
reset_ipython_namespace()  # clears variables in Spyder; no-op in a terminal

from config import TRACI_BY_TECH_SENS
from plca_helpers import (build_model_inputs, progress, technology_results,
                          traci_long_by_technology, write_sheets)

#%% Settings ------------------------------------------------------------------------
SENSITIVITY_PCT = 0.20   # +/-20 % (decision 20; also the Monte Carlo foreground range)

#%% Build the model inputs, including the SI mineralization cases ---------------------
dict_traci, df_tech, tech_list, lca_list = build_model_inputs(include_si_cases=True)

# Base case plus a +X % and -X % case for every factor sheet.
pct_label = int(SENSITIVITY_PCT * 100)
sens_cases = {"Base": {}}
for lci in dict_traci:
    sens_cases[f"{lci}__+{pct_label}%"] = {lci: 1 + SENSITIVITY_PCT}
    sens_cases[f"{lci}__-{pct_label}%"] = {lci: 1 - SENSITIVITY_PCT}

#%% Run every technology x case -------------------------------------------------------
dict_tech_out = {}
for tech in progress(tech_list):
    for case_name, scalers in sens_cases.items():
        label = tech if case_name == "Base" else f"{tech}__{case_name}"
        dict_tech_out[label], _ = technology_results(
            tech, dict_traci, df_tech, lca_list, factor_scalers=scalers,
            storage_columns=False,
        )

#%% Write -------------------------------------------------------------------------------
write_sheets(traci_long_by_technology(dict_tech_out), TRACI_BY_TECH_SENS)
print(f"Wrote {TRACI_BY_TECH_SENS}")
