"""
Application entry point.

Run from backend/:  uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI

from app.api.routes import health
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(
    title="Asanka-AI",
    description="Multilingual phone ordering for Asanka Delight.",
    version="0.1.0",
    # Hide interactive API docs in production; they expose every route.
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
)

app.include_router(health.router)
# Later phases add: twilio.router, clover.router, orders.router
