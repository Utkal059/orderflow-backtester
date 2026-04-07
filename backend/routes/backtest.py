"""API routes for backtesting (single-asset + portfolio)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import logging

from ..engine.backtest import run_backtest
from ..engine.portfolio import run_portfolio_backtest
from ..engine.strategies import STRATEGY_NAMES

logger = logging.getLogger(__name__)
router = APIRouter()

_results_store: dict = {}
_counter = 0


class BacktestRequest(BaseModel):
    strategy: str
    symbol: str
    start_date: str = "2023-01-01"
    end_date: str = "2024-01-01"
    capital: float = Field(default=100000, gt=0)
    leverage: float = Field(default=1.0, ge=1, le=20)
    fees_bps: float = Field(default=2.0, ge=0)
    data_source: str = "synthetic"
    position_sizing: str = "fixed"


class PortfolioRequest(BaseModel):
    strategy: str
    symbols: list[str]
    start_date: str = "2023-01-01"
    end_date: str = "2024-01-01"
    capital: float = Field(default=100000, gt=0)
    leverage: float = Field(default=1.0, ge=1, le=20)
    fees_bps: float = Field(default=2.0, ge=0)
    allocation_method: str = "equal"
    data_source: str = "synthetic"


@router.post("/backtest")
async def backtest(req: BacktestRequest):
    global _counter
    logger.info(f"Backtest: {req.strategy} on {req.symbol}")

    if req.strategy not in STRATEGY_NAMES:
        raise HTTPException(400, f"Unknown strategy. Available: {STRATEGY_NAMES}")

    try:
        result = run_backtest(
            strategy_name=req.strategy, symbol=req.symbol,
            start_date=req.start_date, end_date=req.end_date,
            capital=req.capital, leverage=req.leverage,
            fees_bps=req.fees_bps, data_source=req.data_source,
            position_sizing=req.position_sizing,
        )
        _counter += 1
        result["result_id"] = f"bt_{_counter}"
        _results_store[result["result_id"]] = result
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.exception("Backtest failed")
        raise HTTPException(500, f"Engine error: {str(e)}")


@router.post("/portfolio/backtest")
async def portfolio_backtest(req: PortfolioRequest):
    global _counter
    logger.info(f"Portfolio backtest: {req.symbols} with {req.strategy}")

    if req.strategy not in STRATEGY_NAMES:
        raise HTTPException(400, f"Unknown strategy. Available: {STRATEGY_NAMES}")
    if len(req.symbols) < 2:
        raise HTTPException(400, "Need at least 2 symbols for portfolio")

    try:
        result = run_portfolio_backtest(
            symbols=req.symbols, strategy_name=req.strategy,
            start_date=req.start_date, end_date=req.end_date,
            total_capital=req.capital, allocation_method=req.allocation_method,
            leverage=req.leverage, fees_bps=req.fees_bps,
            data_source=req.data_source,
        )
        _counter += 1
        result["result_id"] = f"pf_{_counter}"
        _results_store[result["result_id"]] = result
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.exception("Portfolio backtest failed")
        raise HTTPException(500, f"Portfolio error: {str(e)}")


@router.get("/backtest/results/{result_id}")
async def get_result(result_id: str):
    if result_id not in _results_store:
        raise HTTPException(404, "Result not found")
    return _results_store[result_id]

