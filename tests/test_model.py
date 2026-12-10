"""Unit checks of the model construction in plca_helpers.build_model_inputs."""
import pandas as pd
import pytest

from config import MODEL_INPUTS_PRESENT, TECH_WORKBOOK
import plca_helpers as ph

# The model needs the ecoinvent-derived background factors, which are not in
# the public repository (decision 37). These checks run on the licensed machine.
pytestmark = pytest.mark.skipif(not MODEL_INPUTS_PRESENT,
                                reason="ecoinvent-derived background factors not present")


@pytest.fixture(scope="module")
def model():
    return ph.build_model_inputs(include_si_cases=False)


@pytest.fixture(scope="module")
def model_si():
    return ph.build_model_inputs(include_si_cases=True)


def test_renewable_dac_replaces_grid_electricity_only(model):
    _, df_tech, _, _ = model
    grid, renew = df_tech.loc["DAC (Electric Grid)"], df_tech.loc["DAC (Renewable + Storage)"]
    assert renew["Electricity Mix (kWh)"] == 0
    assert renew[ph.RENEWABLE_COL] == grid["Electricity Mix (kWh)"]
    # Natural-gas process heat is retained (decision 16).
    assert renew["Natural Gas Heat (MJ)"] == grid["Natural Gas Heat (MJ)"]


def test_dac_stores_all_captured_co2(model):
    _, df_tech, _, _ = model
    for tech in ph.DAC_TECHNOLOGIES:
        assert df_tech.loc[tech, ph.CTS_COL] == df_tech.loc[tech, ph.REMOVAL_COL] * 1000
    # Mineralization stores CO2 on site, not by pipeline (decision 14).
    assert df_tech.loc[ph.CMME_TECH, ph.CTS_COL] == 0


def test_heat_factor_has_combustion_co2_removed(model):
    dict_traci, _, _, _ = model
    raw = pd.read_excel(ph.TRACI_WORKBOOK, sheet_name="Natural Gas Heat", index_col=0)
    cts = pd.read_csv(ph.CTS_FACTORS, index_col=0).reindex(raw.index)
    expected = (raw["Global warming"] - ph.NG_COMBUSTION_CO2_KG_PER_MJ
                + cts["Global warming"] * ph.NG_COMBUSTION_CO2_KG_PER_MJ)
    pd.testing.assert_series_equal(dict_traci["Natural Gas Heat"]["Global warming"], expected,
                                   check_names=False)


def test_mineralization_uses_dac_co2_and_nickel_credit(model):
    _, df_tech, _, _ = model
    row = df_tech.loc[ph.CMME_TECH]
    assert row["Industrial CO2 (kg)"] == 0
    assert row[ph.DAC_SUPPLY_COL] > 0
    olivine_t = row["Mining (kg)"] / 1000
    assert row[ph.NICKEL_COL] == pytest.approx(-olivine_t * 2.32)
    # 4.46 kg Ni per t CO2 (Q11): 2.32 kg/t olivine x olivine per t CO2 stored.
    assert -row[ph.NICKEL_COL] / row[ph.REMOVAL_COL] == pytest.approx(4.46, abs=0.01)


def test_mineralization_allocation_is_undone(model):
    _, df_tech, _, _ = model
    raw = pd.read_excel(TECH_WORKBOOK, sheet_name="Use", index_col=0).loc[ph.CMME_TECH]
    cmme = pd.read_excel(TECH_WORKBOOK, sheet_name=ph.CMME_SOURCE_SHEET, index_col=0)
    fraction = cmme.loc["Totals Economic Allocation", "Mining (kg)"] / cmme.loc["Totals", "Mining (kg)"]
    assert 0 < fraction < 1
    assert df_tech.loc[ph.CMME_TECH, "Mining (kg)"] == pytest.approx(raw["Mining (kg)"] / fraction)
    # The denominator is not scaled.
    assert df_tech.loc[ph.CMME_TECH, ph.REMOVAL_COL] == raw[ph.REMOVAL_COL]


def test_si_cases_only_when_requested(model, model_si):
    si = [t for t in model_si[2] if t.endswith("(SI)")]
    assert len(si) == 2   # 50 % and 0 % nickel displacement (liquid-CO2 case removed, decision 40)
    assert not [t for t in model[2] if t.endswith("(SI)")]
    df = model_si[1]
    base = df.loc[ph.CMME_TECH, ph.NICKEL_COL]
    assert df.loc["Carbon Mineralization - 50% Ni displacement (SI)", ph.NICKEL_COL] == pytest.approx(0.5 * base)
    assert df.loc["Carbon Mineralization - 0% Ni displacement (SI)", ph.NICKEL_COL] == 0


def test_excluded_rows_not_modeled(model):
    assert not set(ph.EXCLUDED_ROWS) & set(model[2])


