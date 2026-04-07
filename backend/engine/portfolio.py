"""
Portfolio backtesting engine.
Runs multiple single-asset backtests and combines them with:
- Capital allocation (equal weight, risk parity, custom)
- Cross-asset correlation monitoring
- Portfolio-level risk constraints
"""

import numpy as np
import pandas as pd
import logging
from .backtest import run_backtest
from .metrics import compute_metrics
from ..config import BARS_PER_DAY

logger = logging.getLogger(__name__)


def equal_weight_allocation(n_assets: int, total_capital: float) -> list[float]:
    """Equal weight allocation."""
    return [total_capital / n_assets] * n_assets


def risk_parity_allocation(
    volatilities: list[float],
    total_capital: float,
) -> list[float]:
    """
    Inverse-volatility (simple risk parity).
    Allocate more capital to lower-vol assets.
    """
    inv_vols = [1 / max(v, 1e-6) for v in volatilities]
    total_inv = sum(inv_vols)
    return [total_capital * (iv / total_inv) for iv in inv_vols]


def run_portfolio_backtest(
    symbols: list[str],
    strategy_name: str,
    start_date: str,
    end_date: str,
    total_capital: float = 100_000.0,
    allocation_method: str = "equal",
    leverage: float = 1.0,
    fees_bps: float = 2.0,
    data_source: str = "synthetic",
    max_correlation: float = 0.7,
) -> dict:
    """
    Run a multi-asset portfolio backtest.
    Returns combined portfolio metrics + per-asset breakdown.
    """
    if len(symbols) < 2:
        raise ValueError("Portfolio needs at least 2 symbols")

    logger.info(f"Portfolio backtest: {symbols} with {strategy_name}")

    # Phase 1: Run individual backtests with equal allocation as initial
    initial_alloc = equal_weight_allocation(len(symbols), total_capital)
    asset_results = []

    for i, symbol in enumerate(symbols):
        try:
            result = run_backtest(
                strategy_name=strategy_name,
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                capital=initial_alloc[i],
                leverage=leverage,
                fees_bps=fees_bps,
                data_source=data_source,
            )
            asset_results.append(result)
        except Exception as e:
            logger.warning(f"Skipping {symbol}: {e}")

    if len(asset_results) < 2:
        raise ValueError("Need at least 2 successful asset backtests for portfolio")

    # Phase 2: Rebalance allocation if risk parity
    if allocation_method == "risk_parity":
        vols = [r["annualized_vol"] for r in asset_results]
        allocations = risk_parity_allocation(vols, total_capital)

        # Re-run with adjusted capital
        asset_results = []
        for i, symbol in enumerate(symbols[:len(allocations)]):
            try:
                result = run_backtest(
                    strategy_name=strategy_name,
                    symbol=symbol,
                    start_date=start_date,
                    end_date=end_date,
                    capital=allocations[i],
                    leverage=leverage,
                    fees_bps=fees_bps,
                    data_source=data_source,
                )
                asset_results.append(result)
            except Exception:
                pass

    # Phase 3: Combine equity curves
    # Normalize all curves to same length
    min_len = min(len(r["equity_curve"]) for r in asset_results)
    combined_equity = np.zeros(min_len)

    for r in asset_results:
        eq = np.array(r["equity_curve"][:min_len])
        combined_equity += eq

    # Portfolio returns
    port_returns = np.diff(combined_equity) / combined_equity[:-1]
    port_returns = np.nan_to_num(port_returns, nan=0, posinf=0, neginf=0)

    # All trades combined
    all_trades = []
    for r in asset_results:
        all_trades.extend(r.get("trades", []))
    all_trades.sort(key=lambda t: t.get("entry_time", ""))

    # Portfolio metrics
    port_metrics = compute_metrics(
        combined_equity, port_returns, all_trades, total_capital, BARS_PER_DAY,
    )

    # Correlation matrix (using equity curve returns)
    if len(asset_results) >= 2:
        return_series = {}
        for r in asset_results:
            eq = np.array(r["equity_curve"][:min_len])
            rets = np.diff(eq) / eq[:-1]
            rets = np.nan_to_num(rets, nan=0)
            return_series[r["symbol"]] = rets

        corr_df = pd.DataFrame(return_series).corr()
        correlation_matrix = {
            "symbols": list(return_series.keys()),
            "matrix": corr_df.values.round(4).tolist(),
        }

        # Warn on high correlation
        high_corr_pairs = []
        for i in range(len(corr_df)):
            for j in range(i + 1, len(corr_df)):
                if abs(corr_df.iloc[i, j]) > max_correlation:
                    high_corr_pairs.append({
                        "pair": f"{corr_df.index[i]}/{corr_df.columns[j]}",
                        "correlation": round(float(corr_df.iloc[i, j]), 4),
                    })
    else:
        correlation_matrix = None
        high_corr_pairs = []

    # Diversification ratio
    weighted_vol = sum(
        r["annualized_vol"] * (r["initial_capital"] / total_capital)
        for r in asset_results
    )
    port_vol = port_metrics["annualized_vol"]
    div_ratio = weighted_vol / max(port_vol, 1e-8)

    # Downsample
    step = max(1, len(combined_equity) // 500)
    peak = np.maximum.accumulate(combined_equity)
    dd = ((combined_equity - peak) / peak)

    # Per-asset summary
    asset_summary = []
    for r in asset_results:
        asset_summary.append({
            "symbol": r["symbol"],
            "allocation": round(r["initial_capital"], 2),
            "allocation_pct": round(r["initial_capital"] / total_capital * 100, 1),
            "total_return": r["total_return"],
            "sharpe_ratio": r["sharpe_ratio"],
            "max_drawdown": r["max_drawdown"],
            "total_trades": r["total_trades"],
            "win_rate": r["win_rate"],
        })

    return {
        **port_metrics,
        "strategy": strategy_name,
        "symbols": [r["symbol"] for r in asset_results],
        "start_date": start_date,
        "end_date": end_date,
        "data_source": data_source,
        "allocation_method": allocation_method,
        "equity_curve": combined_equity[::step].tolist(),
        "drawdown_curve": dd[::step].tolist(),
        "trades": all_trades[:300],
        "total_bars": min(r["total_bars"] for r in asset_results),
        "asset_summary": asset_summary,
        "correlation_matrix": correlation_matrix,
        "high_correlation_warnings": high_corr_pairs,
        "diversification_ratio": round(float(div_ratio), 4),
    }

