import secrets

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.database import SessionLocal
from app.main import app, settings
from app.models.order import Call
from app.services.conversation import advance


def test_private_dashboard(monkeypatch, seeded):
    token = secrets.token_urlsafe()
    monkeypatch.setattr(settings, "metrics_token", SecretStr(token))
    c = TestClient(app)
    assert c.get("/dashboard").status_code == 401
    with SessionLocal.begin() as db:
        db.add(Call(sid="secret-call-id", state="taking"))
    for n, t in enumerate(("coke", "change coke to two", "done", "yes")):
        advance("secret-call-id", str(n), t)
    c.headers["Authorization"] = "Bearer " + token
    assert c.get("/metrics").json()["avg_order_usd"] == 4.2
    r = c.get("/dashboard")
    assert "Correction" in r.text and "secret-call-id" not in r.text
