# =============================================================================
# fig4_tornado_sensitivity.R  ->  Figure 4
# Input : Plotting/plot_long_traci_by_tech_sensitivity.xlsx   (from 05b)
# Output: Publication/Figures/Figure 4 - foreground tornado sensitivity.png/.pdf,
#         Figure 4 - plotted sensitivity values.csv, Figure 4 panels/ (gitignored)
#         Final labels are added in PowerPoint (Figure 4 - Sensitivity Figure.pptx).
# Run   : bash run_figures.sh (sets a UTF-8 locale; needed for the ± and Δ labels)
# =============================================================================
#
# Foreground sensitivity tornado plot for the revised manuscript.
#
# The -20% and +20% perturbations for a given year are intentionally plotted
# on the same horizontal row (position = "identity"). Each input occupies one
# fixed-height facet, so bar thickness is consistent across technologies.

rm(list = ls())

library(readxl)
library(ggplot2)
library(dplyr)
library(tidyr)
library(stringr)
library(forcats)
library(patchwork)
library(cowplot)
library(scales)

# Resolve paths consistently in RStudio and Rscript.
script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
if (length(script_arg) > 0) {
  script_path_raw <- sub("^--file=", "", script_arg[1])
  # Rscript encodes spaces as ~+~ on some macOS installations.
  script_path <- normalizePath(gsub("~\\+~", " ", script_path_raw))
  plot_dir <- dirname(script_path)
} else {
  source_dir <- getSrcDirectory(function(){})[1]
  if (is.na(source_dir) || !nzchar(source_dir)) stop("Unable to locate the script directory.")
  plot_dir <- normalizePath(source_dir)
}

root_dir <- dirname(plot_dir)
output_dir <- file.path(root_dir, "Publication", "Figures")
panel_dir <- file.path(output_dir, "Figure 4 panels")
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
dir.create(panel_dir, recursive = TRUE, showWarnings = FALSE)

input_file <- file.path(plot_dir, "plot_long_traci_by_tech_sensitivity.xlsx")

technology_order <- c(
  "Biomass Burial",
  "Carbon Mineralization",
  "DAC (Electric Grid)",
  "DAC (Natural Gas)",
  "DAC (Renewable + Storage)",
  "Enhanced Rock Weathering"
)

# Exact manuscript naming used in Figures 2 and 3.
technology_labels <- c(
  "Biomass Burial" = "Biomass Burial",
  "Carbon Mineralization" = "Carbon Mineralization",
  "DAC (Electric Grid)" = "DAC (Electric Grid)",
  "DAC (Natural Gas)" = "DAC (Natural Gas)",
  "DAC (Renewable + Storage)" = "DAC (Renewable + Storage)",
  "Enhanced Rock Weathering" = "Enhanced Rock Weathering"
)

# Eight equal-width editing slots for the combined layout. Every row pairs two
# panels with the same number of inputs (6, 3, 3, 5), so every input row in
# every panel is the same height. Biomass burial (6 inputs) and DAC renewable
# (3) have no partner with a matching count, so they are deliberately
# duplicated in the right column; carbon mineralization and ERW (5 each)
# share row 4. Panels are rearranged in PowerPoint (2026-11-17).
panel_manifest <- tibble::tribble(
  ~Slot, ~Row, ~Column, ~Technology,
  1L, 1L, 1L, "Biomass Burial",
  2L, 1L, 2L, "Biomass Burial",
  3L, 2L, 1L, "DAC (Electric Grid)",
  4L, 2L, 2L, "DAC (Natural Gas)",
  5L, 3L, 1L, "DAC (Renewable + Storage)",
  6L, 3L, 2L, "DAC (Renewable + Storage)",
  7L, 4L, 1L, "Carbon Mineralization",
  8L, 4L, 2L, "Enhanced Rock Weathering"
)

series_levels <- c("2020 -20%", "2020 +20%", "2050 -20%", "2050 +20%")
series_colors <- c(
  "2020 -20%" = "#A6CEE3",
  "2020 +20%" = "#1F78B4",
  "2050 -20%" = "#FB9A99",
  "2050 +20%" = "#E31A1C"
)

