from __future__ import annotations

from contextlib import asynccontextmanager
import inspect
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import config, database as db
from backend.routers import agent, analytics, planning, transactions

logger = config.get_logger("whereismymoney.main")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    db.init_db()
    logger.info("WhereIsMyMoney AI backend initialized.")
    yield


# Disable FastAPI's native OTel bridge when present to avoid opentelemetry-api>=1.46 get_logger mismatch
_fastapi_kwargs: dict = {
    "title": "WhereIsMyMoney AI",
    "version": "2.0.0",
    "lifespan": lifespan,
}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
    _fastapi_kwargs["telemetry"] = {"tracing": False, "metrics": False, "logs": False}

app = FastAPI(**_fastapi_kwargs)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {"status": "ok", "groq_configured": config.has_groq_api_key()}


app.include_router(transactions.router)
app.include_router(analytics.router)
app.include_router(agent.router)
app.include_router(planning.router)
