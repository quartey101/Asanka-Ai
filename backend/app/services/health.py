"""
Health checks. Logic lives here so the route stays thin.
"""

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def database_is_up(db: Session) -> bool:
    """
    Ask Postgres for a constant. If it answers, the whole path works:
    URL, network, credentials, connection pool.

    Returns False instead of raising, so the route can decide the status
    code. The real exception is logged server-side only: connection errors
    often contain the host, user, and sometimes the password.
    """
    try:
        db.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        logger.error("Database health check failed: %s", exc.__class__.__name__)
        logger.debug("Health check exception detail", exc_info=exc)
        return False