# Read the normalized global-warming results (kg CO2e emitted per tonne CO2e
# removed) for the central SSP2-RCP2.6 scenario.
sens_all <- read_excel(input_file, sheet = "Global warming") %>%
  filter(Scenario == "SSP2-RCP26", Year %in% c(2020, 2050))

base <- sens_all %>%
  filter(Technology %in% technology_order) %>%
  select(Scenario, Year, BaseTechnology = Technology, BaseValue = Value)

variants <- sens_all %>%
  filter(str_detect(Technology, fixed("__"))) %>%
  separate(
    Technology,
    into = c("BaseTechnology", "Input", "Direction"),
    sep = "__",
    extra = "merge"
  ) %>%
  filter(
    BaseTechnology %in% technology_order,
    Direction %in% c("-20%", "+20%")
  ) %>%
  left_join(base, by = c("Scenario", "Year", "BaseTechnology")) %>%
  mutate(Difference = Value - BaseValue) %>%
  filter(abs(Difference) > 1e-10)

# Retain every non-zero approved foreground parameter. This naturally gives
# 6/5/3/3/3/5 inputs in the manuscript technology order (biomass gained
# cultivation in 2026-11-16, Q18).
input_importance <- variants %>%
  group_by(BaseTechnology, Input) %>%
  summarise(Importance = max(abs(Difference), na.rm = TRUE), .groups = "drop")

sens <- variants %>%
  inner_join(input_importance, by = c("BaseTechnology", "Input")) %>%
  mutate(
    BaseTechnology = factor(BaseTechnology, levels = technology_order),
    YearLabel = factor(as.character(Year), levels = c("2020", "2050")),
    Series = factor(paste(Year, Direction), levels = series_levels)
  )

create_subplot <- function(technology, show_legend = TRUE) {
  tech_df <- sens %>%
    filter(BaseTechnology == technology)

  input_order <- tech_df %>%
    distinct(Input, Importance) %>%
    arrange(desc(Importance)) %>%
    pull(Input)

  tech_df <- tech_df %>%
    mutate(
      Input = factor(Input, levels = input_order),
      # Labels report the actual sensitivity-case result, not the delta used
      # to size the tornado bar. Values are kg CO2e per tonne CO2e removed.
      ValueLabel = label_number(accuracy = 0.1, big.mark = ",")(Value)
    )

  x_limit <- max(abs(tech_df$Difference), na.rm = TRUE) * 1.35

  p <- ggplot(
    tech_df,
    aes(x = YearLabel, y = Difference, fill = Series)
  ) +
    geom_hline(yintercept = 0, color = "black", linewidth = 0.35) +
    # position = identity is essential: +/-20% for each year share one row.
    geom_col(position = "identity", width = 0.46) +
    geom_text(
      aes(
        label = ValueLabel,
        hjust = ifelse(Difference < 0, 1.12, -0.12)
      ),
      position = "identity",
      color = "black",
      size = 2.55,
      show.legend = FALSE
    ) +
    facet_grid(
      rows = vars(Input),
      scales = "fixed",
      space = "fixed",
      switch = "y"
    ) +
    coord_flip(clip = "off") +
    scale_fill_manual(
      values = series_colors,
      breaks = series_levels,
      drop = FALSE,
      name = "Perturbation"
    ) +
    scale_y_continuous(
      limits = c(-x_limit, x_limit),
      labels = label_number(accuracy = 0.1),
      expand = expansion(mult = c(0.02, 0.02))
    ) +
    scale_x_discrete(drop = FALSE) +
    labs(
      x = NULL,
      y = "Δ GWP (kg CO₂e / t CO₂ removed)",
      title = technology_labels[[technology]]
    ) +
    theme_bw(base_size = 10) +
    theme(
      panel.grid.major.y = element_blank(),
      panel.grid.minor = element_blank(),
      panel.spacing.y = unit(0.08, "lines"),
      strip.placement = "outside",
      strip.background = element_blank(),
      strip.text.y.left = element_text(angle = 0, hjust = 1, size = 8.5),
      plot.title = element_text(size = 11, face = "bold", hjust = 0.5),
      axis.title.x = element_text(size = 9.5),
      axis.text.x = element_text(size = 8.5),
      axis.text.y = element_blank(),
      axis.ticks.y = element_blank(),
      legend.position = if (show_legend) "bottom" else "none",
      legend.title = element_text(size = 9, face = "bold"),
      legend.text = element_text(size = 8),
      legend.key.size = unit(0.42, "cm"),
      # Added lower margin separates each row's x-axis label from the title
      # of the following row in the combined figure.
      plot.margin = margin(7, 10, 18, 5)
    ) +
    guides(fill = guide_legend(nrow = 1, byrow = TRUE))

  p
}

