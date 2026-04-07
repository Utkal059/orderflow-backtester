"""
Execution models for realistic trade simulation.
Handles slippage, latency, and partial fills.
"""

import numpy as np
from dataclasses import dataclass, field
from ..config import LATENCY_BARS, PARTIAL_FILL_PROB


@dataclass
class ExecutionConfig:
    """Execution model parameters."""
    fees_bps: float = 2.0
    latency_bars: int = LATENCY_BARS
    partial_fill_prob: float = PARTIAL_FILL_PROB
    slippage_mode: str = "dynamic"  # "fixed", "dynamic", "none"
    fixed_slippage_ticks: float = 1.0


@dataclass
class Fill:
    """Result of an execution attempt."""
    price: float
    size: float         # actual filled size (may be < requested)
    fees: float
    slippage: float     # total slippage in price terms
    filled: bool        # True if fully filled
    bar_index: int


def compute_slippage(
    price: float,
    direction: int,   # +1 buy, -1 sell
    spread: float,
    volatility: float,
    size_ratio: float = 1.0,  # order_size / avg_volume
    mode: str = "dynamic",
) -> float:
    """
    Compute execution slippage.

    Dynamic model:
      slippage = half_spread + volatility_impact + size_impact
      - half_spread: always pay the spread
      - volatility_impact: proportional to instantaneous vol
      - size_impact: larger orders move price more (square root model)
    """
    if mode == "none":
        return 0.0

    if mode == "fixed":
        return direction * spread / 2

    # Dynamic slippage
    half_spread = spread / 2
    vol_impact = volatility * price * 0.1
    size_impact = price * 0.0001 * np.sqrt(max(size_ratio, 0.01))

    total = half_spread + vol_impact + size_impact
    return direction * total


def simulate_fill(
    price: float,
    requested_size: float,
    direction: int,
    spread: float,
    volatility: float,
    avg_volume: float,
    config: ExecutionConfig,
    bar_index: int,
    rng: np.random.Generator | None = None,
) -> Fill:
    """
    Simulate order execution with slippage and partial fill probability.
    """
    rng = rng or np.random.default_rng()
    fee_rate = config.fees_bps / 10000.0

    # Size impact ratio
    size_ratio = requested_size * price / max(avg_volume * price, 1)

    # Compute slippage
    slip = compute_slippage(
        price, direction, spread, volatility,
        size_ratio, config.slippage_mode,
    )
    exec_price = price + slip

    # Partial fill simulation
    if rng.random() < config.partial_fill_prob:
        filled_size = requested_size
    else:
        filled_size = requested_size * rng.uniform(0.5, 0.95)

    fees = filled_size * exec_price * fee_rate

    return Fill(
        price=exec_price,
        size=filled_size,
        fees=fees,
        slippage=abs(slip),
        filled=(filled_size >= requested_size * 0.999),
        bar_index=bar_index,
    )


@dataclass
class Trade:
    """Complete trade lifecycle."""
    entry_bar: int
    entry_time: str
    entry_price: float
    direction: int
    size: float
    exit_bar: int | None = None
    exit_time: str | None = None
    exit_price: float | None = None
    pnl: float = 0.0
    pnl_pct: float = 0.0
    hold_bars: int = 0
    fees_paid: float = 0.0
    slippage_paid: float = 0.0
    symbol: str = ""

    def to_dict(self) -> dict:
        return {
            "entry_bar": self.entry_bar,
            "entry_time": self.entry_time,
            "entry_price": round(self.entry_price, 4),
            "direction": "LONG" if self.direction == 1 else "SHORT",
            "size": round(self.size, 4),
            "exit_bar": self.exit_bar,
            "exit_time": self.exit_time,
            "exit_price": round(self.exit_price, 4) if self.exit_price else None,
            "pnl": round(self.pnl, 2),
            "pnl_pct": round(self.pnl_pct, 6),
            "hold_bars": self.hold_bars,
            "fees_paid": round(self.fees_paid, 4),
            "slippage_paid": round(self.slippage_paid, 4),
            "symbol": self.symbol,
        }

