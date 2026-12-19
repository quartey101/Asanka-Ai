from pathlib import Path

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal, engine
from app.schemas.order import Menu
from app.services.orders import seed


@pytest.fixture
def menu():
    return Menu.model_validate_json(Path("menu.example.json").read_text())


@pytest.fixture
def seeded(menu):
    assert engine.url.database.startswith("asanka_test")
    with SessionLocal.begin() as db:
        db.execute(text("TRUNCATE customers,menu_items CASCADE"))
        db.execute(text("TRUNCATE calls CASCADE"))
        seed(db, menu)
    return menu.index()


@pytest.fixture(autouse=True)
def mock_only(monkeypatch):
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "speech_mode", "mock")
    monkeypatch.setattr(s, "clover_mode", "mock")
    monkeypatch.setattr(s, "khaya_api_key", None)
    monkeypatch.setattr(s, "public_url", "https://localhost")
