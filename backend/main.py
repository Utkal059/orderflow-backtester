"""
OrderFlow Backtester v3.0 — FastAPI Backend
Run: uvicorn backend.main:app --reload --port 8000
"""

import logging
import json
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGINS
from .engine.strategies import STRATEGY_NAMES
from .data import available_symbols, available_sources
from .routes.backtest import router as backtest_router
from .routes.ml import router as ml_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="OrderFlow Backtester API",
    version="3.0.0",
    description="Institutional-grade order flow backtesting, ML pipeline, and portfolio management",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(backtest_router)
app.include_router(ml_router)


# ── WebSocket for live logs ──────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        for ws in self.active[:]:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(ws)


ws_manager = ConnectionManager()


@app.websocket("/ws/logs")
async def websocket_logs(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            data = await ws.receive_text()
            # Client can send commands here if needed
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)


# ── REST endpoints ───────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "version": "3.0.0"}


@app.get("/strategies")
async def list_strategies():
    return {"strategies": STRATEGY_NAMES}


@app.get("/symbols")
async def list_symbols(source: str = "synthetic"):
    return {"symbols": available_symbols(source), "source": source}


@app.get("/data-sources")
async def list_data_sources():
    return {"sources": available_sources()}

