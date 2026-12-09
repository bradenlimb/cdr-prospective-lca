#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
03_generate_premise_databases.py

Generate the 12 prospective background databases with premise 2.2.9
(Sacchi et al. 2022): IMAGE SSP2-Base, SSP2-RCP2.6 and SSP2-RCP1.9 for
2020, 2030, 2040 and 2050 (decision 08).

WHY
    premise edits ecoinvent's electricity, fuels, heat, steel, cement,
    transport and other mapped markets to follow each IMAGE pathway and year.
    The foreground stays fixed, so differences between databases are
    background-system changes only.

PIPELINE POSITION
    After 02_create_climate_method.py. Before 04a-04f.

INPUTS
    Brightway database 'ecoinvent391_cutoff' (from 01).
    PREMISE_KEY in .env: the decryption key for premise's IAM scenario files,
        requested from the premise developers (see README). Never commit it.
OUTPUTS
    Brightway databases 'ecoinvent391_cutoff_<pathway>_<year>' (12).
    premise also writes change and scenario reports to export/ in the working
    folder; the 2025-07 reports confirm premise 2.2.9 (data/premise_provenance.csv).

NOTES
    keep_source_db_uncertainty=True copies ecoinvent's uncertainty data, but
    premise leaves 151 malformed records per database, so the Monte Carlo
    (06a) samples native ecoinvent instead (decision 21).

REFERENCE
    Sacchi, R. et al. (2022). PRospective EnvironMental Impact asSEment
        (premise): a streamlined approach to producing databases for
        prospective life cycle assessment using integrated assessment models.
        Renew. Sustain. Energy Rev. 160, 112311.
        https://doi.org/10.1016/j.rser.2022.112311
"""

#%% Imports and settings ---------------------------------------------------------
from __future__ import annotations

import itertools
import os
from pathlib import Path

from brightway2 import clear_cache, projects
from dotenv import load_dotenv
from premise import NewDatabase
from tqdm import tqdm


PROJECT = "PLCA_Project"
BASE_DATABASE = "ecoinvent391_cutoff"
SOURCE_VERSION = "3.9.1"
PATHWAYS = ["SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"]
YEARS = [2020, 2030, 2040, 2050]


#%% Generate and write each pathway-year database ---------------------------------
def main():
    script_dir = Path(__file__).resolve().parent
    load_dotenv(script_dir / ".env")
    load_dotenv(script_dir.parent / ".env", override=False)
    premise_key = os.environ.get("PREMISE_KEY")
    if not premise_key:
        raise SystemExit("Set PREMISE_KEY in the environment before running this script.")

    clear_cache()
    projects.set_current(PROJECT)
    combinations = list(itertools.product(PATHWAYS, YEARS))
    for pathway, year in tqdm(combinations, desc="Creating premise databases"):
        database = NewDatabase(
            scenarios=[{"model": "IMAGE", "pathway": pathway, "year": year}],
            key=premise_key,
            source_db=BASE_DATABASE,
            source_version=SOURCE_VERSION,
            system_model="cutoff",
            keep_source_db_uncertainty=True,
            quiet=True,
        )
        database.update_all = True
        database.update()
        output_name = f"{BASE_DATABASE}_{pathway}_{year}"
        database.write_db_to_brightway(name=output_name)
        print(f"Wrote {output_name}")


if __name__ == "__main__":
    main()
