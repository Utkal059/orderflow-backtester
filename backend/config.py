"""
Centralized configuration. All tunable parameters live here.
Override via environment variables or .env file.
"""

import os
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data" / "sample_data"

# ── Server ───────────────────────────────────────────────────────────────────
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

# ── Engine defaults ──────────────────────────────────────────────────────────
DEFAULT_CAPITAL = 100_000.0
DEFAULT_LEVERAGE = 1.0
DEFAULT_FEES_BPS = 2.0
BARS_PER_DAY = 78            # 5-min bars in 6.5h session
ANNUALIZATION = 252           # trading days per year

# ── Execution model ─────────────────────────────────────────────────────────
LATENCY_BARS = 1              # 1-bar delay for signal execution
PARTIAL_FILL_PROB = 0.85      # probability of full fill per bar
MAX_POSITION_PCT = 0.25       # max 25% of equity per position

# ── ML defaults ──────────────────────────────────────────────────────────────
ML_TRAIN_RATIO = 0.70
ML_VAL_RATIO = 0.10
ML_TEST_RATIO = 0.20
WALK_FORWARD_WINDOWS = 5
SHAP_SAMPLE_SIZE = 200
PREDICTION_HORIZON = 5

# ── Data ─────────────────────────────────────────────────────────────────────
SYNTHETIC_SEED = None         # None = use symbol hash
SUPPORTED_SYMBOLS = ["ES", "NQ", "CL", "GC", "ZN", "ZB"]
CSV_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

