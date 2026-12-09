"""07_build_supporting_information.py rebuilds the committed public SI exactly.

Runs 07 on a temporary copy of the public inputs only (no ecoinvent-derived
files), so the real SI is not touched and the check also works in a public clone.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SI = Path("Publication/Limb et al - Supplementary Information.xlsx")
INPUTS = [
    "07_build_supporting_information.py",
    "_Technology Values All.xlsx",
    "Plotting/plot_long_traci_by_tech.xlsx",
    "Plotting/plot_long_traci_by_tech_sensitivity.xlsx",
    "outputs/lci_contributions_all_impacts.csv",
    "export/carbon_mineralization_scenarios.json",
    "outputs/monte_carlo_analysis/monte_carlo_summary.csv",
    "outputs/monte_carlo_analysis/monte_carlo_convergence.csv",
    "outputs/monte_carlo_analysis/erw_timing_sensitivity_2020_RCP26.csv",
    "outputs/monte_carlo_parameter_approval/Monte_Carlo_Parameter_Ranges.xlsx",
    "data/si_static_sheets.xlsx",
    "data/background_identifiers/activities.csv",
    "data/background_identifiers/scenario_mapping.csv",
    "data/background_identifiers/constructed_inputs.csv",
]
METADATA_JSON = ROOT / "export/background_activity_metadata/all_background_metadata.json"


def test_si_builder_reproduces_committed_si(tmp_path):
    for rel in INPUTS:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, tmp_path / rel)
    (tmp_path / SI.parent).mkdir(parents=True, exist_ok=True)

    subprocess.run([sys.executable, str(tmp_path / INPUTS[0])], cwd=tmp_path, check=True,
                   capture_output=True)

    new = pd.read_excel(tmp_path / SI, sheet_name=None, header=None)
    old = pd.read_excel(ROOT / SI, sheet_name=None, header=None)
    assert list(new) == list(old)
    for sheet in old:
        pd.testing.assert_frame_equal(new[sheet], old[sheet], check_dtype=False, obj=sheet)


def test_public_si_has_no_ecoinvent_value_sheets():
    """Decision 37: impact factors, suppliers and documentation stay out of the public SI."""
    sheets = pd.ExcelFile(ROOT / SI).sheet_names
    for forbidden in ("BG impacts", "BG suppliers", "BG documentation"):
        assert forbidden not in sheets


@pytest.mark.skipif(not METADATA_JSON.exists(), reason="ecoinvent-derived 04f metadata not present")
def test_background_identifiers_match_04f_metadata():
    """The committed public identifier CSVs are exactly what 07 derives from the 04f JSON."""
    import json
    meta = json.loads(METADATA_JSON.read_text())
    for name, key in [("activities", "activities"), ("scenario_mapping", "scenario_activities"),
                      ("constructed_inputs", "constructed_inputs")]:
        committed = pd.read_csv(ROOT / f"data/background_identifiers/{name}.csv", keep_default_na=False)
        derived = pd.DataFrame(meta[key])[list(committed.columns)]
        pd.testing.assert_frame_equal(committed.astype(str), derived.astype(str), obj=name)
