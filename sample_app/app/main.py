"""Hardened FastAPI health and service metadata endpoints."""

from __future__ import annotations

import os

from fastapi import FastAPI, Request, Response

app = FastAPI(title="Hardened Container Sample Service", version="1.0.0")


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    """Attach baseline defensive HTTP security headers."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness probe endpoint."""
    return {"status": "healthy"}


@app.get("/readyz")
async def readyz() -> dict[str, str]:
    """Readiness probe endpoint."""
    return {"status": "ready"}


@app.get("/api/v1/info")
async def service_info() -> dict[str, str]:
    """Return non-sensitive runtime metadata."""
    return {
        "service": "hardened-sample-api",
        "environment": os.getenv("APP_ENV", "production"),
        "version": "1.0.0",
    }