# Build the requested eight plotting slots, including the intentional copies.
panel_plots <- lapply(panel_manifest$Technology, create_subplot, show_legend = TRUE)

# patchwork applies these ratios to the panel areas only (titles and axes are
# fixed size), so heights equal to each row's input count (6, 3, 3, 5) give
# every input row the same physical height in every panel.
combined_plot <- wrap_plots(panel_plots, ncol = 2, nrow = 4) +
  plot_layout(heights = c(6, 3, 3, 5), guides = "collect") +
  plot_annotation(
    title = "Sensitivity Analysis: ±20% Parameter Variation",
    theme = theme(plot.title = element_text(size = 14, face = "bold", hjust = 0.5))
  ) &
  theme(legend.position = "bottom")

figure_base <- file.path(output_dir, "Figure 4 - foreground tornado sensitivity")
ggsave(
  paste0(figure_base, ".png"), combined_plot,
  width = 12, height = 12, units = "in", dpi = 450, bg = "white"
)
ggsave(
  paste0(figure_base, ".pdf"), combined_plot,
  width = 12, height = 12, units = "in", device = cairo_pdf, bg = "white"
)

# Save eight clean, equal-width panels for manual PowerPoint/Photoshop layout.
# Remove panels from an earlier layout first, so a slot never keeps a stale file.
unlink(list.files(panel_dir, pattern = "^[0-9]{2}_.*\\.(png|pdf)$", full.names = TRUE))
for (i in seq_len(nrow(panel_manifest))) {
  tech <- panel_manifest$Technology[i]
  n_inputs <- sens %>%
    filter(BaseTechnology == tech) %>%
    distinct(Input) %>%
    nrow()

  safe_tech <- str_replace_all(tech, "[^A-Za-z0-9]+", "_") %>%
    str_remove("_$")
  panel_base <- file.path(
    panel_dir,
    sprintf("%02d_%s", panel_manifest$Slot[i], safe_tech)
  )
  panel_plot <- create_subplot(tech, show_legend = FALSE)
  panel_height <- n_inputs * 0.55 + 1.65

  ggsave(
    paste0(panel_base, ".png"), panel_plot,
    width = 7, height = panel_height, units = "in", dpi = 450, bg = "white"
  )
  ggsave(
    paste0(panel_base, ".pdf"), panel_plot,
    width = 7, height = panel_height, units = "in", device = cairo_pdf, bg = "white"
  )
}

# Standalone legend for manual assembly.
legend_source <- create_subplot("Biomass Burial", show_legend = TRUE)
legend_grob <- cowplot::get_plot_component(legend_source, "guide-box-bottom")
legend_plot <- cowplot::ggdraw(legend_grob)
ggsave(
  file.path(panel_dir, "Sensitivity legend.png"), legend_plot,
  width = 6.5, height = 0.75, units = "in", dpi = 450, bg = "white"
)
ggsave(
  file.path(panel_dir, "Sensitivity legend.pdf"), legend_plot,
  width = 6.5, height = 0.75, units = "in", device = cairo_pdf, bg = "white"
)

write.csv(
  sens %>% arrange(BaseTechnology, desc(Importance), Input, Year, Direction),
  file.path(output_dir, "Figure 4 - plotted sensitivity values.csv"),
  row.names = FALSE
)
write.csv(
  panel_manifest,
  file.path(panel_dir, "Panel manifest.csv"),
  row.names = FALSE
)

message("Saved Figure 4 and editable panels to: ", output_dir)
