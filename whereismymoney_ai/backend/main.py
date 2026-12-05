from __future__ import annotations

from contextlib import asynccontextmanager
import inspect
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import config, database as db
from backend.routers import agent, analytics, auth, planning, transactions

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

def get_cors_middleware_options() -> dict:
    """Build environment-aware CORS configuration (restrictive in production)."""
    opts: dict = {
        "allow_origins": config.get_cors_origins(),
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        "allow_headers": ["Authorization", "Content-Type", "X-CSRF-Token"],
    }
    origin_regex = config.get_cors_origin_regex()
    if origin_regex:
        opts["allow_origin_regex"] = origin_regex
    return opts


app = FastAPI(**_fastapi_kwargs)
app.add_middleware(CORSMiddleware, **get_cors_middleware_options())


@app.get("/")
def root() -> dict[str, str | bool]:
    return {
        "service": "WhereIsMyMoney AI",
        "status": "ok",
        "groq_configured": config.has_groq_api_key(),
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {"status": "ok", "groq_configured": config.has_groq_api_key()}


app.include_router(auth.router)
app.include_router(transactions.router)
app.include_router(analytics.router)
app.include_router(agent.router)
app.include_router(planning.router)
