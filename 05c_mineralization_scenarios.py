#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
05c_mineralization_scenarios.py

SI table and figure for the three carbon mineralization (CMME) nickel
displacement cases (decisions 12 and 13): DAC CO2 with 100 %, 50 % or 0 %
class 1 nickel displacement. The industrial liquid-CO2 comparison was removed
on 2026-11-19 (decision 40).

WHAT IT DOES
    Reads the climate impact ratio and net removal of the three cases from 05b's
    workbook for every pathway and year, labels them, and writes a JSON table
    (read by 07) and a figure.

PIPELINE POSITION
    After 05b. Before 07.

INPUT
    Plotting/plot_long_traci_by_tech_sensitivity.xlsx   (from 05b; base cases only)
OUTPUTS
    export/carbon_mineralization_scenarios.json
    Publication/Figures/Figure S - Carbon mineralization scenarios.png

REFERENCE
    Ghaderi, S. et al. (2026). https://doi.org/10.1016/j.mineng.2026.110230
        (2.32 kg class 1 nickel per t olivine)
"""

#%% Imports, paths and case definitions ----------------------------------------------

from pathlib import Path
import json

import matplotlib.pyplot as plt
import pandas as pd


from config import TRACI_BY_TECH_SENS, CM_SCENARIOS_JSON, FIGURES_DIR

INPUT = TRACI_BY_TECH_SENS
JSON_OUTPUT = CM_SCENARIOS_JSON
FIGURE_OUTPUT = FIGURES_DIR / "Figure S - Carbon mineralization scenarios.png"

TECHNOLOGIES = {
    "Carbon Mineralization": {
        "Scenario label": "DAC CO2 + 100% Ni displacement",
        "CO2 source": "Direct air capture (electric-grid configuration)",
        "Nickel displacement": 1.0,
        "Classification": "Main CDR case",
        "Line color": "#0072B2",
        "Line style": "-",
    },
    "Carbon Mineralization - 50% Ni displacement (SI)": {
        "Scenario label": "DAC CO2 + 50% Ni displacement",
        "CO2 source": "Direct air capture (electric-grid configuration)",
        "Nickel displacement": 0.5,
        "Classification": "CDR sensitivity",
        "Line color": "#E69F00",
        "Line style": "--",
    },
    "Carbon Mineralization - 0% Ni displacement (SI)": {
        "Scenario label": "DAC CO2 + 0% Ni displacement",
        "CO2 source": "Direct air capture (electric-grid configuration)",
        "Nickel displacement": 0.0,
        "Classification": "Conservative CDR sensitivity",
        "Line color": "#D55E00",
        "Line style": ":",
    },
}


#%% Load and label the cases --------------------------------------------------------
def load_metric(sheet_name, output_name):
    data = pd.read_excel(INPUT, sheet_name=sheet_name)
    data = data[
        data["Technology"].isin(TECHNOLOGIES)
        & data["Scenario"].isin(["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"])
        & data["Year"].isin([2020, 2030, 2040, 2050])
    ][["Technology", "Scenario", "Year", "Value"]].copy()
    data = data.rename(columns={"Value": output_name})
    return data


def main():
    climate = load_metric("Climate impact ratio", "Climate impact ratio")
    net_removal = load_metric("Net Removal", "Net removal (tCO2)")
    results = climate.merge(net_removal, on=["Technology", "Scenario", "Year"])

    results["Scenario label"] = results["Technology"].map(
        lambda value: TECHNOLOGIES[value]["Scenario label"]
    )
    results["CO2 source"] = results["Technology"].map(
        lambda value: TECHNOLOGIES[value]["CO2 source"]
    )
    results["Nickel displacement"] = results["Technology"].map(
        lambda value: TECHNOLOGIES[value]["Nickel displacement"]
    )
    results["Classification"] = results["Technology"].map(
        lambda value: TECHNOLOGIES[value]["Classification"]
    )
    results["Net removal status"] = results["Climate impact ratio"].map(
        lambda value: "Net removal" if value < 1 else "Not net removing"
    )
    results = results[
        [
            "Scenario label",
            "Classification",
            "CO2 source",
            "Nickel displacement",
            "Scenario",
            "Year",
            "Climate impact ratio",
            "Net removal (tCO2)",
            "Net removal status",
        ]
    ].sort_values(["Scenario", "Year", "Nickel displacement"], ascending=[True, True, False])

    definitions = []
    for technology, details in TECHNOLOGIES.items():
        definitions.append(
            {
                "Scenario label": details["Scenario label"],
                "Classification": details["Classification"],
                "CO2 source": details["CO2 source"],
                "Nickel product": "Class 1 refined nickel",
                "Nickel displacement": details["Nickel displacement"],
                "Allocation method": "System expansion",
                "Model technology label": technology,
            }
        )

    payload = {
        "definitions": definitions,
        "results": results.to_dict(orient="records"),
        "notes": [
            "The recovered nickel yield is 2.32 kg Class 1 nickel per tonne of olivine.",
            "The main case assumes one-to-one displacement of the ecoinvent 3.9.1 global market for Class 1 nickel.",
            "The 50% and 0% cases change only the nickel displacement fraction.",
            "All TRACI impacts use one metric tonne of atmospheric CO2 removed and durably stored as the common functional unit.",
            "A climate impact ratio below 1 kg CO2e emitted per kg CO2 stored indicates net removal before considering storage reversal.",
        ],
    }

    JSON_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUTPUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    figure_scenarios = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
    titles = ["SSP2-Base", "SSP2-RCP2.6", "SSP2-RCP1.9"]
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.2), sharey=True)

    for axis, pathway, title in zip(axes, figure_scenarios, titles):
        subset = results[results["Scenario"] == pathway]
        for technology, details in TECHNOLOGIES.items():
            label = details["Scenario label"]
            line = subset[subset["Scenario label"] == label].sort_values("Year")
            axis.plot(
                line["Year"],
                line["Climate impact ratio"],
                label=label,
                color=details["Line color"],
                linestyle=details["Line style"],
                marker="o",
                linewidth=2,
                markersize=4,
            )
        axis.axhline(1, color="#222222", linewidth=1, alpha=0.75)
        axis.set_title(title, fontsize=11, weight="bold")
        axis.set_xticks([2020, 2030, 2040, 2050])
        axis.grid(axis="y", color="#D9D9D9", linewidth=0.7)
        axis.spines[["top", "right"]].set_visible(False)

    axes[0].set_ylabel("kg CO2e emitted per kg CO2 stored")
    fig.supxlabel("Year", y=0.1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("Carbon mineralization: nickel displacement cases", fontsize=13, weight="bold")
    fig.tight_layout(rect=[0, 0.12, 1, 0.93])
    FIGURE_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE_OUTPUT, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"Wrote {JSON_OUTPUT}")
    print(f"Wrote {FIGURE_OUTPUT}")


if __name__ == "__main__":
    main()
