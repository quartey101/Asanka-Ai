import pytest
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal, engine
from app.models.order import Call, Event


def test_duplicate_rollback():
    assert "test" in engine.url.database
    with pytest.raises(IntegrityError), SessionLocal.begin() as db:
        db.add(Call(sid="rollback"))
        db.flush()
        db.add_all([Event(sid="rollback", key="k", kind="start") for _ in range(2)])
    with SessionLocal() as db:
        assert db.get(Call, "rollback") is None
