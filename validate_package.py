#!/usr/bin/env python3
"""Fast structural checks for the staged reproducibility package."""

from pathlib import Path
import json
import subprocess

import pandas as pd


ROOT = Path(__file__).resolve().parent
TECHNOLOGIES = {
    "Biomass Burial",
    "Carbon Mineralization",
    "DAC (Electric Grid)",
    "DAC (Natural Gas)",
    "DAC (Renewable + Storage)",
    "Enhanced Rock Weathering",
}

# Frozen 2020 SSP2-RCP2.6 Monte Carlo medians, kg CO2e per t gross CO2 removed,
# after the gross-removal denominator correction (decision 32), DAC energy from
# Keith et al. 2018 (Q17) and biomass cultivation (Q18), all 2026-11-16, and
# decisions 42-44 (DAC compression, gas basis, Monte Carlo heat fix), 2026-11-20
# (seed 20261103, 10,000 iterations, 500 background draws, 4 workers).
FROZEN_MEDIANS_2020_RCP26 = {
    "Biomass Burial": 91.4730,
    "Enhanced Rock Weathering": 108.1832,
    "DAC (Renewable + Storage)": 125.8660,
    "DAC (Natural Gas)": 251.9936,
    "DAC (Electric Grid)": 288.1511,
    "Carbon Mineralization": 757.4938,
}
MEDIAN_TOLERANCE = 0.001  # kg CO2e/t; the run is deterministic for a fixed seed


def require(relative):
    path = ROOT / relative
    if not path.exists():
        raise AssertionError(f"Missing required file: {relative}")
    return path


def main():
    required = [
        "_Technology Values All.xlsx",
        "Plotting/plot_long_traci_by_tech.xlsx",
        "Plotting/plot_long_traci_by_tech_sensitivity.xlsx",
        "Plotting/lci_contributions_long.csv",
        "outputs/monte_carlo_analysis/monte_carlo_draws_2020_rcp26.csv.gz",
        "outputs/monte_carlo_analysis/monte_carlo_summary.csv",
        "outputs/monte_carlo_analysis/monte_carlo_metadata.json",
    ]
    for relative in required:
        require(relative)

    contributions = pd.read_csv(require("Plotting/lci_contributions_long.csv"))
    assert set(contributions["Technology"]) == TECHNOLOGIES
    assert set(contributions["Impact"]) == {"Global warming"}
    assert set(contributions["Scenario"]) == {"SSP2-RCP26"}
    assert set(contributions["Year"].astype(int)) == {2020, 2030, 2040, 2050}

    draws = pd.read_csv(
        require("outputs/monte_carlo_analysis/monte_carlo_draws_2020_rcp26.csv.gz")
    )
    assert TECHNOLOGIES.issubset(set(draws["Technology"]))
    assert all((draws["Technology"] == technology).sum() == 10_000 for technology in TECHNOLOGIES)

    summary = pd.read_csv(require("outputs/monte_carlo_analysis/monte_carlo_summary.csv"))
    assert TECHNOLOGIES.issubset(set(summary["Technology"]))
    current = summary[summary["Database"] == "ecoinvent391_cutoff_SSP2-RCP26_2020"].set_index("Technology")
    for technology, frozen in FROZEN_MEDIANS_2020_RCP26.items():
        value = float(current.loc[technology, "Median GWP"])
        assert abs(value - frozen) <= MEDIAN_TOLERANCE, (
            f"{technology}: 2020 SSP2-RCP2.6 median {value:.4f} differs from frozen {frozen:.4f}"
        )

    with require("outputs/monte_carlo_analysis/monte_carlo_metadata.json").open() as stream:
        metadata = json.load(stream)
    assert metadata["random_seed"] == 20261103
    assert metadata["iterations"] == 10_000

    # Decision 37: ecoinvent-derived files must never be tracked by git (they
    # may exist locally on the licensed machine, git-ignored).
    if (ROOT / ".git").exists():
        from config import ECOINVENT_DERIVED
        tracked = subprocess.run(["git", "ls-files", "--", *[str(p.relative_to(ROOT)) for p in ECOINVENT_DERIVED]],
                                 cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        assert not tracked, f"ecoinvent-derived files are tracked by git: {tracked}"
    print("Package structural validation passed.")


if __name__ == "__main__":
    main()
