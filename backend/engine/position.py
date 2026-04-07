"""
Position sizing models.
Determines how much capital to allocate per trade.
"""

import numpy as np
from ..config import MAX_POSITION_PCT


def fixed_fraction(equity: float, leverage: float = 1.0, fraction: float = 1.0) -> float:
    """
    Fixed fraction of equity.
    fraction=1.0 means use full equity * leverage.
    """
    return equity * leverage * min(fraction, 1.0)


def volatility_targeted(
    equity: float,
    current_vol: float,
    target_vol: float = 0.15,
    leverage: float = 1.0,
) -> float:
    """
    Size position to target a specific annualized volatility.
    Larger position when vol is low, smaller when high.
    """
    if current_vol < 1e-8:
        return equity * leverage * 0.5

    vol_scalar = target_vol / (current_vol * np.sqrt(252))
    vol_scalar = np.clip(vol_scalar, 0.1, 3.0)
    return equity * leverage * vol_scalar


def kelly_criterion(
    equity: float,
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    leverage: float = 1.0,
    kelly_fraction: float = 0.25,  # Use quarter-Kelly for safety
) -> float:
    """
    Kelly criterion position sizing.
    f* = (p * b - q) / b
    where p = win_rate, q = 1 - p, b = avg_win / abs(avg_loss)
    """
    if avg_loss == 0 or avg_win == 0:
        return equity * leverage * 0.1

    p = win_rate
    q = 1 - p
    b = avg_win / abs(avg_loss)

    f_star = (p * b - q) / b
    f_star = np.clip(f_star * kelly_fraction, 0.01, MAX_POSITION_PCT)

    return equity * leverage * f_star


def compute_position_size(
    equity: float,
    price: float,
    method: str = "fixed",
    leverage: float = 1.0,
    **kwargs,
) -> float:
    """
    Compute position size in units of the instrument.
    Returns number of units (e.g. contracts, shares).
    """
    if method == "volatility_target":
        capital = volatility_targeted(equity, kwargs.get("volatility", 0.02), leverage=leverage)
    elif method == "kelly":
        capital = kelly_criterion(
            equity, kwargs.get("win_rate", 0.5),
            kwargs.get("avg_win", 1), kwargs.get("avg_loss", -1),
            leverage=leverage,
        )
    else:
        capital = fixed_fraction(equity, leverage)

    # Cap at max position percentage
    capital = min(capital, equity * MAX_POSITION_PCT * leverage)

    return capital / price if price > 0 else 0

