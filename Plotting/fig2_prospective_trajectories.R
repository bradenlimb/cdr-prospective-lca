# =============================================================================
# fig2_prospective_trajectories.R  ->  Figure 2
# Prospective climate impact ratio (kg CO2e emitted per kg CO2 removed) for the
# six CDR configurations, 2020-2050, shaded across SSP2-Base, SSP2-RCP2.6 and
# SSP2-RCP1.9. Final axis labels are added in PowerPoint
# (Publication/Figures/Figure 2 - Combined Figure with Labels.pptx).
# Input : Plotting/plot_long_traci_by_tech.xlsx   (from 05a)
# Output: Publication/Figures/Figure 2 - prospective climate impact ratio.png/.pdf
# Run   : bash run_figures.sh (sets a UTF-8 locale) or Rscript from any folder
# =============================================================================

# Clear the Environment Each Run
rm(list = ls())

# Load necessary libraries
library(readxl)
library(ggplot2)
library(dplyr)
library(RColorBrewer)
library(patchwork)
library(magick)

# Set the working directory to this script's folder in both RStudio and Rscript.
script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
if (length(script_arg) > 0) {
  script_path <- normalizePath(sub("^--file=", "", script_arg[1]))
  setwd(dirname(script_path))
} else {
  source_dir <- getSrcDirectory(function(){})[1]
  if (!is.na(source_dir) && nzchar(source_dir)) setwd(source_dir)
}


#### SET INPUTS ####

# Choose if we are plotting all of the technologies or just the LCI inputs
# input_use = 'input'
input_use = 'tech'

# Current manuscript technology set. Post-combustion carbon capture is an SI
# emissions-avoidance benchmark and is intentionally excluded here. The
# renewable-plus-storage DAC configuration replaces it in the six-panel CDR
# comparison.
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
  "Enhanced Rock Weathering" = "Enhanced Rock Weathering",
  "DAC (Renewable + Storage)" = "DAC (Renewable + Storage)"
)

# Allows us to filter by a certain RCP scenario
filter_database = TRUE
filter_value = 3 # Default=0 SSP2-Base=1 SSP2-RCP19=2 SSP2-RCP26=3
filter_name =  paste0('_',filter_value)

# If input_use == 'input' we will filter based on the following
technology_keep = 'Electricity Mix'
functional_unit = 'MWh'

# Define up to 5 colors from Set1 or Dark2
orig <- brewer.pal(9, "Set1")
color_profile <- c(
  "Biomass Burial" = orig[3],
  "Carbon Mineralization" = orig[5],
  "DAC (Electric Grid)" = orig[2],
  "DAC (Natural Gas)" = orig[1],
  "DAC (Renewable + Storage)" = orig[4],
  "Enhanced Rock Weathering" = "#F781BF"
)

#### REST OF CODE ####

# Set file path
excel_file <- paste0("plot_long_traci_by_",input_use,".xlsx")  # your file name here

# Get sheet names
sheets <- excel_sheets(excel_file)

# -------------------------
# Y-axis maps for TECH and INPUT
#   - Edit the *_input maps to what you want for the "input" view
# -------------------------
y_labels_tech <- list(
  "Climate impact ratio" = "Global Warming (kg CO2e emitted / t CO2 removed)",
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
  "Climate impact ratio" = seq(0, 800, by = 200),
  "Acidification" = seq(0, 9, by = 1),
  "Global warming (Brightway)" = seq(0, 1600, by = 200),
  "Global warming (EcoInvent)" = seq(0, 1600, by = 200),
  "Global warming" = seq(0, 1600, by = 200),
  "Ecotoxicity" = seq(0, 15000, by = 1000),
  "Eutrophication" = seq(0, 4, by = 0.5),
  "Carcinogenics" = seq(0, 1e-4, by = 1e-5),
  "Non carcinogenics" = seq(0, 4e-4, by = 2.5e-5),
  "Ozone depletion" = seq(0, 3e-4, by = 2.5e-5),
  "Respiratory effects" = seq(0, 2, by = 0.25),
  "Smog" = seq(0, 50, by = 5)
)

