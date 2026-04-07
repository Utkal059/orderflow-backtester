"""
Feature engineering for ML models.
All features are strictly point-in-time (no future data).
"""

import numpy as np
import pandas as pd

RAW_FEATURES = [
    "order_flow_imbalance", "bid_ask_spread", "queue_depth_ratio",
    "trade_intensity", "price_momentum_5", "volume_delta",
    "mid_price_velocity", "cancel_rate", "aggressor_ratio",
    "realized_vol_1m", "depth_imbalance_l2", "tick_direction",
]

DERIVED_FEATURES = [
    "imb_ma_5", "imb_ma_20", "imb_std_10",
    "volume_ma_ratio", "spread_z", "intensity_z",
    "mom_acceleration", "flow_pressure",
]


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build ML features from bar data. All lagged — no lookahead."""
    available = [c for c in RAW_FEATURES if c in df.columns]
    feat = df[available].copy()

    if "order_flow_imbalance" in feat.columns:
        feat["imb_ma_5"] = feat["order_flow_imbalance"].rolling(5).mean()
        feat["imb_ma_20"] = feat["order_flow_imbalance"].rolling(20).mean()
        feat["imb_std_10"] = feat["order_flow_imbalance"].rolling(10).std()

    if "volume" in df.columns:
        vol_ma = df["volume"].rolling(20).mean().replace(0, 1)
        feat["volume_ma_ratio"] = df["volume"] / vol_ma

    for col, zcol in [("bid_ask_spread", "spread_z"), ("trade_intensity", "intensity_z")]:
        if col in feat.columns:
            ma = feat[col].rolling(20).mean()
            std = feat[col].rolling(20).std().replace(0, 1e-8)
            feat[zcol] = (feat[col] - ma) / std

    if "price_momentum_5" in feat.columns:
        feat["mom_acceleration"] = feat["price_momentum_5"].diff(5)

    if "order_flow_imbalance" in feat.columns and "trade_intensity" in feat.columns:
        feat["flow_pressure"] = feat["order_flow_imbalance"] * feat["trade_intensity"]

    return feat.dropna()


def build_labels(df: pd.DataFrame, horizon: int = 5, threshold: float = 0.0005) -> pd.Series:
    """
    Label based on FUTURE return (training only).
    +1 if return > threshold, -1 if < -threshold, 0 otherwise.
    """
    future_ret = df["close"].pct_change(horizon).shift(-horizon)
    labels = pd.Series(0, index=df.index)
    labels[future_ret > threshold] = 1
    labels[future_ret < -threshold] = -1
    return labels

