"""Functional-unit denominators in _Technology Values All.xlsx ('Use', column B).

The FU is 1 t of GROSS atmospheric CO2 removed and durably stored (decision 02).
Until 2026-11-16 the ERW and biomass rows divided by gross removal minus a
static emission estimate (decision 32). These tests stop that from coming back.
"""
import openpyxl
import pandas as pd
import pytest

from config import TECH_WORKBOOK
from plca_helpers import REMOVAL_COL

# Row -> expected formula in 'Use'!B (gross removal, never net).
EXPECTED_FORMULAS = {
    "Biomass Burial": "='Biomass Burial'!N30*'Biomass Burial'!Q36",   # buried CO2 x 0.9 retention
    "Enhanced Rock Weathering": "='AIST EWR Conference'!T9",          # equilibrium uptake
    "DAC (Natural Gas)": "='DAC - NG'!T7",
    "DAC (Electric Grid)": "='DAC - Grid'!T7",
    "Carbon Mineralization": "='Mineralization - VT Direct V2'!U10",
}

# Cached values (t CO2 per modeled plant), from decision 32 and the workbook.
EXPECTED_VALUES_T = {
    "Biomass Burial": 413_370.8 * 0.9,
    "Enhanced Rock Weathering": 10_907.4,
}


@pytest.fixture(scope="module")
def use_sheet_formulas():
    ws = openpyxl.load_workbook(TECH_WORKBOOK)["Use"]
    header = [cell.value for cell in ws[1]]
    col = header.index(REMOVAL_COL) + 1
    return {ws.cell(row, 1).value: ws.cell(row, col).value for row in range(2, ws.max_row + 1)}


@pytest.mark.parametrize("technology, formula", EXPECTED_FORMULAS.items())
def test_denominator_formula_is_gross(use_sheet_formulas, technology, formula):
    assert use_sheet_formulas[technology] == formula


def test_denominators_have_no_subtraction(use_sheet_formulas):
    for technology in ("Biomass Burial", "Enhanced Rock Weathering"):
        assert "-" not in use_sheet_formulas[technology].lstrip("=")


@pytest.mark.parametrize("technology, expected", EXPECTED_VALUES_T.items())
def test_denominator_cached_values(technology, expected):
    use = pd.read_excel(TECH_WORKBOOK, sheet_name="Use", index_col=0)
    assert use.loc[technology, REMOVAL_COL] == pytest.approx(expected, rel=1e-4)