def test_results_are_per_functional_unit(model):
    dict_traci, df_tech, _, lca_list = model
    df, contributions = ph.technology_results("Enhanced Rock Weathering", dict_traci, df_tech, lca_list)
    db = "ecoinvent391_cutoff_SSP2-RCP26_2020"
    # Climate impact ratio = kg CO2e per kg CO2 removed = GWP per t / 1000.
    assert df.loc[db, "Climate impact ratio"] == pytest.approx(df.loc[db, "Global warming"] / 1000)
    assert df.loc[db, "Net removal fraction"] == pytest.approx(1 - df.loc[db, "Climate impact ratio"])
    # Contributions add up to the total.
    assert contributions[db]["Global warming"].sum() == pytest.approx(df.loc[db, "Global warming"])


def test_dac_energy_follows_keith_2018(model):
    # Q17: 5.25 GJ natural gas + 366 kWh per t atmospheric CO2 captured
    # (Keith et al. 2018, https://doi.org/10.1016/j.joule.2018.05.006).
    _, df_tech, _, _ = model
    for tech, elec_col in [("DAC (Natural Gas)", "Natural Gas Electricity (kWh)"),
                           ("DAC (Electric Grid)", "Electricity Mix (kWh)"),
                           ("DAC (Renewable + Storage)", ph.RENEWABLE_COL)]:
        removal = df_tech.loc[tech, ph.REMOVAL_COL]
        # 5.25 GJ gas (LHV) is linked as furnace heat at 0.967 MJ heat per MJ gas (decision 43).
        assert df_tech.loc[tech, "Natural Gas Heat (MJ)"] / removal == pytest.approx(5250 * ph.DAC_HEAT_PER_MJ_GAS)
        assert df_tech.loc[tech, elec_col] / removal == pytest.approx(366)


def test_dac_gas_basis_and_cocapture():
    # Decision 43: ecoinvent furnace burns 0.028727 m3 (36 MJ/m3 LHV) per MJ heat,
    # 96.7% efficient; 5,250 MJ gas gives 0.316 t co-captured CO2 per t.
    assert ph.DAC_HEAT_PER_MJ_GAS == pytest.approx(0.9669, abs=1e-4)
    assert 5250 * ph.DAC_HEAT_PER_MJ_GAS * ph.NG_COMBUSTION_CO2_KG_PER_MJ == pytest.approx(315.9, abs=0.1)


@pytest.mark.skipif(not ph.CTS_STAGES.exists(),
                    reason="ecoinvent-derived CTS stage factors not present (decision 37)")
def test_cts_excludes_initial_compression():
    # Decision 42: Keith et al. 2018 deliver CO2 at 15 MPa, so the premise
    # activity's initial compression is removed; what is left is pipeline,
    # booster, well and storage plus the 150 km increment.
    stages = pd.read_csv(ph.CTS_STAGES, index_col="Database")
    kept = stages["Premise part kept (kg CO2e/kg)"]
    removed = stages["Initial compression removed (kg CO2e/kg)"]
    whole = stages["Premise activity, whole (kg CO2e/kg)"]
    # The stages come from separate LCA solves, so they add up only to solver
    # precision; a rebuilt environment differs by ~1e-9 relative. Check to
    # 1e-8 relative, the agreed reproduction target.
    assert ((kept + removed - whole).abs() / whole.abs()).max() < 1e-8
    assert ((removed / whole) > 0.85).all()
    total = kept + stages["150 km increment excl. leakage (kg CO2e/kg)"] + stages["150 km leakage (kg CO2e/kg)"]
    cts = pd.read_csv(ph.CTS_FACTORS, index_col=0)["Global warming"].reindex(stages.index)
    assert ((total - cts).abs() / cts.abs()).max() < 1e-8


def test_biomass_cultivation_matches_buried_biomass(model):
    # Q18: every kg of buried dry biomass carries its cultivation and harvest.
    # Per t gross CO2: 1000 / (carbon fraction x 44/12 x 0.9 retention).
    dict_traci, df_tech, _, _ = model
    row = df_tech.loc["Biomass Burial"]
    per_fu = row["Biomass Cultivation (kg)"] / row[ph.REMOVAL_COL]
    assert per_fu == pytest.approx(1000 / (0.45095 * 44 / 12 * 0.9))
    assert "Biomass Cultivation" in dict_traci
    assert (dict_traci["Biomass Cultivation"]["Global warming"] > 0).all()


def test_pccc_and_liquid_co2_removed(model_si):
    """Decisions 39 and 40: no PCCC technology and no liquid-CO2 input are modeled."""
    _, df_tech, tech_list, lca_list = model_si
    assert not [t for t in tech_list if "Post Combustion" in t or "B31A" in t or "Liquid" in t]
    assert "Liquid CO2 (kg)" not in lca_list and "Natural Gas Turbine (MJ)" not in lca_list
