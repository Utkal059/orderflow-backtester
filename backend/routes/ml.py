"""API routes for ML pipeline."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import logging

from ..ml.pipeline import train_model, get_insights

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ml")


class TrainRequest(BaseModel):
    symbol: str = "ES"
    start_date: str = "2023-01-01"
    end_date: str = "2024-01-01"
    horizon: int = 5
    data_source: str = "synthetic"
    run_walk_forward: bool = True
    compare_models: bool = True


class InsightsRequest(BaseModel):
    symbol: str = "ES"
    strategy: str | None = None


@router.post("/train")
async def ml_train(req: TrainRequest):
    try:
        return train_model(
            symbol=req.symbol, start_date=req.start_date,
            end_date=req.end_date, horizon=req.horizon,
            data_source=req.data_source,
            run_walk_forward=req.run_walk_forward,
            compare_models=req.compare_models,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.exception("ML training failed")
        raise HTTPException(500, f"ML error: {str(e)}")


@router.post("/insights")
async def ml_insights(req: InsightsRequest):
    try:
        return get_insights(req.symbol, req.strategy)
    except Exception as e:
        logger.exception("ML insights failed")
        raise HTTPException(500, str(e))

