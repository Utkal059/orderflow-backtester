"""
Performance metrics computation.
All metrics derived from actual PnL — no random/mock values.
"""

import numpy as np
import pandas as pd
from ..config import BARS_PER_DAY, ANNUALIZATION


def compute_metrics(
    equity_curve: np.ndarray,
    returns: np.ndarray,
    trades: list[dict],
    initial_capital: float,
    bars_per_day: int = BARS_PER_DAY,
) -> dict:
    """Compute full suite of performance metrics."""

    # Daily returns from bar returns
    n_days = max(1, len(returns) // bars_per_day)
    daily_returns = []
    for i in range(n_days):
        s = i * bars_per_day
        e = min((i + 1) * bars_per_day, len(returns))
        daily_returns.append(np.prod(1 + returns[s:e]) - 1)
    daily_returns = np.array(daily_returns)

    total_return = (equity_curve[-1] / equity_curve[0]) - 1
    ann_return = (1 + total_return) ** (ANNUALIZATION / max(n_days, 1)) - 1
    ann_vol = np.std(daily_returns) * np.sqrt(ANNUALIZATION) if len(daily_returns) > 1 else 0

    # Ratios
    sharpe = ann_return / ann_vol if ann_vol > 1e-10 else 0.0

    downside = daily_returns[daily_returns < 0]
    down_vol = np.std(downside) * np.sqrt(ANNUALIZATION) if len(downside) > 1 else ann_vol
    sortino = ann_return / down_vol if down_vol > 1e-10 else 0.0

    peak = np.maximum.accumulate(equity_curve)
    drawdowns = (equity_curve - peak) / peak
    max_dd = abs(np.min(drawdowns))
    calmar = ann_return / max_dd if max_dd > 1e-10 else 0.0

    # Risk
    if len(daily_returns) > 5:
        var_95 = -np.percentile(daily_returns, 5)
        tail = daily_returns[daily_returns <= -var_95]
        cvar_95 = -np.mean(tail) if len(tail) > 0 else var_95
    else:
        var_95 = cvar_95 = 0.0

    skewness = float(pd.Series(daily_returns).skew()) if len(daily_returns) > 2 else 0.0
    kurtosis = float(pd.Series(daily_returns).kurtosis()) if len(daily_returns) > 3 else 0.0

    # Drawdown duration (bars in drawdown)
    in_dd = drawdowns < -0.001
    dd_durations = []
    current_dd = 0
    for v in in_dd:
        if v:
            current_dd += 1
        else:
            if current_dd > 0:
                dd_durations.append(current_dd)
            current_dd = 0
    max_dd_duration = max(dd_durations) if dd_durations else 0

    # Trade metrics
    n_trades = len(trades)
    if n_trades > 0:
        pnls = np.array([t["pnl"] for t in trades])
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]
        win_rate = len(wins) / n_trades
        avg_win = float(np.mean(wins)) if len(wins) > 0 else 0.0
        avg_loss = float(np.mean(losses)) if len(losses) > 0 else 0.0
        profit_factor = abs(np.sum(wins) / np.sum(losses)) if np.sum(losses) != 0 else float("inf")
        hold_bars = [t.get("hold_bars", 0) for t in trades]
        avg_hold = np.mean(hold_bars) if hold_bars else 0

        # Consecutive wins/losses
        streak = 0
        max_win_streak = 0
        max_loss_streak = 0
        for p in pnls:
            if p > 0:
                streak = max(1, streak + 1) if streak > 0 else 1
                max_win_streak = max(max_win_streak, streak)
            else:
                streak = min(-1, streak - 1) if streak < 0 else -1
                max_loss_streak = max(max_loss_streak, abs(streak))

        total_fees = sum(t.get("fees_paid", 0) for t in trades)
        total_slippage = sum(t.get("slippage_paid", 0) for t in trades)
    else:
        win_rate = avg_win = avg_loss = avg_hold = 0.0
        profit_factor = 0.0
        max_win_streak = max_loss_streak = 0
        total_fees = total_slippage = 0.0

    return {
        "total_return": round(float(total_return), 6),
        "annualized_return": round(float(ann_return), 6),
        "final_equity": round(float(equity_curve[-1]), 2),
        "initial_capital": round(float(initial_capital), 2),
        "sharpe_ratio": round(float(sharpe), 4),
        "sortino_ratio": round(float(sortino), 4),
        "calmar_ratio": round(float(calmar), 4),
        "max_drawdown": round(float(max_dd), 6),
        "max_drawdown_duration_bars": max_dd_duration,
        "annualized_vol": round(float(ann_vol), 6),
        "var_95": round(float(var_95), 6),
        "cvar_95": round(float(cvar_95), 6),
        "skewness": round(float(skewness), 4),
        "kurtosis": round(float(kurtosis), 4),
        "total_trades": n_trades,
        "win_rate": round(float(win_rate), 4),
        "avg_win": round(float(avg_win), 2),
        "avg_loss": round(float(avg_loss), 2),
        "profit_factor": round(float(min(profit_factor, 999)), 4),
        "avg_hold_bars": round(float(avg_hold), 1),
        "max_win_streak": max_win_streak,
        "max_loss_streak": max_loss_streak,
        "total_fees": round(float(total_fees), 2),
        "total_slippage": round(float(total_slippage), 2),
        "n_trading_days": n_days,
    }

