"""
CSV data loader.
Supports multiple CSV formats:
  - Yahoo Finance downloads
  - Custom OHLCV exports
  - Any CSV with date + OHLC + volume columns

Auto-detects column names and date formats.
Missing order flow features are derived from OHLCV via enrich_features().
"""

import pandas as pd
import logging
from pathlib import Path
from .base import DataSource, validate_dataframe, enrich_features
from ..config import DATA_DIR

logger = logging.getLogger(__name__)

# Common column name mappings
COLUMN_ALIASES = {
    "date": "timestamp", "datetime": "timestamp", "time": "timestamp",
    "Date": "timestamp", "Datetime": "timestamp", "Time": "timestamp",
    "Open": "open", "High": "high", "Low": "low", "Close": "close",
    "Volume": "volume", "Adj Close": "adj_close", "Adj_Close": "adj_close",
    "OPEN": "open", "HIGH": "high", "LOW": "low", "CLOSE": "close",
    "VOLUME": "volume",
}


class CSVDataSource(DataSource):
    """Load market data from CSV files."""

    source_name = "csv"

    def __init__(self, data_dir: str | Path | None = None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def available_symbols(self) -> list[str]:
        """List symbols by scanning CSV filenames in data_dir."""
        symbols = []
        for f in self.data_dir.glob("*.csv"):
            # e.g. ES_5min.csv → ES, AAPL.csv → AAPL
            name = f.stem.split("_")[0].upper()
            if name not in symbols:
                symbols.append(name)
        return sorted(symbols)

    def _find_file(self, symbol: str) -> Path | None:
        """Find CSV file for a symbol (case-insensitive)."""
        for f in self.data_dir.glob("*.csv"):
            if f.stem.split("_")[0].upper() == symbol.upper():
                return f
        return None

    def load(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        filepath: str | None = None,
        **kwargs,
    ) -> pd.DataFrame:
        # Resolve file path
        if filepath:
            path = Path(filepath)
        else:
            path = self._find_file(symbol)

        if path is None or not path.exists():
            raise FileNotFoundError(
                f"No CSV file found for '{symbol}' in {self.data_dir}. "
                f"Place a file like '{symbol.upper()}.csv' or '{symbol.upper()}_5min.csv' there."
            )

        logger.info(f"Loading CSV: {path}")

        # Read CSV with auto-detection
        df = pd.read_csv(path)

        # Normalize column names
        df = df.rename(columns=COLUMN_ALIASES)

        # Lowercase remaining columns
        df.columns = [c.lower().strip() for c in df.columns]

        # Set up timestamp index
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], infer_datetime_format=True)
            df = df.set_index("timestamp")
        elif df.index.dtype == "object":
            try:
                df.index = pd.to_datetime(df.index, infer_datetime_format=True)
                df.index.name = "timestamp"
            except Exception:
                raise ValueError(f"Cannot parse dates in {path}")

        # Use adjusted close if available
        if "adj_close" in df.columns and "close" in df.columns:
            # Compute adjustment ratio and apply to OHLC
            ratio = df["adj_close"] / df["close"]
            for col in ["open", "high", "low"]:
                if col in df.columns:
                    df[col] = df[col] * ratio
            df["close"] = df["adj_close"]
            df = df.drop(columns=["adj_close"])

        # Filter date range
        start = pd.Timestamp(start_date)
        end = pd.Timestamp(end_date)
        df = df[(df.index >= start) & (df.index <= end)]

        # Validate
        df = validate_dataframe(df, f"csv:{path.name}")

        # Enrich with derived features if order flow columns are missing
        df = enrich_features(df)

        logger.info(f"Loaded {len(df)} bars from {path.name} [{df.index[0]} → {df.index[-1]}]")
        return df


def generate_sample_csv(symbol: str = "ES", days: int = 120) -> Path:
    """
    Generate a sample CSV file for testing/demo.
    Creates realistic-looking daily OHLCV data (like a Yahoo Finance download).
    """
    import numpy as np

    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2023-01-02", periods=days)
    price = {"ES": 4500, "NQ": 15500, "CL": 75, "GC": 2000}.get(symbol, 100)

    closes = [price]
    for _ in range(1, days):
        ret = rng.normal(0.0003, 0.012)
        closes.append(closes[-1] * (1 + ret))

    closes = np.array(closes)
    opens = closes * (1 + rng.normal(0, 0.002, days))
    highs = np.maximum(opens, closes) * (1 + rng.uniform(0.001, 0.008, days))
    lows = np.minimum(opens, closes) * (1 - rng.uniform(0.001, 0.008, days))
    volume = rng.integers(50000, 500000, days)

    df = pd.DataFrame({
        "Date": dates.strftime("%Y-%m-%d"),
        "Open": opens.round(2),
        "High": highs.round(2),
        "Low": lows.round(2),
        "Close": closes.round(2),
        "Volume": volume,
    })

    filepath = DATA_DIR / f"{symbol.upper()}.csv"
    filepath.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(filepath, index=False)
    logger.info(f"Generated sample CSV: {filepath}")
    return filepath

