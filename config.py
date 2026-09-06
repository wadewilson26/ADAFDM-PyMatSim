import json
import os

# 1. Locate and load the unified JSON file
config_path = os.path.join(os.path.dirname(__file__), 'config.json')
with open(config_path, 'r') as file:
    params = json.load(file)

# 2. Extract System Parameters
N = params['N']
CP_LEN = params['CP_LEN']
MODULATION_ORDER = params['MODULATION_ORDER']
CARRIER_FREQ = params['CARRIER_FREQ']
SAMPLE_RATE = params['SAMPLE_RATE']

# 3. Calculate Derived Parameters
TS = 1.0 / SAMPLE_RATE # Sampling period