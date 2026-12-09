#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plca_helpers.py

Shared model logic for the deterministic calculations
(05a_technology_calculations.py and 05b_sensitivity_calculations.py).

WHY THIS FILE EXISTS
    Until 2026-11-16 the central and sensitivity scripts were ~540-line near
    copies of each other. Any fix had to be made twice, and the two had begun
    to drift (different comments, one extra SI block, different outputs). The
    model now lives here once; 05a and 05b only choose which cases to run and
    which files to write.

HOW THE MODEL WORKS (one paragraph)
    Each foreground input (for example 'Electricity Mix (kWh)') has a matching
    sheet of background TRACI factors per unit of that input, one row per
    Brightway database (2020-2050 x three IMAGE pathways, plus base ecoinvent).
    A technology's impacts in a database are the sum over inputs of
    quantity x factor. Every impact is then divided by the technology's gross
    CO2 removal so results are per functional unit (FU): 1 t of gross
    atmospheric CO2 removed and durably stored (decision 02, decision 32).

MODEL CHANGES APPLIED ON TOP OF THE WORKBOOK (build_model_inputs)
    1. Renewable electricity + storage DAC case (decision 16).
    0. DAC natural gas is Keith et al. (2018) gas input (LHV); it is linked to
       the ecoinvent furnace heat activity at 0.967 MJ heat per MJ gas
       (decision 43).
    2. CO2 pipeline transport (200 km), injection and geological storage for
       DAC (decision 14; Nöhl et al. 2025 pipeline inventory). Initial
       compression is excluded because Keith et al. (2018) deliver CO2 at
       15 MPa (decision 42; done in 04d).
    3. Co-capture of natural-gas combustion CO2 in DAC heat (decision 15).
    4. A DAC CO2-supply factor that feeds carbon mineralization.
    5. Mineralization: undo the workbook's economic allocation and use system
       expansion with a class 1 nickel credit (decision 12; Ghaderi et al. 2026).
    6. Optional SI cases: 50 % and 0 % nickel displacement (decision 13).

    Fossil post-combustion capture (PCCC) and the industrial liquid-CO2
    mineralization case were removed on 2026-11-19 (decisions 39 and 40). Their
    rows and columns stay in the workbook for provenance but are not modeled.

REFERENCES
    Keith, D. W. et al. (2018). A process for capturing CO2 from the
        atmosphere. Joule 2, 1573-1594. https://doi.org/10.1016/j.joule.2018.05.006
    Ghaderi, S. et al. (2026). Integrated green mechano-chemical assisted
        recovery of nickel with carbon mineralization of olivine. Minerals
        Engineering. https://doi.org/10.1016/j.mineng.2026.110230
    Nöhl, J. et al. (2025). Onshore dense-phase CO2 pipeline inventory
        (supplementary inventory used by 04d_build_co2_transport_storage.py).
    Sanchez, D. L. et al. (2025). RSC Sustainability 3, 1424-1433.
        https://doi.org/10.1039/D4SU00552J ("CO2 removal efficiency").

NOTE ON ORDER
    Python dicts and DataFrames keep insertion order, and impacts are summed in
    that order. The order of factor sheets and workbook columns built below is
    kept exactly as in the published run so that results reproduce to the last
    floating-point bit. Do not reorder without re-verifying outputs.
