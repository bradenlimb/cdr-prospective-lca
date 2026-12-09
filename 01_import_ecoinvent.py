#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_import_ecoinvent.py

Create the Brightway project 'PLCA_Project' and import the licensed
ecoinvent 3.9.1 cutoff database (Wernet et al. 2016) as 'ecoinvent391_cutoff'.

WHY
    Every later step links foreground inputs to ecoinvent activities, and
    premise (03) builds its prospective databases from this one. ecoinvent is
    licensed, so it is not in the repository: supply your own ecoSpold02
    'datasets' folder with --ecoinvent-path or ECOINVENT_391_PATH in .env.

PIPELINE POSITION
    First step. Then 02_create_climate_method.py.

INPUT
    ecoinvent 3.9.1 cutoff ecoSpold02 datasets folder (licensed, local).
OUTPUT
    Brightway project 'PLCA_Project' with biosphere3 and ecoinvent391_cutoff.

NOTES
    Exchanges still missing 'input', 'amount' or 'type' after linking are
    dropped before the database is written.
    Run once per clean Brightway project; the script stops if the database exists.

REFERENCES
    Wernet, G. et al. (2016). The ecoinvent database version 3 (part I).
        Int. J. LCA 21, 1218-1230. https://doi.org/10.1007/s11367-016-1087-8
    Mutel, C. (2017). Brightway: an open source framework for life cycle
        assessment. JOSS 2(12), 236. https://doi.org/10.21105/joss.00236
"""

#%% Imports and settings ---------------------------------------------------------
from __future__ import annotations

import argparse
import os
from pathlib import Path

from bw2data import databases, projects
from bw2io import SingleOutputEcospold2Importer, bw2setup
from bw2io.strategies import link_biosphere_by_flow_uuid
from dotenv import load_dotenv


PROJECT = "PLCA_Project"
DATABASE = "ecoinvent391_cutoff"


#%% Command-line arguments (path from --ecoinvent-path or .env) ----------------------
def parse_args():
    script_dir = Path(__file__).resolve().parent
    load_dotenv(script_dir / ".env")
    load_dotenv(script_dir.parent / ".env", override=False)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--ecoinvent-path",
        default=os.environ.get("ECOINVENT_391_PATH"),
        help="Path to the ecoinvent 3.9.1 cutoff ecoSpold02 datasets directory",
    )
    parser.add_argument("--project", default=PROJECT)
    parser.add_argument("--database", default=DATABASE)
    return parser.parse_args()


#%% Import -------------------------------------------------------------------------
def main():
    args = parse_args()
    if not args.ecoinvent_path:
        raise SystemExit(
            "Supply --ecoinvent-path or set ECOINVENT_391_PATH to your licensed "
            "ecoinvent 3.9.1 cutoff datasets directory."
        )
    source = Path(args.ecoinvent_path).expanduser().resolve()
    if not source.is_dir():
        raise SystemExit(f"ecoinvent datasets directory does not exist: {source}")

    projects.set_current(args.project)
    if "biosphere3" not in databases:
        bw2setup()
    if args.database in databases:
        raise SystemExit(
            f"Database {args.database!r} already exists. Use a clean Brightway "
            "project or remove it deliberately before rerunning."
        )

    importer = SingleOutputEcospold2Importer(str(source), args.database, use_mp=False)
    importer.apply_strategies()
    importer.statistics()
    link_biosphere_by_flow_uuid(importer.data)

    clean_data = []
    for dataset in importer.data:
        dataset["exchanges"] = [
            exchange
            for exchange in dataset.get("exchanges", [])
            if all(key in exchange for key in ("input", "amount", "type"))
        ]
        clean_data.append(dataset)
    importer.write_database(data=clean_data)
    print(f"Imported {args.database} into Brightway project {args.project}")


if __name__ == "__main__":
    main()
