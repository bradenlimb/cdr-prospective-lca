# =============================================================================
# fig3_foreground_contributions.R  ->  Figure 3
# Stacked bars of each foreground input's contribution to life cycle GHG per
# functional unit, SSP2-RCP2.6, 2020-2050, six CDR configurations. Negative
# bars are credits (mineralization nickel displacement).
# Input : Plotting/lci_contributions_long.csv   (GWP subset written by 05a)
# Output: Publication/Figures/Figure 3 - foreground contribution analysis.png/.pdf
# Run   : bash run_figures.sh (sets a UTF-8 locale) or Rscript from any folder
# =============================================================================

# Clear the Environment Each Run
rm(list = ls())

# Load necessary libraries
library(readxl)
library(ggplot2)
library(dplyr)
library(RColorBrewer)
library(tibble)

# Set the working directory to this script's folder in both RStudio and Rscript.
script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
if (length(script_arg) > 0) {
  script_path <- normalizePath(sub("^--file=", "", script_arg[1]))
  setwd(dirname(script_path))
} else {
  source_dir <- getSrcDirectory(function(){})[1]
  if (!is.na(source_dir) && nzchar(source_dir)) setwd(source_dir)
}

#### INPUTS ####

# Path to the CSV exported from Python
csv_path <- "lci_contributions_long.csv"

# Choose which TRACI impact to plot
# (must match the values in the Impact column; e.g. "Global warming", 
#  "Global warming (EcoInvent)", etc.)
impact_to_plot <- "Global warming"

# Current manuscript technology set: the six CDR configurations only;
# renewable-plus-storage DAC is included as the third DAC configuration.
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

# Choose the two scenario-year combos to compare (EDIT THIS)
# Scenario should match the short Scenario names from Python
# (e.g., "Base", "RCP26", "RCP19", "Default")
# scenarios_to_plot <- tribble(
#   ~Scenario, ~Year, ~BarLabel,
#   "SSP2-Base",   2020,   "2020 RCP6.0",
#   "SSP2-RCP19",  2050,   "2050 RCP1.9"
# )

scenarios_to_plot <- tribble(
  ~Scenario, ~Year, ~BarLabel,
  "SSP2-RCP26",   2020,   "2020",
  "SSP2-RCP26",   2030,   "2030",
  "SSP2-RCP26",   2040,   "2040",
  "SSP2-RCP26",  2050,   "2050"
)

#### Y-AXIS LABELS & BREAKS (TECH VIEW) ####

y_labels_tech <- list(
  "Acidification" = "Acidification (kg SO2e/tCO2 removed and stored)",
  "Global warming (Brightway)" = "Global Warming [Brightway] (kg CO2e/tCO2 removed and stored)",
  "Global warming (EcoInvent)" = "Global Warming [EcoInvent] (kg CO2e/tCO2 removed and stored)",
  "Global warming" = "Global Warming (kg CO2e/tCO2 removed and stored)",
  "Ecotoxicity" = "Ecotoxicity (CTUe/tCO2 removed and stored)",
  "Eutrophication" = "Eutrophication (kg Neq/tCO2 removed and stored)",
  "Carcinogenics" = "Carcinogenics (CTUh/tCO2 removed and stored)",
  "Non carcinogenics" = "Non carcinogenics (CTUh/tCO2 removed and stored)",
  "Ozone depletion" = "Ozone depletion (kg CFC-11eq/tCO2 removed and stored)",
  "Respiratory effects" = "Respiratory effects (kg PM2.5eq/tCO2 removed and stored)",
  "Smog" = "Smog (kg O3eq/tCO2 removed and stored)"
)

y_breaks_tech <- list(
  "Acidification" = seq(0, 9, by = 1),
  "Global warming (Brightway)" = seq(0, 1600, by = 200),
  "Global warming (EcoInvent)" = seq(0, 1600, by = 200),
  "Global warming" = seq(-200, 1600, by = 200),
  "Ecotoxicity" = seq(0, 15000, by = 1000),
  "Eutrophication" = seq(0, 4, by = 0.5),
  "Carcinogenics" = seq(0, 1e-4, by = 1e-5),
  "Non carcinogenics" = seq(0, 4e-4, by = 2.5e-5),
  "Ozone depletion" = seq(0, 3e-4, by = 2.5e-5),
  "Respiratory effects" = seq(0, 2, by = 0.25),
  "Smog" = seq(0, 50, by = 5)
)

# Pull the y-label and breaks for the selected impact
y_label_selected  <- y_labels_tech[[impact_to_plot]]
y_breaks_selected <- y_breaks_tech[[impact_to_plot]]

if (is.null(y_label_selected) || is.null(y_breaks_selected)) {
  stop(paste("Impact not found in y_labels_tech / y_breaks_tech:", impact_to_plot))
}

#### CUSTOM THEME (from your line-chart code) ####

line_size_margin <- 0.5
text_size        <- 12
margin_size      <- 0.25

custom_theme <- theme_minimal() +
  theme(
    axis.line = element_line(size = line_size_margin, color = "black"),
    axis.ticks = element_line(color = "black"),
    axis.ticks.length = unit(0.1, "cm"),
    axis.ticks.y.left = element_line(size = line_size_margin, linetype = "solid"),
    axis.ticks.x.bottom = element_line(size = line_size_margin, linetype = "solid"),
    axis.ticks.x = element_line(color = "black"),
    axis.ticks.y = element_line(color = "black"),
    plot.margin = unit(c(margin_size, margin_size, margin_size, margin_size), "cm"),
    axis.title.x = element_text(size = text_size),
    axis.title.y = element_text(size = text_size),
    axis.text.x  = element_text(size = text_size),
    axis.text.y  = element_text(size = text_size)
  )