"""

#%% Imports ---------------------------------------------------------------------
import copy

import pandas as pd

from config import CTS_FACTORS, CTS_STAGES, RENEWABLE_TRACI, TECH_WORKBOOK, TRACI_WORKBOOK

try:
    from tqdm import tqdm as progress  # progress bars are optional
except ImportError:  # pragma: no cover
    def progress(iterable, *args, **kwargs):
        return iterable

#%% Constants -------------------------------------------------------------------
# Normalization column in the 'Use' sheet: gross CO2 removed (t) by each modeled
# plant. For ERW and biomass burial this is gross removal since 2026-11-16
# (decision 32); DAC and mineralization were already gross.
REMOVAL_COL = "CO2 Removal (tCO2e)"

# Direct fossil CO2 from natural-gas process heat, kg CO2 per MJ of useful heat.
# The DAC plant captures it with the atmospheric CO2 (decision 15).
NG_COMBUSTION_CO2_KG_PER_MJ = 0.0622222222222222

# Keith et al. (2018) report natural gas consumed, on a lower-heating-value
# basis (Figure 2 labels the gas stream LHV; Table 2 gives 0.30 t gas CO2 per t
# atmospheric CO2 for 5.25 GJ, i.e. 57 kg CO2/GJ). The linked ecoinvent 3.9.1
# activity 'heat production, natural gas, at industrial furnace low-NOx >100kW'
# is per MJ of heat and burns 0.028727 m3 of natural gas per MJ (net heating
# value 36 MJ/m3), i.e. 1.034 MJ gas per MJ heat (96.7% LHV efficiency).
# The workbook quantity (MJ gas) is converted to MJ heat with this factor
# (decision 43). Co-captured CO2 follows: 5,250 MJ gas -> 0.316 t per t.
NG_FURNACE_GAS_M3_PER_MJ_HEAT = 0.028727445
NG_NET_HEATING_VALUE_MJ_PER_M3 = 36.0
DAC_HEAT_PER_MJ_GAS = 1.0 / (NG_FURNACE_GAS_M3_PER_MJ_HEAT * NG_NET_HEATING_VALUE_MJ_PER_M3)
DAC_GAS_COLUMN = "Natural Gas Heat (MJ)"   # workbook column; holds MJ gas (LHV) for DAC

# Recovered class 1 nickel, kg Ni per t olivine processed (Ghaderi et al. 2026;
# open question Q11 answered 2026-11-16). Equals 4.46 kg Ni per FU.
NICKEL_YIELD_KG_PER_T_OLIVINE = 2.32

# Fraction of recovered nickel that displaces primary class 1 nickel in the
# main case (decision 12). The SI cases use 0.5 and 0.
NICKEL_DISPLACEMENT_MAIN = 1.0

# The three DAC configurations co-capture combustion CO2 from process heat.
DAC_TECHNOLOGIES = ("DAC (Natural Gas)", "DAC (Electric Grid)", "DAC (Renewable + Storage)")

# Rows in the 'Use' sheet that are kept in the workbook for provenance but are
# not modeled (reason in the comment).
EXCLUDED_ROWS = [
    "Mineralization - UCLA Indirect",   # indirect route; not net carbon removal
    "Mineralization - Naraharisetti",   # superseded by the VT direct route
    "Post Combustion CCS",              # fossil PCCC: not CDR, removed (decision 39)
    "Post Combustion CCS 90%",          # fossil PCCC variant (decision 39)
    "B31A",                             # unused placeholder row
]

# Workbook columns of removed cases. They are zero for every modeled row, so
# dropping them removes only exact-zero terms and leaves every result unchanged.
DROPPED_COLUMNS = [
    "Natural Gas Turbine (MJ)",   # PCCC-only gas turbine (decision 39)
    "Liquid CO2 (kg)",            # industrial liquid-CO2 case (decision 40)
]

# Plotting order code used by the R scripts: base ecoinvent, then pathways.
PATHWAY_PLOT_CODE = {"SSP2-Base": 1, "SSP2-RCP26": 2, "SSP2-RCP19": 3}

# Factor-sheet and column names created by build_model_inputs.
DAC_SUPPLY_SHEET = "DAC CO2 supply"
DAC_SUPPLY_COL = f"{DAC_SUPPLY_SHEET} (kg)"
RENEWABLE_SHEET = "Renewable Electricity + Storage"
RENEWABLE_COL = f"{RENEWABLE_SHEET} (kWh)"
CTS_SHEET = "CO2 Transport and Storage"
CTS_COL = f"{CTS_SHEET} (kg)"
NICKEL_COL = "Nickel, class 1"
CMME_TECH = "Carbon Mineralization"
CMME_SOURCE_SHEET = "Mineralization - VT Direct V2"


#%% Inputs and model construction -------------------------------------------------
def _factor_name(column: str) -> str:
    """'Electricity Mix (kWh)' -> 'Electricity Mix' (the matching factor sheet)."""
    return column.split(" (")[0]


def _dac_supply_factors(dict_traci, df_tech, dac_tech, skip_columns):
    """TRACI burden of the grid-DAC inventory, summed over its inputs (per plant)."""
    total = None
    for column in df_tech.columns:
        if column in skip_columns:
            continue
        amount = df_tech.loc[dac_tech, column]
        if amount == 0:
            continue
        contribution = dict_traci[_factor_name(column)] * amount
        total = contribution if total is None else total.add(contribution, fill_value=0)
    if total is None:
        raise ValueError("The DAC CO2 supply inventory contains no inputs.")
    return total


def build_model_inputs(include_si_cases: bool = False):
    """Load both workbooks and apply the model changes listed in the module docstring.

    Returns
    -------
    dict_traci : dict[str, DataFrame]
        Background factors per unit of each input (rows = databases, columns =
        TRACI categories), including the constructed services.
    df_tech : DataFrame
        Foreground quantities per modeled plant (rows = technologies).
    tech_list : list[str]
        Technologies to calculate, in workbook order.
    lca_list : list[str]
        Foreground input columns (every column except the removal denominator).
    """
    # Background factors: one sheet per input, one row per database. These are
    # ecoinvent-derived and not in the public repository (decision 37).
    missing = [str(p) for p in (TRACI_WORKBOOK, CTS_FACTORS, RENEWABLE_TRACI) if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "ecoinvent-derived background factors not found (they are not published; "
            "regenerate them with scripts 01-04e and a licensed ecoinvent 3.9.1 copy):\n  "
            + "\n  ".join(missing))
    dict_traci = pd.read_excel(TRACI_WORKBOOK, sheet_name=None, index_col=0)
    db_list = list(dict_traci["Electricity Mix"].index)

    # Foreground inventories ('Use' sheet), one row per technology.
    df_tech = pd.read_excel(TECH_WORKBOOK, sheet_name="Use", index_col=0)
    modeled = [row for row in df_tech.index if row not in EXCLUDED_ROWS]
    if (df_tech.loc[modeled, DROPPED_COLUMNS] != 0).any().any():
        raise ValueError(f"Dropped columns {DROPPED_COLUMNS} must be zero for every modeled row.")
    df_tech = df_tech.drop(columns=DROPPED_COLUMNS)

    # --- 0. DAC gas input -> furnace heat (decision 43) ------------------------
    # The renewable case is copied from grid DAC below, so it inherits this.
    df_tech[DAC_GAS_COLUMN] = df_tech[DAC_GAS_COLUMN].astype(float)
    for tech in ("DAC (Natural Gas)", "DAC (Electric Grid)"):
        df_tech.loc[tech, DAC_GAS_COLUMN] *= DAC_HEAT_PER_MJ_GAS

    # --- DAC CO2 supply (placeholder) ---------------------------------------------
    # Mineralization buys atmospheric CO2 from the grid-DAC plant. Its factor is
    # computed further down, after the heat factor is adjusted for co-capture.
    # The key is created here so the sheet keeps its place in the summation order.
    dac_supply_tech = "DAC (Electric Grid)"
    dac_supply_removal_kg = df_tech.loc[dac_supply_tech, REMOVAL_COL] * 1000
    dict_traci[DAC_SUPPLY_SHEET] = None

    # --- 1. Renewable electricity + storage DAC (decision 16) -------------------
    # Copy of grid DAC whose electricity comes from U.S.-SERC PV with LFP battery
    # storage supplying the full daily load (best-case annual energy balance; no
    # curtailment; decision 36; factors from 04e). Natural-gas heat is unchanged,
    # so this is an electricity-supply case, not fully electrified DAC.
    renewable = pd.read_csv(RENEWABLE_TRACI, index_col=0).reindex(db_list)
    if renewable.isna().any().any():
        raise ValueError("Missing renewable-plus-storage factors for one or more databases.")
    dict_traci[RENEWABLE_SHEET] = renewable

    df_tech[RENEWABLE_COL] = 0.0
    df_tech.loc["DAC (Renewable + Storage)"] = df_tech.loc["DAC (Electric Grid)"].copy()
    df_tech.loc["DAC (Renewable + Storage)", RENEWABLE_COL] = df_tech.loc[
        "DAC (Electric Grid)", "Electricity Mix (kWh)"
    ]
    df_tech.loc["DAC (Renewable + Storage)", "Electricity Mix (kWh)"] = 0.0

    # --- 2. CO2 transport and storage (decision 14) -----------------------------
    # 200 km dense-phase pipeline, injection and geological storage per kg CO2:
    # the premise USA activity without its initial compression (Keith et al.
    # 2018 deliver CO2 at 15 MPa; decision 42), keeping its 50 km pipeline,
    # injection booster and 3 km well, plus 150 km of the Nöhl et al. (2025)
    # 10 Mt/yr onshore pipeline inventory (built by 04d).
    cts = pd.read_csv(CTS_FACTORS, index_col=0).reindex(db_list)
    if cts.isna().any().any():
        raise ValueError("Missing CO2 transport and storage factors for one or more databases.")
    dict_traci[CTS_SHEET] = cts

    # --- 3. Combustion-CO2 co-capture in DAC heat (decision 15) ------------------
    # Keep upstream and non-CO2 burdens of natural-gas heat, remove the direct
    # fossil CO2 release, and add transport and storage for that captured CO2.
    heat = dict_traci["Natural Gas Heat"].copy()
    heat["Global warming"] = heat["Global warming"] - NG_COMBUSTION_CO2_KG_PER_MJ
    dict_traci["Natural Gas Heat"] = heat.add(cts * NG_COMBUSTION_CO2_KG_PER_MJ, fill_value=0)

    # --- 4. DAC CO2 supply factor, per kg CO2 delivered --------------------------
    # Atmospheric CO2 sent to mineralization is not piped to geologic storage, so
    # the main CTS exchange is skipped; the adjusted heat factor still stores the
    # co-captured combustion CO2.
    dict_traci[DAC_SUPPLY_SHEET] = _dac_supply_factors(
        dict_traci, df_tech, dac_supply_tech, skip_columns=(REMOVAL_COL, CTS_COL)
    ) / dac_supply_removal_kg

    # Every DAC plant pipes its captured atmospheric CO2 to storage.
    df_tech[CTS_COL] = 0.0
    for tech in DAC_TECHNOLOGIES:
        df_tech.loc[tech, CTS_COL] = df_tech.loc[tech, REMOVAL_COL] * 1000

    # --- 5. Mineralization: system expansion with a nickel credit (decision 12) --
    # The workbook's mineralization row holds quantities after economic
    # allocation between CO2 storage and nickel. Divide by the allocation
    # fraction to restore the full process inventory, then credit avoided
    # primary class 1 nickel instead.
    df_cmme = pd.read_excel(TECH_WORKBOOK, sheet_name=CMME_SOURCE_SHEET, index_col=0)
    allocation_fraction = (
        df_cmme.loc["Totals Economic Allocation", "Mining (kg)"]
        / df_cmme.loc["Totals", "Mining (kg)"]
    )
    if not 0 < allocation_fraction <= 1:
        raise ValueError(f"Invalid CMME allocation fraction: {allocation_fraction}")
    input_cols = [col for col in df_tech.columns if col != REMOVAL_COL]
    df_tech.loc[CMME_TECH, input_cols] = df_tech.loc[CMME_TECH, input_cols] / allocation_fraction

    # Supply the main case with DAC CO2 instead of industrial CO2.
    co2_requirement = df_tech.loc[CMME_TECH, "Industrial CO2 (kg)"]
    df_tech[DAC_SUPPLY_COL] = 0.0
    df_tech.loc[CMME_TECH, DAC_SUPPLY_COL] = co2_requirement
    df_tech.loc[CMME_TECH, "Industrial CO2 (kg)"] = 0.0

    # Avoided nickel, kg (negative quantity = credit).
    df_tech[NICKEL_COL] = 0.0
    olivine_t = df_tech.loc[CMME_TECH, "Mining (kg)"] / 1000
    df_tech.loc[CMME_TECH, NICKEL_COL] = -(
        olivine_t * NICKEL_YIELD_KG_PER_T_OLIVINE * NICKEL_DISPLACEMENT_MAIN
    )

    # --- 6. Optional SI cases (decision 13) ------------------------------------
    if include_si_cases:
        half = "Carbon Mineralization - 50% Ni displacement (SI)"
        df_tech.loc[half] = df_tech.loc[CMME_TECH].copy()
        df_tech.loc[half, NICKEL_COL] *= 0.5

        none = "Carbon Mineralization - 0% Ni displacement (SI)"
        df_tech.loc[none] = df_tech.loc[CMME_TECH].copy()
        df_tech.loc[none, NICKEL_COL] = 0.0

    tech_list = [tech for tech in df_tech.index if tech not in EXCLUDED_ROWS]
    lca_list = [col for col in df_tech.columns if col != REMOVAL_COL]
    return dict_traci, df_tech, tech_list, lca_list


#%% Per-technology calculation ------------------------------------------------------
def add_scenario_columns(df: pd.DataFrame) -> None:
    """Add 'Scenario', 'Year' and 'Plotting' columns parsed from database names.

    'ecoinvent391_cutoff_SSP2-RCP26_2050' -> SSP2-RCP26, 2050, 2.
    The undated base database becomes 'Default', year 0, plotting code 0.
    """
    for db in df.index:
        if db == "ecoinvent391_cutoff":
            df.loc[db, "Scenario"] = "Default"
            df.loc[db, "Year"] = 0
            df.loc[db, "Plotting"] = 0
        else:
            parts = db.split("_")
            df.loc[db, "Scenario"] = parts[2]
            df.loc[db, "Year"] = int(parts[3])
            if parts[2] in PATHWAY_PLOT_CODE:
                df.loc[db, "Plotting"] = PATHWAY_PLOT_CODE[parts[2]]


def invert_lci_dict(lci_dict):
    """{input: DataFrame[database x impact]} -> {database: DataFrame[input x impact]}."""
    big = pd.concat(lci_dict, names=["LCI", "Scenario"])
    big = big.reorder_levels(["Scenario", "LCI"]).sort_index()
    return {scenario: big.xs(scenario) for scenario in big.index.get_level_values("Scenario").unique()}


def technology_results(tech, dict_traci, df_tech, lca_list, factor_scalers=None,
                       storage_columns=True):
    """Impacts per FU for one technology in every database.

    Parameters
    ----------
    factor_scalers : dict[str, float], optional
        Multipliers applied to whole factor sheets before use (the +/-20 %
        sensitivity cases in 05b). The '+/-20 %' therefore perturbs the impact
        contribution of one input at a time.
    storage_columns : bool
        Add 'Combustion CO2 co-captured' and 'Total CO2 stored' (05a only).

    Returns
    -------
    df_summed : DataFrame
        Rows = databases; TRACI categories per FU plus derived metrics and the
        Scenario/Year/Plotting columns.
    scenario_dict : dict[str, DataFrame]
        Per-database contribution of each input per FU (for Figure 3 and the SI).
    """
    factors = copy.deepcopy(dict_traci)

    # 1) Sensitivity perturbation of whole factor sheets (05b only).
    for name, factor in (factor_scalers or {}).items():
        factors[name] = factors[name] * factor

    # 2) Multiply each factor sheet by this technology's quantity of that input.
    unused = list(factors.keys())
    for column in lca_list:
        name = _factor_name(column)
        unused.remove(name)
        factors[name] *= df_tech.loc[tech, column]
    for name in unused:   # sheets that are not foreground inputs of the model
        del factors[name]

    # 3) Total burden per plant and database.
    df_summed = sum(factors.values())
    # The base-ecoinvent row is reported with the first premise (2020) values.
    df_summed.iloc[0, :] = df_summed.iloc[1, :]

    # 4) Functional unit: divide by gross atmospheric CO2 removed (t). Net
    #    removal and CO2 removal efficiency are reported as derived metrics.
    impact_cols = list(df_summed.columns)
    gross_removal_t = df_tech.loc[tech, REMOVAL_COL]
    lifecycle_ghg_kg = df_summed["Global warming"].copy()

    df_summed["Lifecycle GHG emissions"] = lifecycle_ghg_kg / 1000
    df_summed["Net Removal"] = gross_removal_t - df_summed["Lifecycle GHG emissions"]
    df_summed["Removal"] = gross_removal_t
    if storage_columns:
        cocaptured_t = (
            df_tech.loc[tech, "Natural Gas Heat (MJ)"] * NG_COMBUSTION_CO2_KG_PER_MJ / 1000
            if tech in DAC_TECHNOLOGIES else 0.0
        )
        df_summed["Combustion CO2 co-captured"] = cocaptured_t
        df_summed["Total CO2 stored"] = gross_removal_t + cocaptured_t
    df_summed["Climate impact ratio"] = lifecycle_ghg_kg / (gross_removal_t * 1000)
    df_summed["Net removal fraction"] = df_summed["Net Removal"] / gross_removal_t

    # GWP columns become kg CO2e per t CO2 removed; other categories per t too.
    df_summed[impact_cols] = df_summed[impact_cols] / gross_removal_t
    add_scenario_columns(df_summed)

    # 5) Contribution of each input, per FU, for every database.
    scenario_dict = invert_lci_dict(factors)
    for frame in scenario_dict.values():
        frame[impact_cols] = frame[impact_cols] / gross_removal_t

    return df_summed, scenario_dict


#%% Long-format outputs for R and the SI ----------------------------------------------
def traci_long_by_technology(dict_tech_out):
    """{impact: long DataFrame[Scenario, Year, Plotting, Technology, Value]}."""
    any_frame = next(iter(dict_tech_out.values()))
    meta = any_frame[["Scenario", "Year", "Plotting"]]
    impacts = [c for c in any_frame.columns if c not in ("Scenario", "Year", "Plotting")]
    out = {}
    for impact in progress(impacts):
        wide = meta.copy()
        for tech, frame in dict_tech_out.items():
            wide[tech] = frame[impact]
        out[impact] = wide.melt(
            id_vars=["Scenario", "Year", "Plotting"],
            value_vars=[c for c in wide.columns if c not in ("Area", "Scenario", "Year")],
            var_name="Technology",
            value_name="Value",
        ).copy(deep=True)
    return out


def write_sheets(frames: dict, path) -> None:
    """One sheet per entry; Excel limits sheet names to 31 characters."""
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in frames.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
