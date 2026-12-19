"""Scripted, mock-only demonstration using the example catalog and real DB."""

import time
from uuid import uuid4

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.order import Call, Order, now
from app.services.clover import MockPOS
from app.services.conversation import advance
from app.services.orders import catalog
from app.worker import dispatch


def demo() -> None:
    s = get_settings()
    if s.is_production or s.clover_mode != "mock" or s.speech_mode != "mock":
        raise RuntimeError("local mocks only")
    sid = "demo-" + uuid4().hex
    with SessionLocal.begin() as db:
        if not {"J", "C", "S"} <= {d.id for d in catalog(db).values() if d.available}:
            raise ValueError("Load menu.example.json into the demo DB first")
        db.add(Call(sid=sid, state="language"))
    script = [
        "English",
        "two plates of jollof rice",
        "chicken for both. Add two Cokes",
        "change one Coke to a Sprite",
        "done",
        "yes",
    ]
    for i, text in enumerate(script):
        print("Caller >", text)
        result = advance(sid, str(i), text, "en" if i == 0 else None)
        print("Asanka >", result.prompt)
    if result.state != "completion":
        raise RuntimeError("demo did not confirm")
    with SessionLocal.begin() as db:
        db.get_one(Call, sid).ended = now()
    for _ in range(20):
        dispatch(MockPOS())
        with SessionLocal() as db:
            order = db.scalars(select(Order).filter_by(sid=sid)).one()
            if order.pos_id:
                print("Simulated receipt", order.pos_id, order.payment)
                return
        time.sleep(0.1)
    raise RuntimeError("check mock worker")


if __name__ == "__main__":
    demo()
