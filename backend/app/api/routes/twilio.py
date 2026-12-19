import asyncio
import base64
import json
import logging
import secrets
from typing import Protocol
from urllib.parse import parse_qsl

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import VoiceResponse

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.order import Call, Event, now
from app.services.audio import Segmenter

router = APIRouter(prefix="/twilio")
settings = get_settings()
terminal = {"completion", "cancelled", "handoff", "disconnected"}


def valid(req: Request | WebSocket, form: FormData) -> bool:
    secret = settings.twilio_auth_token
    url = settings.public_url.rstrip("/") + req.url.path
    return bool(
        secret
        and secret.get_secret_value()
        and not req.url.query
        and RequestValidator(secret.get_secret_value()).validate(
            url, form, req.headers.get("x-twilio-signature", "")
        )
    )


def webhook(path: str, sid: str, status: str) -> str:
    voice = VoiceResponse()
    with SessionLocal.begin() as db:
        if path == "voice":
            db.execute(
                insert(Call)
                .values(
                    sid=sid, state="language", data={"nonce": secrets.token_urlsafe(24)}
                )
                .on_conflict_do_nothing()
            )
        call = db.get(Call, sid, with_for_update=True)
        if not call:
            raise HTTPException(404)
        db.execute(
            insert(Event)
            .values(sid=sid, key=path + ":" + status, kind=path)
            .on_conflict_do_nothing()
        )
        if path == "status":
            if status in {"completed", "canceled", "failed", "no-answer", "busy"}:
                call.ended = call.ended or now()
                if call.state not in terminal:
                    call.state = "disconnected"
        elif path == "voice" and call.state not in terminal and not call.stream:
            base = settings.public_url.rstrip("/")
            voice.say(
                "Welcome to Asanka Delight. After this message, choose a language. For English press 1, Twi 2, Ga 3, Ewe 4, French 5, Spanish 6. Press zero for staff."
            )
            voice.connect().stream(
                url=base.replace("https://", "wss://")
                + "/twilio/media/"
                + call.data["nonce"]
            )
            voice.redirect(base + "/twilio/finish", method="POST")
        elif path == "finish" and call.state not in {
            "completion",
            "cancelled",
            "disconnected",
        }:
            call.state = "handoff"
            if settings.staff_number:
                voice.dial(settings.staff_number)
            else:
                voice.say("Staff are unavailable. Please call back.")
        else:
            voice.hangup()
    return str(voice)


@router.post("/voice")
@router.post("/status")
@router.post("/finish")
async def signed(req: Request) -> Response:
    body = bytearray()
    async for block in req.stream():
        body.extend(block)
        if len(body) > 16384:
            raise HTTPException(413)
    form = FormData(parse_qsl(body.decode(), keep_blank_values=True))
    if (
        not valid(req, form)
        or not settings.twilio_account_sid
        or form.get("AccountSid") != settings.twilio_account_sid
    ):
        raise HTTPException(403)
    sid = str(form.get("CallSid", ""))
    if not sid or len(sid) > 64:
        raise HTTPException(400)
    xml = await run_in_threadpool(
        webhook, req.url.path.split("/")[-1], sid, str(form.get("CallStatus", ""))
    )
    return Response(xml, media_type="application/xml")


def bind(sid: str, stream: str, nonce: str) -> bool:
    with SessionLocal.begin() as db:
        call = db.get(Call, sid, with_for_update=True)
        if (
            not call
            or call.stream
            or call.state != "language"
            or call.data.get("nonce") != nonce
        ):
            return False
        call.stream = stream
        call.data = {}
        return True


class Handler(Protocol):
    async def __call__(
        self, sid: str, key: str, pcm: bytes, digit: str
    ) -> tuple[bytes, bool]: ...


@router.websocket("/media/{nonce}")
async def media(ws: WebSocket, nonce: str) -> None:
    if not valid(ws, FormData()):
        await ws.close(1008)
        return
    await ws.accept()
    vad = Segmenter()
    sid = stream = ""
    mark = ""
    done = False
    last = 0
    try:
        async with asyncio.timeout(600):
            while True:
                raw = await asyncio.wait_for(ws.receive_text(), 15)
                if len(raw) > 32768:
                    break
                msg = json.loads(raw)
                event = msg["event"]
                if event == "connected":
                    continue
                seq = int(msg["sequenceNumber"])
                if seq <= last:
                    continue
                last = seq
                if event == "start" and not sid:
                    start = msg["start"]
                    sid, stream = start["callSid"], start["streamSid"]
                    if start[
                        "accountSid"
                    ] != settings.twilio_account_sid or not await run_in_threadpool(
                        bind, sid, stream, nonce
                    ):
                        break
                    continue
                if not sid or msg["streamSid"] != stream or event == "stop":
                    break
                if event == "mark" and msg["mark"]["name"] == mark:
                    if done:
                        break
                    mark = ""
                    continue
                if mark:
                    continue
                if event == "dtmf":
                    # A keypad turn supersedes any incomplete spoken input.
                    vad = Segmenter()
                    digit = msg["dtmf"]["digit"]
                    pcm = b""
                elif event == "media":
                    digit = ""
                    pcm = vad.feed(
                        base64.b64decode(msg["media"]["payload"], validate=True)
                    )
                    if pcm is None:
                        continue
                else:
                    continue
                handler: Handler = ws.app.state.handle
                audio, done = await asyncio.wait_for(
                    handler(sid, str(seq), pcm, digit), 25
                )
                if not audio:
                    break
                mark = str(seq)
                await ws.send_json(
                    dict(
                        event="media",
                        streamSid=stream,
                        media={"payload": base64.b64encode(audio).decode()},
                    )
                )
                await ws.send_json(
                    dict(event="mark", streamSid=stream, mark={"name": mark})
                )
    except WebSocketDisconnect:
        return
    except Exception as exc:
        logging.warning(json.dumps({"stream_error": type(exc).__name__}))
    await ws.close()
