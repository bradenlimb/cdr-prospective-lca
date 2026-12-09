# =============================================================================
# fig5_monte_carlo_violin.R  ->  Figure 5
# Input : outputs/monte_carlo_analysis/monte_carlo_draws_2020_rcp26.csv.gz (from 06a)
# Output: Publication/Figures/Figure 5 - Monte Carlo uncertainty.png/.pdf
# Run   : bash run_figures.sh (sets a UTF-8 locale; needed for the CO2 subscript)
# =============================================================================
#
# Monte Carlo violin plot for the 2020 SSP2-RCP2.6 results.
# Uses the same RColorBrewer Set1 technology palette and ggplot theme as the
# prospective LCA figures in fig2_prospective_trajectories.R.

rm(list = ls())

library(ggplot2)
library(dplyr)
library(readr)
library(RColorBrewer)

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
if (length(script_arg) == 0) stop("Run this file with Rscript.")
script_path <- normalizePath(sub("^--file=", "", script_arg[1]))
plotting_dir <- dirname(script_path)
project_dir <- dirname(plotting_dir)

input_file <- file.path(
  project_dir,
  "outputs",
  "monte_carlo_analysis",
  "monte_carlo_draws_2020_rcp26.csv.gz"
)
output_dir <- file.path(
  project_dir,
  "Publication",
  "Figures"
)
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
output_png <- file.path(output_dir, "Figure 5 - Monte Carlo uncertainty.png")
output_pdf <- file.path(output_dir, "Figure 5 - Monte Carlo uncertainty.pdf")

technology_order <- c(
  "Biomass Burial",
  "Carbon Mineralization",
  "DAC (Electric Grid)",
  "DAC (Natural Gas)",
  "DAC (Renewable + Storage)",
  "Enhanced Rock Weathering"
)

technology_labels <- c(
  "Biomass Burial" = "Biomass Burial",
  "Carbon Mineralization" = "Carbon Mineralization",
  "DAC (Electric Grid)" = "DAC (Electric Grid)",
  "DAC (Natural Gas)" = "DAC (Natural Gas)",
  "DAC (Renewable + Storage)" = "DAC (Renewable + Storage)",
  "Enhanced Rock Weathering" = "Enhanced Rock Weathering"
)

# Preserve the technology-specific colors used by the other publication plots.
set1 <- brewer.pal(9, "Set1")
technology_colors <- c(
  "Biomass Burial" = set1[3],
  "Carbon Mineralization" = set1[5],
  "DAC (Electric Grid)" = set1[2],
  "DAC (Natural Gas)" = set1[1],
  "DAC (Renewable + Storage)" = set1[4],
  "Enhanced Rock Weathering" = "#F781BF"
)

draws <- read_csv(input_file, show_col_types = FALSE) %>%
  filter(Technology %in% technology_order) %>%
  mutate(Technology = factor(Technology, levels = technology_order))

if (nrow(draws) != 60000) {
  stop(paste("Expected 60,000 CDR-configuration draws; found", nrow(draws)))
}

interval_summary <- draws %>%
  group_by(Technology) %>%
  summarise(
    p05 = quantile(GWP, 0.05),
    median = median(GWP),
    p95 = quantile(GWP, 0.95),
    .groups = "drop"
  )

line_size_margin <- 0.5
text_size <- 12
margin_size <- 0.25

custom_theme <- theme_minimal() +
  theme(
    text = element_text(color = "black"),
    axis.line = element_line(linewidth = line_size_margin, color = "black"),
    axis.ticks = element_line(color = "black"),
    axis.ticks.length = unit(0.1, "cm"),
    plot.margin = unit(rep(margin_size, 4), "cm"),
    axis.title = element_text(size = text_size, color = "black"),
    axis.text.y = element_text(size = text_size, color = "black"),
    axis.text.x = element_text(size = text_size, angle = 25, hjust = 1, vjust = 1, color = "black"),
    plot.title = element_text(size = 16, face = "bold", hjust = 0.5, color = "black"),
    legend.position = "none",
    panel.grid.minor = element_blank()
  )

violin_plot <- ggplot(draws, aes(x = Technology, y = GWP, fill = Technology)) +
  geom_violin(
    trim = FALSE,
    scale = "width",
    width = 0.86,
    alpha = 0.72,
    color = "black",
    linewidth = 0.45
  ) +
  geom_errorbar(
    data = interval_summary,
    width = 0.08,
    linewidth = 0.75,
    color = "black",
    inherit.aes = FALSE,
    mapping = aes(x = Technology, ymin = p05, ymax = p95)
  ) +
  geom_point(
    data = interval_summary,
    aes(x = Technology, y = median),
    shape = 21,
    size = 2.5,
    stroke = 0.7,
    fill = "white",
    color = "black",
    inherit.aes = FALSE
  ) +
  geom_hline(
    yintercept = 1000,
    linetype = "dashed",
    linewidth = 0.65,
    color = "black"
  ) +
  annotate(
    "text",
    x = 6.32,
    y = 1018,
    label = "0% CO₂ removal efficiency",
    hjust = 1,
    vjust = 0,
    size = 3.7
  ) +
  scale_fill_manual(values = technology_colors, breaks = technology_order) +
  scale_x_discrete(labels = technology_labels, drop = FALSE) +
  scale_y_continuous(
    breaks = seq(0, 1800, by = 200),
    labels = scales::label_comma(accuracy = 1),
    expand = expansion(mult = c(0, 0))
  ) +
  # Zoom without removing extreme draws from the violin-density calculation.
  coord_cartesian(ylim = c(0, 1850), expand = FALSE) +
  labs(
    title = "Monte Carlo uncertainty distributions (2020 SSP2-RCP2.6)",
    x = NULL,
    y = "Global warming potential (kg CO₂e / t CO₂ removed)"
  ) +
  custom_theme

ggsave(output_png, plot = violin_plot, width = 11, height = 6.4, dpi = 450, bg = "white")
ggsave(output_pdf, plot = violin_plot, width = 11, height = 6.4, device = cairo_pdf, bg = "white")

message("Saved: ", output_png)
message("Saved: ", output_pdf)