#### DATA PREP ####

df_all <- read.csv(csv_path, stringsAsFactors = FALSE)

# Keep only the impact we want
df_imp <- df_all %>%
  filter(
    Impact == impact_to_plot,
    # The export also contains one-at-a-time sensitivity cases encoded as
    # "Technology__Input__+/-20%".  Keep only the six central technology cases
    # in this contribution figure; sensitivity cases are plotted separately.
    !grepl("__", Technology, fixed = TRUE),
    Technology %in% technology_order
  )

# Join with the two scenario-year combos we care about
df_plot <- df_imp %>%
  inner_join(scenarios_to_plot, by = c("Scenario", "Year"))

# Ensure sane factor ordering
df_plot <- df_plot %>%
  mutate(
    BarLabel   = factor(BarLabel, levels = unique(scenarios_to_plot$BarLabel)),
    Technology = factor(Technology, levels = technology_order),
    LCI        = factor(LCI)
  )

# Optionally aggregate in case of duplicates (shouldn't usually be necessary)
df_plot <- df_plot %>%
  group_by(Technology, LCI, BarLabel, Impact) %>%
  summarise(Value = sum(Value), .groups = "drop")

# Keep only LCI inputs that actually contribute in the selected scenarios
df_plot <- df_plot %>%
  group_by(LCI) %>%
  filter(any(Value != 0)) %>%
  ungroup()

# -------------------------
# Create an RColorBrewer palette for LCI inputs
# -------------------------

# Number of unique LCI inputs used
n_lci <- length(unique(df_plot$LCI))

# Choose your base Brewer palette (Set3 is common for categorical stacks)
base_pal <- brewer.pal(8, "Set1")  # max 12 colors available

# If you have <= 12 LCIs, just take the first n_lci colors
if (n_lci <= length(base_pal)) {
  pal_lci <- base_pal[1:n_lci]
  
} else {
  # If you have MORE LCIs than the palette supports, interpolate colors
  pal_lci <- colorRampPalette(base_pal)(n_lci)
}

# Define your manual mapping
# Use HEX codes or standard R color names
pal_lci <- c(
  "Diesel Combustion" = "#92C051FF",  # Blue
  "Electricity Mix"     = "#F4C40FFF",  # Red
  "Electricity Mix SERC" = "#F4C40FFF",
  "Renewable Electricity + Storage" = "#FBE183FF",
  "Excavation"  = "#E87B89FF",  # Gray
  "Spreading"       = "#9B3441FF",  # Purple
  "Glycine"       = "#FE9B00FF",  # Brown
  "DAC CO2 supply"      = "#56B4E9FF",   # Atmospheric CO2 supplied by DAC
  "CO2 Transport and Storage" = "#009E73FF", # Compression, pipeline, and injection
  "Industrial CO2"      = "#D8443CFF",   # Pink
  "Land Use Change"     = "#2B9B81FF",  # Red
  "Mining"= "#DE597CFF",  # Gray
  "Nickel, class 1" = "#4D4D4DFF", # Avoided Class 1 nickel production
  "Natural Gas Electricity"       = "#1F6E9CFF",  # Purple
  "Natural Gas Heat"       = "#9F5691FF",  # Brown
  "Plastic Sheets"      = "#E6A2A6FF",   # Pink
  "Transport"      = "#633372FF",  # Pink
  "Biomass Cultivation" = "#A0522DFF"  # Perennial-grass cultivation and harvest (Q18)
)

c("#FBE183FF", "#F4C40FFF", "#FE9B00FF", "#D8443CFF", "#9B3441FF",
  "#DE597CFF", "#E87B89FF", "#E6A2A6FF", "#AA7AA1FF", "#9F5691FF",
  "#633372FF", "#1F6E9CFF", "#2B9B81FF", "#92C051FF")
# 
# 
# library(paletteer)
# pal_lci <- paletteer_d("MetBrewer::Signac")


#### PLOT: STACKED BARS (2 PER TECH, STACKED BY LCI) ####

p <- ggplot(df_plot, aes(x = BarLabel, y = Value, fill = LCI)) +
  geom_hline(yintercept = 0, linewidth = 0.35, color = "black") +
  geom_col(width = 0.72) +
  facet_wrap(
    ~ Technology, ncol = 3, scales = "free_y",
    labeller = as_labeller(technology_labels)
  ) +
  scale_fill_manual(values = pal_lci, name = "LCI Input") +
  scale_y_continuous(
    name = "Global Warming (kg CO2e emitted / t CO2 removed)",
    expand = expansion(mult = c(0.08, 0.08))
  ) +
  labs(
    x = NULL,
    # title = paste("LCI contributions by technology and scenario –", impact_to_plot),
    # subtitle = "Stacked bars: 2020 vs 2050 scenarios per technology"
  ) +
  custom_theme +
  theme(
    legend.position = "right",
    strip.text = element_text(face = "bold", size = 11),
    panel.spacing = unit(1, "lines")
  )

print(p)

# Save if you want
output_dir <- file.path(
  dirname(getwd()), "Publication", "Figures"
)
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
output_base <- file.path(output_dir, "Figure 3 - foreground contribution analysis")

ggsave(
  paste0(output_base, ".png"), plot = p,
  height = 7.5, width = 12, units = "in", dpi = 450, bg = "white"
)
ggsave(
  paste0(output_base, ".pdf"), plot = p,
  height = 7.5, width = 12, units = "in", device = cairo_pdf
)
