"""Frozen published results (after the gross-removal correction, decision 32).

Updated 2026-11-16 for DAC energy from Keith et al. 2018 (Q17) and biomass
cultivation and harvest (Q18); before that they matched tag
rerun-verified-2026-11-16. ERW did not change. PCCC was removed from the study on
2026-11-19 (decision 39) without changing any CDR value. Updated 2026-11-20 for
decisions 42-44 (no initial CO2 compression for DAC, DAC gas linked as furnace
heat, Monte Carlo heat multiplier on the upstream part only); biomass and ERW
did not change. If a deliberate model
change moves them, update the numbers here and in validate_package.py, and flag
the manuscript.
"""
import pandas as pd
import pytest

from config import MC_DIR, MODEL_INPUTS_PRESENT, TRACI_BY_TECH
import plca_helpers as ph

needs_model_inputs = pytest.mark.skipif(not MODEL_INPUTS_PRESENT,
                                        reason="ecoinvent-derived background factors not present (decision 37)")

DB = "ecoinvent391_cutoff_SSP2-RCP26_2020"

# Deterministic GWP, kg CO2e per t gross CO2 removed, 2020 SSP2-RCP2.6.
DETERMINISTIC_GWP_2020_RCP26 = {
    "DAC (Natural Gas)": 249.947227,
    "DAC (Electric Grid)": 285.391674,
    "DAC (Renewable + Storage)": 124.160556,
    "Carbon Mineralization": 753.926054,
    "Biomass Burial": 90.676407,
    "Enhanced Rock Weathering": 106.899236,
}

# Monte Carlo medians, kg CO2e/t, 2020 SSP2-RCP2.6 (seed 20261103, 10,000 draws).
MC_MEDIANS_2020_RCP26 = {
    "Biomass Burial": 91.4730,
    "Enhanced Rock Weathering": 108.1832,
    "DAC (Renewable + Storage)": 125.8660,
    "DAC (Natural Gas)": 251.9936,
    "DAC (Electric Grid)": 288.1511,
    "Carbon Mineralization": 757.4938,
}


@pytest.fixture(scope="module")
def model():
    return ph.build_model_inputs(include_si_cases=False)


@needs_model_inputs
@pytest.mark.parametrize("tech, expected", DETERMINISTIC_GWP_2020_RCP26.items())
def test_model_reproduces_deterministic_gwp(model, tech, expected):
    dict_traci, df_tech, _, lca_list = model
    df, _ = ph.technology_results(tech, dict_traci, df_tech, lca_list)
    assert df.loc[DB, "Global warming"] == pytest.approx(expected, abs=1e-5)


def test_published_workbook_matches_frozen_values():
    gwp = pd.read_excel(TRACI_BY_TECH, sheet_name="Global warming")
    sel = gwp[(gwp["Scenario"] == "SSP2-RCP26") & (gwp["Year"] == 2020)].set_index("Technology")["Value"]
    for tech, expected in DETERMINISTIC_GWP_2020_RCP26.items():
        assert sel[tech] == pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize("tech, expected", MC_MEDIANS_2020_RCP26.items())
def test_monte_carlo_medians(tech, expected):
    summary = pd.read_csv(MC_DIR / "monte_carlo_summary.csv")
    row = summary[(summary["Database"] == DB) & (summary["Technology"] == tech)]
    assert len(row) == 1
    assert float(row["Median GWP"].iloc[0]) == pytest.approx(expected, abs=1e-3)


def test_monte_carlo_draw_counts():
    draws = pd.read_csv(MC_DIR / "monte_carlo_draws_2020_rcp26.csv.gz")
    counts = draws.groupby("Technology").size()
    assert (counts[list(MC_MEDIANS_2020_RCP26)] == 10_000).all()


def test_monte_carlo_lower_bounds_are_positive():
    """Decision 44: with the heat multiplier on the upstream part only, no 5th percentile is negative."""
    summary = pd.read_csv(MC_DIR / "monte_carlo_summary.csv")
    assert (summary["GWP p05"] > 0).all()
