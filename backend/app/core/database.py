"""
Database connection machinery.

Defines four things, each created once per process:
  - engine:        owns the connection pool to Postgres
  - SessionLocal:  factory that hands out a Session (one unit of work)
  - Base:          parent class for every table model in app/models/
  - get_db():      FastAPI dependency that gives each request its own Session

Sync by design: routes are plain `def`, FastAPI runs them in a thread pool,
so blocking psycopg2 calls are safe here. Never call these from an
`async def` route; it would stall the event loop.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# One engine per process. It opens connections lazily, keeps a small pool of
# them open, and reuses them. Creating an engine per request is a classic bug
# that slowly exhausts Postgres's connection limit.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,       # test a pooled connection before handing it out
    pool_size=5,              # steady-state connections kept open
    max_overflow=5,           # extra connections allowed under a burst
    pool_recycle=1800,        # retire connections older than 30 min
    connect_args={"connect_timeout": 3},  # seconds to wait for Postgres to answer
    echo=False,               # set True temporarily to print every SQL statement
)

# Factory for sessions. autoflush/expire defaults are fine; we commit explicitly.
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """All ORM models inherit from this; it holds the table registry."""


def get_db() -> Generator[Session, None, None]:
    """
    Per-request session for FastAPI routes.

    Usage in a route:
        def my_route(db: Session = Depends(get_db)): ...

    The session is created when the request starts, handed to the route,
    and always closed afterwards, even if the route raises. Closing returns
    the underlying connection to the pool.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