# >>> Customize these for INPUT view (examples shown; change as needed)

y_breaks_input <- list(
  # Put whatever break sequences you prefer for inputs; examples:
  "Acidification" = seq(0, 9, by = 1),
  "Global warming (Brightway)" = seq(0, 1000, by = 100),
  "Global warming (EcoInvent)" = seq(0, 1000, by = 100),
  "Global warming" = seq(0, 1000, by = 100),
  "Ecotoxicity" = seq(0, 15000, by = 1000),
  "Eutrophication" = seq(0, 4, by = 0.5),
  "Carcinogenics" = seq(0, 1e-4, by = 1e-5),
  "Non carcinogenics" = seq(0, 4e-4, by = 2.5e-5),
  "Ozone depletion" = seq(0, 3e-4, by = 2.5e-5),
  "Respiratory effects" = seq(0, 0.2, by = 0.05),
  "Smog" = seq(0, 50, by = 5)
)

# Pick the maps based on input_use
# y_labels_map <- if (tolower(input_use) == "input") y_labels_input else y_labels_tech
y_labels_map <- y_labels_tech # This is fixed inside the loop for the input version 
y_breaks_map <- if (tolower(input_use) == "input") y_breaks_input else y_breaks_tech

# Define linetypes for all scenarios
desired_linetypes <- c(
  # "Default" = "dotdash",
  "SSP2-Base" = "solid",
  "SSP2-RCP19" = "dotted",
  "SSP2-RCP26" = "dashed"
)

# Set scnario labels for plots
scenario_labels <- c(
  # "Default" = "EcoInvent 3.9.1 Values",
  "SSP2-Base" = "SSP2-Base",
  "SSP2-RCP19" = "SSP2-RCP1.9",
  "SSP2-RCP26" = "SSP2-RCP2.6"
)

# Set line size
line_size_color = 1

# Custom theme function
line_size_margin = 0.5
text_size = 12
margin_size = 0.25
custom_theme <- theme_minimal() +
  theme(
    # panel.grid = element_blank(),         # Remove grid lines
    axis.line = element_line(size = line_size_margin, color = "black"), # Add black borders to x and y axes
    axis.ticks = element_line(color = "black"), # Color ticks black
    axis.ticks.length = unit(0.1, "cm"),  # Length of tick marks
    axis.ticks.y.left = element_line(size = line_size_margin, linetype = "solid"),  # Outside tick marks on the y-axis
    axis.ticks.x.bottom = element_line(size = line_size_margin, linetype = "solid"),  # Outside tick marks on the x-axis
    axis.ticks.x = element_line(color = "black"), # Apply black color to x-axis ticks
    axis.ticks.y = element_line(color = "black"), # Apply black color to y-axis ticks
    plot.margin = unit(c(0.55, 0.55, margin_size, margin_size), "cm"), # Extra top/right margins prevent edge clipping
    axis.title.x = element_text(size = text_size),  # Decrease x-axis label size
    axis.title.y = element_text(size = text_size),   # Decrease y-axis label size
    
    # Axis number labels (tick text)
    axis.text.x = element_text(
      size = text_size,
      margin = margin(t = 6)
    ),
    axis.text.y = element_text(size = text_size)   # increase font size of y-axis numbers
  )

