"""
Event-driven backtesting engine.
Processes bars sequentially with realistic execution simulation.
"""

import numpy as np
import pandas as pd
import logging

from .strategies import STRATEGIES
from .metrics import compute_metrics
from .execution import ExecutionConfig, Trade, simulate_fill
from .position import compute_position_size
from ..data import get_data
from ..config import BARS_PER_DAY

logger = logging.getLogger(__name__)


def run_backtest(
    strategy_name: str,
    symbol: str,
    start_date: str,
    end_date: str,
    capital: float = 100_000.0,
    leverage: float = 1.0,
    fees_bps: float = 2.0,
    data_source: str = "synthetic",
    position_sizing: str = "fixed",
    log_callback=None,
) -> dict:
    """
    Run a full backtest.
    log_callback: optional function(msg, type) for streaming logs.
    """
    def log(msg, level="info"):
        logger.info(msg)
        if log_callback:
            log_callback(msg, level)

    # 1. Load data
    log(f"Loading {symbol} data from {data_source} [{start_date} → {end_date}]")
    df = get_data(symbol, start_date, end_date, source=data_source)
    log(f"Loaded {len(df)} bars")

    # 2. Generate signals
    if strategy_name not in STRATEGIES:
        raise ValueError(f"Unknown strategy: {strategy_name}. Available: {list(STRATEGIES.keys())}")
    strategy = STRATEGIES[strategy_name]()
    signals = strategy.generate_signals(df)
    log(f"Generated signals: {(signals != 0).sum()} active bars")

    # 3. Execution config
    exec_config = ExecutionConfig(fees_bps=fees_bps)
    rng = np.random.default_rng(42)

    # 4. Simulate
    position = 0
    position_size = 0.0
    equity = capital
    equity_curve = [equity]
    bar_returns = []
    trades: list[Trade] = []
    active_trade: Trade | None = None

    # Pre-compute rolling volume for size impact
    vol_ma = df["volume"].rolling(20).mean().fillna(df["volume"].mean())

    for i in range(1, len(df)):
        price = df["close"].iloc[i]
        prev_price = df["close"].iloc[i - 1]
        spread = df["bid_ask_spread"].iloc[i]
        vol = df["realized_vol_1m"].iloc[i] / np.sqrt(252 * BARS_PER_DAY)

        # Mark-to-market
        bar_pnl = 0.0
        if position != 0 and position_size > 0:
            bar_pnl = position_size * (price - prev_price) * position
            equity += bar_pnl

        bar_return = bar_pnl / max(equity - bar_pnl, 1)
        bar_returns.append(bar_return)

        # Signal with 1-bar latency (use previous bar's signal)
        signal = signals.iloc[i - exec_config.latency_bars] if i >= exec_config.latency_bars else 0

        # Position change
        if signal != position:
            # Close existing
            if active_trade is not None and position != 0:
                fill = simulate_fill(
                    price, position_size, -position, spread, vol,
                    vol_ma.iloc[i], exec_config, i, rng,
                )
                active_trade.exit_bar = i
                active_trade.exit_time = str(df.index[i])
                active_trade.exit_price = fill.price
                active_trade.hold_bars = i - active_trade.entry_bar
                raw_pnl = fill.size * (fill.price - active_trade.entry_price) * active_trade.direction
                active_trade.fees_paid += fill.fees
                active_trade.slippage_paid += fill.slippage
                active_trade.pnl = raw_pnl - active_trade.fees_paid
                active_trade.pnl_pct = active_trade.pnl / (position_size * active_trade.entry_price) \
                    if position_size > 0 else 0
                equity -= fill.fees
                trades.append(active_trade)
                active_trade = None
                position = 0
                position_size = 0.0

            # Open new
            if signal != 0:
                size = compute_position_size(
                    equity, price, method=position_sizing,
                    leverage=leverage, volatility=vol,
                    win_rate=0.5, avg_win=1, avg_loss=-1,
                )
                fill = simulate_fill(
                    price, size, signal, spread, vol,
                    vol_ma.iloc[i], exec_config, i, rng,
                )
                equity -= fill.fees
                active_trade = Trade(
                    entry_bar=i,
                    entry_time=str(df.index[i]),
                    entry_price=fill.price,
                    direction=signal,
                    size=fill.size,
                    fees_paid=fill.fees,
                    slippage_paid=fill.slippage,
                    symbol=symbol,
                )
                position = signal
                position_size = fill.size

        equity_curve.append(max(equity, 0))

    # Close remaining
    if active_trade is not None and position != 0:
        price = df["close"].iloc[-1]
        spread = df["bid_ask_spread"].iloc[-1]
        vol = df["realized_vol_1m"].iloc[-1] / np.sqrt(252 * BARS_PER_DAY)
        fill = simulate_fill(
            price, position_size, -position, spread, vol,
            vol_ma.iloc[-1], exec_config, len(df) - 1, rng,
        )
        active_trade.exit_bar = len(df) - 1
        active_trade.exit_time = str(df.index[-1])
        active_trade.exit_price = fill.price
        active_trade.hold_bars = len(df) - 1 - active_trade.entry_bar
        raw_pnl = fill.size * (fill.price - active_trade.entry_price) * active_trade.direction
        active_trade.fees_paid += fill.fees
        active_trade.slippage_paid += fill.slippage
        active_trade.pnl = raw_pnl - active_trade.fees_paid
        active_trade.pnl_pct = active_trade.pnl / (position_size * active_trade.entry_price) \
            if position_size > 0 else 0
        equity -= fill.fees
        equity_curve[-1] = max(equity, 0)
        trades.append(active_trade)

    # 5. Compute metrics
    eq_array = np.array(equity_curve)
    ret_array = np.array(bar_returns)
    trade_dicts = [t.to_dict() for t in trades]

    metrics = compute_metrics(eq_array, ret_array, trade_dicts, capital, BARS_PER_DAY)

    # Downsample for frontend
    step = max(1, len(equity_curve) // 500)
    peak = np.maximum.accumulate(eq_array)
    dd = ((eq_array - peak) / peak)

    log(f"Backtest complete: {metrics['total_trades']} trades, Sharpe={metrics['sharpe_ratio']:.3f}", "ok")

    return {
        **metrics,
        "strategy": strategy_name,
        "symbol": symbol,
        "start_date": start_date,
        "end_date": end_date,
        "data_source": data_source,
        "equity_curve": equity_curve[::step],
        "drawdown_curve": dd[::step].tolist(),
        "trades": trade_dicts[:200],
        "total_bars": len(df),
    }

