#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
07_build_supporting_information.py

Builds the Supporting Information (SI) workbook for the manuscript
"Prospective Life Cycle Assessment of Four Carbon Dioxide Removal Pathways"
directly from the frozen model outputs, so every number in the SI can be traced
back to a script output instead of being pasted by hand.

WHY THIS SCRIPT EXISTS
    The SI used for the November 2026 working draft had been assembled by hand
    and several result sheets were left over from an earlier model state (for
    example the 'Global warming' and 'CM scenarios' sheets no longer matched the
    manuscript). Rebuilding the SI from outputs removes that failure mode and
    answers Reviewer 1 / Reviewer 3 requests for transparent, reproducible
    inventories and results.

PIPELINE POSITION
    Run after 05a, 05b, 05c, 06a and 06b:
        python 05a_technology_calculations.py
        python 05b_sensitivity_calculations.py
        python 05c_mineralization_scenarios.py
        python 06a_monte_carlo_analysis.py ...
        python 07_build_supporting_information.py

INPUTS (all relative to the repository root)
    _Technology Values All.xlsx                       foreground inventories ('Use' + source sheets)
    Plotting/plot_long_traci_by_tech.xlsx            deterministic TRACI results from 05a
    outputs/lci_contributions_all_impacts.csv        deterministic contributions from 05a (all impacts, 7 technologies)
    Plotting/plot_long_traci_by_tech_sensitivity.xlsx  +/-20% one-at-a-time results from 05b
    export/carbon_mineralization_scenarios.json      nickel-displacement cases from 05c
    outputs/monte_carlo_analysis/monte_carlo_summary.csv       Monte Carlo summary from 06a
    outputs/monte_carlo_analysis/monte_carlo_convergence.csv   Monte Carlo convergence from 06a
    outputs/monte_carlo_analysis/erw_timing_sensitivity_2020_RCP26.csv  ERW timing cases
    outputs/monte_carlo_parameter_approval/Monte_Carlo_Parameter_Ranges.xlsx  approved ranges
    data/si_static_sheets.xlsx                       literature-comparison table (static input)
    data/background_identifiers/*.csv                public identifiers of the background activities
                                                     (names, geographies, units, UUIDs, scenario
                                                     mapping); regenerated here from the 04f JSON
                                                     whenever that file is present

  ecoinvent-derived inputs (licensed; not in the public repository, decision 37).
  Needed only for the confidential reviewer workbook; regenerate them with 01-04f:
    export/background_activity_metadata/all_background_metadata.json   (04f)
    export/background_activity_metadata/nickel_class_1.csv             (04b)
    data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx  (04a, 04b)
    export/co2_transport_storage_traci.csv                             (04d)
    export/renewable_storage_traci.csv, renewable_storage_components_gwp.csv,
        renewable_storage_assumptions.csv                              (04e)
    outputs/monte_carlo_analysis/native_background_library.csv.gz,
        cts_distance_factors.csv                                       (06a)

OUTPUTS
    Publication/Limb et al - Supplementary Information.xlsx      public SI: foreground data,
        results and background identifiers, no ecoinvent database values
    Publication/Limb et al - Reviewer-Only Background Data (Confidential).xlsx
        ecoinvent-derived values for peer review only (written only when the
        ecoinvent-derived inputs above are present; never published or committed)

CONVENTIONS (see decisions 02, 03, 31, 32 and 33 in the project record)
    Functional unit (FU): 1 metric tonne of GROSS atmospheric (or recently biogenic)
        CO2 removed and durably stored.
    CO2 removal efficiency (%) = 100 x (1 - life cycle GHG [kg CO2e] / 1000 kg CO2).
        Same quantity as the former 'net-removal fraction' x 100 (Sanchez et al. 2025,
        RSC Sustainability 3, 1424-1433, doi:10.1039/D4SU00552J).
    Scenario labels: SSP2-Base (business-as-usual SSP2 baseline without new climate
        policy, roughly 6.5 W m-2 by 2100; Riahi et al. 2017), SSP2-RCP2.6, SSP2-RCP1.9
        (IMAGE pathways as implemented in premise).
    Only CDR pathways are reported. Fossil post-combustion capture (PCCC) and the
        industrial liquid-CO2 mineralization case were removed on 2026-11-19
        (decisions 39 and 40).

LICENSING (decision 37)
    The ecoinvent licence allows publishing LCIA results of the study's own product
    systems but not disaggregated database values. The public SI therefore keeps
    foreground data, results and activity identifiers only. Per-activity impact
    factors, supplier exchanges, dataset documentation and the other ecoinvent-derived
    inputs go only into the confidential reviewer workbook.

Structured as #%% cells so it can be stepped through in Spyder, and also runs top
to bottom from a terminal.
"""

#%% 0. Imports and paths ---------------------------------------------------------
# Standard scientific stack only (pandas, numpy, openpyxl); no Brightway needed,
# because this step only reformats outputs that earlier scripts already produced.
import json
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
TECH_WORKBOOK = ROOT / "_Technology Values All.xlsx"
TRACI_LONG = ROOT / "Plotting/plot_long_traci_by_tech.xlsx"
CONTRIB_LONG = ROOT / "outputs/lci_contributions_all_impacts.csv"  # 05a output, all impacts (the Plotting copy is filtered to GWP for Figure 3)
SENS_LONG = ROOT / "Plotting/plot_long_traci_by_tech_sensitivity.xlsx"
CM_JSON = ROOT / "export/carbon_mineralization_scenarios.json"
MC_DIR = ROOT / "outputs/monte_carlo_analysis"
MC_RANGES = ROOT / "outputs/monte_carlo_parameter_approval/Monte_Carlo_Parameter_Ranges.xlsx"
STATIC = ROOT / "data/si_static_sheets.xlsx"
BG_IDS_DIR = ROOT / "data/background_identifiers"
OUTPUT = ROOT / "Publication/Limb et al - Supplementary Information.xlsx"

# ecoinvent-derived inputs (git-ignored; present only on a machine with the
# licensed Brightway project). Used for the confidential reviewer workbook only.
METADATA_JSON = ROOT / "export/background_activity_metadata/all_background_metadata.json"
CONFIDENTIAL_INPUTS = {
    "metadata": METADATA_JSON,
    "traci_workbook": ROOT / "data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx",
    "cts": ROOT / "export/co2_transport_storage_traci.csv",
    "cts_stages": ROOT / "export/co2_transport_storage_stages.csv",
    "cts_distance": MC_DIR / "cts_distance_factors.csv",
    "renewable": ROOT / "export/renewable_storage_traci.csv",
    "renewable_components": ROOT / "export/renewable_storage_components_gwp.csv",
    "renewable_assumptions": ROOT / "export/renewable_storage_assumptions.csv",
    "mc_library": MC_DIR / "native_background_library.csv.gz",
    "nickel": ROOT / "export/background_activity_metadata/nickel_class_1.csv",
}
CONFIDENTIAL_OUTPUT = ROOT / "Publication/Limb et al - Reviewer-Only Background Data (Confidential).xlsx"

# Lower tail of renewable-plus-storage DAC in the Monte Carlo (Figure 5). The
# numbers come from the confidential native background library (rows 5 and 136
# of outputs/monte_carlo_analysis/native_background_library.csv.gz) and the
# 06a bootstrap (seed + 1); they are written here because the library is not
# public (decision 37). Checked on 2026-11-20 by replaying both draws.
LFP_TAIL_NOTE = (
    "Two of the 500 native ecoinvent 3.9.1 joint background draws give negative values for the LFP battery chain "
    "('market for battery, Li-ion, LFP, rechargeable, prismatic', GLO): -33.3 and -279.5 kg CO2e per kg, against a median "
    "of 14.0. In both, the sampled production amount of the ecoinvent dataset 'electrorefining of copper, anode' (GLO, "
    "reference product anode slime), which lies in the battery's copper supply chain, falls within 0.0002 of zero. That "
    "production exchange (1 kg) carries a normal uncertainty distribution with mean 0.003 and standard deviation 0.072 in "
    "ecoinvent, apparently carried over from the by-product amount of the original multi-output process, so a draw near "
    "zero makes the upstream supply of that dataset very large and negative. The two draws are each selected 18 times in "
    "the 10,000 bootstrapped iterations (36 in all, 0.36%), and 14 of the 10,000 renewable-plus-storage DAC values are "
    "negative (2020 SSP2-RCP2.6). With all draws the renewable-plus-storage DAC result is a median of 125.87 kg CO2e/t "
    "(p05 99.52, p95 160.61, minimum -105.17); without the 36 affected draws it is 125.95 (p05 99.91, p95 160.66, minimum "
    "75.84). No other pathway uses the LFP battery. The draws are retained: native ecoinvent uncertainty is propagated as "
    "sampled, without trimming, as for every other pathway. They produce the long lower tail of the renewable-plus-storage "
    "DAC distribution in Figure 5."
)

# Wording for the renewable-plus-storage DAC supply (decision 36). The battery's
# power-to-energy ratio is deliberately not mentioned.
RENEWABLE_SUPPLY = ("U.S.-SERC PV with LFP battery storage supplying the full daily load "
                    "(best-case annual energy balance; no curtailment)")

# The six CDR configurations in manuscript order (the only technologies reported).
CDR_TECHS = [
    "Biomass Burial",
    "Carbon Mineralization",
    "DAC (Electric Grid)",
    "DAC (Natural Gas)",
    "DAC (Renewable + Storage)",
    "Enhanced Rock Weathering",
]
SCENARIOS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
SCENARIO_LABELS = {"SSP2-Base": "SSP2-Base", "SSP2-RCP26": "SSP2-RCP2.6", "SSP2-RCP19": "SSP2-RCP1.9"}
YEARS = [2020, 2030, 2040, 2050]

# TRACI 2.1 midpoint categories and their units per functional unit.
IMPACTS = {
    "Global warming": "kg CO2e / t CO2 removed",
    "Acidification": "kg SO2e / t CO2 removed",
    "Eutrophication": "kg N eq / t CO2 removed",
    "Smog": "kg O3 eq / t CO2 removed",
    "Ozone depletion": "kg CFC-11 eq / t CO2 removed",
    "Respiratory effects": "kg PM2.5 eq / t CO2 removed",
    "Carcinogenics": "CTUh / t CO2 removed",
    "Non carcinogenics": "CTUh / t CO2 removed",
    "Ecotoxicity": "CTUe / t CO2 removed",
}

#%% 1. Small helpers for consistent sheet formatting ------------------------------
HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=13)


def add_title(ws, title, note=None):
    """Write a bold title in A1 and an optional wrapped explanatory note in A2."""
    ws["A1"] = title
    ws["A1"].font = TITLE
    if note:
        ws["A2"] = note
        ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[2].height = max(30, 15 * (len(note) // 150 + 1))
    return 4  # first free row after title + note + blank row


def write_table(ws, df, start_row, number_format="0.000"):
    """Write a DataFrame with a shaded bold header row; returns next free row."""
    for j, col in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=j, value=str(col))
        cell.font = BOLD
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for j, value in enumerate(row, start=1):
            if isinstance(value, (np.floating, float)) and np.isnan(value):
                value = None
            if isinstance(value, np.generic):
                value = value.item()
            cell = ws.cell(row=i, column=j, value=value)
            if isinstance(value, float):
                cell.number_format = number_format
    return start_row + len(df) + 2


def autosize(ws, max_width=60):
    """Set column widths from content length (capped) so sheets are readable."""
    widths = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None or cell.row <= 2:
                continue
            widths[cell.column] = max(widths.get(cell.column, 8), min(max_width, len(str(cell.value)) + 2))
    for col, width in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = width


#%% 2. Load model outputs ---------------------------------------------------------
# Deterministic TRACI results (05a). One sheet per impact, long format:
# Scenario | Year | Plotting | Technology | Value  (value per functional unit).
traci = pd.read_excel(TRACI_LONG, sheet_name=None)

# Deterministic foreground contributions (05a), all impacts / scenarios / years.
contrib = pd.read_csv(CONTRIB_LONG)
contrib = contrib[contrib["Technology"].isin(CDR_TECHS) & (contrib["Scenario"] != "Default")]

# Monte Carlo outputs (06a) and ERW timing cases (06b).
mc_summary = pd.read_csv(MC_DIR / "monte_carlo_summary.csv")
mc_convergence = pd.read_csv(MC_DIR / "monte_carlo_convergence.csv")
erw_timing = pd.read_csv(MC_DIR / "erw_timing_sensitivity_2020_RCP26.csv")

# Carbon-mineralization scenario cases (05c).
cm = json.loads(CM_JSON.read_text())

# Foreground inventory workbook ('Use' sheet = study-scale inventories; the
# 'CO2 Removal (tCO2e)' column is the GROSS removal used as the FU denominator).
use = pd.read_excel(TECH_WORKBOOK, sheet_name="Use", index_col=0)
REMOVAL = "CO2 Removal (tCO2e)"


def wide(sheet, techs, value_scale=1.0):
    """Pivot one long TRACI sheet into Technology x (scenario, year) columns."""
    df = traci[sheet]
    df = df[df["Technology"].isin(techs) & df["Scenario"].isin(SCENARIOS)].copy()
    df["Case"] = df["Scenario"].map(SCENARIO_LABELS) + " " + df["Year"].astype(int).astype(str)
    order = [f"{SCENARIO_LABELS[s]} {y}" for s in SCENARIOS for y in YEARS]
    out = df.pivot_table(index="Technology", columns="Case", values="Value").reindex(columns=order)
    return (out * value_scale).reindex(techs).reset_index()


#%% 3. Normalized foreground inventory (per functional unit) ----------------------
# Mirrors the logic in 05a_technology_calculations.py:
#   * every 'Use' row is divided by its gross removal (t CO2) -> amount per t CO2;
#   * the carbon-mineralization row is restored from the old economic-allocation
#     basis (divide by the allocation fraction) before system expansion;
#   * its industrial-CO2 exchange is supplied by grid DAC (atmospheric CO2);
#   * recovered nickel (2.32 kg per t olivine; Ghaderi et al. 2026) is an avoided product.
cmme_src = pd.read_excel(TECH_WORKBOOK, sheet_name="Mineralization - VT Direct V2", index_col=0)
allocation = cmme_src.loc["Totals Economic Allocation", "Mining (kg)"] / cmme_src.loc["Totals", "Mining (kg)"]
NI_YIELD = 2.32  # kg class 1 nickel per tonne olivine (Ghaderi et al. 2026, Minerals Engineering 243, 110230)


def per_fu(tech, col):
    return float(use.loc[tech, col] / use.loc[tech, REMOVAL])


cmme_olivine = per_fu("Carbon Mineralization", "Mining (kg)") / allocation

# Co-captured combustion CO2 per FU, as computed by 05a (decisions 15 and 43):
# the workbook holds MJ natural gas (LHV); the model links it to furnace heat
# at 0.967 MJ heat per MJ gas, and 0.0622 kg CO2 per MJ heat is co-captured.
_cocap = pd.read_excel(TRACI_LONG, sheet_name="Combustion CO2 co-captured")
_removal = pd.read_excel(TRACI_LONG, sheet_name="Removal")
_sel = lambda df: float(df[(df["Technology"] == "DAC (Natural Gas)") & (df["Year"] == 2020)]["Value"].iloc[0])
dac_cocaptured_kg = _sel(_cocap) / _sel(_removal) * 1000
dac_heat_linked_mj = dac_cocaptured_kg / 0.0622222222222222
rows = [
    # Technology, item, amount, unit, treatment, source
    ("DAC (all configurations)", "Natural gas for the calciner (LHV)", per_fu("DAC (Natural Gas)", "Natural Gas Heat (MJ)"), "MJ gas", f"Foreground input; linked as {dac_heat_linked_mj:,.0f} MJ furnace heat (ecoinvent industrial furnace, 0.967 MJ heat per MJ gas; decision 43)", "Keith et al. 2018 KOH/Ca-looping process: 5.25 GJ natural gas (LHV) per t atmospheric CO2 captured ('DAC - NG' sheet; Q17)"),
    ("DAC (Natural Gas)", "Natural-gas combined-cycle electricity", per_fu("DAC (Natural Gas)", "Natural Gas Electricity (kWh)"), "kWh", "Foreground input", "Keith et al. 2018 (366 kWh per t atmospheric CO2 captured)"),
    ("DAC (Electric Grid)", "U.S.-SERC grid electricity", per_fu("DAC (Electric Grid)", "Electricity Mix (kWh)"), "kWh", "Foreground input", "Keith et al. 2018 (366 kWh per t atmospheric CO2 captured)"),
    ("DAC (Renewable + Storage)", f"{RENEWABLE_SUPPLY} electricity", per_fu("DAC (Electric Grid)", "Electricity Mix (kWh)"), "kWh delivered", "Foreground input; 0.85 round-trip efficiency, one full cycle per day, 15-yr battery life; best case (decision 36)", "04e_build_renewable_storage.py (NREL 2024 ATB storage assumptions)"),
    ("DAC (all configurations)", "Atmospheric CO2 pipeline transport (200 km), injection and storage", 1000.0, "kg CO2", "Foreground service; 50/200/500 km in Monte Carlo. CO2 leaves the DAC plant at 15 MPa (Keith et al. 2018), so initial compression is not added (decision 42)", "premise USA CTS activity without its initial compression (50 km pipeline, booster, 3 km well) + 150 km increment from Nohl et al. 2025"),
    ("DAC (all configurations)", "Co-captured natural-gas combustion CO2 sent to storage", dac_cocaptured_kg, "kg CO2", "Fossil CO2 stored; NOT counted as atmospheric removal", "Direct CO2 of the ecoinvent furnace heat (0.0622 kg CO2/MJ heat); Keith et al. 2018 report 0.30 t per t (decision 43)"),
    ("Carbon Mineralization", "Olivine mining and supply", cmme_olivine, "kg", "Foreground input (restored, unallocated basis)", "Ghaderi et al. 2026 (Virginia Tech direct mineralization inventory)"),
    ("Carbon Mineralization", "Glycine", per_fu("Carbon Mineralization", "Glycine (kg)") / allocation, "kg", "Foreground input", "Ghaderi et al. 2026"),
    ("Carbon Mineralization", "Electricity (grinding, carbonation, metal recovery)", per_fu("Carbon Mineralization", "Electricity Mix (kWh)") / allocation, "kWh", "Foreground input", "Ghaderi et al. 2026"),
    ("Carbon Mineralization", "DAC-derived atmospheric CO2 supply", per_fu("Carbon Mineralization", "Industrial CO2 (kg)") / allocation, "kg CO2", "Supplied by modular grid-DAC factor", "This study (decision 11)"),
    ("Carbon Mineralization", "Recovered class 1 nickel (avoided product)", -cmme_olivine / 1000 * NI_YIELD, "kg Ni", "Substitution credit; 100% (main), 50%, 0% displacement", "2.32 kg Ni per t olivine (Ghaderi et al. 2026)"),
    ("Biomass Burial", "Perennial-grass cultivation and harvest (dry biomass)", per_fu("Biomass Burial", "Biomass Cultivation (kg)"), "kg dry matter", "Foreground input; ecoinvent 'miscanthus production' (RoW) per kg dry matter", "ecoinvent 3.9.1 (fertiliser, field operations, harvest, field N2O). The feedstock is a perennial grass represented by the ecoinvent 'miscanthus production' activity, chosen because ecoinvent has a cultivation dataset for it; the carbon fraction (0.451) is the mean of the measured miscanthus (0.445) and lowland switchgrass (0.457) values, which bound its Monte Carlo range (decisions 35 and 41)"),
    ("Biomass Burial", "Biomass and construction-material transport", per_fu("Biomass Burial", "Transport (t*km)"), "t km", "Foreground input", "Biomass-burial engineering inventory"),
    ("Biomass Burial", "Electricity for drying and compression", per_fu("Biomass Burial", "Electricity Mix (kWh)"), "kWh", "Foreground input", "Biomass-burial engineering inventory"),
    ("Biomass Burial", "Excavation (pit and berm)", per_fu("Biomass Burial", "Excavation (m3)"), "m3", "Foreground input", "Biomass-burial engineering inventory"),
    ("Biomass Burial", "Polymer liner material", per_fu("Biomass Burial", "Plastic Sheets (kg)"), "kg", "Foreground input", "Biomass-burial engineering inventory"),
    ("Biomass Burial", "Site clearing (land-use change proxy)", per_fu("Biomass Burial", "Land Use Change (ha)"), "ha", "Foreground input", "Biomass-burial engineering inventory"),
    ("Biomass Burial", "Retained-carbon fraction (in FU denominator)", 0.9, "fraction", "Central value; triangular 0.80/0.90/1.00", "Decision 18 / 32"),
    ("Enhanced Rock Weathering", "Olivine mining", per_fu("Enhanced Rock Weathering", "Mining (kg)"), "kg", "Foreground input", "AIST olivine inventory; Rustandi et al. 2025"),
    ("Enhanced Rock Weathering", "Olivine transport (474.9 km weighted one-way)", per_fu("Enhanced Rock Weathering", "Transport (t*km)"), "t km", "Foreground input; return trip excluded", "AIST quarry routing table (949.8 km round trip / 2)"),
    ("Enhanced Rock Weathering", "Crushing, sorting and grinding electricity", per_fu("Enhanced Rock Weathering", "Electricity Mix (kWh)"), "kWh", "Foreground input", "AIST olivine inventory; supplier interviews"),
    ("Enhanced Rock Weathering", "Diesel equipment", per_fu("Enhanced Rock Weathering", "Diesel Combustion (MJ)"), "MJ", "Foreground input", "AIST olivine inventory"),
    ("Enhanced Rock Weathering", "Field spreading (40 t olivine/ha)", per_fu("Enhanced Rock Weathering", "Spreading (ha)"), "ha", "Foreground input", "Beerling et al. 2025 application rate"),
    ("Enhanced Rock Weathering", "Uptake basis", 1.0, "fraction of equilibrium uptake", "Central = equilibrium; t90 = 5/20/50 yr timing cases", "Decision 19"),
]
fg_inventory = pd.DataFrame(rows, columns=["Technology", "Foreground item or assumption", "Amount per functional unit", "Unit", "Model treatment", "Source or derivation"])

#%% 4. Unit-process inventory tables (study scale and per FU) ---------------------
# Reviewer 3 asked for one table per unit process with inputs, outputs, emissions,
# data sources and calculations. The source sheets in _Technology Values All.xlsx
# list each process step (rows) against the linked inventory flows (columns).
# Here every non-zero cell becomes one table row, at the study scale and per FU.
UNIT_PROCESS_SHEETS = {
    # sheet name: (technology label, label columns, gross removal t CO2, divisor for allocation, source)
    "DAC - Grid": ("DAC (Electric Grid / Renewable + Storage)", 1, use.loc["DAC (Electric Grid)", REMOVAL], 1.0, "Keith et al. 2018"),
    "DAC - NG": ("DAC (Natural Gas)", 1, use.loc["DAC (Natural Gas)", REMOVAL], 1.0, "Keith et al. 2018"),
    "Mineralization - VT Direct V2": ("Carbon Mineralization", 1, use.loc["Carbon Mineralization", REMOVAL], 1.0, "Ghaderi et al. 2026"),
    "Biomass Burial": ("Biomass Burial", 2, use.loc["Biomass Burial", REMOVAL], 1.0, "Biomass-burial engineering inventory"),
    "AIST EWR Conference": ("Enhanced Rock Weathering", 1, use.loc["Enhanced Rock Weathering", REMOVAL], 1.0, "AIST olivine inventory; Rustandi et al. 2025"),
}
wb_src = load_workbook(TECH_WORKBOOK, data_only=True)
up_rows = []
for sheet, (tech, n_label_cols, removal_t, _, source) in UNIT_PROCESS_SHEETS.items():
    ws_src = wb_src[sheet]
    header = [c.value for c in ws_src[1]]
    section = None
    for row in ws_src.iter_rows(min_row=2):
        labels = [row[k].value for k in range(n_label_cols)]
        first = labels[0]
        if isinstance(first, str) and first.startswith(("EcoInvent", "LCI", "Totals", "GWP")):
            break
        if n_label_cols == 2:
            section = first or section
            process = labels[1]
        else:
            process = first
        if process is None:
            continue
        for k in range(n_label_cols, len(header)):
            flow, value = header[k], row[k].value
            if flow is None or not isinstance(value, (int, float)) or value == 0:
                continue
            is_removal = "Sequest" in str(flow)
            up_rows.append({
                "Technology": tech,
                "Process group": section if n_label_cols == 2 else "",
                "Unit process": process,
                "Flow (column in source sheet)": flow.strip(),
                "Direction": "Output: CO2 taken up / stored (gross removal)" if is_removal else "Input (linked ecoinvent/premise activity)",
                "Amount at study scale": float(value),
                "Amount per functional unit": float(value) / (removal_t if not is_removal else removal_t),
                "Source": source,
                "Source sheet": sheet,
            })

# Biomass cultivation and harvest (decision 35, Q18/Q23). The quantity sits in
# the side calculations of the 'Biomass Burial' sheet (Q38 = buried dry biomass),
# not in the process-by-flow grid read above, so it is added explicitly at the
# end of the biomass-burial group.
cultivation_kg = float(wb_src["Biomass Burial"]["Q38"].value)
biomass_removal_t = use.loc["Biomass Burial", REMOVAL]
last_biomass = max(i for i, row in enumerate(up_rows) if row["Technology"] == "Biomass Burial")
up_rows.insert(last_biomass + 1, {
    "Technology": "Biomass Burial",
    "Process group": "Operation",
    "Unit process": "Biomass cultivation and harvest (dry matter)",
    "Flow (column in source sheet)": "Biomass Cultivation (kg)",
    "Direction": "Input (linked ecoinvent/premise activity)",
    "Amount at study scale": cultivation_kg,
    "Amount per functional unit": cultivation_kg / biomass_removal_t,
    "Source": "ecoinvent 'miscanthus production' (RoW), per kg dry matter. The feedstock is a perennial grass represented by this activity, chosen because ecoinvent has a cultivation dataset for it; the carbon fraction (0.451) is the mean of the measured miscanthus (0.445) and lowland switchgrass (0.457) values, which bound its Monte Carlo range (decisions 35 and 41)",
    "Source sheet": "Biomass Burial (cell Q38)",
})
unit_process = pd.DataFrame(up_rows)
UP_NOTE = ("Each row is one non-zero exchange of one unit process in '_Technology Values All.xlsx'. Direct combustion and "
           "process emissions of the inputs (for example diesel combustion, natural-gas combustion, electricity generation) are "
           "carried by the linked ecoinvent 3.9.1 / premise activities; the only foreground emission tracked separately is "
           "natural-gas combustion CO2 at the DAC calciner, which is co-captured and stored (see 'Foreground inventories'). "
           "Carbon-mineralization rows are on the full process basis (before the economic allocation used in the original "
           "submission). Study-scale amounts are per year of plant operation (DAC: 0.98 Mt/yr atmospheric CO2; mineralization: "
           "1 Mt/yr olivine) or per deployment (biomass burial: one 1-ha burial cell; ERW: 12,010 t olivine).")

#%% 5. Removal accounting per functional unit (Reviewer 3: net, stored, avoided) ---
# For each configuration and scenario-year: gross removal (1 t), life cycle GHG,
# net removal, CO2 removal efficiency, total CO2 stored, co-captured fossil CO2,
# and the nickel substitution credit (reported separately, never as removal).
ghg = traci["Global warming"]
ni = contrib[(contrib["Impact"] == "Global warming") & (contrib["LCI"] == "Nickel, class 1")]
co_cap = fg_inventory.loc[fg_inventory["Foreground item or assumption"].str.startswith("Co-captured"), "Amount per functional unit"].iloc[0]
# CMME buys atmospheric CO2 from grid DAC (1.000448 t per t mineralized); that
# supply co-captures calciner CO2 at the DACCS rate, which is stored geologically
# through the same CO2 transport and storage chain (Q36, confirmed 2026-11-20).
cmme_dac_supply_t = per_fu("Carbon Mineralization", "Industrial CO2 (kg)") / allocation / 1000
STORAGE_FORM = {
    "DAC (Natural Gas)": "Geological (pipeline and injection)",
    "DAC (Electric Grid)": "Geological (pipeline and injection)",
    "DAC (Renewable + Storage)": "Geological (pipeline and injection)",
    "Carbon Mineralization": "Mineral carbonate",
    "Biomass Burial": "Buried biomass",
    "Enhanced Rock Weathering": "Weathering products (dissolved and solid inorganic carbon)",
}
acct = []
for _, r in ghg[ghg["Technology"].isin(CDR_TECHS) & ghg["Scenario"].isin(SCENARIOS)].iterrows():
    tech, scen, year, kg = r["Technology"], r["Scenario"], int(r["Year"]), float(r["Value"])
    credit = ni[(ni["Technology"] == tech) & (ni["Scenario"] == scen) & (ni["Year"] == year)]["Value"].sum()
    if tech.startswith("DAC"):
        cocaptured = co_cap / 1000
    elif tech == "Carbon Mineralization":
        cocaptured = co_cap / 1000 * cmme_dac_supply_t
    else:
        cocaptured = 0.0
    stored = 1.0 + cocaptured
    mineralized = 1.0 if tech == "Carbon Mineralization" else 0.0
    geological = (1.0 if tech.startswith("DAC") else 0.0) + cocaptured
    acct.append({
        "Technology": tech, "Scenario": SCENARIO_LABELS[scen], "Year": year,
        "Gross atmospheric CO2 removed (t)": 1.0,
        "Life cycle GHG emissions (t CO2e)": kg / 1000,
        "Net CO2 removed (t)": 1 - kg / 1000,
        "CO2 removal efficiency (%)": 100 * (1 - kg / 1000),
        "Total CO2 stored (t)": stored,
        "of which co-captured fossil CO2 (t)": cocaptured,
        "of which mineralized (t)": mineralized,
        "of which geological (t)": geological,
        "Storage of the atmospheric CO2": STORAGE_FORM[tech],
        "Nickel substitution credit included in life cycle GHG (t CO2e)": credit / 1000,
        "Avoided fossil emissions (t)": 0.0,
    })
removal_accounting = pd.DataFrame(acct)

#%% 6. Monte Carlo, sensitivity and carbon-mineralization tables -------------------
mc = mc_summary[mc_summary["Technology"].str.startswith(tuple(CDR_TECHS))].copy()
mc["Scenario"] = mc["Scenario"].map(SCENARIO_LABELS).fillna(mc["Scenario"])
mc["Median CO2 removal efficiency (%)"] = 100 * mc["Median net removal fraction"]
mc["CO2 removal efficiency p05 (%)"] = 100 * mc["Net removal fraction p05"]
mc["CO2 removal efficiency p95 (%)"] = 100 * mc["Net removal fraction p95"]
mc["Probability of net removal"] = mc["Probability lifecycle GHG < gross CO2"]
mc = mc[["Scenario", "Year", "Technology", "Iterations", "Median GWP", "GWP p05", "GWP p95", "Mean GWP",
         "GWP standard deviation", "Median CO2 removal efficiency (%)", "CO2 removal efficiency p05 (%)",
         "CO2 removal efficiency p95 (%)", "Probability of net removal"]]
mc = mc.rename(columns={"Median GWP": "Median life cycle GHG (kg CO2e/t)", "GWP p05": "p05 (kg CO2e/t)",
                        "GWP p95": "p95 (kg CO2e/t)", "Mean GWP": "Mean (kg CO2e/t)",
                        "GWP standard deviation": "Standard deviation (kg CO2e/t)"})

timing = erw_timing.copy()
timing["Median CO2 removal efficiency (%)"] = 100 * timing["Median net removal fraction"]
timing["CO2 removal efficiency p05 (%)"] = 100 * timing["Net removal fraction p05"]
timing["CO2 removal efficiency p95 (%)"] = 100 * timing["Net removal fraction p95"]
timing = timing.drop(columns=["Median net removal fraction", "Net removal fraction p05", "Net removal fraction p95"])

# +/-20% one-at-a-time screen (05b). Technology labels look like
# '<base technology>__<input>__<+20%|-20%>' in the sensitivity output.
sens = pd.read_excel(SENS_LONG, sheet_name="Global warming")
base = sens[sens["Technology"].isin(CDR_TECHS)][["Scenario", "Year", "Technology", "Value"]].rename(columns={"Value": "Base GWP"})
pert = sens[sens["Technology"].str.contains("__", regex=False)].copy()
parts = pert["Technology"].str.split("__", n=2, expand=True)
pert["Base technology"], pert["Input"], pert["Direction"] = parts[0], parts[1], parts[2]
pert = pert[pert["Base technology"].isin(CDR_TECHS)]
pert = pert.merge(base, left_on=["Scenario", "Year", "Base technology"], right_on=["Scenario", "Year", "Technology"], suffixes=("", "_b"))
pert["Delta GWP (kg CO2e/t)"] = pert["Value"] - pert["Base GWP"]
pert = pert[(pert["Scenario"] == "SSP2-RCP26") & pert["Year"].isin([2020, 2050]) & (pert["Delta GWP (kg CO2e/t)"].abs() > 1e-9)]
sensitivity = pert[["Scenario", "Year", "Base technology", "Input", "Direction", "Base GWP", "Value", "Delta GWP (kg CO2e/t)"]]
sensitivity = sensitivity.rename(columns={"Base GWP": "Baseline GWP (kg CO2e/t)", "Value": "Perturbed GWP (kg CO2e/t)"})
sensitivity["Scenario"] = sensitivity["Scenario"].map(SCENARIO_LABELS)
sensitivity = sensitivity.sort_values(["Base technology", "Year", "Input", "Direction"])

cm_results = pd.DataFrame(cm["results"])
cm_results["CO2 removal efficiency (%)"] = 100 * (1 - cm_results["Climate impact ratio"])
cm_results["Scenario"] = cm_results["Scenario"].map(SCENARIO_LABELS)
cm_results = cm_results.drop(columns=["Net removal (tCO2)"]).rename(columns={"Climate impact ratio": "Life cycle GHG (t CO2e / t gross CO2 stored)"})

#%% 7. Multi-impact summary (2020 SSP2-RCP2.6 values; 2020 -> 2050 RCP1.9 change) --
summary_rows = []
for tech in CDR_TECHS:
    rec = {"Technology": tech}
    for imp, unit in IMPACTS.items():
        d = traci[imp]
        rec[f"{imp} ({unit})"] = float(d[(d.Technology == tech) & (d.Scenario == "SSP2-RCP26") & (d.Year == 2020)]["Value"].iloc[0])
    summary_rows.append(rec)
multi_2020 = pd.DataFrame(summary_rows)
change_rows = []
for tech in CDR_TECHS:
    rec = {"Technology": tech}
    for imp in IMPACTS:
        d = traci[imp]
        a = float(d[(d.Technology == tech) & (d.Scenario == "SSP2-RCP26") & (d.Year == 2020)]["Value"].iloc[0])
        b = float(d[(d.Technology == tech) & (d.Scenario == "SSP2-RCP19") & (d.Year == 2050)]["Value"].iloc[0])
        rec[f"{imp} change (%)"] = "n.a." if a <= 0 or b < 0 else 100 * (b / a - 1)
    change_rows.append(rec)
multi_change = pd.DataFrame(change_rows)

#%% 8. Contributions (all technologies, scenarios, years, impacts) -----------------
contrib_out = contrib[contrib["Technology"].isin(CDR_TECHS)].copy()
contrib_out = contrib_out[contrib_out["Value"] != 0]
contrib_out["Scenario"] = contrib_out["Scenario"].map(SCENARIO_LABELS)
contrib_out = contrib_out[["Technology", "Scenario", "Year", "Impact", "LCI", "Value"]].rename(
    columns={"LCI": "Foreground input", "Value": "Contribution per functional unit"})
contrib_out["Year"] = contrib_out["Year"].astype(int)

#%% 9. Background activity identifiers (public) -----------------------------------
# Identifying fields only: no impact factors, exchange amounts or dataset text
# (decision 37). When the 04f metadata JSON is present (licensed machine) the
# CSVs are regenerated from it, so they cannot go stale; otherwise the committed
# CSVs are used, so the public SI can be rebuilt without ecoinvent files.
BG_ID_COLUMNS = {
    "activities.csv": ("activities", ["Model input", "Activity name", "Reference product", "Geography", "Unit",
                                      "ecoinvent activity UUID", "ecoinvent product UUID", "Note"]),
    "scenario_mapping.csv": ("scenario_activities", ["Model input", "Database", "Scenario", "Year", "Activity name",
                                                     "Reference product", "Geography", "Unit"]),
    "constructed_inputs.csv": ("constructed_inputs", ["Model input", "Status", "Source", "Definition"]),
}
if METADATA_JSON.exists():
    bg_meta = json.loads(METADATA_JSON.read_text())
    BG_IDS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (key, columns) in BG_ID_COLUMNS.items():
        pd.DataFrame(bg_meta[key])[columns].to_csv(BG_IDS_DIR / filename, index=False, lineterminator="\n")
bg_ids = {f: pd.read_csv(BG_IDS_DIR / f, keep_default_na=False) for f in BG_ID_COLUMNS}

#%% 10. Write the workbook ----------------------------------------------------------
wb = Workbook()
ws = wb.active
ws.title = "README"
r = add_title(ws, "Supporting Information - Prospective Life Cycle Assessment of Four Carbon Dioxide Removal Pathways",
              "Generated by 07_build_supporting_information.py from the frozen model outputs. Do not edit numbers by hand; rerun the script.")
readme = [
    ("Functional unit", "1 metric tonne of gross atmospheric (or recently biogenic) CO2 removed and durably stored."),
    ("CO2 removal efficiency (%)", "100 x (1 - life cycle GHG emissions / gross atmospheric CO2 removed). 0% = life cycle emissions equal gross removal (1,000 kg CO2e/t)."),
    ("Scenarios", "IMAGE SSP2-Base (the business-as-usual SSP2 baseline without new climate policy, reaching roughly 6.5 W m-2 by 2100, close to RCP6.0; Riahi et al. 2017), SSP2-RCP2.6 and SSP2-RCP1.9 as implemented in premise; 2020, 2030, 2040, 2050."),
    ("Background", "ecoinvent 3.9.1 cutoff transformed with premise 2.2.9; TRACI 2.1 midpoints; GWP100 excludes non-fossil CO2."),
    ("Deterministic vs Monte Carlo", "Result sheets named after impact categories and 'Removal accounting' are deterministic central results. 'Monte Carlo summary' reports GWP medians and 5th-95th percentiles from 10,000 draws; the GWP medians differ from the deterministic values by less than 1.5%. The Monte Carlo covers GWP only."),
    ("Correction 2026-11-16", "ERW and biomass-burial results are normalized to gross removal (decision 32). Earlier drafts divided by gross removal minus a static emission estimate."),
    ("Inventory updates 2026-11-16", "DAC energy follows Keith et al. 2018 (5.25 GJ natural-gas heat + 366 kWh per t atmospheric CO2; decision 34). Biomass burial includes cultivation and harvest of a perennial-grass feedstock, represented by the ecoinvent 'miscanthus production' activity (RoW) because ecoinvent has a cultivation dataset for it; the carbon fraction (0.451) is the mean of the measured miscanthus (0.445) and lowland switchgrass (0.457) values, which bound its Monte Carlo range (decisions 35 and 41). See 'Methods notes'."),
    ("Inventory updates 2026-11-20", "Initial CO2 compression removed from the transport and storage service, because Keith et al. (2018) deliver CO2 at 15 MPa (decision 42). Keith's 5.25 GJ natural gas is fuel input (LHV) and is linked to ecoinvent furnace heat at 0.967 MJ heat per MJ gas; co-captured CO2 is 0.316 t per t (decision 43). The Monte Carlo background multiplier for natural-gas heat applies to its upstream part only (decision 44). DAC and carbon mineralization results changed; biomass burial and ERW did not. See 'Methods notes'."),
    ("Carbon Mineralization", "'Carbon Mineralization' in this workbook = CMME (coupled carbon mineralization and metal extraction) in the manuscript."),
    ("Renewable + storage DAC", f"{RENEWABLE_SUPPLY}. A best case; see 'Methods notes' (decision 36)."),
    ("Scope", "Only the six CDR configurations are reported. Fossil post-combustion capture (not CDR) and the industrial liquid-CO2 mineralization comparison were removed from the study (decisions 39 and 40)."),
    ("ecoinvent data (public vs confidential)", "The ecoinvent licence does not allow ecoinvent database values to be published. This workbook therefore contains foreground data, results of the study's own product systems and the identifiers of every background activity ('BG activities', 'BG scenarios'), but no per-activity impact factors, supplier exchanges, dataset documentation or other ecoinvent-derived values. Those are provided to the reviewers of es-2026-05596h only, in the separate file 'Limb et al - Reviewer-Only Background Data (Confidential).xlsx', which is not published or redistributed (decision 37). Anyone with an ecoinvent 3.9.1 licence can regenerate them with scripts 01-04f of the code repository."),
]
r = write_table(ws, pd.DataFrame(readme, columns=["Item", "Definition"]), r)
contents = [
    ("Foreground inventories", "Normalized foreground exchanges per functional unit with sources."),
    ("Unit process inventories", "Every non-zero exchange of every unit process at study scale and per functional unit."),
    ("Inclusion-exclusion", "Processes included in and excluded from each system boundary."),
    ("Removal accounting", "Gross removal, life cycle GHG, net removal, efficiency, total stored CO2 (mineralized and geological), co-captured CO2, nickel credit."),
    ("CO2 removal efficiency", "Deterministic CO2 removal efficiency (%) for every configuration, scenario and year."),
    ("<impact> sheets", "Deterministic TRACI 2.1 results per functional unit for every configuration, scenario and year."),
    ("Contributions", "Foreground-input contributions for every configuration, scenario, year and impact category."),
    ("Multi-impact summary", "2020 SSP2-RCP2.6 midpoint results and 2020 to 2050 SSP2-RCP1.9 percent changes."),
    ("Monte Carlo summary / convergence / parameter ranges", "Uncertainty results, convergence checks and the approved input distributions."),
    ("ERW timing", "Realized life cycle intensity and efficiency for t90 = 5, 20, 50 years."),
    ("Sensitivity +-20%", "One-at-a-time perturbation results behind Figure 4."),
    ("CM scenarios", "Carbon mineralization (CMME) with 100%, 50% and 0% nickel displacement."),
    ("Methods notes", "Scenario definitions, temporal conventions and the prospective-uncertainty limitation."),
    ("Literature comparison", "Cross-study comparison on each study's own basis."),
    ("BG activities", "Identifiers of every linked ecoinvent 3.9.1 background activity (name, reference product, geography, unit, activity and product UUIDs) and the constructed background services. No ecoinvent values."),
    ("BG scenarios", "The same activities resolved in the base database and the 12 premise scenario-year databases, by name. No ecoinvent values."),
]
write_table(ws, pd.DataFrame(contents, columns=["Sheet", "Contents"]), r)
autosize(ws, 110)

ws = wb.create_sheet("Foreground inventories")
r = add_title(ws, "Foreground inventories normalized to the functional unit",
              "Amounts per tonne of gross atmospheric CO2 removed and durably stored. Background activity names and UUIDs are on the 'BG activities' and 'BG scenarios' sheets; ecoinvent-derived values are in the confidential reviewer workbook (see README).")
write_table(ws, fg_inventory, r, "0.0000")
autosize(ws)

ws = wb.create_sheet("Unit process inventories")
r = add_title(ws, "Unit-process inventory tables", UP_NOTE)
write_table(ws, unit_process, r, "0.0000")
autosize(ws)

ws = wb.create_sheet("Inclusion-exclusion")
r = add_title(ws, "System boundary: included and excluded processes",
              "Included processes are those with non-zero exchanges in 'Unit process inventories'. Excluded processes are not represented in the foreground inventory.")
incl = pd.DataFrame([
    ("DACCS (all)", "Air contactor and calciner energy (natural-gas heat; NG, grid, or PV+LFP electricity); co-capture of calciner CO2; compression to 15 MPa within the DAC plant electricity (Keith et al. 2018); 200 km pipeline, booster, injection and geological storage (premise USA CTS activity without initial compression + Nohl et al. pipeline increment); PV and battery manufacture (renewable case).",
     "DAC plant construction and decommissioning; sorbent/solvent make-up chemicals; water; monitoring, reporting and verification (MRV); storage leakage."),
    ("Biomass burial", "Miscanthus cultivation and harvest (fertiliser, field operations, harvest, field N2O; ecoinvent miscanthus production); biomass and construction-material transport; electricity for drying and compression; excavation of pit and berm; polymer liner; site clearing (land-use change proxy); retained-carbon fraction 0.80-1.00.",
     "Soil carbon change at the source field; indirect land-use change; long-term site monitoring; post-closure management beyond the liner and cover."),
    ("Enhanced rock weathering", "Olivine mining (diesel, explosives within the mining activity), crushing, sorting and grinding electricity, transport (474.9 km weighted one-way), field spreading; equilibrium CO2 uptake with t90 timing cases.",
     "Soil N2O and other field emission changes; displacement of agricultural lime; downstream fate of weathering products; MRV; trace-metal release."),
    ("Carbon mineralization", "Olivine mining and supply; glycine; electricity for grinding, carbonation and metal recovery; DAC-derived atmospheric CO2 (grid-DAC supply chain incl. heat and CTS); class 1 nickel substitution credit.",
     "Reactor plant construction; glycine recovery or loss beyond the inventoried make-up; carbonate product handling and end use; nickel refining beyond class 1 equivalence."),
], columns=["Pathway", "Included", "Excluded (not in foreground inventory)"])
write_table(ws, incl, r)
for col in "BC":
    ws.column_dimensions[col].width = 90
ws.column_dimensions["A"].width = 24
for row in ws.iter_rows(min_row=r + 1):
    for cell in row:
        cell.alignment = Alignment(wrap_text=True, vertical="top")

ws = wb.create_sheet("Removal accounting")
r = add_title(ws, "Removal accounting per functional unit (deterministic)",
              "Distinguishes gross removal, life cycle emissions, net removal, total stored CO2 (including co-captured fossil CO2 for DAC and for the DAC supply to CMME, which is stored geologically), where it is stored (mineralized or geological), the nickel substitution credit, and avoided fossil emissions (none for CDR pathways). For biomass burial and ERW the stored CO2 is neither mineralized nor geological; see the storage column.")
write_table(ws, removal_accounting, r, "0.0000")
autosize(ws)

ws = wb.create_sheet("CO2 removal efficiency")
r = add_title(ws, "CO2 removal efficiency (%), deterministic", "100 x (1 - life cycle GHG / 1,000 kg CO2).")
eff = wide("Global warming", CDR_TECHS)
for c in eff.columns[1:]:
    eff[c] = 100 * (1 - eff[c] / 1000)
write_table(ws, eff, r, "0.0")
autosize(ws)

ws = wb.create_sheet("Units")
r = add_title(ws, "Units of the impact sheets")
write_table(ws, pd.DataFrame(list(IMPACTS.items()), columns=["Sheet / impact category", "Unit"]), r)
autosize(ws)

for imp, unit in IMPACTS.items():
    ws = wb.create_sheet(imp[:31])
    r = add_title(ws, f"{imp} ({unit}), deterministic central results")
    write_table(ws, wide(imp, CDR_TECHS), r, "0.000E+00" if imp in ("Carcinogenics", "Non carcinogenics", "Ozone depletion") else "0.000")
    autosize(ws)

ws = wb.create_sheet("Contributions")
r = add_title(ws, "Foreground contributions (deterministic) for every configuration, scenario, year and impact category",
              "Negative values for carbon mineralization are the class 1 nickel substitution credit, not negative physical emissions.")
write_table(ws, contrib_out, r, "0.000E+00")
autosize(ws)

ws = wb.create_sheet("Multi-impact summary")
r = add_title(ws, "TRACI midpoint results (2020 SSP2-RCP2.6) and change to 2050 SSP2-RCP1.9",
              "n.a. where the mineralization credit makes a total zero or negative, so a percent change would be misleading.")
r = write_table(ws, multi_2020, r, "0.000E+00")
write_table(ws, multi_change, r, "0.0")
autosize(ws, 28)

ws = wb.create_sheet("Monte Carlo summary")
r = add_title(ws, "Monte Carlo results (10,000 combined foreground-background draws per scenario-year)",
              "Native ecoinvent 3.9.1 draws (500, bootstrapped as complete rows) scaled to deterministic premise scenario-year factors; see 'Methods notes'.")
r = write_table(ws, mc, r, "0.00")
ws.cell(row=r + 1, column=1, value="Note on the DAC (Renewable + Storage) lower tail: " + LFP_TAIL_NOTE).alignment = Alignment(wrap_text=False)
autosize(ws, 30)

ws = wb.create_sheet("Monte Carlo convergence")
r = add_title(ws, "Monte Carlo convergence (running medians and percentiles by iteration count)")
conv = mc_convergence[mc_convergence["Technology"].str.startswith(tuple(CDR_TECHS))].copy()
conv["Scenario"] = conv["Scenario"].map(SCENARIO_LABELS).fillna(conv["Scenario"])
write_table(ws, conv, r, "0.00")
autosize(ws, 30)

ws = wb.create_sheet("Monte Carlo parameter ranges")
r = add_title(ws, "Approved Monte Carlo input distributions (decision 22)",
              "Approval record of 2026-11-03; central values recomputed from the current model on 2026-11-16 (gross-removal basis, "
              "decision 32; see the note in the table). Reproduced with current terminology: the former 'Net-removal fraction' is "
              "reported as 'CO2 removal efficiency' (decision 31). Rows for fossil post-combustion capture were removed with "
              "PCCC (decision 39), and the summary counts reflect the remaining parameters.")
# Updates applied when copying; the approval record itself is not edited.
MC_RANGE_RELABEL = {
    "Net-removal fraction": "CO2 removal efficiency",
    "DAC NG; DAC grid; PCCC": "DAC NG; DAC grid",
    "Keep year, climate pathway, nickel displacement, PCCC capture rate, and liquid-CO2 comparison cases distinct.":
        "Keep year, climate pathway and nickel displacement cases distinct.",
    "Nickel displacement and PCCC capture-rate cases remain separate.": "Nickel displacement cases remain separate.",
    "Regeneration heat demand": "Calciner natural gas, LHV (linked as 0.967 MJ furnace heat per MJ gas; decision 43)",
}
MC_RANGE_DROP = {"Post Combustion CCS", "PCCC interpretation"}   # decision 39
mc_ranges = pd.read_excel(MC_RANGES, sheet_name=None, header=None)
_params = mc_ranges["Parameter ranges"]
_header = _params.index[_params[0] == "Include in MC?"][0]
_table = _params.loc[_header + 1:].dropna(how="all")
_kept = _table[~_table.isin(MC_RANGE_DROP).any(axis=1)]
MC_RANGE_COUNTS = {
    "Parameters proposed for sampling": int((_kept[0] == "Yes").sum()),
    "Discrete scenario choices": int((_kept[5] == "Discrete scenarios").sum()),
}
assert int((_table[0] == "Yes").sum()) == 24 and int((_table[5] == "Discrete scenarios").sum()) == 2, \
    "Approval record changed; re-check the PCCC row removal and the summary counts."
for name, df in mc_ranges.items():
    ws.cell(row=r, column=1, value=name).font = BOLD
    r += 1
    for row in df.itertuples(index=False):
        if any(v in MC_RANGE_DROP for v in row if isinstance(v, str)):
            continue
        if isinstance(row[0], str) and row[0] in MC_RANGE_COUNTS:
            row = (row[0], MC_RANGE_COUNTS[row[0]], *row[2:])
        for j, v in enumerate(row, start=1):
            if not (isinstance(v, float) and np.isnan(v)):
                if isinstance(v, str):
                    for old, new in MC_RANGE_RELABEL.items():
                        v = v.replace(old, new)
                ws.cell(row=r, column=j, value=v.item() if isinstance(v, np.generic) else v)
        r += 1
    r += 1
autosize(ws, 50)

ws = wb.create_sheet("ERW timing")
r = add_title(ws, "ERW uptake timing cases, 2020 SSP2-RCP2.6",
              "First-order uptake f(t) = 1 - exp(-ln(10) t / t90). Burdens occur at application; removal accrues over time.")
write_table(ws, timing, r, "0.000")
autosize(ws, 30)

ws = wb.create_sheet("Sensitivity +-20%")
r = add_title(ws, "One-at-a-time +/-20% foreground sensitivity of GWP (Figure 4)", "Local screen, not an uncertainty interval.")
write_table(ws, sensitivity, r, "0.00")
autosize(ws)

ws = wb.create_sheet("CM scenarios")
r = add_title(ws, "Carbon mineralization (CMME): nickel displacement cases (deterministic)",
              "Recovered nickel yield 2.32 kg class 1 nickel per tonne olivine (Ghaderi et al. 2026). CO2 is supplied by grid DAC in every case.")
r = write_table(ws, pd.DataFrame(cm["definitions"]), r)
write_table(ws, cm_results, r, "0.000")
autosize(ws)

ws = wb.create_sheet("Methods notes")
r = add_title(ws, "Methods notes")
_nc = traci["Non carcinogenics"]
biomass_noncarc = float(_nc[(_nc.Technology == "Biomass Burial") & (_nc.Scenario == "SSP2-RCP26") & (_nc.Year == 2020)]["Value"].iloc[0])
notes = [
    ("Scenarios", "SSP2-Base: the business-as-usual IMAGE SSP2 baseline without new climate policy, reaching roughly 6.5 W m-2 of radiative forcing by 2100, close to RCP6.0 (Riahi et al. 2017; labeled 'RCP6.0' in the original submission). SSP2-RCP2.6 and SSP2-RCP1.9: IMAGE SSP2 mitigation pathways reaching about 2.6 and 1.9 W/m2 radiative forcing in 2100 (consistent with well-below-2 C and 1.5 C goals)."),
    ("premise", "Twelve databases (3 scenarios x 4 years) generated from ecoinvent 3.9.1 cutoff with premise 2.2.9 and IMAGE; foreground quantities are unchanged by the transformation."),
    ("Prospective uncertainty limitation", "The premise databases each contain malformed triangular uncertainty records that produce singular technosphere matrices, so they were not sampled directly. Native ecoinvent 3.9.1 joint draws were bootstrapped and scaled to deterministic premise scenario-year central factors. In plain terms: 500 joint ecoinvent 3.9.1 Monte Carlo samples were generated; each of the 10,000 iterations draws one of them at random, expresses each background factor as a ratio to its median across the 500 samples, and applies that ratio to the central premise factor for the scenario and year. The premise databases were not sampled because 151 triangular uncertainty records in each database are incorrectly specified, and the LCA calculation fails when they are sampled."),
    ("Biomass timing", "Mature perennial-grass stand, represented by miscanthus (one annual harvest cohort); stand establishment, which takes two to five years depending on soil fertility (Pyter et al. 2009), is not modeled; retained-carbon fraction triangular 0.80/0.90/1.00 in the functional-unit denominator."),
    ("ERW timing", "Central result = equilibrium uptake (10,907 t CO2 for 12,010 t olivine). Timing cases t90 = 5, 20, 50 yr evaluated at 5, 20, 50 and 100 yr."),
    ("Sensitivity", "+/-20% one-at-a-time perturbation of each foreground quantity; identical step size makes elasticities comparable across inputs and pathways."),
    ("Gross-removal correction (2026-11-16)", "ERW denominator = 10,907.4 t gross uptake (was 9,582.9 t net of static emissions); biomass denominator = 413,370.8 t x 0.9 retention = 372,033.75 t (was 394,963 t). DAC and mineralization unchanged."),
    ("DAC energy basis (2026-11-16)", "All DAC configurations, and the grid-DAC CO2 supplied to carbon mineralization, use Keith et al. (2018): 5.25 GJ natural gas (LHV) and 366 kWh electricity per t atmospheric CO2 captured, with CO2 delivered at 15 MPa (plant scale 0.98 Mt/yr atmospheric CO2). Co-captured natural-gas combustion CO2 = 0.316 t per t atmospheric CO2 (decision 43). Earlier drafts used 4.03 GJ + 336 kWh, which divided plant totals by total CO2 output including co-captured combustion CO2 (decision 34)."),
    ("Biomass cultivation (2026-11-16)", "The feedstock is a perennial grass. Its cultivation and harvest are represented by the ecoinvent 3.9.1 'miscanthus production' activity (RoW, per kg dry matter: fertiliser, field operations, harvest, field N2O), chosen because ecoinvent has a cultivation dataset for it. The biomass carbon fraction (0.451 kg C per kg dry matter) is the mean of the measured miscanthus (0.445) and lowland switchgrass (0.457) values, which bound its Monte Carlo range (decision 41). 672 kg dry biomass per t gross CO2. The biogenic CO2 uptake in the dataset has no TRACI factor, so stored carbon is not counted twice. Soil carbon change at the source field and indirect land-use change are excluded (decision 35)."),
    ("CO2 compression (2026-11-20)", "Keith et al. (2018) include compression of the captured CO2 to 15 MPa in their 366 kWh per t. The premise 'carbon dioxide compression, transport and storage' activity (Qiu et al. 2022, after Koornneef et al. 2008) also compresses CO2 to 11 MPa before its 50 km pipeline, so that initial compression (its compression-facility exchanges and 0.116 of its 0.118 kWh per kg) is excluded. The pipeline, a booster from 11 to 15 MPa at the well (0.00175 kWh per kg, estimated as dense-phase pumping), the 3 km injection well and storage are kept (decision 42)."),
    ("Natural gas basis (2026-11-20)", "Keith et al. (2018) report natural gas consumed on a lower-heating-value basis (Figure 2; 0.30 t gas CO2 per t atmospheric CO2 for 5.25 GJ). The linked ecoinvent 'heat production, natural gas, at industrial furnace low-NOx >100kW' is per MJ of heat and burns 1.034 MJ gas (LHV) per MJ heat (96.7% efficiency), so 5,250 MJ gas is linked as 5,076 MJ heat. Its direct CO2 (0.0622 kg per MJ heat) is captured, giving 0.316 t co-captured CO2 per t atmospheric CO2 (Keith et al. report 0.30 t) (decision 43)."),
    ("Monte Carlo treatment of natural-gas heat (2026-11-20)", "The sampled background multiplier for natural-gas heat is applied to the upstream part of the heat factor only; the direct combustion CO2 is fixed and co-captured. Earlier runs scaled the whole heat factor before subtracting the fixed CO2, which widened the DAC and carbon mineralization intervals and gave slightly negative 5th percentiles for 2050 grid and renewable DAC (decision 44)."),
    ("Carbon mineralization carbon balance (2026-11-20)", f"The atmospheric CO2 mineralized in the CMME process is supplied by the grid-powered DAC configuration ({cmme_dac_supply_t:.3f} t per t mineralized, including a 0.045% process loss). This supply carries the same co-capture accounting as the DACCS configurations: {co_cap / 1000:.3f} t of fossil CO2 from the natural-gas calciner per t of atmospheric CO2 is co-captured and sent to geological storage through the same CO2 transport and storage chain (200 km pipeline, booster, injection and storage; no initial compression), and its burdens are inside the CMME life cycle GHG. Only the mineralized atmospheric CO2 counts as gross removal. Total CO2 stored is {1 + co_cap / 1000 * cmme_dac_supply_t:.3f} t per t: 1 t mineralized and {co_cap / 1000 * cmme_dac_supply_t:.3f} t geological (see 'Removal accounting'; Q36)."),
    ("Monte Carlo lower tail of renewable + storage DAC", LFP_TAIL_NOTE),
    ("Renewable + storage DAC as a best case", f"{RENEWABLE_SUPPLY}. The configuration is a best case: every delivered kWh passes through the battery (0.85 round-trip efficiency), with one full cycle per day over a 15-year battery life, so storage is implicitly sized to the full daily load. Curtailment, multi-day and seasonal shortfalls, backup supply and storage balance-of-system are not modeled (decision 36)."),
    ("Negative biomass non-carcinogenic result (Q21)", f"Biomass burial's TRACI non-carcinogenic result is negative ({biomass_noncarc:.5f} CTUh/t in 2020 SSP2-RCP2.6) because of 'Biomass Cultivation'. In the ecoinvent 'miscanthus production' dataset, zinc taken up by the harvested crop exceeds zinc applied to the field, so the dataset records a net negative emission of zinc to agricultural soil; this single flow accounts for more than 99.9% of the negative characterized flows of the cultivation activity."),
]
write_table(ws, pd.DataFrame(notes, columns=["Topic", "Note"]), r)
ws.column_dimensions["A"].width = 32
ws.column_dimensions["B"].width = 140

# Static sheet (literature comparison).
static = load_workbook(STATIC)
for name in static.sheetnames:
    src_ws = static[name]
    dst = wb.create_sheet(name[:31])
    for row in src_ws.iter_rows(values_only=True):
        dst.append(list(row))
    for cell in dst[1]:
        cell.font = BOLD
    autosize(dst)

ws = wb.create_sheet("BG activities")
r = add_title(ws, "ecoinvent 3.9.1 background activities (identifiers only)",
              "Base-database activities linked to each model input. Electricity Mix and Electricity Mix SERC are separate labels "
              "linked to the same US-SERC activity. Impact factors, supplier exchanges and dataset documentation are not published "
              "(ecoinvent licence; decision 37); they are in the confidential reviewer workbook.")
r = write_table(ws, bg_ids["activities.csv"], r)
ws.cell(row=r, column=1, value="Constructed background services").font = BOLD
write_table(ws, bg_ids["constructed_inputs.csv"], r + 1)
autosize(ws)

ws = wb.create_sheet("BG scenarios")
r = add_title(ws, "Background activity mapping across the premise databases (by name)",
              "Each model input resolved in ecoinvent 3.9.1 cutoff ('Default') and the 12 premise 2.2.9 scenario-year databases.")
write_table(ws, bg_ids["scenario_mapping.csv"], r)
autosize(ws)

for sheet in wb.worksheets:
    sheet.freeze_panes = None
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUTPUT)
print(f"Wrote {OUTPUT}")

#%% 11. Confidential reviewer workbook (ecoinvent-derived values) ------------------
# Written only on a machine that has the licensed, git-ignored inputs. Never
# commit or publish the output (it is git-ignored too).
missing = [str(p.relative_to(ROOT)) for p in CONFIDENTIAL_INPUTS.values() if not p.exists()]
if missing:
    print("Skipped the confidential reviewer workbook; ecoinvent-derived inputs not present:\n  " + "\n  ".join(missing))
else:
    meta = json.loads(METADATA_JSON.read_text())
    cw = Workbook()
    ws = cw.active
    ws.title = "Cover"
    ws["A1"] = "CONFIDENTIAL: reviewer-only background data"
    ws["A1"].font = Font(bold=True, size=14, color="C00000")
    cover = [
        "For peer review of manuscript es-2026-05596h (Environmental Science & Technology) only.",
        "Not for publication, redistribution or any other use. Do not post, share or cite this file.",
        "Contains values derived from the licensed ecoinvent 3.9.1 cutoff database (and premise 2.2.9 scenario databases built "
        "from it). The ecoinvent licence does not allow these values to be published, so they are omitted from the public "
        "Supporting Information and the public code repository (decision 37).",
        "Generated by 07_build_supporting_information.py from the same files the model reads, so every number in the public "
        "SI can be checked against these values.",
    ]
    for i, text in enumerate(cover, start=3):
        ws.cell(row=i, column=1, value=text).alignment = Alignment(wrap_text=True, vertical="top")
    sheets_index = [
        ("BG factors used by 05a", "TRACI 2.1 factors per unit of each model input, for the base database and the 12 premise scenario-year databases, exactly as read by 05a (04a/04b workbook)."),
        ("BG impacts", "The same factors as exported by 04f, including the constructed 'DAC CO2 supply' composite."),
        ("BG activities (full)", "Activity identifiers with Brightway codes, EcoSpold file names and classifications."),
        ("BG scenarios (full)", "Scenario-year activity mapping with Brightway codes."),
        ("BG suppliers", "First-level technosphere exchanges (amounts) of each base-database activity."),
        ("BG documentation", "ecoinvent dataset documentation text, once per distinct base activity."),
        ("CO2 transport and storage", "Factors per kg CO2 for 200 km transport and storage (04d) and the 50 km / 200 km / per-km values used in the Monte Carlo (06a)."),
        ("PV + LFP electricity", "Factors per delivered kWh for PV with LFP battery storage, the PV and battery component GWP values, and the assumptions (04e)."),
        ("Nickel metadata", "Metadata, documentation and suppliers of the class 1 nickel market (substitution credit)."),
        ("MC background library", "The 500 native ecoinvent Monte Carlo draws per background input used by 06a (GWP, kg CO2e per unit input)."),
    ]
    r = write_table(ws, pd.DataFrame(sheets_index, columns=["Sheet", "Contents"]), 9)
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 140

    def area_split(index):
        """'ecoinvent391_cutoff_SSP2-RCP26_2020' -> ('SSP2-RCP2.6', 2020); base -> ('Default', 0)."""
        parts = str(index).split("_")
        if len(parts) < 4:
            return "Default", 0
        return SCENARIO_LABELS.get(parts[2], parts[2]), int(parts[3])

    def factor_table(frame, first_cols=None):
        frame = frame.copy()
        frame.insert(0, "Year", [area_split(i)[1] for i in frame.index])
        frame.insert(0, "Scenario", [area_split(i)[0] for i in frame.index])
        frame.insert(0, "Database", frame.index)
        if first_cols:
            for k, v in reversed(list(first_cols.items())):
                frame.insert(0, k, v)
        return frame.reset_index(drop=True)

    def conf_sheet(title, heading, note, tables, fmt="0.000E+00"):
        sheet = cw.create_sheet(title[:31])
        row = add_title(sheet, heading, note)
        for label, table in tables:
            if label:
                sheet.cell(row=row, column=1, value=label).font = BOLD
                row += 1
            row = write_table(sheet, table, row, fmt)
        autosize(sheet)
        sheet["A1"].font = Font(bold=True, size=13, color="C00000")
        return sheet

    traci_raw = pd.read_excel(CONFIDENTIAL_INPUTS["traci_workbook"], sheet_name=None, index_col=0)
    # The factor workbook still holds sheets for inputs removed with PCCC and the
    # liquid-CO2 case (decisions 39 and 40); no modeled case reads them.
    removed_inputs = {"Natural Gas Turbine", "Liquid CO2"}
    used = pd.concat([factor_table(df, {"Model input": name}) for name, df in traci_raw.items()
                      if name not in removed_inputs], ignore_index=True)
    conf_sheet("BG factors used by 05a", "CONFIDENTIAL. Background TRACI 2.1 factors per unit of model input (as read by 05a)",
               "Source: data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx (04a, 04b). 'Global warming' is "
               "the custom GWP100 without non-fossil CO2 used for all climate results; 'Global warming (Brightway)' and '(EcoInvent)' "
               "are reference columns. 05a removes combustion CO2 from 'Natural Gas Heat' for the co-captured DAC case.",
               [(None, used)])
    conf_sheet("BG impacts", "CONFIDENTIAL. Background impact factors exported by 04f", None,
               [(None, pd.DataFrame(meta["impact_factors"]))])
    conf_sheet("BG activities (full)", "CONFIDENTIAL. Background activities with all identifiers", None,
               [(None, pd.DataFrame(meta["activities"])), ("Constructed background services", pd.DataFrame(meta["constructed_inputs"]))])
    conf_sheet("BG scenarios (full)", "CONFIDENTIAL. Scenario-year activity mapping with Brightway codes", None,
               [(None, pd.DataFrame(meta["scenario_activities"]))])
    conf_sheet("BG suppliers", "CONFIDENTIAL. Direct technosphere suppliers of each base-database activity",
               "First-level exchanges from the ecoinvent 3.9.1 cutoff base database; these are not complete supply-chain inventories.",
               [(None, pd.DataFrame(meta["direct_suppliers"]))], "0.000000")
    docs = conf_sheet("BG documentation", "CONFIDENTIAL. ecoinvent dataset documentation", None,
                      [(None, pd.DataFrame(meta["documentation"]))])
    docs.column_dimensions["E"].width = 120
    cts_factors = pd.read_csv(CONFIDENTIAL_INPUTS["cts"], index_col=0)
    cts_distance = pd.read_csv(CONFIDENTIAL_INPUTS["cts_distance"])
    cts_stages = pd.read_csv(CONFIDENTIAL_INPUTS["cts_stages"])
    conf_sheet("CO2 transport and storage", "CONFIDENTIAL. CO2 transport (200 km), injection and storage factors per kg CO2",
               "premise USA CTS activity without its initial compression (50 km pipeline, booster, 3 km well; decision 42) plus a "
               "150 km increment from Nohl et al. (2025) (04d). The Monte Carlo varies distance with the 50 km value and per-km "
               "slope below (06a).",
               [("TRACI factors per kg CO2 (04d)", factor_table(cts_factors)),
                ("GWP by stage, kg CO2e per kg CO2 (04d)", cts_stages),
                ("Distance factors used by 06a", cts_distance)], "0.000000")
    conf_sheet("PV + LFP electricity", "CONFIDENTIAL. PV with LFP battery storage, factors per delivered kWh",
               f"{RENEWABLE_SUPPLY}; best case (decision 36). Written by 04e.",
               [("TRACI factors per delivered kWh", factor_table(pd.read_csv(CONFIDENTIAL_INPUTS["renewable"], index_col=0))),
                ("GWP of the components (kg CO2e per kWh PV, per kg LFP pack, per delivered kWh)",
                 factor_table(pd.read_csv(CONFIDENTIAL_INPUTS["renewable_components"], index_col=0))),
                ("Assumptions", pd.read_csv(CONFIDENTIAL_INPUTS["renewable_assumptions"]))])
    conf_sheet("Nickel metadata", "CONFIDENTIAL. Class 1 nickel market metadata", None,
               [("market for nickel, class 1 (GLO), 04b", pd.read_csv(CONFIDENTIAL_INPUTS["nickel"]))])
    conf_sheet("MC background library", "CONFIDENTIAL. Native ecoinvent 3.9.1 Monte Carlo draws used by 06a",
               "GWP (custom method) per unit of each background input; 500 joint draws, scaled in 06a to the premise central factors (decision 21).",
               [(None, pd.read_csv(CONFIDENTIAL_INPUTS["mc_library"]))])
    for sheet in cw.worksheets:
        sheet.freeze_panes = None
    cw.save(CONFIDENTIAL_OUTPUT)
    print(f"Wrote {CONFIDENTIAL_OUTPUT} (confidential; do not commit or publish)")
