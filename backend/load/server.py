"""Local transcript harness only. Never included in the container image."""

from uuid import UUID

from fastapi import FastAPI, HTTPException
from sqlalchemy import update

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.models.order import Call, now
from app.services.conversation import advance

s = get_settings()
if (
    not engine.url.database.startswith("asanka_load_")
    or s.speech_mode != "mock"
    or s.clover_mode != "mock"
    or s.is_production
):
    raise RuntimeError("isolated load database and mocks required")
app = FastAPI()


@app.post("/calls/{sid}")
def begin(sid: UUID) -> dict:
    with SessionLocal.begin() as db:
        db.add(Call(sid=sid.hex, state="taking"))
    return {"state": "taking"}


@app.post("/calls/{sid}/turn/{seq}")
def turn(sid: UUID, seq: int, text: str) -> dict:
    result = advance(sid.hex, str(seq), text)
    return {"state": result.state, "intent": result.intent}


@app.delete("/calls/{sid}")
def end(sid: UUID) -> dict:
    with SessionLocal.begin() as db:
        if (
            db.execute(
                update(Call)
                .where(Call.sid == sid.hex, Call.ended.is_(None))
                .values(ended=now())
            ).rowcount
            != 1
        ):
            raise HTTPException(409)
    return {"state": "closed"}