# Loop through each sheet
for (sheet in sheets) {
  # The revised manuscript uses the climate-impact-ratio sheet. Retain the
  # broader label maps above so the script can still be extended to the other
  # midpoint categories later.
  if (sheet != "Climate impact ratio") next
  # Derived performance metrics (e.g., net removal and climate ratio) remain
  # in the workbook but are not TRACI impact plots.
  if (!(sheet %in% names(y_labels_map)) || !(sheet %in% names(y_breaks_map))) {
    message(paste("Skipping non-impact sheet:", sheet))
    next
  }
  
  # Read in data
  df <- read_excel(excel_file, sheet = sheet)

  # Convert the source t CO2e/t CO2e ratio to kg CO2e emitted per tonne
  # CO2e removed for the manuscript figures.
  if (sheet == "Climate impact ratio") {
    df <- df %>% mutate(Value = Value * 1000)
  }

  df <- df %>%
    filter(Technology %in% technology_order) %>%
    mutate(Technology = factor(Technology, levels = technology_order))
  
  # 1. Get the unique technology names and sort them alphabetically
  tech_list <- technology_order
  
  # 2. Convert the Technology column into a factor with these sorted levels
  # This ensures "Tech A" is always Color 1, "Tech B" is Color 2, etc.
  df$Technology <- factor(df$Technology, levels = tech_list)
  
  # 3. (Optional) Sort the actual rows of the data frame to match
  df <- df[order(df$Technology), ]
  
  if (tolower(input_use) == "input") {
    df <- df %>% 
      filter(Technology == technology_keep)
    
    y_labels_input <- list(
      "Acidification" = paste0("Acidification (kg SO2e/",functional_unit,")"),
      "Global warming (Brightway)" = paste0("Global Warming [Brightway] (kg CO2e Emitted/",functional_unit,")"),
      "Global warming (EcoInvent)" = paste0("Global Warming [EcoInvent] (kg CO2e Emitted/",functional_unit,")"),
      "Global warming" = paste0("Global Warming (kg CO2e Emitted/",functional_unit,")"),
      "Ecotoxicity" = paste0("Ecotoxicity (CTUe/",functional_unit,")"),
      "Eutrophication" = paste0("Eutrophication (kg Neq/",functional_unit,")"),
      "Carcinogenics" = paste0("Carcinogenics (CTUh/",functional_unit,")"),
      "Non carcinogenics" = paste0("Non carcinogenics (CTUh/",functional_unit,")"),
      "Ozone depletion" = paste0("Ozone depletion (kg CFC-11eq/",functional_unit,")"),
      "Respiratory effects" = paste0("Respiratory effects (kg PM2.5eq/",functional_unit,")"),
      "Smog" = paste0("Smog (kg O3eq/",functional_unit,")")
    )
    
    y_labels_map <- y_labels_input
    
  }
  
  if (filter_database) {
    df <- df %>% 
      filter(Plotting <= filter_value)
  } 
  
  # # Filter to only DAC base
  # df <- df %>% 
  #   filter(Technology == 'DAC - NG')
  
  # Skip if missing required columns
  if (!all(c("Scenario", "Year", "Technology", "Value") %in% names(df))) {
    warning(paste("Skipping sheet:", sheet, "- required columns missing."))
    next
  }
  
  # Reorder the Scenario factor levels
  df$Scenario <- factor(df$Scenario, levels = c("Default", "SSP2-Base", "SSP2-RCP26", "SSP2-RCP19"))
  
  # Separate default from other scenarios
  default_df <- df %>% filter(Scenario == "Default")
  other_df <- df %>% filter(Scenario != "Default")
  
  # Range band (top/bottom) across scenarios for each tech-year
  band_df <- other_df %>%
    group_by(Technology, Year) %>%
    summarise(
      ymin = min(Value, na.rm = TRUE),
      ymax = max(Value, na.rm = TRUE),
      .groups = "drop"
    )
  
  # # Filter to only DAC
  # other_df <- other_df %>% 
  #   filter(Technology == 'DAC - NG')
  
  plot_df <- bind_rows(default_df, other_df)
  
  # Legend title changes based on input_use
  color_title <- if (tolower(input_use) == "input") "TRACI Input" else "Technology"
  
  # Set color profile
  cols <- color_profile
  
  # Build plot
  # --- 1. THE MAIN TOP PLOT ---
  p_main <- ggplot() +
    geom_ribbon(
      data = band_df,
      aes(x = Year, ymin = ymin, ymax = ymax, fill = Technology, color = Technology),
      alpha = 0.33
    ) +
    scale_color_manual(values = cols, name = color_title, labels = technology_labels) +
    scale_fill_manual(values = cols, name = color_title, labels = technology_labels) +
    scale_x_continuous(limits = c(2020, 2050), expand = c(0, 0)) + 
    scale_y_continuous(
      breaks = y_breaks_map[[sheet]], 
      name = y_labels_map[[sheet]], 
      limits = range(y_breaks_map[[sheet]], na.rm = TRUE),
      expand = expansion(mult = c(0.00, 0.0)) # Adds 10% breathing room at top
    ) +
    labs(x = NULL) + 
    custom_theme +
    guides(
      color = guide_legend(nrow = 2, byrow = TRUE, title.position = "top"),
      fill = guide_legend(nrow = 2, byrow = TRUE, title.position = "top")
    )

  # --- 2. THE SUBPLOTS (One per Technology) ---
  tech_list <- unique(plot_df$Technology)
  subplot_list <- list()

  for (i in seq_along(tech_list)) {
    tech <- tech_list[i]
    tech_df <- plot_df %>% filter(Technology == tech)
    tech_default <- default_df %>% filter(Technology == tech)
    
    # Calculate local range for better y-axis padding
    local_min <- min(tech_df$Value, na.rm = TRUE)
    local_max <- max(tech_df$Value, na.rm = TRUE)
    
    psub <- ggplot(tech_df, aes(x = Year, y = Value, color = Technology, linetype = Scenario)) +
      geom_line(size = line_size_color) +
      # geom_hline(data = tech_default, 
      #            aes(yintercept = Value, color = Technology, linetype = Scenario), 
      #            size = line_size_color) +
      scale_linetype_manual(values = desired_linetypes, labels = scenario_labels) +
      # This ensures the color stays consistent with the main plot
      scale_color_manual(values = cols, breaks = tech_list, guide = "none") +
      scale_x_continuous(limits = c(2020, 2050), expand = c(0, 0)) +
      # Expand y-axis by 15% to ensure labels are visible
      scale_y_continuous(n.breaks = 4, expand = expansion(mult = c(0.1, 0.15))) +
      labs(title = technology_labels[[as.character(tech)]], x = "Year", y = NULL) +
      custom_theme +
      guides(linetype = guide_legend(nrow = 1, byrow = TRUE)) +
      theme(legend.position = "bottom")
    
    subplot_list[[i]] <- psub
  }

  # --- 3. COMBINE AND FORMAT LEGEND ---
  # Wrap subplots into a 3-row, 2-column grid
  sub_grid <- wrap_plots(subplot_list, ncol = 2) + 
              plot_annotation(tag_levels = 'a', tag_prefix = '(', tag_suffix = ')')

  final_plot <- p_main / sub_grid +
    plot_layout(heights = c(1.2, 3), guides = "collect") &
    theme(
      legend.position = "bottom",
      legend.box = "vertical",
      plot.tag = element_text(face = "bold")
    ) &
    guides(
      fill = guide_legend(nrow = 2, byrow = TRUE, title.position = "top"),
      linetype = guide_legend(nrow = 1, byrow = TRUE, title.position = "top")
    )
  
  output_dir <- file.path(
    dirname(getwd()), "Publication", "Figures"
  )
  dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
  output_base <- file.path(output_dir, "Figure 2 - prospective climate impact ratio")

  ggsave(
    paste0(output_base, ".png"), plot = final_plot,
    height = 15.3, width = 11, units = "in", dpi = 450, bg = "white"
  )
  ggsave(
    paste0(output_base, ".pdf"), plot = final_plot,
    height = 15.3, width = 11, units = "in", device = cairo_pdf
  )

}
