
import os
from dotenv import load_dotenv

load_dotenv()

# Building configuration
MIN_FLOOR = 0
MAX_FLOOR = 5

# Elevator timing (seconds)
TRAVEL_TIME_PER_FLOOR = 3
DOOR_TIME = 5

# Scheduling configuration
MAX_WAIT_TIME = 60

# LLM configuration (defaults to gpt-5.4-mini, overridable via OPENAI_MODEL env var)
MODEL_NAME = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
API_TIMEOUT = 20

# Multi-objective optimization weights
DEFAULT_WEIGHTS = {
    "waiting_time": 0.45,
    "travel_distance": 0.30,
    "direction_changes": 0.10,
    "fairness": 0.15
}


WEIGHT_PROFILES = {

    "NORMAL": DEFAULT_WEIGHTS.copy(),

    "PEAK_TRAFFIC": {
        "waiting_time": 0.60,
        "travel_distance": 0.20,
        "direction_changes": 0.05,
        "fairness": 0.15
    },

    "LONG_WAITING": {
        "waiting_time": 0.35,
        "travel_distance": 0.15,
        "direction_changes": 0.05,
        "fairness": 0.45
    },

    "LOW_TRAFFIC": {
        "waiting_time": 0.30,
        "travel_distance": 0.50,
        "direction_changes": 0.10,
        "fairness": 0.10
    }
}

BEAM_WIDTH = 12
MAX_SEARCH_DEPTH = 30
