#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02_create_climate_method.py

Create the custom climate method 'TRACI v2.1 (no CO2 non-fossil)' used for
every global-warming result in the study (decision 10).

WHY
    TRACI 2.1 GWP100 (Bare 2011) as shipped with Brightway characterizes
    'carbon dioxide, non-fossil' at 1 kg CO2e/kg. Biomass burial and land-use
    flows would then count biogenic CO2 as if it were fossil. This method
    copies TRACI GWP100 and drops every 'carbon dioxide, non-fossil' flow;
    all other characterization factors are unchanged.

PIPELINE POSITION
    After 01_import_ecoinvent.py. Before 03 and 04a (which use the method).

INPUT
    Brightway project 'PLCA_Project' with the standard TRACI v2.1 methods.
OUTPUT
    Method ('TRACI v2.1 (no CO2 non-fossil)', 'climate change',
            'global warming potential (GWP100)') in the same project.

REFERENCE
    Bare, J. (2011). TRACI 2.0: the tool for the reduction and assessment of
        chemical and other environmental impacts 2.0. Clean Technologies and
        Environmental Policy 13, 687-696. https://doi.org/10.1007/s10098-010-0338-9

Written 2025-06-17 (Braden Limb); header rewritten 2026-11-16.
"""
#%% Imports ---------------------------------------------------------------------
from brightway2 import *

#%% 1. Load the original TRACI method
projects.set_current("PLCA_Project")
original_method = ('TRACI v2.1', 'climate change', 'global warming potential (GWP100)')
cf_list = Method(original_method).load()

#%% 2. Filter out any carbon dioxide, non-fossil flows
from bw2data import get_activity

filtered_cfs = []
for flow, cf in cf_list:
    flow_data = get_activity(flow)
    if "carbon dioxide, non-fossil" not in flow_data['name'].lower():
        filtered_cfs.append((flow, cf))

#%% 3. Create a new method with a custom name
custom_method = ('TRACI v2.1 (no CO2 non-fossil)', 'climate change', 'global warming potential (GWP100)')
# Add unit and description
method_obj = Method(custom_method)
if custom_method in methods:
    method_obj.deregister()
method_obj.metadata.update({
    "unit": "kg CO2-eq",
    "description": "TRACI v2.1 climate change impact excluding carbon dioxide, non-fossil"
})
method_obj.register()

# Write filtered characterization factors
Method(custom_method).write(filtered_cfs)

print(f"Custom method {custom_method} written with {len(filtered_cfs)} flows.")

