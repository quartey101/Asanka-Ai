import json
import logging
from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.routes import health, metrics, twilio
from app.core.config import get_settings
from app.services.conversation import handle

settings = get_settings()
logging.basicConfig(level=settings.log_level.upper(), format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("api")
app = FastAPI(
    title="Asanka-AI",
    openapi_url=None if settings.is_production else "/openapi.json",
    redoc_url=None,
)
app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(twilio.router)


@app.middleware("http")
async def observe(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = perf_counter()
    rid = uuid4().hex
    try:
        if int(request.headers.get("content-length", "0")) > 16384:
            return Response(status_code=413)
        response = await call_next(request)
    except Exception as error:
        log.error(json.dumps(dict(request_id=rid, error=type(error).__name__)))
        response = JSONResponse({"detail": "Internal error"}, 500)
    response.headers["X-Request-ID"] = rid
    log.info(
        json.dumps(
            dict(
                request_id=rid,
                route=getattr(request.scope.get("route"), "path", "unknown"),
                status=response.status_code,
                ms=round(1000 * (perf_counter() - start), 2),
            )
        )
    )
    return response


app.state.handle = handle
