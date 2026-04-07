"""
Data module — registry of data sources.
The engine requests data through get_data() which routes to the right source.
"""

import pandas as pd
from .base import DataSource, enrich_features, validate_dataframe
from .generator import SyntheticDataSource
from .csv_loader import CSVDataSource, generate_sample_csv

# ── Source registry ──────────────────────────────────────────────────────────
_sources: dict[str, DataSource] = {
    "synthetic": SyntheticDataSource(),
    "csv": CSVDataSource(),
}


def register_source(name: str, source: DataSource):
    """Register a custom data source."""
    _sources[name] = source


def get_data(
    symbol: str,
    start_date: str,
    end_date: str,
    source: str = "synthetic",
    **kwargs,
) -> pd.DataFrame:
    """
    Load data from the specified source.
    Falls back to synthetic if source not found.
    """
    if source not in _sources:
        raise ValueError(f"Unknown data source: {source}. Available: {list(_sources.keys())}")

    src = _sources[source]
    df = src.load(symbol, start_date, end_date, **kwargs)
    return enrich_features(df)


def available_symbols(source: str = "synthetic") -> list[str]:
    """Get available symbols for a data source."""
    if source in _sources:
        return _sources[source].available_symbols()
    return []


def available_sources() -> list[str]:
    """List registered data sources."""
    return list(_sources.keys())

