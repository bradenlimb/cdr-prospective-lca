#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$repo_dir"

# R reads the plotting scripts as UTF-8 only under a UTF-8 locale; without one,
# labels such as "±20%", "Δ GWP" and "CO₂" render as "..".
export LANG="${LANG:-en_US.UTF-8}"
export LC_ALL="${LC_ALL:-en_US.UTF-8}"

# Figure 1 is drawn in draw.io (Publication/Figures/Figure 1 - system boundaries.drawio)
# and exported by hand; it has no script.
Rscript Plotting/fig2_prospective_trajectories.R
Rscript Plotting/fig3_foreground_contributions.R
Rscript Plotting/fig4_tornado_sensitivity.R
Rscript Plotting/fig5_monte_carlo_violin.R

echo "Figures written to $repo_dir/Publication/Figures"
