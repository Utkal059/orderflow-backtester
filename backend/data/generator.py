"""
Synthetic market data generator with realistic microstructure.
GARCH(1,1) volatility clustering, correlated order flow, and regime changes.
"""

import numpy as np
import pandas as pd
from datetime import timedelta
from .base import DataSource, validate_dataframe, enrich_features


class SyntheticDataSource(DataSource):
    """Generate realistic synthetic intraday data with order flow features."""

    source_name = "synthetic"

    BASE_PRICES = {
        "ES": 4500.0, "NQ": 15500.0, "CL": 75.0,
        "GC": 2000.0, "ZN": 110.0, "ZB": 125.0,
    }
    TICK_SIZES = {
        "ES": 0.25, "NQ": 0.25, "CL": 0.01,
        "GC": 0.10, "ZN": 1 / 64, "ZB": 1 / 32,
    }
    SYMBOLS = list(BASE_PRICES.keys())

    def available_symbols(self) -> list[str]:
        return self.SYMBOLS

    def load(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
        bar_minutes: int = 5,
        seed: int | None = None,
        **kwargs,
    ) -> pd.DataFrame:
        rng = np.random.default_rng(seed or hash(symbol) % (2**31))

        start = pd.Timestamp(start_date)
        end = pd.Timestamp(end_date)
        trading_days = pd.bdate_range(start, end)
        bars_per_day = int(6.5 * 60 / bar_minutes)

        timestamps = []
        for day in trading_days:
            market_open = day.replace(hour=9, minute=30)
            for i in range(bars_per_day):
                timestamps.append(market_open + timedelta(minutes=i * bar_minutes))

        n = len(timestamps)
        if n < 50:
            raise ValueError(f"Only {n} bars between {start_date} and {end_date}")

        price = self.BASE_PRICES.get(symbol, 100.0)
        tick = self.TICK_SIZES.get(symbol, 0.01)

        # GARCH(1,1) volatility process
        vol = 0.0002
        omega, alpha, beta = 3e-8, 0.08, 0.90
        returns = np.zeros(n)
        vols = np.zeros(n)
        prices_close = np.zeros(n)
        prices_close[0] = price

        # Regime: trending vs mean-reverting (switching every ~50 days)
        regime = np.zeros(n)
        current_regime = 0  # 0 = neutral, 1 = trending, -1 = mean-reverting
        for i in range(n):
            if rng.random() < 1 / (bars_per_day * 50):
                current_regime = rng.choice([-1, 0, 1])
            regime[i] = current_regime

        for i in range(1, n):
            innovation = rng.standard_normal()
            drift = 2e-6 + regime[i] * 5e-6
            returns[i] = vol * innovation + drift
            vol = np.sqrt(omega + alpha * returns[i - 1] ** 2 + beta * vol ** 2)
            vol = np.clip(vol, 5e-5, 0.005)
            vols[i] = vol
            prices_close[i] = prices_close[i - 1] * (1 + returns[i])

        # OHLCV
        intrabar_noise = rng.uniform(0.0002, 0.001, n)
        opens = prices_close * (1 + rng.normal(0, 0.0001, n))
        highs = np.maximum(opens, prices_close) * (1 + intrabar_noise)
        lows = np.minimum(opens, prices_close) * (1 - intrabar_noise)
        volume = rng.lognormal(mean=8.5, sigma=0.6, size=n).astype(int)

        # Round to tick
        for arr in [opens, highs, lows, prices_close]:
            arr[:] = np.round(arr / tick) * tick

        # Order flow features
        buy_frac = 0.5 + 0.3 * np.tanh(returns * 500) + rng.normal(0, 0.08, n)
        buy_frac = np.clip(buy_frac, 0.05, 0.95)
        buy_vol = (volume * buy_frac).astype(int)
        sell_vol = volume - buy_vol

        df = pd.DataFrame({
            "timestamp": timestamps[:n],
            "open": opens, "high": highs, "low": lows, "close": prices_close,
            "volume": volume,
            "buy_volume": buy_vol, "sell_volume": sell_vol,
            "order_flow_imbalance": (buy_vol - sell_vol) / np.maximum(volume, 1),
            "bid_ask_spread": np.clip(
                1.0 + 0.5 * vols / np.mean(vols[vols > 0] + 1e-10)
                + rng.exponential(0.3, n), 0.5, 5.0
            ) * tick,
            "queue_depth_ratio": np.clip(
                1.0 + 0.4 * (buy_vol - sell_vol) / np.maximum(volume, 1)
                + rng.normal(0, 0.15, n), 0.2, 5.0
            ),
            "trade_intensity": np.clip(
                volume / np.median(volume) + rng.normal(0, 0.1, n), 0.1, 10.0
            ),
            "price_momentum_5": pd.Series(prices_close).pct_change(5).fillna(0).values,
            "volume_delta": buy_vol.astype(float) - sell_vol.astype(float),
            "mid_price_velocity": pd.Series((highs + lows) / 2).diff(3).fillna(0).values / (3 * tick),
            "cancel_rate": np.clip(
                0.3 + 0.4 * vols / np.mean(vols[vols > 0] + 1e-10) + rng.beta(2, 5, n) * 0.3,
                0.05, 0.95,
            ),
            "aggressor_ratio": np.clip(
                0.4 + 0.2 * np.abs((buy_vol - sell_vol) / np.maximum(volume, 1))
                + rng.normal(0, 0.05, n), 0.1, 0.9
            ),
            "realized_vol_1m": pd.Series(returns).rolling(12).std().fillna(0.0002).values * np.sqrt(252 * 78),
            "depth_imbalance_l2": np.clip(
                0.5 * (buy_vol - sell_vol) / np.maximum(volume, 1) + rng.normal(0, 0.1, n), -1, 1
            ),
            "tick_direction": np.sign(np.diff(prices_close, prepend=prices_close[0])),
        })

        df.set_index("timestamp", inplace=True)
        return validate_dataframe(df, self.source_name)

