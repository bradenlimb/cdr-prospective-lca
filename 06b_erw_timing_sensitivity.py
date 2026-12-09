#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
06b_erw_timing_sensitivity.py

Enhanced rock weathering (ERW) timing sensitivity for the SI.

WHAT IT DOES
    The main ERW result divides life-cycle GHG emissions by the equilibrium
    (eventual) CO2 uptake. Weathering takes years to decades, so this step asks
    what the intensity looks like per tonne actually removed after a given
    elapsed time. Uptake is modelled as first-order: the realized fraction after
    t years is 1 - exp(-ln(10) * t / t90), where t90 is the time to reach 90 %
    of equilibrium uptake. Each of the 10,000 Monte Carlo draws is divided by
    that fraction.

    t90 = 5, 20 and 50 years and elapsed times of 5, 20, 50 and 100 years
    bracket the range discussed in decision 19 (ERW transport and timing).

PIPELINE POSITION
    Run after 06a_monte_carlo_analysis.py; 07 reads the output.
    The ERW timing results were originally produced by a temporary script
    kept outside the repository. On 2026-11-16 that calculation was moved
    here unchanged (open question Q16), so this script now reproduces those
    results exactly; only the file paths changed, and they are now relative
    to the repository.

INPUT
    outputs/monte_carlo_analysis/monte_carlo_draws_2020_rcp26.csv.gz   (from 06a)
OUTPUT
    outputs/monte_carlo_analysis/erw_timing_sensitivity_2020_RCP26.csv
"""

#%% Imports and paths -------------------------------------------------------------
import numpy as np
import pandas as pd

from config import MC_DRAWS_2020_RCP26, ERW_TIMING, MC_ITERATIONS

T90_YEARS = (5, 20, 50)
ELAPSED_YEARS = (5, 20, 50, 100)

#%% Load the 2020 SSP2-RCP2.6 ERW draws (kg CO2e per t gross equilibrium uptake) ---
draws = pd.read_csv(MC_DRAWS_2020_RCP26)
gwp = draws.loc[draws["Technology"] == "Enhanced Rock Weathering", "GWP"].to_numpy(float)
if len(gwp) != MC_ITERATIONS:
    raise RuntimeError(f"Expected {MC_ITERATIONS:,} ERW draws, found {len(gwp):,}")

#%% Rescale each draw to tonnes actually removed after the elapsed time ------------
rows = []
for t90 in T90_YEARS:
    for elapsed in ELAPSED_YEARS:
        fraction = 1 - np.exp(-np.log(10) * elapsed / t90)   # realized share of equilibrium uptake
        intensity = gwp / fraction                             # kg CO2e per realized t CO2
        net_fraction = 1 - intensity / 1000                    # CO2 removal efficiency / 100
        rows.append(
            {
                "Scenario": "SSP2-RCP26",
                "Background year": 2020,
                "Time to 90% uptake (years)": t90,
                "Elapsed time (years)": elapsed,
                "Realized fraction of equilibrium uptake": fraction,
                "Median lifecycle GHG per realized t CO2 (kg CO2e)": np.median(intensity),
                "Lifecycle GHG p05 per realized t CO2 (kg CO2e)": np.quantile(intensity, 0.05),
                "Lifecycle GHG p95 per realized t CO2 (kg CO2e)": np.quantile(intensity, 0.95),
                "Probability net removal": np.mean(intensity < 1000),
                "Median net removal fraction": np.median(net_fraction),
                "Net removal fraction p05": np.quantile(net_fraction, 0.05),
                "Net removal fraction p95": np.quantile(net_fraction, 0.95),
            }
        )

#%% Save ----------------------------------------------------------------------------
result = pd.DataFrame(rows)
result.to_csv(ERW_TIMING, index=False)
print(result.to_string(index=False))
print(f"Wrote {ERW_TIMING}")
