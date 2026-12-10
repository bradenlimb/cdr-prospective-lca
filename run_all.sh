#!/usr/bin/env bash
# Run the whole analysis pipeline in order, then the figures and the checks.
#
# Usage (from any folder, inside the `plca` conda environment):
#   bash run_all.sh                       # 05a -> 07, figures, tests (no Brightway needed
#                                         #   except 06a, which reads Brightway only with
#                                         #   --force-background). Without the ecoinvent-
#                                         #   derived files (public clone) 05a, 05b and 06a
#                                         #   are skipped.
#   bash run_all.sh --brightway           # also re-extract background factors (04a-04f);
#                                         #   needs the Brightway project PLCA_Project
#   bash run_all.sh --force-background    # regenerate the Monte Carlo background library
#                                         #   from ecoinvent (about 6 extra minutes)
#   bash run_all.sh --no-tests            # skip pytest and validate_package.py
#
# Steps 01-03 (ecoinvent import, climate method, premise databases) are one-time
# database builds and are not run here; see README "Complete execution order".
# Set PYTHON to choose the interpreter (default: python on PATH).
set -euo pipefail

repo_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$repo_dir"
PY="${PYTHON:-python}"

brightway=0
force_background=""
tests=1
for arg in "$@"; do
  case "$arg" in
    --brightway) brightway=1 ;;
    --force-background) force_background="--force-background" ;;
    --no-tests) tests=0 ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

step() { echo; echo "=== $* ==="; }
started=$(date +%s)

if [ "$brightway" -eq 1 ]; then
  step "04a background TRACI factors"; "$PY" 04a_extract_background_factors.py
  step "04b nickel factors";           "$PY" 04b_extract_nickel_factors.py
  step "04d CO2 transport and storage"; "$PY" 04d_build_co2_transport_storage.py
  step "04e PV + LFP electricity";     "$PY" 04e_build_renewable_storage.py
  step "04f background metadata";      "$PY" 04f_export_background_metadata.py
fi

# The ecoinvent-derived background factors are not distributed (decision 37).
# Without them (a public clone), 05a, 05b and 06a cannot run; their committed
# outputs are used instead and everything downstream still runs. The check
# comes after 04a-04f so that a --brightway run on a fresh clone, which creates
# these files, goes on to 05a, 05b and 06a.
licensed=1
for f in data/derived_licensing_review/Brightway_TRACI-Raw_full_technologies_use.xlsx \
         export/co2_transport_storage_traci.csv export/renewable_storage_traci.csv; do
  [ -f "$f" ] || licensed=0
done
if [ "$licensed" -eq 0 ]; then
  echo "ecoinvent-derived factors not found: skipping 05a, 05b and 06a (using committed outputs)."
  echo "Regenerate them with 01-04f and a licensed ecoinvent 3.9.1 copy for a full rerun."
fi

if [ "$licensed" -eq 1 ]; then
  step "05a deterministic results";      "$PY" 05a_technology_calculations.py
  step "05b +/-20% sensitivity";         "$PY" 05b_sensitivity_calculations.py
fi
step "05c mineralization scenarios";     "$PY" 05c_mineralization_scenarios.py
if [ "$licensed" -eq 1 ]; then
  step "06a Monte Carlo";                "$PY" 06a_monte_carlo_analysis.py $force_background
fi
step "06b ERW timing sensitivity";       "$PY" 06b_erw_timing_sensitivity.py
step "07 Supporting Information";        "$PY" 07_build_supporting_information.py
step "Figures";                          PATH="$(dirname "$(command -v "$PY")"):$PATH" bash run_figures.sh

if [ "$tests" -eq 1 ]; then
  step "Tests";                          "$PY" -m pytest -q
  step "Package validation";             "$PY" validate_package.py
fi

echo
echo "Pipeline finished in $(( ($(date +%s) - started) / 60 )) min."
