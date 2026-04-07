"""
Abstract data interface.
All data sources (synthetic, CSV, live API) implement this contract.
The backtesting engine only depends on this interface, never on a specific source.
"""

from abc import ABC, abstractmethod
import pandas as pd


# Required columns that every data source must provide
REQUIRED_COLUMNS = [
    "open", "high", "low", "close", "volume",
]

# Order flow columns (optional but expected for order flow strategies)
ORDER_FLOW_COLUMNS = [
    "order_flow_imbalance", "bid_ask_spread", "queue_depth_ratio",
    "trade_intensity", "volume_delta",
]

# All feature columns the ML pipeline expects
ALL_FEATURE_COLUMNS = [
    "order_flow_imbalance", "bid_ask_spread", "queue_depth_ratio",
    "trade_intensity", "price_momentum_5", "volume_delta",
    "mid_price_velocity", "cancel_rate", "aggressor_ratio",
    "realized_vol_1m", "depth_imbalance_l2", "tick_direction",
]


class DataSource(ABC):
    """Abstract base class for all data sources."""

    @abstractmethod
    def load(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        **kwargs,
    ) -> pd.DataFrame:
        """
        Load bar data for a symbol and date range.

        Returns DataFrame with:
        - DatetimeIndex named 'timestamp'
        - At minimum: open, high, low, close, volume
        - Optionally: order flow features
        """
        ...

    @abstractmethod
    def available_symbols(self) -> list[str]:
        """Return list of symbols this source can provide."""
        ...

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable name for this data source."""
        ...


def enrich_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Derive order flow and technical features from basic OHLCV data.
    Used when the data source only provides OHLCV (e.g. CSV from Yahoo Finance).
    All features are point-in-time — no future leakage.
    """
    import numpy as np

    if "order_flow_imbalance" not in df.columns:
        # Estimate from price action: uptick volume vs downtick volume
        returns = df["close"].pct_change().fillna(0)
        df["order_flow_imbalance"] = np.tanh(returns * 500)

    if "bid_ask_spread" not in df.columns:
        # Estimate from high-low range relative to close
        df["bid_ask_spread"] = (df["high"] - df["low"]) / df["close"].clip(lower=1e-8)

    if "queue_depth_ratio" not in df.columns:
        imb = df.get("order_flow_imbalance", pd.Series(0, index=df.index))
        df["queue_depth_ratio"] = 1.0 + 0.4 * imb

    if "trade_intensity" not in df.columns:
        vol_ma = df["volume"].rolling(20).mean().replace(0, 1)
        df["trade_intensity"] = df["volume"] / vol_ma

    if "price_momentum_5" not in df.columns:
        df["price_momentum_5"] = df["close"].pct_change(5).fillna(0)

    if "volume_delta" not in df.columns:
        returns = df["close"].pct_change().fillna(0)
        buy_frac = 0.5 + 0.3 * np.tanh(returns * 500)
        df["volume_delta"] = df["volume"] * (2 * buy_frac - 1)

    if "mid_price_velocity" not in df.columns:
        mid = (df["high"] + df["low"]) / 2
        df["mid_price_velocity"] = mid.diff(3).fillna(0)

    if "cancel_rate" not in df.columns:
        vol_ratio = df["bid_ask_spread"] / df["bid_ask_spread"].rolling(20).mean().clip(lower=1e-8)
        df["cancel_rate"] = np.clip(0.3 + 0.2 * vol_ratio, 0.05, 0.95)

    if "aggressor_ratio" not in df.columns:
        imb = df.get("order_flow_imbalance", pd.Series(0, index=df.index))
        df["aggressor_ratio"] = np.clip(0.4 + 0.2 * np.abs(imb), 0.1, 0.9)

    if "realized_vol_1m" not in df.columns:
        returns = df["close"].pct_change().fillna(0)
        df["realized_vol_1m"] = returns.rolling(12).std().fillna(0.0002) * np.sqrt(252 * 78)

    if "depth_imbalance_l2" not in df.columns:
        imb = df.get("order_flow_imbalance", pd.Series(0, index=df.index))
        df["depth_imbalance_l2"] = np.clip(0.5 * imb, -1, 1)

    if "tick_direction" not in df.columns:
        df["tick_direction"] = np.sign(df["close"].diff().fillna(0))

    return df


def validate_dataframe(df: pd.DataFrame, source: str = "unknown") -> pd.DataFrame:
    """Validate and clean a loaded DataFrame."""
    # Check required columns
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Data from {source} missing columns: {missing}")

    # Ensure datetime index
    if not isinstance(df.index, pd.DatetimeIndex):
        if "timestamp" in df.columns:
            df = df.set_index("timestamp")
            df.index = pd.to_datetime(df.index)
        elif "date" in df.columns:
            df = df.set_index("date")
            df.index = pd.to_datetime(df.index)
        else:
            raise ValueError(f"Data from {source}: no timestamp/date column or DatetimeIndex")

    df.index.name = "timestamp"

    # Sort by time
    df = df.sort_index()

    # Drop rows with NaN in OHLCV
    df = df.dropna(subset=REQUIRED_COLUMNS)

    if len(df) < 50:
        raise ValueError(f"Data from {source}: only {len(df)} rows after cleaning (need ≥50)")

    return df

