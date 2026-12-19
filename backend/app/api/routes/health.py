"""
GET /health

Readiness check used by humans now and by Docker / AWS load balancers later.
200 means "send me traffic"; 503 means "I'm up but can't do useful work".
"""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.health import database_is_up

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response, db: Session = Depends(get_db)) -> dict:
    db_ok = database_is_up(db)
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
    }


router.add_api_route("/ready", health, methods=["GET"])


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "alive"}
