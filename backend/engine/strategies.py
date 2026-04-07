"""
Trading strategy implementations.
Each strategy: DataFrame → signal Series (+1 long, -1 short, 0 flat).
All signals are strictly point-in-time.
"""

import numpy as np
import pandas as pd
from abc import ABC, abstractmethod


class BaseStrategy(ABC):
    name: str = "base"
    description: str = ""

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        ...


class OrderFlowImbalance(BaseStrategy):
    """Trade direction of order flow imbalance using z-score."""
    name = "order_flow_imbalance"
    description = "Z-score of rolling imbalance with mean-reversion exit"

    def __init__(self, lookback: int = 20, entry_z: float = 1.5, exit_z: float = 0.3):
        self.lookback = lookback
        self.entry_z = entry_z
        self.exit_z = exit_z

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        imb = df["order_flow_imbalance"]
        mu = imb.rolling(self.lookback).mean()
        sigma = imb.rolling(self.lookback).std().replace(0, 1e-8)
        z = (imb - mu) / sigma

        signals = pd.Series(0, index=df.index, dtype=int)
        pos = 0
        for i in range(self.lookback, len(df)):
            if pos == 0:
                if z.iloc[i] > self.entry_z:
                    pos = 1
                elif z.iloc[i] < -self.entry_z:
                    pos = -1
            elif pos == 1 and z.iloc[i] < self.exit_z:
                pos = 0
            elif pos == -1 and z.iloc[i] > -self.exit_z:
                pos = 0
            signals.iloc[i] = pos
        return signals


class QueueExhaustion(BaseStrategy):
    """Detect book-side depletion for directional breakout trades."""
    name = "queue_exhaustion"
    description = "Book-side depletion detection with flow confirmation"

    def __init__(self, depth_thresh: float = 0.6, intensity_thresh: float = 1.5):
        self.depth_thresh = depth_thresh
        self.intensity_thresh = intensity_thresh

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        qdr = df["queue_depth_ratio"]
        ti = df["trade_intensity"]
        imb = df["order_flow_imbalance"]

        signals = pd.Series(0, index=df.index, dtype=int)
        pos = 0
        hold = 0
        max_hold = 12

        for i in range(1, len(df)):
            if pos != 0:
                hold += 1
                if hold >= max_hold or (pos == 1 and imb.iloc[i] < -0.2) or \
                   (pos == -1 and imb.iloc[i] > 0.2):
                    pos = 0
                    hold = 0
            else:
                if qdr.iloc[i] < self.depth_thresh and ti.iloc[i] > self.intensity_thresh \
                   and imb.iloc[i] > 0.1:
                    pos = 1
                    hold = 0
                elif qdr.iloc[i] > (1 / self.depth_thresh) and ti.iloc[i] > self.intensity_thresh \
                     and imb.iloc[i] < -0.1:
                    pos = -1
                    hold = 0
            signals.iloc[i] = pos
        return signals


class MomentumBurst(BaseStrategy):
    """Short-term momentum with volume spike confirmation."""
    name = "momentum_burst"
    description = "Momentum breakout with volume confirmation and trailing exit"

    def __init__(self, mom_lookback: int = 10, vol_mult: float = 1.8):
        self.mom_lookback = mom_lookback
        self.vol_mult = vol_mult

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        mom = df["price_momentum_5"]
        vol = df["volume"]
        vol_ma = vol.rolling(20).mean()
        rv = df["realized_vol_1m"]

        signals = pd.Series(0, index=df.index, dtype=int)
        pos = 0
        trailing = 0.0

        for i in range(20, len(df)):
            price = df["close"].iloc[i]
            if pos == 0:
                spike = vol.iloc[i] > vol_ma.iloc[i] * self.vol_mult
                if mom.iloc[i] > 0.002 and spike:
                    pos = 1
                    trailing = price * (1 - 2 * rv.iloc[i])
                elif mom.iloc[i] < -0.002 and spike:
                    pos = -1
                    trailing = price * (1 + 2 * rv.iloc[i])
            elif pos == 1:
                trailing = max(trailing, price * (1 - 1.5 * rv.iloc[i]))
                if price < trailing or mom.iloc[i] < -0.001:
                    pos = 0
            elif pos == -1:
                trailing = min(trailing, price * (1 + 1.5 * rv.iloc[i]))
                if price > trailing or mom.iloc[i] > 0.001:
                    pos = 0
            signals.iloc[i] = pos
        return signals


class MeanReversion(BaseStrategy):
    """Fade extreme moves when spread is tight."""
    name = "mean_reversion"
    description = "Fades extreme moves with spread + flow confirmation"

    def __init__(self, lookback: int = 30, entry_std: float = 2.0):
        self.lookback = lookback
        self.entry_std = entry_std

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        close = df["close"]
        ma = close.rolling(self.lookback).mean()
        std = close.rolling(self.lookback).std().replace(0, 1e-8)
        z = (close - ma) / std
        spread = df["bid_ask_spread"]
        spread_ma = spread.rolling(self.lookback).mean()

        signals = pd.Series(0, index=df.index, dtype=int)
        pos = 0
        for i in range(self.lookback, len(df)):
            tight = spread.iloc[i] < spread_ma.iloc[i] * 1.2
            if pos == 0:
                if z.iloc[i] > self.entry_std and tight:
                    pos = -1
                elif z.iloc[i] < -self.entry_std and tight:
                    pos = 1
            elif pos == 1 and z.iloc[i] > -0.5:
                pos = 0
            elif pos == -1 and z.iloc[i] < 0.5:
                pos = 0
            signals.iloc[i] = pos
        return signals


class CompositeAlpha(BaseStrategy):
    """
    Ensemble strategy: combines signals from multiple sub-strategies.
    Uses majority voting with confidence weighting.
    """
    name = "composite_alpha"
    description = "Ensemble: weighted vote of OFI + Queue + Momentum + MeanRev"

    def __init__(self, weights: dict | None = None):
        self.sub_strategies = [
            OrderFlowImbalance(),
            QueueExhaustion(),
            MomentumBurst(),
            MeanReversion(),
        ]
        self.weights = weights or {
            "order_flow_imbalance": 0.35,
            "queue_exhaustion": 0.25,
            "momentum_burst": 0.25,
            "mean_reversion": 0.15,
        }

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        combined = pd.Series(0.0, index=df.index)
        for strat in self.sub_strategies:
            w = self.weights.get(strat.name, 0.25)
            combined += strat.generate_signals(df).astype(float) * w

        signals = pd.Series(0, index=df.index, dtype=int)
        signals[combined > 0.4] = 1
        signals[combined < -0.4] = -1
        return signals


# ── Registry ─────────────────────────────────────────────────────────────────
STRATEGIES = {
    "order_flow_imbalance": OrderFlowImbalance,
    "queue_exhaustion": QueueExhaustion,
    "momentum_burst": MomentumBurst,
    "mean_reversion": MeanReversion,
    "composite_alpha": CompositeAlpha,
}

STRATEGY_NAMES = list(STRATEGIES.keys())

